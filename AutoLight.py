# AutoLight 2.0 - minimal RGB kontrol merkezi (OpenRGB motoru içinde gömülü gelir)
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

APP, VER = "AutoLight", "2.0"
BASE = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
DATA = os.path.join(os.environ.get("APPDATA", BASE), APP)
os.makedirs(DATA, exist_ok=True)
CFG = os.path.join(DATA, "settings.json")
NOWIN = 0x08000000
BG, SIDE, CARD, CARD2 = "#0a0b10", "#0f1118", "#161924", "#1f2333"
ACC, FG, MUT, OK, BAD = "#7c5cff", "#eceef8", "#7d8399", "#3ddc97", "#ff5c7a"
SWATCH = ["#ff3b3b", "#ff8a1f", "#ffd21f", "#3ddc97", "#1fd6ff", "#3b82ff", "#7c5cff", "#d946ef", "#ff5fa2", "#ffffff"]
PAGES = ["all", "keyboard", "mouse", "audio", "cooling", "board", "other", "settings"]
CAT = {"KEYBOARD": "keyboard", "KEYPAD": "keyboard", "MOUSE": "mouse", "MOUSEMAT": "mouse",
       "HEADSET": "audio", "HEADSET_STAND": "audio", "SPEAKER": "audio", "COOLER": "cooling", "CASE": "cooling",
       "MOTHERBOARD": "board", "DRAM": "board", "GPU": "board", "STORAGE": "board"}
STATIC_FX = ("static", "perkey", "off")
COLOR_FX = ("static", "breathing", "wave", "keywave", "perkey")
ANIM_FX = ("breathing", "rainbow", "wave", "cycle", "keywave")
WIDTH_FX = ("rainbow", "wave", "keywave")
ROWS, ROFF = ["1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm"], [0, .5, .75, 1.25]
RIP, PRESSED, rlock, STATE = [], set(), threading.Lock(), {"dirty": False}

