"""SlapWin - slap your laptop, it yelps back. / Vỗ vào laptop, laptop kêu.

How it works: listen to the built-in microphone. A slap on the laptop body sends
a vibration straight into the mic: a very short, very strong pulse well above the
background noise. When that pulse is detected, play a random sound from sounds/.

Runs on Windows and Linux (and macOS from source).
"""
import json
import locale
import math
import os
import queue
import random
import shutil
import subprocess
import sys
import time
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import messagebox, ttk

import miniaudio
import numpy as np

sd = None  # sounddevice, imported in load_sounddevice() (Linux may lack PortAudio)

if getattr(sys, "frozen", False):          # running from the PyInstaller build
    APP_DIR = Path(sys.executable).resolve().parent
    BUNDLE_DIR = Path(sys._MEIPASS)
else:
    APP_DIR = BUNDLE_DIR = Path(__file__).resolve().parent


# The app never creates files next to itself on its own:
#  - sounds are played straight from the bundle; a sounds/ folder next to the
#    app is used only if it exists (the user made it, or clicked "Sounds folder")
#  - settings go to the registry on Windows, ~/.config/SlapWin on Linux/macOS
SOUND_DIR = APP_DIR / "sounds"                 # optional custom sounds
DEFAULT_DIR = BUNDLE_DIR / "sounds"            # sounds bundled with the build
ICON_PNG = BUNDLE_DIR / "assets" / "icon.png"
REG_KEY = r"Software\SlapWin"
SETTINGS_FILE = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "SlapWin" / "settings.json"
SR = 44100
BLOCK = 441  # 10 ms per frame

# ----------------------------------------------------------------- i18n
LANGS = {"en": "English", "vi": "Tiếng Việt"}
T = {
    "en": {
        "language": "Language",
        "threshold": "Threshold (dBFS) — drag left = more sensitive",
        "volume": "Volume",
        "max_len": "Max length {sec:.1f}s",
        "by_force": "Slap harder, yell louder",
        "pause": "Pause",
        "resume": "Resume",
        "open_folder": "Sounds folder",
        "reload": "Reload sounds",
        "test": "Test sound",
        "loaded": "Loaded {n} sounds ({src}) — go on, slap it!",
        "src_builtin": "built-in",
        "src_folder": "sounds/ folder",
        "folder_made": "Created sounds/ next to the app with the built-in sounds. Edit it, then Reload.",
        "unreadable": "Couldn't read: {files}",
        "no_sounds": "No sound files in the sounds/ folder",
        "hit": "Slap! #{n}  force {db:.1f} dB  → {name}",
        "paused": "Paused",
        "listening": "Listening…",
        "mic_error": "Can't open the microphone: {err}",
        "no_portaudio_title": "PortAudio not found",
        "no_portaudio": ("SlapWin needs the PortAudio library to use the microphone.\n\n"
                         "Debian/Ubuntu:  sudo apt install libportaudio2\n"
                         "Fedora:  sudo dnf install portaudio\n"
                         "Arch:  sudo pacman -S portaudio\n\nDetails: {err}"),
    },
    "vi": {
        "language": "Ngôn ngữ",
        "threshold": "Ngưỡng (dBFS) — kéo trái = nhạy hơn",
        "volume": "Âm lượng",
        "max_len": "Dài tối đa {sec:.1f}s",
        "by_force": "Đánh mạnh thì kêu to hơn",
        "pause": "Tạm dừng",
        "resume": "Tiếp tục",
        "open_folder": "Thư mục âm thanh",
        "reload": "Tải lại âm thanh",
        "test": "Thử tiếng",
        "loaded": "Đã nạp {n} âm thanh ({src}) — vỗ vào máy thử đi!",
        "src_builtin": "có sẵn",
        "src_folder": "thư mục sounds/",
        "folder_made": "Đã tạo thư mục sounds/ cạnh app với các tiếng có sẵn. Sửa xong bấm Tải lại.",
        "unreadable": "Không đọc được: {files}",
        "no_sounds": "Chưa có file âm thanh nào trong thư mục sounds/",
        "hit": "Bốp! #{n}  lực {db:.1f} dB  → {name}",
        "paused": "Đã tạm dừng",
        "listening": "Đang nghe…",
        "mic_error": "Không mở được micro: {err}",
        "no_portaudio_title": "Thiếu PortAudio",
        "no_portaudio": ("SlapWin cần thư viện PortAudio để dùng micro.\n\n"
                         "Debian/Ubuntu:  sudo apt install libportaudio2\n"
                         "Fedora:  sudo dnf install portaudio\n"
                         "Arch:  sudo pacman -S portaudio\n\nChi tiết: {err}"),
    },
}


