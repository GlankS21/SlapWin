# SlapWin

**English** | [Tiếng Việt](README.vi.md)

Slap your laptop and it yelps back. Inspired by the "SlapMac" idea, for **Windows and Linux**.

## Download

Get the latest build from [Releases](../../releases).

### Windows

Download `SlapWin.exe` and double-click it. No Python install needed.

> The exe is not code-signed, so Windows SmartScreen may show *"Windows protected your PC"*. Click **More info → Run anyway**. Some antivirus programs also flag PyInstaller-packed apps by mistake. If you'd rather not trust the exe, run it from source (see below).

### Linux (x86_64)

```bash
sudo apt install libportaudio2          # Fedora: sudo dnf install portaudio · Arch: sudo pacman -S portaudio
tar -xzf SlapWin-linux-x86_64.tar.gz
./SlapWin
```

The build targets Ubuntu 22.04+ and other distros of a similar age (glibc 2.35+). If your mic isn't picked up, check that the right input device is selected in your sound settings (PulseAudio/PipeWire).

## How it works

Most laptops have no accelerometer like a MacBook does, so SlapWin listens through the **built-in microphone**:

1. It reads audio from the mic in 10 ms frames.
2. A slap on the laptop body sends a vibration straight into the mic, which shows up as a very short, very strong pulse.
3. A frame counts as a slap when all of these are true:
   - the peak is above the **threshold** (adjustable),
   - it is at least 6× louder than the background noise,
   - it jumps suddenly compared to the previous frame (speech that gets louder gradually won't trigger it).
4. It plays a random sound (built into the app, or from your own `sounds/` folder). The harder the slap, the louder the sound.
5. It stops listening while a sound is playing, so the speakers can't trigger it again.

## Usage

- **Language**: pick *English* or *Tiếng Việt* in the top-right corner. By default it follows your system language.
- **Level meter**: the current mic level. The yellow line is the threshold.
- **Threshold**: if slaps don't trigger, drag it left. If talking triggers it, drag it right.
- **Max length**: cuts long clips (3 s by default) so the next slap is picked up sooner.
- **Slap harder, yell louder**: scales the volume with how hard you hit.

**SlapWin is a single portable file.** It never creates files or folders next to itself on its own. Settings are saved when you close it: in the registry on Windows (`HKEY_CURRENT_USER\Software\SlapWin`), and in `~/.config/SlapWin/settings.json` on Linux.

**Changing the sounds:** the sounds are built into the app. To use your own, click **Sounds folder**. Only then does the app create a `sounds/` folder next to itself, filled with copies of the built-in sounds. Add or remove files there, then click **Reload sounds**. Delete the folder to go back to the built-in sounds.
Supported formats are `.mp3`, `.wav`, `.flac` and `.ogg`. Other formats (`.m4a`, `.aac`…) need [ffmpeg](https://ffmpeg.org/) on your PATH.
The app trims silence and evens out loudness between files automatically.

## Privacy

The app only reads the mic level **locally**. It doesn't record, save or send any audio.

## Run from source

Requires Python 3.10+ with Tkinter. On Linux you also need PortAudio and Tk: `sudo apt install libportaudio2 python3-tk`.

```bash
pip install -r requirements.txt
python slap.py
```

Build a single-file binary (on the OS you're building for):

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name SlapWin --icon assets/icon.ico --add-data "sounds:sounds" --add-data "assets/icon.png:assets" slap.py
```

Releases are built automatically by GitHub Actions (`.github/workflows/build.yml`) when a `v*` tag is pushed.

## License

Code: [MIT](LICENSE). The sound effects in `sounds/` are collected memes and are not covered by the MIT license. Their copyright belongs to their respective owners.
