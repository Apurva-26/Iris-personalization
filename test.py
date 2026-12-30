import memory
from sqlmodel import SQLModel
print(SQLModel.metadata.tables.keys())
# dict_keys(['partner', 'conversation', 'turn', 'exchange', 'suggestionevent'])