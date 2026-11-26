# Hướng dẫn chạy thực nghiệm phần cải tiến Search-o1 trên Kaggle

Tài liệu này hướng dẫn từng bước chạy các thực nghiệm của Mục 4.7 trong báo cáo. Các thực nghiệm đánh giá 4 đề xuất ở Mục 3.8:

| Đề xuất | Nội dung | Được đánh giá ở bước |
|---|---|---|
| Đề xuất 1 | Bộ truy xuất BM25 cục bộ thay cho Bing + Jina | Mọi lần chạy (`main`, `sweep`) |
| Đề xuất 2 | Kiểm chứng đầu ra Reason-in-Documents bằng NLI | `main` (cấu hình `local.rid` và `local.rid.nli`) |
| Đề xuất 3 | Đo chi phí: số lần search, token, thời gian | Mọi lần chạy, tổng hợp ở bước `analyze` |
| Đề xuất 4 | Phân loại lỗi E1–E5 | Bước `analyze` và gán nhãn tay |

Người chạy **không cần sửa code**. Mọi thao tác đều là chạy lệnh có sẵn trong notebook Kaggle.

---

## 0. Tổng quan công việc

Có **3 phần chạy GPU** độc lập với nhau. Nên chia cho 3 người, mỗi người dùng tài khoản Kaggle của mình để chạy song song:

| Phần | Lệnh | Số lần chạy mô hình | Thư mục kết quả tạo ra |
|---|---|---|---|
| P1 | `bash scripts/kaggle_run.sh hotpotqa main` | 4 | `hotpotqa.qwen3-4b.direct.local`, `hotpotqa.qwen3-4b.search_o1.local.raw`, `...local.rid`, `...local.rid.nli` |
| P2 | `bash scripts/kaggle_run.sh 2wiki main` | 4 | như trên nhưng tiền tố `2wiki.` |
| P3 | `bash scripts/kaggle_run.sh hotpotqa sweep` | 3 | `hotpotqa.qwen3-4b.search_o1.local.rid.k1`, `.k3`, `.k5` |

Ý nghĩa 4 cấu hình trong `main`:

| Tên thư mục (hậu tố) | Cấu hình trong báo cáo (Bảng 4.7) |
|---|---|
| `direct.local` | (1) Suy luận trực tiếp, không tìm kiếm |
| `search_o1.local.raw` | (2) Agentic RAG: chèn thẳng tài liệu, không có Reason-in-Documents |
| `search_o1.local.rid` | (3) Search-o1 gốc. NLI chỉ ghi điểm, không sửa gì |
| `search_o1.local.rid.nli` | (4) Search-o1 + lọc NLI (phương pháp đề xuất) |

Sau khi có đủ kết quả, **một người** chạy bước `analyze` (mục 6) và gán nhãn tay (mục 7).

> **Thời gian:** Chưa đo được trên T4. Bước `smoke` (mục 4) sẽ cho biết số giây mỗi câu, từ đó ước lượng thời gian thật (xem mục 4.3).

---

## 1. Chuẩn bị (làm một lần)

### 1.1. Tài khoản Kaggle
1. Đăng ký tài khoản tại https://www.kaggle.com.
2. **Xác minh số điện thoại** (Settings → Phone verification). Chưa xác minh thì không bật được GPU và Internet cho notebook.

### 1.2. Quyền truy cập repo GitHub
Repo `McGarrett7/dm-ml-project` đang ở chế độ **private**. Chọn **một** trong hai cách:

- **Cách A (đơn giản nhất):** nhờ chủ repo tạm chuyển repo sang Public. Khi đó bỏ qua bước Secret ở mục 2.3.
- **Cách B:** chủ repo thêm bạn làm collaborator (GitHub → Settings → Collaborators). Sau đó bạn tạo Personal Access Token:
  1. GitHub → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → Generate new token.
  2. Repository access: chọn `McGarrett7/dm-ml-project`. Permissions: **Contents = Read-only**.
  3. Copy token (dạng `github_pat_...`). Token chỉ hiện một lần.

---

## 2. Tạo notebook Kaggle

### 2.1. Tạo notebook
Kaggle → **Create → New Notebook**.

### 2.2. Cấu hình notebook
Ở panel bên phải (**Settings**):
- **Accelerator:** `GPU T4 x2`. Phải chọn đúng loại **x2**, vì script chia mô hình ra 2 GPU.
- **Internet:** `On` (để tải mô hình Qwen3-4B và dữ liệu).
- **Persistence:** để mặc định.

