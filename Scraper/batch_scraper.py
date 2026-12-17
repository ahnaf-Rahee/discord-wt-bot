import csv
import json
import time
from datetime import datetime
from pathlib import Path
from typing import List

from Scraper_Player import get_player_info, Playerdata
from validator import validate_username, ValidationError

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import db

def load_usernames_from_file(filepath: str) -> List[str]:
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {filepath}")

    with open(path, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    return lines


def save_results_json(results: List[Playerdata], filepath: str):
    data = [r.to_dict() for r in results]
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def save_results_csv(results: List[Playerdata], filepath: str):
    if not results:
        return

    fieldnames = list(results[0].to_dict().keys())

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            writer.writerow(r.to_dict())


def run_batch(usernames: List[str]):
    valid_usernames = []
    skipped = []

    for name in usernames:
        try:
            valid_usernames.append(validate_username(name))
        except ValidationError as e:
            skipped.append((name, str(e)))

    if skipped:
        print(f"\nSkipped {len(skipped)} invalid username(s):")
        for name, reason in skipped:
            print(f"  '{name}' -> {reason}")

    if not valid_usernames:
        print("\nNo valid usernames to scrape.")
        return [], []

    print(f"\nStarting batch scrape of {len(valid_usernames)} player(s)...")
    print(f"Estimated time: ~{len(valid_usernames) * 7} seconds (with delays)\n")

    results = []
    failed = []

    for i, username in enumerate(valid_usernames, start=1):
        print(f"[{i}/{len(valid_usernames)}] Scraping '{username}'...")
        try:
            data = get_player_info(username)
            results.append(data)
            print(f"  -> Level {data.level}, {data.total_battles:,} battles, {data.win_rate}% win rate")
        except (LookupError, RuntimeError) as e:
            print(f"  -> FAILED: {e}")
            failed.append((username, str(e)))

    return results, failed


if __name__ == "__main__":
    print("Welcome to WT Batch Player Scraper")
    print("1. Load usernames from a text file (one per line)")
    print("2. Type usernames manually, separated by commas")
    choice = input("Choose an option (1 or 2): ").strip()

    if choice == "1":
        filepath = input("Path to text file: ").strip()
        try:
            usernames = load_usernames_from_file(filepath)
        except FileNotFoundError as e:
            print(f"Error: {e}")
            usernames = []
    else:
        raw = input("Enter usernames separated by commas: ")
        usernames = [name.strip() for name in raw.split(",") if name.strip()]

    if not usernames:
        print("No usernames provided. Exiting.")
    else:
        results, failed = run_batch(usernames)

        if results:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            json_path = f"batch_results_{timestamp}.json"
            csv_path = f"batch_results_{timestamp}.csv"

            save_results_json(results, json_path)
            save_results_csv(results, csv_path)

            print(f"\nDone. {len(results)} succeeded, {len(failed)} failed.")
            print(f"Saved to: {json_path}")
            print(f"Saved to: {csv_path}")
        else:
            print("\nNo results to save.")