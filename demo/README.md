# Chương trình demo: Search-o1 và HedgeGate

Chương trình dùng để quay video demo cho báo cáo môn Học máy và Khai phá dữ liệu (HUS–VNU) của nhóm Nguyễn Sơn Tùng, Võ Thị Thúy Ngân, Nguyễn Trang Nhung.
Giao diện web chạy trên máy cá nhân, **không cần GPU**, gồm 5 tab:

| Tab | Nội dung | Dữ liệu |
|---|---|---|
| 1. Search-o1 từng bước | Phát lại từng bước 11 vết suy luận Search-o1 thật trên các bộ hỏi đáp: suy nghĩ, truy vấn, tri thức đã tinh lọc, đáp án; so với đáp án đúng và suy luận trực tiếp | Bản ghi thật từ Kaggle (Qwen3-14B-AWQ, 2 × T4) |
| 2. Tín hiệu do dự | Nhập đoạn suy luận, xem mật độ từ do dự từng đoạn và quyết định kích hoạt của HedgeGate | Gọi trực tiếp mô-đun HedgeGate của nhóm |
| 3. HedgeGate trên GPQA | Biểu đồ điểm do dự theo đoạn, vị trí HedgeGate kích hoạt và vị trí mô hình tự tìm, cho 50 câu GPQA | Bản ghi thật của E4, **chỉ số liệu** |
| 4. Chạy trực tiếp | Tìm Wikipedia thật; chạy toàn bộ bộ điều phối Search-o1 / HedgeGate với log thời gian thực | Chạy ngay trên máy |
| 5. Kết quả | Biểu đồ và bảng của E1–E4 | Kết quả phân tích của nhóm |

Kịch bản quay và lời thoại từng cảnh: **[KICH_BAN_VIDEO.md](KICH_BAN_VIDEO.md)**.

## Chạy chương trình

**Cách 1 (Windows):** nháy đúp `chay_demo.bat`.

**Cách 2:**
```bash
python demo/app.py                 # mở trình duyệt tại http://127.0.0.1:8765
python demo/app.py --port 9000 --no-browser
```

Yêu cầu:
- Python 3.9 trở lên. Tab 1, 2, 3, 5 chỉ cần thư viện chuẩn.
- Tab 4 cần các gói trong `Code/search_01_develop/requirements.txt`, cần mạng (Wikipedia) và tokenizer Qwen3 (tự tải từ Hugging Face ở lần đầu).
- Mã nguồn của nhóm phải nằm ở `../Code/search_01_develop` so với thư mục `demo/`. Nếu đặt chỗ khác, khai báo biến môi trường `SEARCHO1_CODE`.
- Tùy chọn: tệp `~/.searcho1/keys.json` có trường `wiki_contact` (email liên hệ gửi kèm User-Agent theo chính sách của Wikimedia). Không có tệp này, Wikipedia vẫn trả kết quả nhưng giới hạn số yêu cầu thấp hơn.

Phím tắt: `1`–`5` chuyển tab; ở Tab 1, `Space` phát hoặc tạm dừng, `→` sang bước tiếp, `R` làm lại.
Thêm `?all=1&trace=9` vào địa chỉ để mở Tab 1 với toàn bộ các bước của vết số 9.

## Mô hình giả lập ở Tab 4

Máy cá nhân của nhóm không có GPU NVIDIA nên không chạy được Qwen3-14B. Tab 4 mặc định dùng **mô hình giả lập** có sẵn trong bộ điều phối. Mô hình này viết theo kịch bản cố định, nên đáp án của nó không có ý nghĩa. Mọi bước còn lại đều chạy thật:
- gửi truy vấn tới Wikipedia;
- tải 10 trang và cắt đoạn ngữ cảnh;
- gọi Reason-in-Documents;
- chèn kết quả vào chuỗi;
- chèn gợi ý của HedgeGate;
- chấm điểm.

Kết quả của mô hình thật nằm ở Tab 1, 3, 5. Đó là bản ghi từ các lượt chạy trên Kaggle ngày 26/11/2026.

Nếu có một máy chủ vLLM tương thích OpenAI (ví dụ chạy trên Kaggle và mở ra ngoài), chọn **Máy chủ vLLM** và nhập địa chỉ dạng `http://host:8000/v1`. Khi đó Tab 4 chạy với mô hình thật và nhận câu hỏi tự nhập.

## Chạy mô hình thật trên Kaggle (tùy chọn)

`kaggle_live/SearchO1_HedgeGate_live.ipynb` là sổ tay để quay cảnh mô hình thật chạy trên GPU:
1. Tải `Code_SearchO1_HedgeGate.zip` lên *Kaggle Datasets*.
2. Tạo notebook mới, *File → Import Notebook*, chọn tệp `.ipynb` này.
3. Bật *GPU T4 × 2* và *Internet*. Thêm dataset ở bước 1 vào *Input*.
4. Chạy các ô theo thứ tự. Cài vLLM và nạp mô hình mất khoảng 10–15 phút, nên chạy trước khi bắt đầu quay.

Sổ tay dùng đúng lệnh khởi động vLLM của các job đã chạy thành công trong thí nghiệm. Tuy vậy, nhóm chưa chạy thử nguyên sổ tay này. Nên chạy một lần trước ngày quay.

## Cấu trúc thư mục

```text
demo/
├── app.py                  máy chủ web (thư viện chuẩn của Python)
├── chay_demo.bat           mở demo bằng cách nháy đúp (Windows)
├── KICH_BAN_VIDEO.md       kịch bản quay và lời thoại từng cảnh
├── demo_core/
│   ├── paths.py            đường dẫn tới mã nguồn của nhóm
│   ├── trace_parse.py      tách chuỗi suy luận thành các bước
│   ├── signal.py           phân tích tín hiệu do dự bằng mô-đun HedgeGate của nhóm
│   └── live.py             tìm Wikipedia và chạy bộ điều phối trực tiếp
├── static/                 giao diện (HTML, CSS, JavaScript, không dùng thư viện ngoài)
├── data/                   dữ liệu trích từ kết quả thật (sinh bởi tools/build_data.py)
├── tools/
│   ├── build_data.py       trích vết suy luận và số liệu từ Code/search_01_develop/results
│   └── make_kaggle_notebook.py   sinh sổ tay Kaggle
├── kaggle_live/            sổ tay chạy mô hình thật trên Kaggle
└── runs/                   kết quả các lượt chạy ở Tab 4 (có thể xóa)
```

Tạo lại dữ liệu khi kết quả thay đổi: `python demo/tools/build_data.py`.

## Lưu ý về GPQA

Tác giả GPQA đề nghị không công bố câu hỏi của bộ dữ liệu dưới dạng văn bản. Vì vậy:
- Tab 3 chỉ hiển thị số liệu (điểm do dự, vị trí kích hoạt, đúng hay sai), không có câu hỏi hay chuỗi suy luận.
- Tab 1 chỉ dùng các bộ hỏi đáp.
