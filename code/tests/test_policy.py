"""Kiểm thử chính sách kích hoạt (scripts/hedge.py: TriggerPolicy) — không cần GPU, không gọi mạng.

  python tests/test_policy.py

Phủ các lỗi đã sửa: đối chứng chu kỳ đếm ranh giới đủ điều kiện kể từ lần kích hoạt / tìm kiếm gần nhất (#12),
TrigReason cần cửa sổ đủ W đoạn (#31), cổng LR luôn dùng --tau và đọc gói định dạng B, thiếu đặc trưng thì báo lỗi
(#32); cộng với rà soát fires()/score() cho mọi loại và kiểm tra paragraph_features()/FEATURE_ORDER không đổi.
"""
import asyncio
import math
import os
import re
import sys
import tempfile
import warnings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import hedge as H  # noqa: E402
import run_agent as RA  # noqa: E402

BOQ, EOQ = RA.BOQ, RA.EOQ
NS = H.NO_SEARCH_TSS
FAILS = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def raises(fn, exc):
    try:
        fn()
    except exc:
        return True
    except Exception as e:  # sai loại lỗi
        print(f"         (lỗi khác loại: {e!r})")
        return False
    return False


def pol(**kw):
    return H.TriggerPolicy(H.TriggerConfig(**kw))


def row(i, **kw):
    """Dict đặc trưng tối giản như một dòng của rec["paragraphs"]."""
    r = {"i": i, "answered": False, "tok_since_search": NS, "searches_before": 0, "fired": False,
         "followed_by_query": False, "win_hedge_all": 0.0, "h_epi": 0.0}
    r.update(kw)
    return r


OK_STATE = {"search_count": 0, "max_search": 5, "n_trig": 0, "tok_since_search": 10 ** 6, "answered": False}


# =========================================================================== #12 interval
def test_interval_counter():
    print("[1] interval: kích hoạt khi đủ k ranh giới đủ điều kiện kể từ lần kích hoạt / tìm kiếm gần nhất")
    p = pol(kind="interval", interval_k=3, cooldown=0)
    rng = p.rng_for("q")
    rows = [row(i, tok_since_search=NS) for i in range(9)]
    sc = []
    for r in rows:
        s = p.score(r, r["i"], rng)
        r["score"] = s
        if p.fires(s, OK_STATE):
            r["fired"] = True          # run_agent ghi cờ này lên chính dict đã chấm
        sc.append(s)
    fired = [r["i"] for r in rows if r["fired"]]
    check(fired == [2, 5, 8], f"kích hoạt tại ranh giới thứ 3, 6, 9 (chỉ số {fired}), không phải bội số 3 của chỉ số toàn cục")
    check(sc[:3] == [0.0, 0.0, 1.0] and sc[3:5] == [0.0, 0.0], f"bộ đếm về 0 sau mỗi lần kích hoạt: {sc}")

    print("    k-th ranh giới bị chặn (cooldown): điểm giữ 1, kích hoạt ở ranh giới hợp lệ kế tiếp (không đợi 2k)")
    p = pol(kind="interval", interval_k=4, cooldown=600)
    rng = p.rng_for("q")
    fired_at = None
    for i in range(1, 12):     # sau một lần tìm: đoạn 120 token -> tss = 120, 240, ...
        r = row(i, tok_since_search=120 * i, searches_before=1)
        s = p.score(r, i, rng)
        st = dict(OK_STATE, tok_since_search=r["tok_since_search"], search_count=1)
        if p.fires(s, st):
            fired_at = i
            break
    old_rule = next(i for i in range(1, 100) if i % 4 == 0 and 120 * i >= 600)
    check(fired_at == 5, f"kích hoạt ở đoạn 5 (tss 600, đếm 5 >= 4); quy tắc cũ (bội số k) đợi tới đoạn {old_rule}: {fired_at}")

    print("    đoạn đã trả lời (</think>/\\boxed{) không được đếm")
    p = pol(kind="interval", interval_k=3)
    rng = p.rng_for("q")
    sc = [p.score(row(i, answered=(i >= 2)), i, rng) for i in range(6)]
    check(sc == [0.0] * 6, f"chỉ 2 ranh giới đủ điều kiện -> không bao giờ đạt k=3: {sc}")


