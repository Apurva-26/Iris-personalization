
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from settings_edit import settings

TIMESTAMP_PREFIX_RE = re.compile(
    r"^(?P<indent>\s*)(?P<ts>[A-Za-z]{3} \d{2}, \d{4}\s+\d{1,2}:\d{2}:\d{2}\s*(?:AM|PM))(?P<rest>.*)$"
)
READ_BY_RE = re.compile(r"^\(Read by (you|them) after[^)]*\)\s*")
SYSTEM_SUFFIX_RE = re.compile(
    r"added .* to the conversation\.$"
    r"|removed .* from the conversation\.$"
    r"|left the conversation\.$"
    r"|named the conversation"
    r"|changed the group name"
)
UNSENT_SUFFIX_RE = re.compile(r"unsent a message!$")
TAPBACKS_RE = re.compile(r"^Tapbacks:$")
REACTION_PREFIX_RE = re.compile(
    r"^(Loved by|Liked by|Disliked by|Emphasized by|Questioned by|Laughed at by)\b"
)
RESPONDED_RE = re.compile(r"^This message responded to an earlier message\.$")
EDITED_RE = re.compile(r"^Edited .* later: (?P<text>.*)$")
ATTACHMENT_LINE_RE = re.compile(r"^attachments/\d+/(?P<name>\S+)$")
STICKER_RE = re.compile(
    r"^(?:[A-Za-z]+\s+)?Sticker from [^:]+:\s*attachments/\d+/(?P<name>\S+)"
    r"(?:\s*\((?P<meta>[^)]*)\))?(?:\s*from \+\d+)?\s*$"
)

ATTACHMENT_EXT_MAP = {
    "heic": "[image]", "png": "[image]", "jpg": "[image]", "jpeg": "[image]",
    "mov": "[video]", "mp4": "[video]",
    "m4a": "[audio]",
}

_LOCAL_ZONE = ZoneInfo(settings.local_timezone)


class RawTurn:
    def __init__(self, timestamp, sender, text, indented):
        self.timestamp = timestamp
        self.sender = sender
        self.text = text
        self.indented = indented
        self.reply_to = None


def _parse_timestamp(s):
    naive = datetime.strptime(s, "%b %d, %Y %I:%M:%S %p")
    local = naive.replace(tzinfo=_LOCAL_ZONE)
    return local.astimezone(timezone.utc)


def _attachment_placeholder(name):
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return ATTACHMENT_EXT_MAP.get(ext, "[file]")


def _sticker_placeholder(name, meta):
    meta = meta or ""
    if "genmoji" in meta.lower():
        desc = meta.split(":", 1)[1].strip() if ":" in meta else meta.strip()
        return f"[sticker: {desc}]"
    if name.lower().endswith(".gif"):
        return "[gif]"
    return "[sticker]"


def parse_file(path):
    lines = path.read_text(encoding="utf-8", errors="replace").split("\n")

    all_turns = []
    unclassified = []
    reply_targets = {}
    last_non_indented = [None]

    def finalize(pending):
        if pending is None:
            return
        text = pending["edited_final"] if pending["edited_final"] is not None else "\n".join(pending["content_lines"]).strip()
        if not text:
            return

        turn = RawTurn(
            timestamp=pending["timestamp"],
            sender=pending["sender"],
            text=text,
            indented=pending["indent"],
        )

        if pending["indent"]:
            if last_non_indented[0] is not None:
                reply_targets[(pending["timestamp"], pending["sender"])] = last_non_indented[0]
            return

        if pending["responded"]:
            target = reply_targets.get((pending["timestamp"], pending["sender"]))
            if target is not None:
                turn.reply_to = target

        all_turns.append(turn)
        last_non_indented[0] = turn

    current = None
    expect_sender = False
    in_reactions = False

    for line in lines:
        stripped = line.strip()

        if expect_sender:
            current["sender"] = stripped
            expect_sender = False
            continue

        if stripped == "":
            continue

        m = TIMESTAMP_PREFIX_RE.match(line)
        if m:
            indent = bool(m.group("indent"))
            timestamp = _parse_timestamp(m.group("ts"))
            rest = READ_BY_RE.sub("", m.group("rest").strip()).strip()

            if rest and (UNSENT_SUFFIX_RE.search(rest) or SYSTEM_SUFFIX_RE.search(rest)):
                finalize(current)
                current = None
                in_reactions = False
                continue

            if rest:
                if current is not None:
                    current["content_lines"].append(rest)
                else:
                    unclassified.append(line)
                continue

            finalize(current)
            in_reactions = False
            current = {
                "timestamp": timestamp,
                "sender": None,
                "indent": indent,
                "content_lines": [],
                "edited_final": None,
                "responded": False,
            }
            expect_sender = True
            continue

        if TAPBACKS_RE.match(stripped):
            in_reactions = True
            continue

        if in_reactions:
            if REACTION_PREFIX_RE.match(stripped):
                continue
            in_reactions = False

        if current is None:
            unclassified.append(line)
            continue

        if RESPONDED_RE.match(stripped):
            current["responded"] = True
            continue

        edited_m = EDITED_RE.match(stripped)
        if edited_m:
            current["edited_final"] = edited_m.group("text")
            continue

        attachment_m = ATTACHMENT_LINE_RE.match(stripped)
        if attachment_m:
            current["content_lines"].append(_attachment_placeholder(attachment_m.group("name")))
            continue

        sticker_m = STICKER_RE.match(stripped)
        if sticker_m:
            current["content_lines"].append(_sticker_placeholder(sticker_m.group("name"), sticker_m.group("meta")))
            continue

        current["content_lines"].append(stripped)

    finalize(current)

    all_turns.sort(key=lambda t: t.timestamp)
    return all_turns, unclassified
