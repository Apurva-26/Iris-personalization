"""
note to self:
MergedTurn: speaker ("me"/"partner"), text, started_at (utc), reply_to (MergedTurn or None).
merge_bursts(turns, burst_minutes): parse_imessage.RawTurn list -> MergedTurn list,gluing same-speaker messages within burst_minutes of each other.
split_conversations(merged_turns, gap_minutes): MergedTurn list -> list of list of MergedTurn, cutting a new conversation wherever the gap exceeds gap_minutes.
"""

from datetime import timedelta


class MergedTurn:
    def __init__(self, speaker, text, started_at):
        self.speaker = speaker
        self.text = text
        self.started_at = started_at
        self.ended_at = started_at
        self.reply_to = None


def merge_bursts(turns, burst_minutes):
    merged = []
    raw_to_merged = {}
    window = timedelta(minutes=burst_minutes)

    for raw_turn in turns:
        speaker = "me" if raw_turn.sender == "Me" else "partner"
        if (merged and merged[-1].speaker == speaker and (raw_turn.timestamp - merged[-1].ended_at) <= window):
            merged[-1].text += "\n" + raw_turn.text
            merged[-1].ended_at = raw_turn.timestamp
        else:
            merged.append(MergedTurn(speaker, raw_turn.text, raw_turn.timestamp))
        raw_to_merged[id(raw_turn)] = merged[-1]

    for raw_turn in turns:
        if raw_turn.reply_to is None:
            continue
        mt = raw_to_merged[id(raw_turn)]
        target = raw_to_merged[id(raw_turn.reply_to)]
        if target is not mt and mt.reply_to is None:
            mt.reply_to = target

    return merged

#this will only be used for importing. add another function later on so it works during live
def give_convo_ids (merged_turns, gap_mins, first_id):
    window = timedelta(minutes=gap_mins)
    convo_id = first_id
    previous = None
    for m in merged_turns:
        if previous is not None and (m.started_at - previous.ended_at)>window:
            convo_id+=1
        m.conversation_id = convo_id
        previous = m
    return merged_turns


