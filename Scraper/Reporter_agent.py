import time
import json
from pathlib import Path
from datetime import datetime
from typing import Optional

import sys
sys.path.append(str(Path(__file__).resolve().parent.parent))

import db
from wt_api_local import LocalAPI


CONFIG_PATH   = Path(__file__).parent / "reporter_config.json"
POLL_INTERVAL = 5.0


def load_config() -> Optional[dict]:
    if not CONFIG_PATH.exists():
        return None
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_config(username: str, squadron_tag: str, consent: bool):
    config = {
        "username"     : username,
        "squadron_tag" : squadron_tag,
        "consent"      : consent,
    }
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)


def run_consent_setup() -> dict:
    print("Reporter Agent Setup")
    print("This will send your match results to your squadron's database")
    print("after every match ends, while this script is running.\n")

    username     = input("Your in-game username: ").strip()
    squadron_tag = input("Your squadron tag: ").strip()

    answer  = input("Do you consent to sharing your match results? (yes/no): ").strip().lower()
    consent = answer in ("yes", "y")

    save_config(username, squadron_tag, consent)
    return load_config()


def _parse_result_from_feed(api: LocalAPI) -> str:

    events = api.get_kill_feed()
    for event in reversed(events):          # newest first
        msg = event.msg.lower()
        if "victory" in msg:
            return "victory"
        if "defeat" in msg:
            return "defeat"
    return "unknown"


def run_agent(config: dict):
    if not config["consent"]:
        print("Consent not given. Reporter agent will not run.")
        print("Delete reporter_config.json and run again to change your answer.")
        return

    api = LocalAPI()

    # Track state across polls so we can detect the moment a match ends.
    # was_in_match: True once state.valid has been True for this match.
    # match_start_kills/deaths: snapshot taken when match began, so we can
    # calculate net kills/deaths for just this match (not career totals).
    was_in_match        = False
    match_start_kills   = 0
    match_start_deaths  = 0
    match_mission       = ""

    print(f"Reporter agent running for '{config['username']}'.")
    print("Waiting for War Thunder to start a match...")
    print("Press Ctrl+C to stop.\n")

    try:
        while True:
            state = api.get_state()

            in_match_now = state is not None and state.valid

            # ── Match just started ──────────────────────────────────────
            if in_match_now and not was_in_match:
                was_in_match       = True
                match_start_kills  = state.kills
                match_start_deaths = state.deaths
                match_mission      = state.mission
                print(f"Match started: {match_mission}")

            # ── Match just ended (valid flipped True → False) ───────────
            elif not in_match_now and was_in_match:
                was_in_match = False

                # Net kills/deaths for this match only, not career totals.
                # state is None or invalid here so we use the last known
                # state values — grab a fresh poll once more just in case.
                fresh = api.get_state()
                final_kills  = (fresh.kills  if fresh else match_start_kills)  - match_start_kills
                final_deaths = (fresh.deaths if fresh else match_start_deaths) - match_start_deaths

                # Win/loss from the kill feed message, not from kill count.
                result = _parse_result_from_feed(api)

                db.insert_match({
                    "reporter_username" : config["username"],
                    "squadron_tag"      : config["squadron_tag"],
                    "mission"           : match_mission,
                    "result"            : result,
                    "kills"             : max(final_kills,  0),
                    "deaths"            : max(final_deaths, 0),
                    "played_at"         : datetime.now().isoformat(),
                })

                print(
                    f"Match reported: {match_mission} | "
                    f"Result: {result} | "
                    f"Kills: {max(final_kills, 0)} | "
                    f"Deaths: {max(final_deaths, 0)}"
                )

            time.sleep(POLL_INTERVAL)

    except KeyboardInterrupt:
        print("\nReporter agent stopped.")


if __name__ == "__main__":
    db.init_db()

    config = load_config()

    if config is None:
        config = run_consent_setup()

    run_agent(config)