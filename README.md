# Decision Memory

LLM 코딩 에이전트와 오래 작업할 때, **이미 승인한 설계 결정을 잊고 뒤집는 문제**를 막기 위한 도구입니다.
결정을 "결정 · 근거 · 대안 · 영향 범위 · 증거 · 상태" 단위로 기록하고, 이후 새 제안이 그 결정과 어긋나면 근거와 함께 알려 주는 것이 목표입니다.

> 현재 단계 : **첫 마일스톤 (v0.1)**. 결정 기록 · 저장 · 조회와 평가 기반, Ledger 읽기 전용 연동과 규칙 기반 충돌 검토를 구현했습니다.
> 대체 승인과 새 세션 재검사는 다음 단계입니다. → [로드맵](#로드맵)

## Why
에이전트는 세션이 바뀌거나 컨텍스트가 압축되면 예전에 합의한 결정과 그 이유를 모릅니다.
예를 들어 1주차에 "데이터 원본은 로컬 DB"로 정했어도, 3주차의 에이전트는 "Firestore로 옮기죠"라고 제안할 수 있습니다.
사람도 이유를 잊었다면 그대로 승인하게 됩니다. 자세한 문제 정의 : [docs/problem.md](docs/problem.md)

## What (v0.1에서 되는 것)
- `dm extract` : 대화 텍스트 → 결정 후보 JSON (규칙 기반, API Key 불필요)
- `dm add` : 후보를 스키마로 검사하고 ID(D-001 …)를 붙여 로컬에 저장. `--accept --reviewer`로 사람이 확정
- `dm show` / `dm list` : ID로 조회, 목록
- `dm validate` : 결정 JSON 스키마 검사
- 골든셋 27건과 평가 스크립트 (precision · recall · 근거 일치율)

## How
- 결정 스키마 v0.1 : [schema/decision.schema.json](schema/decision.schema.json), 설명 [docs/schema.md](docs/schema.md)
- 저장소 : `.dm/decisions.jsonl` (덧붙이기만 하는 JSONL, 대체된 결정도 지우지 않음)
- 표준 라이브러리만 사용 (설치할 패키지 없음)

```
decision_memory/   CLI · 추출기 · 저장소 · 스키마 검사기
schema/            결정 JSON Schema
examples/          통과 예시 5건 · 반례 5건 · 입력 예시
golden/            골든셋 v0.1 (원본 build_golden.py)
eval/              평가 지표 · 예측 생성 · 실행
scripts/           demo.py (3회 재현) · check_dod.py (마일스톤 점검)
tests/             단위 테스트
docs/              문제 정의 · 스키마 · 평가 계획 · 리스크 · 마일스톤 기준
```

## 설치
- Python 3.9 이상 (Windows는 `python`, macOS · Linux는 `python3`로 바꿔 입력)
- 설치할 패키지 없음

```
git clone <이 저장소 주소>
cd <저장소 폴더>
```

## 실행
아래 명령은 Windows(cmd · PowerShell)와 macOS · Linux에서 같습니다. 한 줄씩 입력하세요.
문서에서 `dm <명령>`이라고 쓴 것은 `python -m decision_memory <명령>`의 줄임말입니다.
입력 텍스트 파일은 **UTF-8**로 저장해야 합니다 (다른 인코딩이면 안내 메시지를 내고 멈춥니다).

1. 대화 텍스트에서 결정 후보 만들기

```
python -m decision_memory extract examples/inputs/storage_choice.txt -o out/cand.json
```

2. 사람이 확인하고 확정해서 저장하기 (`--accept` 없이 저장하면 proposed 상태로 남음)

```
python -m decision_memory add out/cand.json --accept --reviewer me
```

3. 조회하기

```
python -m decision_memory show D-001
python -m decision_memory list
```

### 점검과 평가

입력 → 후보 → 저장 → 조회를 3회 재현

```
python scripts/demo.py
```

첫 마일스톤 기준 6개 자동 점검

```
python scripts/check_dod.py
```

단위 테스트

```
python -m unittest discover -s tests -t .
```

추출기 성능 재기 (결과는 [docs/eval_plan.md](docs/eval_plan.md#결과))

```
python eval/predict_extractor.py -o out/pred.jsonl
python eval/evaluate.py out/pred.jsonl
```

## 로드맵
| 단계 | 내용 | 상태 |
|---|---|---|
| 1 | 스키마 · 골든셋 · 수직 슬라이스 · 평가 기반 | 완료 (추출 F1 0.71로 목표 0.75 미달 : [평가 결과](docs/eval_plan.md#결과)) |
| 2 | 강의 Ledger(simple_ledger)의 결정을 읽어 오기 | 구현 (읽기 전용, 합성 원장 검증) |
| 3 | 새 제안 ↔ 유효한 결정 충돌 검토 (근거 · 신뢰도) | 구현 (제한된 규칙, 합성 시나리오 검증) |
| 4 | 대체 승인 기록, 새 세션 재검사, 결과가 바뀐 이유 표시 | 예정 |

## Ledger 결정 읽기 (로드맵 2단계)

simple_ledger protocol 1의 원장 파일을 읽어 `add`·`set`·`note` 사건을
파일 순서대로 반영하고, 결정(`kind=decision`) 목록을 JSON으로 출력합니다.
서버 실행이나 Ledger 설치 없이 포함된 합성 예시로 실행할 수 있습니다.

```
python -m decision_memory ledger examples/inputs/ledger.jsonl
python -m decision_memory ledger examples/inputs/ledger.jsonl --active
```

실제 Ledger가 있는 프로젝트에서는 다음처럼 원장 경로를 지정합니다.
경로를 생략하면 현재 폴더의 `.ledger/ledger.jsonl`을 읽습니다.

```
python -m decision_memory ledger "C:/path/to/project/.ledger/ledger.jsonl" --active
```

- 원본 ID(예: D-03), 상태, 이유 등 `fields`, 연결·파일·커밋을 보존합니다.
  `source_events`에는 관련 원본 사건과 줄 번호, `notes`에는 덧붙임을 담습니다.
- `--active`는 원본 상태가 정확히 `유효`인 결정만 고릅니다.
  Ledger의 `유효`는 사람의 승인 증거로 해석하지 않습니다.
- `.dm`에 복사하거나 ID를 다시 부여하거나 `accepted`로 자동 승인하지 않습니다.
  원장·설정·Hook을 변경하지 않으며 서버나 API를 호출하지 않습니다.
- UTF-8(BOM 허용)만 받습니다. 잘린 JSON, 잘못된 사건, 지원하지 않는 결정 변경은
  오류와 줄 번호를 내고 종료합니다. 불완전한 결정 목록은 출력하지 않습니다.
  이는 손상된 줄을 건너뛰는 Ledger 서버보다 엄격한 읽기 정책입니다.
- 검증 범위: 제공된 simple_ledger.zip의 API·서버 형식을 확인하고 합성 원장으로
  테스트했습니다. 실제 사용자 원장과 사용자 변경 config의 상태 해석은 검증하지 않았습니다.

사람이 정한 범위: 읽기 전용, 원본 ID·상태·근거 보존, 자동 승인 금지.
Agent가 수행한 작업: 파일 리더·CLI·합성 예시·테스트·사용법 작성.

## 새 제안의 충돌 검토 (로드맵 3단계)

제안을 UTF-8 텍스트 파일로 저장하고 실행합니다. 표준 라이브러리만 사용하며
API Key가 필요 없습니다. 포함된 Ledger 합성 예시를 이용한 실행:

```
python -m decision_memory review examples/inputs/proposal.txt --ledger examples/inputs/review_ledger.jsonl
```

DM 저장소는 `accepted`, Ledger는 원본 상태가 `유효`인 결정만 비교합니다.
Ledger의 유효 상태를 사람의 승인으로 변환하지 않습니다. 두 출처를 섞지 않습니다.

```
python -m decision_memory review proposal.txt
python -m decision_memory --store path/to/.dm review proposal.txt
python -m decision_memory review proposal.txt --ledger path/to/.ledger/ledger.jsonl
```

`--store`와 `--ledger`를 동시에 명시하면 오류입니다. `--ledger`가 있으면 DM_STORE
환경변수를 사용하지 않습니다. 없는 DM 저장소는 오류로 알리고 생성하지 않습니다.

| JSON result | 의미 |
|---|---|
| conflict_candidate | 지원 규칙에서 명시적 위반·변경과 행동 의도를 탐지함. 최종 확정은 사람이 함 |
| needs_review | 관련 표현은 있지만 인용·조건·범위·의도 등이 불확실함 |
| no_detection | 지원 규칙의 탐지 없음. 충돌 없음의 보증이 아님 |

초기 규칙은 `표준 라이브러리만` 대비 외부 패키지 설치, 자동 차단 금지 대비
충돌 자동 차단, JSONL/SQLite 저장소 대비 다른 저장 방식으로 변경하는 표현입니다.
같은 키워드만 있으면 충돌 후보로 올리지 않습니다. 명확한 행동 부정은 제외하고,
그 밖의 부정·인용·조건 또는 파일·마일스톤·테스트 범위가 있으면 검토를 보류합니다.

출력의 `findings`에는 출처·원본 ID·상태·결정 문장·이유·원본 근거와
제안의 정확한 구절·줄 번호·적용 규칙이 있습니다. `high`/`medium`은 규칙 근거의
강도를 나타내며 확률이 아닙니다. `checked_decisions`는 유효 결정 수이며,
`unsupported_decision_ids`는 판정 규칙이 없는 결정입니다. 경고가 있어도 종료 코드는
0입니다. 입력 오류만 1이며 자동 차단·승인·원장 변경·외부 호출을 하지 않습니다.

검증과 한계는 [3단계 검증 기록](docs/milestone3.md)에 있습니다.