def system_lang():
    """'vi' if the OS is set to Vietnamese, else 'en'."""
    try:
        if os.name == "nt":
            import ctypes
            if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x2A:
                return "vi"
        for v in (os.environ.get("LANGUAGE"), os.environ.get("LC_ALL"),
                  os.environ.get("LANG"), locale.getlocale()[0]):
            if v and (v.lower().startswith("vi") or "vietnam" in v.lower()):
                return "vi"
    except Exception:
        pass
    return "en"


def load_settings():
    """Windows: registry HKCU\\Software\\SlapWin. Others: ~/.config/SlapWin/settings.json."""
    try:
        if os.name == "nt":
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY) as k:
                return json.loads(winreg.QueryValueEx(k, "settings")[0])
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_settings(data):
    text = json.dumps(data, ensure_ascii=False)
    try:
        if os.name == "nt":
            import winreg
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_KEY) as k:
                winreg.SetValueEx(k, "settings", 0, winreg.REG_SZ, text)
        else:
            SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
            SETTINGS_FILE.write_text(text, encoding="utf-8")
    except Exception as e:
        print(f"Can't save settings: {e}")


def load_sounddevice():
    """Returns None on success, or the error text (e.g. PortAudio missing on Linux)."""
    global sd
    try:
        import sounddevice
        sd = sounddevice
        return None
    except OSError as e:
        return str(e)


def open_folder(path):
    if sys.platform == "win32":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


# ----------------------------------------------------------------- audio
def to_db(x):
    return 20 * math.log10(max(x, 1e-9))


AUDIO_EXT = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".opus", ".wma"}
NATIVE_EXT = {".wav", ".mp3", ".flac", ".ogg"}  # decoded by miniaudio, nothing to install
FFMPEG = shutil.which("ffmpeg")


def lp(path):
    """Windows paths longer than 260 chars need the \\\\?\\ prefix."""
    s = os.path.abspath(path)
    return "\\\\?\\" + s if os.name == "nt" and not s.startswith("\\\\?\\") else s


