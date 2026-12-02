"""골든셋 대비 예측의 precision · recall · F1 · 근거 일치율 계산. 규칙은 docs/eval_plan.md."""
import json
import re
from pathlib import Path

MATCH_THRESHOLD = 0.5  # 결정 문장 · 근거 인용이 "같다"고 볼 문자 bigram Jaccard 하한
CONTAIN_MIN_RATIO = 0.6  # 한쪽이 다른 쪽을 포함할 때, 짧은 쪽이 긴 쪽의 60% 이상이어야 일치로 봄


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def _norm(s):
    return re.sub(r"[\s\W_]+", "", s or "").lower()


def similarity(a, b):
    """공백 · 문장부호를 뺀 문자 bigram의 Jaccard.

    한쪽이 다른 쪽을 포함하면 1.0으로 보되, 짧은 쪽이 긴 쪽 길이의 60% 이상일 때만이다.
    (그러지 않으면 한 글자 예측이나 입력 전체를 인용한 예측이 만점을 받음 : Inspection F-03)
    """
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    if (a in b or b in a) and min(len(a), len(b)) / max(len(a), len(b)) >= CONTAIN_MIN_RATIO:
        return 1.0
    A = {a[i:i + 2] for i in range(len(a) - 1)} or {a}
    B = {b[i:i + 2] for i in range(len(b) - 1)} or {b}
    return len(A & B) / len(A | B)


def _prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = 2 * p * r / (p + r) if p and r else (0.0 if p is not None and r is not None else None)
    return p, r, f


def evaluate(gold, preds):
    pred = {p["id"]: p for p in preds}
    out = {"missing_predictions": [g["id"] for g in gold if g["id"] not in pred]}

    # 1) 결정 추출 : decision · no_decision 시나리오
    tp = fp = fn = ev_ok = 0
    for g in gold:
        if g["type"] not in ("decision", "no_decision"):
            continue
        p = pred.get(g["id"], {})
        gyes, pyes = g["label"]["is_decision"], bool(p.get("is_decision"))
        if gyes and pyes and similarity(p.get("statement"), g["label"]["statement"]) >= MATCH_THRESHOLD:
            tp += 1
            ev_ok += p.get("evidence_line") == g["label"]["evidence_line"]
        else:
            fp += pyes
            fn += gyes
    P, R, F = _prf(tp, fp, fn)
    out["extraction"] = {"tp": tp, "fp": fp, "fn": fn, "precision": P, "recall": R, "f1": F}
    ext_tp, ext_ev = tp, ev_ok

    # 2) 충돌 탐지 : conflict · non_conflict 시나리오, (시나리오, 결정 ID) 쌍 단위
    tp = fp = fn = ev_ok = 0
    for g in gold:
        if g["type"] not in ("conflict", "non_conflict"):
            continue
        p = pred.get(g["id"], {})
        gs, ps = set(g["label"]["conflicts_with"]), set(p.get("conflicts_with") or [])
        hit = gs & ps
        tp += len(hit)
        fp += len(ps - gs)
        fn += len(gs - ps)
        if hit and similarity(p.get("evidence_quote"), g["label"].get("evidence_quote")) >= MATCH_THRESHOLD:
            ev_ok += len(hit)
    P, R, F = _prf(tp, fp, fn)
    out["conflict"] = {"tp": tp, "fp": fp, "fn": fn, "precision": P, "recall": R, "f1": F}

    # 3) 근거 일치율 : 맞힌 것(TP) 가운데 근거(줄 번호 · 인용)도 맞은 비율
    denom = ext_tp + tp
    out["grounding"] = {"matched": ext_ev + ev_ok, "of_tp": denom,
                        "rate": (ext_ev + ev_ok) / denom if denom else None}
    return out


def fmt(x):
    return "N/A" if x is None else "%.2f" % x


def report(res):
    e, c, g = res["extraction"], res["conflict"], res["grounding"]
    lines = [
        "| 지표 | TP | FP | FN | precision | recall | F1 |",
        "|---|---|---|---|---|---|---|",
        "| 결정 추출 | %d | %d | %d | %s | %s | %s |" % (e["tp"], e["fp"], e["fn"], fmt(e["precision"]), fmt(e["recall"]), fmt(e["f1"])),
        "| 충돌 탐지 | %d | %d | %d | %s | %s | %s |" % (c["tp"], c["fp"], c["fn"], fmt(c["precision"]), fmt(c["recall"]), fmt(c["f1"])),
        "",
        "근거 일치율 : %d / %d = %s" % (g["matched"], g["of_tp"], fmt(g["rate"])),
    ]
    if res["missing_predictions"]:
        lines.append("예측이 없는 시나리오 : %s (없는 것은 '결정 없음 · 충돌 없음'으로 셈)" % ", ".join(res["missing_predictions"]))
    return "\n".join(lines)
