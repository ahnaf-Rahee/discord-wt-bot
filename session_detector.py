from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))

import db
from visualizer import format_full_session_report


SESSION_GAP_MINUTES = 60


@dataclass
class Session:
    squadron_tag    : str
    start_time      : datetime
    end_time        : datetime
    matches         : List[dict] = field(default_factory=list)

    @property
    def total_matches(self) -> int:
        return len(self.matches)

    @property
    def total_kills(self) -> int:
        return sum(m["kills"] or 0 for m in self.matches)

    @property
    def total_deaths(self) -> int:
        return sum(m["deaths"] or 0 for m in self.matches)

    @property
    def wins(self) -> int:
        return sum(1 for m in self.matches if m.get("result") == "victory")

    @property
    def losses(self) -> int:
        return sum(1 for m in self.matches if m.get("result") == "defeat")

    @property
    def draws(self) -> int:
        return sum(1 for m in self.matches if m.get("result") not in ("victory", "defeat"))
    @property
    def kd_ratio(self) -> float:
        if self.total_deaths == 0:
            return float(self.total_kills)
        return round(self.total_kills / self.total_deaths, 2) 

    @property
    def participants(self) -> List[str]:
        return sorted(set(m["reporter_username"] for m in self.matches))

    def to_dict(self) -> dict:
        return {
            "squadron_tag"  : self.squadron_tag,
            "start_time"    : self.start_time.isoformat(),
            "end_time"      : self.end_time.isoformat(),
            "total_matches" : self.total_matches,
            "total_kills"   : self.total_kills,
            "total_deaths"  : self.total_deaths,
            "wins"          : self.wins,
            "losses"        : self.losses,
            "draws"         : self.draws,
            "kd_ratio"      : self.kd_ratio,
            "participants"  : self.participants,
        }


def detect_sessions(squadron_tag: str, limit: int = 500) -> List[Session]:

    matches = db.get_match_history(squadron_tag, limit=limit)

    if not matches:
        return []

    matches_sorted = sorted(matches, key=lambda m: m["played_at"])

    sessions: List[Session] = []
    current_session_matches: List[dict] = []
    previous_time = None

    for match in matches_sorted:
        match_time = datetime.fromisoformat(match["played_at"])

        if previous_time is not None:
            gap_minutes = (match_time - previous_time).total_seconds() / 60
            if gap_minutes > SESSION_GAP_MINUTES:
                session = _build_session(squadron_tag, current_session_matches)
                sessions.append(session)
                _persist_session(session)
                current_session_matches = []

        current_session_matches.append(match)
        previous_time = match_time

    # Don't forget the last open session
    if current_session_matches:
        session = _build_session(squadron_tag, current_session_matches)
        sessions.append(session)
        _persist_session(session)

    return sessions


def _build_session(squadron_tag: str, matches: List[dict]) -> Session:
    times = [datetime.fromisoformat(m["played_at"]) for m in matches]
    return Session(
        squadron_tag = squadron_tag,
        start_time   = min(times),
        end_time     = max(times),
        matches      = matches,
    )


def _persist_session(session: Session):
    db.insert_session({
        "squadron_tag"  : session.squadron_tag,
        "started_at"    : session.start_time.isoformat(),
        "ended_at"      : session.end_time.isoformat(),
        "total_matches" : session.total_matches,
        "wins"          : session.wins,
        "losses"        : session.losses,
        "draws"         : session.draws,
    })

    title = f"Session Summary - {session.squadron_tag}"
    body = f"```{format_full_session_report(session)}```"
    db.queue_notification(session.squadron_tag, "session", title, body)

    db.queue_notification(session.squadron_tag, "session", title, body)

def print_sessions(sessions: List[Session]):
    if not sessions:
        print("No sessions found.")
        return

    for i, session in enumerate(sessions, start=1):
        duration = session.end_time - session.start_time
        print(f"\nSession {i}")
        print(f"  Start        : {session.start_time}")
        print(f"  End          : {session.end_time}")
        print(f"  Duration     : {duration}")
        print(f"  Matches      : {session.total_matches}")
        print(f"  W / L / D    : {session.wins} / {session.losses} / {session.draws}")
        print(f"  Kills/Deaths : {session.total_kills}/{session.total_deaths}")
        print(f"  K/D Ratio    : {session.kd_ratio}")
        print(f"  Participants : {', '.join(session.participants)}")


if __name__ == "__main__":
    db.init_db()

    squadron_tag = input("Squadron tag to detect sessions for: ").strip()
    sessions = detect_sessions(squadron_tag)
    print_sessions(sessions)