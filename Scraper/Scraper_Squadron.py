import re
import time
import logging
from datetime import datetime
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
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

from Scraper.scraper_lock import squadron_scrape_lock
import db
HEADLESS = True
#HEADLESS = False #For Debugging

logger = logging.getLogger(__name__)

BASE_URL     = "https://warthunder.com/en/community/claninfo/"
REQUEST_DELAY = 5.0


@dataclass
class MemberData:
    rank         : int
    username     : str
    clan_rating  : int
    activity     : int
    role         : str
    date_joined  : str


@dataclass
class SquadronData:
    name          : str
    tag           : str
    member_count  : int
    description   : str
    date_created  : str
    air_kills     : int
    ground_kills  : int
    deaths        : int
    flight_time   : str
    clan_rating   : int
    activity      : int
    members       : List[MemberData]
    profile_url   : str
    scraped_at    : datetime

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name"         : self.name,
            "tag"          : self.tag,
            "member_count" : self.member_count,
            "description"  : self.description,
            "date_created" : self.date_created,
            "air_kills"    : self.air_kills,
            "ground_kills" : self.ground_kills,
            "deaths"       : self.deaths,
            "flight_time"  : self.flight_time,
            "clan_rating"  : self.clan_rating,
            "activity"     : self.activity,
            "members"      : [vars(m) for m in self.members],
            "profile_url"  : self.profile_url,
            "scraped_at"   : self.scraped_at.isoformat(),
        }


class SquadronScraper:

    def __init__(self):
        self.driver = self._build_driver()

    @staticmethod
    def _build_driver():
        options = uc.ChromeOptions()
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1920,1080")
        if HEADLESS:
            options.add_argument("--headless=new")
        return uc.Chrome(options=options, version_main=version)

    @staticmethod
    def _to_int(text: str) -> int:
        if not text:
            return 0
        digits = re.sub(r"[^\d]", "", text)
        return int(digits) if digits else 0

    def _parse_header(self, soup: BeautifulSoup):
        title_el = soup.select_one("div.squadrons-info__title")
        full_title = title_el.text.strip() if title_el else ""

        tag_match = re.search(r"\[([^\]]+)\]", full_title)
        tag  = tag_match.group(1) if tag_match else ""
        name = re.sub(r"\[[^\]]+\]\s*", "", full_title).strip()

        count_el = soup.find(string=re.compile(r"Number of players"))
        if count_el:
            count_match = re.search(r"\d+", count_el)
            member_count = int(count_match.group()) if count_match else 0
        else:
            member_count = 0

        desc_el = soup.select_one("div.squadrons-info__description--full")
        description = desc_el.text.strip() if desc_el else ""

        date_el = soup.find(string=re.compile(r"date of creation"))
        date_created = ""
        if date_el:
            date_match = re.search(r"\d{2}\.\d{2}\.\d{4}", date_el)
            date_created = date_match.group() if date_match else ""

        return name, tag, member_count, description, date_created

    def _parse_stats(self, soup: BeautifulSoup):
        values = soup.select("ul.squadrons-stat__item:nth-of-type(2) li.squadrons-stat__item-value")
        air_kills    = self._to_int(values[1].text) if len(values) > 1 else 0
        ground_kills = self._to_int(values[2].text) if len(values) > 2 else 0
        deaths       = self._to_int(values[3].text) if len(values) > 3 else 0
        flight_time  = values[4].text.strip()        if len(values) > 4 else ""
        return air_kills, ground_kills, deaths, flight_time

    def _parse_rating(self, soup: BeautifulSoup):
        values = soup.select("div.squadrons-counter__value")
        clan_rating = self._to_int(values[0].text) if len(values) > 0 else 0
        activity    = self._to_int(values[1].text) if len(values) > 1 else 0
        return clan_rating, activity

    def _parse_members(self, soup: BeautifulSoup) -> List[MemberData]:
        members = []
        cells = soup.select("div.squadrons-members__grid-item")

        i = 0
        while i < len(cells):
            text = cells[i].text.strip()
            if re.fullmatch(r"\d+", text):
                try:
                    rank       = int(text)
                    username   = cells[i+1].get_text(strip=True)
                    rating     = self._to_int(cells[i+2].text)
                    activity   = self._to_int(cells[i+3].text)
                    role       = cells[i+4].text.strip()
                    joined     = cells[i+5].text.strip()
                    members.append(MemberData(rank, username, rating, activity, role, joined))
                    i += 6
                    continue
                except IndexError:
                    pass
            i += 1

        return members

    def scrape(self, squadron_name: str) -> SquadronData:
        squadron_name = squadron_name.strip()
        if not squadron_name:
            raise ValueError("Squadron name cannot be empty.")

        url = f"{BASE_URL}{squadron_name}"
        print(f"  Loading squadron profile for '{squadron_name}'...")
        print("  (A Chrome window will open — do not close it)")

        self.driver.get(url)

        try:
            WebDriverWait(self.driver, 30).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "div.squadrons-info__title")
                )
            )
        except Exception:
            raise LookupError(
                f"Squadron '{squadron_name}' not found or Cloudflare did not pass in time."
            )

        time.sleep(2)

        soup = BeautifulSoup(self.driver.page_source, "html.parser")

        name, tag, member_count, description, date_created = self._parse_header(soup)
        air_kills, ground_kills, deaths, flight_time        = self._parse_stats(soup)
        clan_rating, activity                               = self._parse_rating(soup)
        members                                             = self._parse_members(soup)

        print(f"  Done. Waiting {REQUEST_DELAY}s before next request...")
        time.sleep(REQUEST_DELAY)

        result = SquadronData(
            name         = name,
            tag          = tag,
            member_count = member_count,
            description  = description,
            date_created = date_created,
            air_kills    = air_kills,
            ground_kills = ground_kills,
            deaths       = deaths,
            flight_time  = flight_time,
            clan_rating  = clan_rating,
            activity     = activity,
            members      = members,
            profile_url  = url,
            scraped_at   = datetime.now(),
        )

        scraped_at_str = result.scraped_at.isoformat()

        old_squadron = db.get_squadron(result.name)
        old_members = db.get_squadron_members(result.name)
        old_usernames = {m["username"] for m in old_members}
        new_usernames = {m.username for m in result.members}

        db.upsert_squadron({
            "name"         : result.name,
            "tag"          : result.tag,
            "member_count" : result.member_count,
            "description"  : result.description,
            "date_created" : result.date_created,
            "air_kills"    : result.air_kills,
            "ground_kills" : result.ground_kills,
            "deaths"       : result.deaths,
            "flight_time"  : result.flight_time,
            "clan_rating"  : result.clan_rating,
            "activity"     : result.activity,
            "scraped_at"   : scraped_at_str,
        })

        db.upsert_squadron_members(
            squadron_name = result.name,
            members       = [vars(m) for m in result.members],
            scraped_at    = scraped_at_str,
        )

        for m in result.members:
            db.upsert_squadron_history(
                username      = m.username,
                squadron_name = result.name,
                squadron_tag  = result.tag,
                seen_at       = scraped_at_str,
            )

        joined = new_usernames - old_usernames
        left   = old_usernames - new_usernames
 
        old_by_date = {m["date_joined"]: m["username"] for m in old_members if m["username"] in left}
        new_by_date = {m.date_joined: m.username for m in result.members if m.username in joined}
 
        renamed = []
        for join_date, old_name in list(old_by_date.items()):
            if join_date in new_by_date:
                new_name = new_by_date[join_date]
                renamed.append((old_name, new_name))
                left.discard(old_name)
                joined.discard(new_name)
 
        tracking_lines = []
        if joined:
            tracking_lines.append(f"**Joined:** {', '.join(sorted(joined))}")
        if left:
            tracking_lines.append(f"**Left:** {', '.join(sorted(left))}")
        if renamed:
            rename_text = ", ".join(f"{old} → {new}" for old, new in renamed)
            tracking_lines.append(f"**Renamed:** {rename_text}")
            for old_name, new_name in renamed:
                db.record_name_change(result.name, old_name, new_name, scraped_at_str)
 
        if old_squadron is not None:
            rating_change = result.clan_rating - (old_squadron.get("clan_rating") or 0)
            if rating_change != 0:
                sign = "+" if rating_change > 0 else ""
                tracking_lines.append(f"**Clan Rating:** {sign}{rating_change} (now {result.clan_rating:,})")
 
        if tracking_lines:
            db.queue_notification(
                squadron_tag = result.tag,
                kind         = "tracking",
                title        = f"Squadron Update — {result.name}",
                body         = "\n".join(tracking_lines),
                )
 
        return result

    def close(self):
        self.driver.quit()

