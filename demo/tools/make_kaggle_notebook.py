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

**Trước khi chạy (trên Kaggle)**
1. *Settings → Accelerator*: **GPU T4 × 2**. *Settings → Internet*: **On** (tài khoản cần xác minh số điện thoại).
2. *Add Input*: thêm dataset chứa mã nguồn của nhóm. Tải `Code_SearchO1_HedgeGate.zip` lên *Kaggle Datasets*; Kaggle giải nén hay giữ nguyên tệp `.zip` đều được, ô 1 tự xử lý.
3. Chạy lần lượt từng ô. Ô cài vLLM và ô khởi động máy chủ mất khoảng 10–15 phút, nên chạy trước khi bắt đầu quay.

**Chạy trên máy cá nhân (VS Code):** chọn kernel của môi trường `dmml-searcho1`. Ô 1 tự tìm mã nguồn trong kho của đề tài; ô 2, 3 bỏ qua phần vLLM vì máy không có GPU NVIDIA; các ô Demo chạy bộ điều phối thật với **mô hình giả lập** (tìm Wikipedia, tinh lọc, chèn kết quả, gợi ý HedgeGate đều chạy thật, nhưng đáp án của mô hình giả lập không có ý nghĩa). Dùng cách này để tập trước; muốn có Qwen3-14B thật thì chạy trên Kaggle.
"""),
    code("""
# 1. Tìm mã nguồn của nhóm và chuẩn bị thư mục làm việc.
#    Thứ tự tìm: biến SEARCHO1_CODE -> dataset đã giải nén trong /kaggle/input -> tệp .zip trong /kaggle/input
#    (tự giải nén, bỏ results/ và .git/) -> kho mã trên máy (khi mở sổ tay bằng VS Code trong thư mục demo/kaggle_live).
import glob, os, shutil, subprocess, sys, json, time, re, html, zipfile
ON_KAGGLE = os.path.isdir('/kaggle/working')
INPUT = os.environ.get('KAGGLE_INPUT', '/kaggle/input')
WORK = '/kaggle/working' if ON_KAGGLE else os.path.abspath('kaggle_work')
SKIP = ('results/', '.git/', '/outputs/', '/cache/', '__pycache__')

def has_code(d):
    return all(os.path.isfile(os.path.join(d, 'scripts', f)) for f in ('run_agent.py', 'hedge.py'))

def find_code():
    env = os.environ.get('SEARCHO1_CODE', '')
    if env and has_code(env):
        return env, 'biến môi trường SEARCHO1_CODE'
    if os.path.isdir(INPUT):
        for p in sorted(glob.glob(os.path.join(INPUT, '**', 'scripts', 'run_agent.py'), recursive=True)):
            d = os.path.dirname(os.path.dirname(p))
            if has_code(d):
                return d, 'dataset trong ' + INPUT
        for z in sorted(glob.glob(os.path.join(INPUT, '**', '*.zip'), recursive=True)):
            with zipfile.ZipFile(z) as zf:
                hit = [n for n in zf.namelist() if n.endswith('scripts/run_agent.py')]
                if not hit:
                    continue
                root = hit[0][:-len('scripts/run_agent.py')]
                dest = os.path.join(WORK, '_src')
                zf.extractall(dest, [n for n in zf.namelist()
                                     if n.startswith(root) and not any(s in n[len(root):] for s in SKIP)])
            d = os.path.join(dest, root)
            if has_code(d):
                return d, 'giải nén ' + os.path.basename(z)
    for cand in ('../../Code/search_01_develop', '../Code/search_01_develop', 'Code/search_01_develop', 'search_01_develop'):
        if has_code(cand):
            return os.path.abspath(cand), 'kho mã trên máy'
    return None, None

SRC, HOW = find_code()
if SRC is None:
    print('Chưa thấy mã nguồn. Nội dung của', INPUT, '(3 cấp đầu):' if os.path.isdir(INPUT) else '(thư mục không tồn tại)')
    if os.path.isdir(INPUT):
        for r, dirs, files in os.walk(INPUT):
            if r[len(INPUT):].count(os.sep) >= 3:
                dirs[:] = []
            print('  ', r, '|', ', '.join(sorted(files)[:6]))
    raise RuntimeError('Hãy Add Input dataset chứa Code_SearchO1_HedgeGate.zip (đã giải nén hay còn dạng .zip đều được), '
                       'rồi chạy lại ô này.')
