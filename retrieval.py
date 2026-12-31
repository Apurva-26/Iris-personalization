
from sqlmodel import select
from sentence_transformers import SentenceTransformer
from data_stuff.database_stuff import Exchange, Message, Turn, get_session, insert_vec_exchange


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
    model = SentenceTransformer("nomic-ai/nomic-embed-text-v1.5")
    with get_session() as session:
        done = set(session.connection().exec_driver_sql("SELECT rowid FROM vec_exchanges").scalars().all())  #row id = exchange id. 
        #without the scalalrs part, it'd give u smth like this: [(1,), (4,), (7,), (9,)] instead of thsi: [1, 4, 7, 9]
        
        #creating a list is required, even though it looks inefficient. 
        exchanges = [e for e in session.exec(select(Exchange)).all() if e.exchange_id not in done]
        #exchanges = session.exec(select(Exchance)).all()
        for start in range(0, len(exchanges), 100):
            chunk = exchanges[start:start + 100]
            texts = ["search_document: " + exchange_text(session, e) for e in chunk]
            vectors = model.encode(texts, batch_size=16)

            for e, vector in zip(chunk, vectors):
                insert_vec_exchange(session, e.exchange_id, e.partner_id, vector)
            session.commit()
            print(f"{start + len(chunk)} / {len(exchanges)}")


