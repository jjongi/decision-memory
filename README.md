# Decision Memory

LLM 코딩 에이전트와 오래 작업할 때, **이미 승인한 설계 결정을 잊고 뒤집는 문제**를 막기 위한 도구입니다.
결정을 "결정 · 근거 · 대안 · 영향 범위 · 증거 · 상태" 단위로 기록하고, 이후 새 제안이 그 결정과 어긋나면 근거와 함께 알려 주는 것이 목표입니다.

> 현재 단계 : **첫 마일스톤 (v0.1)**. 결정 기록 · 저장 · 조회와 평가 기반까지 구현했습니다.
> 충돌 검토, 대체 승인, 새 세션 재검사는 다음 단계입니다. → [로드맵](#로드맵)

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
| 2 | 강의 Ledger(simple_ledger)의 결정을 읽어 오기 | 예정 |
| 3 | 새 제안 ↔ 유효한 결정 충돌 검토 (근거 · 신뢰도) | 예정 |
| 4 | 대체 승인 기록, 새 세션 재검사, 결과가 바뀐 이유 표시 | 예정 |