STR = {
 "tr": {"sub": "Işık kontrol merkezi", "p_all": "Tüm Aygıtlar", "p_keyboard": "Klavye", "p_mouse": "Mouse",
  "p_audio": "Kulaklık & Ses", "p_cooling": "Fan & Soğutma", "p_board": "Anakart · RAM · GPU", "p_other": "Diğer",
  "p_settings": "Ayarlar", "rescan": "Yeniden Tara", "master": "Tüm ışıklar", "scanning": "Aygıtlar taranıyor...",
  "found": "{n} aygıt bulundu", "noserver": "Işık motoru başlatılamadı.\nUygulamayı yönetici olarak çalıştırın.",
  "empty": "Bu kategoride aygıt yok.", "ok": "✓ Destekleniyor", "lim": "◐ Kısıtlı (sadece sabit renk)",
  "no": "✗ Desteklenmiyor", "select_dev": "Soldan bir aygıt seç", "dev_on": "Aygıt aktif",
  "nocolor": "Bu aygıt renk kontrolünü desteklemiyor.", "controls": "Kontrol", "effect": "Efekt", "color": "Renk",
  "adjust": "Ayarlar", "bright": "Parlaklık", "speed": "Hız", "width": "Kalınlık", "zones": "Bölge renkleri",
  "apply": "Rengi uygula", "reset": "Sıfırla", "perkey_hint": "Bir renk seç, sonra tuşlara tıkla veya sürükle.",
  "fill": "Hepsini boya", "clear": "Temizle", "kb_size": "Klavye boyutu", "size_full": "Tam boy (tahmini)",
  "size_96": "96% (tahmini)", "size_tkl": "TKL (tahmini)", "size_75": "75% (tahmini)", "size_60": "60-65% (tahmini)",
  "size_mini": "Mini / Özel", "apply_all": "Tüm aygıtlara uygula",
  "kw_note": "Bu efekt tuş vuruşlarını dinler. Rekabetçi oyunlarda anti-cheat uyarısı verebilir.",
  "language": "Dil", "lang_auto": "Otomatik", "autostart": "Windows ile otomatik başlat",
  "game": "Oyun modu (tam ekran oyunda hafif çalış)", "fps": "Animasyon FPS", "matrix": "Matris",
  "show": "Göster", "quit": "Çıkış", "toggle": "Işıkları aç/kapat",
  "cap_color": "Renk", "cap_bright": "Parlaklık", "cap_speed": "Hız", "cap_fx": "Gelişmiş efektler",
  "cap_led": "Tek tek LED", "cap_zones": "Bölgeler", "cap_perkey": "Tuşa özel renk", "cap_keywave": "Tuş dalgası",
  "cap_audio": "Ses tepkisi", "fx_static": "Sabit Renk", "fx_breathing": "Nefes", "fx_rainbow": "Gökkuşağı",
  "fx_wave": "Renkli Dalga", "fx_cycle": "Renk Döngüsü", "fx_keywave": "Tuş Dalgası",
  "fx_perkey": "Tuşa Özel Renk", "fx_audio": "Ses Tepkisi", "fx_off": "Kapalı"},
 "en": {"sub": "Lighting control center", "p_all": "All Devices", "p_keyboard": "Keyboard", "p_mouse": "Mouse",
  "p_audio": "Headset & Audio", "p_cooling": "Fans & Cooling", "p_board": "Motherboard · RAM · GPU", "p_other": "Other",
  "p_settings": "Settings", "rescan": "Rescan", "master": "All lights", "scanning": "Scanning devices...",
  "found": "{n} devices found", "noserver": "The lighting engine could not start.\nRun the app as administrator.",
  "empty": "No devices in this category.", "ok": "✓ Supported", "lim": "◐ Limited (static color only)",
  "no": "✗ Not supported", "select_dev": "Select a device on the left", "dev_on": "Device enabled",
  "nocolor": "This device does not support color control.", "controls": "Control", "effect": "Effect", "color": "Color",
  "adjust": "Adjust", "bright": "Brightness", "speed": "Speed", "width": "Thickness", "zones": "Zone colors",
  "apply": "Apply color", "reset": "Reset", "perkey_hint": "Pick a color, then click or drag over the keys.",
  "fill": "Fill all", "clear": "Clear", "kb_size": "Keyboard size", "size_full": "Full-size (estimated)",
  "size_96": "96% (estimated)", "size_tkl": "TKL (estimated)", "size_75": "75% (estimated)", "size_60": "60-65% (estimated)",
  "size_mini": "Mini / Custom", "apply_all": "Apply to all devices",
  "kw_note": "This effect listens to key presses. Competitive games with anti-cheat may warn about it.",
  "language": "Language", "lang_auto": "Automatic", "autostart": "Start with Windows",
  "game": "Game mode (run light in fullscreen games)", "fps": "Animation FPS", "matrix": "Matrix",
  "show": "Show", "quit": "Quit", "toggle": "Toggle lights",
  "cap_color": "Color", "cap_bright": "Brightness", "cap_speed": "Speed", "cap_fx": "Advanced effects",
  "cap_led": "Per-LED", "cap_zones": "Zones", "cap_perkey": "Per-key color", "cap_keywave": "Key wave",
  "cap_audio": "Audio reactive", "fx_static": "Static Color", "fx_breathing": "Breathing", "fx_rainbow": "Rainbow",
  "fx_wave": "Color Wave", "fx_cycle": "Color Cycle", "fx_keywave": "Key Wave",
  "fx_perkey": "Per-Key Color", "fx_audio": "Audio Reactive", "fx_off": "Off"}}
LANG = "en"


def sys_lang():
    try: return "tr" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0xFF == 0x1F else "en"
    except Exception: return "en"


def set_lang(code):
    global LANG
    LANG = sys_lang() if code == "auto" else code


def T(k, **kw):
    s = STR.get(LANG, STR["en"]).get(k) or STR["en"].get(k, k)
    return s.format(**kw) if kw else s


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