if ON_KAGGLE and not SRC.startswith(WORK):
    CODE = os.path.join(WORK, 'search_01_develop')   # /kaggle/input chỉ đọc, nên chép sang thư mục làm việc
    if not os.path.exists(CODE):
        shutil.copytree(SRC, CODE, ignore=shutil.ignore_patterns('results', '.git', 'outputs', 'cache', '__pycache__'))
else:
    CODE = SRC
print('Mã nguồn:', CODE, '| tìm thấy qua:', HOW)
# Trên Kaggle: mô hình thật (Qwen3-14B-AWQ qua máy chủ vLLM). Ngoài Kaggle: không có GPU NVIDIA nên dùng mô hình giả lập
# của bộ điều phối; tìm kiếm Wikipedia, tinh lọc, chèn kết quả, gợi ý HedgeGate, chấm điểm vẫn chạy thật.
BACKEND = 'vllm' if ON_KAGGLE else 'mock'
if not ON_KAGGLE:
    print('Đang chạy ngoài Kaggle: ô 2, 3 sẽ bỏ qua phần vLLM; các ô Demo dùng MÔ HÌNH GIẢ LẬP (đáp án không có ý nghĩa).',
          'Muốn chạy Qwen3-14B thật, mở sổ tay này trên Kaggle với GPU T4 × 2.')
"""),
    code("""
# 2. Trên Kaggle: cài vLLM (cùng phiên bản đã dùng trong thí nghiệm) và kiểm tra GPU.
#    Ngoài Kaggle: chỉ kiểm tra các thư viện mà bộ điều phối cần.
import importlib.util
if ON_KAGGLE:
    ip = get_ipython()
    ip.system('nvidia-smi --query-gpu=name,memory.total --format=csv')
    ip.system('pip install -q vllm==0.34.0 aiohttp nltk pdfplumber beautifulsoup4 lxml 2>&1 | tail -2')
    if importlib.util.find_spec('vllm') is None:          # dự phòng như kế hoạch chạy thí nghiệm: bản mới nhất
        ip.system('pip install -q vllm 2>&1 | tail -2')
    ip.system('python -c "import vllm, torch; print(\\'vLLM\\', vllm.__version__, \\'| CUDA\\', torch.cuda.is_available())"')
else:
    need = ['transformers', 'requests', 'bs4', 'nltk', 'pdfplumber', 'tqdm', 'numpy']
    miss = [m for m in need if importlib.util.find_spec(m) is None]
    print('Ngoài Kaggle: bỏ qua cài vLLM (cần GPU NVIDIA).')
    if miss:
        print('Thiếu thư viện:', ', '.join(miss), '→ trong VS Code, chọn kernel của môi trường dmml-searcho1',
              '(hoặc pip install -r Code/search_01_develop/requirements.txt).')
    else:
        print('Đủ thư viện cho bộ điều phối. Python:', sys.executable)
"""),
    code("""
# 3. Trên Kaggle: khởi động máy chủ vLLM (cùng cấu hình với các job E1–E4: TP = 2, float16, ngữ cảnh 32 768 token).
if not ON_KAGGLE:
    print('Ngoài Kaggle: bỏ qua máy chủ vLLM. Các ô Demo chạy bộ điều phối thật với mô hình giả lập.')
