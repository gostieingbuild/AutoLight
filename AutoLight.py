# AutoLight 3.0 - minimal RGB control center (OpenRGB engine bundled)
import os, sys, json, time, math, random, threading, subprocess, colorsys, ctypes
from ctypes import wintypes
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from openrgb import OpenRGBClient
from openrgb.utils import RGBColor
try: from pynput import keyboard
except Exception: keyboard = None
try:
    import pystray
    from PIL import Image, ImageDraw
except Exception: pystray = None
try:
    import pycaw.pycaw
    HAVE_AUDIO = True
except Exception: HAVE_AUDIO = False

APP, VER = "AutoLight", "3.0"
BASE = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
DATA = os.path.join(os.environ.get("APPDATA", BASE), APP)
os.makedirs(DATA, exist_ok=True)
CFG = os.path.join(DATA, "settings.json")
NOWIN = 0x08000000
BG, SIDE, CARD, CARD2 = "#0a0b10", "#0f1118", "#161924", "#1f2333"
ACC, ACC2, FG, MUT, OK, BAD = "#6c5ce7", "#8a7bff", "#eceef8", "#7d8399", "#3ddc97", "#ff5c7a"
SWATCH = ["#ff3b3b", "#ff8a1f", "#ffd21f", "#e6ff3b", "#ffffff", "#b7f5a8", "#3ddc97", "#1fe0c0", "#1fd6ff", "#9be8ff",
          "#1fa2ff", "#3b82ff", "#7c5cff", "#b57cff", "#ff7be5", "#ff5fa2", "#ff9ec7", "#ffd9ec", "#cfcfcf", "#8a8a8a"]
PAGES = [("all", "All Devices"), ("keyboard", "Keyboard"), ("mouse", "Mouse"), ("audio", "Headset & Audio"),
         ("cooling", "Fans & Cooling"), ("board", "Motherboard · RAM · GPU"), ("other", "Other"), ("settings", "Settings")]
EMPTY = {"keyboard": "keyboard", "mouse": "mouse", "audio": "headset or audio device", "cooling": "fan or cooler",
         "board": "motherboard, RAM or GPU", "other": "lighting device"}
CAT = {"KEYBOARD": "keyboard", "KEYPAD": "keyboard", "MOUSE": "mouse", "MOUSEMAT": "mouse",
       "HEADSET": "audio", "HEADSET_STAND": "audio", "SPEAKER": "audio", "COOLER": "cooling", "CASE": "cooling",
       "MOTHERBOARD": "board", "DRAM": "board", "GPU": "board", "STORAGE": "board"}
EFX = {"static": ("●", "Static"), "breathing": ("◉", "Breathing"), "rainbow": ("≋", "Rainbow"), "cycle": ("⟳", "Color Cycle"),
       "wave": ("∿", "Color Wave"), "twinkle": ("✦", "Twinkle"), "radar": ("◔", "Radar"), "fireworks": ("✺", "Fireworks"),
       "keywave": ("◎", "Key Ripple"), "perkey": ("▦", "Per-Key Color"), "music": ("♪", "Musical Rhythm"), "off": ("⏻", "Off")}
STATIC_FX = ("static", "perkey", "off")
COLOR_FX = ("static", "breathing", "wave", "twinkle", "radar", "keywave", "perkey")
ANIM_FX = ("breathing", "rainbow", "cycle", "wave", "twinkle", "radar", "fireworks", "keywave")
WIDTH_FX = ("rainbow", "wave", "radar", "fireworks", "keywave")
SNAPK = ("effect", "color", "bright", "speed", "width", "idle_on", "idle_s", "idle_fx", "idle_color")
ROWS, ROFF = ["1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm"], [0, .5, .75, 1.25]
RIP, PRESSED, rlock, STATE = [], set(), threading.Lock(), {"dirty": False}


def F(size=13, w="normal"): return ctk.CTkFont(family="Segoe UI", size=size, weight=w)
def hsv(h, s=1.0, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0, min(1, s)), max(0, min(1, v))); return (r * 255, g * 255, b * 255)
def hexc(c): return "#%02x%02x%02x" % tuple(int(max(0, min(255, v))) for v in c)
def unhex(h): h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lower_priority():
    try:
        k = ctypes.windll.kernel32; k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)
    except Exception: pass


def sh(*a):
    try: return subprocess.run(a, capture_output=True, creationflags=NOWIN).returncode == 0
    except Exception: return False


class LII(ctypes.Structure): _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def idle_seconds():  # Windows'un kendi boşta kalma sayacı (klavye dinlemeden)
    try:
        i = LII(); i.cbSize = ctypes.sizeof(LII); ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i))
        return ((ctypes.windll.kernel32.GetTickCount() - i.dwTime) & 0xFFFFFFFF) / 1000.0
    except Exception: return 0.0


def fullscreen():
    try:
        u = ctypes.windll.user32; h = u.GetForegroundWindow()
        if not h: return False
        buf = ctypes.create_unicode_buffer(64); u.GetClassNameW(h, buf, 64)
        if buf.value in ("Progman", "WorkerW", "Shell_TrayWnd"): return False
        r = wintypes.RECT(); u.GetWindowRect(h, ctypes.byref(r))
        return r.left <= 0 and r.top <= 0 and r.right >= u.GetSystemMetrics(0) and r.bottom >= u.GetSystemMetrics(1)
    except Exception: return False


def fx_for(cat, level, n, matrix):
    if level != "full": return ["static", "off"]
    fx = ["static", "breathing", "rainbow", "cycle"]
    if n > 1: fx += ["wave", "twinkle", "radar"]
    if n >= 6 or matrix: fx += ["fireworks"]
    if cat == "keyboard" and n > 1: fx += ["keywave", "perkey"]
    if HAVE_AUDIO and n > 1: fx += ["music"]
    return fx + ["off"]


