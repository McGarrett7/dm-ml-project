"""Đường dẫn dùng chung. Mã nguồn của nhóm mặc định nằm ở ../Code/search_01_develop (đổi bằng biến SEARCHO1_CODE)."""
import os
import sys

DEMO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = os.environ.get("SEARCHO1_CODE", os.path.join(os.path.dirname(DEMO), "Code", "search_01_develop"))
SCRIPTS = os.path.join(CODE, "scripts")
DATA = os.path.join(DEMO, "data")
STATIC = os.path.join(DEMO, "static")
RUNS = os.path.join(DEMO, "runs")
KEYS_FILE = os.path.join(os.path.expanduser("~"), ".searcho1", "keys.json")

if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)


def code_available() -> bool:
    return os.path.exists(os.path.join(SCRIPTS, "run_agent.py")) and os.path.exists(os.path.join(SCRIPTS, "hedge.py"))