### 2.3. (Chỉ với Cách B) Thêm token vào Secrets
Menu **Add-ons → Secrets → Add a new secret**:
- Label: `GITHUB_TOKEN`
- Value: token vừa tạo

Sau đó tick chọn secret này cho notebook.

---

## 3. Cài đặt môi trường (các cell đầu của notebook)

Chạy lần lượt từng cell dưới đây. Mỗi khối code là **một cell**.

### Cell 1. Clone code

Nếu repo Public (Cách A):
```python
%cd /kaggle/working
!git clone https://github.com/McGarrett7/dm-ml-project.git Project
%cd /kaggle/working/Project
!git log --oneline -3
```

Nếu repo Private (Cách B):
```python
from kaggle_secrets import UserSecretsClient
token = UserSecretsClient().get_secret("GITHUB_TOKEN")
%cd /kaggle/working
!git clone https://{token}@github.com/McGarrett7/dm-ml-project.git Project
%cd /kaggle/working/Project
!git remote set-url origin https://github.com/McGarrett7/dm-ml-project.git
!git log --oneline -3
```
> Lệnh `set-url` xóa token khỏi cấu hình git, để token không bị lưu lại trong output của notebook.

**Kiểm tra:** dòng commit trên cùng phải là commit mới nhất trên GitHub.

### Cell 2. Cài thư viện
```python
!pip install -q vllm bm25s pdfplumber
!python -c "import nltk; nltk.download('punkt', quiet=True); nltk.download('punkt_tab', quiet=True)"
!python -c "import vllm, torch; print('vllm', vllm.__version__, '| torch', torch.__version__, '| GPUs', torch.cuda.device_count())"
```
**Kiểm tra:** dòng cuối phải in `GPUs 2`. Nếu in `GPUs 0` hoặc `1`, quay lại mục 2.2 kiểm tra Accelerator.

> Lúc cài có thể xuất hiện cảnh báo xung đột phiên bản với các gói Kaggle cài sẵn (dependency conflict). Bỏ qua được, miễn là dòng kiểm tra in ra bình thường.

### Cell 3. Tạo dữ liệu và kho tài liệu
```python
!python scripts/prepare_local_data.py --n 200 --seed 42
!ls -la data/corpus data/QA_Datasets
```
**Kiểm tra:** output có hai dòng
```
hotpotqa: 7405 dev questions, corpus 66581 paragraphs -> ... sampled 200
2wiki: 12576 dev questions, corpus 54957 paragraphs -> ... sampled 200
```
Nếu số liệu khác, **dừng lại** và báo cho trưởng nhóm. Số liệu khác nghĩa là tập câu hỏi khác với báo cáo.

---

## 4. Chạy thử (smoke test), bắt buộc trước khi chạy thật

### Cell 4. Chạy 5 câu
```python
!mkdir -p logs
!bash scripts/kaggle_run.sh hotpotqa smoke 2>&1 | tee logs/smoke.log | tail -40
```
Bước này tải mô hình (khoảng 8 GB), nên lần đầu mất vài phút.

### Cell 5. Kiểm tra kết quả smoke
```python
import json, glob
p = glob.glob('outputs/runs.baselines/hotpotqa.*.search_o1.smoke/run_stats.json')[0]
s = json.load(open(p))
pq = s['per_question']
print('sec/question     :', round(s['total_time_s'] / len(pq), 1))
print('searches/question:', sum(q['search_count'] for q in pq) / len(pq))
print('có đáp án        :', sum(bool(q['pred_answer']) for q in pq), '/', len(pq))
print('timers (s)       :', {k: round(v, 1) for k, v in s['timers_s'].items()})
for q in pq[:2]:
    print('\nQ:', q['question_text'], '| gold:', q['answer'], '| pred:', q['pred_answer'])
    for x in q['searches']:
        print('  query:', x['query'])
        print('  info :', x.get('verified_info', x.get('refined_info', ''))[:200])
```

### 4.1. Đánh giá kết quả smoke

