# SlapWin

Vỗ vào laptop → laptop kêu. Bản Windows, lấy cảm hứng từ ý tưởng "SlapMac".

*Slap your Windows laptop and it yelps back. Detects slaps through the built-in microphone, no accelerometer needed.*

## Tải về

Vào [Releases](../../releases), tải `SlapWin.exe`, bấm đúp để chạy. Không cần cài Python.

> Exe chưa được ký số nên Windows SmartScreen có thể báo *"Windows protected your PC"* → bấm **More info → Run anyway**. Một số antivirus cũng hay báo nhầm file đóng gói bằng PyInstaller. Nếu không yên tâm, hãy chạy từ mã nguồn (bên dưới).

## Cách hoạt động

Phần lớn laptop Windows không có cảm biến gia tốc như MacBook, nên SlapWin dùng **micro tích hợp**:

1. Đọc âm thanh từ micro theo từng khung 10 ms.
2. Một cú vỗ lên vỏ máy truyền rung thẳng vào micro → xung rất ngắn, rất mạnh.
3. Tính là "bị đánh" khi cùng lúc:
   - đỉnh âm vượt **ngưỡng** (chỉnh được),
   - to hơn ồn nền ≥ 6 lần,
   - tăng đột ngột so với khung trước (tiếng nói to dần không kích hoạt).
4. Phát ngẫu nhiên một tiếng trong thư mục `sounds/`; đánh càng mạnh kêu càng to.
5. Tạm ngừng nghe trong lúc đang phát để loa không tự kích hoạt lại.

## Dùng

- **Thanh mức**: âm lượng micro hiện tại, vạch vàng là ngưỡng.
  Đánh không kêu → kéo **Ngưỡng** sang trái. Nói chuyện cũng kêu → kéo sang phải.
- **Dài tối đa**: cắt tiếng dài (mặc định 3 s) để nhanh nghe được cú tiếp theo.
- **Đổi tiếng kêu**: lần đầu chạy, exe tạo thư mục `sounds/` cạnh nó với các tiếng có sẵn.
  Thêm/xoá file trong đó rồi bấm *Tải lại âm thanh*.
  Đọc được `.mp3`, `.wav`, `.flac`, `.ogg`; các định dạng khác (`.m4a`, `.aac`…) cần [ffmpeg](https://ffmpeg.org/) trong PATH.
  App tự cắt khoảng lặng và cân âm lượng giữa các file.

## Quyền riêng tư

App chỉ đọc mức âm lượng micro **ngay trên máy**, không ghi âm, không lưu, không gửi đi đâu.

## Chạy từ mã nguồn

```powershell
pip install -r requirements.txt
python slap.py
```

Build exe:

```powershell
pip install pyinstaller
pyinstaller --onefile --windowed --name SlapWin --add-data "sounds;sounds" slap.py
```

## Giấy phép

Mã nguồn: [MIT](LICENSE). Các hiệu ứng âm thanh trong `sounds/` là meme sưu tầm, không thuộc giấy phép MIT; bản quyền thuộc về chủ sở hữu tương ứng.
