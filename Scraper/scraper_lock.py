import threading

player_scrape_lock   = threading.Lock()
squadron_scrape_lock = threading.Lock()

player_queue_depth   = 0
squadron_queue_depth = 0
_counter_lock        = threading.Lock()


def enter_queue(kind: str) -> int:
    """kind is 'player' or 'squadron'. Returns position in queue (0 = runs now)."""
    global player_queue_depth, squadron_queue_depth
    with _counter_lock:
        if kind == "player":
            position = player_queue_depth
            player_queue_depth += 1
        else:
            position = squadron_queue_depth
            squadron_queue_depth += 1
        return position


def leave_queue(kind: str):
    global player_queue_depth, squadron_queue_depth
    with _counter_lock:
        if kind == "player":
            player_queue_depth = max(0, player_queue_depth - 1)
        else:
            squadron_queue_depth = max(0, squadron_queue_depth - 1)


def queue_depth(kind: str) -> int:
    with _counter_lock:
        return player_queue_depth if kind == "player" else squadron_queue_depth