| Hiện tượng | Ý nghĩa | Xử lý |
|---|---|---|
| Không lỗi, `searches/question` > 0, phần lớn câu có đáp án | Mọi thứ chạy đúng | Chuyển sang mục 5 |
| `searches/question` = 0 | Mô hình không biết dùng công cụ tìm kiếm | **Dừng**, báo trưởng nhóm (cần đổi mô hình) |
| "có đáp án" = 0/5 | Mô hình sinh tới giới hạn token mà chưa trả lời | Báo trưởng nhóm, kèm file `logs/smoke.log` |
| Lỗi khi khởi tạo vLLM | Xem mục 4.2 | |

### 4.2. Xử lý lỗi thường gặp

Chạy lại Cell 4 sau mỗi cách sửa. Thử lần lượt từ trên xuống:

| Lỗi trong log | Cách sửa (thêm vào **đầu** lệnh trong Cell 4) |
|---|---|
| `CUDA out of memory` / `No available memory for the cache blocks` | `GPU_UTIL=0.75 MAX_LEN=12288 bash scripts/kaggle_run.sh hotpotqa smoke ...` |
| Lỗi liên quan CUDA graph / capture | `EXTRA_ARGS="--enforce_eager" bash scripts/kaggle_run.sh ...` |
| Lỗi về compute capability / FlashAttention / GPU không hỗ trợ | Cài phiên bản vLLM cũ hơn: `!pip install -q "vllm==0.8.5"`, rồi restart kernel (**Run → Restart**), chạy lại từ Cell 1, và chạy smoke bằng lệnh `!VLLM_USE_V1=0 bash scripts/kaggle_run.sh hotpotqa smoke ...` |
| Treo ở bước khởi tạo nhiều GPU (NCCL) | `!NCCL_P2P_DISABLE=1 bash scripts/kaggle_run.sh hotpotqa smoke ...` |

Ví dụ kết hợp nhiều cách sửa:
```python
!GPU_UTIL=0.75 EXTRA_ARGS="--enforce_eager" bash scripts/kaggle_run.sh hotpotqa smoke 2>&1 | tee logs/smoke.log | tail -40
```

> **Quan trọng:** các biến đã dùng cho smoke thành công (`GPU_UTIL`, `MAX_LEN`, `EXTRA_ARGS`, phiên bản vLLM) phải được **dùng y hệt** cho các lần chạy thật, và phải **ghi lại** để đưa vào báo cáo.

### 4.3. Ước lượng thời gian
Lấy `sec/question` của smoke nhân với **200 câu × 4 cấu hình** (P1, P2) hoặc **200 × 3** (P3). Đây chỉ là ước lượng thô. Smoke chạy 5 câu cùng lúc nên thông lượng thấp hơn khi chạy 200 câu theo lô, và cấu hình `direct` nhanh hơn nhiều.

- Kaggle giới hạn mỗi phiên chạy tối đa 12 giờ, và có hạn mức giờ GPU mỗi tuần. Xem số giờ còn lại ở trang Settings của tài khoản.
- Nếu ước lượng vượt 10 giờ cho một phần, hãy giảm số câu bằng biến `N` (ví dụ `N=100`). **Mọi phần phải dùng cùng một giá trị `N`**, và báo trưởng nhóm để sửa báo cáo.

---

## 5. Chạy thật

### 5.1. Viết cell chạy
Thay Cell 4 và Cell 5 bằng cell dưới đây. Chọn **đúng phần được giao**, xóa các dòng còn lại:

```python
!mkdir -p logs
# P1:
!bash scripts/kaggle_run.sh hotpotqa main  2>&1 | tee logs/hotpotqa_main.log  | tail -20
# P2:
# !bash scripts/kaggle_run.sh 2wiki main   2>&1 | tee logs/2wiki_main.log    | tail -20
# P3:
# !bash scripts/kaggle_run.sh hotpotqa sweep 2>&1 | tee logs/hotpotqa_sweep.log | tail -20
```
Nhớ thêm vào đầu lệnh các biến sửa lỗi đã dùng ở smoke (nếu có).

Thêm một cell cuối để đóng gói kết quả:
```python
!cd /kaggle/working/Project && zip -qr /kaggle/working/ket_qua.zip outputs logs
!ls -la /kaggle/working/ket_qua.zip
```

### 5.2. Chạy nền (khuyến nghị)
Phiên tương tác có thể bị ngắt khi đóng trình duyệt hoặc để máy rảnh lâu. Vì vậy nên chạy nền:
1. Bấm **Save Version** (góc trên bên phải).
2. Chọn **Save & Run All (Commit)**, rồi bấm Save.
3. Theo dõi tiến độ ở mục **Versions** (biểu tượng đồng hồ). Có thể đóng trình duyệt.
4. Khi version chạy xong (trạng thái thành công), mở version đó → tab **Output** → tải file `ket_qua.zip`.

