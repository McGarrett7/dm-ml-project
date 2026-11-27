# Search-o1 trên Kaggle và HedgeGate

Mã nguồn đi kèm báo cáo cuối kỳ môn Học máy và Khai phá dữ liệu (HUS–VNU) của nhóm Nguyễn Sơn Tùng, Võ Thị Thúy Ngân, Nguyễn Trang Nhung. Kho mã làm hai việc:

1. **Tái hiện** Search-o1 (Li và cộng sự, EMNLP 2025) với Qwen3-14B-AWQ trên hai GPU T4 miễn phí của Kaggle (Chương 4 của báo cáo).
2. **Phát triển** thêm HedgeGate: cho mô hình đi tìm kiếm ở những chỗ chính nó đang do dự, đo bằng mật độ từ do dự nhận thức trong từng đoạn suy luận (Chương 5).

Commit đầu tiên (`46836cb`) chép nguyên các script của kho [RUC-NLPIR/Search-o1](https://github.com/RUC-NLPIR/Search-o1) tại commit `c76a700`, kèm giấy phép MIT (`LICENSE_SearchO1_MIT`). Mọi thay đổi của nhóm trên tệp gốc xem được bằng:

```bash
git diff 46836cb -- scripts/bing_search.py scripts/evaluate.py
```

## Nhóm đã thêm và sửa gì

| Phần | Tệp | Nội dung |
|---|---|---|
| Backend tìm kiếm | `scripts/search_backends.py` (mới) | Bing Search API ngừng từ 11/08/2025 nên nhóm thay bằng Serper (Google), MediaWiki API (Wikipedia) và `ddgs`. Cả ba trả JSON đúng dạng Bing, nên phần đọc kết quả của mã gốc giữ nguyên. Có danh sách chặn trang lộ đáp án benchmark. |
| Sửa lỗi mã gốc | `scripts/bing_search.py`, `scripts/evaluate.py` (sửa) | Jina gửi `Bearer None` rồi lưu lỗi 401 vào bộ nhớ đệm; thiếu `punkt_tab` của NLTK; lưu cả trang lỗi và kết quả rỗng vào bộ nhớ đệm; `evaluate.py` luôn nạp bộ chấm LiveCodeBench; dấu hai chấm trong tên tệp kết quả (nay thay bằng gạch nối). |
| Bộ điều phối | `scripts/run_agent.py` (mới) | Thay vLLM offline bằng máy chủ vLLM và gọi `/v1/completions` bất đồng bộ. Một script chạy cả suy luận trực tiếp, RAG tiêu chuẩn và Search-o1 với chung ngân sách token. Prompt, thẻ đặc biệt và hàm chấm giữ như bản gốc. Mỗi câu xong được ghi ngay vào `records.jsonl`, chạy lại thì bỏ qua câu đã có. |
| **HedgeGate** | `scripts/hedge.py` (mới) + cờ `--trigger` trong `run_agent.py` | Sinh theo khối 768 token, tách đoạn ở dòng trống, tính đặc trưng do dự (`h_epi`, `hvr`, entropy, ...) cho mỗi đoạn. Khi điểm vượt ngưỡng τ (và còn lượt tìm, đã qua 600 token chờ, chưa quá 3 lần), chèn câu gợi ý và thẻ mở truy vấn để mô hình tự viết truy vấn. Có cổng chặn truy vấn gần trùng (`--gate dup`). Đối chứng: `random`, `interval`, `start`, `trigreason`; thêm chính sách `lr` (hồi quy logistic học trên dev). |
| Thí nghiệm can thiệp E3 | `scripts/run_branch.py` (mới) | Từ vết Search-o1 trên dev, rẽ nhánh tại ranh giới đoạn có điểm do dự cao và thấp: nhánh để nguyên và nhánh ép tìm kiếm. |
| Phân tích | `analysis/` (mới) | `analyze.py`: bảng kết quả, Hình 1 của bài báo, AUROC tín hiệu (E2), cổng hồi quy logistic, hiệu chỉnh ngưỡng bằng mô phỏng, E3, so sánh E4 (McNemar chính xác, bootstrap cặp, Holm). `make_tex.py`, `make_tex_ch5.py` sinh bảng cho báo cáo. `finalize.sh` chạy tất cả. |
| Điều phối Kaggle | `kaggle/` (mới) | `kaggle_ops.py` đẩy job (mã nhúng sẵn trong kernel), xem trạng thái, tải kết quả; `plans.py` khai báo mọi job; `kernel_template.py` là mẫu kernel; `progress.py` theo dõi log trực tiếp, ghi `TIEN_DO.md`. |
| Dữ liệu | `prepare_data.py`, `data/` (mới) | Tải GPQA, MATH500, AIME24, AMC23 và các bộ hỏi đáp của FlashRAG; xáo phương án GPQA có seed; tập dev/test cố định trong `data/splits/`. |
| Kiểm thử | `tests/` (mới) | 5 bộ kiểm thử chạy không cần GPU và không gọi mạng. |

Các script gốc `run_search_o1.py`, `run_naive_rag.py`, `run_direct_gen.py`, `run_rag_agent.py`, `prompts.py`, `utils/`, `lcb_runner/` giữ nguyên để đối chiếu.

## Cấu trúc thư mục

```text
code/
├── scripts/            mã chạy (gốc + phần nhóm viết, xem bảng trên)
├── kaggle/             điều khiển Kaggle API: kaggle_ops.py, plans.py, kernel_template.py, progress.py
├── analysis/           phân tích trên CPU; analysis/out/ là kết quả đã tính (csv, json, joblib, hình)
├── data/               dữ liệu đã chuẩn bị + data/splits/ (id tập dev/test)
├── results/            đầu ra tải về từ Kaggle: results/<job>/outputs/<run>/records.jsonl, logs/, status.json
├── tests/              kiểm thử offline
├── prepare_data.py
├── requirements.txt
└── LICENSE_SearchO1_MIT
```

`results/*/cache/` (bộ nhớ đệm tìm kiếm) và `results/*/searcho1/` (bản sao mã trong kernel) không có trong kho vì nặng và chạy lại được.

## Cài đặt

```bash
pip install -r requirements.txt
```

Python từ 3.9 trở lên. Máy cá nhân không cần GPU hay vLLM; vLLM chỉ được cài trong kernel Kaggle (`vllm==0.34.0`).

Khóa API **không** có trong kho. Đặt ngoài thư mục dự án:

```text
~/.searcho1/keys.json            {"serper": ["KEY_1", "KEY_2"], "wiki_contact": "<email liên hệ cho User-Agent của Wikipedia>"}
~/.kaggle/<ACC>/kaggle.json      mỗi tài khoản Kaggle một thư mục
```

## Chạy thử trên máy cá nhân (không cần GPU)

Backend `mock` là mô hình giả lập, phần tìm kiếm vẫn gọi Wikipedia thật, nên đi qua đủ các bước: tìm kiếm, Reason-in-Documents, chèn gợi ý, chấm điểm. Cần mạng để gọi Wikipedia và tải tokenizer Qwen3.

```bash
# Search-o1
python scripts/run_agent.py --method searcho1 --dataset bamboogle --subset_num 3 --backend mock \
       --tokenizer Qwen/Qwen3-8B --search_engine wikipedia --out_dir outputs/smoke.searcho1
# HedgeGate (hạ ngưỡng và bỏ thời gian chờ cho dễ kích hoạt)
python scripts/run_agent.py --method searcho1 --dataset bamboogle --subset_num 3 --backend mock \
       --tokenizer Qwen/Qwen3-8B --search_engine wikipedia --trigger hedge --tau 5 --cooldown 0 --gate dup \
       --out_dir outputs/smoke.hedge
# Kiểm thử
python tests/test_agent_loop.py && python tests/test_policy.py && python tests/test_analysis.py \
       && python tests/test_branch.py && python tests/test_plans.py
```

## Cấu hình HedgeGate dùng trong E4

Lệnh thật của nhánh HedgeGate trên Kaggle (lấy từ `results/e4s-gpqa-hedge/outputs/gpqa.test.hedge/run_args.json`):

```bash
python scripts/run_agent.py --method searcho1 --dataset gpqa --split diamond \
       --ids_file data/splits/gpqa_test.json --subset_num 50 --search_engine serper \
       --model_family qwen3 --tokenizer Qwen/Qwen3-14B --seed 0 \
       --trigger hedge --tau 36.3636 --window 2 --cooldown 600 --max_triggers 3 --gate dup
```

τ = 36.36 là phân vị 95 của `h_epi` trên GPQA dev. Giá trị này, cùng `random_p` của đối chứng ngẫu nhiên (khớp số lần kích hoạt kỳ vọng), được `analyze.py calibrate` ghi vào `analysis/out/calibration.json`; `plans.py` đọc thẳng từ tệp đó.

## Chạy trên Kaggle

```bash
python kaggle/kaggle_ops.py accounts                         # liệt kê tài khoản đã cấu hình
python kaggle/kaggle_ops.py keys   --account ACC             # một lần mỗi tài khoản: dataset riêng tư chứa keys.json
python kaggle/kaggle_ops.py push   --account ACC --job JOB   # T4 x2, mã nhúng trong kernel
python kaggle/kaggle_ops.py status --account ACC --job JOB
python kaggle/kaggle_ops.py pull   --account ACC --job JOB   # -> results/JOB/
python kaggle/progress.py --interval 60                      # log trực tiếp -> TIEN_DO.md
```

E3 và E4 cần vết dev và bộ nhớ đệm tìm kiếm, nên trước đó phải chạy `prev` rồi đẩy job với `--with_prev`:

```bash
python kaggle/kaggle_ops.py prev --account ACC --runs gpqa.dev.searcho1 --caches serper \
       --from_jobs e1v2-dev-so1 e1v2-gpqa-so1
python kaggle/kaggle_ops.py push --account ACC --job e3s-gpqa-base   --with_prev
python kaggle/kaggle_ops.py push --account ACC --job e4s-gpqa-hedge  --with_prev
python kaggle/kaggle_ops.py push --account ACC --job e4s-gpqa-random --with_prev
```

Mỗi tài khoản Kaggle chạy tối đa hai phiên GPU cùng lúc.

## Các job cho ra số liệu trong báo cáo

| Thí nghiệm | Job (trong `results/`) | Nội dung | Báo cáo |
|---|---|---|---|
| Chọn mô hình nền | `pilot-4b`, `pilot-8b`, `pilot-14b` | 12 câu dev mỗi lượt, chọn Qwen3-14B-AWQ | Mục 5 (pilot) |
| E1 dev | `e1v2-dev-so1`, `e1v2-dev-base` | Search-o1 và suy luận trực tiếp trên tập dev | Ch. 4, 5 |
| E1 GPQA | `e1v2-gpqa-so1`, `e3s-gpqa-base` | 50 câu đầu tập kiểm tra GPQA: Search-o1, trực tiếp, RAG tiêu chuẩn | Ch. 4 |
| E1 hỏi đáp | `e1s-qa-bamboogle`, `e1s-qa-musique`, `e1s-qa-hotpotqa`, `e1v2-2wiki40` | 27 câu đầu mỗi bộ: Search-o1 và trực tiếp | Ch. 4 |
| E2 tín hiệu | dùng vết của `e1v2-dev-so1`, `e1v2-dev-base` | AUROC của mật độ từ do dự | Ch. 5 |
| E3 can thiệp | `e3s-gpqa-base` (lượt `gpqa.dev.e3`) | 16 câu GPQA dev | Ch. 5 |
| E4 trực tuyến | `e4s-gpqa-hedge`, `e4s-gpqa-random` (so với `e1v2-gpqa-so1`) | 50 câu đầu tập kiểm tra GPQA | Ch. 5 |

Job `e1-*` lần đầu bị dừng vì lỗi token kết thúc lượt `<|im_end|>` lọt vào khối kết quả tìm kiếm (đã sửa ở commit `76015a0`). Các job `e1v2-qa-test`, `e3r-gpqa`, `e4r-*` bị dừng khi nhóm thu nhỏ cỡ mẫu còn 1/3 vì hạn nộp. Không job bị dừng nào được dùng trong báo cáo; lịch sử ghi trong `results/jobs.json`.

## Tái tạo số liệu trong báo cáo

```bash
bash analysis/finalize.sh
```

Script đọc `results/`, tính lại mọi bảng bằng hàm chấm gốc, ghi vào `analysis/out/`. Nếu thư mục `report/` nằm cạnh `code/` thì ghi bảng vào `report/So_lieu/` và biên dịch lại báo cáo; nếu không thì ghi vào `analysis/out/So_lieu/`. Bộ lọc `--first gpqa=50 qa=27` lấy đúng các câu đầu như `--subset_num` trên Kaggle.

Kết quả chính (Qwen3-14B-AWQ, độ chính xác GPQA / EM hỏi đáp, %):

| | Trực tiếp | RAG tiêu chuẩn | Search-o1 | HedgeGate | Ngẫu nhiên |
|---|---|---|---|---|---|
| GPQA (50 câu) | 76.0 | 74.0 | 68.0 | 72.0 | 64.0 |
| HotpotQA (27) | 22.2 | – | 44.4 | – | – |
| 2Wiki (27) | 22.2 | – | 44.4 | – | – |
| MuSiQue (27) | 3.7 | – | 33.3 | – | – |
| Bamboogle (27) | 37.0 | – | 44.4 | – | – |

- E2: mật độ từ do dự báo trước lần mô hình tự tìm kiếm trên GPQA dev (AUROC 0.80, KTC 95% [0.60; 0.91]), nhưng gần như không trên hỏi đáp (0.54).
- E3: tương tác Δ = +6.2 điểm, KTC 95% [−12.5; +25.0], p = 1.0, tức đúng chiều giả thuyết nhưng không có ý nghĩa thống kê.
- E4: HedgeGate hơn Search-o1 4 điểm và hơn đối chứng ngẫu nhiên 8 điểm; p McNemar sau hiệu chỉnh Holm lần lượt 1.0 và 0.875. Cả hai chênh lệch đều chưa có ý nghĩa thống kê với 50 câu.

## Lưu ý

- **GPQA:** tác giả GPQA đề nghị không đăng câu hỏi dưới dạng văn bản thô lên mạng. `data/GPQA/` và các `records.jsonl` của GPQA trong `results/` chứa nguyên văn câu hỏi, nên **không đưa kho này lên kho công khai** (GitHub public, v.v.). Có thể xóa `data/GPQA/` rồi tạo lại bằng `prepare_data.py`.
- **Sai khác cố ý so với mã gốc:** prompt RAG tiêu chuẩn của mã gốc thiếu một dòng trống; nhóm giữ nguyên để so sánh công bằng với bài báo (ghi trong Chương 4).
- `TIEN_DO.md` và `results/progress.json` là đầu ra của bộ theo dõi; tất cả job đã kết thúc.
