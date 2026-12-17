from dataclasses import dataclass
from typing import Dict, List

import db


@dataclass
class SquadronActivitySummary:
    squadron_tag    : str
    total_matches   : int
    total_kills     : int
    total_deaths    : int
    kd_ratio        : float
    active_members  : int
    member_breakdown: Dict[str, Dict[str, int]]

    def to_dict(self) -> dict:
        return {
            "squadron_tag"     : self.squadron_tag,
            "total_matches"    : self.total_matches,
            "total_kills"      : self.total_kills,
            "total_deaths"     : self.total_deaths,
            "kd_ratio"         : self.kd_ratio,
            "active_members"   : self.active_members,
            "member_breakdown" : self.member_breakdown,
        }


def get_squadron_activity_summary(squadron_tag: str, limit: int = 100) -> SquadronActivitySummary:
    matches = db.get_match_history(squadron_tag, limit=limit)

    total_kills = 0
    total_deaths = 0
    member_breakdown: Dict[str, Dict[str, int]] = {}

    for match in matches:
        reporter = match["reporter_username"]
        kills = match["kills"] or 0
        deaths = match["deaths"] or 0

        total_kills += kills
        total_deaths += deaths

        if reporter not in member_breakdown:
            member_breakdown[reporter] = {"matches": 0, "kills": 0, "deaths": 0}

        member_breakdown[reporter]["matches"] += 1
        member_breakdown[reporter]["kills"] += kills
        member_breakdown[reporter]["deaths"] += deaths

    kd_ratio = round(total_kills / total_deaths, 2) if total_deaths > 0 else float(total_kills)

    return SquadronActivitySummary(
        squadron_tag     = squadron_tag,
        total_matches    = len(matches),
        total_kills      = total_kills,
        total_deaths     = total_deaths,
        kd_ratio         = kd_ratio,
        active_members   = len(member_breakdown),
        member_breakdown = member_breakdown,
    )


def print_summary(summary: SquadronActivitySummary):
    print(f"\nSquadron: {summary.squadron_tag}")
    print(f"Matches recorded : {summary.total_matches}")
    print(f"Active members   : {summary.active_members}")
    print(f"Total Kills      : {summary.total_kills}")
    print(f"Total Deaths     : {summary.total_deaths}")
    print(f"K/D Ratio        : {summary.kd_ratio}")

    if summary.member_breakdown:
        print(f"\nPer member:")
        for username, stats in summary.member_breakdown.items():
            print(f"  {username:20s} | Matches: {stats['matches']:3d} | Kills: {stats['kills']:3d} | Deaths: {stats['deaths']:3d}")


if __name__ == "__main__":
    db.init_db()

    squadron_tag = input("Squadron tag to summarize: ").strip()
    summary = get_squadron_activity_summary(squadron_tag)
    print_summary(summary)