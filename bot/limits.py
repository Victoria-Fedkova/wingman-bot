import time
from collections.abc import Callable
from collections import defaultdict, deque


class RateLimiter:
    """Sliding-window limit of `limit` events per `window` seconds for each key."""

    def __init__(self, limit: int, window: float = 3600, clock: Callable[[], float] = time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self._events: defaultdict[int, deque[float]] = defaultdict(deque)
        self._last_sweep = clock()

    def allow(self, key: int) -> bool:
        now = self.clock()
        self._sweep(now)
        q = self._events[key]
        while q and now - q[0] >= self.window:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True

    @property
    def tracked_keys(self) -> int:
        """How many users are currently remembered (for tests and monitoring)."""
        return len(self._events)

    def _sweep(self, now: float) -> None:
        """Once per window, forget users with no events in it, so memory stays bounded."""
        if now - self._last_sweep < self.window:
            return
        self._last_sweep = now
        for key in [k for k, q in self._events.items() if not q or now - q[-1] >= self.window]:
            del self._events[key]
