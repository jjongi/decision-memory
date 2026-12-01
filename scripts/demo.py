"""수직 슬라이스 데모: 입력 1건 → 결정 후보 JSON → 저장 → ID 조회를 N번(기본 3) 되풀이한다.

매 회 빈 임시 저장소에서 시작하고, 다음을 모두 만족해야 그 회를 PASS로 본다.
  1) 모든 명령의 종료 코드 0
  2) 오류 출력(stderr) 없음
  3) 저장된 ID로 조회한 결과가 후보 내용과 같음 (id · status · reviewer 제외)
그리고 N회의 조회 결과가 모두 같아야 "재현"으로 본다.

    python scripts/demo.py            # 3회
    python scripts/demo.py --runs 5 --log out/demo_log.txt
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUT = "examples/inputs/storage_choice.txt"  # ROOT 기준 상대 경로
FIXED_TIME = "2026-12-01T21:00:00+09:00"


def run(args, env):
    p = subprocess.run([sys.executable, "-m", "decision_memory"] + args, cwd=ROOT, env=env,
                       capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout, p.stderr


def one_run(i, log):
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, DM_STORE=str(Path(tmp) / "store"), PYTHONIOENCODING="utf-8")
        cand_path = Path(tmp) / "candidate.json"
        steps = [
            ("extract", ["extract", INPUT, "-o", str(cand_path), "--created-at", FIXED_TIME]),
            ("add", ["add", str(cand_path), "--accept", "--reviewer", "owner"]),
            ("show", ["show", "D-001"]),
        ]
        problems, shown = [], None
        for name, args in steps:
            code, out, err = run(args, env)
            hide = lambda t: t.replace(tmp, "<tmp>")
            log.append("[run %d] dm %s → exit %d" % (i, hide(" ".join(args)), code))
            if out.strip():
                log.append("  stdout: " + hide(out.strip().splitlines()[0]) + (" …" if out.count("\n") > 1 else ""))
            if err.strip():
                log.append("  stderr: " + err.strip())
            if code != 0:
                problems.append("%s 종료 코드 %d" % (name, code))
            if err.strip():
                problems.append("%s stderr 있음" % name)
            if name == "show" and code == 0:
                shown = json.loads(out)
        if shown is not None:
            cand = json.loads(cand_path.read_text(encoding="utf-8"))
            drop = ("id", "status", "reviewer")
            a = {k: v for k, v in cand.items() if k not in drop}
            b = {k: v for k, v in shown.items() if k not in drop}
            if a != b:
                problems.append("조회 결과가 후보와 다름")
            if shown.get("id") != "D-001" or shown.get("status") != "accepted":
                problems.append("ID/상태가 기대와 다름")
        else:
            problems.append("조회 결과 없음")
        log.append("[run %d] %s %s" % (i, "PASS" if not problems else "FAIL", "; ".join(problems)))
        return not problems, shown


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--log", help="실행 기록을 저장할 파일")
    a = ap.parse_args(argv)
    log, results, shown_all = [], [], []
    for i in range(1, a.runs + 1):
        ok, shown = one_run(i, log)
        results.append(ok)
        shown_all.append(shown)
    same = all(s == shown_all[0] for s in shown_all)
    log.append("결과 : %d/%d 회 PASS, %d회 조회 결과 동일 = %s" % (sum(results), a.runs, a.runs, same))
    text = "\n".join(log)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    print(text)
    if a.log:
        Path(a.log).parent.mkdir(parents=True, exist_ok=True)
        Path(a.log).write_text(text + "\n", encoding="utf-8")
    return 0 if all(results) and same else 1


if __name__ == "__main__":
    sys.exit(main())
