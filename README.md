# SlapWin

**English** | [Tiếng Việt](README.vi.md)

Slap your laptop and it yelps back. A Windows take on the "SlapMac" idea.

## Download

Go to [Releases](../../releases), download `SlapWin.exe` and double-click it. No Python install needed.

> The exe is not code-signed, so Windows SmartScreen may show *"Windows protected your PC"*. Click **More info → Run anyway**. Some antivirus programs also flag PyInstaller-packed apps by mistake. If you'd rather not trust the exe, run it from source (see below).

## How it works

Most Windows laptops have no accelerometer like a MacBook does, so SlapWin listens through the **built-in microphone**:

1. It reads audio from the mic in 10 ms frames.
2. A slap on the laptop body sends a vibration straight into the mic, which shows up as a very short, very strong pulse.
3. A frame counts as a slap when all of these are true:
   - the peak is above the **threshold** (adjustable),
   - it is at least 6× louder than the background noise,
   - it jumps suddenly compared to the previous frame (speech that gets louder gradually won't trigger it).
4. It plays a random sound from the `sounds/` folder. The harder the slap, the louder the sound.
5. It stops listening while a sound is playing, so the speakers can't trigger it again.

## Usage

The interface is in Vietnamese. Here is what each control does:

- **Level meter** (top bar): the current mic level. The yellow line is the threshold.
- **Ngưỡng** (threshold): if slaps don't trigger, drag it left. If talking triggers it, drag it right.
- **Âm lượng** (volume): output volume.
- **Dài tối đa** (max length): cuts long clips (3 s by default) so the next slap is picked up sooner.
- **Đánh mạnh thì kêu to hơn**: louder sound for harder slaps.
- **Buttons**: *Tạm dừng* (pause), *Thư mục âm thanh* (open sounds folder), *Tải lại âm thanh* (reload sounds), *Thử tiếng* (test a sound).

**Changing the sounds:** on first run the exe creates a `sounds/` folder next to itself with the bundled sounds. Add or remove files there, then click *Tải lại âm thanh*.
Supported formats are `.mp3`, `.wav`, `.flac` and `.ogg`. Other formats (`.m4a`, `.aac`…) need [ffmpeg](https://ffmpeg.org/) on your PATH.
The app trims silence and evens out loudness between files automatically.

## Privacy

The app only reads the mic level **locally**. It doesn't record, save or send any audio.

## Run from source

```powershell
pip install -r requirements.txt
python slap.py
```

Build the exe:

```powershell
pip install pyinstaller
pyinstaller --onefile --windowed --name SlapWin --add-data "sounds;sounds" slap.py
```

## License

Code: [MIT](LICENSE). The sound effects in `sounds/` are collected memes and are not covered by the MIT license. Their copyright belongs to their respective owners.
