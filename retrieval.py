
from sqlmodel import select

from data_stuff.database_stuff import Exchange, Message, Turn, get_session


def exchange_text(session, exchange):
    # reply_turn_id = last turn
    turns = session.exec(select(Turn).where(Turn.turn_id>=exchange.first_turn_id, Turn.turn_id<=exchange.reply_turn_id).order_by(Turn.turn_id)).all()

    reply = turns[-1]


    answered_ids = session.exec(select(Message.reply_to_message_id).where(Message.turn_id == reply.turn_id, Message.reply_to_message_id.is_not(None))).all()
    # get the ids that messages with links point to

    context = (session.exec(select(Message).where(Message.message_id.in_(answered_ids), Message.turn_id<exchange.first_turn_id).order_by(Message.message_id)).all()) or turns[:-1]
    #a list of the Messages that corrospond with the answered_ids                       The messsage must be before the first turn of the excahnge since if its alerady in the turns in the exchange, its context anyawy

    lines = [f"{item.speaker}: {item.text}" for item in context]
    lines.append(f"{reply.speaker}: {reply.text}")
    return "\n".join(lines)


if __name__ == "__main__":
    with get_session() as session:
        for exchange in session.exec(select(Exchange).limit(5)).all():
            print(exchange_text(session, exchange))
            print("-----")