> Nếu version bị lỗi giữa chừng: các cấu hình đã chạy xong vẫn nằm trong output. Mở log của version để xem lỗi ở cấu hình nào, rồi báo trưởng nhóm. **Không** tự sửa code.

### 5.3. Kiểm tra trước khi gửi
Giải nén `ket_qua.zip`. Mỗi thư mục cấu hình trong `outputs/runs.baselines/` phải có file `run_stats.json`:
- P1, P2: đủ 4 thư mục (`direct.local`, `local.raw`, `local.rid`, `local.rid.nli`).
- P3: đủ 3 thư mục (`local.rid.k1`, `.k3`, `.k5`).

Gửi file `ket_qua.zip` cho trưởng nhóm, kèm các thông tin:
- Phần đã chạy (P1/P2/P3).
- Phiên bản vLLM (dòng in ra ở Cell 2).
- Các biến đã dùng (`GPU_UTIL`, `MAX_LEN`, `EXTRA_ARGS`, `N`), nếu khác mặc định.

---

## 6. Tổng hợp và phân tích (một người làm, trên Kaggle hoặc máy cá nhân)

Bước này **không cần GPU**.

### 6.1. Gộp kết quả
Trong thư mục repo, giải nén cả 3 file zip vào **cùng** thư mục `outputs/runs.baselines/`. Kết quả cần có 11 thư mục:
```
outputs/runs.baselines/
├── hotpotqa.qwen3-4b.direct.local
├── hotpotqa.qwen3-4b.search_o1.local.raw
├── hotpotqa.qwen3-4b.search_o1.local.rid
├── hotpotqa.qwen3-4b.search_o1.local.rid.nli
├── hotpotqa.qwen3-4b.search_o1.local.rid.k1
├── hotpotqa.qwen3-4b.search_o1.local.rid.k3
├── hotpotqa.qwen3-4b.search_o1.local.rid.k5
├── 2wiki.qwen3-4b.direct.local
├── 2wiki.qwen3-4b.search_o1.local.raw
├── 2wiki.qwen3-4b.search_o1.local.rid
└── 2wiki.qwen3-4b.search_o1.local.rid.nli
```

### 6.2. Chạy phân tích
Nếu chạy trên máy cá nhân, cần Python 3.10 trở lên và các gói sau:
```bash
pip install numpy datasets
python scripts/prepare_local_data.py --n 200 --seed 42   # tạo data/corpus (cần cho phân loại lỗi)
```
Sau đó chạy:
```bash
bash scripts/kaggle_run.sh hotpotqa analyze
bash scripts/kaggle_run.sh 2wiki analyze
```
Trên Windows không có `bash`, mở **Command Prompt** (cmd, không phải PowerShell) và chạy trực tiếp (ví dụ cho hotpotqa, với 2wiki thay `hotpotqa` bằng `2wiki` và bỏ các thư mục `k1/k3/k5`):
```bash
python scripts/analyze_runs.py ^
  --runs outputs/runs.baselines/hotpotqa.qwen3-4b.direct.local outputs/runs.baselines/hotpotqa.qwen3-4b.search_o1.local.raw outputs/runs.baselines/hotpotqa.qwen3-4b.search_o1.local.rid outputs/runs.baselines/hotpotqa.qwen3-4b.search_o1.local.rid.nli outputs/runs.baselines/hotpotqa.qwen3-4b.search_o1.local.rid.k1 outputs/runs.baselines/hotpotqa.qwen3-4b.search_o1.local.rid.k3 outputs/runs.baselines/hotpotqa.qwen3-4b.search_o1.local.rid.k5 ^
  --errors_for outputs/runs.baselines/hotpotqa.qwen3-4b.search_o1.local.raw outputs/runs.baselines/hotpotqa.qwen3-4b.search_o1.local.rid outputs/runs.baselines/hotpotqa.qwen3-4b.search_o1.local.rid.nli ^
  --corpus data/corpus/hotpotqa.jsonl --out analysis/hotpotqa ^
  --compare outputs/runs.baselines/hotpotqa.qwen3-4b.search_o1.local.rid outputs/runs.baselines/hotpotqa.qwen3-4b.search_o1.local.rid.nli
```

