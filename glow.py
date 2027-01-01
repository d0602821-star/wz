"""Raised controls for the WZ desktop panel."""
import time
import tkinter as tk
from tkinter import font, ttk
from PIL import ImageColor, Image, ImageDraw, ImageTk, ImageFilter, ImageChops


def theme(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    field = "#23344d"
    style.configure(".", background="#19273d", foreground="#e8eff9",
                    bordercolor="#405979", lightcolor=field, darkcolor=field,
                    fieldbackground=field, arrowcolor="#a4d6ff", padding=4)
    style.configure("TEntry", insertcolor="white")
    style.map("TCombobox", fieldbackground=[("readonly", field)],
              foreground=[("readonly", "white")], background=[("active", "#355875")])
    style.configure("Vertical.TScrollbar", troughcolor="#101d30", background="#37516f")
    root.option_add("*TCombobox*Listbox.background", field)
    root.option_add("*TCombobox*Listbox.foreground", "white")


class Glow(tk.Canvas):
    def __init__(self, parent, title, fn, color="#31445c"):
        self.face = font.Font(family="Segoe UI", size=10, weight="bold")
        self.base = color
        self.fn = fn
        self.title = title
        self.hover = self.down = self.focused = self.disabled = False
        self.job = None
        self.pos = (0, 0)
        self.start = 0
        super().__init__(parent, bg=parent["bg"], bd=0, highlightthickness=0,
                         width=self.face.measure(title)+32, height=max(42, self.face.metrics("linespace")+20),
                         cursor="hand2", takefocus=True)
        self.surface = self.create_image(0, 0, anchor="nw")
        self.caption = self.create_text(0, 0, font=self.face, text=title, fill="white")
        self.bind("<Configure>", lambda e: self.paint())
        self.bind("<Enter>", self.enter)
        self.bind("<Motion>", self.motion)
        self.bind("<Leave>", self.leave)
        self.bind("<ButtonPress-1>", self.press)
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<FocusIn>", lambda e: self.focus_change(True))
        self.bind("<FocusOut>", lambda e: self.focus_change(False))
        for key in ("space", "Return"):
            self.bind("<KeyPress-"+key+">", self.press)
            self.bind("<KeyRelease-"+key+">", self.release)
        self.bind("<Destroy>", lambda e: self.cancel())

    def config(self, **kw):
        if "bg" in kw:
            self.base = kw.pop("bg")
            self.paint()
        if "text" in kw:
            self.title = kw.pop("text")
            self.itemconfigure(self.caption, text=self.title)
            super().configure(width=self.face.measure(self.title)+32)
        if "state" in kw:
            disabled = kw.pop("state") == "disabled"
            if disabled != self.disabled:
                self.disabled = disabled
                self.down = False
                super().configure(cursor="arrow" if disabled else "hand2", takefocus=not disabled)
                self.leave(None)
        if kw:
            super().configure(**kw)

    def focus_change(self, focused):
        self.focused = focused
        if not focused:
            self.down = False
        self.paint()

    def cancel(self):
        if self.job is not None:
            self.after_cancel(self.job)
            self.job = None

    def enter(self, e):
        if not self.disabled:
            self.hover = True
            self.start = time.monotonic()
            self.pos = e.x, e.y
            self.frame()

    def motion(self, e):
        self.pos = e.x, e.y
        if self.hover and self.job is None:
            self.job = self.after(16, self.frame)

    def leave(self, e):
        self.cancel()
        self.hover = False
        self.paint()

    def press(self, e):
        if not self.disabled:
            self.focus_set()
            self.down = True
            self.paint()

    def release(self, e):
        fire = self.down and not self.disabled and (e.type == tk.EventType.KeyRelease or
                 (0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height()))
        self.down = False
        self.paint()
        if fire:
            self.fn()

    def frame(self):
        self.cancel()
        self.paint()
        if self.hover and time.monotonic()-self.start < .78:
            self.job = self.after(16, self.frame)

    def paint(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 20 or h < 20:
            return
        y = 2 if self.down else 0
        image = Image.new("RGB", (w, h), self["bg"])
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((1, 4, w-2, h-1), 8, "#050e1d")
        mask = Image.new("L", (w,h))
        box = (1, 1+y, w-2, h-5+y)
        ImageDraw.Draw(mask).rounded_rectangle(box, 8, 255)
        a,b = {"#13765f":("#169c85","#096250"), "#aa4051":("#c14c68","#81203e"),
               "#28619a":("#3187db","#164e94")}.get(self.base, ("#354f70","#182a43"))
        if self.disabled:
            a,b = "#25354b","#182438"
        if self.down:
            a,b = b,a
        grad = Image.new("RGB",(1,2))
        grad.putpixel((0,0), ImageColor.getrgb(a))
        grad.putpixel((0,1), ImageColor.getrgb(b))
        image.paste(grad.resize((w,h)), mask=mask)
        if self.hover and not self.disabled:
            glow = Image.new("L",(w,h))
            pen = ImageDraw.Draw(glow)
            x,cy = self.pos
            pen.ellipse((x-32,cy-24,x+32,cy+24),56)
            x = int(w+55-(w+110)*(time.monotonic()-self.start)/.76)
            pen.polygon([(x-7,0),(x+18,0),(x-2,h),(x-27,h)],132)
            alpha = ImageChops.multiply(mask,glow.filter(ImageFilter.GaussianBlur(9)))
            image.paste("#b5f7ff",(0,0,w,h),alpha)
        edge = "#82e6ff" if self.focused or self.hover else "#476180"
        draw.rounded_rectangle(box,8,outline=edge)
        if not self.down:
            draw.line((10,2,w-11,2),fill="#657f9c")
        self.photo = ImageTk.PhotoImage(image)
        self.itemconfigure(self.surface,image=self.photo)
        self.coords(self.caption,w//2,(h-4)//2+y)
        self.itemconfigure(self.caption,fill="#92a5bd" if self.disabled else "white")
