from dataclasses import dataclass                                               #import
from datetime import datetime
from typing import Optional

import db


@dataclass #what does this do 
class PlayerDelta:                                           #class                   
    username             : str                               #var
    battles_gained       : int
    victories_gained     : int
    win_rate_change      : float
    level_gained         : int
    previous_scraped_at  : str
    current_scraped_at   : str

    def to_dict(self) -> dict:                                #func
        return {
            "username"            : self.username,
            "battles_gained"      : self.battles_gained,
            "victories_gained"    : self.victories_gained,
            "win_rate_change"     : self.win_rate_change,
            "level_gained"        : self.level_gained,
            "previous_scraped_at" : self.previous_scraped_at,
            "current_scraped_at"  : self.current_scraped_at,
        }


@dataclass
class SquadronDelta:                                 #class
    name                  : str
    member_count_change   : int
    clan_rating_change    : int
    activity_change       : int
    previous_scraped_at   : str
    current_scraped_at    : str

    def to_dict(self) -> dict:                 #func
        return {
            "name"                  : self.name,
            "member_count_change"   : self.member_count_change,
            "clan_rating_change"    : self.clan_rating_change,
            "activity_change"       : self.activity_change,
            "previous_scraped_at"   : self.previous_scraped_at,
            "current_scraped_at"    : self.current_scraped_at,
        }


def calculate_player_delta(username: str, previous_snapshot: dict) -> Optional[PlayerDelta]:       #func
    current = db.get_player(username)

    if current is None:
        return None

    return PlayerDelta(
        username            = username,
        battles_gained      = current["total_battles"] - previous_snapshot["total_battles"],
        victories_gained    = current["total_victories"] - previous_snapshot["total_victories"],
        win_rate_change     = round(current["win_rate"] - previous_snapshot["win_rate"], 2), #rounding 2 numbers???
        level_gained        = current["level"] - previous_snapshot["level"],
        previous_scraped_at = previous_snapshot["scraped_at"],
        current_scraped_at  = current["scraped_at"],
    )


def calculate_squadron_delta(name: str, previous_snapshot: dict) -> Optional[SquadronDelta]:
    current = db.get_squadron(name)

    if current is None:
        return None

    return SquadronDelta(
        name                = name,
        member_count_change = current["member_count"] - previous_snapshot["member_count"],
        clan_rating_change  = current["clan_rating"] - previous_snapshot["clan_rating"],
        activity_change     = current["activity"] - previous_snapshot["activity"],
        previous_scraped_at = previous_snapshot["scraped_at"],
        current_scraped_at  = current["scraped_at"],
    )


def print_player_delta(delta: PlayerDelta):
    print(f"\nPlayer: {delta.username}")
    print(f"  From: {delta.previous_scraped_at}")
    print(f"  To  : {delta.current_scraped_at}")
    print(f"  Battles gained   : {delta.battles_gained:+d}")
    print(f"  Victories gained : {delta.victories_gained:+d}")
    print(f"  Win rate change  : {delta.win_rate_change:+.2f}%")
    print(f"  Level gained     : {delta.level_gained:+d}")


def print_squadron_delta(delta: SquadronDelta):
    print(f"\nSquadron: {delta.name}")
    print(f"  From: {delta.previous_scraped_at}")
    print(f"  To  : {delta.current_scraped_at}")
    print(f"  Member count change : {delta.member_count_change:+d}")
    print(f"  Clan rating change  : {delta.clan_rating_change:+d}")
    print(f"  Activity change     : {delta.activity_change:+d}")


if __name__ == "__main__":
    db.init_db()

    print("This compares a player's CURRENT stored stats against a snapshot you provide.")
    print("Typically you'd save db.get_player(username) before a session,")
    print("then run this after re-scraping to see what changed.\n")

    username = input("Username to check: ").strip()
    previous = db.get_player(username)

    if previous is None:
        print(f"No stored data for '{username}' yet. Scrape them first.")
    else:
        print(f"\nUsing the currently stored snapshot as the 'previous' baseline for this test:")
        print(previous)
        delta = calculate_player_delta(username, previous)
        if delta:
            print_player_delta(delta)