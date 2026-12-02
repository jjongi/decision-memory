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


PLACEHOLDERS = {"", "-", "--", "?", "tbd", "todo", "미정", "없음", "n/a", "na", "..."}


def _table_rows(text, first_cell_pattern):
    """마크다운 표에서 첫 칸이 pattern에 맞는 행의 칸 목록들."""
    rows = []
    for line in text.splitlines():
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and re.fullmatch(first_cell_pattern, cells[0]):
                rows.append(cells)
    return rows


def _section(text, heading):
    """'## heading' 부터 다음 '## ' 전까지."""
    m = re.search(r"^## %s[^\n]*\n(.*?)(?=^## |\Z)" % re.escape(heading), text, re.M | re.S)
    return m.group(1) if m else ""


def check_problem(root=ROOT):
    t = (root / "docs" / "problem.md").read_text(encoding="utf-8")
    header = _table_rows(t, r"")
    cols_ok = bool(header) and any("컨텍스트 손실" in " ".join(h) and "설계 충돌" in " ".join(h) for h in header)
    bad = []
    for name in ("정의", "예시"):
        rows = _table_rows(t, name)
        # 행이 있고, 두 문제 칸(2 · 3번째)이 모두 10자 이상
        if not rows or len(rows[0]) < 3 or any(len(c) < 10 for c in rows[0][1:3]):
            bad.append(name)
    n = len(re.findall(r"^\d+\.\s+\S", _section(t, "비범위"), re.M))
    ok = cols_ok and not bad and n >= 3
    return ok, "두 문제 열 %s, 비어 있는 행 %s, 비범위 %d개" % (
        "있음" if cols_ok else "없음", bad or "없음", n)


def check_schema(root=ROOT):
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    good = sorted(glob.glob(str(root / "examples" / "decisions" / "*.json")))
    bad = sorted(glob.glob(str(root / "examples" / "invalid" / "*.json")))
    g_ok = sum(not validate(load(p)) for p in good)
    b_fail = sum(bool(validate(load(p))) for p in bad)
    ids = {load(p)["id"] for p in good}
    sup = [r["target"] for p in good for r in load(p).get("relations", []) if r["type"] == "supersedes"]
    rel_ok = bool(sup) and all(t in ids for t in sup)
    ok = len(good) >= 5 and g_ok == len(good) and len(bad) >= 5 and b_fail == len(bad) and rel_ok
    return ok, "예시 %d/%d 통과, 반례 %d/%d 실패, supersedes %s" % (g_ok, len(good), b_fail, len(bad), sup or "없음")


def _label_problems(r, base):
    """골든셋 한 행의 라벨이 type과 맞는지 (Inspection F-06)."""
    t, lab, inp = r.get("type"), r.get("label", {}), r.get("input", "")
    nlines = len(inp.splitlines())
    if t == "decision":
        if lab.get("is_decision") is not True:
            return "is_decision이 true가 아님"
        if len((lab.get("statement") or "").strip()) < 5:
            return "statement가 비었거나 짧음"
        if not isinstance(lab.get("evidence_line"), int) or not 1 <= lab["evidence_line"] <= nlines:
            return "evidence_line이 입력 줄 범위 밖"
    elif t == "no_decision":
        if lab.get("is_decision") is not False:
            return "is_decision이 false가 아님"
    elif t == "conflict":
        targets = lab.get("conflicts_with") or []
        if not targets:
            return "conflicts_with가 비어 있음"
        for b in targets:
            if base.get(b, {}).get("status") != "accepted":
                return "%s 가 기존 결정에 없거나 accepted가 아님" % b
        q = lab.get("evidence_quote") or ""
        if len(q.strip()) < 3 or q not in inp:
            return "evidence_quote가 비었거나 입력에 없음"
    elif t == "non_conflict":
        if lab.get("conflicts_with") != []:
            return "conflicts_with가 빈 목록이 아님"
    else:
        return "알 수 없는 type %r" % t
    return None


def check_golden(root=ROOT):
    rows = load_jsonl(root / "golden" / "golden_v0.1.jsonl")
    base = {b["id"]: b for b in json.loads((root / "golden" / "base_decisions_v0.1.json").read_text(encoding="utf-8"))}
    c = {}
    for r in rows:
        c[r["type"]] = c.get(r["type"], 0) + 1
    problems = ["%s %s" % (r.get("id"), p) for r in rows for p in [_label_problems(r, base)] if p]
    ok = len(rows) >= 20 and c.get("decision", 0) >= 10 and c.get("conflict", 0) >= 5 \
        and c.get("non_conflict", 0) >= 5 and not problems
    return ok, "전체 %d (결정 %d, 결정 없음 %d, 충돌 %d, 비충돌 %d), 라벨 문제 %s" % (
        len(rows), c.get("decision", 0), c.get("no_decision", 0), c.get("conflict", 0),
        c.get("non_conflict", 0), "; ".join(problems[:3]) + (" …" if len(problems) > 3 else "") if problems else "없음")


def check_slice(root=ROOT):
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "demo.py"), "--runs", "3"], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8")
    last = (p.stdout.strip().splitlines() or ["(출력 없음)"])[-1]
    return p.returncode == 0 and not p.stderr.strip(), "demo.py 종료 코드 %d · %s" % (p.returncode, last)


def check_eval(root=ROOT):
    res = evaluate(load_jsonl(root / "golden" / "golden_v0.1.jsonl"),
                   load_jsonl(root / "eval" / "handmade_predictions.jsonl"))
    nums = [res["extraction"]["precision"], res["extraction"]["recall"], res["conflict"]["precision"],
            res["conflict"]["recall"], res["grounding"]["rate"]]
    expect = [2 / 3, 2 / 11, 2 / 3, 2 / 7, 2 / 4]  # 손 계산 (tests/test_metrics.py와 같음)
    ok = all(n is not None for n in nums) and all(abs(a - b) < 1e-9 for a, b in zip(nums, expect))
    return ok, "추출 P/R %.2f/%.2f, 충돌 P/R %.2f/%.2f, 근거 일치율 %.2f (손 계산과 %s)" % (
        *nums, "같음" if ok else "다름")


RISK_TOPICS = {"개인정보": ("개인정보", "시크릿"), "거짓 경고": ("거짓",), "비용": ("비용",), "데이터 보존": ("보존",)}


def check_risks(root=ROOT):
    t = (root / "docs" / "risks.md").read_text(encoding="utf-8")
    rows = _table_rows(t, r"R\d+")
    bad = [r[0] for r in rows if len(r) != 6 or any(c.lower() in PLACEHOLDERS or len(c) < 2 for c in r)]
    # 주제마다 그 주제를 이름(2번째 칸)에 가진 행이 따로 있어야 함 (Inspection F-07)
    owner = {}
    for topic, keys in RISK_TOPICS.items():
        for r in rows:
            if len(r) > 1 and any(k in r[1] for k in keys) and r[0] not in owner.values():
                owner[topic] = r[0]
                break
    missing = [t for t in RISK_TOPICS if t not in owner]
    ok = len(rows) >= 4 and not bad and not missing
    return ok, "리스크 %d개, 빈 칸 · 자리표시자 %s, 주제 대응 %s" % (
        len(rows), bad or "없음", "빠짐 " + ", ".join(missing) if missing else "4개 모두 각기 다른 행")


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