def test_interval_event_signals():
    print("[2] interval: mỗi dấu hiệu kích hoạt / tìm kiếm giữa hai lần chấm đều đặt lại bộ đếm")

    def run_case(mod2):
        p = pol(kind="interval", interval_k=2)
        rng = p.rng_for("q")
        r0 = row(0, tok_since_search=100, searches_before=1)
        r1 = row(1, tok_since_search=200, searches_before=1)
        s0, s1 = p.score(r0, 0, rng), p.score(r1, 1, rng)
        r2 = row(2, tok_since_search=300, searches_before=1)
        mod2(r1, r2)
        return s0, s1, p.score(r2, r2["i"], rng)

    base = run_case(lambda r1, r2: None)
    check(base == (0.0, 1.0, 1.0), f"không có sự kiện: bộ đếm tiếp tục ({base})")
    cases = {
        "đoạn trước có cờ fired (kích hoạt, kể cả truy vấn ép thất bại)": lambda r1, r2: r1.update(fired=True),
        "đoạn trước có cờ followed_by_query (truy vấn tự phát ngay sau nó)": lambda r1, r2: r1.update(followed_by_query=True),
        "chỉ số nhảy cóc (đoạn không được chấm trước một lần tìm)": lambda r1, r2: r2.update(i=4),
        "số lần tìm thật tăng": lambda r1, r2: r2.update(searches_before=2),
        "tok_since_search giảm (tìm kiếm bị chặn trùng / vượt giới hạn)": lambda r1, r2: r2.update(tok_since_search=50),
    }
    for name, mod in cases.items():
        res = run_case(mod)
        check(res[2] == 0.0, f"{name}: điểm sau sự kiện = 0 ({res})")


# =========================================================================== #31 TrigReason
def test_trigreason_full_window():
    print("[3] TrigReason: chỉ kích hoạt khi cửa sổ đủ W đoạn mới, mọi đoạn đều có từ do dự nhận thức")
    par = H.Paragraph(text="Perhaps the answer is B.", tokens_before=8, tok_since_search=NS)
    feats = H.paragraph_features([par], par, 20480)
    p = pol(kind="trigreason", window=2, cooldown=600)
    rng = p.rng_for("q")
    s = p.score(dict(feats, i=0, answered=False), 0, rng)
    check(feats["win_hedge_all"] == 1.0, "kịch bản của bản rà soát: cửa sổ 1 đoạn có win_hedge_all = 1.0")
    check(s == 0.0 and not p.fires(s, OK_STATE), f"cửa sổ 1 đoạn: điểm 0, không kích hoạt (điểm {s})")

    p = pol(kind="trigreason", window=2)
    rng = p.rng_for("q")
    r0, r1 = row(0, win_hedge_all=1.0), row(1, win_hedge_all=1.0)
    check([p.score(r0, 0, rng), p.score(r1, 1, rng)] == [0.0, 1.0], "đoạn 0 (1 đoạn) = 0; đoạn 1 (đủ 2 đoạn) = 1")
    r2 = row(2, win_hedge_all=1.0, tok_since_search=40, searches_before=1)
    r1["followed_by_query"] = True       # tìm kiếm tự phát sau đoạn 1 -> run_agent làm rỗng cửa sổ
    r3 = row(3, win_hedge_all=1.0, tok_since_search=90, searches_before=1)
    check([p.score(r2, 2, rng), p.score(r3, 3, rng)] == [0.0, 1.0], "sau tìm kiếm: cần lại đủ 2 đoạn mới")
    r3["fired"] = True
    r4 = row(4, win_hedge_all=1.0, tok_since_search=200, searches_before=1)
    r5 = row(5, win_hedge_all=1.0, tok_since_search=300, searches_before=1)
    check([p.score(r4, 4, rng), p.score(r5, 5, rng)] == [0.0, 1.0], "sau kích hoạt: cần lại đủ 2 đoạn mới")
    r6 = row(6, win_hedge_all=0.0, tok_since_search=400, searches_before=1)
    check(p.score(r6, 6, rng) == 0.0, "cửa sổ đủ nhưng có đoạn không do dự: 0")

    p = pol(kind="trigreason", window=2)
    rng = p.rng_for("q")
    check(p.score(row(5, win_hedge_all=1.0, tok_since_search=60, searches_before=1), 5, rng) == 0.0,
          "ranh giới được chấm đầu tiên sau một lần tìm (khối trước dừng ở truy vấn): cửa sổ 1 đoạn -> 0")
    p = pol(kind="trigreason", window=2)
    rng = p.rng_for("q")
    check(p.score(row(3, win_hedge_all=1.0), 3, rng) == 1.0,
          "ranh giới đầu tiên chưa có lần tìm nào, chỉ số 3: cửa sổ giữ đoạn 2..3 -> đủ")
    p = pol(kind="trigreason", window=1)
    rng = p.rng_for("q")
    check(p.score(row(0, win_hedge_all=1.0), 0, rng) == 1.0, "W = 1: một đoạn đã là cửa sổ đủ")
    p = pol(kind="trigreason", window=3)
    rng = p.rng_for("q")
    sc = [p.score(row(i, win_hedge_all=1.0), i, rng) for i in range(4)]
    check(sc == [0.0, 0.0, 1.0, 1.0], f"W = 3: cần 3 đoạn ({sc})")


