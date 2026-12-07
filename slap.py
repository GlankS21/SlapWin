"""SlapWin - đánh vào laptop, laptop kêu.

Nguyên lý: nghe micro tích hợp. Cú vỗ lên vỏ máy truyền rung thẳng vào micro,
tạo ra một xung âm thanh rất ngắn và mạnh, vượt xa mức ồn nền. Khi phát hiện
xung đó -> phát ngẫu nhiên một file âm thanh trong thư mục sounds/.
"""
import math
import os
import queue
import random
import shutil
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import miniaudio
import numpy as np
import sounddevice as sd

if getattr(sys, "frozen", False):          # chạy từ file .exe (PyInstaller)
    APP_DIR = Path(sys.executable).resolve().parent
    BUNDLE_DIR = Path(sys._MEIPASS)
else:
    APP_DIR = BUNDLE_DIR = Path(__file__).resolve().parent
SOUND_DIR = APP_DIR / "sounds"                 # âm thanh của người dùng
DEFAULT_DIR = BUNDLE_DIR / "sounds"            # âm thanh đóng gói kèm exe
SR = 44100
BLOCK = 441  # 10 ms mỗi khung


def to_db(x):
    return 20 * math.log10(max(x, 1e-9))


AUDIO_EXT = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".opus", ".wma"}
NATIVE_EXT = {".wav", ".mp3", ".flac", ".ogg"}  # miniaudio đọc trực tiếp, không cần cài gì
FFMPEG = shutil.which("ffmpeg")


def lp(path):
    """Đường dẫn dài (>260 ký tự) trên Windows cần tiền tố \\\\?\\."""
    s = os.path.abspath(path)
    return "\\\\?\\" + s if os.name == "nt" and not s.startswith("\\\\?\\") else s


