"""Schema (SQLite or PostgreSQL via SQLAlchemy Core) and versioned migrations."""
import json
import time

from sqlalchemy import (Boolean, CheckConstraint, Column, ForeignKey, Index, Integer, MetaData, String,
                        Table, Text, create_engine, event, insert, select, update)

from .themes import THEMES

md = MetaData()

themes = Table("themes", md,
    Column("id", String(32), primary_key=True), Column("name", String(80), nullable=False),
    Column("description", String(200), nullable=False), Column("preview_image", String(200), nullable=False),
    Column("configuration_json", Text, nullable=False), Column("is_active", Boolean, nullable=False, default=True),
    Column("position", Integer, nullable=False, default=0))

greetings = Table("greetings", md,
    Column("id", String(16), primary_key=True), Column("sender_name", String(40), nullable=False),
    Column("recipient_name", String(40), nullable=False), Column("message", String(280), nullable=False),
    Column("theme_id", String(32), ForeignKey("themes.id"), nullable=False),
    Column("customisation_json", Text, nullable=False), Column("manage_hash", String(64), nullable=False),
    Column("created_at", Integer, nullable=False), Column("expires_at", Integer),
    Column("status", String(10), nullable=False, default="active"),
    CheckConstraint("status in ('active','deleted')"), Index("ix_greetings_created", "created_at"))

shortlinks = Table("shortlinks", md,
    Column("id", Integer, primary_key=True),
    Column("greeting_id", String(16), ForeignKey("greetings.id"), nullable=False, index=True),
    Column("provider", String(32), nullable=False), Column("original_url", String(300), nullable=False),
    Column("short_url", String(300)), Column("provider_status", String(120), nullable=False),
    Column("created_at", Integer, nullable=False))

analytics = Table("analytics", md,
    Column("id", Integer, primary_key=True), Column("greeting_id", String(16)),
    Column("event_type", String(20), nullable=False), Column("country_code", String(2)),
    Column("referrer_category", String(16)), Column("visitor_hash", String(32)),
    Column("created_at", Integer, nullable=False), Index("ix_analytics_type_time", "event_type", "created_at"))

reports = Table("reports", md,
    Column("id", Integer, primary_key=True),
    Column("greeting_id", String(16), ForeignKey("greetings.id"), nullable=False, index=True),
    Column("reason", String(500), nullable=False), Column("status", String(10), nullable=False, default="open"),
    Column("created_at", Integer, nullable=False))

settings = Table("settings", md, Column("key", String(40), primary_key=True), Column("value", Text, nullable=False))

audit_log = Table("audit_log", md,
    Column("id", Integer, primary_key=True), Column("action", String(40), nullable=False),
    Column("detail", String(300), nullable=False), Column("created_at", Integer, nullable=False))

schema_version = Table("schema_version", md, Column("version", Integer, primary_key=True))


def _m001(conn):
    md.create_all(conn)


MIGRATIONS = [_m001]  # append new functions; never edit applied ones


def make_engine(url):
    # Neon suspends when idle, so check pooled connections before reusing them
    engine = create_engine(url, future=True, pool_pre_ping=not url.startswith("sqlite"), pool_recycle=300)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _pragma(dbapi_conn, _):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA busy_timeout=5000")
            cur.close()
    return engine


def migrate(engine):
    with engine.begin() as c:
        schema_version.create(c, checkfirst=True)
        done = {r[0] for r in c.execute(select(schema_version.c.version))}
        for n, fn in enumerate(MIGRATIONS, 1):
            if n not in done:
                fn(c)
                c.execute(insert(schema_version).values(version=n))
        # seed / refresh theme definitions, keeping the admin's enabled flag
        have = {r[0] for r in c.execute(select(themes.c.id))}
        for pos, t in enumerate(THEMES):
            row = dict(name=t["name"], description=t["description"], preview_image=f"/static/og/{t['id']}.jpg",
                       configuration_json=json.dumps(t["config"]), position=pos)
            if t["id"] in have:
                c.execute(update(themes).where(themes.c.id == t["id"]).values(**row))
            else:
                c.execute(insert(themes).values(id=t["id"], is_active=True, **row))


def now():
    return int(time.time())