### 6.3. Các file kết quả trong `analysis/<dataset>/`

| File | Nội dung | Dùng cho phần nào của báo cáo |
|---|---|---|
| `summary.csv` | Mỗi dòng là một cấu hình: `EM`, `F1`, `Acc` (%), `searches/q`, `gen_tok/q`, `refine_in_tok/q`, `refine_out_tok/q`, `total_tok/q`, `sec/q`, `no_answer%`, tỉ lệ thời gian từng bước `t_*%`, và với cấu hình có NLI thêm `supported_sent%`, `fully_supported_info%`, `changed_info%` | Bảng kết quả chính, chi phí (Đề xuất 3), độ trung thực (Đề xuất 2), biểu đồ theo `k` |
| `errors.csv` | Số câu sai thuộc từng nhóm lỗi E1–E5 của 3 cấu hình có tìm kiếm | Phân tích lỗi (Đề xuất 4) |
| `compare.json` | So từng câu giữa `rid` và `rid.nli`: `win` (NLI sửa đúng), `loss` (NLI làm sai), `tie`, `mcnemar_p` | Tác động của NLI (Đề xuất 2) |
| `manual_<cấu hình>.csv` | 30 câu sai lấy ngẫu nhiên, để gán nhãn tay | Mục 7 |

---

## 7. Gán nhãn tay 30 câu sai (Đề xuất 4)

Mở các file `analysis/<dataset>/manual_*.search_o1.local.rid.csv` và `manual_*.search_o1.local.rid.nli.csv` bằng Excel hoặc Google Sheets (mã hóa UTF-8).

Với mỗi dòng, đọc các cột `question`, `gold`, `pred`, `queries`, `inserted_info`, rồi điền:
- **`manual_category`:** chọn **một** nhãn trong bảng dưới.
- **`note`:** ghi ngắn lý do, nhất là khi nhãn khác cột `auto_category`.

| Nhãn | Khi nào chọn |
|---|---|
| E1 | Không có đáp án (`pred` rỗng) |
| E2 | Mô hình không tìm kiếm lần nào |
| E3 | Các truy vấn không lấy được tài liệu cần thiết (tài liệu đúng không nằm trong kết quả) |
| E4 | Tài liệu đúng đã được lấy về, nhưng `inserted_info` làm mất thông tin hoặc ghi sai so với tài liệu |
| E5 | `inserted_info` đã đủ thông tin nhưng mô hình kết luận sai |
| E6 | **Đáp án thực ra đúng** nhưng bị chấm sai do khác cách viết (ví dụ "USA" và "United States") |

Lưu lại file dưới dạng CSV và gửi cùng thư mục `analysis/`.

---

## 8. Danh sách việc cần gửi lại cho trưởng nhóm

- [ ] `ket_qua.zip` của từng phần P1, P2, P3
- [ ] Phiên bản vLLM và các biến môi trường đã dùng
- [ ] Thư mục `analysis/hotpotqa/` và `analysis/2wiki/`
- [ ] Các file `manual_*.csv` đã gán nhãn
- [ ] Ghi chú về lỗi hoặc điều bất thường (nếu có), kèm file log tương ứng trong `logs/`

---

## Phụ lục: chi tiết thiết lập (để đối chiếu với báo cáo)

| Tham số | Giá trị |
|---|---|
| Mô hình | `Qwen/Qwen3-4B` (chế độ thinking), FP16, tensor parallel trên 2×T4 |
| Dữ liệu | 200 câu dev mỗi bộ (seed 42): HotpotQA (distractor), 2WikiMultihopQA |
| Kho tài liệu | Gộp các đoạn ngữ cảnh của toàn bộ tập dev: 66.581 đoạn (HotpotQA), 54.957 đoạn (2Wiki) |
| Truy xuất | BM25 (`bm25s`, k1 = 1,5, b = 0,75), top-k = 10 (sweep: 1, 3, 5) |
| Sinh | temperature 0,7; top-p 0,8; top-k 20; repetition penalty 1,0 |
| Độ dài | Chuỗi chính 8.192 token/lượt; Reason-in-Documents 4.096; max_model_len 16.384 |
| Giới hạn | MAX_SEARCH_LIMIT = 10, MAX_TURN = 15 |
| NLI | `MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`, ngưỡng τ = 0,5, chính sách `filter` |
| Đánh giá | EM, F1, Acc; không dùng back-off; chạy 1 lần |