def test_idempotent_and_deterministic():
    print("[4] trạng thái theo câu hỏi: gọi lại không đếm hai lần, tất định theo (seed, mã câu), không lẫn giữa các câu")
    p = pol(kind="interval", interval_k=2)
    rng = p.rng_for("q")
    r0 = row(0)
    a, b = p.score(r0, 0, rng), p.score(r0, 0, rng)
    c = p.score(row(1), 1, rng)
    check((a, b, c) == (0.0, 0.0, 1.0), f"chấm lại cùng ranh giới không làm tăng bộ đếm ({a}, {b}, {c})")

    def seq(pp, q):
        r = pp.rng_for(q)
        return [pp.score(row(i), i, r) for i in range(60)]

    p, p2 = pol(kind="random", random_p=0.3, seed=7), pol(kind="random", random_p=0.3, seed=8)
    check(seq(p, "q1") == seq(p, "q1"), "random: cùng seed và mã câu -> cùng chuỗi điểm")
    check(seq(p, "q1") != seq(p, "q2"), "random: mã câu khác -> chuỗi khác")
    check(seq(p2, "q1") != seq(p, "q1"), "random: seed khác -> chuỗi khác")

    p = pol(kind="interval", interval_k=3)
    ra, rb = p.rng_for("a"), p.rng_for("b")
    out = []
    for i in range(3):   # hai câu chạy xen kẽ (asyncio): mỗi câu đếm riêng
        out.append((p.score(row(i), i, ra), p.score(row(10 + i, tok_since_search=5 + i, searches_before=1), 10 + i, rb)))
    check(out == [(0.0, 0.0), (0.0, 0.0), (1.0, 1.0)], f"hai câu xen kẽ không ảnh hưởng nhau: {out}")
    check(raises(lambda: pol(kind="interval").score(row(0), 0, None), ValueError), "thiếu rng -> báo lỗi")


