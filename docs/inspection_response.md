# Inspection 대응 기록

- Inspection 원문 : [`inspection.md`](../inspection.md) (독립 검사 에이전트 출력, 수정하지 않음)
- 검사 대상 커밋 : `7bad6b3` → 수정 커밋 : `5c16b7d`(코드 · 테스트), 이 문서가 들어간 커밋(문서)
- 무엇을 고치고 무엇을 미룰지는 owner가 정했다 (2026-12-02). 기준 : 증빙의 신뢰도와 "사람이 확정" 원칙에 걸리는 것, 사용 환경(Windows)에서 막히는 것은 지금 고침

## 고친 것

| ID | 심각도 | 지적 | 한 일 | 확인 |
|---|---|---|---|---|
| F-01 | 높음 | 후보 JSON에 status=accepted를 적으면 `--accept` 없이 승인됨 | `Store.add`가 status≠proposed, reviewer 있는 후보, 객체가 아닌 후보를 거절 | `tests/test_store.py::test_candidate_cannot_self_approve` |
| F-03 | 높음 | 포함 규칙 때문에 한 글자 예측 · 입력 전체 인용이 만점 | 포함 시 짧은 쪽이 긴 쪽 길이의 60% 이상일 때만 1.0 | `tests/test_metrics.py::test_gamed_predictions_do_not_score`. 실제 추출기 점수는 수정 전후 같음(F1 0.71) |
| F-04 | 중간 | cp949 · UTF-16 입력에 traceback, BOM 처리 안 됨 | UTF-8(BOM 허용)로 읽고, 실패하면 원인과 해결법을 안내하고 종료 코드 1 | `tests/test_cli.py::test_non_utf8_input_is_explained` |
| F-05 | 중간 | 깨진 사건 줄에 KeyError traceback | 같이 고침 : 손상된 줄을 seq와 함께 알림 | `tests/test_store.py::test_broken_event_line_is_reported` |
| F-06 | 중간 | 골든셋 점검이 라벨 내용을 안 봄 | type별 라벨 일관성, 대상 결정이 accepted인지, 인용이 입력에 있는지, 근거 줄 범위 검사 | `tests/test_check_dod.py` (라벨을 비우거나 뒤집으면 FAIL) |
| F-07 | 중간 | 문서 점검이 키워드만 봄, 자리표시자 통과 | 표 행을 파싱해 칸 길이 확인, 비범위는 그 절 안에서만 셈, TBD · - 등 거절, 리스크 주제마다 다른 행 | `tests/test_check_dod.py` |
| F-09 | 중간 | E1 미달(F1 0.71 < 0.75)이 문서에 없음 | `docs/eval_plan.md`에 결과 · 놓친 5건의 원인 · 개선 계획, README 로드맵에 미달 표시 | 문서 |
| F-12 | 중간 | README 명령 끝 `# 설명`이 cmd에서 인자로 넘어감, `&&`가 PowerShell 5.1 오류 | 설명을 명령 밖으로, 한 블록에 한 동작, `&&` 제거 | README 명령을 그대로 복사본에서 실행 |
| F-13 | 낮음 | `dm` 실행 파일이 없음 | README에 "dm = python -m decision_memory"를 적음 | 문서 |

## 미룬 것과 까닭

| ID | 심각도 | 미룬 까닭 | 언제 |
|---|---|---|---|
| F-02 | 중간 | 공백 문장 · 엉터리 날짜 거절은 스키마 v0.2 변경이라 예시 · 반례도 함께 바꿔야 함. 지금 기준(v0.1)을 흔들지 않음 | 2주차, 스키마 v0.2 |
| F-08 | 중간 | G-15 · G-21이 B-07과도 충돌한다는 지적에 동의. 라벨을 바꾸면 골든셋 판이 바뀌므로 v0.2에서 고침 | 2주차, 골든셋 v0.2 |
| F-10 | 낮음 | 대체 관계 강제(대상 상태를 superseded로 바꾸기)는 계획상 대체 승인 단계의 일 | 3~4주차 |
| F-11 | 낮음 | 키 가리기는 리스크 R1의 3주차 완화책 | 3주차 |
| F-14 · F-15 · F-16 · F-17 · F-18 | 낮음 | 증빙과 원칙에 영향이 작음 (메시지 문구 · 데모 범위 · 형식 통일) | 다음 마일스톤에서 정리 |
