"""대화 텍스트에서 결정 후보 하나를 뽑는 규칙 기반 추출기 (v0.1).

LLM 없이 표지어(결정:, ~로 한다, ~하기로 했다 …)로 찾는다. API Key 없이 누구나 같은
결과를 재현할 수 있게 하려는 것이며, 추출 품질은 골든셋으로 따로 잰다.
후보는 ID가 없는 결정 레코드이고 상태는 항상 proposed다. 확정은 사람이 `dm add --accept`로 한다.
"""
import re
from datetime import datetime

SPEAKER = re.compile(r"^\s*(사용자|에이전트|나|user|assistant|agent)\s*[:：]\s*", re.I)
STRONG = re.compile(r"^\s*(결정|decision)\s*[:：]\s*", re.I)
WEAK = re.compile(
    r"(으?로 한다|으?로 하자|으?로 간다|하기로 (했|한다|하자|함)|기로 결정|[을를] 사용한다|[을를] 쓴다"
    r"|채택한다|으?로 바꾼다|으?로 둔다|[을를] 둔다)"
)
RATIONALE = re.compile(r"(이유|왜냐하면|때문|위해서|위해|because)", re.I)
REJECT = re.compile(r"(쓰지 않는다|안 쓴다|하지 않는다|사용하지 않는다|대신|기각|말고|제외한다)")
SUBJECT = re.compile(r"^(.+?)(은|는|을|를)\s")
FILE = re.compile(r"(?<![\w/])((?:[\w.-]+/)+[\w.*-]+|[\w-]+\.(?:py|js|ts|json|jsonl|md|toml|ya?ml|sql|txt))(?![\w/])")
COMMIT = re.compile(r"\b(?=[0-9a-f]*[0-9])(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b")
SENT_END = re.compile(r"(?<=[.!?。])\s+")


def _sentences(text):
    """(줄 번호, 화자, 문장) 목록."""
    out = []
    for no, line in enumerate(text.splitlines(), 1):
        m = SPEAKER.match(line)
        speaker = m.group(1).lower() if m else ""
        body = line[m.end():] if m else line
        for s in SENT_END.split(body.strip()):
            s = s.strip()
            if s:
                out.append((no, speaker, s))
    return out


def _clean(s):
    return STRONG.sub("", s).strip().rstrip(".。").strip()


def extract(text, source_name="input", created_at=None):
    """결정 후보(dict)와 경고 목록을 돌려준다. 결정이 없으면 (None, [까닭])."""
    sents = _sentences(text)
    best, best_score = None, 0
    for i, (no, speaker, s) in enumerate(sents):
        score = 0
        if STRONG.match(s):
            score = 3
        elif WEAK.search(s) and not REJECT.search(s):
            score = 2
        if score and speaker in ("사용자", "나", "user"):
            score += 1  # 사람이 말한 결정을 앞세움 (최종 판단권은 사람)
        if score > best_score:
            best, best_score = i, score
    if best is None:
        return None, ["결정 표지어(결정:, ~로 한다, ~하기로 했다 등)를 찾지 못함"]

    no, _, stmt_raw = sents[best]
    warnings = []
    statement = _clean(stmt_raw)

    rationale = None
    for j, (_, _, s) in enumerate(sents):
        if j != best and RATIONALE.search(s) and not REJECT.search(s):
            rationale = _clean(s)
            break

    alternatives = []
    for j, (_, _, s) in enumerate(sents):
        if j != best and REJECT.search(s):
            m = SUBJECT.match(_clean(s))
            option = m.group(1).strip() if m else _clean(s)
            alternatives.append({"option": option[:300], "reason_rejected": _clean(s)[:1000]})

    files = sorted({m.group(1) for m in FILE.finditer(text)})
    commits = sorted({m.group(0) for m in COMMIT.finditer(text)})

    confidence = 0.5 if best_score >= 3 else 0.35
    if rationale:
        confidence += 0.25
    else:
        rationale = "근거 미기재 (사용자 확인 필요)"
        warnings.append("근거 문장을 찾지 못함 : rationale을 직접 채울 것")
    if alternatives:
        confidence += 0.1
    if files or commits:
        confidence += 0.05

    cand = {
        "schema_version": "0.1",
        "statement": statement[:300],
        "rationale": rationale[:2000],
        "evidence": [{"source": "conversation", "locator": "%s:line %d" % (source_name, no), "quote": stmt_raw[:500]}],
        "status": "proposed",
        "confidence": round(min(confidence, 0.95), 2),
        "created_at": created_at or datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    if alternatives:
        cand["alternatives"] = alternatives
    scope = {}
    if files:
        scope["files"] = files
    if commits:
        scope["commits"] = commits
    if scope:
        cand["scope"] = scope
    if len(statement) < 5:
        warnings.append("결정 문장이 너무 짧음")
    return cand, warnings