class Audio:  # sistem sesinin şiddetini okur
    def __init__(s): s.m, s.lvl, s.tried = None, 0.0, False
    def start(s):
        if s.tried: return
        s.tried = True
        try:
            import comtypes
            from comtypes import CLSCTX_ALL
            from ctypes import cast, POINTER
            from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
            comtypes.CoInitialize()
            dev = AudioUtilities.GetSpeakers(); raw = getattr(dev, "_dev", dev)
            s.m = cast(raw.Activate(IAudioMeterInformation._iid_, CLSCTX_ALL, None), POINTER(IAudioMeterInformation))
        except Exception: s.m = None
    def poll(s):
        if s.m is None: return 0.0
        try: v = float(s.m.GetPeakValue())
        except Exception: v = 0.0
        s.lvl = v if v > s.lvl else s.lvl * .85 + v * .15
        return s.lvl


class Dev:
    def __init__(s, d, idx, saved):
        s.d, s.n, s.key, s.cat = d, len(d.leds), f"{d.name}#{idx}", "other"
        try: s.cat = CAT.get(d.type.name, "other")
        except Exception: pass
        s.on, s.effect, s.color, s.bright, s.speed, s.width = True, "rainbow", (124, 92, 255), 100, 50, 35
        s.idle_on, s.idle_s, s.idle_fx, s.idle_color = False, 30, "dim", (255, 120, 40)
        s.zcol, s.pk, s.customs, s.active = {}, {}, {}, None
        s.rev, s.sent, s.sentt, s.level, s.hwb = 0, None, 0, "none", False
        s.mix, s.lastr, s.idle_state, s.fw, s.fw_next = 0.0, 0, False, [], 0
        try:
            modes = list(d.modes)
            s.hwb = any(getattr(m, "flags", 0) & 16 for m in modes)
            direct = next((m for m in modes if m.name.lower() in ("direct", "custom")), None)
            static = next((m for m in modes if "static" in m.name.lower()), None)
            if direct: d.set_mode(direct.name); s.level = "full"
            elif static: d.set_mode(static.name); s.level = "static"
        except Exception: s.level = "none"
        s.zinfo = s.zone_info()
        s.pos, s.cells, s.matrix, s.zmap = s.layout()
        s.fxlist = fx_for(s.cat, s.level, s.n, s.matrix)
        sv = saved.get(s.key, {})
        s.on, s.customs, s.active = sv.get("on", True), sv.get("customs", {}), sv.get("active")
        s.load(sv)

    def snap(s):
        o = {k: (list(getattr(s, k)) if k in ("color", "idle_color") else getattr(s, k)) for k in SNAPK}
        o["zcol"] = {str(k): list(v) for k, v in s.zcol.items()}; o["pk"] = {str(k): list(v) for k, v in s.pk.items()}
        return o

    def load(s, sv):
        for k in SNAPK:
            if k in sv: setattr(s, k, tuple(sv[k]) if k in ("color", "idle_color") else sv[k])
        s.zcol = {int(k): tuple(v) for k, v in sv.get("zcol", {}).items()}
        s.pk = {int(k): tuple(v) for k, v in sv.get("pk", {}).items()}
        if s.effect not in s.fxlist: s.effect = "rainbow" if "rainbow" in s.fxlist else "static"
        if s.idle_fx not in ("dim", "off") and s.idle_fx not in s.fxlist: s.idle_fx = "dim"
        s.touch()

    def zone_info(s):
        out, start = [], 0
        try:
            for zi, z in enumerate(s.d.zones):
                cnt = getattr(z, "leds_count", None)
                if cnt is None: cnt = len(z.leds)
                out.append((zi, z, start, cnt)); start += cnt
        except Exception: pass
        return out

    def layout(s):
        pos = [(i / max(1, s.n - 1), 0.5) for i in range(s.n)]
        cells, matrix, zmap = [], None, {}
        for zi, z, start, cnt in s.zinfo:
            for g in range(start, start + cnt): zmap[g] = zi
            mm = getattr(z, "matrix_map", None)
            if not mm: continue
            try:
                h, w = len(mm), len(mm[0]); matrix = (w, h)
                for r, row in enumerate(mm):
                    for c, idx in enumerate(row):
                        if idx is None: continue
                        g = start + idx
                        if 0 <= g < s.n: pos[g] = (c / max(1, w - 1), r / max(1, h - 1)); cells.append((g, c, r))
            except Exception: pass
        return pos, cells, matrix, zmap

    def kb_size(s):
        for lim, k in ((101, "Full-size"), (90, "96%"), (85, "TKL"), (70, "75%"), (58, "60-65%")):
            if s.n >= lim: return k + " (estimated)"
        return "Mini / Custom"

    def touch(s): s.rev += 1; STATE["dirty"] = True
    def set(s, k, v): setattr(s, k, v); s.touch()
    def idle_effect(s): return s.effect if s.idle_fx == "dim" else s.idle_fx

    def animated(s):
        if s.mix != (1.0 if s.idle_state else 0.0): return True
        return (s.idle_effect() if s.mix >= 1 else s.effect) not in STATIC_FX

    def frame(s, t, lvl, rp, e, base, zones):
        sp, w, out = max(.05, s.speed / 50), max(.05, s.width / 100), []
        if e == "fireworks":
            if t >= s.fw_next: s.fw.append((random.random(), random.random(), t, random.random())); s.fw_next = t + random.uniform(.35, 1.1) / sp
            s.fw = [b for b in s.fw if t - b[2] < 2]
        for i in range(s.n):
            x, y = s.pos[i]
            col = s.zcol.get(s.zmap.get(i), base) if zones else base
            if e == "static": c = col
            elif e == "breathing":
                k = .06 + .94 * (math.sin(t * sp * 2) + 1) / 2; c = [v * k for v in col]
            elif e == "rainbow": c = hsv(x * (.3 + w * 2) - t * .2 * sp)
            elif e == "cycle": c = hsv(t * .1 * sp)
            elif e == "wave":
                k = ((math.sin(x * 6.283 / (w * 1.5 + .1) - t * 3 * sp) + 1) / 2) ** 2; c = [v * k for v in col]
            elif e == "twinkle":
                u = (t * sp / (1.3 + (i * 7 % 5) * .3) + i * .37) % 1; k = .04 + max(0, 1 - u * 4) ** 2; c = [v * k for v in col]
            elif e == "radar":
                ang = math.atan2((y - .5) * .5, x - .5); dd = (t * sp * 1.5 - ang) % 6.2832
                k = max(0, 1 - dd / (1.2 + w * 3)) ** 2 + .03; c = [v * k for v in col]
            elif e == "fireworks":
                c = [0, 0, 0]
                for x0, y0, t0, hu in s.fw:
                    age = t - t0; dist = math.hypot(x - x0, (y - y0) * .45)
                    k = max(0, 1 - abs(dist - age * .5 * sp) / (.07 + w * .12)) * max(0, 1 - age / 1.6)
                    hc = hsv(hu)
                    for j in range(3): c[j] += hc[j] * k
            elif e == "keywave":
                c = [v * .08 for v in col]
                for x0, y0, t0 in rp:
                    age = t - t0; dist = math.hypot(x - x0, (y - y0) * .45)
                    k = max(0, 1 - abs(dist - age * sp * .9) / (w * .5 + .03)) * max(0, 1 - age / 2.5)
                    for j in range(3): c[j] += col[j] * k
            elif e == "perkey": c = s.pk.get(i, (0, 0, 0))
            elif e == "music": c = hsv(.33 - .33 * x) if x <= lvl else (12, 12, 12)
            else: c = col
            out.append(c)
        return out

    def render(s, t, master, lvl, rp):
        n = s.n
        if (not master) or (not s.on) or s.effect == "off": return [RGBColor(0, 0, 0)] * n
        tgt = 1.0 if s.idle_state else 0.0
        dt = min(.2, t - s.lastr) if s.lastr else 0; s.lastr = t
        if s.mix < tgt: s.mix = min(tgt, s.mix + dt / 1.5)
        elif s.mix > tgt: s.mix = max(tgt, s.mix - dt / 1.5)
        A = s.frame(t, lvl, rp, s.effect, s.color, True) if s.mix < 1 else None
        B = None
        if s.mix > 0:
            if s.idle_fx == "off": B = [(0, 0, 0)] * n
            elif s.idle_fx == "dim": B = [[v * .12 for v in c] for c in (A or s.frame(t, lvl, rp, s.effect, s.color, True))]
            else: B = s.frame(t, lvl, rp, s.idle_fx, s.idle_color, False)
        m, b = s.mix, s.bright / 100
        fr = A if B is None else (B if A is None else [[a[j] * (1 - m) + bb[j] * m for j in range(3)] for a, bb in zip(A, B)])
        return [RGBColor(*[int(max(0, min(255, v * b))) for v in c]) for c in fr]