_scraper = None
  
def get_squadron_info(name: str):
    global _scraper

    scraper_lock.enter_queue("squadron")
    try:
        with squadron_scrape_lock:
            if _scraper is None:
                _scraper = SquadronScraper()
            return _scraper.scrape(name)
    finally:
        scraper_lock.leave_queue("squadron")


if __name__ == "__main__":
    db.init_db()

    print("Welcome to WT Squadron Searcher")
    squadron_name = input("What is the Squadron's Name: ")

    scraper = SquadronScraper()

    try:
        data = scraper.scrape(squadron_name)
        print(f"\nName         : {data.name}")
        print(f"Tag          : [{data.tag}]")
        print(f"Members      : {data.member_count}")
        print(f"Created      : {data.date_created}")
        print(f"Air Kills    : {data.air_kills:,}")
        print(f"Ground Kills : {data.ground_kills:,}")
        print(f"Deaths       : {data.deaths:,}")
        print(f"Flight Time  : {data.flight_time}")
        print(f"Clan Rating  : {data.clan_rating:,}")
        print(f"Activity     : {data.activity:,}")
        print(f"\nAll {len(data.members)} members:")
        for m in data.members:
            print(f"  #{m.rank} {m.username} | Rating: {m.clan_rating} | Activity: {m.activity} | {m.role}")
        print(f"\nProfile      : {data.profile_url}")
    except (LookupError, RuntimeError) as e:
        print(f"Error: {e}")
    finally:
        scraper.close()