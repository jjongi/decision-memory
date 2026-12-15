# Decision Memory

LLM 코딩 에이전트와 오래 작업할 때, **이미 승인한 설계 결정을 잊고 뒤집는 문제**를 막기 위한 도구입니다.
결정을 "결정 · 근거 · 대안 · 영향 범위 · 증거 · 상태" 단위로 기록하고, 이후 새 제안이 그 결정과 어긋나면 근거와 함께 알려 주는 것이 목표입니다.

> 현재 단계 : **로드맵 1–4단계 MVP**. 결정 기록 · 저장 · 조회와 평가 기반, Ledger 읽기 전용 연동과 규칙 기반 충돌 검토를 구현했습니다.
> 대체 승인 이력과 새 프로세스 재검사까지 지원합니다. → [로드맵](#로드맵)

## 실행 결과: 대체 승인 전후 재검사

![대체 승인 전 conflict_candidate에서 승인 후 needs_review로 바뀐 결과와 승인 근거](docs/images/recheck-before-after.png)

포함된 합성 예시를 실제 CLI로 실행한 JSON 출력의 주요 필드를 정리한 이미지입니다.
터미널 캡처나 별도의 GUI 화면이 아닙니다. 동일 제안에 대해 D-001의 충돌 후보가 제외되고,
대체된 D-002 관련 검토가 추가됩니다. 원본 이력은 보존하며 자동 승인하지 않습니다.
재현 명령은 [대체 승인과 새 세션 재검사](#대체-승인과-새-세션-재검사-로드맵-4단계)에 있습니다.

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
- Git, Python 3.9 이상이 필요합니다.
- Python 표준 라이브러리만 사용하므로 pip 설치나 API Key는 필요 없습니다.
- Windows는 `python`, macOS · Linux는 아래 명령의 `python`을 `python3`로 바꿔 입력하세요.

먼저 터미널에서 버전을 확인합니다. Python 버전이 3.9 이상이어야 합니다.

```
git --version
python --version
```

새 작업 폴더에서 아래 명령을 실행한 뒤, 이후 명령은 모두 `decision-memory` 폴더 안에서 실행합니다.

```
git clone https://github.com/jjongi/decision-memory.git
cd decision-memory
```

### Windows에서 python이 실행되지 않을 때

`python --version`에서 파일 접근 오류가 나거나 Microsoft Store가 열리면 실행 별칭이
선택됐을 수 있습니다. `where.exe python`으로 확인하세요. `WindowsApps` 경로만 나오면
실제 Python 설치 폴더가 PATH에 잡히지 않은 상태일 수 있습니다.

사용자 기본 위치에 이미 설치한 Python이 있다면 **PowerShell에서만** 아래를 실행해
현재 터미널의 PATH를 설정할 수 있습니다. 설치하지 않거나 시스템 설정을 바꾸지는 않습니다.

```powershell
$pythonExe = Get-ChildItem -Path "$env:LOCALAPPDATA\Programs\Python\Python*\python.exe", "$env:USERPROFILE\AppData\Local\Programs\Python\Python*\python.exe" -File -ErrorAction SilentlyContinue | Select-Object -First 1
if ($null -eq $pythonExe) { throw "Python 설치를 찾지 못했습니다. Python 3.9 이상을 설치하고 Add python.exe to PATH를 선택하세요." }
$env:Path = $pythonExe.DirectoryName + ";" + $env:Path
python --version
```

여전히 실행되지 않거나 위 위치에 Python이 없다면 Python 설치·수정 화면에서
`Add python.exe to PATH`를 선택하고 새 터미널을 여세요. 다른 위치에 설치했다면
그 설치 폴더를 PATH에 추가하세요. `py -3`도 모든 환경에서 동작하는 것은 아닙니다.
버전 확인이 성공한 뒤 아래 실행 예제를 진행합니다.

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
| 4 | 대체 승인 기록, 새 세션 재검사, 결과가 바뀐 이유 표시 | 구현 (합성 시나리오·새 프로세스 검증) |

## Ledger 결정 읽기 (로드맵 2단계)

simple_ledger protocol 1의 원장 파일을 읽어 `add`·`set`·`note` 사건을
파일 순서대로 반영하고, 결정(`kind=decision`) 목록을 JSON으로 출력합니다.
서버 실행이나 Ledger 설치 없이 포함된 합성 예시로 실행할 수 있습니다.

```
python -m decision_memory ledger examples/inputs/ledger.jsonl
python -m decision_memory ledger examples/inputs/ledger.jsonl --active
```

아래는 경로를 자신의 실제 Ledger 원장 경로로 바꿔야 하는 사용 형식입니다.
clone만 한 상태에서는 그 원장이 없으므로 위의 포함된 합성 예시를 먼저 실행하세요.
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

위 실행 절차에서 `.dm` 저장소를 만든 경우에는 다음 포함된 제안 파일로 실행할 수 있습니다.

```
python -m decision_memory review examples/inputs/proposal.txt
```

아래는 사용자 파일을 지정하는 형식입니다. `proposal.txt`는 직접 만든 UTF-8 제안 파일로,
`path/to/...`는 실제 원장 경로로 바꾸세요. clone에 이 파일과 경로가 포함돼 있지는 않습니다.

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

## 대체 승인과 새 세션 재검사 (로드맵 4단계)

다음은 합성 예시로 별도 로컬 저장소에서 승인 전후를 재현하는 명령입니다.
`out/demo4-store`와 `out/demo4-review.json`이 없는 상태에서 한 줄씩 실행하세요.

```
python -m decision_memory --store out/demo4-store add examples/inputs/decision_before.json --accept --reviewer owner
python -m decision_memory --store out/demo4-store review examples/inputs/proposal_storage.txt --save-review out/demo4-review.json
python -m decision_memory --store out/demo4-store supersede D-001 examples/inputs/decision_after.json --reviewer owner --reason "조회 방식 변경"
python -m decision_memory recheck out/demo4-review.json
```

첫 검토는 D-001과의 `conflict_candidate`이며, 대체 후에는 D-001 경고가 제외되고
새 D-002 관련 `needs_review`가 나옵니다. SQLite로 바꾸자는 제안과 현재 SQLite 결정의
관련 표현이 남아 사람 검토가 필요하기 때문입니다. 재검사 결과는 대체 승인자·시각·이유와
이전/현재 결과, 사라진 경고·새 경고·변경된 경고를 보여 줍니다. 새 터미널에서 같은
`recheck` 명령을 실행해도 저장된 제안과 최신 원장으로 재검사합니다.

- `supersede`는 현재 accepted 결정 하나만 대상으로 하며 ID·reviewer 없는 proposed 후보를 받습니다.
  `--reviewer`와 `--reason`은 공백이 아닌 값이 필수입니다. 새 ID와 supersedes 관계를 부여하고,
  새 결정 accepted / 이전 결정 superseded를 사건 한 줄로 기록합니다. 기존 줄은 수정하지 않습니다.
- `add --accept`로 supersedes 관계를 승인하는 우회는 거절합니다. 대체는 전용 명령을 사용하세요.
  Ledger 원장은 계속 읽기 전용이며 대체 승인은 DM 저장소에만 적용합니다.
- 검토 결과 저장은 `--save-review`를 지정했을 때만 수행합니다. 스냅샷에는 제안 원문·근거·
  결정 스냅샷·출처의 절대 경로·규칙 지문·해시가 포함됩니다. `out/`은 git 제외 경로입니다.
  개인정보 없는 입력으로 사용하고, 실제 원문이 담긴 스냅샷을 공개 저장소에 추가하지 마세요.
- 기존 스냅샷을 덮어쓰지 않습니다. 두 번째 저장은 다른 파일명을 사용하세요.
- `recheck`는 스냅샷의 동일 제안과 기록된 원장 경로를 사용합니다. 입력 원문을 다시 받지 않고
  DM_STORE 환경변수로 출처를 바꾸지 않습니다. 경로가 이동되면 새 검토 스냅샷을 만드세요.
- 원장/결정/규칙 변경을 각각 표시합니다. 규칙이 바뀌면 직접 비교 제한을 표시하고,
  여러 변경 요인이 있으면 단일 원인으로 단정하지 않습니다. 원장 앞부분의 이력이 바뀌었으면
  승인 사건을 이어진 변경 근거로 연결하지 않습니다.
- `reproducible=true`는 원장·결정·규칙 입력이 같고 검토 결과도 같은 경우입니다.
  경고가 사라져도 자동 승인·안전 판정은 하지 않습니다. 경고와 재검사 차이는 종료 코드 0,
  잘못된 입력·손상된 스냅샷·없는 원장은 1입니다.

형식·검증·한계는 [4단계 기록](docs/milestone4.md)을 참고하세요.