# =========================================================================== rà soát fires()/score()
def test_fires_audit():
    print("[5] fires(): điều kiện (i)-(v) cho mọi loại, ngưỡng đúng loại")
    p = pol(kind="hedge", tau=8.0, cooldown=600, max_triggers=3)
    check(p.fires(8.0, OK_STATE) and not p.fires(7.99, OK_STATE), "hedge: điểm >= tau mới kích hoạt")
    blocks = {"đã trả lời": {"answered": True}, "hết lượt tìm": {"search_count": 5},
              "đủ max_triggers": {"n_trig": 3}, "chưa qua cooldown": {"tok_since_search": 599}}
    for name, upd in blocks.items():
        check(not p.fires(100.0, dict(OK_STATE, **upd)), f"chặn khi {name}")
    check(p.fires(100.0, dict(OK_STATE, tok_since_search=600)), "đúng 600 token sau lần tìm: được kích hoạt")
    check(raises(lambda: p.fires(100.0, {"search_count": 0}), KeyError), "thiếu khóa trạng thái -> báo lỗi")
    for kind in H.RULE_KINDS:
        q = pol(kind=kind, tau=1e9)
        check(q.fires(1.0, OK_STATE) and not q.fires(0.0, OK_STATE), f"{kind}: ngưỡng 0.5, bỏ qua tau")
    check(not pol(kind="none").fires(1e9, OK_STATE), "none: không bao giờ kích hoạt")
    f = row(0, h_epi=12.5, hvr=3.0, mean_ent=0.7, para_start=1.0)
    for kind, key in [("hedge", "h_epi"), ("hvr", "hvr"), ("entropy", "mean_ent"), ("start", "para_start")]:
        q = pol(kind=kind)
        check(q.score(f, 0, q.rng_for("q")) == f[key], f"{kind}: điểm = {key}")
    check(raises(lambda: pol(kind="hedgee"), ValueError), "loại kích hoạt lạ -> báo lỗi")
    check(raises(lambda: pol(kind="interval", interval_k=0), ValueError), "interval_k < 1 -> báo lỗi")
    check(raises(lambda: pol(kind="random", random_p=1.5), ValueError), "random_p ngoài [0, 1] -> báo lỗi")
    check(raises(lambda: pol(kind="hedge", tau=None), ValueError), "loại dùng ngưỡng mà tau = None -> báo lỗi")
    check(pol(kind="none").rng_for("x").random() == __import__("random").Random("2026-x").random(),
          "rng_for giữ nguyên cách gieo seed '<seed>-<qid>'")


# =========================================================================== #32 LR
def _fit(cols, df=False, seed=0):
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    rs = np.random.RandomState(seed)
    X = rs.normal(size=(400, len(cols))) * [10.0, 1.0, 0.3][: len(cols)] + [10.0, 1.0, 0.5][: len(cols)]
    y = (X[:, 0] + 3 * X[:, 1] + rs.normal(scale=3.0, size=400) > 13).astype(int)
    m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
    if df:
        import pandas as pd
        m.fit(pd.DataFrame(X, columns=cols), y)
    else:
        m.fit(X, y)
    return m


def _bundle(path, model, feats, **extra):
    import joblib
    b = {"model": model, "features": feats, "tau": 0.9, "C": 1.0, "cv_auroc": 0.8, "group": "gpqa"}
    b.update(extra)
    joblib.dump(b, path)
    return path


