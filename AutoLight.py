# AutoLight 3.2 - minimal RGB control center (OpenRGB engine bundled)
import os, sys, json, time, math, random, threading, subprocess, colorsys, ctypes, io, base64, copy
from ctypes import wintypes
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from openrgb import OpenRGBClient
from openrgb.utils import RGBColor
try: from make_icon import draw as logo_img
except Exception: logo_img = None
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

APP, VER = "AutoLight", "3.2"
BASE = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
DATA = os.path.join(os.environ.get("APPDATA", BASE), APP)
os.makedirs(DATA, exist_ok=True)
CFG = os.path.join(DATA, "settings.json")
NOWIN = 0x08000000
BG, SIDE, CARD, CARD2 = "#0a0b10", "#0f1118", "#161924", "#1f2333"
ACC, ACC2, FG, MUT, OK, BAD = "#6c5ce7", "#8a7bff", "#eceef8", "#7d8399", "#3ddc97", "#ff5c7a"
SWATCH = ["#ff3b3b", "#ff8a1f", "#ffd21f", "#e6ff3b", "#ffffff", "#b7f5a8", "#3ddc97", "#1fe0c0", "#1fd6ff", "#9be8ff",
          "#1fa2ff", "#3b82ff", "#7c5cff", "#b57cff", "#ff7be5", "#ff5fa2", "#ff9ec7", "#ffd9ec", "#cfcfcf", "#8a8a8a"]
PAGES = ["all", "keyboard", "mouse", "audio", "cooling", "board", "other", "settings"]
CAT = {"KEYBOARD": "keyboard", "KEYPAD": "keyboard", "MOUSE": "mouse", "MOUSEMAT": "mouse",
       "HEADSET": "audio", "HEADSET_STAND": "audio", "SPEAKER": "audio", "COOLER": "cooling", "CASE": "cooling",
       "MOTHERBOARD": "board", "DRAM": "board", "GPU": "board", "STORAGE": "board"}
EFX = {"static": "●", "breathing": "◉", "blink": "☼", "rainbow": "≋", "cycle": "⟳", "palette": "◈", "jump": "⇄", "gradient": "▤",
       "wave": "∿", "twinkle": "✦", "radar": "◔", "chase": "➤", "fireworks": "✺", "rain": "⁞", "sections": "▥",
       "keywave": "◎", "perkey": "▦", "music": "♪", "off": "⏻"}
STATIC_FX = ("static", "perkey", "off", "gradient")
COLOR_FX = ("static", "breathing", "blink", "wave", "twinkle", "radar", "chase", "rain", "keywave", "perkey")
PAL_FX = ("palette", "jump", "gradient")
USEPAL_FX = ("blink", "twinkle", "chase", "rain", "fireworks")
PICK_FX = COLOR_FX + PAL_FX + ("fireworks", "sections")
ANIM_FX = ("breathing", "blink", "rainbow", "cycle", "palette", "jump", "wave", "twinkle", "radar", "chase", "rain", "fireworks", "sections", "keywave")
WIDTH_FX = ("rainbow", "wave", "radar", "chase", "rain", "fireworks", "keywave")
GROUP_FX = ("static", "breathing", "blink", "rainbow", "cycle", "twinkle")
DEFPAL = [(255, 40, 40), (40, 255, 120), (60, 120, 255)]
SNAPK = ("effect", "color", "bright", "speed", "width", "idle_on", "idle_s", "idle_fx", "idle_color", "use_pal", "snd")
ROWS, ROFF = ["1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm"], [0, .5, .75, 1.25]
RIP, PRESSED, rlock, STATE = [], set(), threading.Lock(), {"dirty": False}

