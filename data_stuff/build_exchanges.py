"""
note to self:
one Exchange = one of my replies, plus up to context_turns right before it
"""


from database_stuff import Exchange

# turns =  a list of Turn objects from ONE convo, in time order.

# messages → turns → conversation IDs → save turns and messages → exchanges 


'''
ex turn object
Turn(
    turn_id=12,
    partner_id=1,
    conversation_id=1,
    speaker="me",
    text="nah\ngot a test",      # two messages, joined
    started_at=2026-01-01 18:04:00,
    ended_at=2026-01-01 18:04:10,
)

'''


def build_exchanges(turns, partner_id, context_turns):
    exchanges = []

    for i, turn in enumerate(turns):
        if turn.speaker != "me" or i==0:
            continue
        first = turns[max(0, i-context_turns)] #first is a whole turn object, but only the id is being taken from it
        exchanges.append(Exchange(partner_id = partner_id, conversation_id = turn.conversation_id, first_turn_id = first.turn_id, reply_turn_id = turn.turn_id))

    return exchanges

# do this later: select(Turn).where(Turn.turn_id >= 10, Turn.turn_id <= 12)
