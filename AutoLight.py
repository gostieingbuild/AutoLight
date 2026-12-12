# AutoLight - hafif RGB kontrol uygulaması (OpenRGB motoru içinde gömülü gelir)
import tkinter as tk
from tkinter import ttk, colorchooser, messagebox
import threading, time, math, colorsys, os, sys, subprocess, random, json

from openrgb import OpenRGBClient
from openrgb.utils import RGBColor
try: from pynput import keyboard
except Exception: keyboard = None
try:
    import pystray
    from PIL import Image, ImageDraw
except Exception: pystray = None

APP = "AutoLight"
BASE = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
DATA = os.path.join(os.environ.get("APPDATA", BASE), APP)
os.makedirs(DATA, exist_ok=True)
CFG = os.path.join(DATA, "settings.json")
NOWIN = 0x08000000
BG, PANEL, ACC, FG = "#0d0f1a", "#161a2b", "#7c5cff", "#e8e9f5"
EFFECTS = ["Sabit", "Nefes", "Gökkuşağı", "Renkli Dalga", "Tuş Dalgası", "Kapalı"]
ROWS = ["1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm"]
ripples, rlock, pressed = [], threading.Lock(), set()
FIELDS = ("on", "effect", "color", "bright", "speed", "width")


def hsv(h, s=1.0, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return (r * 255, g * 255, b * 255)


def lower_priority():  # oyun performansını etkilememesi için düşük öncelik
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)
    except Exception: pass


def sh(*a):
    try: return subprocess.run(a, capture_output=True, creationflags=NOWIN).returncode == 0
    except Exception: return False


class Dev:
    def __init__(self, d, key, saved):
        self.d, self.n, self.key = d, len(d.leds), key
        self.on, self.effect = True, "Gökkuşağı"
        self.color, self.bright, self.speed, self.width = (124, 92, 255), 100, 50, 30
        for k, v in saved.get(key, {}).items():
            if k in FIELDS: setattr(self, k, tuple(v) if k == "color" else v)
        self.supported, self.matrix, self.last, self.lastt = True, "", None, 0
        try:
            names = [m.name.lower() for m in d.modes]
            if "direct" in names: d.set_mode("direct")
            elif "custom" in names: d.set_mode("custom")
            else: self.supported = False
        except Exception:
            self.supported = False
        self.pos = self.layout()

    def layout(self):
        pos = [(i / max(1, self.n - 1), 0.5) for i in range(self.n)]
        try:
            for z in self.d.zones:
                mm = getattr(z, "matrix_map", None)
                if not mm: continue
                h, w = len(mm), len(mm[0])
                self.matrix = f"{w}x{h}"
                for r, row in enumerate(mm):
                    for c, idx in enumerate(row):
                        if idx is None: continue
                        try: gid = z.leds[idx].id
                        except Exception: gid = idx
                        if gid < self.n: pos[gid] = (c / max(1, w - 1), r / max(1, h - 1))
        except Exception: pass
        return pos

    def render(self, t):
        b, sp = self.bright / 100, max(0.05, self.speed / 50)
        w = max(0.05, self.width / 100)
        out = []
        with rlock: rp = list(ripples)
        for x, y in self.pos:
            if not self.on or self.effect == "Kapalı": c = (0, 0, 0)
            elif self.effect == "Sabit": c = self.color
            elif self.effect == "Nefes":
                k = (math.sin(t * sp * 2) + 1) / 2
                c = tuple(v * k for v in self.color)
            elif self.effect == "Gökkuşağı": c = hsv(x * (0.3 + w * 2) - t * 0.2 * sp)
            elif self.effect == "Renkli Dalga":
                k = ((math.sin(x * 6.283 / (w * 1.5 + 0.1) - t * 3 * sp) + 1) / 2) ** 2
                c = tuple(v * k for v in self.color)
            else:
                c = [v * 0.08 for v in self.color]
                for x0, t0 in rp:
                    age = t - t0
                    k = max(0, 1 - abs(abs(x - x0) - age * sp * 0.8) / (w * 0.5 + 0.02)) * max(0, 1 - age / 2.5)
                    for i in range(3): c[i] += self.color[i] * k
            out.append(RGBColor(*[int(min(255, max(0, v * b))) for v in c]))
        return out


