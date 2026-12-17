import time
import logging
import requests
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

BASE = "http://localhost:8111"

ENDPOINTS = {
    "state"      : f"{BASE}/state",
    "indicators" : f"{BASE}/indicators",
    "hudmsg"     : f"{BASE}/hudmsg",
    "gamechat"   : f"{BASE}/gamechat",
    "map_info"   : f"{BASE}/map_info.json",
}


@dataclass
class MatchState:
    """Live match state snapshot."""
    valid:          bool
    mission:        str
    mission_type:   str
    aircraft_name:  str
    crew_total_exp:  int
    kills:          int
    deaths:         int
    raw:            Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid"         : self.valid,
            "mission"       : self.mission,
            "mission_type"  : self.mission_type,
            "aircraft_name" : self.aircraft_name,
            "crew_total_exp": self.crew_total_exp,
            "kills"         : self.kills,
            "deaths"        : self.deaths,
        }


@dataclass
class Indicators:
    speed_kmh:      float
    altitude_m:     float
    throttle_pct:   float
    fuel_pct:       float
    raw:            Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "speed_kmh"   : self.speed_kmh,
            "altitude_m"  : self.altitude_m,
            "throttle_pct": self.throttle_pct,
            "fuel_pct"    : self.fuel_pct,
        }


@dataclass
class KillEvent:
    msg:    str
    sender: str
    enemy:  bool
    mode:   str


# ---------------------------------------------------------------------------
# Main API class
# ---------------------------------------------------------------------------
class LocalAPI:
    def __init__(self, timeout: int = 3):
        self.timeout = timeout
        self._session = requests.Session()

    def is_running(self) -> bool:
        """Return True if War Thunder is running and the API is reachable."""
        try:
            r = self._session.get(ENDPOINTS["state"], timeout=self.timeout)
            return r.status_code == 200
        except requests.ConnectionError:
            return False

    # ------------------------------------------------------------------
    # Endpoints
    # ------------------------------------------------------------------
    def get_state(self) -> Optional[MatchState]:
        data = self._get(ENDPOINTS["state"])
        if not data:
            return None

        return MatchState(
            valid          = data.get("valid", False),
            mission        = data.get("mission", ""),
            mission_type   = data.get("mission_type", ""),
            aircraft_name  = data.get("aircraft_name", ""),
            crew_total_exp = data.get("crew_total_exp", 0),
            kills          = data.get("kills", 0),
            deaths         = data.get("deaths", 0),
            raw            = data,
        )

    def get_indicators(self) -> Optional[Indicators]:
        data = self._get(ENDPOINTS["indicators"])
        if not data:
            return None

        return Indicators(
            speed_kmh    = data.get("speed", 0.0),
            altitude_m   = data.get("altitude_10", 0.0),
            throttle_pct = data.get("throttle_1", 0.0),
            fuel_pct     = data.get("fuel", 0.0),
            raw          = data,
        )

    def get_kill_feed(self) -> List[KillEvent]:
        data = self._get(ENDPOINTS["hudmsg"])
        if not data:
            return []

        events = []
        for item in data.get("events", []):
            events.append(KillEvent(
                msg    = item.get("msg", ""),
                sender = item.get("sender", ""),
                enemy  = item.get("enemy", False),
                mode   = item.get("mode", ""),
            ))
        return events

    def get_map_info(self) -> Optional[Dict[str, Any]]:
        return self._get(ENDPOINTS["map_info"])
    def _get(self, url: str) -> Optional[Dict[str, Any]]:
        try:
            r = self._session.get(url, timeout=self.timeout)
            if r.status_code == 200:
                return r.json()
            return None
        except (requests.ConnectionError, requests.Timeout):
            return None
        except Exception as exc:
            logger.warning("LocalAPI error for %s: %s", url, exc)
            return None
        
def stream_live(interval: float = 1.0):
    api = LocalAPI()

    print("Checking if War Thunder is running...")
    if not api.is_running():
        print("War Thunder is NOT running or not in a match.")
        print("Start War Thunder and enter a match, then run this again.")
        return

    print("War Thunder detected! Streaming live data (Ctrl+C to stop)...\n")

    try:
        while True:
            state      = api.get_state()
            indicators = api.get_indicators()
            kills      = api.get_kill_feed()

            print("\033[2J\033[H", end="")          # clear terminal

            if state:
                print(f"Mission    : {state.mission}")
                print(f"Vehicle    : {state.aircraft_name}")
                print(f"Kills      : {state.kills}")
                print(f"Deaths     : {state.deaths}")

            if indicators:
                print(f"Speed      : {indicators.speed_kmh:.0f} km/h")
                print(f"Altitude   : {indicators.altitude_m:.0f} m")
                print(f"Throttle   : {indicators.throttle_pct:.0f}%")
                print(f"Fuel       : {indicators.fuel_pct:.0f}%")

            if kills:
                print(f"\nRecent events ({len(kills)}):")
                for e in kills[-5:]:
                    print(f"  {e.msg}")

            time.sleep(interval)

    except KeyboardInterrupt:
        print("\nStopped.")
        
if __name__ == "__main__":
    stream_live()