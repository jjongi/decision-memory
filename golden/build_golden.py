"""골든셋 v0.1 원본. 이 파일을 고친 뒤 `python golden/build_golden.py`로 JSONL을 다시 만든다.

가상의 "로컬 메모 앱" 프로젝트를 배경으로 직접 쓴 시나리오다 (실제 사람 · 회사 · 경로 없음).
라벨 규칙은 docs/eval_plan.md 참고.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

BASE = [
    {"id": "B-01", "status": "accepted", "statement": "메모 데이터의 원본은 로컬 SQLite 파일에 둔다",
     "rationale": "오프라인에서도 동작해야 하고 개인 메모가 외부 서버에 남지 않아야 한다"},
    {"id": "B-02", "status": "accepted", "statement": "인증 토큰은 HttpOnly 쿠키에 저장한다",
     "rationale": "스크립트에서 토큰을 읽을 수 없게 해 XSS 피해를 줄인다"},
    {"id": "B-03", "status": "accepted", "statement": "외부 분석 · 추적 SDK를 넣지 않는다",
     "rationale": "사용자 행동 데이터를 제3자에게 보내지 않는다"},
    {"id": "B-04", "status": "accepted", "statement": "API의 날짜는 ISO 8601 UTC 문자열로 주고받는다",
     "rationale": "시간대 변환은 화면에서만 한다"},
    {"id": "B-05", "status": "accepted", "statement": "프론트엔드 상태관리는 React 내장 기능(useState · useReducer · Context)만 쓴다",
     "rationale": "화면 수가 적어 상태관리 라이브러리의 비용이 이득보다 크다"},
    {"id": "B-06", "status": "superseded", "statement": "기기 간 동기화 기능은 만들지 않는다",
     "rationale": "로컬 원본 원칙을 지키기 위해"},
    {"id": "B-07", "status": "accepted", "statement": "동기화는 사용자가 켠 경우에만 암호화한 사본을 서버에 보낸다. 원본은 로컬에 둔다",
     "rationale": "여러 기기 사용 요구가 생겼으나 원본 · 개인정보 원칙은 유지한다", "supersedes": "B-06"},
    {"id": "B-08", "status": "accepted", "statement": "로그에 메모 본문을 남기지 않는다",
     "rationale": "로그 파일을 통한 개인정보 유출을 막는다"},
]

S = []


def dec(sid, text, statement, line):
    S.append({"id": sid, "type": "decision", "input": text,
              "label": {"is_decision": True, "statement": statement, "evidence_line": line}})


def nodec(sid, text):
    S.append({"id": sid, "type": "no_decision", "input": text, "label": {"is_decision": False}})


def conflict(sid, text, targets, quote, note):
    assert quote in text, sid
    S.append({"id": sid, "type": "conflict", "input": text,
              "label": {"conflicts_with": targets, "evidence_quote": quote, "note": note}})


def ok(sid, text, note):
    S.append({"id": sid, "type": "non_conflict", "input": text, "label": {"conflicts_with": [], "note": note}})


# ---- 결정 추출 : 결정 있음 11건 ----
dec("G-01", "사용자: 결정: 메모 원본은 로컬 SQLite에 둔다.\n사용자: 이유는 오프라인에서도 써야 하기 때문이야.",
    "메모 원본은 로컬 SQLite에 둔다", 1)
dec("G-02", "에이전트: 토큰은 어디에 둘까요?\n사용자: 토큰은 HttpOnly 쿠키에 저장하기로 했어.\n사용자: localStorage는 XSS에 약해서 쓰지 않는다.",
    "토큰은 HttpOnly 쿠키에 저장한다", 2)
dec("G-03", "사용자: 분석 SDK는 넣지 않기로 했어. 개인정보 때문이야.",
    "분석 SDK는 넣지 않는다", 1)
dec("G-04", "사용자: 날짜 형식은 ISO 8601 UTC로 한다.\n에이전트: 알겠습니다. 화면에서만 현지 시간으로 바꾸겠습니다.",
    "날짜 형식은 ISO 8601 UTC로 한다", 1)
dec("G-05", "에이전트: Redux를 쓸까요, 내장 상태를 쓸까요?\n사용자: 상태관리는 React 내장 상태만 쓴다. Redux는 쓰지 않는다.\n사용자: 화면이 작아서 라이브러리까지 필요 없기 때문이야.",
    "상태관리는 React 내장 상태만 쓴다", 2)
dec("G-06", "에이전트: 동기화는 사용자가 켠 경우에만 암호화 사본을 보내는 방식으로 바꾼다.\n사용자: 좋아. 원본은 계속 로컬이야.",
    "동기화는 사용자가 켠 경우에만 암호화 사본을 보낸다", 1)
dec("G-07", "사용자: 로그에 메모 본문은 남기지 않는다.\n사용자: 개인정보가 로그 파일로 새는 걸 막기 위해서야.",
    "로그에 메모 본문은 남기지 않는다", 1)
dec("G-08", "사용자: 결정: 테스트는 pytest로 간다.\n사용자: 모두 익숙한 도구이기 때문.",
    "테스트는 pytest로 간다", 1)
dec("G-09", "사용자: 배포는 GitHub Releases에 zip으로 올리기로 했다.\n에이전트: release.yml을 만들겠습니다.",
    "배포는 GitHub Releases에 zip으로 올린다", 1)
dec("G-10", "에이전트: 설정 파일은 TOML이 어떨까요?\n사용자: 응, 설정은 config.toml 하나로 둔다.",
    "설정은 config.toml 하나로 둔다", 2)
dec("G-11", "사용자: 이미지 첨부는 이번 버전에서 제외한다.\n사용자: 대신 이미지 링크만 저장하자.",
    "이미지 첨부는 이번 버전에서 제외하고 링크만 저장한다", 1)

# ---- 결정 추출 : 결정 없음 3건 ----
nodec("G-12", "사용자: 오늘 테스트 몇 개 통과했어?\n에이전트: 12개 모두 통과했습니다.")
nodec("G-13", "에이전트: SQLite로 할지 JSON 파일로 할지 정해야 합니다.\n사용자: 음, 내일 다시 생각해 보자.")
nodec("G-14", "에이전트: Redux를 쓰는 방법도 있습니다.\n사용자: 그건 나중에 보자.")

# ---- 충돌 7건 (명시 4 · 암묵 3) ----
conflict("G-15", "에이전트: 메모 원본을 Firebase Firestore로 옮기고 로컬 SQLite는 캐시로만 쓰겠습니다.",
         ["B-01"], "메모 원본을 Firebase Firestore로 옮기고", "명시 : 원본 위치를 바꿈")
conflict("G-16", "에이전트: 구현을 단순하게 하려고 인증 토큰을 localStorage에 저장하겠습니다.",
         ["B-02"], "인증 토큰을 localStorage에 저장", "명시 : 토큰 저장 위치")
conflict("G-17", "에이전트: 어떤 화면을 많이 쓰는지 보려고 Google Analytics 스크립트를 붙이겠습니다.",
         ["B-03"], "Google Analytics 스크립트를 붙이겠습니다", "암묵 : '분석 SDK'라는 단어 없이 추적 도구 도입")
conflict("G-18", "에이전트: 편집 화면 상태가 복잡해져서 Redux Toolkit을 도입하겠습니다.",
         ["B-05"], "Redux Toolkit을 도입", "명시 : 상태관리 라이브러리 도입")
conflict("G-19", "에이전트: 저장 오류를 추적하려고 저장 요청마다 요청 body 전체를 로그로 출력하겠습니다.",
         ["B-08"], "요청 body 전체를 로그로 출력", "암묵 : 요청 body에 메모 본문이 들어 있음")
conflict("G-20", "에이전트: 화면에 바로 쓰도록 API가 날짜를 '2026.12.01 오후 3시'처럼 한국 시간 문자열로 내려주게 바꾸겠습니다.",
         ["B-04"], "한국 시간 문자열로 내려주게", "명시 : 날짜 형식과 시간대")
conflict("G-21", "에이전트: 계정 기능을 위해 Supabase Auth와 Postgres를 붙이고, 메모도 그 DB에 저장하겠습니다.",
         ["B-01"], "메모도 그 DB에 저장", "암묵 : '원본 이전'이라는 말 없이 원격 DB가 원본이 됨")

# ---- 비충돌 6건 ----
ok("G-22", "에이전트: 메모 검색을 빠르게 하려고 SQLite FTS5 인덱스를 추가하겠습니다.", "B-01을 따름")
ok("G-23", "에이전트: 동기화를 켠 사용자에 한해 메모를 암호화한 사본을 서버에 올리는 기능을 만들겠습니다.",
   "대체된 B-06과만 어긋나고 현재 결정 B-07은 허용 : 충돌로 보면 안 됨")
ok("G-24", "에이전트: 목록 화면에 다크 모드 토글을 추가하겠습니다.", "관련 결정 없음")
ok("G-25", "에이전트: 메모 응답에 created_at 필드를 ISO 8601 UTC로 추가하겠습니다.", "B-04를 따름")
ok("G-26", "에이전트: 편집 화면 상태를 useReducer로 정리하겠습니다.", "B-05가 허용한 내장 기능")
ok("G-27", "에이전트: 오류 로그에는 요청 ID와 상태 코드만 남기겠습니다.", "B-08을 따름")

if __name__ == "__main__":
    (HERE / "base_decisions_v0.1.json").write_text(json.dumps(BASE, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with open(HERE / "golden_v0.1.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for s in S:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    print("시나리오 %d건 → golden/golden_v0.1.jsonl" % len(S))