class App:
    def __init__(self):
        lower_priority()
        try: self.saved = json.load(open(CFG, encoding="utf-8"))
        except Exception: self.saved = {}
        self.devs, self.cur, self.running, self.cmds = [], None, True, []
        self.proc, self.client, self.dirty, self.lastsave, self.fps = None, None, False, 0, 24
        self.root = tk.Tk()
        self.root.title(APP); self.root.geometry("780x560"); self.root.configure(bg=BG)
        self.build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.make_tray()
        if "--minimized" in sys.argv and pystray: self.root.withdraw()
        self.connect()
        threading.Thread(target=self.loop, daemon=True).start()
        if keyboard:
            keyboard.Listener(on_press=self.on_key, on_release=lambda k: pressed.discard(k), daemon=True).start()
        self.tick()
        self.root.mainloop()

    # ---------- UI ----------
    def build_ui(self):
        st = ttk.Style(); st.theme_use("clam")
        st.configure("TCombobox", fieldbackground=PANEL, background=PANEL, foreground=FG)
        self.title = tk.Label(self.root, text="AutoLight", font=("Segoe UI", 22, "bold"), bg=BG, fg=ACC)
        self.title.pack(anchor="w", padx=16, pady=(10, 0))
        self.status = tk.Label(self.root, text="", bg=BG, fg="#8a8fb0"); self.status.pack(anchor="w", padx=18)
        main = tk.Frame(self.root, bg=BG); main.pack(fill="both", expand=True, padx=12, pady=8)
        left = tk.Frame(main, bg=PANEL); left.pack(side="left", fill="y")
        tk.Label(left, text="Aygıtlar", bg=PANEL, fg=FG, font=("Segoe UI", 11, "bold")).pack(pady=6)
        self.lb = tk.Listbox(left, width=30, bg=PANEL, fg=FG, selectbackground=ACC, bd=0, highlightthickness=0, font=("Segoe UI", 10))
        self.lb.pack(fill="y", expand=True, padx=6, pady=4)
        self.lb.bind("<<ListboxSelect>>", self.select)
        tk.Button(left, text="Yeniden Tara", command=self.connect, bg=ACC, fg="white", bd=0).pack(pady=6, padx=6, fill="x")
        r = tk.Frame(main, bg=PANEL); r.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.info = tk.Label(r, text="Soldan aygıt seçin", bg=PANEL, fg=FG, justify="left", font=("Segoe UI", 10))
        self.info.pack(anchor="w", padx=14, pady=10)
        self.v_on = tk.BooleanVar(value=True)
        tk.Checkbutton(r, text="Aygıt aktif", variable=self.v_on, command=lambda: self.set("on", self.v_on.get()), bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL).pack(anchor="w", padx=14)
        self.v_ef = tk.StringVar()
        cb = ttk.Combobox(r, textvariable=self.v_ef, values=EFFECTS, state="readonly")
        cb.pack(fill="x", padx=14, pady=8); cb.bind("<<ComboboxSelected>>", lambda e: self.set("effect", self.v_ef.get()))
        self.cbtn = tk.Button(r, text="Renk Seç", command=self.pick, bd=0, fg="white", bg=ACC)
        self.cbtn.pack(fill="x", padx=14, pady=4)
        self.sl = {}
        for key, name in (("bright", "Parlaklık"), ("speed", "Hız"), ("width", "Kalınlık")):
            tk.Label(r, text=name, bg=PANEL, fg=FG).pack(anchor="w", padx=14)
            s = tk.Scale(r, from_=1, to=100, orient="horizontal", bg=PANEL, fg=FG, troughcolor=BG, highlightthickness=0, command=lambda v, k=key: self.set(k, int(v)))
            s.pack(fill="x", padx=14); self.sl[key] = s
        tk.Button(r, text="Ayarları tüm aygıtlara uygula", command=self.apply_all, bd=0, bg=BG, fg=FG).pack(pady=8)
        self.v_auto = tk.BooleanVar(value=sh("schtasks", "/query", "/tn", APP))
        tk.Checkbutton(r, text="Windows ile otomatik başlat", variable=self.v_auto, command=self.autostart, bg=PANEL, fg=FG, selectcolor=BG, activebackground=PANEL).pack(anchor="w", padx=14)

    def autostart(self):
        if self.v_auto.get():
            exe = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
            ok = sh("schtasks", "/create", "/tn", APP, "/tr", f'"{exe}" --minimized', "/sc", "onlogon", "/rl", "highest", "/f")
            if not ok: self.v_auto.set(False)
        else: sh("schtasks", "/delete", "/tn", APP, "/f")

    # ---------- Tray ----------
    def make_tray(self):
        self.icon = None
        if not pystray: return
        img = Image.new("RGB", (64, 64), BG)
        ImageDraw.Draw(img).ellipse((8, 8, 56, 56), fill=ACC)
        menu = pystray.Menu(pystray.MenuItem("Göster", lambda i, m: self.cmds.append("show"), default=True),
                            pystray.MenuItem("Çıkış", lambda i, m: self.cmds.append("quit")))
        self.icon = pystray.Icon(APP, img, APP, menu); self.icon.run_detached()

    def on_close(self):
        if self.icon: self.root.withdraw()
        else: self.quit()

    def quit(self):
        self.running = False
        for d in self.devs:
            try: d.d.set_colors([RGBColor(0, 0, 0)] * d.n)
            except Exception: pass
        self.save()
        if self.icon: self.icon.stop()
        if self.proc:
            try: self.proc.terminate()
            except Exception: pass
        self.root.destroy()

    def tick(self):  # tüm UI işleri burada (thread-safe)
        while self.cmds:
            c = self.cmds.pop(0)
            if c == "show": self.root.deiconify(); self.root.lift()
            elif c == "quit": return self.quit()
            elif c == "refresh": self.refresh()
            elif c == "noserver": messagebox.showinfo(APP, "Işık motoru başlatılamadı.\nYönetici olarak çalıştırdığınızdan emin olun.")
        if self.root.state() != "withdrawn":
            self.title.config(fg="#%02x%02x%02x" % tuple(int(v) for v in hsv(time.time() * 0.1, 0.6, 1)))
        self.root.after(100, self.tick)

    # ---------- Aygıt ----------
    def connect(self):
        self.status.config(text="Aygıtlar taranıyor...")
        threading.Thread(target=self._connect, daemon=True).start()

    def _connect(self):
        client = None
        for attempt in range(25):
            try: client = OpenRGBClient(name=APP); break
            except Exception:
                if attempt == 0 and not self.proc: self.start_server()
                time.sleep(1)
        if not client: self.cmds.append("noserver"); return
        if self.proc: time.sleep(3)  # sunucu taramayı bitirsin
        try: client = OpenRGBClient(name=APP)
        except Exception: pass
        self.client = client
        self.devs = [Dev(d, f"{d.name}#{i}", self.saved) for i, d in enumerate(client.devices)]
        self.cmds.append("refresh")

    def start_server(self):
        for p in (os.path.join(BASE, "OpenRGB", "OpenRGB.exe"), os.path.join(BASE, "OpenRGB.exe")):
            if os.path.exists(p):
                self.proc = subprocess.Popen([p, "--server", "--startminimized"], cwd=os.path.dirname(p), creationflags=NOWIN | 0x4000)
                time.sleep(4); return

    def refresh(self):
        self.lb.delete(0, "end")
        for d in self.devs: self.lb.insert("end", ("✓ " if d.supported else "✗ ") + d.d.name)
        self.status.config(text=f"{len(self.devs)} aygıt bulundu")

    def select(self, _=None):
        if not self.lb.curselection(): return
        d = self.cur = self.devs[self.lb.curselection()[0]]
        sup = "Destekleniyor ✓" if d.supported else "Desteklenmiyor ✗ (doğrudan renk modu yok)"
        self.info.config(text=f"{d.d.name}\nTür: {d.d.type.name} | LED: {d.n}" + (f" | Matris: {d.matrix}" if d.matrix else "") + f"\n{sup}")
        self.v_on.set(d.on); self.v_ef.set(d.effect)
        for k, s in self.sl.items(): s.set(getattr(d, k))
        self.cbtn.config(bg="#%02x%02x%02x" % d.color)

    def set(self, k, v):
        if self.cur: setattr(self.cur, k, v); self.dirty = True

    def pick(self):
        if not self.cur: return
        c = colorchooser.askcolor(color="#%02x%02x%02x" % self.cur.color)[0]
        if c: self.set("color", tuple(int(x) for x in c)); self.cbtn.config(bg="#%02x%02x%02x" % self.cur.color)

    def apply_all(self):
        if not self.cur: return
        for d in self.devs:
            for k in FIELDS: setattr(d, k, getattr(self.cur, k))
        self.dirty = True

    def save(self):
        for d in self.devs: self.saved[d.key] = {k: getattr(d, k) for k in FIELDS}
        try: json.dump(self.saved, open(CFG, "w", encoding="utf-8"))
        except Exception: pass
        self.dirty = False

    # ---------- Motor ----------
    def on_key(self, key):
        if key in pressed: return
        pressed.add(key)
        ch = getattr(key, "char", None)
        x = random.random()
        if ch:
            for row in ROWS:
                if ch.lower() in row: x = (row.index(ch.lower()) + 1) / (len(row) + 2)
        with rlock:
            ripples.append((x, time.time()))
            while ripples and time.time() - ripples[0][1] > 3: ripples.pop(0)

    def loop(self):
        while self.running:
            t = time.time()
            for d in list(self.devs):
                if not d.supported: continue
                static = (not d.on) or d.effect in ("Sabit", "Kapalı")
                sig = (d.on, d.effect, d.color, d.bright)
                if static and sig == d.last and t - d.lastt < 3: continue  # değişmediyse gönderme
                try: d.d.set_colors(d.render(t), fast=True)
                except Exception: pass
                d.last, d.lastt = sig, t
            if self.dirty and t - self.lastsave > 2: self.save(); self.lastsave = t
            time.sleep(max(0.01, 1 / self.fps - (time.time() - t)))


if __name__ == "__main__":
    App()