else:
    import urllib.request
    cmd = [sys.executable, '-m', 'vllm.entrypoints.openai.api_server', '--model', 'Qwen/Qwen3-14B-AWQ',
           '--served-model-name', 'm', '--tensor-parallel-size', '2', '--dtype', 'float16',
           '--max-model-len', '32768', '--gpu-memory-utilization', '0.92', '--enable-prefix-caching',
           '--max-num-seqs', '8', '--port', '8000']
    server = subprocess.Popen(cmd, stdout=open(f'{WORK}/vllm_server.log', 'w'), stderr=subprocess.STDOUT)
    t0 = time.time()
    while True:
        time.sleep(10)
        if server.poll() is not None:
            raise SystemExit(f'vLLM dừng bất thường, xem {WORK}/vllm_server.log')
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
    answers = list(gold) if isinstance(gold, (list, tuple)) else [gold or '(không có)']
    work = f'{WORK}/demo_{int(time.time())}'
    os.makedirs(f'{work}/data/QA_Datasets', exist_ok=True)
    json.dump([{'id': 0, 'Question': question, 'answer': answers}],
              open(f'{work}/data/QA_Datasets/bamboogle.json', 'w', encoding='utf-8'), ensure_ascii=False)
    tok = 'Qwen/Qwen3-14B' if BACKEND == 'vllm' else 'Qwen/Qwen3-8B'
    cmd = [sys.executable, '-u', 'scripts/run_agent.py', '--method', 'searcho1', '--dataset', 'bamboogle',
           '--data_dir', f'{work}/data', '--backend', BACKEND, '--tokenizer', tok, '--model_family', 'qwen3',
           '--search_engine', 'wikipedia', '--out_dir', f'{work}/out', '--cache_dir', f'{work}/cache',
           '--max_tokens', '8192', '--concurrency', '1', '--seed', '0']
    if method == 'hedgegate':
        if BACKEND == 'mock':   # mô hình giả lập viết sẵn đoạn đầy từ do dự: hạ ngưỡng, bỏ thời gian chờ để thấy cơ chế
            tau = 5
            cmd += ['--cooldown', '0']
        cmd += ['--trigger', 'hedge', '--tau', str(tau), '--gate', 'dup']
    if BACKEND == 'mock':
        print('(Mô hình giả lập: tìm Wikipedia, tinh lọc, chèn kết quả chạy thật; văn bản của mô hình theo kịch bản cố định.)')
    p = subprocess.run(cmd, cwd=CODE, env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8'},
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    print('\\n'.join(l for l in p.stdout.splitlines() if l.startswith('[run]')))
    if p.returncode:
        print((p.stdout + p.stderr)[-3000:])
        return
    rec = json.loads(open(f'{work}/out/records.jsonl', encoding='utf-8').readline())
    show(rec)
    m = re.findall(r'\\\\boxed\\{([^{}]*)\\}', rec['output'])
    print('Đáp án của mô hình:', m[-1] if m else '(không có)', '| Đáp án đúng:', ' / '.join(answers))
"""),
    code("""
# 6. Bốc ngẫu nhiên một câu kiểm tra: chọn đều trong 27 câu đầu tập kiểm tra của bốn bộ hỏi đáp
#    (đúng 108 câu đã chấm ở E1). Không đặt seed, nên mỗi lần chạy ô này cho một câu khác.
import random
def draw_test_question():
    pool = []
    for ds in ['bamboogle', 'hotpotqa', '2wiki', 'musique']:
        data = json.load(open(f'{CODE}/data/QA_Datasets/{ds}.json', encoding='utf-8'))
        split = set(str(x) for x in json.load(open(f'{CODE}/data/splits/{ds}_test.json', encoding='utf-8')))
        items = {str(it.get('id', i)): it for i, it in enumerate(data)}
        first = [q for q in items if q in split][:27]
        pool += [(ds, k + 1, items[q]) for k, q in enumerate(first)]
    ds, pos, it = random.SystemRandom().choice(pool)
    print(f'Bốc ngẫu nhiên: câu {pos}/27 của {ds}, tập kiểm tra (mã {it.get("id")}), chọn đều trong {len(pool)} câu')
    print('Câu hỏi:', it['Question'])
    print('Đáp án đúng:', ' / '.join(it['answer']))
    return it['Question'], it['answer']
"""),
    md("""
## Demo 1 · Search-o1 trên một câu kiểm tra bốc ngẫu nhiên
"""),
    code("""
Q, G = draw_test_question()
"""),
    code("""
run(Q, G)
"""),
    md("""
## Demo 2 · HedgeGate trên cùng câu hỏi

Ngưỡng τ = 36.36 được hiệu chỉnh trên GPQA. Với câu hỏi tra cứu, mô hình thường tự tìm trước khi do dự nhiều,
nên HedgeGate có thể không kích hoạt. Có thể hạ τ (ví dụ 15) để quan sát cơ chế chèn gợi ý; khi đó cần nói rõ đây là minh họa.
"""),
    code("""
run(Q, G, method='hedgegate')
"""),
    md("""
## Demo 3 · Câu hỏi tự nhập
"""),
    code("""
run('Who was president of the United States in the year that Citibank was founded?', 'James Madison')
"""),
]

for _i, _c in enumerate(CELLS):          # nbformat 4.5 yêu cầu mỗi ô có id
    _c["id"] = f"cell-{_i}"
nb = {"cells": CELLS, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("đã ghi", OUT)