class Wheel(tk.Canvas):
    IMG = None
    def __init__(s, parent, color, cb):
        super().__init__(parent, width=150, height=150, bg=CARD, highlightthickness=0)
        if Wheel.IMG is None:
            img = tk.PhotoImage(width=150, height=150); R = 75
            for y in range(150):
                row = []
                for x in range(150):
                    dx, dy = x - R + .5, y - R + .5; d = math.hypot(dx, dy)
                    row.append(hexc(hsv(math.atan2(dy, dx) / 6.2832, d / (R - 1), 1)) if d <= R - 1 else CARD)
                img.put("{" + " ".join(row) + "}", to=(0, y))
            Wheel.IMG = img
        s.create_image(0, 0, image=Wheel.IMG, anchor="nw")
        s.mark = s.create_oval(0, 0, 0, 0, outline="white", width=2)
        s.cb = cb; s.set(color)
        s.bind("<Button-1>", s.click); s.bind("<B1-Motion>", s.click)
    def set(s, c):
        h, sat, _ = colorsys.rgb_to_hsv(*[v / 255 for v in c])
        x, y = 75 + math.cos(h * 6.2832) * sat * 74, 75 + math.sin(h * 6.2832) * sat * 74
        s.coords(s.mark, x - 6, y - 6, x + 6, y + 6)
    def click(s, e):
        dx, dy = e.x - 75, e.y - 75; d = min(math.hypot(dx, dy), 74)
        c = tuple(int(v) for v in hsv(math.atan2(dy, dx) / 6.2832, d / 74, 1))
        s.set(c); s.cb(c)


