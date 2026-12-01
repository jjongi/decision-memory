"""현재 추출기(decision_memory.extract)로 골든셋의 예측 파일을 만든다.

충돌 탐지는 첫 마일스톤 범위가 아니므로(4주차) 충돌 시나리오는 빈 예측을 낸다.
    python eval/predict_extractor.py -o out/pred_extractor.jsonl
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from decision_memory.extract import extract  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", default=str(ROOT / "golden" / "golden_v0.1.jsonl"))
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args(argv)
    preds = []
    with open(a.gold, encoding="utf-8") as f:
        for line in f:
            g = json.loads(line)
            p = {"id": g["id"]}
            if g["type"] in ("decision", "no_decision"):
                cand, _ = extract(g["input"], source_name=g["id"], created_at="2026-12-01T00:00:00+09:00")
                p["is_decision"] = cand is not None
                if cand:
                    p["statement"] = cand["statement"]
                    p["evidence_line"] = int(re.search(r"line (\d+)", cand["evidence"][0]["locator"]).group(1))
            else:
                p["conflicts_with"] = []
            preds.append(p)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for p in preds:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    print("예측 %d건 → %s" % (len(preds), a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
