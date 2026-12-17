import re
import time
import logging
from datetime import datetime
from dataclasses import dataclass, field
from typing import List, Optional
from chrome_version import version

from bs4 import BeautifulSoup
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))

import db

logger = logging.getLogger(__name__)

TOURNAMENT_REPLAY_URL = "https://warthunder.com/en/tournament/replay/{match_id}"
HIDE_WINDOW = False  # keep visible — Cloudflare fights headless


@dataclass
class ReplayTeamMember:
    username    : str
    account_id  : str


@dataclass
class ReplayMatch:
    match_id    : str
    mission     : str
    played_at   : str
    duration    : str
    team_one    : List[ReplayTeamMember] = field(default_factory=list)
    team_two    : List[ReplayTeamMember] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "match_id"  : self.match_id,
            "mission"   : self.mission,
            "played_at" : self.played_at,
            "duration"  : self.duration,
            "team_one"  : [vars(m) for m in self.team_one],
            "team_two"  : [vars(m) for m in self.team_two],
        }


class ReplaysScraper:

    def __init__(self):
        self.driver = self._build_driver()

    @staticmethod
    def _build_driver():
        options = uc.ChromeOptions()
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1920,1080")
        if HIDE_WINDOW:
            options.add_argument("--window-position=-2400,-2400")
        # version_main=None lets undetected-chromedriver auto-detect
        # whatever Chrome version is actually installed, instead of
        # demanding a hardcoded version that breaks every time Chrome
        # auto-updates itself.
        return uc.Chrome(options=options, version_main=version)

    def _parse_member(self, li) -> ReplayTeamMember:
        name_link = li.select_one("[class*='resultItemNames__name_'] a")
        id_div    = li.select_one("[class*='resultItemNames__nameId_']")

        username = name_link.get_text(strip=True) if name_link else "unknown"

        id_text = id_div.get_text(strip=True) if id_div else ""
        id_match = re.search(r"(\d+)", id_text)
        account_id = id_match.group(1) if id_match else ""

        return ReplayTeamMember(username=username, account_id=account_id)

    def _parse_rosters(self, soup: BeautifulSoup):
        lists = soup.select("ul[class*='resultItemNames__list_']")

        team_one = []
        team_two = []

        if len(lists) > 0:
            team_one = [self._parse_member(li) for li in lists[0].select("li[class*='resultItemNames__item_']")]
        if len(lists) > 1:
            team_two = [self._parse_member(li) for li in lists[1].select("li[class*='resultItemNames__item_']")]

        return team_one, team_two

    def get_replay(self, match_id: str) -> ReplayMatch:
        match_id = str(match_id).strip()
        if not match_id:
            raise ValueError("Match ID cannot be empty.")

        url = TOURNAMENT_REPLAY_URL.format(match_id=match_id)
        print(f"  Loading replay {match_id}...")

        self.driver.get(url)

        try:
            WebDriverWait(self.driver, 30).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "[class*='resultItemNames__list_']")
                )
            )
        except Exception:
            raise LookupError(
                f"Replay '{match_id}' not found, or the page took too long to load."
            )

        time.sleep(1)

        soup = BeautifulSoup(self.driver.page_source, "html.parser")

        mission = ""
        mission_el = soup.select_one("h1, [class*='missionName']")
        if mission_el:
            mission = mission_el.get_text(strip=True)

        team_one, team_two = self._parse_rosters(soup)

        return ReplayMatch(
            match_id   = match_id,
            mission    = mission,
            played_at  = "",
            duration   = "",
            team_one   = team_one,
            team_two   = team_two,
        )

    def close(self):
        self.driver.quit()


if __name__ == "__main__":
    print("Welcome to WT Replay Roster Fetcher")
    match_id = input("Match/Replay ID: ").strip()

    scraper = ReplaysScraper()

    try:
        result = scraper.get_replay(match_id)
        print(f"\nMission  : {result.mission}")
        print(f"\nTeam 1 ({len(result.team_one)} players):")
        for m in result.team_one:
            print(f"  {m.username:<24s} ID {m.account_id}")
        print(f"\nTeam 2 ({len(result.team_two)} players):")
        for m in result.team_two:
            print(f"  {m.username:<24s} ID {m.account_id}")

        import chart_generator

        card = chart_generator.build_replay_roster_card(
            mission=result.mission or "Unknown mission",
            team_one_name="Team 1",
            team_two_name="Team 2",
            team_one=[(m.username, m.account_id) for m in result.team_one],
            team_two=[(m.username, m.account_id) for m in result.team_two],
        )
        with open("test_aar_output.png", "wb") as f:
            f.write(card.fp.read())
        print("Saved test_aar_output.png — open it to check the layout")

    except (LookupError, RuntimeError) as e:
        print(f"Error: {e}")
    finally:
        scraper.close()