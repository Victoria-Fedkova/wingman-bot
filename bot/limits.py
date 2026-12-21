import time
from collections import defaultdict, deque


class RateLimiter:
    """Sliding-window limit of `limit` events per `window` seconds for each key."""

    def __init__(self, limit: int, window: float = 3600, clock=time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self._events: dict[int, deque] = defaultdict(deque)

    def allow(self, key: int) -> bool:
        now = self.clock()
        q = self._events[key]
        while q and now - q[0] >= self.window:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True
