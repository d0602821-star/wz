"""Single-threaded Windows hotkeys and active runtime clock."""
import ctypes
from ctypes import wintypes
from contextlib import contextmanager
import time

START, PAUSE, RESUME, STOP = range(1, 5)
WM_HOTKEY = 0x0312


@contextmanager
def hotkeys(keys=(6, 7, 8, 9)):
    api = ctypes.WinDLL("user32", use_last_error=True)
    registered = []
    msg = wintypes.MSG()

    def poll():
        if api.PeekMessageW(ctypes.byref(msg), None, WM_HOTKEY, WM_HOTKEY, 1):
            return msg.wParam
        return None

    try:
        for key, number in enumerate(keys, 1):
            # MOD_NOREPEAT | MOD_CONTROL | MOD_ALT
            if not api.RegisterHotKey(None, key, 0x4003, 0x6F + number):
                raise OSError(ctypes.get_last_error(), f"Cannot register Ctrl+Alt+F{number}")
            registered.append(key)
        yield poll
    finally:
        for key in registered:
            api.UnregisterHotKey(None, key)


class Interrupted(Exception):
    """Cancel the current action and return to the session loop."""


def hms(seconds):
    hours, rest = divmod(int(seconds), 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}"


class Session:
    def __init__(self, poll, limit=0):
        self.poll = poll
        self.limit = limit
        self.state = "Ready"
        self.total = 0
        self.since = None
        self.last = None

    def elapsed(self):
        if self.since is None:
            return self.total
        return self.total + time.monotonic() - self.since

    def freeze(self, state):
        self.total = self.elapsed()
        self.since = None
        self.state = state

    def check(self):
        while self.state not in ("Stopped", "Time up"):
            if self.limit and self.elapsed() >= self.limit:
                self.freeze("Time up")
                break
            key = self.poll()
            if key is None:
                break
            if key == STOP:
                self.freeze("Stopped")
            elif key == PAUSE and self.state == "Running":
                self.freeze("Paused")
                break
            elif (key, self.state) in ((START, "Ready"), (RESUME, "Paused")):
                self.state = "Running"
                self.since = time.monotonic()

    def display(self):
        seconds = int(self.elapsed())
        if self.last != (self.state, seconds):
            self.last = self.state, seconds
            limit = f" / {hms(self.limit)}" if self.limit else ""
            print(f"\r{self.state}  {hms(seconds)}{limit}     ", end="", flush=True)

    def wait(self, duration):
        end = time.monotonic() + duration
        while True:
            self.check()
            if self.state != "Running":
                raise Interrupted
            self.display()
            remaining = end - time.monotonic()
            if remaining <= 0:
                return
            time.sleep(min(0.01, remaining))

    def run(self, cycle):
        while True:
            self.check()
            self.display()
            if self.state in ("Stopped", "Time up"):
                print()
                return
            if self.state == "Running":
                try:
                    cycle()
                except Interrupted:
                    pass
            else:
                time.sleep(0.01)