def test_lr_gate():
    print("[6] lr: ngưỡng luôn là --tau, đọc gói định dạng B, dùng đúng thứ tự đặc trưng, thiếu đặc trưng thì báo lỗi")
    import numpy as np
    cols = ["h_epi", "hvr", "rel_pos"]
    with tempfile.TemporaryDirectory() as d:
        m = _fit(cols)
        path = _bundle(os.path.join(d, "gate_lr_gpqa.joblib"), m, cols)
        p = pol(kind="lr", tau=0.3, lr_model_path=path)
        check(p.cfg.tau == 0.3 and p.lr_meta["tau"] == 0.9, f"tau trong gói (0.9) không ghi đè --tau (0.3): {p.cfg.tau}")
        check(p.feature_order == cols and p.lr_meta["group"] == "gpqa", "đọc features / group từ gói")
        grid = [row(0, h_epi=h, hvr=1.0, rel_pos=0.4) for h in np.linspace(-20, 40, 241)]
        probs = [p.score(r, 0, None) for r in grid]
        r = grid[int(np.argmin([abs(x - 0.5) for x in probs]))]
        s = p.score(r, 0, None)
        ref = float(m.predict_proba(np.array([[r["h_epi"], r["hvr"], r["rel_pos"]]]))[0, 1])
        swapped = float(m.predict_proba(np.array([[r["hvr"], r["h_epi"], r["rel_pos"]]]))[0, 1])
        check(abs(s - ref) < 1e-12 and abs(s - swapped) > 1e-3, f"điểm = predict_proba theo thứ tự của gói ({s:.4f})")
        lo, hi = pol(kind="lr", tau=max(0.01, s - 0.1), lr_model_path=path), pol(kind="lr", tau=min(0.99, s + 0.1), lr_model_path=path)
        check(lo.fires(lo.score(r, 0, None), OK_STATE) and not hi.fires(hi.score(r, 0, None), OK_STATE),
              "quét tau (A4): hai giá trị --tau cho hai quyết định khác nhau")
        bad = dict(r)
        del bad["hvr"]
        check(raises(lambda: p.score(bad, 0, None), KeyError), "đoạn thiếu đặc trưng -> KeyError (không điền 0)")
        check(raises(lambda: pol(kind="lr", lr_model_path=path), ValueError), "--tau mặc định 8.0 với lr -> báo lỗi khi khởi động")
        check(raises(lambda: pol(kind="lr", tau=0.0, lr_model_path=path), ValueError), "tau = 0 với lr -> báo lỗi")
        check(raises(lambda: pol(kind="lr", tau=0.5), ValueError), "thiếu --lr_model -> báo lỗi")
        p_unk = _bundle(os.path.join(d, "unk.joblib"), m, ["h_epi", "hvr", "bogus"])
        check(raises(lambda: pol(kind="lr", tau=0.5, lr_model_path=p_unk), ValueError), "tên đặc trưng lạ trong gói -> báo lỗi")
        import joblib
        joblib.dump({"model": m, "tau": 0.5}, os.path.join(d, "nofeat.joblib"))
        check(raises(lambda: pol(kind="lr", tau=0.5, lr_model_path=os.path.join(d, "nofeat.joblib")), ValueError),
              "gói thiếu 'features' -> báo lỗi")
        joblib.dump(m, os.path.join(d, "bare.joblib"))
        check(raises(lambda: pol(kind="lr", tau=0.5, lr_model_path=os.path.join(d, "bare.joblib")), ValueError),
              "gói không phải dict -> báo lỗi")
        p_n = _bundle(os.path.join(d, "n.joblib"), m, ["h_epi", "hvr"])
        check(raises(lambda: pol(kind="lr", tau=0.5, lr_model_path=p_n), ValueError), "số đặc trưng lệch với mô hình -> báo lỗi")

        mdf = _fit(cols, df=True)
        p_df = _bundle(os.path.join(d, "df.joblib"), mdf, cols)
        q = pol(kind="lr", tau=0.5, lr_model_path=p_df)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            try:
                s_df = q.score(r, 0, None)
                ok_w = True
            except Exception as e:
                ok_w, s_df = False, None
                print(f"         ({e!r})")
        import pandas as pd
        ref_df = float(mdf.predict_proba(pd.DataFrame([[r[c] for c in cols]], columns=cols))[0, 1])
        check(ok_w and s_df is not None and abs(s_df - ref_df) < 1e-12, "mô hình học trên DataFrame: chấm đúng, không cảnh báo")
        p_ord = _bundle(os.path.join(d, "ord.joblib"), mdf, ["hvr", "h_epi", "rel_pos"])
        check(raises(lambda: pol(kind="lr", tau=0.5, lr_model_path=p_ord), ValueError),
              "thứ tự 'features' khác thứ tự cột lúc huấn luyện -> báo lỗi")


