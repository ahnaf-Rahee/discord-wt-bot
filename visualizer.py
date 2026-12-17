from datetime import datetime
from typing import List, Optional

from session_detector import Session, detect_sessions
from analytics import get_squadron_activity_summary
import db


def format_session_card(session: Session) -> str:
    duration = session.end_time - session.start_time
    hours, remainder = divmod(int(duration.total_seconds()), 3600)
    minutes = remainder // 60

    lines = [
        "━━━━━━━━━━━━━━━━━━━━━━━━",
        f"  SESSION SUMMARY — [{session.squadron_tag}]",
        "━━━━━━━━━━━━━━━━━━━━━━━━",
        f"  Start    : {session.start_time.strftime('%Y-%m-%d %H:%M')}",
        f"  Duration : {hours}h {minutes}m",
        f"  Matches  : {session.total_matches}",
        f"  Kills    : {session.total_kills}",
        f"  Deaths   : {session.total_deaths}",
        f"  K/D      : {session.kd_ratio}",
        f"  Players  : {', '.join(session.participants)}",
        "━━━━━━━━━━━━━━━━━━━━━━━━",
    ]

    return "\n".join(lines)


def format_match_row(match: dict) -> str:
    played_at = datetime.fromisoformat(match["played_at"]).strftime("%H:%M")
    return (
        f"  {played_at}  {match['reporter_username']:<20s}"
        f"  K:{match['kills']}  D:{match['deaths']}"
        f"  {match['mission']}"
    )


def format_full_session_report(session: Session) -> str:
    lines = [format_session_card(session), "", "  Match Log:"]
    for match in sorted(session.matches, key=lambda m: m["played_at"]):
        lines.append(format_match_row(match))
    return "\n".join(lines)


def format_squadron_overview(squadron_tag: str) -> str:
    summary = get_squadron_activity_summary(squadron_tag)

    lines = [
        "━━━━━━━━━━━━━━━━━━━━━━━━",
        f"  SQUADRON OVERVIEW — [{squadron_tag}]",
        "━━━━━━━━━━━━━━━━━━━━━━━━",
        f"  Total matches   : {summary.total_matches}",
        f"  Total kills     : {summary.total_kills}",
        f"  Total deaths    : {summary.total_deaths}",
        f"  Overall K/D     : {summary.kd_ratio}",
        f"  Active members  : {summary.active_members}",
        "",
        "  Per Member:",
    ]

    for username, stats in summary.member_breakdown.items():
        kd = round(stats["kills"] / stats["deaths"], 2) if stats["deaths"] > 0 else float(stats["kills"])
        lines.append(
            f"    {username:<22s}  M:{stats['matches']}  K:{stats['kills']}  D:{stats['deaths']}  K/D:{kd}"
        )

    lines.append("━━━━━━━━━━━━━━━━━━━━━━━━")
    return "\n".join(lines)


def format_latest_session(squadron_tag: str) -> str:
    sessions = detect_sessions(squadron_tag)
    if not sessions:
        return f"No sessions recorded for [{squadron_tag}] yet."
    latest = sessions[-1]
    return format_full_session_report(latest)


if __name__ == "__main__":
    db.init_db()

    print("1. Squadron overview")
    print("2. Latest session report")
    choice = input("Choose (1 or 2): ").strip()
    squadron_tag = input("Squadron tag: ").strip()

    if choice == "1":
        print(format_squadron_overview(squadron_tag))
    else:
        print(format_latest_session(squadron_tag))