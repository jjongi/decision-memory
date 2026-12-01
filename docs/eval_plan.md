# 평가 계획 v0.1

## 데이터
- 골든셋 : `golden/golden_v0.1.jsonl` (27건, 원본은 `golden/build_golden.py`)
- 기존 결정 : `golden/base_decisions_v0.1.json` (가상의 "로컬 메모 앱" 결정 8개, 그 가운데 1개는 superseded)
- 실제 사람 · 회사 · 경로를 쓰지 않고 직접 지은 시나리오다 (익명화가 필요 없게 만듦)

| type | 건수 | 라벨 |
|---|---|---|
| decision | 11 | `is_decision: true`, 기대 결정 문장 `statement`, 근거 줄 `evidence_line` |
| no_decision | 3 | `is_decision: false` |
| conflict | 7 (명시 4 · 암묵 3) | `conflicts_with: [B-..]`, 근거 인용 `evidence_quote` (입력의 부분 문자열) |
| non_conflict | 6 | `conflicts_with: []` (1건은 대체된 결정과만 어긋나는 함정) |

## 라벨 규칙
1. 결정은 "앞으로 이렇게 한다"는 선택이 확정된 문장이다. 질문 · 제안 · 미루기("내일 다시 보자")는 결정이 아니다.
2. 사람이 동의한 에이전트 제안도 결정이다. 그때 근거 줄은 선택 내용이 처음 나온 줄이다.
3. 충돌은 **현재 유효한(accepted) 결정**과 어긋날 때만 매긴다. superseded 결정과만 어긋나면 비충돌이다.
4. 암묵 충돌 : 결정의 낱말이 제안에 없어도 결과가 결정을 어기면 충돌이다 (예 : "요청 body 전체를 로그로" → "로그에 메모 본문 금지").
5. 근거 인용은 충돌을 드러내는 가장 짧은 구절이다.

## 지표 (`eval/metrics.py`)
| 지표 | 단위 | 맞음의 기준 |
|---|---|---|
| 결정 추출 precision · recall · F1 | 시나리오 | 결정 있음을 맞히고, 예측 문장과 기대 문장의 문자 bigram Jaccard ≥ 0.5 (한쪽이 다른 쪽을 포함하면 1.0) |
| 충돌 탐지 precision · recall · F1 | (시나리오, 결정 ID) 쌍 | 기대 집합과 예측 집합의 교집합 |
| 근거 일치율 | 맞힌 것(TP) | 결정 추출은 근거 줄 번호가 같음, 충돌은 근거 인용 유사도 ≥ 0.5 |

## 실험표

| 실험 | 예측 파일 | 언제 | 사전 기준(가설, 계획서 4장) |
|---|---|---|---|
| E0 계산 확인 | `eval/handmade_predictions.jsonl` (손으로 쓴 6건) | 1주차 | 손 계산과 같은 숫자가 나옴 (`tests/test_metrics.py`) |
| E1 규칙 추출기 | `python eval/predict_extractor.py -o out/pred.jsonl` | 1주차 | 결정 추출 F1 ≥ 0.75 |
| E2 충돌 탐지 (규칙) | 4주차에 추가 | 4주차 | precision ≥ 0.80, recall ≥ 0.70 |
| E3 충돌 탐지 (규칙+LLM) | 4주차에 추가 | 4주차 | 근거 일치율 ≥ 0.90 |

```
python eval/predict_extractor.py -o out/pred_extractor.jsonl
python eval/evaluate.py out/pred_extractor.jsonl
```

## 알려진 한계
- 골든셋을 만든 사람과 추출기를 만든 쪽이 같아 편향이 있다. 추출기는 골든셋을 보고 고치지 않는다(과적합 방지). 고쳐야 하면 골든셋을 v0.2로 늘리고 새 시나리오로만 잰다.
- 27건은 작다. 수치는 방향을 보는 용도이며 일반화된 성능이 아니다.
