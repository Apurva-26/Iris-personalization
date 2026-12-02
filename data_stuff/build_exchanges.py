"""
note to self:
one Exchange = one of teh replies, plus the turns right before it.
is_trivial(text) checks a reply against TRIVIAL_TEXTS (bare "ok"/"lol"/etc).
"""

import re

from memory import Exchange, Turn

#note to self: is this even needed? refine plan if necessary.
TRIVIAL_TEXTS = {
    "ok", "okay", "k", "kk", "lol", "lmao", "lmaooo", "haha", "hahaha",
    "yeah", "ya", "yes", "no", "nah", "same", "fr", "bet", "aight",
    "sure", "true", "ok lol", "yea",
}


def is_trivial(text):
    cleaned = re.sub(r"[^a-z\s]", "", text.lower()).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned in TRIVIAL_TEXTS


def build_exchanges_for_conversation(turns, conversation_id, partner_id, embed_context_turns, prompt_context_turns):
    exchanges = []

    for i, turn in enumerate(turns):
        if turn.speaker != "me":
            continue
        if i == 0 or turns[i - 1].speaker != "partner":
            continue

        embed_slice = turns[max(0, i - embed_context_turns):i]
        embed_text = "\n".join(f"{t.speaker}: {t.text}" for t in embed_slice)

        context_slice = turns[max(0, i - prompt_context_turns):i]
        context_lines = [f"{t.speaker}: {t.text}" for t in context_slice]
        context_lines.append(f"{turn.speaker}: {turn.text}")
        context_text = "\n".join(context_lines)

        exchanges.append(
            Exchange(
                conversation_id=conversation_id,
                partner_id=partner_id,
                reply_turn_id=turn.turn_id,
                embed_text=embed_text,
                context_text=context_text,
                is_trivial=is_trivial(turn.text),
            )
        )

    return exchanges
