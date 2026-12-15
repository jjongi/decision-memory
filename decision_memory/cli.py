"""dm 명령: extract · add · show · list · validate.

    python -m decision_memory extract examples/inputs/storage_choice.txt -o out/cand.json
    python -m decision_memory add out/cand.json --accept --reviewer me
    python -m decision_memory show D-001
"""
import argparse
import json
import sys
from pathlib import Path

from .ledger import LedgerError, read_decisions
from .review import ReviewError, review
from .extract import extract
from .schema import validate
from .store import Store, StoreError
from .sessions import make_snapshot, save_snapshot, recheck


def _utf8_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            if (stream.encoding or "").lower().replace("-", "") != "utf8":
                stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


class InputError(Exception):
    pass


def _read_file(path):
    """UTF-8(BOM 있어도 됨)로 읽는다. 다른 인코딩이면 안내하고 멈춤 (Inspection F-04)."""
    raw = Path(path).read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    hint = ""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        hint = " (UTF-16 파일임. Windows PowerShell 5.1의 '>' 저장이 이렇게 됨)"
    raise InputError("%s 를 UTF-8로 읽을 수 없음%s. 메모장 · VS Code에서 'UTF-8'로 다시 저장할 것" % (path, hint))


def _read_text(path):
    if path in (None, "-"):
        try:
            sys.stdin.reconfigure(encoding="utf-8-sig", errors="strict")
        except (AttributeError, ValueError):
            pass
        try:
            return sys.stdin.read(), "stdin"
        except UnicodeDecodeError:
            raise InputError("표준입력을 UTF-8로 읽을 수 없음. 파일로 저장해 넘길 것")
    return _read_file(path), Path(path).name


def _read_json(path):
    try:
        return json.loads(_read_file(path))
    except json.JSONDecodeError as e:
        raise InputError("%s 가 올바른 JSON이 아님 : %s" % (path, e))


def _dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2)


def cmd_extract(a):
    text, name = _read_text(a.input)
    cand, warnings = extract(text, source_name=name, created_at=a.created_at)
    for w in warnings:
        print("[경고] " + w, file=sys.stderr)
    if cand is None:
        print("결정 후보 없음", file=sys.stderr)
        return 2
    errs = validate(cand, skip_required=("id",))
    if errs:
        print("후보가 스키마에 맞지 않음 (추출기 버그):\n  " + "\n  ".join(errs), file=sys.stderr)
        return 1
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(_dump(cand) + "\n", encoding="utf-8")
        print("후보 저장 : %s (confidence %.2f)" % (a.out, cand["confidence"]))
    else:
        print(_dump(cand))
    return 0


def cmd_add(a):
    cand = _read_json(a.candidate)
    rec = Store(a.store).add(cand, accept=a.accept, reviewer=a.reviewer)
    print("%s 저장 (%s) : %s" % (rec["id"], rec["status"], rec["statement"]))
    return 0


def cmd_show(a):
    print(_dump(Store(a.store).get(a.id)))
    return 0


def cmd_list(a):
    recs = Store(a.store).records()
    rows = [r for r in recs.values() if not a.status or r["status"] == a.status]
    if not rows:
        print("저장된 결정 없음")
    for r in rows:
        print("%-6s %-10s %s" % (r["id"], r["status"], r["statement"]))
    return 0


def cmd_validate(a):
    bad = 0
    for p in a.files:
        doc = _read_json(p)
        errs = validate(doc, skip_required=("id",) if a.candidate else ())
        print("%s %s" % ("PASS" if not errs else "FAIL", p))
        for e in errs:
            print("     " + e)
        bad += bool(errs)
    return 1 if bad else 0


def cmd_ledger(a):
    print(_dump(read_decisions(a.input, active=a.active)))
    return 0


