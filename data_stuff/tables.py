import csv
from build_exchanges import build_exchanges
from clean import give_convo_ids, merge_bursts
from parse_imessage import parse_file
from database_stuff import Message, Turn, clear_all_turns, get_session, init_db, next_conversation_id, settings, upsert_partner

"""
note to self:
the entry point: rebuilds iris.db from data/raw_exports + data/partners.csv, prints stats.
load_partners() -> list of dict, one partners.csv row each (phone, name, include), filtered to include=yes.
process(session, name) -> dict of per-partner stats; runs parse_file -> merge_bursts
  -> split_conversations -> saves conversations/turns via memory.py -> build_exchanges_for_conversation
  -> saves exchanges via memory.py.
main(): init_db, delete_imported_rows, then process for every included partner, then print.
"""


def load_partners():
    with settings.partners_csv.open(newline="", encoding="utf-8") as f:
        return [row for row in csv.DictReader(f) if row["include"].strip().lower() == "yes"]


def process(session, name):
    partner = upsert_partner(session, name)

    raw_turns, unclassified = parse_file(settings.raw_exports_dir / f"{name}.txt")
    merged = merge_bursts(raw_turns, settings.burst_merge_minutes)
    give_convo_ids(merged, settings.conversation_gap_minutes, next_conversation_id(session))

    conversations = {}   # conversation_id -> its saved Turns
    message_ids = {}     # raw message -> its message_id in the database
    for mt in merged:
        turn = Turn(partner_id=partner.partner_id, conversation_id=mt.conversation_id, speaker=mt.speaker,
                    text=mt.text, started_at=mt.started_at, ended_at=mt.ended_at)
        session.add(turn)
        session.flush()
        conversations.setdefault(mt.conversation_id, []).append(turn)

        for raw in mt.raw_turns:
            message = Message(partner_id=partner.partner_id, speaker=mt.speaker, text=raw.text,
                              timestamp=raw.timestamp, turn_id=turn.turn_id)
            if raw.reply_to is not None:
                message.reply_to_message_id = message_ids[id(raw.reply_to)]
            session.add(message)
            session.flush()
            message_ids[id(raw)] = message.message_id

    total_exchanges = 0
    for turns in conversations.values():
        exchanges = build_exchanges(turns, partner.partner_id, settings.exchange_turns_context)
        session.add_all(exchanges)
        total_exchanges += len(exchanges)

    session.commit()

    return {
        "name": name,
        "conversations": len(conversations),
        "turns": len(merged),
        "messages": len(raw_turns),
        "exchanges": total_exchanges,
        "unclassified": len(unclassified),
        "unclassified_samples": unclassified[:3],
    }


def main():
    init_db()
    session = get_session()
    clear_all_turns(session)

    partners = load_partners()
    stats = [process(session, row["name"]) for row in partners]

    session.close()

    header = f"{'partner':<12}{'conversations':>14}{'turns':>8}{'messages':>10}{'exchanges':>11}{'unclassified':>13}"
    print(header)
    for s in stats:
        print(f"{s['name']:<12}{s['conversations']:>14}{s['turns']:>8}{s['messages']:>10}{s['exchanges']:>11}{s['unclassified']:>13}"
        )


if __name__ == "__main__":
    main()
