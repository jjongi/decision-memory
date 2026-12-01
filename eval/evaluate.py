"""python eval/evaluate.py <예측.jsonl> [--gold golden/golden_v0.1.jsonl] [--json]"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from metrics import evaluate, load_jsonl, report  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("predictions")
    ap.add_argument("--gold", default=str(ROOT / "golden" / "golden_v0.1.jsonl"))
    ap.add_argument("--json", action="store_true", help="숫자를 JSON으로 출력")
    a = ap.parse_args(argv)
    res = evaluate(load_jsonl(a.gold), load_jsonl(a.predictions))
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    print(json.dumps(res, ensure_ascii=False, indent=2) if a.json else report(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
