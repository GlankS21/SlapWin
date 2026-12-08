# SlapWin

[English](README.md) | **Tiếng Việt**

Vỗ vào laptop → laptop kêu. Lấy cảm hứng từ ý tưởng "SlapMac", chạy trên **Windows và Linux**.

## Tải về

Tải bản mới nhất ở [Releases](../../releases).

### Windows

Tải `SlapWin.exe`, bấm đúp để chạy. Không cần cài Python.

> Exe chưa được ký số nên Windows SmartScreen có thể báo *"Windows protected your PC"* → bấm **More info → Run anyway**. Một số antivirus cũng hay báo nhầm file đóng gói bằng PyInstaller. Nếu không yên tâm, hãy chạy từ mã nguồn (bên dưới).

### Linux (x86_64)

```bash
sudo apt install libportaudio2          # Fedora: sudo dnf install portaudio · Arch: sudo pacman -S portaudio
tar -xzf SlapWin-linux-x86_64.tar.gz
./SlapWin
```

Bản build dành cho Ubuntu 22.04 trở lên và các distro cùng thời (glibc 2.35+). Nếu app không nhận micro, kiểm tra thiết bị thu âm đang chọn trong phần cài đặt âm thanh (PulseAudio/PipeWire).

## Cách hoạt động

Phần lớn laptop không có cảm biến gia tốc như MacBook, nên SlapWin dùng **micro tích hợp**:

1. Đọc âm thanh từ micro theo từng khung 10 ms.
2. Một cú vỗ lên vỏ máy truyền rung thẳng vào micro → xung rất ngắn, rất mạnh.
3. Tính là "bị đánh" khi cùng lúc:
   - đỉnh âm vượt **ngưỡng** (chỉnh được),
   - to hơn ồn nền ≥ 6 lần,
   - tăng đột ngột so với khung trước (tiếng nói to dần không kích hoạt).
4. Phát ngẫu nhiên một tiếng (có sẵn trong app, hoặc trong thư mục `sounds/` của bạn); đánh càng mạnh kêu càng to.
5. Tạm ngừng nghe trong lúc đang phát để loa không tự kích hoạt lại.

## Dùng

- **Ngôn ngữ**: chọn *English* hoặc *Tiếng Việt* ở góc trên bên phải. Mặc định theo ngôn ngữ của hệ điều hành.
- **Thanh mức**: âm lượng micro hiện tại, vạch vàng là ngưỡng.
- **Ngưỡng**: đánh không kêu → kéo sang trái. Nói chuyện cũng kêu → kéo sang phải.
- **Dài tối đa**: cắt tiếng dài (mặc định 3 s) để nhanh nghe được cú tiếp theo.
- **Đánh mạnh thì kêu to hơn**: âm lượng theo lực đánh.

**SlapWin là một file duy nhất, chạy ở đâu cũng được.** App không tự tạo file hay thư mục nào cạnh nó. Cài đặt được lưu khi đóng app: trên Windows nằm trong registry (`HKEY_CURRENT_USER\Software\SlapWin`), trên Linux nằm ở `~/.config/SlapWin/settings.json`.

**Đổi tiếng kêu**: âm thanh có sẵn nằm bên trong app. Muốn dùng tiếng của bạn thì bấm **Thư mục âm thanh**. Chỉ khi đó app mới tạo thư mục `sounds/` cạnh nó, kèm bản sao các tiếng có sẵn. Thêm/xoá file trong đó rồi bấm **Tải lại âm thanh**. Xoá thư mục đó để quay về tiếng có sẵn.
Đọc được `.mp3`, `.wav`, `.flac`, `.ogg`; các định dạng khác (`.m4a`, `.aac`…) cần [ffmpeg](https://ffmpeg.org/) trong PATH.
App tự cắt khoảng lặng và cân âm lượng giữa các file.

## Quyền riêng tư

App chỉ đọc mức âm lượng micro **ngay trên máy**, không ghi âm, không lưu, không gửi đi đâu.

## Chạy từ mã nguồn

Cần Python 3.10+ có Tkinter. Trên Linux cần thêm PortAudio và Tk: `sudo apt install libportaudio2 python3-tk`.

```bash
pip install -r requirements.txt
python slap.py
```

Build thành một file chạy (trên đúng hệ điều hành muốn build):

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name SlapWin --icon assets/icon.ico --add-data "sounds:sounds" --add-data "assets/icon.png:assets" slap.py
```

Bản phát hành được GitHub Actions (`.github/workflows/build.yml`) tự build khi đẩy tag `v*`.

## Giấy phép

Mã nguồn: [MIT](LICENSE). Các hiệu ứng âm thanh trong `sounds/` là meme sưu tầm, không thuộc giấy phép MIT; bản quyền thuộc về chủ sở hữu tương ứng.
