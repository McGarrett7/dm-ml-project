# Search-o1 Revisited: Reproduction and HedgeGate

Phân tích, tái hiện và mở rộng **Search-o1** ([Li et al., EMNLP 2025](https://aclanthology.org/2025.emnlp-main.276/)), một khung tích hợp tìm kiếm tác tử (agentic search) và mô-đun tinh lọc tài liệu Reason-in-Documents vào chuỗi suy luận dài của mô hình suy luận lớn (LRM).

[Báo cáo (PDF)](report/DoAn.pdf) · [Bài báo gốc](docs/2025.emnlp-main.276.pdf) · [Mã gốc Search-o1](https://github.com/RUC-NLPIR/Search-o1)

## Tổng quan

Kho này gồm ba phần:

1. **Phân tích.** Đối chiếu phương pháp Search-o1 với mã nguồn công bố, làm rõ các chi tiết cài đặt có thể ảnh hưởng tới kết quả (giới hạn số lần tìm kiếm, bộ nhớ đệm truy vấn, ngân sách token, chiến lược dự phòng), và phân tích lại các kết quả thực nghiệm của bài báo.
2. **Tái hiện.** Chạy lại Search-o1 ở quy mô thu nhỏ với mô hình nền Qwen3-14B-AWQ phục vụ qua vLLM. Vì Bing Search API đã ngừng hoạt động, phần tìm kiếm dùng Serper (Google) cho GPQA và Wikipedia cho bốn bộ hỏi đáp nhiều bước (HotpotQA, 2WikiMultihopQA, MuSiQue, Bamboogle). Mọi so sánh đều kèm khoảng tin cậy bootstrap và kiểm định McNemar chính xác có hiệu chỉnh Holm.
3. **HedgeGate.** Một cơ chế kích hoạt tìm kiếm không cần huấn luyện. Khi mật độ từ do dự (như "maybe", "I think") trong một đoạn suy luận vượt ngưỡng, hệ thống chèn một câu gợi ý để mô hình tự viết truy vấn tìm kiếm. Kèm theo là các điều kiện an toàn (thời gian chờ, số lần kích hoạt tối đa) và bộ lọc truy vấn gần trùng.

Thực nghiệm được tổ chức thành bốn thí nghiệm:

| Thí nghiệm | Mục đích |
|---|---|
| E1 | Tái hiện Search-o1 so với suy luận trực tiếp và RAG tiêu chuẩn |
| E2 | Đánh giá mật độ từ do dự như một tín hiệu dự báo câu trả lời sai (AUROC) |
| E3 | Thí nghiệm can thiệp: ép tìm kiếm tại đoạn có điểm do dự cao so với thấp |
| E4 | Thử nghiệm trực tuyến HedgeGate so với Search-o1 gốc và bộ kích hoạt ngẫu nhiên |

Kết quả chi tiết và thảo luận nằm trong Chương 4–6 của [báo cáo](report/DoAn.pdf).

## Cấu trúc thư mục

```text
.
├── report/                      báo cáo LaTeX
│   ├── DoAn.tex                 tệp chính
│   ├── DoAn.pdf                 bản PDF đã biên dịch
│   ├── Chuong/                  tóm tắt, danh mục viết tắt, 6 chương và phụ lục
│   ├── So_lieu/                 bảng số liệu sinh tự động từ code/analysis
│   ├── Hinhve/                  hình vẽ
│   └── Danh_sach_tai_lieu_tham_khao.bib
├── code/                        mã nguồn tái hiện Search-o1 và HedgeGate
│   ├── scripts/                 mã gốc của Search-o1 và phần mở rộng (run_agent.py, hedge.py, ...)
│   ├── kaggle/                  điều phối các lượt chạy trên Kaggle
│   ├── analysis/                phân tích kết quả, sinh bảng cho report/So_lieu
│   ├── data/                    dữ liệu đã chuẩn bị và tập dev/test cố định
│   ├── results/                 bản ghi các lượt chạy (records.jsonl, log, trạng thái)
│   └── tests/                   kiểm thử chạy không cần GPU
├── demo/                        giao diện web minh họa Search-o1 và HedgeGate
└── docs/                        bài báo gốc
```

## Bắt đầu nhanh

```bash
pip install -r code/requirements.txt

# Chạy thử Search-o1 với mô hình giả lập (không cần GPU), tìm kiếm Wikipedia thật
cd code
python scripts/run_agent.py --method searcho1 --dataset bamboogle --subset_num 3 --backend mock \
       --tokenizer Qwen/Qwen3-8B --search_engine wikipedia --out_dir outputs/smoke.searcho1

# Bật HedgeGate
python scripts/run_agent.py --method searcho1 --dataset bamboogle --subset_num 3 --backend mock \
       --tokenizer Qwen/Qwen3-8B --search_engine wikipedia --trigger hedge --tau 5 --cooldown 0 --gate dup \
       --out_dir outputs/smoke.hedge
```

Cách cấu hình khóa API, chạy với máy chủ vLLM thật và chạy trên Kaggle xem tại [code/README.md](code/README.md).

### Tính lại bảng số liệu

```bash
cd code
bash analysis/finalize.sh      # ghi bảng vào ../report/So_lieu và hình vào ../report/Hinhve
```

### Demo

```bash
python demo/app.py             # mở http://127.0.0.1:8765
```

Demo chạy trên CPU, chỉ cần thư viện chuẩn của Python cho phần lớn các tab; chi tiết xem [demo/README.md](demo/README.md).

### Biên dịch báo cáo

Cần TeX Live hoặc MiKTeX có gói `vietnam`, `biblatex` (backend `bibtex`):

```bash
cd report
latexmk -pdf DoAn.tex          # file phụ khi biên dịch nằm trong report/build/
```

## Trích dẫn

Nếu dùng Search-o1, vui lòng trích dẫn bài báo gốc:

```bibtex
@inproceedings{li2025searcho1,
  title     = {{Search-o1}: Agentic Search-Enhanced Large Reasoning Models},
  author    = {Li, Xiaoxi and Dong, Guanting and Jin, Jiajie and Zhang, Yuyao and Zhou, Yujia and Zhu, Yutao and Zhang, Peitian and Dou, Zhicheng},
  booktitle = {Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing},
  pages     = {5420--5438},
  year      = {2025},
  publisher = {Association for Computational Linguistics},
  doi       = {10.18653/v1/2025.emnlp-main.276}
}
```

## Giấy phép

Các script gốc trong `code/scripts/` lấy từ [RUC-NLPIR/Search-o1](https://github.com/RUC-NLPIR/Search-o1) tại commit `c76a700`, theo giấy phép MIT (`code/LICENSE_SearchO1_MIT`).