def decode(path):
    """Giải mã file âm thanh -> float32 mono ở SR."""
    if path.suffix.lower() in NATIVE_EXT:
        with open(lp(path), "rb") as f:
            d = miniaudio.decode(f.read(), output_format=miniaudio.SampleFormat.FLOAT32,
                                 nchannels=1, sample_rate=SR)
        return np.frombuffer(d.samples, np.float32).copy()
    if not FFMPEG:
        raise ValueError("cần ffmpeg để đọc định dạng này")
    raw = subprocess.run(
        [FFMPEG, "-v", "error", "-i", lp(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
        capture_output=True, check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    return np.frombuffer(raw, np.float32).copy()


def prepare(a, max_sec):
    """Cắt khoảng lặng đầu/cuối, chuẩn hoá âm lượng, giới hạn độ dài."""
    win = SR // 100  # 10 ms
    n = len(a) // win
    if n == 0:
        raise ValueError("file rỗng")
    env = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1))
    loud = np.where(env > env.max() * 10 ** (-35 / 20))[0]
    start = max(loud[0] - 3, 0) * win                  # giữ lại 30 ms trước tiếng
    end = min(loud[-1] + 6, n) * win                   # và 60 ms sau tiếng
    a = a[start:end]

    act = env[loud[0]: loud[-1] + 1]
    rms = np.sqrt(np.mean(act[act > env.max() * 0.1] ** 2))
    a = a * (10 ** (-18 / 20) / max(rms, 1e-6))        # RMS mục tiêu -18 dBFS
    peak = np.abs(a).max()
    if peak > 0.97:                                    # không để vỡ tiếng
        a = a * (0.97 / peak)

    limit = int(max_sec * SR)
    if len(a) > limit:                                 # quá dài -> cắt + fade-out
        fade = int(0.25 * SR)
        a = a[:limit].copy()
        a[-fade:] *= np.linspace(1, 0, fade)
    return a.astype(np.float32)


class Detector:
    """Chạy trong luồng audio: phát hiện xung đột ngột."""

    def __init__(self):
        self.threshold_db = -14.0   # đỉnh tối thiểu (dBFS) để tính là cú đánh
        self.ratio = 6.0            # phải lớn hơn ồn nền bao nhiêu lần (RMS)
        self.cooldown = 0.6         # giây giữa 2 cú đánh
        self.bg = 0.003             # RMS ồn nền (cập nhật chậm)
        self.prev_rms = 0.003
        self.mute_until = 0.0       # tắt nghe khi đang phát âm thanh (chống tự kích)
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
                # chỉ học ồn nền từ những khung "yên tĩnh"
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


class App:
    def __init__(self, root):
        self.root = root
        self.det = Detector()
        self.sounds = []
        self.last_sound = None
        self.count = 0

        root.title("SlapWin")
        root.resizable(False, False)
        pad = {"padx": 10, "pady": 4}

        self.meter = tk.Canvas(root, width=360, height=26, bg="#1e1e1e", highlightthickness=0)
        self.meter.grid(row=0, column=0, columnspan=2, **pad)

        ttk.Label(root, text="Ngưỡng (dBFS) — kéo trái = nhạy hơn").grid(row=1, column=0, columnspan=2, sticky="w", padx=10)
        self.thr = tk.DoubleVar(value=self.det.threshold_db)
        ttk.Scale(root, from_=-40, to=-1, variable=self.thr, length=360,
                  command=lambda v: setattr(self.det, "threshold_db", float(v))).grid(row=2, column=0, columnspan=2, **pad)

        ttk.Label(root, text="Âm lượng").grid(row=3, column=0, sticky="w", padx=10)
        self.vol = tk.DoubleVar(value=0.9)
        ttk.Scale(root, from_=0.05, to=1.0, variable=self.vol, length=250).grid(row=3, column=1, **pad)

        self.max_sec = tk.DoubleVar(value=3.0)
        self.max_lbl = ttk.Label(root, text="")
        self.max_lbl.grid(row=4, column=0, sticky="w", padx=10)
        ttk.Scale(root, from_=1, to=10, variable=self.max_sec, length=250,
                  command=lambda v: self.max_lbl.config(text=f"Dài tối đa {float(v):.1f}s")
                  ).grid(row=4, column=1, **pad)
        self.max_lbl.config(text=f"Dài tối đa {self.max_sec.get():.1f}s")
        root.bind("<ButtonRelease-1>", lambda e: self.reprepare())  # áp dụng khi thả thanh trượt

        self.by_force = tk.BooleanVar(value=True)
        ttk.Checkbutton(root, text="Đánh mạnh thì kêu to hơn", variable=self.by_force).grid(row=5, column=0, columnspan=2, sticky="w", padx=10)

        self.status = ttk.Label(root, text="", font=("Segoe UI", 11, "bold"), wraplength=380)
        self.status.grid(row=6, column=0, columnspan=2, **pad)

        btns = ttk.Frame(root)
        btns.grid(row=7, column=0, columnspan=2, pady=(2, 10))
        self.run_btn = ttk.Button(btns, text="Tạm dừng", command=self.toggle)
        self.run_btn.pack(side="left", padx=4)
        ttk.Button(btns, text="Thư mục âm thanh", command=lambda: os.startfile(SOUND_DIR)).pack(side="left", padx=4)
        ttk.Button(btns, text="Tải lại âm thanh", command=self.load_sounds).pack(side="left", padx=4)
        ttk.Button(btns, text="Thử tiếng", command=lambda: self.play(-6.0)).pack(side="left", padx=4)

        self.load_sounds()
        self.det.start()
        self.running = True
        root.protocol("WM_DELETE_WINDOW", self.quit)
        self.tick()

    def load_sounds(self):
        SOUND_DIR.mkdir(exist_ok=True)
        has_audio = any(p.suffix.lower() in AUDIO_EXT for p in SOUND_DIR.iterdir())
        if not has_audio and DEFAULT_DIR.is_dir() and DEFAULT_DIR != SOUND_DIR:
            for p in DEFAULT_DIR.iterdir():            # lần đầu chạy exe: chép âm thanh kèm theo ra
                if p.suffix.lower() in AUDIO_EXT:
                    shutil.copyfile(lp(p), lp(SOUND_DIR / p.name))
        self.raw = []      # (tên, âm thanh đã giải mã) — giải mã 1 lần
        errors = []
        for p in sorted(SOUND_DIR.iterdir()):
            if p.suffix.lower() not in AUDIO_EXT:
                continue
            try:
                self.raw.append((p.stem, decode(p)))
            except Exception as e:
                errors.append(p.name)
                print(f"Bỏ qua {p.name}: {e}")
        self._prepared_sec = None
        self.reprepare()
        msg = f"Đã nạp {len(self.sounds)} âm thanh — vỗ vào máy thử đi!"
        if errors:
            msg += f"\nKhông đọc được: {', '.join(errors)}"

        self.set_status(msg)

    def reprepare(self):
        """Cắt/chuẩn hoá lại theo độ dài tối đa hiện tại."""
        sec = round(self.max_sec.get(), 1)
        if getattr(self, "_prepared_sec", None) == sec:
            return
        self._prepared_sec = sec
        self.sounds = []
        for name, a in self.raw:
            try:
                self.sounds.append((name, prepare(a, sec)))
            except Exception as e:
                print(f"Bỏ qua {name}: {e}")

    def set_status(self, text):
        self.status.config(text=text)

    def play(self, pdb):
        if not self.sounds:
            self.set_status("Chưa có file .wav nào trong sounds/")
            return
        choices = [s for s in self.sounds if s[0] != self.last_sound] or self.sounds
        name, data = random.choice(choices)
        self.last_sound = name
        vol = self.vol.get()
        if self.by_force.get():
            excess = pdb - self.det.threshold_db        # mạnh hơn ngưỡng bao nhiêu dB
            vol *= 0.35 + 0.65 * min(max(excess, 0) / 12, 1)
        dur = len(data) / SR
        # tắt nghe trong lúc loa phát để loa không tự kích hoạt lại
        self.det.mute_until = time.monotonic() + dur + 0.35
        sd.play(np.clip(data * vol, -1, 1), SR)
        return name, vol

    def tick(self):
        while not self.det.events.empty():
            pdb = self.det.events.get()
            res = self.play(pdb)
            if res:
                self.count += 1
                self.set_status(f"Bốp! #{self.count}  lực {pdb:.1f} dB  → {res[0][:40]}")
        # vẽ thanh mức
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

    def toggle(self):
        if self.running:
            self.det.stop()
            self.run_btn.config(text="Tiếp tục")
            self.set_status("Đã tạm dừng")
        else:
            self.det.start()
            self.run_btn.config(text="Tạm dừng")
            self.set_status("Đang nghe…")
        self.running = not self.running

    def quit(self):
        self.det.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
