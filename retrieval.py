
from sqlmodel import select

from data_stuff.database_stuff import Exchange, Message, Turn, get_session


def exchange_text(session, exchange):
    # reply_turn_id = last turn
    turns = session.exec(select(Turn).where(Turn.turn_id>=exchange.first_turn_id, Turn.turn_id<=exchange.reply_turn_id).order_by(Turn.turn_id)).all()

    context = turns[:-1]
    reply = turns[-1]

    #if theres a message thats in ur reply turn and has a link to an eariler message. 
    #searches for a message in the user's reply turn that has a reply_to_message_id
    link = session.exec(select(Message).where(Message.turn_id == reply.turn_id, Message.reply_to_message_id.is_not(None)).order_by(Message.message_id)).first()
    if link is not None:
        original = session.get(Message, link.reply_to_message_id)
        if original.turn_id < exchange.first_turn_id:
            context = [original]

    lines = [f"{item.speaker}: {item.text}" for item in context]
    lines.append(f"{reply.speaker}: {reply.text}")
    return "\n".join(lines)



if __name__ == "__main__":
    with get_session() as session:
        for exchange in session.exec(select(Exchange)).all():
            exchanges_text = exchange_text(session, exchange)
            print("-----")