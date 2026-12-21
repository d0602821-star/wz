import json
import os
import queue
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox
from PIL import Image
from controller_gui import Controller
from session_control import Session, Interrupted, START, STOP, PAUSE, RESUME, hotkeys, hms
from match_gate import Gate, capture, window, matches, u

HOME = Path(os.environ["LOCALAPPDATA"]) / "WZPanel"
HOME.mkdir(exist_ok=True)
FILE = HOME / "settings.json"
ACTIONS = dict(human_like_scan="Обзор", combat_sequence="Стрельба",
               jump_and_move="Прыжок", tactical_movement="Проверка направлений",
               natural_movement_sequence="Движение")
NAMES = ["Старт", "Пауза", "Продолжить", "Стоп"]
BG, CARD, FG, DIM, GREEN = "#101722", "#1b2636", "#f0f5ff", "#a9bdd3", "#66e3bb"


class Worker(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.commands = queue.Queue()
        self.events = queue.Queue()
        self.quit = threading.Event()
        self.keys = None
        self.ctx = None
        self.pad = None
        self.session = Session(self.poll)
        self.session.display = lambda: None
        self.last = None
        self.gate = None
        self.blocked = False

    def emit(self, kind, value):
        self.events.put((kind, value))

    def configure(self, keys, minutes, gate):
        if self.ctx:
            self.ctx.__exit__(None, None, None)
        self.ctx = None
        self.keys = None
        ctx = hotkeys(keys)
        self.keyboard = ctx.__enter__()
        self.ctx = ctx
        self.minutes, self.gate = minutes, gate
        self.keys = keys

    def poll(self):
        if self.quit.is_set():
            return STOP
        try:
            cmd = self.commands.get_nowait()
        except queue.Empty:
            cmd = self.keyboard() if self.ctx else None
        if isinstance(cmd, tuple):
            if self.session.state in ("Paused", "Running"):
                self.emit("error", "Остановите сеанс перед настройкой")
            else:
                try:
                    self.configure(*cmd)
                    self.emit("saved", self.keys)
                except Exception as exc:
                    self.emit("error", str(exc))
            return None
        if cmd == START and (self.blocked or not self.keys):
            return None
        return cmd

    def wait(self, seconds):
        end = time.monotonic() + seconds
        while True:
            self.session.wait(0)
            if self.gate and window()[0] != self.gate.identity:
                raise Interrupted
            now = time.monotonic()
            if self.gate and now >= self.next_read:
                if self.gate.read() != "play":
                    raise Interrupted
                self.next_read = time.monotonic() + .3
            if now >= end:
                return
            time.sleep(min(.01, end-now))

    def status(self, name):
        if name != self.last:
            self.emit("state", name)
            self.last = name

    def cycle(self):
        s = self.session
        s.check()
        if s.state in ("Time up", "Stopped"):
            self.finish("Время истекло" if s.state == "Time up" else "Остановлено")
            return
        if s.state != "Running":
            if s.state == "Paused":
                self.status("Пауза")
            time.sleep(.015)
            return
        if self.pad is None:
            import vgamepad as vg
            self.pad = Controller(vg.VX360Gamepad(), vg.XUSB_BUTTON.XUSB_GAMEPAD_A, self.wait)
            self.pad.reset()
            self.emit("pad", "Подключён • Xbox 360")
            s.limit = self.minutes * 60
            s.wait(0)
        if self.gate:
            mode = self.gate.read()
            s.wait(0)
            if mode != "play":
                self.status("Ожидание окна игры" if mode == "focus" else "Ожидание матча")
                if mode == "click" and self.gate.click():
                    self.emit("log", "Нажата кнопка «Искать бой»")
                s.wait(.35)
                return
            self.next_read = time.monotonic() + .3
        self.status("В матче" if self.gate else "Работает")
        self.pad.cycle(lambda action: self.emit("log", ACTIONS[action]))

    def finish(self, label):
        if self.pad:
            try:
                self.pad.reset()
            except Exception as exc:
                self.emit("log", str(exc))
            self.pad = None
        if self.gate:
            self.gate.locked = False
            self.gate.decide(False, False)
        self.emit("pad", "Отключён")
        self.status(label)
        self.emit("end", hms(self.session.elapsed()))
        self.session = Session(self.poll)
        self.session.display = lambda: None

    def run(self):
        try:
            while not self.quit.is_set():
                try:
                    self.cycle()
                except Interrupted:
                    pass
                except Exception as exc:
                    self.finish("Ошибка")
                    self.emit("log", str(exc) or type(exc).__name__)
        finally:
            self.finish("Закрытие")
            if self.ctx:
                self.ctx.__exit__(None, None, None)


def label(parent, title, size=10, color=FG, bold=False):
    return tk.Label(parent, text=title, bg=parent["bg"], fg=color,
                    font=("Segoe UI", size, "bold" if bold else "normal"))


def button(parent, title, fn, color="#31445c"):
    return tk.Button(parent, text=title, command=fn, relief="flat", bg=color,
                     fg="white", activebackground="#42607a", activeforeground="white",
                     font=("Segoe UI", 10, "bold"), cursor="hand2", padx=10, pady=5)


def row(parent, bg=CARD):
    f = tk.Frame(parent, bg=bg)
    f.pack(fill="x", pady=4)
    return f


class Panel:
    def __init__(self, root):
        self.root = root
        root.title("WZ  /  Панель управления")
        root.configure(bg=BG, padx=20, pady=12)
        root.minsize(740, 580)
        self.worker = Worker()
        self.worker.start()
        self.active = self.busy = False
        try:
            self.cfg = json.loads(FILE.read_text(encoding="utf8"))
        except (OSError, ValueError):
            self.cfg = {}
        header = row(root, BG)
        label(header, "WZ   /   Управление", 17, FG, True).pack(side="left")
        self.pad = label(header, "Геймпад • Отключён", 10, DIM)
        self.pad.pack(side="right")
        top = row(root)
        top.configure(padx=14, pady=7)
        self.status = label(top, "Готово", 14, GREEN, True)
        self.status.pack(side="left")
        self.clock = label(top, "00:00:00", 19, FG, True)
        self.clock.pack(side="right")
        bar = row(root, BG)
        self.buttons = []
        for i, name in enumerate(NAMES):
            b = button(bar, name, lambda n=i+1: self.worker.commands.put(n),
                       ["#13765f", "#324760", "#324760", "#aa4051"][i])
            b.pack(side="left", expand=True, fill="x", padx=2)
            self.buttons.append(b)
        settings = row(root)
        settings.configure(padx=12, pady=6)
        r = row(settings)
        label(r, "Лимит, мин  •  0 без ограничения", 10, DIM).pack(side="left")
        self.minutes = tk.StringVar(value=str(self.cfg.get("minutes", 0)))
        ttk.Entry(r, width=7, textvariable=self.minutes).pack(side="left", padx=10)
        button(r, "Применить настройки", self.apply, "#28619a").pack(side="right")
        r = row(settings)
        label(r, "Ctrl + Alt +", 10, GREEN, True).pack(side="left")
        self.keys = []
        for name, key in zip(NAMES, self.cfg.get("keys", [6, 7, 8, 9])):
            label(r, name).pack(side="left", padx=(12, 4))
            box = ttk.Combobox(r, width=4, state="readonly",
                               values=[f"F{i}" for i in range(1, 12)])
            box.set(f"F{key}")
            box.pack(side="left")
            self.keys.append(box)
        r = row(settings)
        self.auto = tk.BooleanVar(value=self.cfg.get("auto", False))
        self.auto.trace_add("write", self.dirty)
        tk.Checkbutton(r, text="Автопоиск боя", variable=self.auto, bg=CARD, fg=FG,
                       selectcolor=BG, activebackground=CARD, activeforeground=FG,
                       font=("Segoe UI", 10, "bold")).pack(side="left")
        self.samples = []
        for index, name in enumerate(["1. Искать бой", "2. В матче"]):
            b = button(r, name, lambda i=index: self.record(i))
            b.pack(side="left", padx=6)
            self.samples.append(b)
        button(r, "Инструкция", self.help).pack(side="right")
        self.note = label(settings, "Настройки применяются до старта сеанса", 10, DIM)
        self.note.pack(anchor="w")
        r = row(root, BG)
        label(r, "Журнал действий", 12, FG, True).pack(side="left")
        button(r, "Очистить", self.clear).pack(side="right")
        self.log = tk.Text(root, bg=CARD, fg=FG, font=("Consolas", 10), height=7,
                           padx=10, pady=8, relief="flat", state="disabled", wrap="word")
        scroll = ttk.Scrollbar(root, command=self.log.yview)
        scroll.pack(side="right", fill="y")
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(fill="both", expand=True)
        self.limit = 0
        self.minutes.trace_add("write", self.dirty)
        for box in self.keys:
            box.bind("<<ComboboxSelected>>", self.dirty)
        self.apply()
        self.tick()
        root.protocol("WM_DELETE_WINDOW", self.close)

    def dirty(self, *_):
        self.worker.blocked = True
        self.note.config(text="Нажмите «Применить настройки» до следующего запуска")

    def help(self):
        messagebox.showinfo("Настройка матча",
            "До запуска нажмите «1. Искать бой». За 6 секунд переключитесь в игру и "
            "наведите курсор на центр текста кнопки (358, 913 при 1920×1080). "
            "Не нажимайте её до снимка.\n\nВойдите в матч вручную. Нажмите «2. В матче» "
            "и за 6 секунд наведите курсор на постоянный значок, видимый только в бою. "
            "Оба снимка требуют одинакового размера окна.\n\nВключите автопоиск и примените настройки. "
            "Без него команды отправляются сразу после старта. Стоп прерывает сеанс.")

    def clear(self):
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")

    def write(self, text):
        self.log.config(state="normal")
        self.log.insert("end", time.strftime("%H:%M:%S   ") + text + "\n")
        if int(self.log.index("end").split(".")[0]) > 502:
            self.log.delete("1.0", "2.0")
        self.log.see("end")
        self.log.config(state="disabled")

    def record(self, i):
        if self.active or self.busy:
            return
        self.busy = self.worker.blocked = True
        self.note.config(text="Снимок через 6 секунд. Переключитесь в игру и наведите курсор.")
        self.root.after(6000, lambda: self.save_sample(i))

    def save_sample(self, i):
        try:
            identity, point, image = capture(menu=i == 0)
            if "call of duty" not in identity[0].replace("\u200b", "").lower():
                raise ValueError("Активируйте окно Call of Duty")
            image.save(HOME / f"{i}.png")
            self.cfg[str(i)] = [identity, point]
            self.store()
            self.write(f"Образец {i+1} сохранён • {point}")
            self.note.config(text="Образец записан. После записи обоих нажмите «Применить настройки».")
        except Exception as exc:
            self.write(str(exc))
            self.note.config(text="Не удалось записать образец. См. журнал.")
        finally:
            self.busy = False

    def store(self):
        FILE.write_text(json.dumps(self.cfg), encoding="utf8")
        for i, b in enumerate(self.samples):
            b.config(bg="#13765f" if str(i) in self.cfg else "#31445c")

    def apply(self):
        if self.active or self.busy:
            self.write("Сначала завершите сеанс или запись образца")
            return
        self.worker.blocked = True
        try:
            keys = [int(box.get()[1:]) for box in self.keys]
            minutes = int(self.minutes.get())
            if not 0 <= minutes <= 99999 or len(set(keys)) != 4:
                raise ValueError("Нужны разные клавиши и лимит 0–99999 минут")
            gate = None
            if self.auto.get():
                if "0" not in self.cfg or "1" not in self.cfg:
                    raise ValueError("Запишите оба образца по инструкции")
                a, b = self.cfg["0"], self.cfg["1"]
                markers = [(p[1], Image.open(HOME / f"{i}.png").convert("RGB"))
                           for i, p in enumerate((a, b))]
                if a[0] != b[0] or matches(markers[0][1], markers[1][1]):
                    raise ValueError("Проверьте размер окна и различие образцов")
                gate = Gate(a[0], markers)
            self.pending = dict(keys=keys, minutes=minutes, auto=self.auto.get())
            self.busy = True
            self.worker.commands.put((keys, minutes, gate))
        except Exception as exc:
            self.write(str(exc))
            self.note.config(text="Настройки не применены. См. журнал.")

    def tick(self):
        while not self.worker.events.empty():
            kind, value = self.worker.events.get()
            if kind in ("saved", "error"):
                self.busy = False
            if kind == "saved":
                self.worker.blocked = False
                self.cfg.update(self.pending)
                self.limit = self.cfg["minutes"]
                self.store()
                for b, name, key in zip(self.buttons, NAMES, value):
                    b.config(text=f"{name}   F{key}")
                mode = "Автопоиск" if self.cfg["auto"] else "Без распознавания • действия сразу после старта"
                self.note.config(text=f"{mode}   |   Лимит: {self.limit or 'нет'}")
                self.write("Настройки сохранены • " + mode)
            elif kind == "end":
                self.active = False
                self.clock.config(text=value)
            else:
                if kind == "state":
                    self.status.config(text=value)
                    self.active = True
                elif kind == "pad":
                    self.pad.config(text="Геймпад • " + value)
                elif kind == "error":
                    self.note.config(text="Горячие клавиши не применены. Проверьте журнал.")
                self.write(value)
        if self.active:
            elapsed = self.worker.session.elapsed()
            self.clock.config(text=hms(elapsed) + (f" / {hms(self.limit*60)}" if self.limit else ""))
        self.buttons[0].config(state="disabled" if self.active or self.busy or self.worker.blocked or not self.worker.keys else "normal")
        self.root.after(75, self.tick)

    def close(self):
        self.worker.quit.set()
        if self.worker.is_alive():
            self.root.after(40, self.close)
        else:
            self.root.destroy()


if __name__ == "__main__":
    u.SetProcessDPIAware()
    root = tk.Tk()
    panel = Panel(root)
    root.mainloop()
