#!/usr/bin/env bash
# Chạy toàn bộ phân tích và sinh số liệu cho báo cáo từ các job đã tải về (chạy lại được bất cứ lúc nào).
#   bash analysis/finalize.sh
set -u
cd "$(dirname "$0")/.."
# Trình thông dịch Python: biến PY nếu có, nếu không thì python / python3 / môi trường conda dmml-searcho1.
if [ -z "${PY:-}" ]; then
  for c in python python3 "$HOME/anaconda3/envs/dmml-searcho1/python.exe" "$HOME/anaconda3/envs/dmml-searcho1/bin/python"; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c "import pandas, sklearn" >/dev/null 2>&1; then PY="$c"; break; fi
  done
fi
[ -n "${PY:-}" ] || { echo "Không tìm thấy Python có pandas + scikit-learn; đặt biến PY=..."; exit 1; }
export PYTHONUTF8=1
OUT=analysis/out
# Có thư mục báo cáo (report/) cạnh code/ thì ghi bảng, hình thẳng vào đó; nếu không thì ghi vào analysis/out/.
REPORT=../report
if [ -d "$REPORT" ]; then TEX=$REPORT/So_lieu; FIG=$REPORT/Hinhve; else TEX=$OUT/So_lieu; FIG=$OUT/Hinhve; fi
mkdir -p "$TEX" "$FIG"
# E1: job sau ưu tiên hơn -> run searcho1 đã sửa lỗi (e1v2-gpqa-so1) thay run có lỗi của e1-gpqa-test
E1="e1v2-dev-so1 e1v2-dev-base e1v2-2wiki40 e1v2-gpqa-so1 e3s-gpqa-base e1s-qa-bamboogle e1s-qa-musique e1s-qa-hotpotqa"
have() { [ -d "results/$1/outputs" ]; }
JOBS=""; for j in $E1; do have "$j" && JOBS="$JOBS $j"; done
echo "== E1 jobs có kết quả:$JOBS"

"$PY" analysis/analyze.py table --jobs $JOBS --out $OUT | tail -25
"$PY" analysis/analyze.py fig1 --jobs $JOBS --out $OUT | tail -12
DEV=""; for j in e1v2-dev-so1 e1v2-dev-base; do have "$j" && DEV="$DEV $j"; done
"$PY" analysis/analyze.py signal --jobs $DEV --out $OUT | grep -E "^H1_dev|redirect" | head -20
have e3s-gpqa-base && "$PY" analysis/analyze.py e3 --jobs e3s-gpqa-base --direct_jobs e1v2-dev-base --out $OUT | tail -15
E4=""; for j in e1v2-gpqa-so1 e4s-gpqa-hedge e4s-gpqa-random; do have "$j" && E4="$E4 $j"; done
"$PY" analysis/analyze.py compare --jobs $E4 --out $OUT | tail -15

"$PY" analysis/make_tex.py --jobs $JOBS --tex_dir $TEX --fig_dir $FIG --summary $OUT/ch4_summary.json --first gpqa=50 qa=27
DACC=$("$PY" -c "import json;r=json.load(open('$OUT/ch4_summary.json',encoding='utf-8'))['runs'].get('gpqa.test.direct');print(r['acc_or_em'] if r else '')" 2>/dev/null)
if [ -n "$DACC" ]; then
  "$PY" analysis/make_tex_ch5.py --out_dir $OUT --tex_dir $TEX --direct_acc "$DACC"
else
  "$PY" analysis/make_tex_ch5.py --out_dir $OUT --tex_dir $TEX
fi
# Biên dịch lại báo cáo nếu có: TEXBUILD (script riêng của nhóm, TinyTeX) hoặc latexmk; không có thì bỏ qua.
TEXBUILD="${TEXBUILD:-$HOME/dmml_build/tools/texbuild.sh}"
if [ -d "$REPORT" ]; then
  if [ -f "$TEXBUILD" ]; then
    bash "$TEXBUILD" "$(cd "$REPORT" && pwd)" DoAn.tex | tail -3
  elif command -v latexmk >/dev/null 2>&1; then
    (cd "$REPORT" && latexmk -pdf -interaction=nonstopmode DoAn.tex >/dev/null && echo "đã biên dịch $REPORT/DoAn.pdf")
  else
    echo "Không có TEXBUILD hay latexmk: bỏ qua bước biên dịch báo cáo."
  fi
fi