def decode(path):
    """Decode an audio file -> float32 mono at SR."""
    if path.suffix.lower() in NATIVE_EXT:
        with open(lp(path), "rb") as f:
            d = miniaudio.decode(f.read(), output_format=miniaudio.SampleFormat.FLOAT32,
                                 nchannels=1, sample_rate=SR)
        return np.frombuffer(d.samples, np.float32).copy()
    if not FFMPEG:
        raise ValueError("ffmpeg is needed for this format")
    raw = subprocess.run(
        [FFMPEG, "-v", "error", "-i", lp(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
        capture_output=True, check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    return np.frombuffer(raw, np.float32).copy()


def prepare(a, max_sec):
    """Trim leading/trailing silence, normalize loudness, cap the length."""
    win = SR // 100  # 10 ms
    n = len(a) // win
    if n == 0:
        raise ValueError("empty file")
    env = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1))
    loud = np.where(env > env.max() * 10 ** (-35 / 20))[0]
    start = max(loud[0] - 3, 0) * win                  # keep 30 ms before the sound
    end = min(loud[-1] + 6, n) * win                   # and 60 ms after
    a = a[start:end]

    act = env[loud[0]: loud[-1] + 1]
    rms = np.sqrt(np.mean(act[act > env.max() * 0.1] ** 2))
    a = a * (10 ** (-18 / 20) / max(rms, 1e-6))        # target RMS -18 dBFS
    peak = np.abs(a).max()
    if peak > 0.97:                                    # never clip
        a = a * (0.97 / peak)

    limit = int(max_sec * SR)
    if len(a) > limit:                                 # too long -> cut + fade out
        fade = int(0.25 * SR)
        a = a[:limit].copy()
        a[-fade:] *= np.linspace(1, 0, fade)
    return a.astype(np.float32)


class Detector:
    """Runs in the audio thread: detects sudden pulses."""

    def __init__(self):
        self.threshold_db = -14.0   # minimum peak (dBFS) to count as a slap
        self.ratio = 6.0            # how many times louder than background (RMS)
        self.cooldown = 0.6         # seconds between two slaps
        self.bg = 0.003             # background RMS (slowly updated)
        self.prev_rms = 0.003
        self.mute_until = 0.0       # ignore the mic while our own sound plays
        self.last_hit = 0.0
        self.level_db = -90.0
        self.events = queue.Queue()
        self.stream = None

    def callback(self, indata, frames, t, status):
        x = indata[:, 0]
        x = x - x.mean()
        peak = float(np.abs(x).max())
        rms = float(np.sqrt(np.mean(x * x)))
        pdb = to_db(peak)
        self.level_db = pdb
        now = time.monotonic()

        if now >= self.mute_until:
            sudden = rms > self.ratio * self.bg and rms > 2.5 * self.prev_rms
            if pdb > self.threshold_db and sudden and now - self.last_hit > self.cooldown:
                self.last_hit = now
                self.events.put(pdb)
            elif rms < 4 * self.bg or rms < 0.002:
                # learn the background only from quiet frames
                self.bg = max(0.0005, 0.995 * self.bg + 0.005 * rms)
        self.prev_rms = max(rms, 1e-6)

    def start(self):
        self.stream = sd.InputStream(samplerate=SR, blocksize=BLOCK, channels=1,
                                     dtype="float32", callback=self.callback)
        self.stream.start()

    def stop(self):
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None


# ----------------------------------------------------------------- UI
class App:
    def __init__(self, root, settings):
        self.root = root
        self.settings = settings
        self.lang = settings.get("lang") if settings.get("lang") in T else system_lang()
        self.det = Detector()
        self.det.threshold_db = float(settings.get("threshold_db", -14.0))
        self.sounds, self.raw = [], []
        self.last_sound = None
        self.count = 0
        self.running = False
        self.status_msg = (("listening", {}),)  # (key, args) parts, re-rendered on language change

        root.title("SlapWin")
        root.resizable(False, False)
        if ICON_PNG.is_file():
            self._icon = tk.PhotoImage(file=str(ICON_PNG))
            root.iconphoto(True, self._icon)
        pad = {"padx": 10, "pady": 4}
        bold = tkfont.nametofont("TkDefaultFont").copy()
        bold.configure(size=11, weight="bold")

        top = ttk.Frame(root)
        top.grid(row=0, column=0, columnspan=2, sticky="e", padx=10, pady=(8, 0))
        self.lang_lbl = ttk.Label(top)
        self.lang_lbl.pack(side="left", padx=(0, 6))
        self.lang_box = ttk.Combobox(top, state="readonly", width=12, values=list(LANGS.values()))
        self.lang_box.set(LANGS[self.lang])
        self.lang_box.bind("<<ComboboxSelected>>", self.change_lang)
        self.lang_box.pack(side="left")

        self.meter = tk.Canvas(root, width=360, height=26, bg="#1e1e1e", highlightthickness=0)
        self.meter.grid(row=1, column=0, columnspan=2, **pad)

        self.thr_lbl = ttk.Label(root)
        self.thr_lbl.grid(row=2, column=0, columnspan=2, sticky="w", padx=10)
        self.thr = tk.DoubleVar(value=self.det.threshold_db)
        ttk.Scale(root, from_=-40, to=-1, variable=self.thr, length=360,
                  command=lambda v: setattr(self.det, "threshold_db", float(v))
                  ).grid(row=3, column=0, columnspan=2, **pad)

        self.vol_lbl = ttk.Label(root)
        self.vol_lbl.grid(row=4, column=0, sticky="w", padx=10)
        self.vol = tk.DoubleVar(value=float(settings.get("volume", 0.9)))
        ttk.Scale(root, from_=0.05, to=1.0, variable=self.vol, length=250).grid(row=4, column=1, **pad)

        self.max_sec = tk.DoubleVar(value=float(settings.get("max_sec", 3.0)))
        self.max_lbl = ttk.Label(root, width=18)
        self.max_lbl.grid(row=5, column=0, sticky="w", padx=10)
        ttk.Scale(root, from_=1, to=10, variable=self.max_sec, length=250,
                  command=lambda v: self.update_max_label()).grid(row=5, column=1, **pad)
        root.bind("<ButtonRelease-1>", lambda e: self.reprepare())  # apply on slider release

        self.by_force = tk.BooleanVar(value=bool(settings.get("by_force", True)))
        self.force_chk = ttk.Checkbutton(root, variable=self.by_force)
        self.force_chk.grid(row=6, column=0, columnspan=2, sticky="w", padx=10)

        self.status = ttk.Label(root, text="", font=bold, wraplength=380)
        self.status.grid(row=7, column=0, columnspan=2, **pad)

        btns = ttk.Frame(root)
        btns.grid(row=8, column=0, columnspan=2, pady=(2, 10))
        self.run_btn = ttk.Button(btns, command=self.toggle)
        self.folder_btn = ttk.Button(btns, command=self.open_sounds_folder)
        self.reload_btn = ttk.Button(btns, command=self.load_sounds)
        self.test_btn = ttk.Button(btns, command=lambda: self.play(-6.0))
        for b in (self.run_btn, self.folder_btn, self.reload_btn, self.test_btn):
            b.pack(side="left", padx=4)

        self.apply_texts()
        self.load_sounds()
        self.start_listening()
        root.protocol("WM_DELETE_WINDOW", self.quit)
        self.tick()

    # --- language
    def t(self, key, **kw):
        return T[self.lang][key].format(**kw)

    def apply_texts(self):
        self.lang_lbl.config(text=self.t("language"))
        self.thr_lbl.config(text=self.t("threshold"))
        self.vol_lbl.config(text=self.t("volume"))
        self.force_chk.config(text=self.t("by_force"))
        self.run_btn.config(text=self.t("pause" if self.running else "resume"))
        self.folder_btn.config(text=self.t("open_folder"))
        self.reload_btn.config(text=self.t("reload"))
        self.test_btn.config(text=self.t("test"))
        self.update_max_label()
        self.render_status()

    def change_lang(self, _event=None):
        name = self.lang_box.get()
        self.lang = next(k for k, v in LANGS.items() if v == name)
        self.apply_texts()
        self.save()

    def update_max_label(self):
        self.max_lbl.config(text=self.t("max_len", sec=self.max_sec.get()))

    def set_status(self, *parts):
        """parts: (key, args) tuples, shown one per line."""
        self.status_msg = parts
        self.render_status()

    def render_status(self):
        self.status.config(text="\n".join(self.t(k, **kw) for k, kw in self.status_msg))

    # --- sounds
    def load_sounds(self):
        # a sounds/ folder next to the app wins if it has audio; otherwise use the bundle
        src_dir, src = DEFAULT_DIR, "src_builtin"
        if SOUND_DIR != DEFAULT_DIR and SOUND_DIR.is_dir() and any(
                p.suffix.lower() in AUDIO_EXT for p in SOUND_DIR.iterdir()):
            src_dir, src = SOUND_DIR, "src_folder"
        self.raw = []      # (name, decoded audio) — decoded once
        errors = []
        for p in sorted(src_dir.iterdir()) if src_dir.is_dir() else []:
            if p.suffix.lower() not in AUDIO_EXT:
                continue
            try:
                self.raw.append((p.stem, decode(p)))
            except Exception as e:
                errors.append(p.name)
                print(f"Skipping {p.name}: {e}")
        self._prepared_sec = None
        self.reprepare()
        parts = [("loaded", {"n": len(self.sounds), "src": self.t(src)})]
        if errors:
            parts.append(("unreadable", {"files": ", ".join(errors)}))
        self.set_status(*parts)

    def open_sounds_folder(self):
        """The only time the app writes next to itself: when this button is clicked."""
        if not SOUND_DIR.is_dir():
            SOUND_DIR.mkdir()
            for p in DEFAULT_DIR.iterdir():
                if p.suffix.lower() in AUDIO_EXT:
                    shutil.copyfile(lp(p), lp(SOUND_DIR / p.name))
            self.set_status(("folder_made", {}))
        open_folder(SOUND_DIR)

    def reprepare(self):
        """Re-trim/normalize for the current max length."""
        sec = round(self.max_sec.get(), 1)
        if getattr(self, "_prepared_sec", None) == sec:
            return
        self._prepared_sec = sec
        self.sounds = []
        for name, a in self.raw:
            try:
                self.sounds.append((name, prepare(a, sec)))
            except Exception as e:
                print(f"Skipping {name}: {e}")

    def play(self, pdb):
        if not self.sounds:
            self.set_status(("no_sounds", {}))
            return None
        choices = [s for s in self.sounds if s[0] != self.last_sound] or self.sounds
        name, data = random.choice(choices)
        self.last_sound = name
        vol = self.vol.get()
        if self.by_force.get():
            excess = pdb - self.det.threshold_db        # how many dB above the threshold
            vol *= 0.35 + 0.65 * min(max(excess, 0) / 12, 1)
        dur = len(data) / SR
        # stop listening while the speaker plays, so it can't trigger itself
        self.det.mute_until = time.monotonic() + dur + 0.35
        sd.play(np.clip(data * vol, -1, 1), SR)
        return name, vol

    # --- loop
    def tick(self):
        while not self.det.events.empty():
            pdb = self.det.events.get()
            res = self.play(pdb)
            if res:
                self.count += 1
                self.set_status(("hit", {"n": self.count, "db": pdb, "name": res[0][:40]}))
        c, w = self.meter, 360
        c.delete("all")
        lvl = self.det.level_db if self.running else -90
        frac = lambda db: min(max((db + 60) / 60, 0), 1)
        x = frac(lvl) * w
        color = "#e04848" if lvl > self.det.threshold_db else "#4caf50"
        c.create_rectangle(0, 0, x, 26, fill=color, width=0)
        tx = frac(self.det.threshold_db) * w
        c.create_line(tx, 0, tx, 26, fill="#ffd54f", width=2)
        c.create_text(6, 13, anchor="w", fill="white", text=f"{lvl:5.1f} dB")
        self.root.after(30, self.tick)

    def start_listening(self):
        try:
            self.det.start()
            self.running = True
        except Exception as e:
            self.running = False
            self.set_status(("mic_error", {"err": e}))
        self.run_btn.config(text=self.t("pause" if self.running else "resume"))

    def toggle(self):
        if self.running:
            self.det.stop()
            self.running = False
            self.run_btn.config(text=self.t("resume"))
            self.set_status(("paused", {}))
        else:
            self.start_listening()
            if self.running:
                self.set_status(("listening", {}))

    def save(self):
        save_settings({
            "lang": self.lang,
            "threshold_db": round(self.det.threshold_db, 1),
            "volume": round(self.vol.get(), 2),
            "max_sec": round(self.max_sec.get(), 1),
            "by_force": self.by_force.get(),
        })

    def quit(self):
        self.save()
        self.det.stop()
        self.root.destroy()


def selftest():
    """Decode + prepare every bundled sound without touching audio devices (used by CI)."""
    files = [p for p in sorted(DEFAULT_DIR.iterdir()) if p.suffix.lower() in AUDIO_EXT]
    ok = 0
    for p in files:
        try:
            b = prepare(decode(p), 3.0)
            print(f"ok   {len(b) / SR:4.1f}s  {p.name}")
            ok += 1
        except Exception as e:
            print(f"FAIL {p.name}: {e}")
    print(f"{ok}/{len(files)} sounds OK")
    return 0 if files and ok == len(files) else 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    settings = load_settings()
    if os.name == "nt":
        try:  # group the taskbar button under SlapWin's own icon
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("GlankS21.SlapWin")
        except Exception:
            pass
    root = tk.Tk()
    err = load_sounddevice()
    if err:
        lang = settings.get("lang") if settings.get("lang") in T else system_lang()
        root.withdraw()
        messagebox.showerror(T[lang]["no_portaudio_title"], T[lang]["no_portaudio"].format(err=err))
        root.destroy()
        sys.exit(1)
    App(root, settings)
    root.mainloop()


if __name__ == "__main__":
    main()
