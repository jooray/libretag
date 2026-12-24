"""An event loop on virtual time: a sleep moves the clock instead of waiting, so the bridge tests measure the bridge and
not the load of the machine. Executor jobs run inline (the fake radios start and close at once)."""
import asyncio
import selectors


class _Selector(selectors.DefaultSelector):
    """Never waits: an idle loop jumps to its next timer."""

    now = 0.0

    def select(self, timeout=None):
        events = super().select(0)
        if not events and timeout is None:
            raise RuntimeError("deadlock: nothing is scheduled")
        if not events and timeout > 0:
            self.now += timeout
        return events


class VirtualLoop(asyncio.SelectorEventLoop):
    def __init__(self):
        self._virtual = _Selector()
        super().__init__(self._virtual)

    def time(self):
        return self._virtual.now

    def run_in_executor(self, executor, func, *args):
        f = self.create_future()
        try:
            f.set_result(func(*args))
        except Exception as e:  # noqa: BLE001
            f.set_exception(e)
        return f


def run(coro):
    with asyncio.Runner(loop_factory=VirtualLoop) as r:
        return r.run(coro)
