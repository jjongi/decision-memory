"""Versioned local review snapshots and deterministic fresh-process rechecks."""
import hashlib
import json
from datetime import datetime
from pathlib import Path

from .ledger import read_decisions
from .review import ReviewError, review
from .schema import validate
from .store import Store

FORMAT = "decision-memory-review/1"


def digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def rules_version():
    # Source fingerprint prevents a rule edit from silently keeping the old version.
    return "review-1:" + hashlib.sha256(Path(__file__).with_name("review.py").read_bytes()).hexdigest()


def load_source(source, locator):
    path = Path(locator).resolve()
    if not path.is_file():
        raise ReviewError("결정 원장 파일이 없음: %s" % path)
    before = path.read_bytes()
    if source == "dm":
        store = Store(path.parent)
        if path.name != store.path.name:
            raise ReviewError("DM 원장 이름은 decisions.jsonl이어야 함")
        records, events = list(store.records().values()), store.events()
        for rec in records:
            errors = validate(rec)
            if errors:
                raise ReviewError("결정 스키마 오류: " + "; ".join(errors))
    elif source == "ledger":
        records, events = read_decisions(path), []
    else:
        raise ReviewError("알 수 없는 결정 출처")
    if path.read_bytes() != before:
        raise ReviewError("읽는 동안 원장이 변경됨. 다시 실행할 것")
    return records, events, hashlib.sha256(before).hexdigest()


def make_snapshot(proposal, source, locator):
    locator = str(Path(locator).resolve())
    records, events, file_hash = load_source(source, locator)
    result = review(proposal, records, source, locator)
    payload = dict(format=FORMAT, created_at=datetime.now().astimezone().isoformat(timespec="seconds"),
                   proposal=proposal, proposal_hash=digest(proposal), source=source, source_locator=locator,
                   source_hash=file_hash, records=records, events=events,
                   rules_version=rules_version(), result=result)
    payload["integrity_hash"] = digest(payload)
    return payload


def save_snapshot(snapshot, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Never overwrite an existing source, proposal, or previous snapshot.
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=2)
        f.write("\n")


def read_snapshot(path):
    try:
        obj = json.loads(Path(path).read_bytes().decode("utf-8-sig"))
        if not isinstance(obj, dict) or obj.get("format") != FORMAT:
            raise ValueError("지원하지 않는 스냅샷 형식")
        required = ("proposal", "proposal_hash", "source", "source_locator", "source_hash",
                    "records", "events", "rules_version", "result", "integrity_hash")
        if any(k not in obj for k in required):
            raise ValueError("스냅샷 필수 필드 누락")
        payload = {k: v for k, v in obj.items() if k != "integrity_hash"}
        if obj["integrity_hash"] != digest(payload) or obj["proposal_hash"] != digest(obj["proposal"]):
            raise ValueError("스냅샷 해시 불일치")
        if (not isinstance(obj["proposal"], str) or not obj["proposal"].strip()
                or obj["source"] not in ("dm", "ledger")
                or not isinstance(obj["source_locator"], str)
                or not Path(obj["source_locator"]).is_absolute()
                or not isinstance(obj["records"], list) or not isinstance(obj["events"], list)
                or not isinstance(obj["result"], dict)
                or not isinstance(obj["result"].get("findings"), list)):
            raise ValueError("스냅샷 필드 형식 오류")
        if (not all(isinstance(r, dict) and isinstance(r.get("id"), str) for r in obj["records"])
                or not all(isinstance(e, dict) for e in obj["events"])
                or obj["result"].get("result") not in ("conflict_candidate", "needs_review", "no_detection")):
            raise ValueError("스냅샷 결정·사건·결과 형식 오류")
        for finding in obj["result"]["findings"]:
            if not isinstance(finding, dict) or any(k not in finding for k in
                    ("source", "decision_id", "rule", "proposal_line", "proposal_quote")):
                raise ValueError("스냅샷 경고 형식 오류")
            if (not all(isinstance(finding[k], str) for k in ("source", "decision_id", "rule", "proposal_quote"))
                    or type(finding["proposal_line"]) is not int or finding["proposal_line"] < 1):
                raise ValueError("스냅샷 경고 값 오류")
        if obj["rules_version"] == rules_version():
            expected = review(obj["proposal"], obj["records"], obj["source"], obj["source_locator"])
            if expected != obj["result"]:
                raise ValueError("저장된 결과가 스냅샷 입력과 일치하지 않음")
        return obj
    except (ValueError, TypeError, KeyError, UnicodeError) as exc:
        raise ReviewError("스냅샷 오류: %s" % exc) from exc


def finding_key(f):
    return (f["source"], f["decision_id"], f["rule"], f["proposal_line"], f["proposal_quote"])


def recheck(path):
    old = read_snapshot(path)
    current = make_snapshot(old["proposal"], old["source"], old["source_locator"])
    old_records = {r["id"]: r for r in old["records"]}
    new_records = {r["id"]: r for r in current["records"]}
    changed_ids = sorted(k for k in old_records.keys() | new_records.keys()
                         if old_records.get(k) != new_records.get(k))
    causes = []
    rules_changed = old["rules_version"] != current["rules_version"]
    if changed_ids:
        causes.append("decisions_changed")
    if old["source_hash"] != current["source_hash"]:
        causes.append("source_changed")
    if rules_changed:
        causes.append("rules_changed")
    before = {finding_key(f): f for f in old["result"]["findings"]}
    after = {finding_key(f): f for f in current["result"]["findings"]}
    approvals = []
    history_matches = current["events"][:len(old["events"])] == old["events"]
    if old["source"] == "dm" and history_matches:
        approvals = [ev for ev in current["events"][len(old["events"]):]
                     if ev.get("ev") == "supersede" and
                     (ev.get("target") in changed_ids or ev.get("record", {}).get("id") in changed_ids)]
    return dict(previous_result=old["result"]["result"], current_result=current["result"]["result"],
                identical_result=old["result"] == current["result"],
                reproducible=(not causes and old["result"] == current["result"]),
                changed_factors=causes, changed_decision_ids=changed_ids,
                removed_findings=[before[k] for k in sorted(before.keys() - after.keys())],
                added_findings=[after[k] for k in sorted(after.keys() - before.keys())],
                changed_findings=[dict(before=before[k], after=after[k]) for k in sorted(before.keys() & after.keys()) if before[k] != after[k]],
                supersede_events=approvals, history_prefix_matches=history_matches if old["source"] == "dm" else None,
                rules_comparable=not rules_changed, current=current["result"],
                notice="같은 제안을 현재 결정으로 재검사함. 변경 요인은 단일 원인 확정이 아니며 경고 소멸은 자동 승인이 아님.")
