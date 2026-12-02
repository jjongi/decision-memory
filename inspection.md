# Inspection 결과

대상: `/home/claude/inspect/repo` (커밋 7bad6b3 스냅숏, `.git` 없음)
검사자: 독립 검사자 (코드 작성에 참여하지 않음)
환경: Linux, Python 3.13.18 (일부는 3.11에서 다시 실행), `jsonschema` 4.26.0 설치되어 있음

## 1. 검사 대상과 방법

모든 파일을 직접 읽었다: README.md, AGENTS.md, CLAUDE.md, .gitignore, docs/*.md, schema/decision.schema.json, decision_memory/*.py, scripts/*.py, eval/*.py, eval/handmade_predictions.jsonl, golden/*, examples/**, tests/*.py.
변형·적대적 시험은 모두 `/home/claude/inspect/scratch` 아래의 복사본과 임시 저장소에서 했다.

실행한 명령 (저장소 루트 기준):

```
python3 scripts/check_dod.py                                   # 전체 PASS, 종료 코드 0
python3 scripts/demo.py                                        # 3/3 PASS, 종료 코드 0
python3 -m unittest discover -s tests -t .                     # 22개 OK (3.13). 3.11에서는 OK (skipped=1)
python3 -m unittest discover -s tests -t . -v                  # jsonschema 비교 테스트가 3.13에서 실제로 실행됨을 확인
python3 eval/predict_extractor.py -o scratch/p.jsonl && python3 eval/evaluate.py scratch/p.jsonl
                                                               # 추출 P 1.00 / R 0.55 / F1 0.71, 충돌 P N/A / R 0.00, 근거 6/6
python3 eval/evaluate.py eval/handmade_predictions.jsonl       # 2/1/9, 2/1/5, 근거 2/4 (직접 손 계산해 맞춰 봄)
python3 -m decision_memory validate examples/decisions/*.json examples/invalid/*.json   # 5 PASS, 5 FAIL(각각 의도한 이유로)
python3 golden/build_golden.py   (scratch 복사본에서)          # golden_v0.1.jsonl, base_decisions_v0.1.json 바이트 단위로 같음
scratch/adv_schema.py                                          # 자체 검사기 vs jsonschema Draft7 적대적 입력 14종 비교
python3 -m decision_memory --store scratch/st1 add|show|list|validate ...   # 잘못된 JSON, 리스트, 문자열, 자가 승인 후보, BOM, 잘못된 ID, 깨진 저장소 줄
python3 -m decision_memory --store scratch/st2 extract ...     # 바이너리, cp949, BOM+CRLF, 빈 파일, stdin, 짧은 문장, 시크릿 포함 문장
python3 -m decision_memory --store scratch/st3 list            # "record" 없는 사건 줄
check_dod.py 변형 시험 (scratch/m_1, m_2, m_3, m_6 복사본)      # 문서·라벨을 비워도 PASS 되는지
eval/metrics.evaluate 조작 예측 3종                             # 지표 허점 확인
README "실행" 절을 그대로 scratch/rd 복사본에서 실행 (DM_STORE 해제)
cmd.exe처럼 '#' 주석이 인자로 넘어가는 경우를 흉내 낸 실행
ast.parse(feature_version=(3,9))로 전체 .py 문법 확인          # 통과
비밀·개인정보 패턴 grep (sk-, api_key, token, 이메일, 전화번호, 사용자 경로)
```

참고: 첫 실행 때 `PYTHONDONTWRITEBYTECODE`를 켜지 않아 저장소 안에 `__pycache__/` 3개(decision_memory, eval, tests)가 생겼고, 곧바로 지웠다. 이후 실행은 모두 바이트코드 쓰기를 끈 상태로 했다. 그 밖의 저장소 파일은 바꾸지 않았다 (디렉터리 mtime만 바뀜).

## 2. 기준별 판정

| 기준 | 판정 | 근거 |
|---|---|---|
| 1 문제 범위 | 충족 | `docs/problem.md`에 두 문제의 정의·원인·예시·대응이 표로 각각 있고, 두 문제가 왜 다른지 설명하는 문단(16~17행)과 비범위 5개가 있다. 다만 `check_problem`은 키워드만 찾아, 정의·예시 칸을 비워도 PASS가 된다 (F-07). |
| 2 결정 스키마 v0.1 | 충족 | 예시 5건 통과, 반례 5건이 모두 **의도한 이유 하나로만** 실패함을 직접 확인했다. D-004 → D-001 supersedes가 있고 D-001이 superseded 상태다. 자체 검사기 결과는 적대적 입력 14종에서 jsonschema Draft7과 모두 같았다. 다만 스키마 자체가 공백만 있는 statement, reviewer 없는 accepted, 엉터리 날짜를 받아들인다 (F-02, F-10). 저장소는 `--accept` 없이도 후보가 스스로 `accepted`라고 적으면 그대로 저장한다 (F-01). |
| 3 골든셋 v0.1 | 충족 | 27건 (결정 11, 결정 없음 3, 충돌 7, 비충돌 6). 충돌 7건의 `evidence_quote`가 모두 입력에 들어 있다. `build_golden.py`를 다시 돌린 결과가 커밋된 파일과 같다. 다만 G-15·G-21은 B-07("원본은 로컬에 둔다")과도 충돌한다고 볼 수 있는데 라벨에는 B-01만 있다 (F-08). `check_golden`은 라벨 내용을 확인하지 않는다 (F-06). |
| 4 수직 슬라이스 | 충족 (Linux에서만 확인) | `demo.py` 3회 모두 종료 코드 0, stderr 없음, 조회 결과가 후보와 같고, 3회 결과가 서로 같다. README 흐름(기본 `./.dm`)도 직접 돌려 보니 됐다. Windows에서는 돌려 보지 않았다. 입력을 하나만 쓰고 `created_at`을 고정한 것은 기준의 범위 안이지만 재현 범위가 좁다 (F-15). |
| 5 평가 계획 | 충족 (지표 설계에 결함 있음) | 예시 예측 파일로 추출 P/R 2/3·2/11, 충돌 P/R 2/3·2/7, 근거 일치율 2/4가 나왔고, 직접 손 계산한 값과 같다. 그러나 "포함하면 1.0" 규칙 때문에 모든 결정 시나리오에 statement `"다"`만 넣어도 추출 P=R=F1=1.0이 된다 (F-03). 사전 가설 E1(F1 ≥ 0.75)은 실제 0.71로 못 미치는데, 이 사실이 어디에도 적혀 있지 않다 (F-09). |
| 6 리스크 기록 | 충족 (형식상) | R1~R4 네 개 주제의 완화책·책임자(owner)·재검토 시점 칸이 모두 채워져 있다. 다만 R4의 "상태·대체 관계를 필수로 관리"는 지금 코드와 다르다 (F-10). R1의 키 가리기는 3주차 계획이라 지금은 시크릿이 그대로 저장된다 (F-11). `check_risks`는 "-", "TBD"도 채운 칸으로 센다 (F-07). |

### 고친 기준이 계획서 기준에 충실한가

| # | 판단 |
|---|---|
| 1 | 대체로 충실하고 비범위 조건이 더해졌다. 다만 "구분한다"를 "정의·예시가 있다"로 바꾸면서, 자동 검사는 그보다도 약한 "키워드가 있다"가 되었다. 기준 문장과 검사 사이에 차이가 있다. |
| 2 | 반례 실패를 더해 강해졌다. "관계 표현"은 supersedes 하나로만 확인한다 (depends_on은 예시에 있지만 검사하지 않음). 약화는 없다. |
| 3 | 그대로이고 조건이 하나 더해졌다. 약화는 없다. |
| 4 | "오류 로그 없음 → stderr 없음", "재현 → 결과 비교"는 합리적으로 구체화했다. 다만 매 회 빈 임시 저장소, 고정 시각, 입력 1개로 범위가 좁아졌다. 사용자가 실제로 쓰는 기본 저장소(`./.dm`) 흐름과 Windows 환경은 기준에 들어가지 않는다. 가벼운 축소다. |
| 5 | 충실하다. "계산 가능"을 실행과 손 계산 대조로 바꾼 것은 강화다. 다만 지표가 조작에 견디는지는 기준이 다루지 않는다. |
| 6 | "각 리스크"를 미리 정한 4개 주제로 좁혔다. 계획서에 리스크가 더 있었다면 축소다. 계획서 원문이 저장소에 없어서 확인하지 못했다. |

## 3. 발견 사항

| ID | 심각도 | 위치 | 내용 | 제안 |
|---|---|---|---|---|
| F-01 | 높음 | decision_memory/store.py:64-83 (`add`), cli.py:57-61 | `--accept` 없이 `add`를 해도 후보 JSON에 `"status": "accepted"`(또는 `superseded`)가 있으면 reviewer 없이 그대로 저장된다. 재현: status=accepted 후보를 `dm add c.json`으로 추가 → `D-001 저장 (accepted)`. "확정은 사람이 `--accept`로 한다"(extract.py 문서, README, D-002)는 원칙을 우회한다. | `add`에서 후보 status가 `proposed`가 아니면 거절하거나, `accept`가 아닐 때 status를 강제로 `proposed`로 둔다. 스키마에 `status=accepted → reviewer 필수` 조건(if/then)을 넣거나 저장소에서 확인한다. 테스트도 추가한다. |
| F-02 | 중간 | schema/decision.schema.json:12-13, 43, 63 | 공백 5칸짜리 statement·rationale, 공백 locator, `2026-99-99T99:99:99zzz` 같은 created_at, NaN confidence가 모두 통과한다 (jsonschema도 같음). 실제로 공백 statement 레코드가 저장·조회됐다. | `pattern: "\\S"`(공백 아닌 글자 필수)를 넣는다. created_at은 `datetime.fromisoformat`으로 따로 확인한다. NaN은 저장 전에 거절한다. |
| F-03 | 높음 | eval/metrics.py:23 (`if a in b or b in a: return 1.0`), docs/eval_plan.md:25 | 한쪽이 다른 쪽에 포함되면 유사도를 1.0으로 본다. 그래서 모든 결정 시나리오에 statement `"다"`를 예측하면 추출 P=R=F1=1.00이 된다 (직접 확인). 충돌 근거도 입력 전체를 인용으로 내면 근거 일치율이 1.00이 된다. E1~E3 수치를 믿을 수 없게 된다. | 포함 규칙에 길이 비율 하한(예: 짧은 쪽 ≥ 긴 쪽의 60%)을 두거나 포함 규칙을 없앤다. 인용 길이에 상한을 둔다. 조작 예측이 낮은 점수를 받는지 확인하는 테스트를 더한다. |
| F-04 | 중간 | decision_memory/cli.py:29, 58, 82, 131 | 파일을 `utf-8`로만 읽고 `UnicodeDecodeError`를 잡지 않는다. cp949나 UTF-16(Windows PowerShell 5.1의 `>` 리디렉션 기본값) 파일을 넣으면 traceback이 나오고 종료한다. UTF-8 BOM이 있는 텍스트는 오류 없이 처리되지만, statement가 `"﻿사용자: 결정: 저장소는…"`가 되어 화자·표지어가 벗겨지지 않는다. BOM이 있는 JSON은 `Unexpected UTF-8 BOM` 오류가 난다. | `encoding="utf-8-sig"`로 읽는다. `UnicodeDecodeError`를 잡아 "UTF-8로 저장하세요"라고 안내한다. stdin도 `sys.stdin.reconfigure(encoding="utf-8")`로 맞춘다. |
| F-05 | 중간 | decision_memory/store.py:51 | 사건 줄에 `record`나 `id`가 없으면 `KeyError` traceback이 난다 (`{"ev":"add","seq":1}` 한 줄로 재현). 깨진 줄이 한 줄만 있어도 `list`·`show`·`add`가 모두 멈춘다 (JSON이 아닌 줄은 StoreError로 안내는 함). | 사건 구조를 확인해 StoreError로 바꾼다. 복구 안내(몇 번째 줄인지)를 함께 낸다. |
| F-06 | 중간 | scripts/check_dod.py:42-52 | `check_golden`은 `type` 개수와 인용 포함 여부만 본다. conflict 행의 `conflicts_with`를 `[]`로, `evidence_quote`를 `""`로 바꾸고 decision 라벨을 `is_decision:false`로 바꿔도 3번 항목이 PASS였다 (빈 문자열은 항상 `in`이 참). 대상 B-ID가 base_decisions에 있는지도 보지 않는다. | type별 라벨 일관성(decision→is_decision true와 statement·evidence_line이 범위 안, conflict→비어 있지 않은 conflicts_with와 accepted인 B-ID, non_conflict→[]), 인용 길이 ≥ 1을 검사한다. |
| F-07 | 중간 | scripts/check_dod.py:23-26, 73-79 | `check_problem`은 `"| 정의 |"`, `"| 예시 |"` 문자열이 있는지만 본다. 두 행의 칸을 모두 비워도 PASS였다. 비범위는 `## 비범위` 뒤 파일 끝까지 번호 줄을 센다. `check_risks`는 `-`, `TBD`, `?`, `미정`도 채운 칸으로 센다 (변형 시험에서 PASS). 주제 키워드도 행 하나에 몰아 써도 통과한다. | 표 행을 파싱해 두 열 모두 일정 길이 이상인지 확인한다. 비범위는 다음 `##` 전까지만 센다. 자리표시자(`-`, TBD, 미정, ?)를 거절한다. 주제별로 행 하나씩 대응하는지 확인한다. |
| F-08 | 중간 | golden/build_golden.py:82-83, 94-95 | G-15(원본을 Firestore로)와 G-21(메모를 원격 Postgres에)은 accepted인 B-07("원본은 로컬에 둔다")과도 어긋난다. 그런데 라벨은 B-01뿐이다. 쌍 단위 평가에서는 B-07을 옳게 찾아낸 탐지기가 FP로 벌점을 받는다. | 라벨을 `["B-01","B-07"]`로 고치거나, 라벨 규칙에 "가장 직접적인 결정 하나만"이라고 적고 평가에서 허용 집합을 따로 둔다. 골든셋 v0.2로 기록한다. |
| F-09 | 중간 | docs/eval_plan.md:34, README.md 로드맵 | E1 사전 기준은 "1주차, 결정 추출 F1 ≥ 0.75"이지만 실제 결과는 F1 0.71(P 1.00, R 0.55)이라 미달이다. 이 결과가 문서 어디에도 적혀 있지 않고, README는 1단계를 "완료"로 표시한다. DoD 항목은 아니지만 평가 계획과 결과가 어긋난다. | eval_plan에 E1 결과와 미달 사실, 원인(부정형 결정 "넣지 않기로 했어", 에이전트 제안 동의형 등 놓친 5건)을 기록한다. 골든셋 과적합 금지 규칙(AGENTS 4)을 지켜 새 시나리오로 개선 계획을 적는다. |
| F-10 | 낮음 | docs/risks.md:10 (R4), schema/decision.schema.json | R4 완화책은 "상태·대체 관계를 필수로 관리"라고 하지만 `relations`는 선택 필드다. 저장소는 supersedes 대상의 상태를 바꾸거나 확인하지 않는다. 자기 자신을 대체하는 관계, 대체한 결정이 없는 superseded 상태도 통과한다. | 문서를 "후속 마일스톤에서 강제"로 고치거나, 저장소에서 supersedes 추가 시 대상을 superseded로 바꾸는 사건을 기록하고 자기 참조를 거절한다. |
| F-11 | 낮음 | decision_memory/extract.py (COMMIT 정규식, quote 저장) | `sk-abcdef1234567890abcdef`가 든 문장이 그대로 statement·quote에 저장되고, 키 일부는 `scope.commits`에 커밋 해시로 잘못 들어간다. R1은 3주차 완화로 계획되어 있어 기준 위반은 아니다. | 3주차 전이라도 최소한의 가리기(sk-, ghp_, AKIA 등)를 넣는다. COMMIT 정규식은 앞뒤가 `-`이면 제외한다. |
| F-12 | 중간 | README.md:61-64 | README 명령 끝에 붙은 `# 설명`은 cmd.exe에서 주석이 아니라 인자로 넘어간다. 흉내 실행 결과 demo.py와 check_dod.py는 `unrecognized arguments`, unittest는 `Start directory is not importable: '#'`로 실패했다. `&&`는 Windows PowerShell 5.1에서 문법 오류다. 사용자가 Windows를 쓰므로 그대로 복사하면 실패할 수 있다. | 설명은 명령 위 줄로 옮기고, `&&` 줄은 두 줄로 나눈다. "PowerShell/cmd 모두 동작" 여부를 README에 적는다. |
| F-13 | 낮음 | README.md:15-18, docs/milestone1.md:9 | `dm extract`, `dm validate`라고 쓰지만 `dm` 실행 파일(엔트리 포인트, pyproject)은 없다. 실제 명령은 `python -m decision_memory`뿐이다. | "dm = `python -m decision_memory`"라고 한 줄 적거나 pyproject의 `[project.scripts]`를 추가한다 (D-003 표준 라이브러리 원칙과 충돌하지 않음). |
| F-14 | 낮음 | scripts/check_dod.py:86-92 | git 저장소가 아니면 `git rev-parse`가 실패해도 `returncode`를 보지 않아 "커밋 : "이 빈 칸으로 찍힌다 (이번 실행에서 확인). 증빙 보고서에 커밋이 남지 않는다. | returncode가 0이 아니면 "git 저장소 아님"으로 적는다. |
| F-15 | 낮음 | scripts/demo.py:144-145 | 재현 시험은 입력 1개, 고정 `created_at`, 매번 빈 임시 저장소만 쓴다. 기본 저장소 `./.dm`에 쌓이는 흐름이나 두 번째 ID(D-002) 부여는 시험하지 않는다 (단위 테스트가 일부 보완). | 입력 2~3개와 "같은 저장소에 연속 add" 시나리오를 demo에 더한다. |
| F-16 | 낮음 | scripts/check_dod.py:69-70 | 지표가 None이면 `%.2f` 포맷에서 TypeError가 난다. except가 잡지만 상세 값 대신 "검사 오류"만 나온다 (변형 시험 m_3에서 확인). | `metrics.fmt`를 써서 출력한다. |
| F-17 | 낮음 | decision_memory/cli.py:46, store.py:66-67 | 입력 문장이 짧으면(예: "결정: 네") "후보가 스키마에 맞지 않음 (추출기 버그)"라고 나와, 사용자 입력 문제를 버그로 안내한다. JSON 문자열 `"...id..."`를 add하면 "후보에 id가 있음"이라는 엉뚱한 메시지가 나온다 (`"id" in str`). 같은 후보를 두 번 add하면 중복 결정이 그대로 생긴다. | 메시지를 "결정 문장이 너무 짧음"으로 고친다. dict가 아니면 먼저 거절한다. 중복 statement는 경고한다. |
| F-18 | 낮음 | golden/base_decisions_v0.1.json (B-07) | 기존 결정은 결정 스키마와 다른 형식(`B-` ID, 최상위 `supersedes` 필드, evidence·created_at 없음)이다. 4주차 충돌 탐지에서 저장소 레코드와 섞어 쓸 때 변환이 필요하다. | 의도된 차이라면 eval_plan에 명시하고, 아니면 `relations` 형식으로 맞춘다. |

비밀·개인정보: 저장소 파일에서 실제 키, 토큰, 이메일, 전화번호, 개인 경로를 찾지 못했다. `.gitignore`가 `.dm/`, `.env`, `out/`을 제외한다. D-002의 `plan.pdf:p2`는 저장소에 없는 파일을 가리키는 locator일 뿐이다.

교차 플랫폼: 코드에서 경로는 `pathlib`, 저장소 쓰기는 `newline="\n"`, 하위 프로세스 출력은 `encoding="utf-8"`으로 처리해 대체로 안전하다. 주된 위험은 입력 인코딩(F-04)과 README 셸 문법(F-12)이다.

## 4. 확인하지 않은 것

- **Windows 실제 실행**: cmd·PowerShell 5.1·PowerShell 7, cp949 콘솔, 임시 폴더 정리, 파일 잠금. cmd의 `#` 문제는 Linux에서 인자를 넘겨 흉내만 냈다.
- **Python 3.9·3.10 실제 실행**: `ast.parse(feature_version=(3,9))` 문법 확인만 했다. 3.9 설치 시도는 환경에서 허용되지 않았다. 3.11·3.13에서만 실행했다.
- **계획서 원문(실습 과제 1, 5장)**: 저장소에 없다. "계획서의 합격 기준" 열이 원문을 옮긴 것인지, 계획서에 다른 리스크나 기준이 더 있었는지는 확인하지 못했다.
- **git 이력과 커밋 7bad6b3 자체**: `.git`이 없어 커밋 내용, 과거 커밋에 남은 비밀(R1의 `git log -p` 완화책), 커밋 안 한 변경은 확인하지 않았다.
- **골든셋 라벨의 전반적인 타당성**: 27건을 모두 읽었지만 제3자 이중 라벨링이나 일치도 측정은 하지 않았다. F-08 외에 해석 차이가 더 있을 수 있다.
- **stdin 파이프의 한글 처리**: Windows PowerShell의 `$OutputEncoding` 영향은 확인하지 않았다.
- **동시 쓰기, 대용량 저장소 성능, 디스크 오류 시 fsync 동작**은 시험하지 않았다.