def fullscreen():
    try:
        u = ctypes.windll.user32; h = u.GetForegroundWindow()
        if not h: return False
        buf = ctypes.create_unicode_buffer(64); u.GetClassNameW(h, buf, 64)
        if buf.value in ("Progman", "WorkerW", "Shell_TrayWnd"): return False
        r = wintypes.RECT(); u.GetWindowRect(h, ctypes.byref(r))
        return r.left <= 0 and r.top <= 0 and r.right >= u.GetSystemMetrics(0) and r.bottom >= u.GetSystemMetrics(1)
    except Exception: return False


def fx_for(cat, level):
    if level != "full": return ["static", "off"]
    fx = ["static", "breathing", "rainbow", "wave", "cycle"]
    if cat == "keyboard": fx += ["keywave", "perkey"]
    if cat in ("audio", "cooling", "other") and HAVE_AUDIO: fx += ["audio"]
    return fx + ["off"]


class Audio:  # sistem sesinin şiddetini okur (hafif, tek sayı)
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
        sv = saved.get(s.key, {})
        for k in ("on", "effect", "bright", "speed", "width"):
            if k in sv: setattr(s, k, sv[k])
        if "color" in sv: s.color = tuple(sv["color"])
        s.zcol = {int(k): tuple(v) for k, v in sv.get("zcol", {}).items()}
        s.pk = {int(k): tuple(v) for k, v in sv.get("pk", {}).items()}
        s.rev, s.sent, s.sentt, s.level, s.hwb = 0, None, 0, "none", False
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
        s.fxlist = fx_for(s.cat, s.level)
        if s.effect not in s.fxlist: s.effect = "rainbow" if "rainbow" in s.fxlist else "static"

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
        for lim, k in ((101, "size_full"), (90, "size_96"), (85, "size_tkl"), (70, "size_75"), (58, "size_60")):
            if s.n >= lim: return k
        return "size_mini"

    def touch(s): s.rev += 1; STATE["dirty"] = True
    def set(s, k, v): setattr(s, k, v); s.touch()

    def render(s, t, master, lvl, rp):
        n = s.n
        if (not master) or (not s.on) or s.effect == "off": return [RGBColor(0, 0, 0)] * n
        b, sp, w, e = s.bright / 100, max(.05, s.speed / 50), max(.05, s.width / 100), s.effect
        out = []
        for i in range(n):
            x, y = s.pos[i]
            col = s.zcol.get(s.zmap.get(i), s.color)
            if e == "static": c = col
            elif e == "breathing":
                k = .06 + .94 * (math.sin(t * sp * 2) + 1) / 2; c = [v * k for v in col]
            elif e == "rainbow": c = hsv(x * (.3 + w * 2) - t * .2 * sp)
            elif e == "cycle": c = hsv(t * .1 * sp)
            elif e == "wave":
                k = ((math.sin(x * 6.283 / (w * 1.5 + .1) - t * 3 * sp) + 1) / 2) ** 2; c = [v * k for v in col]
            elif e == "keywave":
                c = [v * .08 for v in col]
                for x0, y0, t0 in rp:
                    age = t - t0; dist = math.hypot(x - x0, (y - y0) * .45)
                    k = max(0, 1 - abs(dist - age * sp * .9) / (w * .5 + .03)) * max(0, 1 - age / 2.5)
                    for j in range(3): c[j] += col[j] * k
            elif e == "perkey": c = s.pk.get(i, (0, 0, 0))
            elif e == "audio": c = hsv(.33 - .33 * x) if x <= lvl else (12, 12, 12)
            else: c = col
            out.append(RGBColor(*[int(max(0, min(255, v * b))) for v in c]))
        return out


