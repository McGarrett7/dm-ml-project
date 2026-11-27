"""Sinh sổ tay Kaggle chạy Search-o1 / HedgeGate với mô hình thật (Qwen3-14B-AWQ trên 2 × T4) để quay video.

  python demo/tools/make_kaggle_notebook.py   ->  demo/kaggle_live/SearchO1_HedgeGate_live.ipynb
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "kaggle_live", "SearchO1_HedgeGate_live.ipynb")


def md(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src.strip("\n").splitlines(keepends=True)}


def code(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": src.strip("\n").splitlines(keepends=True)}


CELLS = [
    md("""
# Demo trực tiếp: Search-o1 và HedgeGate với mô hình thật

Sổ tay này chạy **bộ điều phối của nhóm** với **Qwen3-14B-AWQ** trên GPU T4 × 2 của Kaggle, dùng Wikipedia làm công cụ tìm kiếm.

**Trước khi chạy**
1. *Settings → Accelerator*: **GPU T4 × 2**. *Settings → Internet*: **On**.
2. *Add Input*: thêm dataset chứa mã nguồn của nhóm (tải `Code_SearchO1_HedgeGate.zip` lên *Kaggle Datasets*, Kaggle tự giải nén).
3. Chạy lần lượt từng ô. Ô cài vLLM và ô khởi động máy chủ mất khoảng 10–15 phút, nên chạy trước khi bắt đầu quay.
"""),
    code("""
# 1. Tìm mã nguồn của nhóm trong dữ liệu đầu vào và chép sang thư mục làm việc
import glob, os, shutil, subprocess, sys, json, time, re, html
found = [p for p in glob.glob('/kaggle/input/**/scripts/run_agent.py', recursive=True)
         if os.path.exists(os.path.join(os.path.dirname(p), 'hedge.py'))]
assert found, 'Chưa thấy mã nguồn: hãy Add Input dataset chứa thư mục search_01_develop'
SRC = os.path.dirname(os.path.dirname(found[0]))
CODE = '/kaggle/working/search_01_develop'
if not os.path.exists(CODE):
    shutil.copytree(SRC, CODE, ignore=shutil.ignore_patterns('results', '.git', 'outputs', 'cache'))
print('Mã nguồn:', CODE)
"""),
    code("""
# 2. Cài vLLM (cùng phiên bản đã dùng trong thí nghiệm) và kiểm tra GPU
!nvidia-smi --query-gpu=name,memory.total --format=csv
!pip install -q vllm==0.34.0 aiohttp nltk pdfplumber beautifulsoup4 lxml 2>&1 | tail -2
!python -c "import vllm, torch; print('vLLM', vllm.__version__, '| torch', torch.__version__, '| CUDA', torch.cuda.is_available())"
"""),
    code("""
# 3. Khởi động máy chủ vLLM (cùng cấu hình với các job E1–E4: TP = 2, float16, ngữ cảnh 32 768 token)
cmd = [sys.executable, '-m', 'vllm.entrypoints.openai.api_server', '--model', 'Qwen/Qwen3-14B-AWQ',
       '--served-model-name', 'm', '--tensor-parallel-size', '2', '--dtype', 'float16',
       '--max-model-len', '32768', '--gpu-memory-utilization', '0.92', '--enable-prefix-caching',
       '--max-num-seqs', '8', '--port', '8000']
server = subprocess.Popen(cmd, stdout=open('/kaggle/working/vllm_server.log', 'w'), stderr=subprocess.STDOUT)
import urllib.request
t0 = time.time()
while True:
    time.sleep(10)
    if server.poll() is not None:
        raise SystemExit('vLLM dừng bất thường, xem /kaggle/working/vllm_server.log')
    try:
        urllib.request.urlopen('http://127.0.0.1:8000/v1/models', timeout=5)
        print(f'vLLM sẵn sàng sau {(time.time() - t0) / 60:.1f} phút')
        break
    except Exception:
        print(f'  đang tải và nạp mô hình... {(time.time() - t0) / 60:.1f} phút', flush=True)
"""),
    code("""
# 4. Địa chỉ liên hệ gửi kèm User-Agent khi gọi Wikipedia (chính sách của Wikimedia). Điền email của nhóm vào đây.
os.environ['WIKI_CONTACT'] = ''   # ví dụ: 'ten-nhom@example.com'
"""),
    code("""
# 5. Hàm chạy một câu hỏi và hiển thị từng bước của chuỗi suy luận
BOQ, EOQ = '<|begin_search_query|>', '<|end_search_query|>'
BOR, EOR = '<|begin_search_result|>', '<|end_search_result|>'
HINT = 'Hmm, I am not fully certain about this. Let me verify it with a quick search.'
SPLIT = re.compile('(' + re.escape(BOQ) + '.*?' + re.escape(EOQ) + '|' + re.escape(BOR) + '.*?' + re.escape(EOR) + ')', re.S)
STYLE = {'think': ('#f4f5f9', '#6b7280', 'Suy nghĩ'), 'query': ('#eceefd', '#4f5bd5', 'Truy vấn'),
         'result': ('#e7f6f3', '#0e9f8e', 'Tri thức đã tinh lọc (Reason-in-Documents)'), 'hint': ('#fdf1e1', '#b86e05', 'HedgeGate chèn gợi ý')}

