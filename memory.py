
from datetime import datetime
from typing import Optional

import sqlite_vec
from sqlalchemy import Column, ForeignKey, Integer, event
from sqlmodel import Field, Session, SQLModel, create_engine, select

from settings_edit import settings


class Partner(SQLModel, table=True):
    partner_id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True, index=True)
    soft_prompt_path: Optional[str] = None


class Conversation(SQLModel, table=True):
    conversation_id: Optional[int] = Field(default=None, primary_key=True)
    partner_id: int = Field(foreign_key="partner.partner_id")
    started_at: datetime
    ended_at: datetime
    source: str
    split: Optional[str] = None
    off_the_record: bool = False


class Turn(SQLModel, table=True):
    turn_id: Optional[int] = Field(default=None, primary_key=True)
    conversation_id: int = Field(
        sa_column=Column(Integer, ForeignKey("conversation.conversation_id", ondelete="CASCADE"))
    )
    speaker: str
    text: str
    started_at: datetime
    reply_to_turn_id: Optional[int] = Field(default=None, foreign_key="turn.turn_id")
    selections_used: Optional[int] = None


class Exchange(SQLModel, table=True):
    exchange_id: Optional[int] = Field(default=None, primary_key=True)
    conversation_id: int = Field(
        sa_column=Column(Integer, ForeignKey("conversation.conversation_id", ondelete="CASCADE"))
    )
    partner_id: int = Field(foreign_key="partner.partner_id")
    reply_turn_id: int = Field(foreign_key="turn.turn_id")
    embed_text: str
    context_text: str
    is_trivial: bool = False


class SuggestionEvent(SQLModel, table=True):
    event_id: Optional[int] = Field(default=None, primary_key=True)
    turn_id: int = Field(
        sa_column=Column(Integer, ForeignKey("turn.turn_id", ondelete="CASCADE"))
    )
    timestamp: datetime
    kind: str
    shown: str
    accepted: Optional[str] = None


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
            "CREATE VIRTUAL TABLE IF NOT EXISTS vec_exchanges USING vec0(partner_id INTEGER PARTITION KEY, embedding FLOAT[768])"
        )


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


def delete_imported_rows(session):
    conn = session.connection()
    conn.exec_driver_sql(
        "DELETE FROM vec_exchanges WHERE rowid IN ("
        "SELECT exchange_id FROM exchange e "
        "JOIN conversation c ON c.conversation_id = e.conversation_id "
        "WHERE c.source = 'imessage')"
    )
    conn.exec_driver_sql("DELETE FROM conversation WHERE source = 'imessage'")
    session.commit()


def insert_vec_exchange(session, exchange_id, partner_id, embedding):
    conn = session.connection()
    conn.exec_driver_sql(
        "INSERT INTO vec_exchanges(rowid, partner_id, embedding) VALUES (?, ?, ?)",
        (exchange_id, partner_id, sqlite_vec.serialize_float32(embedding)),
    )
    session.commit()