STR = {
 "en": {"sub": "Lighting control center", "p_all": "All Devices", "p_keyboard": "Keyboard", "p_mouse": "Mouse", "p_audio": "Headset & Audio",
  "p_cooling": "Fans & Cooling", "p_board": "Motherboard · RAM · GPU", "p_other": "Other", "p_settings": "Settings",
  "e_keyboard": "keyboard", "e_mouse": "mouse", "e_audio": "headset or audio device", "e_cooling": "fan or cooler",
  "e_board": "motherboard, RAM or GPU", "e_other": "lighting device", "rescan": "Rescan", "master": "All lights",
  "scanning": "Scanning devices...", "found": "{n} devices found", "noserver": "The lighting engine could not start.\nRun the app as administrator.",
  "nodev": "No devices found", "nodev_sub": "Plug in your RGB devices and press Rescan.", "unsup": "Device not supported",
  "unsup_sub": "No supported {x} was detected.\nIt may be unplugged, or not supported by the lighting engine yet.",
  "ok": "Supported", "lim": "Limited (static color only)", "effects": "Effects", "adjust": "Adjust", "bright": "Brightness",
  "speed": "Speed", "width": "Thickness", "dev_on": "Device enabled", "idle": "Idle mode", "idle_sw": "Change lights when I'm away",
  "after": "After", "then": "Then switch to", "dim": "Dim", "custom": "Custom", "new": "+ New", "save": "Save", "delete": "Delete",
  "apply_all": "Apply to all devices", "color": "Color", "own": "This effect uses its own colors.",
  "kw_note": "This effect listens to key presses. Games with anti-cheat may warn about it.", "zones": "Zone colors", "zone": "Zone",
  "apply_c": "Apply color", "reset": "Reset", "vkb": "Virtual keyboard", "vkb_hint": "Pick a color above, then click or drag over the keys.",
  "fill": "Fill all", "clear": "Clear", "autostart": "Start with Windows", "game": "Game mode (low activity in fullscreen games)",
  "fps": "Animation FPS", "language": "Language", "lang_auto": "Automatic", "show": "Show", "toggle": "Toggle lights", "quit": "Quit",
  "nocolor": "This device does not support color control.", "hexcode": "Hex code", "hue": "Hue", "sat": "Saturation", "val": "Value",
  "saved": "Saved colors", "save_col": "+ Save this color", "fav_hint": "Right-click a saved color to remove it.",
  "cap_color": "Color", "cap_bright": "Brightness", "cap_speed": "Speed", "cap_fx": "Advanced effects", "cap_led": "Per-LED control",
  "cap_idle": "Idle mode", "cap_custom": "Custom profiles", "cap_matrix": "Matrix", "cap_zones": "Zones", "cap_perkey": "Per-key color",
  "cap_keywave": "Key ripple", "cap_music": "Music sync", "size_full": "Full-size (estimated)", "size_96": "96% (estimated)",
  "size_tkl": "TKL (estimated)", "size_75": "75% (estimated)", "size_60": "60-65% (estimated)", "size_mini": "Mini / Custom",
  "fx_static": "Static", "fx_breathing": "Breathing", "fx_rainbow": "Rainbow", "fx_cycle": "Color Cycle", "fx_wave": "Color Wave",
  "fx_twinkle": "Twinkle", "fx_radar": "Radar", "fx_fireworks": "Fireworks", "fx_keywave": "Key Ripple", "fx_perkey": "Per-Key Color",
  "fx_music": "Musical Rhythm", "fx_off": "Off",
  "fx_blink": "Blink", "fx_palette": "Color List Fade", "fx_jump": "Color List Jump", "fx_gradient": "Gradient", "fx_chase": "Chase", "fx_rain": "Rain", "fx_sections": "Sections",
  "palette": "Color list", "use_pal": "Use my color list for this effect", "pal_add": "+ Add current color", "pal_clear": "Clear list",
  "pal_hint": "Click a color to remove it. Empty list = default colors.", "sections": "Sections", "sec_n": "Number of sections", "sec_dir": "Direction",
  "left_right": "Left → Right", "top_bottom": "Top → Bottom", "section": "Section", "groups": "Key groups",
  "groups_hint": "Click or drag over keys to select them, pick an effect, then create a group. The group uses the current color.",
  "group": "Group", "g_create": "Create group", "g_clear": "Clear selection", "g_keys": "keys", "snd": "Sound reaction", "snd_off": "Off", "snd_pulse": "Pulse",
  "snd_vu": "VU meter", "snd_hint": "Reacts while sound is playing; normal effect when silent.", "cap_sections": "Sections", "cap_groups": "Key groups", "cap_snd": "Sound reaction"},
 "tr": {"sub": "Işık kontrol merkezi", "p_all": "Tüm Aygıtlar", "p_keyboard": "Klavye", "p_mouse": "Mouse", "p_audio": "Kulaklık & Ses",
  "p_cooling": "Fan & Soğutma", "p_board": "Anakart · RAM · GPU", "p_other": "Diğer", "p_settings": "Ayarlar",
  "e_keyboard": "klavye", "e_mouse": "mouse", "e_audio": "kulaklık veya ses aygıtı", "e_cooling": "fan veya soğutucu",
  "e_board": "anakart, RAM veya ekran kartı", "e_other": "ışıklı aygıt", "rescan": "Yeniden Tara", "master": "Tüm ışıklar",
  "scanning": "Aygıtlar taranıyor...", "found": "{n} aygıt bulundu", "noserver": "Işık motoru başlatılamadı.\nUygulamayı yönetici olarak çalıştırın.",
  "nodev": "Aygıt bulunamadı", "nodev_sub": "RGB aygıtlarını tak ve Yeniden Tara'ya bas.", "unsup": "Aygıt desteklenmiyor",
  "unsup_sub": "Desteklenen {x} bulunamadı.\nTakılı olmayabilir ya da ışık motoru henüz desteklemiyor olabilir.",
  "ok": "Destekleniyor", "lim": "Kısıtlı (sadece sabit renk)", "effects": "Efektler", "adjust": "Ayarlar", "bright": "Parlaklık",
  "speed": "Hız", "width": "Kalınlık", "dev_on": "Aygıt aktif", "idle": "Boşta modu", "idle_sw": "Ben yokken ışıkları değiştir",
  "after": "Süre", "then": "Sonra şuna geç", "dim": "Kıs", "custom": "Özel Profiller", "new": "+ Yeni", "save": "Kaydet", "delete": "Sil",
  "apply_all": "Tüm aygıtlara uygula", "color": "Renk", "own": "Bu efekt kendi renklerini kullanır.",
  "kw_note": "Bu efekt tuş vuruşlarını dinler. Anti-cheat'li oyunlarda uyarı verebilir.", "zones": "Bölge renkleri", "zone": "Bölge",
  "apply_c": "Rengi uygula", "reset": "Sıfırla", "vkb": "Sanal klavye", "vkb_hint": "Yukarıdan bir renk seç, sonra tuşlara tıkla veya sürükle.",
  "fill": "Hepsini boya", "clear": "Temizle", "autostart": "Windows ile otomatik başlat", "game": "Oyun modu (tam ekran oyunda az çalış)",
  "fps": "Animasyon FPS", "language": "Dil", "lang_auto": "Otomatik", "show": "Göster", "toggle": "Işıkları aç/kapat", "quit": "Çıkış",
  "nocolor": "Bu aygıt renk kontrolünü desteklemiyor.", "hexcode": "Renk kodu", "hue": "Ton", "sat": "Doygunluk", "val": "Parlaklık (renk)",
  "saved": "Kayıtlı renkler", "save_col": "+ Bu rengi kaydet", "fav_hint": "Kaldırmak için kayıtlı renge sağ tıkla.",
  "cap_color": "Renk", "cap_bright": "Parlaklık", "cap_speed": "Hız", "cap_fx": "Gelişmiş efektler", "cap_led": "Tek tek LED",
  "cap_idle": "Boşta modu", "cap_custom": "Özel profiller", "cap_matrix": "Matris", "cap_zones": "Bölgeler", "cap_perkey": "Tuşa özel renk",
  "cap_keywave": "Tuş dalgası", "cap_music": "Müzik senkronu", "size_full": "Tam boy (tahmini)", "size_96": "%96 (tahmini)",
  "size_tkl": "TKL (tahmini)", "size_75": "%75 (tahmini)", "size_60": "%60-65 (tahmini)", "size_mini": "Mini / Özel",
  "fx_static": "Sabit", "fx_breathing": "Nefes", "fx_rainbow": "Gökkuşağı", "fx_cycle": "Renk Döngüsü", "fx_wave": "Renkli Dalga",
  "fx_twinkle": "Yıldız Parıltısı", "fx_radar": "Radar", "fx_fireworks": "Havai Fişek", "fx_keywave": "Tuş Dalgası", "fx_perkey": "Tuşa Özel Renk",
  "fx_music": "Müzik Ritmi", "fx_off": "Kapalı",
  "fx_blink": "Yanıp Sönme", "fx_palette": "Renk Listesi (Geçiş)", "fx_jump": "Renk Listesi (Atlama)", "fx_gradient": "Renk Geçişi", "fx_chase": "Kovalamaca", "fx_rain": "Yağmur", "fx_sections": "Bölümler",
  "palette": "Renk listesi", "use_pal": "Bu efekt için renk listemi kullan", "pal_add": "+ Mevcut rengi ekle", "pal_clear": "Listeyi temizle",
  "pal_hint": "Kaldırmak için renge tıkla. Liste boşsa varsayılan renkler kullanılır.", "sections": "Bölümler", "sec_n": "Bölüm sayısı", "sec_dir": "Yön",
  "left_right": "Soldan sağa", "top_bottom": "Yukarıdan aşağı", "section": "Bölüm", "groups": "Tuş grupları",
  "groups_hint": "Tuşlara tıkla veya sürükleyerek seç, bir efekt seç, sonra grup oluştur. Grup mevcut rengi kullanır.",
  "group": "Grup", "g_create": "Grup oluştur", "g_clear": "Seçimi temizle", "g_keys": "tuş", "snd": "Ses tepkisi", "snd_off": "Kapalı", "snd_pulse": "Nabız",
  "snd_vu": "Seviye ölçer", "snd_hint": "Ses çalarken tepki verir, sessizken normal efekt çalışır.", "cap_sections": "Bölümler", "cap_groups": "Tuş grupları", "cap_snd": "Ses tepkisi"}}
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
    fx = ["static", "breathing", "blink", "rainbow", "cycle", "palette", "jump"]
    if n > 1: fx += ["gradient", "wave", "twinkle", "radar", "chase"]
    if n >= 6 or matrix: fx += ["fireworks", "rain"]
    if n >= 4: fx += ["sections"]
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
        s.use_pal, s.snd, s.pal, s.groups, s.rain, s.rain_next = False, "off", [], [], [], 0
        s.sec = {"n": 3, "dir": "x", "fx": ["static"] * 6, "col": [[255, 60, 60], [60, 255, 120], [80, 120, 255], [255, 200, 60], [200, 80, 255], [60, 220, 255]]}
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
        o["pal"] = [list(c) for c in s.pal]; o["sec"] = copy.deepcopy(s.sec); o["groups"] = copy.deepcopy(s.groups)
        return o

    def load(s, sv):
        for k in SNAPK:
            if k in sv: setattr(s, k, tuple(sv[k]) if k in ("color", "idle_color") else sv[k])
        s.zcol = {int(k): tuple(v) for k, v in sv.get("zcol", {}).items()}
        s.pk = {int(k): tuple(v) for k, v in sv.get("pk", {}).items()}
        s.pal = [tuple(c) for c in sv.get("pal", [])]
        if "sec" in sv: s.sec = copy.deepcopy(sv["sec"])
        s.groups = copy.deepcopy(sv.get("groups", []))
        if s.snd not in ("off", "pulse", "vu"): s.snd = "off"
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
        for lim, k in ((101, "size_full"), (90, "size_96"), (85, "size_tkl"), (70, "size_75"), (58, "size_60")):
            if s.n >= lim: return k
        return "size_mini"

    def touch(s): s.rev += 1; STATE["dirty"] = True
    def set(s, k, v): setattr(s, k, v); s.touch()
    def idle_effect(s): return s.effect if s.idle_fx == "dim" else s.idle_fx

    def animated(s):
        if s.mix != (1.0 if s.idle_state else 0.0) or s.snd != "off": return True
        if any(g["fx"] not in STATIC_FX for g in s.groups): return True
        return (s.idle_effect() if s.mix >= 1 else s.effect) not in STATIC_FX

    def pc(s): return s.pal if s.pal else DEFPAL
    def pcol(s, k): p = s.pc(); return p[int(k) % len(p)]

    def palmix(s, u):
        p = s.pc(); u = (u % 1) * len(p); a = int(u) % len(p); f = u - int(u); b = (a + 1) % len(p)
        return [p[a][j] * (1 - f) + p[b][j] * f for j in range(3)]

    def palat(s, x):
        p = s.pc()
        if len(p) == 1: return p[0]
        u = min(.9999, max(0, x)) * (len(p) - 1); a = int(u); f = u - a
        return [p[a][j] * (1 - f) + p[a + 1][j] * f for j in range(3)]

    def led(s, e, i, x, y, t, sp, w, col, lvl):  # tek bir LED'in rengi (basit efektler)
        up = s.use_pal
        if e == "static": return col
        if e == "breathing":
            k = .06 + .94 * (math.sin(t * sp * 2) + 1) / 2; return [v * k for v in col]
        if e == "blink":
            ph = t * sp * 1.2
            return (s.pcol(ph) if up else col) if ph % 1 < .5 else (0, 0, 0)
        if e == "rainbow": return hsv(x * (.3 + w * 2) - t * .2 * sp)
        if e == "cycle": return hsv(t * .1 * sp)
        if e == "palette": return s.palmix(t * .12 * sp)
        if e == "jump": return s.pcol(t * .5 * sp)
        if e == "gradient": return s.palat(x)
        if e == "wave":
            k = ((math.sin(x * 6.283 / (w * 1.5 + .1) - t * 3 * sp) + 1) / 2) ** 2; return [v * k for v in col]
        if e == "twinkle":
            ph = t * sp / (1.3 + (i * 7 % 5) * .3) + i * .37; k = .04 + max(0, 1 - (ph % 1) * 4) ** 2
            return [v * k for v in (s.pcol(ph + i) if up else col)]
        if e == "radar":
            ang = math.atan2((y - .5) * .5, x - .5); dd = (t * sp * 1.5 - ang) % 6.2832
            k = max(0, 1 - dd / (1.2 + w * 3)) ** 2 + .03; return [v * k for v in col]
        if e == "chase":
            ph = t * sp * .35; k = max(0, 1 - ((ph - x) % 1) / (.06 + w * .4)) ** 2 + .03
            return [v * k for v in (s.pcol(ph) if up else col)]
        return col

    def frame(s, t, lvl, rp, e, base, zones):
        sp, w, out, up = max(.05, s.speed / 50), max(.05, s.width / 100), [], s.use_pal
        if e == "fireworks":
            if t >= s.fw_next:
                s.fw.append((random.random(), random.random(), t, s.pcol(random.random() * 99) if up else hsv(random.random())))
                s.fw_next = t + random.uniform(.35, 1.1) / sp
            s.fw = [b for b in s.fw if t - b[2] < 2]
        elif e == "rain":
            if t >= s.rain_next:
                s.rain.append((random.random(), t, random.uniform(.8, 1.3), s.pcol(random.random() * 99) if up else base))
                s.rain_next = t + random.uniform(.08, .25) / sp
            s.rain = [b for b in s.rain if (t - b[1]) * b[2] * sp * .6 < 1.6]
        N = max(2, min(6, int(s.sec.get("n", 3))))
        for i in range(s.n):
            x, y = s.pos[i]
            col = s.zcol.get(s.zmap.get(i), base) if zones else base
            if e == "fireworks":
                c = [0, 0, 0]
                for x0, y0, t0, hc in s.fw:
                    age = t - t0; dist = math.hypot(x - x0, (y - y0) * .45)
                    k = max(0, 1 - abs(dist - age * .5 * sp) / (.07 + w * .12)) * max(0, 1 - age / 1.6)
                    for j in range(3): c[j] += hc[j] * k
            elif e == "rain":
                c = [0, 0, 0]
                for x0, t0, v, hc in s.rain:
                    d_ = (t - t0) * v * sp * .6 - y
                    if abs(x - x0) < .03 + w * .06 and 0 <= d_ < .45:
                        k = 1 - d_ / .45
                        for j in range(3): c[j] += hc[j] * k
            elif e == "keywave":
                c = [v * .08 for v in col]
                for x0, y0, t0 in rp:
                    age = t - t0; dist = math.hypot(x - x0, (y - y0) * .45)
                    k = max(0, 1 - abs(dist - age * sp * .9) / (w * .5 + .03)) * max(0, 1 - age / 2.5)
                    for j in range(3): c[j] += col[j] * k
            elif e == "perkey": c = s.pk.get(i, (0, 0, 0))
            elif e == "music": c = hsv(.33 - .33 * x) if x <= lvl else (12, 12, 12)
            elif e == "sections":
                k = min(N - 1, int((x if s.sec.get("dir", "x") == "x" else y) * N))
                c = s.led(s.sec["fx"][k], i, x, y, t, sp, w, tuple(s.sec["col"][k]), lvl)
            else: c = s.led(e, i, x, y, t, sp, w, col, lvl)
            out.append(c)
        if zones and s.groups:
            for g in s.groups:
                gc = tuple(g["col"])
                for i in g["keys"]:
                    if 0 <= i < s.n: out[i] = s.led(g["fx"], i, s.pos[i][0], s.pos[i][1], t, sp, w, gc, lvl)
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
        if s.snd != "off" and lvl > .02:
            if s.snd == "pulse": k = min(1.0, .3 + .7 * lvl); fr = [[v * k for v in c] for c in fr]
            else: fr = [hsv(.33 - .33 * p[0]) if p[0] <= lvl else (12, 12, 12) for p in s.pos]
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


