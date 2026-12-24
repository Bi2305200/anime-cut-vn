# Anime Cut VN

Ứng dụng Windows để tìm cảnh trong phim trên máy và dựng video dọc theo lời kể tiếng Việt. Bạn có thể tra cảnh bằng mô tả, ảnh tham chiếu hoặc lời thoại, xem trước đoạn cắt và duyệt từng cảnh trước khi xuất.

## Dùng bản Windows

1. Tải **[Anime-Cut-VN.exe](https://github.com/Bi2305200/anime-cut-vn/releases/latest/download/Anime-Cut-VN.exe)** trên [trang phát hành](https://github.com/Bi2305200/anime-cut-vn/releases/latest). Bản x64 chưa ký số. Đối chiếu SHA-256 với tệp đi kèm.
2. Bấm đúp tệp để mở. Lần đầu chương trình giải nén vào `%LOCALAPPDATA%\Programs\AnimeCutVN`. Chừa ít nhất 3 GB cho ứng dụng, cộng thêm dung lượng lưu tệp tải về, chỉ mục và phim xuất. Những lần sau có thể chạy lại chính tệp đó.
3. Chọn một tập phim hoặc thư mục bạn được phép dùng. Bấm **Quét phim**. Nếu có phụ đề rời, đặt `Tap01.vi.srt` cạnh `Tap01.mkv`.
4. **Dán kịch bản**. Mỗi dòng tạo một cảnh. Sau dấu ` // ` là mô tả chỉ dùng để tìm hình. Dấu `|` dùng để thay phụ đề giữa cảnh.

```text
Hồi mới tập đấm bốc, | mình hỏi thầy, // hai võ sĩ bước lên đài
Bao giờ con mới hết run ạ? // võ sĩ ngã vào dây đài
```

5. Chọn tệp **Giọng đọc** riêng rồi **Căn câu theo giọng Việt** hoặc chỉnh giây thủ công. Có thể thêm nhạc, hiệu ứng và chỉnh mức từng lớp. Công cụ tự hạ nhạc khi có giọng và tắt âm phim. Ứng dụng nhận bản thu có sẵn. Chức năng tạo giọng, nhạc và hiệu ứng mới trong Codex dùng Sound riêng.
6. Bấm **Gợi ý tất cả dòng trống** hoặc **Tìm cảnh** từng dòng. Xem đoạn gốc, kiểm tra giây vào và khóa lựa chọn. Nếu cảnh bắt buộc quá ngắn, chia câu hoặc điều chỉnh thời lượng. Cảnh gợi ý viền vàng cần được duyệt.
7. Bấm **Lưu dự án** trước khi đóng. **Xuất MP4** tạo video H.264 1080 × 1920 ở 30 fps, kèm SRT và JSON trong `%USERPROFILE%\Videos\Anime Cut VN`. Dự án dùng đường dẫn tệp gốc. Giữ nguyên tên và vị trí các tệp khi mở lại.

## Hệ thống và dữ liệu

- Dành cho Windows x64 có CPU hỗ trợ AVX2. Đã thử trên Windows 11. Dùng Edge ở chế độ cửa sổ ứng dụng, dự phòng bằng trình duyệt mặc định. Cần có trình duyệt hỗ trợ phát H.264.
- Bản EXE chứa Python, FFmpeg, FFprobe, mô hình CLIP và Faster Whisper Small. Chức năng quét, căn lời và dựng chạy trên máy. Không cần khóa API. Nếu NVENC không dùng được, phần xuất hình thử chuyển sang libx264.
- Trình dựng mở máy chủ cục bộ trên 127.0.0.1 với cổng và đường dẫn ngẫu nhiên. Khi đóng cửa sổ, dịch vụ tự dừng sau khoảng hai phút không có hoạt động.
- Thư mục `%LOCALAPPDATA%\AnimeCutVN\index` chứa hình thu nhỏ, chỉ mục và mốc lời nói. Có thể xóa bộ nhớ đệm sau khi đóng ứng dụng. Lần sau cần quét lại. Các cảnh lướt qua nhanh có thể bị bỏ sót, hãy thử bước 0,5 giây.
- Phim, bản ghi, dự án mẫu và hồ sơ giọng cá nhân được giữ ngoài bản phát hành. Nút **Mở bản mẫu** chỉ xuất hiện nếu máy đã có mẫu cục bộ.
- Gỡ bản tự giải nén bằng cách đóng ứng dụng rồi xóa tệp tải về và thư mục phiên bản tương ứng ở `%LOCALAPPDATA%\Programs\AnimeCutVN`. Dữ liệu người dùng và phim đã xuất được lưu riêng.

## Chạy từ mã nguồn

Dùng PowerShell, Python 3.12 x64, FFmpeg và FFprobe có trong PATH. FFmpeg cần hỗ trợ libass và libx264. Môi trường phát triển tải mô hình một lần từ Hugging Face, có kiểm tra kích thước và mã băm.

```powershell
py -3.12 -m venv .venv
$py = (Resolve-Path .venv\Scripts\python.exe).Path
& $py -m pip install --only-binary=:all: -r src/requirements.txt
& $py src/models.py
& $py -X utf8 src/studio.py app
```

Ví dụ xuất bảng xem trước các cảnh có độ dài từ 2 giây trở lên.

```powershell
& $py -X utf8 src/studio.py search --source "D:\Anime" --kind text --query "võ sĩ trên sàn đấu" --seconds 2 --out matches
```

## Đóng gói và kiểm tra

Cần trình biên dịch C# của .NET Framework x64 tại `%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`. Dùng môi trường ảo riêng nêu trên. Dành thư mục dist cho các sản phẩm tạo tự động.

```powershell
& $py -m pip install -r packaging/build-requirements.txt
.\packaging\build.ps1 -Python $py
Get-FileHash .\dist\Anime-Cut-VN.exe -Algorithm SHA256
& $py -X utf8 tests/smoke.py dist/Anime-Cut-VN.exe "D:\Anime\doan-thu.mp4"
```

Dùng đoạn thử ngắn có cảnh liên tục dài hơn một giây. Để kiểm tra căn lời, thêm `--voice` với tệp giọng và `--script` với lời tương ứng, ngăn câu bằng dấu `|`. Mã kiểm tra tạo hồ sơ tạm trống và chạy ứng dụng ở chế độ không mở cửa sổ.

Xem [thành phần bên thứ ba](THIRD_PARTY.md) trước khi phân phối lại.
