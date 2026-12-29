import os
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DB_URL = os.environ.get("REQLINT_DB", "sqlite:///reqlint.db")
engine = create_engine(DB_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()


class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    raw_text = Column(Text, nullable=False)
    uploaded_at = Column(DateTime, default=datetime.now)
    mode = Column(String, default="rules")
    score = Column(Integer, nullable=True)
    notes = Column(Text, default="[]")
    requirements = relationship("Requirement", cascade="all, delete-orphan", order_by="Requirement.position")


class Requirement(Base):
    __tablename__ = "requirements"
    id = Column(Integer, primary_key=True)
    document_id = Column(Integer, ForeignKey("documents.id"))
    label = Column(String)
    position = Column(Integer)
    text = Column(Text)
    score = Column(Integer)
    rewrite = Column(Text, nullable=True)
    defects = relationship("Defect", cascade="all, delete-orphan")


class Defect(Base):
    __tablename__ = "defects"
    id = Column(Integer, primary_key=True)
    requirement_id = Column(Integer, ForeignKey("requirements.id"))
    type = Column(String)
    characteristic = Column(String)
    start = Column(Integer)
    end = Column(Integer)
    text = Column(String)
    message = Column(Text)
    suggestion = Column(Text)
    source = Column(String, default="rule")
    status = Column(String, default="open")  # open | accepted | dismissed


def init_db():
    Base.metadata.create_all(engine)
    _add_missing_columns()


def _add_missing_columns():
    """Small migration: a database file made by an older version may lack newer columns."""
    from sqlalchemy import inspect, text
    insp = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in have:
                    ctype = col.type.compile(engine.dialect)
                    conn.execute(text(f'ALTER TABLE {table.name} ADD COLUMN {col.name} {ctype}'))
