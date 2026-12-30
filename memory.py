
from datetime import datetime
from typing import Optional

import sqlite_vec
from sqlalchemy import JSON, event
from sqlmodel import Field, Session, SQLModel, create_engine, select, func

from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    data_dir: Path = Path("data")
    db_path: Path = Path("data/iris.db")
    raw_exports_dir: Path = Path("data/raw_exports")
    partners_csv: Path = Path("data/partners.csv")
    conversation_gap_minutes: int = 45
    burst_merge_minutes: int = 2
    exchange_turns_context: int=3
    local_timezone: str = "America/New_York"

settings = Settings()

# CREATE TABLE partner (
#     partner_id INTEGER PRIMARY KEY,
#     name VARCHAR NOT NULL UNIQUE,
#     soft_prompt_path VARCHAR
# );

class Partner(SQLModel, table=True):
    partner_id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True, index=True)
    module_path: Optional[str] = None


class Turn(SQLModel, table=True):
    turn_id: Optional[int] = Field(default=None, primary_key=True)
    partner_id: Optional[int] = Field(foreign_key = "partner.partner_id")
    conversation_id: int = Field(index=True)
    speaker: str
    text: str
    started_at: datetime
    ended_at: datetime


class Exchange(SQLModel, table=True):
    exchange_id: Optional[int] = Field(default=None, primary_key=True)
    conversation_id: int = Field(index=True)
    partner_id: int = Field(foreign_key="partner.partner_id")
    first_turn_id: int = Field(foreign_key="turn.turn_id", ondelete="CASCADE", index=True)
    reply_turn_id: int = Field(foreign_key="turn.turn_id", ondelete="CASCADE", index=True)


class Message(SQLModel, table=True):
    message_id: Optional[int] = Field(default=None, primary_key=True)
    partner_id: Optional[int] = Field(foreign_key="partner.partner_id", index=True)
    speaker: str
    text: str
    timestamp: datetime
    turn_id: Optional[int] = Field(default=None, foreign_key="turn.turn_id", ondelete="SET NULL", index=True)
    reply_to_message_id: Optional[int] = Field(default=None, foreign_key="message.message_id", ondelete="SET NULL", index=True)

class Suggestion_log(SQLModel, table=True):
    main_id: Optional[int] = Field(default=None, primary_key=True)
    partner_id: Optional[int] = Field(foreign_key="partner.partner_id", index=True) 
    conversation_id: int = Field(index=True)
    sent_at: datetime
    ghost_text: Optional[str] = None
    word_row: Optional[list[str]] = Field(default=None, sa_type=JSON)
    used: Optional[str] = None
    selections_used: int
    message_length: int
    seconds_taken: float


_engine = None


def _configure_connection(dbapi_conn, _):
    dbapi_conn.enable_load_extension(True)
    sqlite_vec.load(dbapi_conn)
    dbapi_conn.enable_load_extension(False)
    dbapi_conn.execute("PRAGMA foreign_keys=ON")
    dbapi_conn.execute("PRAGMA journal_mode=WAL")


def get_engine():
    global _engine
    if _engine is None:
        settings.db_path.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(f"sqlite:///{settings.db_path}")
        event.listen(_engine, "connect", _configure_connection)
    return _engine


def init_db():
    engine = get_engine()
    SQLModel.metadata.create_all(engine)
    with engine.connect() as conn:
        conn.exec_driver_sql(
            "CREATE VIRTUAL TABLE IF NOT EXISTS vec_exchanges USING vec0(partner_id INTEGER PARTITION KEY, embedding FLOAT[768] distance_metric=cosine)"
        )
        conn.exec_driver_sql("CREATE TRIGGER IF NOT EXISTS exchange_vec_cleanup AFTER DELETE ON exchange BEGIN DELETE FROM vec_exchanges WHERE rowid=OLD.exchange_id; END")
        #trigger is called exchange_vec_cleanup. after a row is deleted from exchange
        conn.commit()

def get_session():
    return Session(get_engine())


def upsert_partner(session, name):
    partner = session.exec(select(Partner).where(Partner.name == name)).first()
    if partner is None:
        partner = Partner(name=name)
        session.add(partner)
        session.commit()
        session.refresh(partner)
    return partner


def clear_all_turns(session):
    if session.exec(select(Suggestion_log)).first() is not None:
        raise RuntimeError("There are live chats in this database. Once its cleared, tehy're gonnna be all gone.")
    conn = session.connection()
    conn.exec_driver_sql("DELETE FROM message")
    conn.exec_driver_sql("DELETE FROM turn") #the exchanges and vectors are automatically deleted when this happens, so don't manually delete those as well
    session.commit()


def insert_vec_exchange(session, exchange_id, partner_id, embedding):
    conn = session.connection()
    conn.exec_driver_sql(
        "INSERT INTO vec_exchanges(rowid, partner_id, embedding) VALUES (?, ?, ?)",
        (exchange_id, partner_id, sqlite_vec.serialize_float32(embedding)),
    ) #the row id is the exchange id
    session.commit()


def next_conversation_id(session):
    biggest = session.exec(select(func.max(Turn.conversation_id))).one()
    return (biggest or 0) + 1