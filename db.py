import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional
from pathlib import Path


DB_PATH = Path(__file__).parent / "wt_analytics.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS players (
            username        TEXT PRIMARY KEY,
            level           INTEGER,
            total_battles   INTEGER,
            total_victories INTEGER,
            win_rate        REAL,
            profile_url     TEXT,
            air_kills       INTEGER,
            ground_kills    INTEGER,
            naval_kills     INTEGER,
            scraped_at      TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS squadrons (
            name          TEXT PRIMARY KEY,
            tag           TEXT,
            member_count  INTEGER,
            description   TEXT,
            date_created  TEXT,
            air_kills     INTEGER,
            ground_kills  INTEGER,
            deaths        INTEGER,
            flight_time   TEXT,
            clan_rating   INTEGER,
            activity      INTEGER,
            scraped_at    TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS squadron_members (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            squadron_name TEXT,
            rank          INTEGER,
            username      TEXT,
            clan_rating   INTEGER,
            activity      INTEGER,
            role          TEXT,
            date_joined   TEXT,
            scraped_at    TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS matches (
            id                 INTEGER PRIMARY KEY AUTOINCREMENT,
            reporter_username  TEXT,
            squadron_tag       TEXT,
            mission            TEXT,
            result             TEXT,
            kills              INTEGER,
            deaths             INTEGER,
            played_at          TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            squadron_tag  TEXT,
            started_at    TEXT,
            ended_at      TEXT,
            total_matches INTEGER,
            wins          INTEGER,
            losses        INTEGER,
            draws         INTEGER
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS squadron_history (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT,
            squadron_name TEXT,
            squadron_tag  TEXT,
            first_seen    TEXT,
            last_seen     TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS server_settings (
            guild_id            INTEGER PRIMARY KEY,
            squadron_tag        TEXT,
            session_channel_id  INTEGER,
            tracking_channel_id INTEGER
        )
    """)

    try:
        cursor.execute("ALTER TABLE server_settings ADD COLUMN aar_background TEXT")
    except sqlite3.OperationalError:
        pass  

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            squadron_tag  TEXT,
            kind          TEXT,
            title         TEXT,
            body          TEXT,
            created_at    TEXT,
            posted        INTEGER DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS replay_matches (
            match_id      TEXT PRIMARY KEY,
            squadron_tag  TEXT,
            mission       TEXT,
            played_at     TEXT,
            duration      TEXT,
            posted        INTEGER DEFAULT 0
        )
    """)
 
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS replay_rosters (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            match_id      TEXT,
            team          TEXT,
            username      TEXT,
            account_id    TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS watchlist_reports (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id      INTEGER,
            username      TEXT,
            reported_by   TEXT,
            reason        TEXT,
            reported_at   TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS name_changes (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            squadron_name  TEXT,
            old_username   TEXT,
            new_username   TEXT,
            changed_at     TEXT
        )
    """)

    conn.commit()
    conn.close()
# ---------------------------------------------------------------------------
# Players
# ---------------------------------------------------------------------------
def upsert_player(data: Dict[str, Any]):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO players (
            username, level, total_battles, total_victories,
            win_rate, profile_url, air_kills, ground_kills, naval_kills, scraped_at
        )
        VALUES (
            :username, :level, :total_battles, :total_victories,
            :win_rate, :profile_url, :air_kills, :ground_kills, :naval_kills, :scraped_at
        )
        ON CONFLICT(username) DO UPDATE SET
            level           = excluded.level,
            total_battles   = excluded.total_battles,
            total_victories = excluded.total_victories,
            win_rate        = excluded.win_rate,
            profile_url     = excluded.profile_url,
            air_kills       = excluded.air_kills,
            ground_kills    = excluded.ground_kills,
            naval_kills     = excluded.naval_kills,
            scraped_at      = excluded.scraped_at
    """, data)

    conn.commit()
    conn.close()


def get_player(username: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM players WHERE username = ?", (username,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


# ---------------------------------------------------------------------------
# Squadrons
# ---------------------------------------------------------------------------
def upsert_squadron(data: Dict[str, Any]):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO squadrons (
            name, tag, member_count, description, date_created,
            air_kills, ground_kills, deaths, flight_time,
            clan_rating, activity, scraped_at
        )
        VALUES (
            :name, :tag, :member_count, :description, :date_created,
            :air_kills, :ground_kills, :deaths, :flight_time,
            :clan_rating, :activity, :scraped_at
        )
        ON CONFLICT(name) DO UPDATE SET
            tag          = excluded.tag,
            member_count = excluded.member_count,
            description  = excluded.description,
            date_created = excluded.date_created,
            air_kills    = excluded.air_kills,
            ground_kills = excluded.ground_kills,
            deaths       = excluded.deaths,
            flight_time  = excluded.flight_time,
            clan_rating  = excluded.clan_rating,
            activity     = excluded.activity,
            scraped_at   = excluded.scraped_at
    """, data)

    conn.commit()
    conn.close()


def get_squadron(name: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM squadrons WHERE name = ?", (name,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


# ---------------------------------------------------------------------------
# Squadron members
# ---------------------------------------------------------------------------
def upsert_squadron_members(squadron_name: str, members: List[Dict[str, Any]], scraped_at: str):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM squadron_members WHERE squadron_name = ?", (squadron_name,))

    for m in members:
        cursor.execute("""
            INSERT INTO squadron_members
                (squadron_name, rank, username, clan_rating, activity, role, date_joined, scraped_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            squadron_name,
            m.get("rank"),
            m.get("username"),
            m.get("clan_rating"),
            m.get("activity"),
            m.get("role"),
            m.get("date_joined"),
            scraped_at,
        ))

    conn.commit()
    conn.close()


def get_squadron_members(squadron_name: str) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM squadron_members
        WHERE squadron_name = ?
        ORDER BY rank ASC
    """, (squadron_name,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ---------------------------------------------------------------------------
# Squadron history
# ---------------------------------------------------------------------------
def upsert_squadron_history(username: str, squadron_name: str, squadron_tag: str, seen_at: str):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id FROM squadron_history
        WHERE username = ? AND squadron_name = ?
    """, (username, squadron_name))
    row = cursor.fetchone()

    if row:
        cursor.execute("""
            UPDATE squadron_history SET last_seen = ?
            WHERE username = ? AND squadron_name = ?
        """, (seen_at, username, squadron_name))
    else:
        cursor.execute("""
            INSERT INTO squadron_history (username, squadron_name, squadron_tag, first_seen, last_seen)
            VALUES (?, ?, ?, ?, ?)
        """, (username, squadron_name, squadron_tag, seen_at, seen_at))

    conn.commit()
    conn.close()


def get_squadron_history(username: str) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM squadron_history
        WHERE username = ?
        ORDER BY last_seen DESC
    """, (username,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def record_name_change(squadron_name: str, old_username: str, new_username: str, changed_at: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO name_changes (squadron_name, old_username, new_username, changed_at)
        VALUES (?, ?, ?, ?)
    """, (squadron_name, old_username, new_username, changed_at))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Matches
# ---------------------------------------------------------------------------
def insert_match(data: Dict[str, Any]):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO matches (reporter_username, squadron_tag, mission, result, kills, deaths, played_at)
        VALUES (:reporter_username, :squadron_tag, :mission, :result, :kills, :deaths, :played_at)
    """, data)

    conn.commit()
    conn.close()


def get_last_match(squadron_tag: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM matches
        WHERE squadron_tag = ?
        ORDER BY played_at DESC
        LIMIT 1
    """, (squadron_tag,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_match_history(squadron_tag: str, limit: int = 10) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM matches
        WHERE squadron_tag = ?
        ORDER BY played_at DESC
        LIMIT ?
    """, (squadron_tag, limit))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------
def insert_session(data: Dict[str, Any]) -> int:
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO sessions (squadron_tag, started_at, ended_at, total_matches, wins, losses, draws)
        VALUES (:squadron_tag, :started_at, :ended_at, :total_matches, :wins, :losses, :draws)
    """, data)

    session_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return session_id


def get_latest_session(squadron_tag: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM sessions
        WHERE squadron_tag = ?
        ORDER BY started_at DESC
        LIMIT 1
    """, (squadron_tag,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_session_history(squadron_tag: str, limit: int = 10) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM sessions
        WHERE squadron_tag = ?
        ORDER BY started_at DESC
        LIMIT ?
    """, (squadron_tag, limit))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

# ---------------------------------------------------------------------------
# Server settings
# ---------------------------------------------------------------------------
def set_server_squadron(guild_id: int, squadron_tag: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO server_settings (guild_id, squadron_tag)
        VALUES (?, ?)
        ON CONFLICT(guild_id) DO UPDATE SET squadron_tag = excluded.squadron_tag
    """, (guild_id, squadron_tag))
    conn.commit()
    conn.close()


def set_channel(guild_id: int, channel_type: str, channel_id: int):
    """channel_type must be 'session' or 'tracking'."""
    column = "session_channel_id" if channel_type == "session" else "tracking_channel_id"
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(f"""
        INSERT INTO server_settings (guild_id, {column})
        VALUES (?, ?)
        ON CONFLICT(guild_id) DO UPDATE SET {column} = excluded.{column}
    """, (guild_id, channel_id))
    conn.commit()
    conn.close()


def get_settings_by_squadron(squadron_tag: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM server_settings WHERE squadron_tag = ?", (squadron_tag,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_settings_by_guild(guild_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM server_settings WHERE guild_id = ?", (guild_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def set_background(guild_id: int, image_path: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO server_settings (guild_id, aar_background)
        VALUES (?, ?)
        ON CONFLICT(guild_id) DO UPDATE SET aar_background = excluded.aar_background
    """, (guild_id, image_path))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Notifications queue
# ---------------------------------------------------------------------------
def queue_notification(squadron_tag: str, kind: str, title: str, body: str):
    """kind is 'session' or 'tracking'."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO notifications (squadron_tag, kind, title, body, created_at, posted)
        VALUES (?, ?, ?, ?, ?, 0)
    """, (squadron_tag, kind, title, body, datetime.now().isoformat()))
    conn.commit()
    conn.close()


def get_unposted_notifications():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM notifications WHERE posted = 0 ORDER BY created_at ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def mark_notification_posted(notification_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE notifications SET posted = 1 WHERE id = ?", (notification_id,))
    conn.commit()
    conn.close()


def get_all_player_usernames() -> List[str]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT username FROM players")
    rows = cursor.fetchall()
    conn.close()
    return [row["username"] for row in rows]


def get_all_squadron_names() -> List[str]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM squadrons")
    rows = cursor.fetchall()
    conn.close()
    return [row["name"] for row in rows]

def match_exists(match_id: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM replay_matches WHERE match_id = ?", (match_id,))
    row = cursor.fetchone()
    conn.close()
    return row is not None
 
 
def insert_replay_match(data: dict):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO replay_matches (match_id, squadron_tag, mission, played_at, duration, posted)
        VALUES (?, ?, ?, ?, ?, 0)
        ON CONFLICT(match_id) DO NOTHING
    """, (data["match_id"], data["squadron_tag"], data["mission"], data["played_at"], data["duration"]))
    conn.commit()
    conn.close()
 
 
def insert_replay_roster(match_id: str, team: str, members: list):
    conn = get_connection()
    cursor = conn.cursor()
    for m in members:
        cursor.execute("""
            INSERT INTO replay_rosters (match_id, team, username, account_id)
            VALUES (?, ?, ?, ?)
        """, (match_id, team, m.get("username"), m.get("account_id")))
    conn.commit()
    conn.close()
 
 
def get_replay_roster(match_id: str, team: str = None) -> list:
    conn = get_connection()
    cursor = conn.cursor()
    if team:
        cursor.execute("SELECT * FROM replay_rosters WHERE match_id = ? AND team = ?", (match_id, team))
    else:
        cursor.execute("SELECT * FROM replay_rosters WHERE match_id = ?", (match_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]
 
 
def get_unposted_replay_matches() -> list:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM replay_matches WHERE posted = 0 ORDER BY played_at ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]
 
 
def mark_replay_match_posted(match_id: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE replay_matches SET posted = 1 WHERE match_id = ?", (match_id,))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Watchlist
# ---------------------------------------------------------------------------
def add_watchlist_report(guild_id: int, username: str, reported_by: str, reason: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO watchlist_reports (guild_id, username, reported_by, reason, reported_at)
        VALUES (?, ?, ?, ?, ?)
    """, (guild_id, username, reported_by, reason, datetime.now().isoformat()))
    conn.commit()
    conn.close()


def get_watchlist_reports(guild_id: int, username: str) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM watchlist_reports
        WHERE guild_id = ? AND username = ?
        ORDER BY reported_at DESC
    """, (guild_id, username))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_all_squadrons_ranked() -> List[Dict[str, Any]]:
    """
    Every squadron currently tracked, ranked by clan_rating.
    Note: this is a LOCAL leaderboard — only squadrons this bot has
    scraped via /squadron_lookup, ranked by clan_rating (not the same
    as official SRE season points). A real global season leaderboard
    would need its own scraper against WT's official rankings page.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM squadrons ORDER BY clan_rating DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

# ---------------------------------------------------------------------------
# Entry point     
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    init_db()
    print(f"Database initialized at: {DB_PATH}")

    upsert_player({
        "username":        "test_user",
        "level":           50,
        "total_battles":   1000,
        "total_victories": 600,
        "win_rate":        60.0,
        "profile_url":     "https://warthunder.com/en/community/userinfo/?nick=test_user",
        "air_kills":       200,
        "ground_kills":    500,
        "naval_kills":     50,
        "scraped_at":      datetime.now().isoformat(),
    })

    result = get_player("test_user")
    print(f"Test player stored: {result}")