class KeyMap(tk.Canvas):  # sanal klavye: tuşlara tıkla/sürükle ve boya
    def __init__(s, parent, dev, getc):
        cells = dev.cells or [(i, i % 20, i // 20) for i in range(dev.n)]
        cols, rows = max(c for _, c, _ in cells) + 1, max(r for _, _, r in cells) + 1
        sz = max(14, min(30, 440 // cols))
        super().__init__(parent, width=cols * sz + 4, height=rows * sz + 4, bg=CARD, highlightthickness=0)
        s.sz, s.dev, s.getc, s.cellmap, s.rects = sz, dev, getc, {}, {}
        for g, c, r in cells:
            x, y = c * sz + 2, r * sz + 2; s.cellmap[(c, r)] = g
            s.rects[g] = s.create_rectangle(x, y, x + sz - 3, y + sz - 3, fill=hexc(dev.pk.get(g, (34, 38, 54))), outline="#2a2f40")
        s.bind("<Button-1>", s.paint); s.bind("<B1-Motion>", s.paint)
    def paint(s, e):
        g = s.cellmap.get(((e.x - 2) // s.sz, (e.y - 2) // s.sz))
        if g is None: return
        c = s.getc(); s.dev.pk[g] = c; s.dev.touch(); s.itemconfig(s.rects[g], fill=hexc(c))
    def refresh(s):
        for g, r in s.rects.items(): s.itemconfig(r, fill=hexc(s.dev.pk.get(g, (34, 38, 54))))


class App:
    def __init__(s):
        lower_priority()
        try: s.cfg = json.load(open(CFG, encoding="utf-8"))
        except Exception: s.cfg = {}
        g = s.cfg.setdefault("global", {})
        for k, v in (("game", True), ("fps", 24), ("master", True)): g.setdefault(k, v)
        s.devs, s.cur, s.running, s.cmds, s.page = [], None, True, [], "all"
        s.proc = s.client = s.kl = s.icon = None
        s.lastsave, s.busy, s.fail, s.audio, s.cards = 0, False, 0, Audio(), {}
        ctk.set_appearance_mode("dark")
        s.root = ctk.CTk(); s.root.title(APP); s.root.geometry("1280x780"); s.root.minsize(1100, 680)
        s.root.configure(fg_color=BG); s.root.protocol("WM_DELETE_WINDOW", s.on_close)
        s.build(); s.make_tray()
        if "--minimized" in sys.argv and s.icon: s.root.withdraw()
        s.connect()
        threading.Thread(target=s.loop, daemon=True).start()
        s.tick(); s.root.mainloop()

    # ---------- UI ----------
    def navtext(s, k):
        name = dict(PAGES)[k]
        if k == "settings": return name
        return f"{name}   {len(s.devs) if k == 'all' else sum(1 for d in s.devs if d.cat == k)}"

    def later(s): s.root.after(30, s.show_editor)

    def build(s):
        for w in s.root.winfo_children(): w.destroy()
        r = s.root; r.grid_columnconfigure(1, weight=1); r.grid_rowconfigure(0, weight=1)
        side = ctk.CTkFrame(r, width=224, corner_radius=0, fg_color=SIDE)
        side.grid(row=0, column=0, sticky="ns"); side.grid_propagate(False)
        s.logo = ctk.CTkLabel(side, text="AutoLight", font=F(24, "bold"), text_color=ACC2); s.logo.pack(anchor="w", padx=22, pady=(24, 0))
        ctk.CTkLabel(side, text="Lighting control center", font=F(12), text_color=MUT).pack(anchor="w", padx=22, pady=(0, 18))
        s.nav = {}
        def nb(k, side_="top"):
            b = ctk.CTkButton(side, text=s.navtext(k), anchor="w", height=38, corner_radius=10, font=F(13), fg_color="transparent",
                              hover_color=CARD2, text_color=FG, command=lambda: s.go(k))
            b.pack(fill="x", padx=12, pady=2, side=side_); s.nav[k] = b
        for k, _ in PAGES[:-1]: nb(k)
        ctk.CTkLabel(side, text=f"v{VER}", font=F(11), text_color=MUT).pack(side="bottom", pady=10)
        s.stat = ctk.CTkLabel(side, text="", font=F(12), text_color=MUT); s.stat.pack(side="bottom", pady=2)
        ctk.CTkButton(side, text="⟳  Rescan", height=38, corner_radius=10, font=F(13), fg_color=ACC, hover_color=ACC2,
                      command=lambda: s.connect(True)).pack(side="bottom", fill="x", padx=12, pady=6)
        nb("settings", "bottom")
        main = ctk.CTkFrame(r, corner_radius=0, fg_color=BG); main.grid(row=0, column=1, sticky="nsew")
        main.grid_rowconfigure(1, weight=1); main.grid_columnconfigure(0, weight=1)
        top = ctk.CTkFrame(main, fg_color="transparent"); top.grid(row=0, column=0, sticky="ew", padx=24, pady=(18, 6))
        s.title = ctk.CTkLabel(top, text="", font=F(24, "bold")); s.title.pack(side="left")
        s.msw = ctk.CTkSwitch(top, text="All lights", font=F(13), progress_color=ACC, command=s.toggle_master); s.msw.pack(side="right")
        if s.cfg["global"]["master"]: s.msw.select()
        s.body = ctk.CTkFrame(main, fg_color="transparent"); s.body.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 12))
        s.body.grid_columnconfigure(2, weight=1); s.body.grid_rowconfigure(1, weight=1)
        s.go(s.page)

    def go(s, page):
        s.page = page
        for k, b in s.nav.items(): b.configure(fg_color=CARD2 if k == page else "transparent")
        s.title.configure(text=dict(PAGES)[page]); s.show_page()

    def sec(s, parent, title):
        f = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=14); f.pack(fill="x", padx=4, pady=5)
        if title: ctk.CTkLabel(f, text=title, font=F(13, "bold"), text_color=MUT).pack(anchor="w", padx=14, pady=(10, 4))
        return f

    def show_page(s):
        for w in s.body.winfo_children(): w.destroy()
        s.cards = {}
        if s.page == "settings": return s.settings_view()
        devs = [d for d in s.devs if s.page == "all" or d.cat == s.page]
        if not devs:
            box = ctk.CTkFrame(s.body, fg_color=CARD, corner_radius=14); box.grid(row=1, column=0, columnspan=3, sticky="n", pady=60)
            if s.page == "all": head, sub = "No devices found", "Plug in your RGB devices and press Rescan."
            else: head, sub = "✗  Device not supported", f"No supported {EMPTY[s.page]} was detected.\nIt may be unplugged, or not supported by the lighting engine yet."
            ctk.CTkLabel(box, text=head, font=F(20, "bold"), text_color=BAD).pack(padx=50, pady=(30, 6))
            ctk.CTkLabel(box, text=sub, font=F(13), text_color=MUT, justify="center").pack(padx=50, pady=(0, 30)); return
        pills = ctk.CTkScrollableFrame(s.body, orientation="horizontal", height=70, fg_color="transparent", corner_radius=0)
        pills.grid(row=0, column=0, columnspan=3, sticky="ew")
        for d in devs:
            st = "✓ Supported" if d.level == "full" else ("◐ Limited (static color only)" if d.level == "static" else "✗ Device not supported")
            b = ctk.CTkButton(pills, text=f"{d.d.name}\n{st}", anchor="w", width=230, height=54, corner_radius=12, font=F(12), fg_color=CARD,
                              hover_color=CARD2, text_color=FG, border_width=1, command=lambda d=d: s.select(d))
            b.pack(side="left", padx=4, pady=4); s.cards[d] = b
        s.c_fx = ctk.CTkScrollableFrame(s.body, width=190, fg_color="transparent", corner_radius=0); s.c_fx.grid(row=1, column=0, sticky="ns", padx=(0, 6))
        s.c_mid = ctk.CTkScrollableFrame(s.body, width=320, fg_color="transparent", corner_radius=0); s.c_mid.grid(row=1, column=1, sticky="ns", padx=(0, 6))
        s.c_col = ctk.CTkScrollableFrame(s.body, fg_color="transparent", corner_radius=0); s.c_col.grid(row=1, column=2, sticky="nsew")
        if s.cur not in devs: s.cur = devs[0]
        s.paint_cards(); s.show_editor()

    def paint_cards(s):
        for d, b in s.cards.items():
            sel = d is s.cur
            b.configure(border_color=ACC2 if sel else (OK if d.level != "none" and d.on else "#2a2f40"), border_width=2 if sel else 1)

    def select(s, d): s.cur = d; s.paint_cards(); s.show_editor()

    def caps(s, d):
        full, col = d.level == "full", d.level != "none"
        c = [("Color", col), ("Brightness", col), ("Speed", full), ("Advanced effects", full), ("Per-LED control", full and d.n > 1),
             ("Idle mode", col), ("Custom profiles", col)]
        if d.matrix: c.append((f"Matrix {d.matrix[0]}×{d.matrix[1]}", True))
        if len(d.zinfo) > 1: c.append((f"Zones ({len(d.zinfo)})", True))
        if d.cat == "keyboard": c += [("Per-key color", full and d.n > 1), ("Key ripple", full and d.n > 1)]
        c.append(("Music sync", full and HAVE_AUDIO and d.n > 1))
        return c

    def slider(s, p, label, d, attr, lo=1, hi=100, unit=""):
        row = ctk.CTkFrame(p, fg_color="transparent"); row.pack(fill="x", padx=14, pady=3)
        lab = ctk.CTkLabel(row, text=f"{label}: {getattr(d, attr)}{unit}", font=F(13)); lab.pack(anchor="w")
        def cmd(v): d.set(attr, int(v)); lab.configure(text=f"{label}: {int(v)}{unit}")
        sl = ctk.CTkSlider(row, from_=lo, to=hi, number_of_steps=hi - lo, progress_color=ACC, button_color=ACC2, button_hover_color="#a89cff", command=cmd)
        sl.set(getattr(d, attr)); sl.pack(fill="x", pady=(2, 4)); return sl

    def swatches(s, parent, cmd, cols=5, rows=None):
        fr = ctk.CTkFrame(parent, fg_color="transparent")
        for i, hc in enumerate(SWATCH[:cols * rows] if rows else SWATCH):
            ctk.CTkButton(fr, text="", width=26, height=26, corner_radius=13, fg_color=hc, hover_color=hc,
                          command=lambda hc=hc: cmd(unhex(hc))).grid(row=i // cols, column=i % cols, padx=3, pady=3)
        return fr

    def show_editor(s):
        for c in (s.c_fx, s.c_mid, s.c_col):
            for w in c.winfo_children(): w.destroy()
        d = s.cur
        if not d: return
        mid, col = s.c_mid, s.c_col
        ctk.CTkLabel(s.c_fx, text="Effects", font=F(13, "bold"), text_color=MUT).pack(anchor="w", padx=8, pady=(4, 6))
        if d.level == "none": ctk.CTkLabel(s.c_fx, text="✗ Device not supported", text_color=BAD, font=F(13), wraplength=160).pack(anchor="w", padx=8)
        else:
            for fx in d.fxlist:
                sel = fx == d.effect; ic, nm = EFX[fx]
                ctk.CTkButton(s.c_fx, text=f"{ic}   {nm}", anchor="w", height=42, corner_radius=10, font=F(13), fg_color=ACC if sel else CARD,
                              hover_color=ACC2 if sel else CARD2, text_color=FG,
                              command=lambda fx=fx: (d.set("effect", fx), s.later())).pack(fill="x", padx=4, pady=3)
        # --- orta sütun ---
        h = s.sec(mid, None)
        ctk.CTkLabel(h, text=d.d.name, font=F(17, "bold"), wraplength=280, justify="left").pack(anchor="w", padx=14, pady=(12, 0))
        try: info = f"{d.d.type.name.title()} · {d.n} LED"
        except Exception: info = f"{d.n} LED"
        if d.cat == "keyboard": info += f" · {d.kb_size()}"
        ctk.CTkLabel(h, text=info, text_color=MUT, font=F(12), wraplength=280, justify="left").pack(anchor="w", padx=14)
        chips = s.caps(d)
        for i in range(0, len(chips), 2):
            row = ctk.CTkFrame(h, fg_color="transparent"); row.pack(anchor="w", padx=10, pady=(6 if i == 0 else 0, 0))
            for txt, ok in chips[i:i + 2]:
                ctk.CTkLabel(row, text=("✓ " if ok else "✗ ") + txt, text_color=OK if ok else BAD, fg_color=CARD2, corner_radius=8,
                             height=24, width=138, font=F(12), anchor="w").pack(side="left", padx=3, pady=2)
        sw = ctk.CTkSwitch(h, text="Device enabled", font=F(13), progress_color=ACC, command=lambda: (d.set("on", bool(sw.get())), s.paint_cards()))
        sw.pack(anchor="w", padx=14, pady=(8, 12))
        if d.on: sw.select()
        if d.level == "none":
            ctk.CTkLabel(col, text="✗ This device does not support color control.", text_color=BAD, font=F(14)).pack(pady=40); return
        a = s.sec(mid, "Adjust")
        s.slider(a, "Brightness", d, "bright", unit="%")
        if d.effect in ANIM_FX: s.slider(a, "Speed", d, "speed")
        if d.effect in WIDTH_FX: s.slider(a, "Thickness", d, "width")
        # boşta kalma
        ids = s.sec(mid, "Idle mode")
        isw = ctk.CTkSwitch(ids, text="Change lights when I'm away", font=F(13), progress_color=ACC, command=lambda: d.set("idle_on", bool(isw.get())))
        isw.pack(anchor="w", padx=14, pady=(0, 4))
        if d.idle_on: isw.select()
        sl = s.slider(ids, "After", d, "idle_s", 5, 300, " s")
        pr = ctk.CTkFrame(ids, fg_color="transparent"); pr.pack(anchor="w", padx=14)
        for sec_ in (10, 20, 30, 60):
            ctk.CTkButton(pr, text=f"{sec_}s", width=52, height=26, fg_color=CARD2, hover_color="#2a2f40",
                          command=lambda v=sec_: (d.set("idle_s", v), s.later())).pack(side="left", padx=2, pady=4)
        names = {"dim": "Dim", "off": "Off"}; names.update({f: EFX[f][1] for f in d.fxlist if f not in ("off", "keywave", "perkey")})
        inv = {v: k for k, v in names.items()}
        ctk.CTkLabel(ids, text="Then switch to", font=F(13)).pack(anchor="w", padx=14, pady=(6, 0))
        om = ctk.CTkOptionMenu(ids, values=list(names.values()), width=200, fg_color=CARD2, button_color=ACC, dropdown_fg_color=CARD2,
                               command=lambda v: (d.set("idle_fx", inv[v]), s.later()))
        om.set(names.get(d.idle_fx, "Dim")); om.pack(anchor="w", padx=14, pady=(2, 6))
        if d.idle_fx not in ("dim", "off"):
            s.swatches(ids, lambda c: d.set("idle_color", c), 5, 2).pack(anchor="w", padx=10, pady=(0, 6))
        ctk.CTkFrame(ids, height=6, fg_color="transparent").pack()
        # özel profiller
        cu = s.sec(mid, "Custom")
        for nm in d.customs:
            ctk.CTkButton(cu, text=nm, height=34, corner_radius=8, font=F(13), fg_color=ACC if nm == d.active else CARD2,
                          hover_color=ACC2 if nm == d.active else "#2a2f40", text_color=FG,
                          command=lambda nm=nm: (d.load(d.customs[nm]), setattr(d, "active", nm), s.later())).pack(fill="x", padx=14, pady=2)
        def new():
            i = 1
            while f"Custom {i}" in d.customs: i += 1
            d.customs[f"Custom {i}"] = d.snap(); d.active = f"Custom {i}"; STATE["dirty"] = True; s.later()
        def save():
            if d.active in d.customs: d.customs[d.active] = d.snap(); STATE["dirty"] = True; s.later()
        def delete():
            d.customs.pop(d.active, None); d.active = None; STATE["dirty"] = True; s.later()
        br = ctk.CTkFrame(cu, fg_color="transparent"); br.pack(anchor="w", padx=10, pady=(6, 12))
        ctk.CTkButton(br, text="+ New", width=80, height=30, fg_color=ACC, hover_color=ACC2, command=new).pack(side="left", padx=3)
        ctk.CTkButton(br, text="Save", width=70, height=30, fg_color=CARD2, hover_color="#2a2f40", command=save).pack(side="left", padx=3)
        ctk.CTkButton(br, text="Delete", width=70, height=30, fg_color=CARD2, hover_color="#2a2f40", command=delete).pack(side="left", padx=3)
        ctk.CTkButton(mid, text="Apply to all devices", height=36, fg_color=CARD2, hover_color="#2a2f40", command=lambda: s.apply_all(d)).pack(anchor="w", padx=6, pady=8)
        # --- renk sütunu ---
        if d.effect in COLOR_FX:
            cs = s.sec(col, "Color")
            prev = ctk.CTkFrame(cs, height=34, corner_radius=10, fg_color=hexc(d.color)); prev.pack(fill="x", padx=14, pady=(0, 8))
            row = ctk.CTkFrame(cs, fg_color="transparent"); row.pack(fill="x", padx=14)
            ents = []
            def setcol(c, upd=True):
                c = tuple(int(max(0, min(255, v))) for v in c); d.set("color", c)
                if upd: wheel.set(c)
                prev.configure(fg_color=hexc(c)); hx.configure(text=hexc(c).upper())
                for e_, v in zip(ents, c): e_.delete(0, "end"); e_.insert(0, str(v))
            wheel = Wheel(row, d.color, lambda c: setcol(c, False)); wheel.pack(side="left")
            s.swatches(row, setcol).pack(side="left", padx=14)
            hx = ctk.CTkLabel(cs, text=hexc(d.color).upper(), font=F(15, "bold")); hx.pack(anchor="w", padx=14, pady=(8, 0))
            er = ctk.CTkFrame(cs, fg_color="transparent"); er.pack(anchor="w", padx=14, pady=(2, 14))
            def applyrgb(_=None):
                try: setcol([int(e_.get()) for e_ in ents])
                except Exception: pass
            for ch, v in zip("RGB", d.color):
                ctk.CTkLabel(er, text=ch, font=F(13, "bold")).pack(side="left", padx=(6, 2))
                e_ = ctk.CTkEntry(er, width=56, justify="center"); e_.insert(0, str(v)); e_.pack(side="left")
                e_.bind("<Return>", applyrgb); e_.bind("<FocusOut>", applyrgb); ents.append(e_)
        else:
            ctk.CTkLabel(s.sec(col, None), text="This effect uses its own colors.", text_color=MUT, font=F(13)).pack(padx=14, pady=14)
        if d.effect == "keywave":
            ctk.CTkLabel(col, text="This effect listens to key presses. Games with anti-cheat may warn about it.", text_color=MUT, font=F(11), wraplength=420, justify="left").pack(anchor="w", padx=10)
        if len(d.zinfo) > 1 and d.effect in COLOR_FX and d.effect != "perkey":
            z = s.sec(col, "Zone colors")
            for zi, zo, st, cnt in d.zinfo:
                r = ctk.CTkFrame(z, fg_color="transparent"); r.pack(fill="x", padx=14, pady=3)
                sat = ctk.CTkLabel(r, text="", width=26, height=26, corner_radius=13, fg_color=hexc(d.zcol[zi]) if zi in d.zcol else CARD2)
                sat.pack(side="left"); ctk.CTkLabel(r, text=f"  {getattr(zo, 'name', '') or 'Zone ' + str(zi + 1)}", font=F(13)).pack(side="left")
                ctk.CTkButton(r, text="Reset", width=64, height=28, fg_color=CARD2, hover_color="#2a2f40",
                              command=lambda zi=zi, sat=sat: (d.zcol.pop(zi, None), d.touch(), sat.configure(fg_color=CARD2))).pack(side="right", padx=2)
                ctk.CTkButton(r, text="Apply color", width=92, height=28, fg_color=ACC, hover_color=ACC2,
                              command=lambda zi=zi, sat=sat: (d.zcol.__setitem__(zi, d.color), d.touch(), sat.configure(fg_color=hexc(d.color)))).pack(side="right", padx=2)
            ctk.CTkFrame(z, height=8, fg_color="transparent").pack()
        if d.effect == "perkey" and d.cat == "keyboard":
            k = s.sec(col, "Virtual keyboard")
            ctk.CTkLabel(k, text="Pick a color above, then click or drag over the keys.", text_color=MUT, font=F(12)).pack(anchor="w", padx=14, pady=(0, 6))
            km = KeyMap(k, d, lambda: d.color); km.pack(padx=14, pady=(0, 8), anchor="w")
            br2 = ctk.CTkFrame(k, fg_color="transparent"); br2.pack(anchor="w", padx=14, pady=(0, 14))
            def fill(): d.pk = {i: d.color for i in range(d.n)}; d.touch(); km.refresh()
            def clr(): d.pk = {}; d.touch(); km.refresh()
            ctk.CTkButton(br2, text="Fill all", width=100, fg_color=ACC, hover_color=ACC2, command=fill).pack(side="left", padx=(0, 6))
            ctk.CTkButton(br2, text="Clear", width=100, fg_color=CARD2, hover_color="#2a2f40", command=clr).pack(side="left")

    def apply_all(s, src):
        for d in s.devs:
            if d.level == "none": continue
            if src.effect in d.fxlist and src.effect != "perkey": d.effect = src.effect
            d.color, d.bright, d.speed, d.width = src.color, src.bright, src.speed, src.width; d.touch()

    def settings_view(s):
        g = s.cfg["global"]; box = ctk.CTkFrame(s.body, fg_color=CARD, corner_radius=14); box.grid(row=1, column=0, columnspan=2, sticky="nw", padx=6, pady=6)
        def auto():
            exe = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
            if aw.get():
                if not sh("schtasks", "/create", "/tn", APP, "/tr", f'"{exe}" --minimized', "/sc", "onlogon", "/rl", "highest", "/f"): aw.deselect()
            else: sh("schtasks", "/delete", "/tn", APP, "/f")
        aw = ctk.CTkSwitch(box, text="Start with Windows", font=F(13), progress_color=ACC, command=auto); aw.pack(anchor="w", padx=20, pady=(20, 8))
        if sh("schtasks", "/query", "/tn", APP): aw.select()
        def gm(): g["game"] = bool(gw.get()); STATE["dirty"] = True
        gw = ctk.CTkSwitch(box, text="Game mode (low activity in fullscreen games)", font=F(13), progress_color=ACC, command=gm); gw.pack(anchor="w", padx=20, pady=8)
        if g["game"]: gw.select()
        ctk.CTkLabel(box, text="Animation FPS", font=F(13)).pack(anchor="w", padx=20, pady=(10, 2))
        def sf(v): g["fps"] = int(v); STATE["dirty"] = True
        fo = ctk.CTkOptionMenu(box, values=["15", "24", "30", "60"], width=200, fg_color=CARD2, button_color=ACC, dropdown_fg_color=CARD2, command=sf)
        fo.set(str(g["fps"])); fo.pack(anchor="w", padx=20, pady=(0, 20))

    def toggle_master(s): s.cfg["global"]["master"] = bool(s.msw.get()); STATE["dirty"] = True

    # ---------- Tepsi / Çıkış ----------
    def make_tray(s):
        if not pystray: return
        img = Image.new("RGB", (64, 64), BG); ImageDraw.Draw(img).ellipse((8, 8, 56, 56), fill=ACC)
        menu = pystray.Menu(pystray.MenuItem("Show", lambda i, m: s.cmds.append("show"), default=True),
                            pystray.MenuItem("Toggle lights", lambda i, m: s.cmds.append("master")),
                            pystray.MenuItem("Quit", lambda i, m: s.cmds.append("quit")))
        s.icon = pystray.Icon(APP, img, APP, menu); s.icon.run_detached()

    def on_close(s):
        if s.icon: s.root.withdraw()
        else: s.quit()

    def quit(s):
        s.running = False
        for d in s.devs:
            if d.level == "none": continue
            try: d.d.set_colors([RGBColor(0, 0, 0)] * d.n)
            except Exception: pass
        s.save()
        if s.kl:
            try: s.kl.stop()
            except Exception: pass
        if s.icon: s.icon.stop()
        if s.proc:
            try: s.proc.terminate()
            except Exception: pass
        s.root.destroy()

    def tick(s):  # arayüz işleri (thread-güvenli)
        while s.cmds:
            c = s.cmds.pop(0)
            if c == "show": s.root.deiconify(); s.root.lift()
            elif c == "quit": return s.quit()
            elif c == "master":
                s.cfg["global"]["master"] = not s.cfg["global"]["master"]; STATE["dirty"] = True
                (s.msw.select if s.cfg["global"]["master"] else s.msw.deselect)()
            elif c == "refresh":
                for k, b in s.nav.items(): b.configure(text=s.navtext(k))
                s.stat.configure(text=f"{len(s.devs)} devices found"); s.cur = None; s.show_page()
            elif c == "noserver": s.stat.configure(text=""); messagebox.showinfo(APP, "The lighting engine could not start.\nRun the app as administrator.")
            elif c == "reconnect": s.connect()
        try:
            if s.root.state() != "withdrawn": s.logo.configure(text_color=hexc(hsv(time.time() * .05, .55, 1)))
        except Exception: pass
        s.root.after(200, s.tick)

    # ---------- Aygıt bağlantısı ----------
    def connect(s, restart=False):
        s.stat.configure(text="Scanning devices...")
        threading.Thread(target=s._connect, args=(restart,), daemon=True).start()

    def start_server(s):
        for p in (os.path.join(BASE, "OpenRGB", "OpenRGB.exe"), os.path.join(BASE, "OpenRGB.exe")):
            if os.path.exists(p):
                s.proc = subprocess.Popen([p, "--server", "--startminimized"], cwd=os.path.dirname(p), creationflags=NOWIN | 0x4000)
                time.sleep(5); return

    def _connect(s, restart):
        if s.busy: return
        s.busy = True
        try:
            if restart and s.proc:
                try: s.proc.terminate(); s.proc.wait(3)
                except Exception: pass
                s.proc = None; s.start_server()
            client = None
            for a in range(25):
                try: client = OpenRGBClient(name=APP); break
                except Exception:
                    if a == 0 and not s.proc: s.start_server()
                    time.sleep(1)
            if not client: s.cmds.append("noserver"); return
            old = s.client
            s.client = client
            s.devs = [Dev(d, i, s.cfg.get("dev", {})) for i, d in enumerate(client.devices)]
            if old:
                try: old.disconnect()
                except Exception: pass
            s.cmds.append("refresh")
        finally: s.busy = False

    # ---------- Motor ----------
    def on_key(s, key):
        if key in PRESSED: return
        PRESSED.add(key)
        x, y, ch = random.random(), random.random() * .8 + .1, getattr(key, "char", None)
        if ch:
            for ri, row in enumerate(ROWS):
                if ch.lower() in row: x, y = (row.index(ch.lower()) + ROFF[ri] + 1) / 13, .15 + ri * .22
        elif key == keyboard.Key.space: x, y = .45, .95
        elif key == keyboard.Key.enter: x, y = .92, .55
        with rlock:
            RIP.append((x, y, time.time()))
            while RIP and time.time() - RIP[0][2] > 3: RIP.pop(0)

    def sync_hooks(s):
        need = keyboard is not None and any(d.effect == "keywave" and d.on for d in s.devs)
        if need and not s.kl:
            s.kl = keyboard.Listener(on_press=s.on_key, on_release=lambda k: PRESSED.discard(k)); s.kl.daemon = True; s.kl.start()
        elif not need and s.kl:
            try: s.kl.stop()
            except Exception: pass
            s.kl = None

    def save(s):
        try:
            dv = s.cfg.setdefault("dev", {})
            for d in list(s.devs): dv[d.key] = dict(d.snap(), on=d.on, customs=d.customs, active=d.active)
            json.dump(s.cfg, open(CFG, "w", encoding="utf-8"))
        except Exception: pass
        STATE["dirty"] = False

    def loop(s):
        lastfs, fs = 0, False
        while s.running:
            t0 = time.time()
            g = s.cfg["global"]
            try:
                if t0 - lastfs > 2: fs = bool(g["game"]) and fullscreen(); lastfs = t0; s.sync_hooks()
                devs, master, lvl, idle = list(s.devs), g["master"], 0, idle_seconds()
                if any(d.effect == "music" and d.on for d in devs): s.audio.start(); lvl = min(1.0, s.audio.poll() ** .5 * 1.6)
                with rlock: rp = list(RIP)
                bad = 0
                for d in devs:
                    if d.level == "none": continue
                    d.idle_state = bool(d.idle_on and idle >= d.idle_s)
                    sig = (d.rev, master, d.on, d.idle_state)
                    if (not master or not d.on or not d.animated()) and d.sent == sig and t0 - d.sentt < 5: continue
                    try: d.d.set_colors(d.render(t0, master, lvl, rp), fast=True); d.sent, d.sentt = sig, t0
                    except Exception: bad += 1
                s.fail = s.fail + 1 if bad and bad == sum(1 for d in devs if d.level != "none") else 0
                if s.fail > 60: s.fail = 0; s.cmds.append("reconnect")
            except Exception: pass
            if STATE["dirty"] and t0 - s.lastsave > 2: s.save(); s.lastsave = t0
            time.sleep(max(.01, 1 / (10 if fs else g["fps"]) - (time.time() - t0)))


if __name__ == "__main__":
    App()
