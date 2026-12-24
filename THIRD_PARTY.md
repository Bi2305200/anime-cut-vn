# Thành phần bên thứ ba

Bản Windows dành cho sử dụng riêng. Trước khi phân phối lại chương trình, hãy kiểm tra giấy phép của từng thư viện, mô hình và các nghĩa vụ cung cấp mã nguồn tương ứng. Mã của bên thứ ba giữ giấy phép gốc.

* [FFmpeg và FFprobe](https://ffmpeg.org/) là hai chương trình chạy riêng. Bản Windows 1.0.0 dùng Gyan 9.0.2 full build, GPL v3. Xem ffmpeg/LICENSE và ffmpeg/README.txt trong thư mục ứng dụng, [mã nguồn FFmpeg tại commit 946fcce07b](https://github.com/FFmpeg/FFmpeg/tree/946fcce07b) và [thông tin bản dựng](https://www.gyan.dev/ffmpeg/builds/).
* [CLIP ViT-B/32](https://huggingface.co/Xenova/clip-vit-base-patch32), mô hình ảnh ONNX từ Xenova, dựa trên [OpenAI CLIP](https://github.com/openai/CLIP).
* [CLIP đa ngôn ngữ](https://huggingface.co/sentence-transformers/clip-ViT-B-32-multilingual-v1), Sentence Transformers. Bản dựng dùng tokenizer, ONNX AVX2 và phép chiếu từ mô hình.
* [Faster Whisper Small](https://huggingface.co/Systran/faster-whisper-small) của SYSTRAN dựa trên [OpenAI Whisper](https://github.com/openai/whisper). [faster-whisper](https://github.com/SYSTRAN/faster-whisper) dùng VAD của [Silero](https://github.com/snakers4/silero-vad).
* Phiên bản mô hình được khóa trong src/models.py. Các tệp được kiểm tra theo packaging/models.sha256 trước khi đóng gói.
* Python, PyInstaller, OpenCV, NumPy, ONNX Runtime, CTranslate2, RapidFuzz, PySceneDetect, pysubs2 và các thư viện phụ trợ có trong src/requirements.txt và packaging/build-requirements.txt. Các thông báo giấy phép đi kèm wheel nằm trong thư mục licenses.
* Ứng dụng sử dụng Edge hoặc trình duyệt mặc định và phông chữ có trên Windows. Kho mã và bản phát hành không chứa phim, dữ liệu dự án cá nhân hay giọng đọc.
