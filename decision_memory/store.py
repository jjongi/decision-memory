"""로컬 결정 저장소: 덧붙이기만 하는 JSONL 파일 하나 (<store>/decisions.jsonl).

한 줄 = 사건 하나 {"ev": "add", "seq": n, "time": ..., "record": {...}}.
읽을 때 처음부터 다시 읽어 지금 상태를 만든다. 고치거나 지우는 쓰기는 없다
대체 승인은 supersede 사건 한 줄로 같은 파일에 덧붙인다.
"""
import json
import copy
import os
import re
from datetime import datetime
from pathlib import Path

from .schema import validate

FILE_NAME = "decisions.jsonl"
ID_RE = re.compile(r"^D-(\d+)$")


class StoreError(Exception):
    pass


def default_store_dir():
    return Path(os.environ.get("DM_STORE") or ".dm")


class Store:
    def __init__(self, directory=None):
        self.dir = Path(directory) if directory else default_store_dir()
        self.path = self.dir / FILE_NAME

    def events(self):
        if not self.path.exists():
            return []
        out = []
        with open(self.path, encoding="utf-8") as f:
            for no, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                    if not isinstance(ev, dict):
                        raise StoreError("저장소 사건은 객체여야 함")
                    out.append(ev)
                except json.JSONDecodeError:
                    raise StoreError("%s %d번째 줄이 JSON이 아님" % (self.path, no))
        return out

    def records(self):
        recs = {}
        for ev in self.events():
            if ev.get("ev") == "add":
                rec = ev.get("record")
                if not isinstance(rec, dict) or "id" not in rec:
                    raise StoreError("%s 의 seq %s 사건에 record.id 가 없음 (저장소 파일이 손상됨)" % (self.path, ev.get("seq")))
                recs[rec["id"]] = rec
            elif ev.get("ev") == "supersede":
                old_id, rec = ev.get("target"), ev.get("record")
                if (not isinstance(old_id, str) or old_id not in recs
                        or recs[old_id].get("status") != "accepted"
                        or not isinstance(rec, dict) or validate(rec)
                        or rec.get("id") in recs or rec.get("status") != "accepted"
                        or not isinstance(ev.get("reviewer"), str) or not ev["reviewer"].strip()
                        or not isinstance(ev.get("reason"), str) or not ev["reason"].strip()
                        or not isinstance(ev.get("time"), str) or not ev["time"].strip()
                        or rec.get("reviewer") != ev["reviewer"]
                        or {"type": "supersedes", "target": old_id} not in rec.get("relations", [])):
                    raise StoreError("잘못된 대체 승인 사건")
                recs[old_id] = dict(recs[old_id], status="superseded")
                recs[rec["id"]] = rec
            else:
                raise StoreError("지원하지 않는 저장소 사건")
        return recs

    def get(self, decision_id):
        rec = self.records().get(decision_id)
        if rec is None:
            raise StoreError("결정 %s 없음" % decision_id)
        return rec

    def _next_id(self, recs):
        nums = [int(ID_RE.match(k).group(1)) for k in recs if ID_RE.match(k)]
        return "D-%03d" % (max(nums, default=0) + 1)

    def supersede(self, target, candidate, reviewer, reason):
        """One event changes both states; original event bytes remain intact."""
        if not all(isinstance(v, str) and v.strip() for v in (reviewer, reason)):
            raise StoreError("승인자와 변경 이유는 공백이 아닌 문자열이어야 함")
        recs = self.records()
        if target not in recs or recs[target].get("status") != "accepted":
            raise StoreError("대체 대상은 현재 accepted 결정이어야 함")
        if validate(recs[target]):
            raise StoreError("대체 대상 결정의 스키마가 손상됨")
        if (not isinstance(candidate, dict) or "id" in candidate or "reviewer" in candidate
                or candidate.get("status") != "proposed"):
            raise StoreError("대체안은 ID와 승인자가 없는 proposed 후보여야 함")
        errors = validate(candidate, skip_required=("id",))
        if errors:
            raise StoreError("대체안 스키마 오류: " + "; ".join(errors))
        rec = copy.deepcopy(candidate)
        relations = rec.setdefault("relations", [])
        for rel in relations:
            if rel["target"] not in recs:
                raise StoreError("관계 대상이 저장소에 없음")
            if rel["type"] == "supersedes" and rel["target"] != target:
                raise StoreError("한 번에 하나의 결정만 대체할 수 있음")
        relation = {"type": "supersedes", "target": target}
        if relation not in relations:
            relations.append(relation)
        rec.update(id=self._next_id(recs), status="accepted", reviewer=reviewer.strip())
        errors = validate(rec)
        if errors:
            raise StoreError("대체 결정 스키마 오류: " + "; ".join(errors))
        event = dict(ev="supersede", seq=len(self.events()) + 1,
                     time=datetime.now().astimezone().isoformat(timespec="seconds"),
                     target=target, record=rec, reviewer=reviewer.strip(), reason=reason.strip())
        self._append_event(event)
        return rec

    def _append_event(self, event):
        """Roll back a failed append (single writer, as in the existing store)."""
        data = (json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8")
        self.dir.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a+b") as f:
            f.seek(0, os.SEEK_END)
            start = f.tell()
            # A legacy last line without LF must not join the new JSON object.
            prefix = b""
            if start:
                f.seek(-1, os.SEEK_END)
                if f.read(1) != b"\n":
                    prefix = b"\n"
            try:
                if f.write(prefix + data) != len(prefix + data):
                    raise OSError("저장소에 일부만 기록됨")
                f.flush()
                os.fsync(f.fileno())
            except OSError:
                f.seek(start)
                f.truncate()
                f.flush()
                raise

    def add(self, candidate, accept=False, reviewer=None):
        """후보를 검사하고 ID를 붙여 저장한다. 저장된 레코드를 돌려준다."""
        if not isinstance(candidate, dict):
            raise StoreError("후보는 JSON 객체여야 함")
        if "id" in candidate:
            raise StoreError("후보에 id가 있음 : ID는 저장소가 붙임")
        if candidate.get("status") != "proposed":
            raise StoreError("후보의 status는 proposed여야 함 (받은 값 %r). 확정은 --accept --reviewer 로만 함"
                             % candidate.get("status"))
        if "reviewer" in candidate:
            raise StoreError("후보에 reviewer가 있음 : 승인자는 --accept --reviewer 로만 남김")
        errs = validate(candidate, skip_required=("id",))
        if errs:
            raise StoreError("후보가 스키마에 맞지 않음:\n  " + "\n  ".join(errs))
        recs = self.records()
        for rel in candidate.get("relations", []):
            if rel["target"] not in recs:
                raise StoreError("relations가 가리키는 %s 가 저장소에 없음" % rel["target"])
        rec = {"schema_version": candidate["schema_version"], "id": self._next_id(recs)}
        rec.update({k: v for k, v in candidate.items() if k != "schema_version"})
        if accept:
            if not reviewer:
                raise StoreError("--accept 에는 --reviewer 가 필요함 (누가 승인했는지 남김)")
            if any(rel["type"] == "supersedes" for rel in candidate.get("relations", [])):
                raise StoreError("대체 승인은 supersede 명령으로 기록할 것")
            rec["status"] = "accepted"
            rec["reviewer"] = reviewer
        errs = validate(rec)
        if errs:
            raise StoreError("저장할 레코드가 스키마에 맞지 않음:\n  " + "\n  ".join(errs))
        ev = {"ev": "add", "seq": len(self.events()) + 1,
              "time": datetime.now().astimezone().isoformat(timespec="seconds"), "record": rec}
        self.dir.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        return rec