# =========================================================================== đặc trưng không đổi
GOLDEN = {
    "single": {"ent_density": 40.0, "fig1_alternatively": 0, "fig1_likely": 0, "fig1_perhaps": 1, "fig1_wait": 1,
               "frac_low": 0.6666666666666666, "h_epi": 100.0, "h_proc": 20.0, "h_reflect": 20.0, "h_verify": 0.0,
               "hvr": 100.0, "last_result_empty": 0.0, "max_nll": 1.2, "mean_ent": 0.41233335295338763,
               "mean_nll": 0.6666666666666666, "para_h_epi": 100.0, "para_start": 1.0, "para_words": 14, "qmark": 0,
               "rel_pos": 0.005859375, "searches_before": 0, "tok_n": 3, "tok_since_search": 1000000,
               "win_hedge_all": 1.0},
    "pair": {"ent_density": 120.0, "fig1_alternatively": 1, "fig1_likely": 1, "fig1_perhaps": 1, "fig1_wait": 1,
             "frac_low": 0.6, "h_epi": 120.0, "h_proc": 100.0, "h_reflect": 60.0, "h_verify": 40.0,
             "hvr": 2.926829268292683, "last_result_empty": 1.0, "max_nll": 2.0, "mean_ent": 0.4015595825151368,
             "mean_nll": 0.8099999999999999, "para_h_epi": 20.0, "para_start": 1.0, "para_words": 17, "qmark": 1,
             "rel_pos": 0.0126953125, "searches_before": 1, "tok_n": 5, "tok_since_search": 140, "win_hedge_all": 1.0},
    "tool": {"ent_density": 40.0, "fig1_alternatively": 1, "fig1_likely": 1, "fig1_perhaps": 0, "fig1_wait": 0,
             "frac_low": 0.5, "h_epi": 20.0, "h_proc": 80.0, "h_reflect": 40.0, "h_verify": 40.0,
             "hvr": 0.4878048780487805, "last_result_empty": 0.0, "max_nll": 2.0, "mean_ent": 0.3853989268577606,
             "mean_nll": 1.025, "para_h_epi": 0.0, "para_start": 0.0, "para_words": 6, "qmark": 0,
             "rel_pos": 0.0146484375, "searches_before": 1, "tok_n": 2, "tok_since_search": 180, "win_hedge_all": 0.0},
}
GOLDEN_ORDER = ["h_epi", "h_verify", "h_reflect", "hvr", "para_h_epi", "ent_density", "qmark", "para_words", "rel_pos",
                "searches_before", "tok_since_search", "last_result_empty", "fig1_perhaps", "fig1_alternatively",
                "fig1_wait", "fig1_likely", "mean_nll", "max_nll", "frac_low", "mean_ent"]


def test_features_unchanged():
    print("[7] paragraph_features() và FEATURE_ORDER giữ nguyên (vết E1 đang thu dùng chúng)")

    def mk(text, lps, tops, tb, sb, tss, lre=False, idx=0):
        st = H.TokStats()
        for lp, tp in zip(lps, tops):
            st.add(lp, tp)
        return H.Paragraph(text=text, stats=st, idx=idx, tokens_before=tb, searches_before=sb,
                           tok_since_search=tss, last_result_empty=lre)

    p0 = mk("Perhaps the answer is B. Wait, maybe I recall it might be C, probably.\n\n",
            [-0.1, -1.2, -0.7], [{"a": -0.1, "b": -2.5}, {"a": -1.2, "c": -0.5}, None], 120, 0, NS)
    p1 = mk("Let me check and verify the Value of 3.5 in Paris? Alternatively, actually it is likely 4.\n\n",
            [-0.05, -2.0], [{"x": -0.05}, {"y": -2.0, "z": -0.2}], 260, 1, 140, True, 1)
    p2 = mk("The sky is blue. " + H.BEGIN_SEARCH_RESULT + "perhaps maybe likely" + H.END_SEARCH_RESULT + " Done here.\n\n",
            [], [], 300, 1, 180, idx=2)
    got = {"single": H.paragraph_features([p0], p0, 20480), "pair": H.paragraph_features([p0, p1], p1, 20480),
           "tool": H.paragraph_features([p1, p2], p2, 20480)}
    for name, exp in GOLDEN.items():
        g = got[name]
        same = set(g) == set(exp) and all(math.isclose(float(g[k]), float(v), rel_tol=1e-12, abs_tol=1e-12)
                                          for k, v in exp.items())
        check(same, f"đặc trưng trường hợp '{name}' trùng bản trước khi sửa")
    check(H.FEATURE_ORDER == GOLDEN_ORDER, "FEATURE_ORDER không đổi")


# =========================================================================== qua vòng lặp run_agent
class Tok:
    def apply_chat_template(self, msgs, tokenize=False, add_generation_prompt=True, **kw):
        return "<|im_start|>user\n" + msgs[0]["content"] + "<|im_end|>\n<|im_start|>assistant\n"


def completion(text, finish):
    toks = re.findall(r"\S+\s*|\s+", text) or [""]
    offs, pos = [], 0
    for t in toks:
        offs.append(pos)
        pos += len(t)
    return RA.Completion(text, finish, None, len(offs), offs, [-0.1] * len(offs), [{"a": -0.1, "b": -2.5}] * len(offs), 100)


