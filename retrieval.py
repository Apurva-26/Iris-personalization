
from sqlmodel import select

from data_stuff.database_stuff import Exchange, Message, Turn, get_session


def exchange_text(session, exchange):
    # reply_turn_id = last turn
    turns = session.exec(select(Turn).where(Turn.turn_id>=exchange.first_turn_id, Turn.turn_id<=exchange.reply_turn_id).order_by(Turn.turn_id)).all()

    # context = turns[:-1]
    reply = turns[-1]


    answered_ids = session.exec(select(Message.reply_to_message_id).where(Message.turn_id == reply.turn_id, Message.reply_to_message_id.is_not(None))).all()
    # get the ids that messages with links point to

    context = (session.exec(select(Message).where(Message.message_id.in_(answered_ids), Message.turn_id<exchange.first_turn_id).order_by(Message.message_id)).all()) or turns[:-1]
    #a list of the Messages that corrospond with the answered_ids                       The messsage must be before the first turn of the excahnge since if its alerady in the turns in the exchange, its context anyawy

    lines = [f"{item.speaker}: {item.text}" for item in context]
    lines.append(f"{reply.speaker}: {reply.text}")
    return "\n".join(lines)


    # #if theres a message thats in ur reply turn and has a link to an eariler message. 
    # #searches for a message in the user's reply turn that has a reply_to_message_id
    # links = session.exec(select(Message).where(Message.turn_id == reply.turn_id, Message.reply_to_message_id.is_not(None)).order_by(Message.message_id)).all()
    # # .is_not(None) is on purpose, DO NOT CHAGNE to is not None since taht'd check whether the column itself exists or not, which is always True, so nothing would get filtered out. keep it as sql
    # '''
    # link contains message object. an example:
    # link = Message(
    #     message_id=90,
    #     partner_id=1,
    #     speaker="me",
    #     text="yeah I'll be there",
    #     timestamp=2026-01-01 18:04:00,
    #     turn_id=12,
    #     reply_to_message_id=50,         an important one. this needs to match reply.turn_id
    # )
    # '''
    # context = []
    # if links is not None:
    #     for link in links:
    #         original = session.get(Message, link.reply_to_message_id)
    #         if original.turn_id < exchange.first_turn_id:
    #             context.append(original)

    # lines = [f"{item.speaker}: {item.text}" for item in context]
    # lines.append(f"{reply.speaker}: {reply.text}")
    # return "\n".join(lines)



# if __name__ == "__main__":
#     with get_session() as session:
#         for exchange in session.exec(select(Exchange)).all():
#             exchanges_text = exchange_text(session, exchange)
#             print("-----")

if __name__ == "__main__":
    with get_session() as session:
        for exchange in session.exec(select(Exchange).limit(5)).all():
            print(exchange_text(session, exchange))
            print("-----")