def cmd_review(a):
    proposal = _read_file(a.input)
    if a.ledger:
        if a.store:
            raise InputError("--store와 --ledger는 함께 지정할 수 없음")
        records = read_decisions(a.ledger)
        source, locator = "ledger", a.ledger
    else:
        store = Store(a.store)
        if not store.path.is_file():
            raise InputError("결정 저장소 파일이 없음: %s" % store.path)
        records = list(store.records().values())
        for rec in records:
            errors = validate(rec)
            if errors:
                raise InputError("결정 스키마 오류: " + "; ".join(errors))
        source, locator = "dm", str(store.path)
    if a.save_review:
        snapshot = make_snapshot(proposal, source, locator)
        save_snapshot(snapshot, a.save_review)
        result = snapshot["result"]
    else:
        result = review(proposal, records, source, locator)
    print(_dump(result))
    return 0


def cmd_supersede(a):
    rec = Store(a.store).supersede(a.target, _read_json(a.candidate), a.reviewer, a.reason)
    print(_dump(rec))
    return 0


def cmd_recheck(a):
    if a.store:
        raise InputError("재검사는 스냅샷의 원장 경로를 사용하므로 --store를 지정할 수 없음")
    print(_dump(recheck(a.snapshot)))
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="dm", description="Decision Memory v0.1 : 설계 결정 기록")
    p.add_argument("--store", help="저장소 폴더 (기본 : 환경변수 DM_STORE 또는 ./.dm)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("extract", help="대화 텍스트 → 결정 후보 JSON")
    s.add_argument("input", nargs="?", help="텍스트 파일 (생략하거나 - 이면 표준입력)")
    s.add_argument("-o", "--out", help="후보를 쓸 파일 (생략하면 화면에)")
    s.add_argument("--created-at", help="created_at 고정 (재현 시험용)")
    s.set_defaults(func=cmd_extract)

    s = sub.add_parser("add", help="후보 JSON을 검사해 저장하고 ID 부여")
    s.add_argument("candidate")
    s.add_argument("--accept", action="store_true", help="사람이 확정 (status=accepted)")
    s.add_argument("--reviewer", help="확정한 사람")
    s.set_defaults(func=cmd_add)

    s = sub.add_parser("show", help="ID로 결정 하나 조회")
    s.add_argument("id")
    s.set_defaults(func=cmd_show)

    s = sub.add_parser("list", help="저장된 결정 목록")
    s.add_argument("--status", choices=["proposed", "accepted", "superseded", "rejected"])
    s.set_defaults(func=cmd_list)

    s = sub.add_parser("validate", help="결정 JSON을 스키마로 검사")
    s.add_argument("files", nargs="+")
    s.add_argument("--candidate", action="store_true", help="ID 없는 후보로 검사")
    s.set_defaults(func=cmd_validate)
    s = sub.add_parser("ledger", help="simple_ledger 원장의 결정을 읽기 전용으로 조회")
    s.add_argument("input", nargs="?", default=".ledger/ledger.jsonl", help="UTF-8 Ledger 원장 파일")
    s.add_argument("--active", action="store_true", help="원본 상태가 유효인 결정만 조회 (승인 아님)")
    s.set_defaults(func=cmd_ledger)
    s = sub.add_parser("review", help="새 제안과 유효 결정의 규칙 기반 충돌 검토 (읽기 전용)")
    s.add_argument("input", help="UTF-8 제안 텍스트 파일")
    s.add_argument("--ledger", help="DM 저장소 대신 읽을 Ledger 원장 파일")
    s.add_argument("--save-review", help="검토 스냅샷을 새 로컬 파일로 저장 (덮어쓰기 없음)")
    s.set_defaults(func=cmd_review)
    s = sub.add_parser("supersede", help="현재 accepted 결정을 사람 승인으로 대체")
    s.add_argument("target")
    s.add_argument("candidate")
    s.add_argument("--reviewer", required=True)
    s.add_argument("--reason", required=True)
    s.set_defaults(func=cmd_supersede)
    s = sub.add_parser("recheck", help="스냅샷의 동일 제안을 현재 결정으로 재검사")
    s.add_argument("snapshot")
    s.set_defaults(func=cmd_recheck)
    return p


def main(argv=None):
    _utf8_stdout()
    a = build_parser().parse_args(argv)
    try:
        return a.func(a)
    except (StoreError, InputError, LedgerError, ReviewError) as e:
        print("[오류] %s" % e, file=sys.stderr)
        return 1
    except (OSError, json.JSONDecodeError) as e:
        print("[오류] %s" % e, file=sys.stderr)
        return 1
