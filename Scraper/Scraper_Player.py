import re
import time
import logging
from datetime import datetime
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple
from Scraper import scraper_lock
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
from Scraper.scraper_lock import player_scrape_lock

logger = logging.getLogger(__name__)

SELECTORS = {
    "nick"    : "li.user-profile__data-nick",
    "level"   : "li.user-profile__data-item",
    "stat_row": "ul.user-stat__list.arcadeFightTab.is-visible",
}

BASE_URL    = "https://warthunder.com/en/community/userinfo/"
REQUEST_DELAY = 5.0


@dataclass
class Playerdata:

    username        : str
    level           : int
    total_battles   : int
    total_victories : int
    win_rate        : float
    profile_url     : str
    scraped_at      : datetime

    air_kills       : Optional[int] = None
    ground_kills    : Optional[int] = None
    naval_kills     : Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "username"        : self.username,
            "level"           : self.level,
            "total_battles"   : self.total_battles,
            "total_victories" : self.total_victories,
            "win_rate"        : self.win_rate,
            "profile_url"     : self.profile_url,
            "scraped_at"      : self.scraped_at.isoformat(),
            "air_kills"       : self.air_kills,
            "ground_kills"    : self.ground_kills,
            "naval_kills"     : self.naval_kills,
        }


class PlayerScraper:

    def __init__(self):
        self.driver = self._build_driver()

    @staticmethod
    def _build_driver():
        options = uc.ChromeOptions()
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1920,1080")
        return uc.Chrome(options=options, version_main=version)

    @staticmethod
    def _to_int(text: str) -> int:
        if not text:
            return 0
        digits = re.sub(r"[^\d]", "", text)
        return int(digits) if digits else 0

    @staticmethod
    def _win_rate(victories: int, battles: int) -> float:
        if battles <= 0:
            return 0.0
        return round((victories / battles) * 100, 2)

    def _parse_level(self, soup: BeautifulSoup) -> int:
        for item in soup.select(SELECTORS["level"]):
            text = item.text.strip()
            if "Level" in text:
                return self._to_int(text)
        return 0

    def _parse_stats(self, soup: BeautifulSoup) -> Tuple[int, int, Optional[int], Optional[int], Optional[int]]:
        rows = soup.select(SELECTORS["stat_row"])
        if not rows:
            return 0, 0, None, None, None

        items = rows[0].select("li.user-stat__list-item")
        # items[0] = "Arcade battles" label, [1]=victories, [2]=battles,
        # [3]=win ratio%, [4]=deaths, [5]=lions, [6]=playtime,
        # [7]=air kills, [8]=ground kills, [9]=naval kills
        def get(i):
            if len(items) > i:
                t = items[i].text.strip()
                return None if t == "N/A" else self._to_int(t)
            return None

        victories    = get(1) or 0
        battles      = get(2) or 0
        air_kills    = get(7)
        ground_kills = get(8)
        naval_kills  = get(9)

        return victories, battles, air_kills, ground_kills, naval_kills

    def scrape(self, username: str) -> Playerdata:
        username = username.strip()
        if not username:
            raise ValueError("Username cannot be empty.")

        url = f"{BASE_URL}?nick={username}"
        print(f"  Loading profile for '{username}'...")
        print("  (A Chrome window will open — do not close it)")

        self.driver.get(url)

        try:
            WebDriverWait(self.driver, 30).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, SELECTORS["nick"])
                )
            )
        except Exception:
            raise LookupError(
                f"Profile for '{username}' not found, set to private, "
                "or Cloudflare did not pass in time."
            )

        time.sleep(2)

        soup = BeautifulSoup(self.driver.page_source, "html.parser")

        level                                         = self._parse_level(soup)
        victories, battles, air_k, ground_k, naval_k = self._parse_stats(soup)

        print(f"  Done. Waiting {REQUEST_DELAY}s before next request...")
        time.sleep(REQUEST_DELAY)

        result = Playerdata(
            username        = username,
            level           = level,
            total_battles   = battles,
            total_victories = victories,
            win_rate        = self._win_rate(victories, battles),
            profile_url     = url,
            scraped_at      = datetime.now(),
            air_kills       = air_k,
            ground_kills    = ground_k,
            naval_kills     = naval_k,
        )

        db.upsert_player(result.to_dict())

        return result

    def close(self):
        self.driver.quit()

_scraper = None 


def get_player_info(username):
    global _scraper

    scraper_lock.enter_queue("player")
    try:
        with player_scrape_lock:
            if _scraper is None:
                _scraper = PlayerScraper()
            return _scraper.scrape(username)
    finally:
        scraper_lock.leave_queue("player")

if __name__ == "__main__":
    db.init_db()

    print("Welcome to WT Player Searcher")
    username = input("What is the Player's Username: ")

    scraper = PlayerScraper()

    try:
        data = scraper.scrape(username)
        print(f"\nUsername   : {data.username}")
        print(f"Level      : {data.level}")
        print(f"Battles    : {data.total_battles:,}")
        print(f"Victories  : {data.total_victories:,}")
        print(f"Win Rate   : {data.win_rate}%")
        if data.air_kills    is not None: print(f"Air Kills  : {data.air_kills:,}")
        if data.ground_kills is not None: print(f"Grnd Kills : {data.ground_kills:,}")
        if data.naval_kills  is not None: print(f"Naval Kills: {data.naval_kills:,}")
        print(f"Profile    : {data.profile_url}")
    except (LookupError, RuntimeError) as e:
        print(f"Error: {e}")
    finally:
        scraper.close()