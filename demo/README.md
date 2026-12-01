# Demo tái hiện thí nghiệm: Search-o1 và HedgeGate

Chương trình dùng để quay video demo cho báo cáo môn Học máy và Khai phá dữ liệu (HUS–VNU).
Giao diện web chạy trên máy cá nhân, **không cần GPU**. Demo đi lần lượt qua 8 bước. Mỗi bước nêu cách làm, tham số, lý do chọn cách làm đó, những điều chúng em gặp khi chạy thực nghiệm:

| Bước | Nội dung | Nút tái hiện |
|---|---|---|
| 0. Tổng quan | Hai phần của đề tài, các thí nghiệm, cách demo tái hiện | – |
| 1. Thiết lập chung | Mô hình, phần cứng, tham số sinh, công cụ tìm kiếm, dữ liệu, thống kê; lệnh chạy lại trên Kaggle | – |
| 2. E1 · Tái hiện Search-o1 | Cách làm, tham số, xem từng bước chuỗi suy luận thật của một câu kiểm tra bốc ngẫu nhiên | Tính lại bảng E1 (18 số) |
| 3. HedgeGate và huấn luyện | Cơ chế, tham số, hai việc "huấn luyện"; thử tín hiệu do dự trên đoạn văn | Hiệu chỉnh lại τ (5 số), huấn luyện lại bộ cổng hồi quy logistic (2 số) |
| 4. E2 · Độ hợp lệ tín hiệu | Cách làm, tham số | Tính lại bảng AUROC (22 số) |
| 5. E3 · Can thiệp rẽ nhánh | Cách làm, tham số | Tính lại Δ (8 số) |
| 6. E4 · Thử nghiệm trực tuyến | Cách làm, tham số, điểm do dự theo đoạn trên một câu GPQA bốc ngẫu nhiên | Tính lại độ chính xác, chi phí, so sánh (22 số) |
| 7. Chạy thử | Chạy toàn bộ vòng Search-o1 hoặc HedgeGate trên một câu hỏi, có thể bốc ngẫu nhiên từ tập kiểm tra | – |

Kịch bản quay và lời thoại cho một người trình bày (khoảng 19 phút): **[KICH_BAN_VIDEO.md](KICH_BAN_VIDEO.md)**.

## Chạy chương trình

**Cách 1 (Windows):** nháy đúp `chay_demo.bat`. Tệp này tự dùng môi trường conda `dmml-searcho1` nếu có.

**Cách 2:**
```bash
python demo/app.py                 # mở trình duyệt tại http://127.0.0.1:8765
python demo/app.py --port 9000 --no-browser
```

Yêu cầu:
- Python 3.9 trở lên. Giao diện chỉ cần thư viện chuẩn.
- Nút "Tái hiện" cần các thư viện phân tích của mã nguồn (pandas, numpy, scipy, scikit-learn, joblib), có trong `Code/search_01_develop/requirements.txt`.
- Bước "Chạy thử" cần mạng (Wikipedia) và tokenizer Qwen3 (tự tải từ Hugging Face ở lần đầu).
- Mã nguồn của nhóm phải nằm ở `../Code/search_01_develop` so với thư mục `demo/`. Nếu đặt chỗ khác, khai báo biến môi trường `SEARCHO1_CODE`.

Phím tắt: ← và → chuyển bước. Thêm `?auto=1` vào địa chỉ để trang tự bấm nút tái hiện đầu tiên của bước đang mở, ví dụ `http://127.0.0.1:8765/?auto=1#e4`. Thêm `?draw=1` để trang tự bốc một câu ngẫu nhiên khi mở bước (xem trước khi quay).

## Câu kiểm tra ngẫu nhiên

Để tránh chọn trước những ví dụ cho kết quả đẹp, các ví dụ trong demo đều do máy bốc ngẫu nhiên (bộ sinh số ngẫu nhiên của trình duyệt, không đặt seed):
- Bước E1, nút **Bốc ngẫu nhiên**: chọn đều trong 108 câu kiểm tra của bốn bộ hỏi đáp (27 câu đầu mỗi bộ, đúng các câu đã chấm ở E1), rồi phát lại vết suy luận thật chạy trên Kaggle.
- Bước E4, nút **Bốc ngẫu nhiên**: chọn đều trong 50 câu GPQA kiểm tra, chỉ hiện số liệu.
- Bước Chạy thử, nút **Câu kiểm tra ngẫu nhiên**: điền sẵn một câu trong 108 câu trên, kèm câu trả lời thật của mô hình trên Kaggle.

Câu hỏi gốc nằm ở `Code/search_01_develop/data/QA_Datasets/<bộ>.json`; mã các câu kiểm tra nằm ở `data/splits/<bộ>_test.json`. Kịch bản quay có thêm một danh sách câu dự phòng bốc bằng seed 2026.

## Nút "Tái hiện" làm gì

Mỗi nút chạy `tools/reproduce.py` trên bản ghi đã tải về từ Kaggle (`Code/search_01_develop/results`). Script gọi chính các hàm phân tích đã sinh bảng số liệu của báo cáo (`analysis/analyze.py`, `analysis/make_tex.py`). Kết quả hiện cạnh số in trong báo cáo, kèm dấu ✓ khi trùng.

Có thể chạy không cần giao diện:
```bash
python demo/tools/reproduce.py e1 --out demo/runs/e1        # e1 | gate | calibrate | e2 | e3 | e4
```

