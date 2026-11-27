# Search-o1: phân tích, tái hiện và hướng phát triển HedgeGate

Đồ án cuối kỳ môn **Học máy và Khai phá dữ liệu**, Trường Đại học Khoa học Tự nhiên, ĐHQG Hà Nội.

Nhóm thực hiện: Nguyễn Sơn Tùng, Võ Thị Thúy Ngân, Nguyễn Trang Nhung.

Bài báo nghiên cứu: X. Li và cộng sự, *Search-o1: Agentic Search-Enhanced Large Reasoning Models*, EMNLP 2025, tr. 5420–5438 ([mã gốc](https://github.com/RUC-NLPIR/Search-o1)).

Đồ án gồm ba phần:

1. Phân tích phương pháp Search-o1 đối chiếu với mã nguồn công bố, và phân tích lại các kết quả thực nghiệm của bài báo.
2. Tái hiện Search-o1 ở quy mô thu nhỏ với Qwen3-14B-AWQ trên hai GPU T4 miễn phí của Kaggle. Do Bing Search API đã ngừng hoạt động, phần tìm kiếm dùng Serper (Google) cho GPQA và Wikipedia cho bốn bộ hỏi đáp nhiều bước.
3. Đề xuất, cài đặt và kiểm chứng **HedgeGate**: chủ động kích hoạt tìm kiếm khi mật độ từ do dự trong chuỗi suy luận vượt một ngưỡng, không cần huấn luyện mô hình nền.

## Cấu trúc thư mục

```text
.
├── report/                      báo cáo LaTeX theo mẫu của HUS
│   ├── DoAn.tex                 tệp chính
│   ├── DoAn.pdf                 bản PDF đã biên dịch
│   ├── Bia.tex                  trang bìa
│   ├── Chuong/                  tóm tắt, danh mục viết tắt, 6 chương và phụ lục
│   ├── So_lieu/                 bảng số liệu sinh tự động từ code/analysis
│   ├── Hinhve/                  hình vẽ
│   ├── Danh_sach_tai_lieu_tham_khao.bib
│   ├── .latexmkrc               cấu hình latexmk: gom file phụ khi biên dịch vào build/
│   └── build/                   file phụ khi biên dịch (aux, log, bbl, ...), không đưa lên git
├── code/                        mã nguồn tái hiện Search-o1 và HedgeGate
│   ├── scripts/                 mã chạy: mã gốc của Search-o1 và phần nhóm viết (run_agent.py, hedge.py, ...)
│   ├── kaggle/                  điều phối các lượt chạy trên Kaggle
│   ├── analysis/                phân tích kết quả, sinh bảng cho report/So_lieu
│   ├── data/                    dữ liệu đã chuẩn bị và tập dev/test cố định
│   ├── results/                 kết quả tải về từ Kaggle (records.jsonl, log, trạng thái)
│   ├── tests/                   kiểm thử chạy không cần GPU
│   └── README.md                hướng dẫn chi tiết cho phần mã
├── demo/                        chương trình demo (web 5 tab) và kịch bản quay video
└── docs/
    └── 2025.emnlp-main.276.pdf  bài báo gốc
```

## Báo cáo

| Chương | Nội dung |
|---|---|
| 1 | Giới thiệu đề tài |
| 2 | Cơ sở lý thuyết và các nghiên cứu liên quan |
| 3 | Phương pháp Search-o1 và các chi tiết cài đặt |
| 4 | Thực nghiệm và đánh giá: phân tích kết quả của bài báo, độ đo và kiểm định, thực nghiệm tái hiện của nhóm |
| 5 | Hướng phát triển và thực nghiệm HedgeGate |
| 6 | Kết luận |
| Phụ lục | Ví dụ minh họa từ các lượt chạy của nhóm |

Biên dịch (cần TeX Live hoặc MiKTeX có gói `vietnam`, `biblatex`, backend `bibtex`):

```bash
cd report
latexmk -pdf DoAn.tex      # DoAn.pdf nằm cạnh DoAn.tex, các file phụ vào report/build/
```

## Demo

Chương trình demo chỉ dùng thư viện chuẩn của Python cùng mã trong `code/`, không cần GPU. Chạy `python demo/app.py` (hoặc nháy đúp `demo/chay_demo.bat` trên Windows); chi tiết xem [demo/README.md](demo/README.md).

## Mã nguồn

Xem [code/README.md](code/README.md) để biết phần nhóm đã thêm và sửa so với mã gốc, cách cài đặt, chạy thử trên máy cá nhân (không cần GPU) và chạy trên Kaggle.

Tính lại toàn bộ bảng số liệu của báo cáo từ kết quả trong `code/results/`:

```bash
cd code
bash analysis/finalize.sh      # ghi bảng vào ../report/So_lieu và hình vào ../report/Hinhve
```

Khóa API (Serper, Kaggle) không có trong kho; cách cấu hình nằm trong `code/README.md`.

## Giấy phép

Các script gốc trong `code/scripts/` lấy từ [RUC-NLPIR/Search-o1](https://github.com/RUC-NLPIR/Search-o1) tại commit `c76a700`, theo giấy phép MIT (`code/LICENSE_SearchO1_MIT`).
