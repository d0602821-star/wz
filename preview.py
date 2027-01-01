"""Render the panel with an isolated profile and no controller or global hotkeys."""
import tempfile
from pathlib import Path
from unittest.mock import patch
import time
import tkinter as tk
from PIL import ImageGrab
import panel


def main():
    panel.u.SetProcessDPIAware()
    root = tk.Tk()
    root.attributes("-alpha", 0)
    root.geometry("900x654+20+20")
    with tempfile.TemporaryDirectory() as d, patch.object(panel.Worker, "start"), patch.object(panel, "FILE", Path(d)/"settings.json"):
        app = panel.Panel(root)
        app.worker.keys = [6,7,8,9]
        app.worker.emit("saved", app.worker.keys)
        root.after(140, root.quit)
        root.mainloop()
        b = app.buttons[0]
        assert not b.disabled
        folder = Path("screenshots")
        folder.mkdir(exist_ok=True)
        def snap(name):
            root.update()
            ImageGrab.grab(window=root.winfo_id()).save(folder/name)
        snap("Panel.png")
        b.event_generate("<Enter>", x=32, y=18)
        b.start = time.monotonic()-.30
        b.paint()
        snap("Hover.png")
        b.event_generate("<Leave>")
        assert b.job is None
        frames = [ImageGrab.grab(window=b.master.winfo_id())]
        b.hover = True
        for i in range(32):
            b.start = time.monotonic() - i / 40
            b.pos = (int(b.winfo_width() * (0.8 - i / 50)), 20)
            b.paint()
            root.update_idletasks()
            frames.append(ImageGrab.grab(window=b.master.winfo_id()))
        frames[0].save(folder/"Shimmer.gif", save_all=True, append_images=frames[1:],
                       duration=[700]+[30]*31+[350], loop=0)
        b.leave(None)
        b.event_generate("<ButtonPress-1>", x=30,y=16)
        b.event_generate("<ButtonRelease-1>", x=30,y=16)
        assert app.worker.commands.get_nowait()[0] == [6,7,8,9]
        assert app.worker.commands.get_nowait() == 1
        b.config(state="disabled")
        b.event_generate("<ButtonPress-1>", x=30,y=16)
        b.event_generate("<ButtonRelease-1>", x=30,y=16)
        assert app.worker.commands.empty()
        root.destroy()


if __name__ == "__main__":
    main()
