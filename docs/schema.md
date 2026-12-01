# 결정 스키마 v0.1

파일 : [`schema/decision.schema.json`](../schema/decision.schema.json) (JSON Schema draft-07)
검사 : `python -m decision_memory validate <파일>` (표준 라이브러리로 만든 검사기, `decision_memory/schema.py`)

| 필드 | 필수 | 의미 | 예시 |
|---|---|---|---|
| `schema_version` | O | 스키마 판. 지금은 `"0.1"` | `"0.1"` |
| `id` | O (저장 시) | 저장소가 붙이는 ID. 후보에는 없음 | `D-004` |
| `statement` | O | 채택한 설계 선택 (5~300자) | 결정 저장소는 JSONL 파일로 바꾼다 |
| `rationale` | O | 그렇게 정한 근거 | 대체된 결정도 이력으로 남겨야 한다 |
| `alternatives[]` | | 검토하고 고르지 않은 대안 `{option, reason_rejected}` | SQLite 유지 / diff로 읽기 어려움 |
| `scope.files[]` · `scope.commits[]` | | 영향 파일 · 관련 커밋(7~40자리 16진수) | `decision_memory/store.py` |
| `evidence[]` | O (1개 이상) | 근거 위치 `{source, locator, quote}`. source는 conversation · commit · file · manual | `impl-session:turn 7` |
| `status` | O | proposed · accepted · superseded · rejected | `accepted` |
| `relations[]` | | 다른 결정과의 관계 `{type, target}`. type은 supersedes · depends_on · conflicts_with | `{supersedes, D-001}` |
| `confidence` | | 추출 신뢰도 0~1 | `0.9` |
| `reviewer` | | 승인한 사람 | `owner` |
| `created_at` | O | ISO 8601 시각 | `2026-12-01T20:45:00+09:00` |

정의하지 않은 필드는 거절한다(`additionalProperties: false`). 오타가 조용히 저장되지 않게 하려는 것이다.

## 예시와 반례
- 통과해야 하는 예시 5건 : `examples/decisions/D-001 ~ D-005.json`
  - D-004가 D-001을 대체(supersedes), D-005가 D-004에 의존(depends_on), D-001의 상태는 superseded
- 실패해야 하는 반례 5건 : `examples/invalid/` (statement 없음 · rationale 없음 · 상태 값 틀림 · 관계 대상 ID 형식 틀림 · evidence 비어 있음)
