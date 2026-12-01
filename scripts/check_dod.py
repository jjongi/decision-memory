"""첫 마일스톤 DoD 6개 항목을 자동으로 확인한다 (기준 : docs/milestone1.md).

    python scripts/check_dod.py              # 화면에 표
    python scripts/check_dod.py --report out/dod_report.md
"""
import argparse
import glob
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
from decision_memory.schema import validate  # noqa: E402
from metrics import evaluate, load_jsonl  # noqa: E402


def check_problem():
    t = (ROOT / "docs" / "problem.md").read_text(encoding="utf-8")
    has = all(k in t for k in ("컨텍스트 손실", "설계 충돌", "| 정의 |", "| 예시 |"))
    scope = t.split("## 비범위", 1)[1] if "## 비범위" in t else ""
    n = len(re.findall(r"^\d+\.\s", scope, re.M))
    return has and n >= 3, "두 문제의 정의 · 예시 %s, 비범위 %d개" % ("있음" if has else "없음", n)


def check_schema():
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    good = sorted(glob.glob(str(ROOT / "examples" / "decisions" / "*.json")))
    bad = sorted(glob.glob(str(ROOT / "examples" / "invalid" / "*.json")))
    g_ok = sum(not validate(load(p)) for p in good)
    b_fail = sum(bool(validate(load(p))) for p in bad)
    ids = {load(p)["id"] for p in good}
    sup = [r["target"] for p in good for r in load(p).get("relations", []) if r["type"] == "supersedes"]
    rel_ok = bool(sup) and all(t in ids for t in sup)
    ok = len(good) >= 5 and g_ok == len(good) and len(bad) >= 5 and b_fail == len(bad) and rel_ok
    return ok, "예시 %d/%d 통과, 반례 %d/%d 실패, supersedes %s" % (g_ok, len(good), b_fail, len(bad), sup or "없음")


def check_golden():
    rows = load_jsonl(ROOT / "golden" / "golden_v0.1.jsonl")
    c = {}
    for r in rows:
        c[r["type"]] = c.get(r["type"], 0) + 1
    quotes_ok = all(r["label"]["evidence_quote"] in r["input"] for r in rows if r["type"] == "conflict")
    ok = len(rows) >= 20 and c.get("decision", 0) >= 10 and c.get("conflict", 0) >= 5 \
        and c.get("non_conflict", 0) >= 5 and quotes_ok
    return ok, "전체 %d (결정 %d, 결정 없음 %d, 충돌 %d, 비충돌 %d), 근거 인용 %s" % (
        len(rows), c.get("decision", 0), c.get("no_decision", 0), c.get("conflict", 0),
        c.get("non_conflict", 0), "모두 입력 안에 있음" if quotes_ok else "입력에 없는 것 있음")


def check_slice():
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "demo.py"), "--runs", "3"], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8")
    last = (p.stdout.strip().splitlines() or ["(출력 없음)"])[-1]
    return p.returncode == 0 and not p.stderr.strip(), "demo.py 종료 코드 %d · %s" % (p.returncode, last)


def check_eval():
    res = evaluate(load_jsonl(ROOT / "golden" / "golden_v0.1.jsonl"),
                   load_jsonl(ROOT / "eval" / "handmade_predictions.jsonl"))
    nums = [res["extraction"]["precision"], res["extraction"]["recall"], res["conflict"]["precision"],
            res["conflict"]["recall"], res["grounding"]["rate"]]
    expect = [2 / 3, 2 / 11, 2 / 3, 2 / 7, 2 / 4]  # 손 계산 (tests/test_metrics.py와 같음)
    ok = all(n is not None for n in nums) and all(abs(a - b) < 1e-9 for a, b in zip(nums, expect))
    return ok, "추출 P/R %.2f/%.2f, 충돌 P/R %.2f/%.2f, 근거 일치율 %.2f (손 계산과 %s)" % (
        *nums, "같음" if ok else "다름")


def check_risks():
    t = (ROOT / "docs" / "risks.md").read_text(encoding="utf-8")
    rows = [l for l in t.splitlines() if re.match(r"^\| R\d", l)]
    full = all(all(c.strip() for c in r.strip("|").split("|")) and len(r.strip("|").split("|")) == 6 for r in rows)
    topics = all(any(k in r for r in rows) for k in ("개인정보", "거짓", "비용", "보존"))
    return len(rows) >= 4 and full and topics, "리스크 %d개, 빈 칸 %s, 4개 주제 %s" % (
        len(rows), "없음" if full else "있음", "모두 있음" if topics else "빠짐")


CHECKS = [("1 문제 범위", check_problem), ("2 결정 스키마 v0.1", check_schema), ("3 골든셋 v0.1", check_golden),
          ("4 수직 슬라이스", check_slice), ("5 평가 계획", check_eval), ("6 리스크 기록", check_risks)]


def git_head():
    try:
        p = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        return p.stdout.strip() + (" (커밋 안 한 변경 있음)" if dirty else "")
    except OSError:
        return "git 없음"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--report")
    a = ap.parse_args(argv)
    lines = ["커밋 : %s" % git_head(), "", "| 항목 | 결과 | 확인한 값 |", "|---|---|---|"]
    all_ok = True
    for name, fn in CHECKS:
        try:
            ok, detail = fn()
        except Exception as e:  # 검사 자체가 깨져도 표는 끝까지 그림
            ok, detail = False, "검사 오류 : %r" % e
        all_ok &= ok
        lines.append("| %s | %s | %s |" % (name, "PASS" if ok else "FAIL", detail))
    lines.append("")
    lines.append("전체 : %s" % ("PASS" if all_ok else "FAIL"))
    text = "\n".join(lines)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    print(text)
    if a.report:
        Path(a.report).parent.mkdir(parents=True, exist_ok=True)
        Path(a.report).write_text(text + "\n", encoding="utf-8")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