class ScriptedLLM:
    def __init__(self, script):
        self.script, self.overrun = list(script), False

    def count(self, text):
        return len(text.split())

    async def complete(self, prompt, max_tokens, stop=None, logprobs=0, seed=None):
        if "Searched Web Pages" in prompt:      # Reason-in-Documents
            return completion("<think>\nreading\n</think>\n\n**Final Information**\n\nThe fact is 42.", "stop")
        if not self.script:
            self.overrun = True
            return completion("\n</think>\n\\boxed{Z}", "stop")
        return completion(*self.script.pop(0))


class FakeRetriever:
    def __init__(self):
        self.url_cache, self.queries = {}, []

    async def search(self, q):
        self.queries.append(q)
        return [{"title": "T", "url": "https://en.wikipedia.org/wiki/T", "snippet": "s"}], False

    def format_documents(self, info):
        return "**Web Page 1:**\n{\"title\": \"T\"}\n"

    def save(self, force=False):
        pass


def run_loop(script, extra):
    argv = ["--method", "searcho1", "--dataset", "gpqa", "--tokenizer", "x", "--model_family", "qwen3",
            "--backend", "mock", "--max_model_len", "100000", "--max_tokens", "20480"] + list(extra)
    a = RA.parse_args(argv)
    RA.apply_dataset_overrides(a)
    llm, ret = ScriptedLLM(script), FakeRetriever()
    ag = RA.Agent(a, llm, Tok(), ret)
    rec = {"id": "q", "gen_tokens": 0, "llm_calls": 0, "search_count": 0, "n_trig": 0, "n_trig_fail": 0, "n_skip": 0,
           "waste_tokens": 0, "refine_calls": 0, "refine_tokens": 0, "refine_prompt_tokens": 0, "refine_truncated": 0,
           "searches": [], "paragraphs": [], "finish": None}
    out = asyncio.run(ag._loop("<BASE>", rec, "q"))
    return rec, out, llm, ret


def para(n):
    return " ".join(["w"] * n) + "\n\n"      # đúng n token với bộ tách token giả


def test_loop_interval():
    print("[8] vòng lặp run_agent, --trigger interval")
    c1 = ("<think>\nAlpha one.\n\nBeta two.\n\nGamma three.\n\nDelta four.\n\nEpsilon five.\n\n", "length")
    c2 = ("Zeta six.\n\nEta seven.\n\nTheta eight.\n\nIota nine.\n\n", "length")
    end = ("\nFinal.\n</think>\n\n\\boxed{A}", "stop")
    rec, out, llm, ret = run_loop([c1, ("capital of A", "stop"), c2, ("capital of B", "stop"), end],
                                  ["--trigger", "interval", "--interval_k", "3", "--cooldown", "0"])
    fired = [r["i"] for r in rec["paragraphs"] if r["fired"]]
    check(fired == [2, 5], f"k=3, cooldown 0: kích hoạt ở ranh giới thứ 3 rồi thứ 3 sau lần tìm (chỉ số {fired}; "
                           f"quy tắc cũ: 3, 6)")
    check(ret.queries == ["capital of A", "capital of B"] and not llm.overrun and rec["finish"] == "eos",
          f"hai lần tìm do kích hoạt, kịch bản dùng đúng ({ret.queries}, {rec['finish']})")

    c1 = ("<think>\nI need a fact before going further here. " + BOQ + "fact" + EOQ, "stop")
    c2 = ("".join(para(120) for _ in range(6)), "length")
    rec, out, llm, ret = run_loop([c1, c2, ("second fact", "stop"), end],
                                  ["--trigger", "interval", "--interval_k", "4", "--cooldown", "600"])
    fired = [(r["i"], r["tok_since_search"]) for r in rec["paragraphs"] if r["fired"]]
    check(fired == [(5, 600)], f"k=4, cooldown 600: ranh giới thứ 4 (tss 480) bị chặn, kích hoạt ở ranh giới kế tiếp "
                               f"hợp lệ, không đợi tới đoạn 8: {fired}")
    check(ret.queries == ["fact", "second fact"] and not llm.overrun, f"truy vấn: {ret.queries}")

    c1 = ("<think>\nOne a.\n\nTwo b.\n\n", "length")
    c2 = ("Ok. " + BOQ + "q1" + EOQ, "stop")    # đoạn trước thẻ < 5 từ: không ghi; cờ followed_by_query lên đoạn 1
    c3 = ("Three c.\n\nFour d.\n\nFive e.\n\n", "length")
    rec, out, llm, ret = run_loop([c1, c2, c3, ("q2", "stop"), end],
                                  ["--trigger", "interval", "--interval_k", "3", "--cooldown", "0"])
    fired = [r["i"] for r in rec["paragraphs"] if r["fired"]]
    check(rec["paragraphs"][1]["followed_by_query"] and fired == [4],
          f"truy vấn tự phát giữa hai lần chấm đặt lại bộ đếm: kích hoạt ở chỉ số {fired} (không phải 2)")


