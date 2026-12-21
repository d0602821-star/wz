import ctypes as c
from ctypes import wintypes as w
import time
from PIL import ImageGrab, ImageChops, ImageStat

u = c.windll.user32
u.GetForegroundWindow.restype = w.HWND
u.GetClientRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
u.ClientToScreen.argtypes = [w.HWND, c.POINTER(w.POINT)]
u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, c.c_int]


def window():
    hwnd = u.GetForegroundWindow()
    title = c.create_unicode_buffer(512)
    origin, rect = w.POINT(), w.RECT()
    if not (hwnd and u.GetWindowTextW(hwnd, title, 512)
            and u.GetClientRect(hwnd, c.byref(rect))
            and u.ClientToScreen(hwnd, c.byref(origin))):
        return None, None, None
    return (title.value.replace("\u200b", ""), rect.right, rect.bottom), origin.x, origin.y


def sample(x, y):
    return ImageGrab.grab((x-48, y-14, x+48, y+14), all_screens=True).convert("RGB")


def capture(menu=False):
    identity, left, top = window()
    pt = w.POINT()
    if not identity or not u.GetCursorPos(c.byref(pt)):
        raise ValueError("Нет активного окна")
    x, y = pt.x-left, pt.y-top
    if menu and identity[1:] == (1920, 1080) and abs(x-358) < 70 and abs(y-913) < 30:
        x, y = 358, 913
    if not (48 <= x <= identity[1]-48 and 14 <= y <= identity[2]-14):
        raise ValueError("Наведите курсор внутри игры, дальше от края")
    image = sample(left+x, top+y)
    validate(image)
    return identity, (x, y), image


def validate(image):
    if max(ImageStat.Stat(image).stddev) < 20:
        raise ValueError("Мало деталей. Выберите текст или контрастный значок")


def matches(a, b):
    return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3 < 16


class Gate:
    def __init__(self, identity, markers):
        self.identity = tuple(identity)
        self.markers = markers
        self.locked = False
        self.previous = None
        self.count = 0

    def decide(self, menu, hud):
        name = "menu" if menu and not hud else "hud" if hud and not menu else "unknown"
        self.count = self.count + 1 if name == self.previous else 1
        self.previous = name
        if self.count >= 2:
            if name == "hud":
                self.locked = False
                return "play"
            if name == "menu" and not self.locked:
                return "click"
        return "wait"

    def read(self):
        identity, left, top = window()
        if identity != self.identity:
            self.decide(False, False)
            return "focus"
        flags = [matches(sample(left+x, top+y), image)
                 for (x, y), image in self.markers]
        return self.decide(*flags)

    def click(self):
        original = window()
        if original[0] != self.identity or self.read() != "click":
            return False
        (x, y), _ = self.markers[0]
        if not u.SetCursorPos(original[1]+x, original[2]+y):
            raise OSError("Не удалось переместить курсор")
        if window() != original:
            return False
        try:
            u.mouse_event(2, 0, 0, 0, 0)
            time.sleep(0.04)
        finally:
            u.mouse_event(4, 0, 0, 0, 0)
        self.locked = True
        return True
