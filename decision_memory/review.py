"""Conservative, deterministic review rules; warnings never approve or block."""
import re


class ReviewError(Exception):
    pass


def has(pattern, text):
    return bool(re.search(pattern, text, re.I))


def profile(statement):
    rules = []
    if has(r"표준\s*라이브러리만", statement):
        rules.append("dependencies")
    if has(r"자동.*(?:막지|차단하지|차단.*금지)", statement):
        rules.append("blocking")
    if has(r"저장소|원장|결정.*저장", statement):
        if has(r"jsonl", statement):
            rules.append("storage_jsonl")
        elif has(r"sqlite", statement):
            rules.append("storage_sqlite")
    return rules


def match_rule(rule, text):
    if rule == "dependencies":
        related = has(r"패키지|의존성|라이브러리|pip\s+install", text)
        conflict = has(r"(?:외부|서드파티).*(?:패키지|의존성|라이브러리).*(?:설치|추가|도입)|pip\s+install\s+\w", text)
    elif rule == "blocking":
        related = has(r"차단|자동.*막", text)
        conflict = has(r"충돌.*자동.*(?:차단|막)|자동.*(?:차단|막).*충돌", text)
    else:
        related = has(r"저장소|원장|결정.*저장", text)
        other = r"sqlite|postgresql|mysql|firestore" if rule == "storage_jsonl" else r"jsonl|postgresql|mysql|firestore"
        conflict = related and has(other, text) and has(r"바꾸|바꿉|전환|옮기|이전|대체", text)
    return related, conflict


def review(proposal, records, source, locator):
    if not proposal.strip():
        raise ReviewError("제안이 비어 있음")
    if source not in ("dm", "ledger"):
        raise ReviewError("알 수 없는 결정 출처")
    active_status = "accepted" if source == "dm" else "유효"
    findings, unsupported, checked = [], [], 0
    for rec in records:
        if not isinstance(rec, dict):
            raise ReviewError("결정은 객체여야 함")
        if rec.get("status") != active_status:
            continue
        statement = rec.get("statement") if source == "dm" else rec.get("title")
        if not isinstance(statement, str) or not isinstance(rec.get("id"), str):
            raise ReviewError("결정 ID 또는 문장이 올바르지 않음")
        rules = profile(statement)
        checked += 1
        if not rules:
            unsupported.append(rec["id"])
            continue
        for line_no, line in enumerate(proposal.split("\n"), 1):
            # Keep the exact original clause for verifiable evidence.
            for part in re.split(r"[.!?。;]+", line):
                quote = part.strip()
                if not quote:
                    continue
                for rule in rules:
                    related, conflict = match_rule(rule, quote)
                    if not related:
                        continue
                    # Clear negation of the proposed action is not a violation.
                    negative = has(r"(?:설치|추가|도입|전환|이전|대체|차단|사용|바꾸|옮기).{0,8}(?:하지\s*(?:않|말)|금지|않겠|안\s*함)|(?:설치|추가|차단|사용)하지\s*말", quote)
                    if negative:
                        continue
                    ambiguous = has(r"만약|라면|다면|경우|인용|예시|예를|[\"'“”‘’]|[?？]|검토|어떨까|안\s*(?:한|할|하|함)|않|말자|금지", quote + ("?" if "?" in line else ""))
                    intent = has(r"하자|한다|합니다|하겠|합시다|바꾸자|바꾼다|옮기자|옮긴다|설치해|추가해|도입해|전환해|차단해", quote)
                    # Scope cannot be inferred safely from arbitrary natural language.
                    explicit_scope = bool(rec.get("scope", {}).get("files")) if source == "dm" else bool(rec.get("files"))
                    scoped_text = has(r"테스트|실험|다른\s*프로젝트|첫\s*마일스톤|이번\s*마일스톤|v\d", statement + " " + quote)
                    candidate = conflict and intent and not (ambiguous or explicit_scope or scoped_text)
                    findings.append({
                        "decision_id": rec["id"], "source": source,
                        "source_locator": locator, "status": rec["status"],
                        "statement": statement,
                        "rationale": rec.get("rationale") if source == "dm" else rec.get("fields", {}).get("이유"),
                        "decision_evidence": rec.get("evidence", []) if source == "dm" else rec.get("source_events", []),
                        "proposal_quote": quote, "proposal_line": line_no,
                        "rule": rule, "result": "conflict_candidate" if candidate else "needs_review",
                        "confidence": "high" if candidate else "medium",
                        "reason": "같은 주제의 명시적 변경·위반 표현" if candidate else "관련 표현이 있으나 문맥·부정·조건·범위를 사람이 확인해야 함",
                    })
    result = "conflict_candidate" if any(f["result"] == "conflict_candidate" for f in findings) else "needs_review" if findings else "no_detection"
    return {"result": result, "source": source, "checked_decisions": checked,
            "unsupported_decision_ids": unsupported, "findings": findings,
            "notice": "규칙 기반 검토이며 탐지 없음은 충돌 없음의 보증이 아님. 최종 판단은 사람이 함."}