def show(rec):
    from IPython.display import HTML, display
    parts, src = [], [s.get('source') for s in rec.get('searches', [])]
    qi = 0
    for p in SPLIT.split(rec['output']):
        if not p.strip():
            continue
        if p.startswith(BOQ):
            kind, text = 'query', p[len(BOQ):-len(EOQ)].strip()
            if qi < len(src) and src[qi] == 'trigger':
                text += '   (viết sau gợi ý của HedgeGate)'
            qi += 1
        elif p.startswith(BOR):
            kind, text = 'result', p[len(BOR):-len(EOR)].strip()
        else:
            for chunk in p.replace('<think>', '').split(HINT):
                if chunk.strip():
                    parts.append(('think', chunk.strip()))
                parts.append(('hint', HINT))
            parts.pop()
            continue
        parts.append((kind, text))
    boxes = ''.join(f'<div style="background:{STYLE[k][0]};border-left:4px solid {STYLE[k][1]};padding:6px 10px;margin:6px 0;'
                    f'white-space:pre-wrap;font-size:13px"><b style="color:{STYLE[k][1]}">{STYLE[k][2]}</b><br>{html.escape(t[-1500:])}</div>'
                    for k, t in parts)
    display(HTML(boxes + f'<p><b>Số lần tìm:</b> {rec["search_count"]} · <b>HedgeGate kích hoạt:</b> {rec.get("n_trig", 0)} · '
                         f'<b>Token sinh:</b> {rec["gen_tokens"]} · <b>Thời gian:</b> {rec.get("time_sec", 0):.0f} giây</p>'))

def run(question, gold='', method='searcho1', tau=36.3636):
    work = f'/kaggle/working/demo_{int(time.time())}'
    os.makedirs(f'{work}/data/QA_Datasets', exist_ok=True)
    json.dump([{'id': 0, 'Question': question, 'answer': [gold or '(không có)']}],
              open(f'{work}/data/QA_Datasets/bamboogle.json', 'w'))
    cmd = [sys.executable, '-u', 'scripts/run_agent.py', '--method', 'searcho1', '--dataset', 'bamboogle',
           '--data_dir', f'{work}/data', '--backend', 'vllm', '--tokenizer', 'Qwen/Qwen3-14B', '--model_family', 'qwen3',
           '--search_engine', 'wikipedia', '--out_dir', f'{work}/out', '--cache_dir', f'{work}/cache',
           '--max_tokens', '8192', '--concurrency', '1', '--seed', '0']
    if method == 'hedgegate':
        cmd += ['--trigger', 'hedge', '--tau', str(tau), '--gate', 'dup']
    p = subprocess.run(cmd, cwd=CODE, env={**os.environ, 'PYTHONUTF8': '1'}, capture_output=True, text=True)
    print('\\n'.join(l for l in p.stdout.splitlines() if l.startswith('[run]')))
    if p.returncode:
        print(p.stdout[-3000:])
        return
    rec = json.loads(open(f'{work}/out/records.jsonl').readline())
    show(rec)
    m = re.findall(r'\\\\boxed\\{([^{}]*)\\}', rec['output'])
    print('Đáp án của mô hình:', m[-1] if m else '(không có)', '| Đáp án đúng:', gold or '(không có)')
"""),
    md("""
## Demo 1 · Search-o1 trên một câu Bamboogle (câu 41 của tập kiểm tra)
"""),
    code("""
run('What is the political party of the American president who entered into the Paris agreement?', 'Democratic Party')
"""),
    md("""
## Demo 2 · HedgeGate trên cùng câu hỏi

Ngưỡng τ = 36.36 được hiệu chỉnh trên GPQA. Với câu hỏi tra cứu như Bamboogle, mô hình thường tự tìm trước khi do dự nhiều,
nên HedgeGate có thể không kích hoạt. Có thể hạ τ (ví dụ 15) để quan sát cơ chế chèn gợi ý; khi đó cần nói rõ đây là minh họa.
"""),
    code("""
run('What is the political party of the American president who entered into the Paris agreement?', 'Democratic Party',
    method='hedgegate', tau=15)
"""),
    md("""
## Demo 3 · Câu hỏi tự chọn
"""),
    code("""
run('Who was president of the United States in the year that Citibank was founded?', 'James Madison')
"""),
]

nb = {"cells": CELLS, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("đã ghi", OUT)