class Wheel(tk.Canvas):
    S, IMG = 150, None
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
        sz = max(14, min(34, 680 // cols))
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
        for k, v in (("lang", "auto"), ("game", True), ("fps", 24), ("master", True)): g.setdefault(k, v)
        set_lang(g["lang"])
        s.devs, s.cur, s.running, s.cmds, s.page = [], None, True, [], "all"
        s.proc = s.client = s.kl = s.icon = None
        s.lastsave, s.busy, s.fail, s.audio, s.cards = 0, False, 0, Audio(), {}
        ctk.set_appearance_mode("dark")
        s.root = ctk.CTk(); s.root.title(APP); s.root.geometry("1100x720"); s.root.minsize(920, 600)
        s.root.configure(fg_color=BG); s.root.protocol("WM_DELETE_WINDOW", s.on_close)
        s.build(); s.make_tray()
        if "--minimized" in sys.argv and s.icon: s.root.withdraw()
        s.connect()
        threading.Thread(target=s.loop, daemon=True).start()
        s.tick(); s.root.mainloop()

    # ---------- Arayüz ----------
    def navtext(s, k):
        if k == "settings": return T("p_settings")
        n = len(s.devs) if k == "all" else sum(1 for d in s.devs if d.cat == k)
        return f"{T('p_' + k)}   {n}"

    def build(s):
        for w in s.root.winfo_children(): w.destroy()
        r = s.root; r.grid_columnconfigure(1, weight=1); r.grid_rowconfigure(0, weight=1)
        side = ctk.CTkFrame(r, width=224, corner_radius=0, fg_color=SIDE)
        side.grid(row=0, column=0, sticky="ns"); side.grid_propagate(False)
        s.logo = ctk.CTkLabel(side, text="AutoLight", font=F(24, "bold"), text_color=ACC)
        s.logo.pack(anchor="w", padx=22, pady=(24, 0))
        ctk.CTkLabel(side, text=T("sub"), font=F(12), text_color=MUT).pack(anchor="w", padx=22, pady=(0, 18))
        s.nav = {}
        def nb(k, side_="top"):
            b = ctk.CTkButton(side, text=s.navtext(k), anchor="w", height=38, corner_radius=10, font=F(13), fg_color="transparent",
                              hover_color=CARD2, text_color=FG, command=lambda: s.go(k))
            b.pack(fill="x", padx=12, pady=2, side=side_); s.nav[k] = b
        for k in PAGES[:-1]: nb(k)
        ctk.CTkLabel(side, text=f"v{VER}", font=F(11), text_color=MUT).pack(side="bottom", pady=10)
        s.stat = ctk.CTkLabel(side, text="", font=F(12), text_color=MUT); s.stat.pack(side="bottom", pady=2)
        ctk.CTkButton(side, text="⟳  " + T("rescan"), height=38, corner_radius=10, font=F(13), fg_color=ACC, hover_color="#6a4ae0",
                      command=lambda: s.connect(True)).pack(side="bottom", fill="x", padx=12, pady=6)
        nb("settings", "bottom")
        main = ctk.CTkFrame(r, corner_radius=0, fg_color=BG); main.grid(row=0, column=1, sticky="nsew")
        main.grid_rowconfigure(1, weight=1); main.grid_columnconfigure(0, weight=1)
        top = ctk.CTkFrame(main, fg_color="transparent"); top.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 8))
        s.title = ctk.CTkLabel(top, text="", font=F(24, "bold")); s.title.pack(side="left")
        s.msw = ctk.CTkSwitch(top, text=T("master"), font=F(13), progress_color=ACC, command=s.toggle_master)
        s.msw.pack(side="right")
        if s.cfg["global"]["master"]: s.msw.select()
        s.body = ctk.CTkFrame(main, fg_color="transparent"); s.body.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 14))
        s.body.grid_columnconfigure(1, weight=1); s.body.grid_rowconfigure(0, weight=1)
        s.go(s.page)

    def go(s, page):
        s.page = page
        for k, b in s.nav.items(): b.configure(fg_color=CARD2 if k == page else "transparent")
        s.title.configure(text=T("p_" + page)); s.show_page()

    def sec(s, parent, title):
        f = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=14); f.pack(fill="x", padx=6, pady=6)
        if title: ctk.CTkLabel(f, text=title, font=F(13, "bold"), text_color=MUT).pack(anchor="w", padx=16, pady=(12, 4))
        return f

    def show_page(s):
        for w in s.body.winfo_children(): w.destroy()
        s.cards = {}
        if s.page == "settings": return s.settings_view()
        devs = [d for d in s.devs if s.page == "all" or d.cat == s.page]
        if not devs:
            ctk.CTkLabel(s.body, text=T("empty"), text_color=MUT, font=F(15)).grid(row=0, column=0, columnspan=2, pady=80); return
        left = ctk.CTkScrollableFrame(s.body, width=270, fg_color="transparent", corner_radius=0)
        left.grid(row=0, column=0, sticky="ns", padx=(0, 10))
        s.edit = ctk.CTkScrollableFrame(s.body, fg_color="transparent", corner_radius=0)
        s.edit.grid(row=0, column=1, sticky="nsew")
        for d in devs:
            st = T("ok") if d.level == "full" else (T("lim") if d.level == "static" else T("no"))
            b = ctk.CTkButton(left, text=f"{d.d.name}\n{st}", anchor="w", height=60, corner_radius=12, font=F(13), fg_color=CARD,
                              hover_color=CARD2, text_color=FG, border_width=1, command=lambda d=d: s.select(d))
            b.pack(fill="x", pady=4); s.cards[d] = b
        if s.cur not in devs: s.cur = devs[0]
        s.paint_cards(); s.show_editor()

    def paint_cards(s):
        for d, b in s.cards.items():
            sel = d is s.cur
            b.configure(border_color=ACC if sel else (OK if d.level != "none" and d.on else "#2a2f40"), border_width=2 if sel else 1)

    def select(s, d): s.cur = d; s.paint_cards(); s.show_editor()

    def caps(s, d):
        full, col = d.level == "full", d.level != "none"
        c = [(T("cap_color"), col), (T("cap_bright"), col), (T("cap_speed"), full), (T("cap_fx"), full), (T("cap_led"), full and d.n > 1)]
        if len(d.zinfo) > 1: c.append((f"{T('cap_zones')} ({len(d.zinfo)})", True))
        if d.cat == "keyboard": c += [(T("cap_perkey"), full and d.n > 1), (T("cap_keywave"), full and d.n > 1)]
        if d.cat in ("audio", "cooling", "other"): c.append((T("cap_audio"), full and HAVE_AUDIO))
        return c

    def slider(s, p, label, d, attr):
        row = ctk.CTkFrame(p, fg_color="transparent"); row.pack(fill="x", padx=16, pady=4)
        lab = ctk.CTkLabel(row, text=f"{label}: {getattr(d, attr)}", font=F(13)); lab.pack(anchor="w")
        def cmd(v): d.set(attr, int(v)); lab.configure(text=f"{label}: {int(v)}")
        sl = ctk.CTkSlider(row, from_=1, to=100, number_of_steps=99, progress_color=ACC, button_color=ACC, button_hover_color="#9a82ff", command=cmd)
        sl.set(getattr(d, attr)); sl.pack(fill="x", pady=(2, 6))

    def show_editor(s):
        for w in s.edit.winfo_children(): w.destroy()
        d, e = s.cur, s.edit
        if not d:
            ctk.CTkLabel(e, text=T("select_dev"), text_color=MUT, font=F(15)).pack(pady=60); return
        h = ctk.CTkFrame(e, fg_color=CARD, corner_radius=14); h.pack(fill="x", padx=6, pady=6)
        ctk.CTkLabel(h, text=d.d.name, font=F(20, "bold")).pack(anchor="w", padx=16, pady=(14, 0))
        try: info = f"{d.d.type.name.title()} · {d.n} LED"
        except Exception: info = f"{d.n} LED"
        if d.matrix: info += f" · {T('matrix')} {d.matrix[0]}×{d.matrix[1]}"
        if d.cat == "keyboard": info += f" · {T('kb_size')}: {T(d.kb_size())}"
        ctk.CTkLabel(h, text=info, text_color=MUT, font=F(12)).pack(anchor="w", padx=16)
        chips = s.caps(d)
        for i in range(0, len(chips), 4):
            row = ctk.CTkFrame(h, fg_color="transparent"); row.pack(anchor="w", padx=12, pady=(6 if i == 0 else 0, 0))
            for txt, ok in chips[i:i + 4]:
                ctk.CTkLabel(row, text=("  ✓ " if ok else "  ✗ ") + txt + "  ", text_color=OK if ok else BAD, fg_color=CARD2,
                             corner_radius=8, height=26, font=F(12)).pack(side="left", padx=3, pady=3)
        ctk.CTkFrame(h, height=8, fg_color="transparent").pack()
        c = s.sec(e, T("controls"))
        sw = ctk.CTkSwitch(c, text=T("dev_on"), font=F(13), progress_color=ACC, command=lambda: (d.set("on", bool(sw.get())), s.paint_cards()))
        sw.pack(anchor="w", padx=16, pady=(4, 8))
        if d.on: sw.select()
        if d.level == "none":
            ctk.CTkLabel(c, text=T("nocolor"), text_color=BAD, font=F(13)).pack(anchor="w", padx=16, pady=(0, 14)); return
        labels = {k: T("fx_" + k) for k in d.fxlist}; inv = {v: k for k, v in labels.items()}
        ctk.CTkLabel(c, text=T("effect"), font=F(13)).pack(anchor="w", padx=16)
        om = ctk.CTkOptionMenu(c, values=list(labels.values()), width=260, fg_color=CARD2, button_color=ACC, button_hover_color="#6a4ae0",
                               dropdown_fg_color=CARD2, command=lambda v: (d.set("effect", inv[v]), s.root.after(30, s.show_editor)))
        om.set(labels.get(d.effect, labels[d.fxlist[0]])); om.pack(anchor="w", padx=16, pady=(2, 12))
        if d.effect == "keywave": ctk.CTkLabel(c, text=T("kw_note"), text_color=MUT, font=F(11), wraplength=520, justify="left").pack(anchor="w", padx=16, pady=(0, 10))
        if d.effect in COLOR_FX:
            cs = s.sec(e, T("color"))
            row = ctk.CTkFrame(cs, fg_color="transparent"); row.pack(fill="x", padx=16, pady=(0, 14))
            wheel = Wheel(row, d.color, lambda col: (d.set("color", col), hx.configure(text=hexc(col).upper())))
            wheel.pack(side="left")
            rt = ctk.CTkFrame(row, fg_color="transparent"); rt.pack(side="left", padx=22, anchor="n")
            hx = ctk.CTkLabel(rt, text=hexc(d.color).upper(), font=F(18, "bold")); hx.pack(anchor="w", pady=(0, 8))
            for i in range(0, 10, 5):
                sr = ctk.CTkFrame(rt, fg_color="transparent"); sr.pack(anchor="w")
                for hc in SWATCH[i:i + 5]:
                    ctk.CTkButton(sr, text="", width=26, height=26, corner_radius=13, fg_color=hc, hover_color=hc,
                                  command=lambda hc=hc: (d.set("color", unhex(hc)), wheel.set(unhex(hc)), hx.configure(text=hc.upper()))).pack(side="left", padx=3, pady=3)
        a = s.sec(e, T("adjust"))
        s.slider(a, T("bright"), d, "bright")
        if d.effect in ANIM_FX: s.slider(a, T("speed"), d, "speed")
        if d.effect in WIDTH_FX: s.slider(a, T("width"), d, "width")
        if len(d.zinfo) > 1 and d.effect in COLOR_FX and d.effect != "perkey":
            z = s.sec(e, T("zones"))
            for zi, zo, st, cnt in d.zinfo:
                r = ctk.CTkFrame(z, fg_color="transparent"); r.pack(fill="x", padx=16, pady=3)
                sat = ctk.CTkLabel(r, text="", width=26, height=26, corner_radius=13, fg_color=hexc(d.zcol[zi]) if zi in d.zcol else CARD2)
                sat.pack(side="left"); ctk.CTkLabel(r, text=f"  {getattr(zo, 'name', '') or 'Zone ' + str(zi + 1)}", font=F(13)).pack(side="left")
                ctk.CTkButton(r, text=T("reset"), width=70, height=28, fg_color=CARD2, hover_color="#2a2f40",
                              command=lambda zi=zi, sat=sat: (d.zcol.pop(zi, None), d.touch(), sat.configure(fg_color=CARD2))).pack(side="right", padx=2)
                ctk.CTkButton(r, text=T("apply"), width=100, height=28, fg_color=ACC, hover_color="#6a4ae0",
                              command=lambda zi=zi, sat=sat: (d.zcol.__setitem__(zi, d.color), d.touch(), sat.configure(fg_color=hexc(d.color)))).pack(side="right", padx=2)
            ctk.CTkFrame(z, height=8, fg_color="transparent").pack()
        if d.effect == "perkey" and d.cat == "keyboard":
            k = s.sec(e, T("fx_perkey"))
            ctk.CTkLabel(k, text=T("perkey_hint"), text_color=MUT, font=F(12)).pack(anchor="w", padx=16, pady=(0, 6))
            km = KeyMap(k, d, lambda: d.color); km.pack(padx=16, pady=(0, 8), anchor="w")
            br = ctk.CTkFrame(k, fg_color="transparent"); br.pack(anchor="w", padx=16, pady=(0, 14))
            def fill(): d.pk = {i: d.color for i in range(d.n)}; d.touch(); km.refresh()
            def clr(): d.pk = {}; d.touch(); km.refresh()
            ctk.CTkButton(br, text=T("fill"), width=110, fg_color=ACC, hover_color="#6a4ae0", command=fill).pack(side="left", padx=(0, 6))
            ctk.CTkButton(br, text=T("clear"), width=110, fg_color=CARD2, hover_color="#2a2f40", command=clr).pack(side="left")
        ctk.CTkButton(e, text=T("apply_all"), height=38, fg_color=CARD2, hover_color="#2a2f40", command=lambda: s.apply_all(d)).pack(anchor="w", padx=6, pady=10)

    def apply_all(s, src):
        for d in s.devs:
            if d.level == "none": continue
            if src.effect in d.fxlist and src.effect != "perkey": d.effect = src.effect
            d.color, d.bright, d.speed, d.width = src.color, src.bright, src.speed, src.width; d.touch()

    def settings_view(s):
        g = s.cfg["global"]; box = ctk.CTkFrame(s.body, fg_color=CARD, corner_radius=14); box.grid(row=0, column=0, sticky="nw", padx=6)
        ctk.CTkLabel(box, text=T("language"), font=F(13)).pack(anchor="w", padx=20, pady=(18, 2))
        names = {"auto": T("lang_auto"), "tr": "Türkçe", "en": "English"}; inv = {v: k for k, v in names.items()}
        def chg(v): g["lang"] = inv[v]; set_lang(g["lang"]); STATE["dirty"] = True; s.root.after(30, s.build)
        om = ctk.CTkOptionMenu(box, values=list(names.values()), width=200, fg_color=CARD2, button_color=ACC, dropdown_fg_color=CARD2, command=chg)
        om.set(names[g["lang"]]); om.pack(anchor="w", padx=20, pady=(0, 14))
        def auto():
            exe = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
            if aw.get():
                if not sh("schtasks", "/create", "/tn", APP, "/tr", f'"{exe}" --minimized', "/sc", "onlogon", "/rl", "highest", "/f"): aw.deselect()
            else: sh("schtasks", "/delete", "/tn", APP, "/f")
        aw = ctk.CTkSwitch(box, text=T("autostart"), font=F(13), progress_color=ACC, command=auto); aw.pack(anchor="w", padx=20, pady=8)
        if sh("schtasks", "/query", "/tn", APP): aw.select()
        def gm(): g["game"] = bool(gw.get()); STATE["dirty"] = True
        gw = ctk.CTkSwitch(box, text=T("game"), font=F(13), progress_color=ACC, command=gm); gw.pack(anchor="w", padx=20, pady=8)
        if g["game"]: gw.select()
        ctk.CTkLabel(box, text=T("fps"), font=F(13)).pack(anchor="w", padx=20, pady=(10, 2))
        def sf(v): g["fps"] = int(v); STATE["dirty"] = True
        fo = ctk.CTkOptionMenu(box, values=["15", "24", "30", "60"], width=200, fg_color=CARD2, button_color=ACC, dropdown_fg_color=CARD2, command=sf)
        fo.set(str(g["fps"])); fo.pack(anchor="w", padx=20, pady=(0, 20))

    def toggle_master(s): s.cfg["global"]["master"] = bool(s.msw.get()); STATE["dirty"] = True

    # ---------- Tepsi / Çıkış ----------
    def make_tray(s):
        if not pystray: return
        img = Image.new("RGB", (64, 64), BG); ImageDraw.Draw(img).ellipse((8, 8, 56, 56), fill=ACC)
        menu = pystray.Menu(pystray.MenuItem(T("show"), lambda i, m: s.cmds.append("show"), default=True),
                            pystray.MenuItem(T("toggle"), lambda i, m: s.cmds.append("master")),
                            pystray.MenuItem(T("quit"), lambda i, m: s.cmds.append("quit")))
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
                s.stat.configure(text=T("found", n=len(s.devs))); s.cur = None; s.show_page()
            elif c == "noserver": s.stat.configure(text=""); messagebox.showinfo(APP, T("noserver"))
            elif c == "reconnect": s.connect()
        try:
            if s.root.state() != "withdrawn": s.logo.configure(text_color=hexc(hsv(time.time() * .05, .55, 1)))
        except Exception: pass
        s.root.after(200, s.tick)

    # ---------- Aygıt bağlantısı ----------
    def connect(s, restart=False):
        s.stat.configure(text=T("scanning"))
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
            for d in list(s.devs):
                dv[d.key] = {"on": d.on, "effect": d.effect, "color": list(d.color), "bright": d.bright, "speed": d.speed, "width": d.width,
                             "zcol": {str(k): list(v) for k, v in d.zcol.items()}, "pk": {str(k): list(v) for k, v in d.pk.items()}}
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
                devs, master, lvl = list(s.devs), g["master"], 0
                if any(d.effect == "audio" and d.on for d in devs): s.audio.start(); lvl = min(1.0, s.audio.poll() ** .5 * 1.6)
                with rlock: rp = list(RIP)
                bad = 0
                for d in devs:
                    if d.level == "none": continue
                    sig = (d.rev, master, d.on)
                    if (not master or not d.on or d.effect in STATIC_FX) and d.sent == sig and t0 - d.sentt < 5: continue
                    try: d.d.set_colors(d.render(t0, master, lvl, rp), fast=True); d.sent, d.sentt = sig, t0
                    except Exception: bad += 1
                s.fail = s.fail + 1 if bad and bad == sum(1 for d in devs if d.level != "none") else 0
                if s.fail > 60: s.fail = 0; s.cmds.append("reconnect")
            except Exception: pass
            if STATE["dirty"] and t0 - s.lastsave > 2: s.save(); s.lastsave = t0
            time.sleep(max(.01, 1 / (10 if fs else g["fps"]) - (time.time() - t0)))


if __name__ == "__main__":
    App()