Phần sinh văn bản của mô hình cần GPU nên không chạy lại trên máy cá nhân. Lệnh chạy lại các job trên Kaggle có ở bước "Thiết lập chung" và trong README của mã nguồn.

## Mô hình giả lập ở bước "Chạy thử"

Máy cá nhân không có GPU NVIDIA nên không chạy được Qwen3-14B. Bước "Chạy thử" mặc định dùng **mô hình giả lập** có sẵn trong bộ điều phối. Mô hình này viết theo kịch bản cố định, nên đáp án của nó không có ý nghĩa. Mọi bước còn lại đều chạy thật:
- gửi truy vấn tới Wikipedia;
- tải trang và cắt đoạn ngữ cảnh;
- gọi Reason-in-Documents;
- chèn kết quả vào chuỗi;
- chèn gợi ý của HedgeGate;
- chấm điểm.

Nếu có một máy chủ vLLM tương thích OpenAI (ví dụ chạy trên Kaggle và mở ra ngoài), chọn **Máy chủ vLLM** và nhập địa chỉ dạng `http://host:8000/v1`. Khi đó bộ điều phối chạy với mô hình thật và nhận câu hỏi tự nhập.

## Chạy mô hình thật trên Kaggle (tùy chọn)

`kaggle_live/SearchO1_HedgeGate_live.ipynb` là sổ tay để quay cảnh mô hình thật chạy trên GPU:
1. Tải `Code_SearchO1_HedgeGate.zip` lên *Kaggle Datasets*. Kaggle giải nén hay giữ nguyên tệp `.zip` đều được, ô 1 của sổ tay tự xử lý.
2. Tạo notebook mới, *File → Import Notebook*, chọn tệp `.ipynb` này.
3. Bật *GPU T4 × 2* và *Internet*. Thêm dataset ở bước 1 vào *Input* (thiếu bước này, ô 1 sẽ báo lỗi kèm danh sách những gì đang có trong `/kaggle/input`).
4. Chạy các ô theo thứ tự. Cài vLLM và nạp mô hình mất khoảng 10–15 phút, nên chạy trước khi bắt đầu quay.
5. Ô số 6 bốc ngẫu nhiên một câu trong đúng 108 câu kiểm tra ở trên; các ô sau chạy Search-o1, HedgeGate trên câu đó.

Sổ tay cũng chạy được trọn vẹn bằng VS Code trên máy cá nhân (chọn kernel của môi trường `dmml-searcho1`). Khi đó ô 2, 3 bỏ qua phần vLLM vì máy không có GPU NVIDIA; các ô Demo chạy bộ điều phối thật với mô hình giả lập, giống bước "Chạy thử" của demo. Cách này dùng để tập trước; muốn có Qwen3-14B thật thì chạy trên Kaggle. Kết quả chạy trên máy nằm ở `kaggle_live/kaggle_work/` (đã được git bỏ qua).

Sổ tay dùng đúng lệnh khởi động vLLM của các job đã chạy thành công trong thí nghiệm. Tuy vậy, nhóm chưa chạy thử nguyên sổ tay trên Kaggle. Nên chạy một lần trước ngày quay.

## Cấu trúc thư mục

```text
demo/
├── app.py                  máy chủ web (thư viện chuẩn của Python)
├── chay_demo.bat           mở demo bằng cách nháy đúp (Windows)
├── KICH_BAN_VIDEO.md       kịch bản quay và lời thoại
├── demo_core/
│   ├── paths.py            đường dẫn tới mã nguồn của nhóm
│   ├── repro.py            chạy tools/reproduce.py, trả log theo thời gian thực
│   ├── trace_parse.py      tách chuỗi suy luận thành các bước
│   ├── signal.py           phân tích tín hiệu do dự bằng module HedgeGate của nhóm
│   └── live.py             tìm Wikipedia và chạy bộ điều phối trực tiếp
├── static/                 giao diện (HTML, CSS, JavaScript, không dùng thư viện ngoài)
├── data/
│   ├── steps.json          nội dung chữ của 8 bước (sửa trực tiếp được)
│   ├── traces.json         vết suy luận Search-o1 thật của 108 câu kiểm tra hỏi đáp (bộ bốc ngẫu nhiên)
│   └── hedge_timeline.json điểm do dự theo đoạn của HedgeGate trên 50 câu GPQA, chỉ số liệu
├── tools/
│   ├── reproduce.py        tái hiện số liệu E1–E4 và phần huấn luyện từ bản ghi Kaggle
│   ├── build_data.py       sinh traces.json và hedge_timeline.json
│   └── make_kaggle_notebook.py   sinh sổ tay Kaggle
├── kaggle_live/            sổ tay chạy mô hình thật trên Kaggle
└── runs/                   kết quả các lần tái hiện và chạy thử (có thể xóa)
```

## Lưu ý về GPQA

Tác giả GPQA đề nghị không công bố câu hỏi của bộ dữ liệu dưới dạng văn bản. Vì vậy:
- Biểu đồ ở bước E4 chỉ hiển thị số liệu (điểm do dự, vị trí kích hoạt, đúng hay sai), không có câu hỏi hay chuỗi suy luận.
- Phần xem chuỗi suy luận ở bước E1 chỉ dùng các bộ hỏi đáp.