class KeyMap(tk.Canvas):  # sanal klavye: boyama (paint) veya tuş seçme (sel) modu
    def __init__(s, parent, dev, getc=None, sel=None):
        cells = dev.cells or [(i, i % 20, i // 20) for i in range(dev.n)]
        cols, rows = max(c for _, c, _ in cells) + 1, max(r for _, _, r in cells) + 1
        sz = max(14, min(30, 440 // cols))
        super().__init__(parent, width=cols * sz + 4, height=rows * sz + 4, bg=CARD, highlightthickness=0)
        s.sz, s.dev, s.getc, s.sel, s.add, s.cellmap, s.rects = sz, dev, getc, sel, True, {}, {}
        for g, c, r in cells:
            x, y = c * sz + 2, r * sz + 2; s.cellmap[(c, r)] = g
            s.rects[g] = s.create_rectangle(x, y, x + sz - 3, y + sz - 3, fill=s.cfill(g), outline="#2a2f40")
        s.bind("<Button-1>", s.on_down); s.bind("<B1-Motion>", s.on_drag)
    def cfill(s, g):
        if s.sel is None: return hexc(s.dev.pk.get(g, (34, 38, 54)))
        for gr in s.dev.groups:
            if g in gr["keys"]: return hexc([v * .8 for v in gr["col"]])
        return "#222637"
    def at(s, e): return s.cellmap.get(((e.x - 2) // s.sz, (e.y - 2) // s.sz))
    def mark(s, g):
        on = s.sel is not None and g in s.sel
        s.itemconfig(s.rects[g], outline="#ffffff" if on else "#2a2f40", width=2 if on else 1)
    def on_down(s, e):
        g = s.at(e)
        if g is None: return
        if s.sel is None: s.paint(g)
        else: s.add = g not in s.sel; s.toggle(g)
    def on_drag(s, e):
        g = s.at(e)
        if g is None: return
        if s.sel is None: s.paint(g)
        else: s.toggle(g)
    def toggle(s, g): (s.sel.add if s.add else s.sel.discard)(g); s.mark(g)
    def paint(s, g):
        c = s.getc(); s.dev.pk[g] = c; s.dev.touch(); s.itemconfig(s.rects[g], fill=hexc(c))
    def refresh(s):
        for g, r in s.rects.items(): s.itemconfig(r, fill=s.cfill(g)); s.mark(g)


class App:
    def __init__(s):
        lower_priority()
        try: s.cfg = json.load(open(CFG, encoding="utf-8"))
        except Exception: s.cfg = {}
        g = s.cfg.setdefault("global", {})
        for k, v in (("game", True), ("fps", 24), ("master", True), ("lang", "auto"), ("favs", [])): g.setdefault(k, v)
        set_lang(g["lang"])
        s.devs, s.cur, s.running, s.cmds, s.page = [], None, True, [], "all"
        s.proc = s.client = s.kl = s.icon = None
        s.lastsave, s.busy, s.fail, s.audio, s.cards = 0, False, 0, Audio(), {}
        ctk.set_appearance_mode("dark")
        s.root = ctk.CTk(); s.root.title(APP)
        sw_, sh_ = s.root.winfo_screenwidth(), s.root.winfo_screenheight()
        w_, h_ = min(1280, sw_ - 60), min(780, sh_ - 110)
        s.root.geometry(f"{w_}x{h_}+{(sw_ - w_) // 2}+{max(0, (sh_ - h_) // 3)}"); s.root.minsize(1100, 600)
        s.root.configure(fg_color=BG); s.root.protocol("WM_DELETE_WINDOW", s.on_close)
        s.root.after(400, s.set_icon)
        s.build(); s.make_tray()
        if "--minimized" in sys.argv and s.icon: s.root.withdraw()
        s.connect()
        threading.Thread(target=s.loop, daemon=True).start()
        s.tick(); s.root.mainloop()

    def set_icon(s):
        try:
            buf = io.BytesIO(); logo_img(64).save(buf, "PNG")
            s.icon_ph = tk.PhotoImage(data=base64.b64encode(buf.getvalue())); s.root.iconphoto(False, s.icon_ph)
        except Exception: pass

    # ---------- UI ----------
    def navtext(s, k):
        if k == "settings": return T("p_settings")
        return f"{T('p_' + k)}   {len(s.devs) if k == 'all' else sum(1 for d in s.devs if d.cat == k)}"

    def later(s): s.root.after(30, s.show_editor)

    def build(s):
        for w in s.root.winfo_children(): w.destroy()
        r = s.root; r.grid_columnconfigure(1, weight=1); r.grid_rowconfigure(0, weight=1)
        side = ctk.CTkFrame(r, width=224, corner_radius=0, fg_color=SIDE)
        side.grid(row=0, column=0, sticky="ns"); side.grid_propagate(False)
        if logo_img:
            try:
                im = logo_img(128); s.logo_ci = ctk.CTkImage(light_image=im, dark_image=im, size=(64, 64))
                ctk.CTkLabel(side, text="", image=s.logo_ci).pack(pady=(22, 0))
            except Exception: pass
        s.logo = ctk.CTkLabel(side, text="AutoLight", font=F(24, "bold"), text_color=ACC2); s.logo.pack(pady=(6, 0))
        ctk.CTkLabel(side, text=T("sub"), font=F(12), text_color=MUT).pack(pady=(0, 16))
        s.nav = {}
        def nb(k, side_="top"):
            b = ctk.CTkButton(side, text=s.navtext(k), anchor="w", height=38, corner_radius=10, font=F(13), fg_color="transparent",
                              hover_color=CARD2, text_color=FG, command=lambda: s.go(k))
            b.pack(fill="x", padx=12, pady=2, side=side_); s.nav[k] = b
        for k in PAGES[:-1]: nb(k)
        ctk.CTkLabel(side, text=f"v{VER}", font=F(11), text_color=MUT).pack(side="bottom", pady=10)
        s.stat = ctk.CTkLabel(side, text="", font=F(12), text_color=MUT); s.stat.pack(side="bottom", pady=2)
        ctk.CTkButton(side, text="⟳  " + T("rescan"), height=38, corner_radius=10, font=F(13), fg_color=ACC, hover_color=ACC2,
                      command=lambda: s.connect(True)).pack(side="bottom", fill="x", padx=12, pady=6)
        nb("settings", "bottom")
        main = ctk.CTkFrame(r, corner_radius=0, fg_color=BG); main.grid(row=0, column=1, sticky="nsew")
        main.grid_rowconfigure(1, weight=1); main.grid_columnconfigure(0, weight=1)
        top = ctk.CTkFrame(main, fg_color="transparent"); top.grid(row=0, column=0, sticky="ew", padx=24, pady=(18, 6))
        s.title = ctk.CTkLabel(top, text="", font=F(24, "bold")); s.title.pack(side="left")
        s.msw = ctk.CTkSwitch(top, text=T("master"), font=F(13), progress_color=ACC, command=s.toggle_master); s.msw.pack(side="right")
        if s.cfg["global"]["master"]: s.msw.select()
        s.body = ctk.CTkFrame(main, fg_color="transparent"); s.body.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 12))
        s.body.grid_columnconfigure(2, weight=1); s.body.grid_rowconfigure(1, weight=1)
        s.go(s.page)

    def go(s, page):
        s.page = page
        for k, b in s.nav.items(): b.configure(fg_color=CARD2 if k == page else "transparent")
        s.title.configure(text=T("p_" + page)); s.show_page()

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
            if s.page == "all": head, sub = T("nodev"), T("nodev_sub")
            else: head, sub = "✗  " + T("unsup"), T("unsup_sub", x=T("e_" + s.page))
            ctk.CTkLabel(box, text=head, font=F(20, "bold"), text_color=BAD).pack(padx=50, pady=(30, 6))
            ctk.CTkLabel(box, text=sub, font=F(13), text_color=MUT, justify="center").pack(padx=50, pady=(0, 30)); return
        pills = ctk.CTkScrollableFrame(s.body, orientation="horizontal", height=70, fg_color="transparent", corner_radius=0)
        pills.grid(row=0, column=0, columnspan=3, sticky="ew")
        for d in devs:
            st = "✓ " + T("ok") if d.level == "full" else ("◐ " + T("lim") if d.level == "static" else "✗ " + T("unsup"))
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
        c = [(T("cap_color"), col), (T("cap_bright"), col), (T("cap_speed"), full), (T("cap_fx"), full), (T("cap_led"), full and d.n > 1),
             (T("cap_idle"), col), (T("cap_custom"), col)]
        if d.matrix: c.append((f"{T('cap_matrix')} {d.matrix[0]}×{d.matrix[1]}", True))
        if len(d.zinfo) > 1: c.append((f"{T('cap_zones')} ({len(d.zinfo)})", True))
        c.append((T("cap_sections"), full and d.n >= 4))
        if d.cat == "keyboard": c += [(T("cap_perkey"), full and d.n > 1), (T("cap_keywave"), full and d.n > 1), (T("cap_groups"), full and d.n > 1)]
        c.append((T("cap_music"), full and HAVE_AUDIO and d.n > 1))
        c.append((T("cap_snd"), col and HAVE_AUDIO))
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

    def color_panel(s, d, col):
        cs = s.sec(col, T("color"))
        prev = ctk.CTkFrame(cs, height=34, corner_radius=10, fg_color=hexc(d.color)); prev.pack(fill="x", padx=14, pady=(0, 8))
        row = ctk.CTkFrame(cs, fg_color="transparent"); row.pack(fill="x", padx=14)
        ents, hsl, hv = [], [], list(colorsys.rgb_to_hsv(*[v / 255 for v in d.color]))
        favs = s.cfg["global"].setdefault("favs", [])
        def setcol(c, src=""):
            c = tuple(int(max(0, min(255, v))) for v in c)
            if src != "init": d.set("color", c)
            hh, ss_, vv = colorsys.rgb_to_hsv(*[v / 255 for v in c])
            if ss_ > 0 and vv > 0: hv[0] = hh
            hv[1], hv[2] = ss_, vv
            prev.configure(fg_color=hexc(c))
            if src != "wheel": wheel.set(c)
            if src != "hex": hexe.delete(0, "end"); hexe.insert(0, hexc(c).upper())
            if src != "rgb":
                for e_, v in zip(ents, c): e_.delete(0, "end"); e_.insert(0, str(v))
            for (nm, sl_, lb_), v in zip(hsl, (hv[0] * 360, hv[1] * 100, hv[2] * 100)):
                if src != "hsv": sl_.set(v)
                lb_.configure(text=f"{nm}: {int(v)}")
        wheel = Wheel(row, d.color, lambda c: setcol([v * hv[2] if hv[2] > .02 else v for v in c], "wheel")); wheel.pack(side="left")
        s.swatches(row, setcol).pack(side="left", padx=14)
        hr = ctk.CTkFrame(cs, fg_color="transparent"); hr.pack(anchor="w", padx=14, pady=(10, 0))
        ctk.CTkLabel(hr, text=T("hexcode"), font=F(13, "bold")).pack(side="left", padx=(0, 8))
        hexe = ctk.CTkEntry(hr, width=110, justify="center", placeholder_text="#RRGGBB"); hexe.pack(side="left")
        def applyhex(_=None):
            t = hexe.get().strip().lstrip("#")
            if len(t) == 3: t = "".join(ch * 2 for ch in t)
            try:
                if len(t) == 6: setcol(unhex(t), "hex")
            except Exception: pass
        hexe.bind("<Return>", applyhex); hexe.bind("<FocusOut>", applyhex)
        er = ctk.CTkFrame(cs, fg_color="transparent"); er.pack(anchor="w", padx=14, pady=(8, 4))
        def applyrgb(_=None):
            try: setcol([int(e_.get()) for e_ in ents], "rgb")
            except Exception: pass
        for ch in "RGB":
            ctk.CTkLabel(er, text=ch, font=F(13, "bold")).pack(side="left", padx=(6, 2))
            e_ = ctk.CTkEntry(er, width=56, justify="center"); e_.pack(side="left")
            e_.bind("<Return>", applyrgb); e_.bind("<FocusOut>", applyrgb); ents.append(e_)
        def hsvcmd(_=None): setcol(hsv(hsl[0][1].get() / 360, hsl[1][1].get() / 100, hsl[2][1].get() / 100), "hsv")
        for nm, hi in ((T("hue"), 360), (T("sat"), 100), (T("val"), 100)):
            fr = ctk.CTkFrame(cs, fg_color="transparent"); fr.pack(fill="x", padx=14, pady=1)
            lb = ctk.CTkLabel(fr, text="", width=150, anchor="w", font=F(12)); lb.pack(side="left")
            sl = ctk.CTkSlider(fr, from_=0, to=hi, number_of_steps=hi, progress_color=ACC, button_color=ACC2, command=hsvcmd)
            sl.pack(side="left", fill="x", expand=True); hsl.append((nm, sl, lb))
        ctk.CTkLabel(cs, text=T("saved"), font=F(13, "bold"), text_color=MUT).pack(anchor="w", padx=14, pady=(10, 0))
        ff = ctk.CTkFrame(cs, fg_color="transparent"); ff.pack(fill="x", padx=10)
        def drawfav():
            for w in ff.winfo_children(): w.destroy()
            for i, hc in enumerate(favs):
                b = ctk.CTkButton(ff, text="", width=26, height=26, corner_radius=13, fg_color=hc, hover_color=hc, command=lambda hc=hc: setcol(unhex(hc)))
                b.grid(row=i // 9, column=i % 9, padx=3, pady=3)
                b.bind("<Button-3>", lambda e, hc=hc: (favs.remove(hc), STATE.__setitem__("dirty", True), drawfav()))
        def addfav():
            hc = hexc(d.color)
            if hc not in favs: favs.append(hc); del favs[:-18]; STATE["dirty"] = True; drawfav()
        drawfav()
        ctk.CTkButton(cs, text=T("save_col"), height=30, fg_color=CARD2, hover_color="#2a2f40", command=addfav).pack(anchor="w", padx=14, pady=(6, 2))
        ctk.CTkLabel(cs, text=T("fav_hint"), font=F(11), text_color=MUT).pack(anchor="w", padx=14, pady=(0, 12))
        setcol(d.color, "init")

    def palette_panel(s, d, col):
        pp = s.sec(col, T("palette"))
        if d.effect in USEPAL_FX:
            usw = ctk.CTkSwitch(pp, text=T("use_pal"), font=F(13), progress_color=ACC, command=lambda: d.set("use_pal", bool(usw.get())))
            usw.pack(anchor="w", padx=14, pady=(0, 6))
            if d.use_pal: usw.select()
        fr = ctk.CTkFrame(pp, fg_color="transparent"); fr.pack(fill="x", padx=10)
        def draw():
            for w in fr.winfo_children(): w.destroy()
            for i, c in enumerate(d.pc()):
                ctk.CTkButton(fr, text="", width=30, height=30, corner_radius=15, fg_color=hexc(c), hover_color=hexc(c),
                              command=lambda i=i: rem(i)).grid(row=i // 8, column=i % 8, padx=3, pady=3)
        def rem(i):
            if len(d.pal) > i: d.pal.pop(i); d.touch(); draw()
        def add(): d.pal.append(tuple(d.color)); del d.pal[:-12]; d.touch(); draw()
        def clr(): d.pal.clear(); d.touch(); draw()
        draw()
        br = ctk.CTkFrame(pp, fg_color="transparent"); br.pack(anchor="w", padx=10, pady=(4, 2))
        ctk.CTkButton(br, text=T("pal_add"), height=30, fg_color=ACC, hover_color=ACC2, command=add).pack(side="left", padx=4)
        ctk.CTkButton(br, text=T("pal_clear"), height=30, fg_color=CARD2, hover_color="#2a2f40", command=clr).pack(side="left", padx=4)
        ctk.CTkLabel(pp, text=T("pal_hint"), font=F(11), text_color=MUT, wraplength=420, justify="left").pack(anchor="w", padx=14, pady=(0, 12))

    def sections_panel(s, d, col):
        sp = s.sec(col, T("sections"))
        top = ctk.CTkFrame(sp, fg_color="transparent"); top.pack(anchor="w", padx=14, pady=(0, 6))
        ctk.CTkLabel(top, text=T("sec_n"), font=F(13)).pack(side="left", padx=(0, 8))
        on_ = ctk.CTkOptionMenu(top, values=["2", "3", "4", "5", "6"], width=70, fg_color=CARD2, button_color=ACC, dropdown_fg_color=CARD2,
                                command=lambda v: (d.sec.__setitem__("n", int(v)), d.touch(), s.later()))
        on_.set(str(d.sec["n"])); on_.pack(side="left", padx=(0, 14))
        dn = {"x": T("left_right"), "y": T("top_bottom")}; dinv = {v: k for k, v in dn.items()}
        od = ctk.CTkOptionMenu(top, values=list(dn.values()), width=150, fg_color=CARD2, button_color=ACC, dropdown_fg_color=CARD2,
                               command=lambda v: (d.sec.__setitem__("dir", dinv[v]), d.touch()))
        od.set(dn.get(d.sec.get("dir", "x"), dn["x"])); od.pack(side="left")
        fxn = {f: T("fx_" + f) for f in GROUP_FX}; finv = {v: k for k, v in fxn.items()}
        for k in range(d.sec["n"]):
            r = ctk.CTkFrame(sp, fg_color="transparent"); r.pack(fill="x", padx=14, pady=3)
            sat = ctk.CTkLabel(r, text="", width=26, height=26, corner_radius=13, fg_color=hexc(d.sec["col"][k])); sat.pack(side="left")
            ctk.CTkLabel(r, text=f"  {T('section')} {k + 1}", font=F(13), width=90, anchor="w").pack(side="left")
            om = ctk.CTkOptionMenu(r, values=list(fxn.values()), width=120, fg_color=CARD2, button_color=ACC, dropdown_fg_color=CARD2,
                                   command=lambda v, k=k: (d.sec["fx"].__setitem__(k, finv[v]), d.touch()))
            om.set(fxn.get(d.sec["fx"][k], fxn["static"])); om.pack(side="left", padx=4)
            ctk.CTkButton(r, text=T("apply_c"), width=96, height=28, fg_color=ACC, hover_color=ACC2,
                          command=lambda k=k, sat=sat: (d.sec["col"].__setitem__(k, list(d.color)), d.touch(), sat.configure(fg_color=hexc(d.color)))).pack(side="right", padx=2)
        ctk.CTkFrame(sp, height=8, fg_color="transparent").pack()

    def groups_panel(s, d, col):
        gp = s.sec(col, T("groups"))
        ctk.CTkLabel(gp, text=T("groups_hint"), text_color=MUT, font=F(12), wraplength=430, justify="left").pack(anchor="w", padx=14, pady=(0, 6))
        sel = set(); km = KeyMap(gp, d, None, sel); km.pack(padx=14, pady=(0, 8), anchor="w")
        fxn = {f: T("fx_" + f) for f in GROUP_FX}; finv = {v: k for k, v in fxn.items()}
        row = ctk.CTkFrame(gp, fg_color="transparent"); row.pack(anchor="w", padx=10, pady=(0, 6))
        om = ctk.CTkOptionMenu(row, values=list(fxn.values()), width=130, fg_color=CARD2, button_color=ACC, dropdown_fg_color=CARD2)
        om.set(fxn["static"]); om.pack(side="left", padx=4)
        def create():
            if sel: d.groups.append({"keys": sorted(sel), "fx": finv[om.get()], "col": list(d.color)}); d.touch(); s.later()
        def clear(): sel.clear(); km.refresh()
        ctk.CTkButton(row, text=T("g_create"), height=30, fg_color=ACC, hover_color=ACC2, command=create).pack(side="left", padx=4)
        ctk.CTkButton(row, text=T("g_clear"), height=30, fg_color=CARD2, hover_color="#2a2f40", command=clear).pack(side="left", padx=4)
        for gi, g in enumerate(d.groups):
            r = ctk.CTkFrame(gp, fg_color="transparent"); r.pack(fill="x", padx=14, pady=2)
            ctk.CTkLabel(r, text="", width=22, height=22, corner_radius=11, fg_color=hexc(g["col"])).pack(side="left")
            ctk.CTkLabel(r, text=f"  {T('group')} {gi + 1} · {len(g['keys'])} {T('g_keys')} · {T('fx_' + g['fx'])}", font=F(12)).pack(side="left")
            ctk.CTkButton(r, text=T("delete"), width=64, height=26, fg_color=CARD2, hover_color="#2a2f40",
                          command=lambda gi=gi: (d.groups.pop(gi), d.touch(), s.later())).pack(side="right")
        ctk.CTkFrame(gp, height=8, fg_color="transparent").pack()

    def show_editor(s):
        for c in (s.c_fx, s.c_mid, s.c_col):
            for w in c.winfo_children(): w.destroy()
        d = s.cur
        if not d: return
        mid, col = s.c_mid, s.c_col
        ctk.CTkLabel(s.c_fx, text=T("effects"), font=F(13, "bold"), text_color=MUT).pack(anchor="w", padx=8, pady=(4, 6))
        if d.level == "none": ctk.CTkLabel(s.c_fx, text="✗ " + T("unsup"), text_color=BAD, font=F(13), wraplength=160).pack(anchor="w", padx=8)
        else:
            for fx in d.fxlist:
                sel = fx == d.effect
                ctk.CTkButton(s.c_fx, text=f"{EFX[fx]}   {T('fx_' + fx)}", anchor="w", height=42, corner_radius=10, font=F(13), fg_color=ACC if sel else CARD,
                              hover_color=ACC2 if sel else CARD2, text_color=FG,
                              command=lambda fx=fx: (d.set("effect", fx), s.later())).pack(fill="x", padx=4, pady=3)
        # --- orta sütun ---
        h = s.sec(mid, None)
        ctk.CTkLabel(h, text=d.d.name, font=F(17, "bold"), wraplength=280, justify="left").pack(anchor="w", padx=14, pady=(12, 0))
        try: info = f"{d.d.type.name.title()} · {d.n} LED"
        except Exception: info = f"{d.n} LED"
        if d.cat == "keyboard": info += f" · {T(d.kb_size())}"
        ctk.CTkLabel(h, text=info, text_color=MUT, font=F(12), wraplength=280, justify="left").pack(anchor="w", padx=14)
        chips = s.caps(d)
        for i in range(0, len(chips), 2):
            row = ctk.CTkFrame(h, fg_color="transparent"); row.pack(anchor="w", padx=10, pady=(6 if i == 0 else 0, 0))
            for txt, ok in chips[i:i + 2]:
                ctk.CTkLabel(row, text=("✓ " if ok else "✗ ") + txt, text_color=OK if ok else BAD, fg_color=CARD2, corner_radius=8,
                             height=24, width=138, font=F(12), anchor="w").pack(side="left", padx=3, pady=2)
        sw = ctk.CTkSwitch(h, text=T("dev_on"), font=F(13), progress_color=ACC, command=lambda: (d.set("on", bool(sw.get())), s.paint_cards()))
        sw.pack(anchor="w", padx=14, pady=(8, 12))
        if d.on: sw.select()
        if d.level == "none":
            ctk.CTkLabel(col, text="✗ " + T("nocolor"), text_color=BAD, font=F(14)).pack(pady=40); return
        a = s.sec(mid, T("adjust"))
        s.slider(a, T("bright"), d, "bright", unit="%")
        if d.effect in ANIM_FX: s.slider(a, T("speed"), d, "speed")
        if d.effect in WIDTH_FX: s.slider(a, T("width"), d, "width")
        if HAVE_AUDIO:
            sn = s.sec(mid, T("snd"))
            snm = {"off": T("snd_off"), "pulse": T("snd_pulse"), "vu": T("snd_vu")}; sinv = {v: k for k, v in snm.items()}
            so = ctk.CTkOptionMenu(sn, values=list(snm.values()), width=200, fg_color=CARD2, button_color=ACC, dropdown_fg_color=CARD2,
                                   command=lambda v: d.set("snd", sinv[v]))
            so.set(snm[d.snd]); so.pack(anchor="w", padx=14, pady=(0, 4))
            ctk.CTkLabel(sn, text=T("snd_hint"), font=F(11), text_color=MUT, wraplength=280, justify="left").pack(anchor="w", padx=14, pady=(0, 10))
        ids = s.sec(mid, T("idle"))
        isw = ctk.CTkSwitch(ids, text=T("idle_sw"), font=F(13), progress_color=ACC, command=lambda: d.set("idle_on", bool(isw.get())))
        isw.pack(anchor="w", padx=14, pady=(0, 4))
        if d.idle_on: isw.select()
        s.slider(ids, T("after"), d, "idle_s", 5, 300, " s")
        pr = ctk.CTkFrame(ids, fg_color="transparent"); pr.pack(anchor="w", padx=14)
        for sec_ in (10, 20, 30, 60):
            ctk.CTkButton(pr, text=f"{sec_}s", width=52, height=26, fg_color=CARD2, hover_color="#2a2f40",
                          command=lambda v=sec_: (d.set("idle_s", v), s.later())).pack(side="left", padx=2, pady=4)
        names = {"dim": T("dim"), "off": T("fx_off")}; names.update({f: T("fx_" + f) for f in d.fxlist if f not in ("off", "keywave", "perkey", "sections")})
        inv = {v: k for k, v in names.items()}
        ctk.CTkLabel(ids, text=T("then"), font=F(13)).pack(anchor="w", padx=14, pady=(6, 0))
        om = ctk.CTkOptionMenu(ids, values=list(names.values()), width=200, fg_color=CARD2, button_color=ACC, dropdown_fg_color=CARD2,
                               command=lambda v: (d.set("idle_fx", inv[v]), s.later()))
        om.set(names.get(d.idle_fx, T("dim"))); om.pack(anchor="w", padx=14, pady=(2, 6))
        if d.idle_fx not in ("dim", "off"):
            s.swatches(ids, lambda c: d.set("idle_color", c), 5, 2).pack(anchor="w", padx=10, pady=(0, 6))
        ctk.CTkFrame(ids, height=6, fg_color="transparent").pack()
        cu = s.sec(mid, T("custom"))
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
        ctk.CTkButton(br, text=T("new"), width=80, height=30, fg_color=ACC, hover_color=ACC2, command=new).pack(side="left", padx=3)
        ctk.CTkButton(br, text=T("save"), width=70, height=30, fg_color=CARD2, hover_color="#2a2f40", command=save).pack(side="left", padx=3)
        ctk.CTkButton(br, text=T("delete"), width=70, height=30, fg_color=CARD2, hover_color="#2a2f40", command=delete).pack(side="left", padx=3)
        ctk.CTkButton(mid, text=T("apply_all"), height=36, fg_color=CARD2, hover_color="#2a2f40", command=lambda: s.apply_all(d)).pack(anchor="w", padx=6, pady=8)
        # --- renk sütunu ---
        if d.effect in PICK_FX or (d.cat == "keyboard" and d.n > 1): s.color_panel(d, col)
        else: ctk.CTkLabel(s.sec(col, None), text=T("own"), text_color=MUT, font=F(13)).pack(padx=14, pady=14)
        if d.effect in PAL_FX or d.effect in USEPAL_FX: s.palette_panel(d, col)
        if d.effect == "sections": s.sections_panel(d, col)
        if d.effect == "keywave":
            ctk.CTkLabel(col, text=T("kw_note"), text_color=MUT, font=F(11), wraplength=420, justify="left").pack(anchor="w", padx=10)
        if len(d.zinfo) > 1 and d.effect in COLOR_FX and d.effect != "perkey":
            z = s.sec(col, T("zones"))
            for zi, zo, st, cnt in d.zinfo:
                r = ctk.CTkFrame(z, fg_color="transparent"); r.pack(fill="x", padx=14, pady=3)
                sat = ctk.CTkLabel(r, text="", width=26, height=26, corner_radius=13, fg_color=hexc(d.zcol[zi]) if zi in d.zcol else CARD2)
                sat.pack(side="left"); ctk.CTkLabel(r, text=f"  {getattr(zo, 'name', '') or T('zone') + ' ' + str(zi + 1)}", font=F(13)).pack(side="left")
                ctk.CTkButton(r, text=T("reset"), width=64, height=28, fg_color=CARD2, hover_color="#2a2f40",
                              command=lambda zi=zi, sat=sat: (d.zcol.pop(zi, None), d.touch(), sat.configure(fg_color=CARD2))).pack(side="right", padx=2)
                ctk.CTkButton(r, text=T("apply_c"), width=100, height=28, fg_color=ACC, hover_color=ACC2,
                              command=lambda zi=zi, sat=sat: (d.zcol.__setitem__(zi, d.color), d.touch(), sat.configure(fg_color=hexc(d.color)))).pack(side="right", padx=2)
            ctk.CTkFrame(z, height=8, fg_color="transparent").pack()
        if d.effect == "perkey" and d.cat == "keyboard":
            k = s.sec(col, T("vkb"))
            ctk.CTkLabel(k, text=T("vkb_hint"), text_color=MUT, font=F(12)).pack(anchor="w", padx=14, pady=(0, 6))
            km = KeyMap(k, d, lambda: d.color); km.pack(padx=14, pady=(0, 8), anchor="w")
            br2 = ctk.CTkFrame(k, fg_color="transparent"); br2.pack(anchor="w", padx=14, pady=(0, 14))
            def fill(): d.pk = {i: d.color for i in range(d.n)}; d.touch(); km.refresh()
            def clr(): d.pk = {}; d.touch(); km.refresh()
            ctk.CTkButton(br2, text=T("fill"), width=100, fg_color=ACC, hover_color=ACC2, command=fill).pack(side="left", padx=(0, 6))
            ctk.CTkButton(br2, text=T("clear"), width=100, fg_color=CARD2, hover_color="#2a2f40", command=clr).pack(side="left")
        if d.cat == "keyboard" and d.n > 1: s.groups_panel(d, col)

    def apply_all(s, src):
        for d in s.devs:
            if d.level == "none": continue
            if src.effect in d.fxlist and src.effect != "perkey": d.effect = src.effect
            d.color, d.bright, d.speed, d.width = src.color, src.bright, src.speed, src.width
            d.pal, d.use_pal, d.snd = list(src.pal), src.use_pal, src.snd; d.touch()

    def settings_view(s):
        g = s.cfg["global"]; box = ctk.CTkFrame(s.body, fg_color=CARD, corner_radius=14); box.grid(row=1, column=0, columnspan=2, sticky="nw", padx=6, pady=6)
        ctk.CTkLabel(box, text=T("language"), font=F(13)).pack(anchor="w", padx=20, pady=(20, 2))
        names = {"auto": T("lang_auto"), "tr": "Türkçe", "en": "English"}; inv = {v: k for k, v in names.items()}
        def chg(v): g["lang"] = inv[v]; set_lang(g["lang"]); STATE["dirty"] = True; s.root.after(30, s.build)
        om = ctk.CTkOptionMenu(box, values=list(names.values()), width=200, fg_color=CARD2, button_color=ACC, dropdown_fg_color=CARD2, command=chg)
        om.set(names[g["lang"]]); om.pack(anchor="w", padx=20, pady=(0, 10))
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
        try: img = logo_img(64)
        except Exception:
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
                if any((d.effect == "music" or d.snd != "off") and d.on for d in devs): s.audio.start(); lvl = min(1.0, s.audio.poll() ** .5 * 1.6)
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
