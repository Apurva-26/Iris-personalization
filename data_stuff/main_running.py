"""
note to self:
the entry point: rebuilds iris.db from data/raw_exports + data/partners.csv, prints stats.
load_partners() -> list of dict, one partners.csv row each (phone, name, include), filtered to include=yes.
ingest_partner(session, name) -> dict of per-partner stats; runs parse_file -> merge_bursts
  -> split_conversations -> saves conversations/turns via memory.py -> build_exchanges_for_conversation
  -> saves exchanges via memory.py.
main(): init_db, delete_imported_rows, then ingest_partner for every included partner, then print.
"""

import csv

from settings_edit import settings
from data_stuff.build_exchanges import build_exchanges_for_conversation
from data_stuff.clean import merge_bursts, split_conversations
from data_stuff.parse_imessage import parse_file
from memory import Conversation, Turn, delete_imported_rows, get_session, init_db, upsert_partner


def load_partners():
    with settings.partners_csv.open(newline="", encoding="utf-8") as f:
        return [row for row in csv.DictReader(f) if row["include"].strip().lower() == "yes"]


def ingest_partner(session, name):
    partner = upsert_partner(session, name=name)

    path = settings.raw_exports_dir / f"{name}.txt"
    raw_turns, unclassified = parse_file(path)
    merged = merge_bursts(raw_turns, settings.burst_merge_minutes)
    conversations = split_conversations(merged, settings.conversation_gap_minutes)

    total_turns = 0
    total_exchanges = 0
    total_trivial = 0

    for merged_turns in conversations:
        conversation = Conversation(partner_id=partner.partner_id, started_at=merged_turns[0].started_at, ended_at=merged_turns[-1].started_at, source="imessage")
        session.add(conversation)
        session.commit()
        session.refresh(conversation)

        db_turns = []
        merged_to_db = {}
        for mt in merged_turns:
            turn = Turn(conversation_id=conversation.conversation_id, speaker=mt.speaker, text=mt.text, started_at=mt.started_at)
            session.add(turn)
            session.commit()
            session.refresh(turn)
            merged_to_db[id(mt)] = turn
            db_turns.append(turn)

        for mt, turn in zip(merged_turns, db_turns):
            if mt.reply_to is not None and id(mt.reply_to) in merged_to_db:
                turn.reply_to_turn_id = merged_to_db[id(mt.reply_to)].turn_id
                session.add(turn)
        session.commit()

#def build_exchanges_for_conversation(turns, conversation_id, partner_id, embed_context_turns, prompt_context_turns):
        exchanges = build_exchanges_for_conversation(db_turns, conversation_id=conversation.conversation_id, partner_id=partner.partner_id, embed_context_turns=settings.embed_context_turns, prompt_context_turns=settings.prompt_context_turns)
        for exchange in exchanges:
            session.add(exchange)
        session.commit()

        total_turns += len(db_turns)
        total_exchanges += len(exchanges)
        total_trivial += sum(1 for e in exchanges if e.is_trivial)

    return {
        "name": name,
        "conversations": len(conversations),
        "turns": total_turns,
        "exchanges": total_exchanges,
        "trivial": total_trivial,
        "unclassified": len(unclassified),
        "unclassified_samples": unclassified[:3],
    }


def main():
    init_db()
    session = get_session()
    delete_imported_rows(session)

    partners = load_partners()
    stats = [ingest_partner(session, row["name"]) for row in partners]

    session.close()

    header = f"{'partner':<12}{'conversations':>14}{'turns':>8}{'exchanges':>11}{'trivial':>9}{'unclassified':>13}"
    print(header)
    for s in stats:
        print(
            f"{s['name']:<12}{s['conversations']:>14}{s['turns']:>8}"
            f"{s['exchanges']:>11}{s['trivial']:>9}{s['unclassified']:>13}"
        )

    for s in stats:
        if s["unclassified"]:
            print(f"\n{s['name']}: {s['unclassified']} unclassified block(s), first few below")
            for block in s["unclassified_samples"]:
                print("---")
                print(block)


if __name__ == "__main__":
    main()
