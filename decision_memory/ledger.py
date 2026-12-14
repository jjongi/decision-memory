"""Read simple_ledger protocol 1 event files without writing either store."""
import copy
import json
from pathlib import Path


class LedgerError(Exception):
    pass


def read_decisions(path, active=False):
    """Return native decision entries, including full source events as evidence.

    A malformed line aborts the read rather than returning incomplete decisions.
    No Decision Memory approval state or identifier is assigned.
    """
    path = Path(path)
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise LedgerError("Ledger 파일은 UTF-8이어야 함") from exc
    entries = {}
    for line_no, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        try:
            batch = json.loads(line)
            events = batch if isinstance(batch, list) else [batch]
            for ev in events:
                if not isinstance(ev, dict):
                    raise ValueError("사건은 객체여야 함")
                op = ev.get("ev")
                if op not in ("add", "set", "note", "commit"):
                    raise ValueError("지원하지 않는 사건 종류: %r" % op)
                eid = ev.get("id")
                if not isinstance(eid, str) or not eid:
                    raise ValueError("사건 id가 없음")
                if op == "add":
                    if not isinstance(ev.get("kind"), str):
                        raise ValueError("add.kind가 없음")
                    entry = {k: copy.deepcopy(v) for k, v in ev.items()
                             if k not in ("ev", "seq", "time")}
                    entry.update(created=ev.get("time"), updated=ev.get("time"),
                                 rev=ev.get("seq"), notes=[], source_events=[])
                    for key, default in (("fields", {}), ("links", []), ("files", [])):
                        entry.setdefault(key, default)
                    if not isinstance(entry["fields"], dict):
                        raise ValueError("add.fields는 객체여야 함")
                    if not all(isinstance(entry[k], list) for k in ("links", "files")):
                        raise ValueError("links/files는 배열이어야 함")
                    entries[eid] = entry
                entry = entries.get(eid)
                if entry is None:
                    if op == "commit":
                        continue
                    raise ValueError("존재하지 않는 항목: %s" % eid)
                if op == "set":
                    changes = ev.get("fields", {})
                    if not isinstance(changes, dict):
                        raise ValueError("set.fields는 객체여야 함")
                    for key, value in changes.items():
                        if key == "fields_set":
                            if not isinstance(value, dict):
                                raise ValueError("fields_set은 객체여야 함")
                            entry["fields"].update(copy.deepcopy(value))
                        elif key in ("links_add", "files_add"):
                            if not isinstance(value, list):
                                raise ValueError("%s는 배열이어야 함" % key)
                            target = entry[key[:-4]]
                            target.extend(copy.deepcopy(v) for v in value if v not in target)
                        elif key in ("title", "status"):
                            if not isinstance(value, str):
                                raise ValueError("%s는 문자열이어야 함" % key)
                            entry[key] = value
                        elif entry.get("kind") == "decision":
                            raise ValueError("지원하지 않는 결정 변경 필드: %s" % key)
                elif op == "note":
                    entry["notes"].append(copy.deepcopy(ev))
                entry["source_events"].append({"line": line_no, "event": copy.deepcopy(ev)})
                entry["updated"], entry["rev"] = ev.get("time"), ev.get("seq")
        except (ValueError, TypeError, KeyError) as exc:
            raise LedgerError("%s %d번째 줄: %s" % (path, line_no, exc)) from exc
    return [e for e in entries.values() if e.get("kind") == "decision"
            and (not active or e.get("status") == "유효")]