def test_loop_trigreason():
    print("[9] vòng lặp run_agent, --trigger trigreason (W = 2)")
    c1 = ("<think>\nPerhaps the answer is A.\n\nThe sky is blue today.\n\nMaybe it is B.\n\nProbably it is C.\n\n"
          "That settles it.\n\n", "length")
    c2 = ("Perhaps D holds.\n\nLikely E holds.\n\nNo hedge here.\n\n", "length")
    c3 = ("Let me look one thing up. " + BOQ + "model query" + EOQ, "stop")
    c4 = ("Possibly F.\n\nThe end is near.\n\n", "length")
    end = ("\nFinal answer.\n</think>\n\n\\boxed{C}", "stop")
    rec, out, llm, ret = run_loop([c1, ("value of C", "stop"), c2, ("value of E", "stop"), c3, c4, end],
                                  ["--trigger", "trigreason", "--cooldown", "0", "--max_triggers", "3"])
    rows = rec["paragraphs"]
    fired = [r["i"] for r in rows if r["fired"]]
    lone = [r["i"] for r in rows if r["win_hedge_all"] == 1.0 and r["score"] == 0.0]
    check(fired == [3, 5], f"kích hoạt khi đủ 2 đoạn do dự liên tiếp: {fired} (quy tắc cũ kích hoạt ở đoạn 0)")
    check(lone == [0, 4, 7], f"cửa sổ 1 đoạn (đoạn đầu, ngay sau tìm kiếm do kích hoạt / tự phát) không kích hoạt: {lone}")
    check(ret.queries == ["value of C", "value of E", "model query"] and not llm.overrun and rec["finish"] == "eos",
          f"truy vấn: {ret.queries}, kết thúc {rec['finish']}")

    c1 = ("<think>\nMaybe A.\n\nPerhaps B.\n\n", "length")
    c2 = ("Likely C.\n\nPossibly D.\n\nSo it goes.\n\n", "length")
    rec, out, llm, ret = run_loop([c1, ("</think>", "stop"), c2, ("value of D", "stop"), end],
                                  ["--trigger", "trigreason", "--cooldown", "0"])
    rows = rec["paragraphs"]
    fired = [r["i"] for r in rows if r["fired"]]
    check(rec["n_trig_fail"] == 1 and fired == [1, 3] and rows[2]["win_hedge_all"] == 1.0 and rows[2]["score"] == 0.0,
          f"sau một lần kích hoạt thất bại cũng cần đủ 2 đoạn mới: kích hoạt {fired}, thất bại {rec['n_trig_fail']}")
    check(ret.queries == ["value of D"] and not llm.overrun, f"truy vấn: {ret.queries}")


if __name__ == "__main__":
    for t in [test_interval_counter, test_interval_event_signals, test_trigreason_full_window,
              test_idempotent_and_deterministic, test_fires_audit, test_lr_gate, test_features_unchanged,
              test_loop_interval, test_loop_trigreason]:
        t()
    print("\nKẾT QUẢ:", "đạt" if not FAILS else f"{len(FAILS)} lỗi")
    sys.exit(1 if FAILS else 0)
