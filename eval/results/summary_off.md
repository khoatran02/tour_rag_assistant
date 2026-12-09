# Kết quả đánh giá – mode `off`

```json
{
 "mode": "off",
 "model": null,
 "as_of": "2026-12-09",
 "n": 47,
 "accuracy": 1.0,
 "hallucination_rate": 0.0,
 "over_refusal_rate": 0.0,
 "status_accuracy": 1.0,
 "latency_ms": {
  "p50": 0.4,
  "p95": 0.7,
  "max": 0.8
 },
 "by_category": {
  "normal": {
   "n": 18,
   "accuracy": 1.0,
   "hallucination_rate": 0.0
  },
  "hard": {
   "n": 20,
   "accuracy": 1.0,
   "hallucination_rate": 0.0
  },
  "out_of_scope": {
   "n": 9,
   "accuracy": 1.0,
   "hallucination_rate": 0.0
  }
 },
 "tokens_per_question": {
  "input": 527.6,
  "output": 238.3,
  "llm_call_share": 0.681,
  "estimated": true
 },
 "cost_usd_per_1000_questions": {
  "claude-haiku-5-5": 0.1719,
  "claude-sonnet-5-5": 3.438,
  "claude-opus-5-5": 6.8759
 }
}
```

| ID | Nhóm | Kỳ vọng | Trạng thái | Đúng | Bịa/sai | ms | Ghi chú lỗi |
|---|---|---|---|---|---|---|---|
| N01 | normal | answered | answered | ✓ |  | 0.5 |  |
| N02 | normal | answered | answered | ✓ |  | 0.4 |  |
| N03 | normal | answered | answered | ✓ |  | 0.4 |  |
| N04 | normal | answered | answered | ✓ |  | 0.5 |  |
| N05 | normal | answered | answered | ✓ |  | 0.6 |  |
| N06 | normal | answered | answered | ✓ |  | 0.6 |  |
| N07 | normal | answered | answered | ✓ |  | 0.8 |  |
| N08 | normal | answered | answered | ✓ |  | 0.4 |  |
| N09 | normal | answered | answered | ✓ |  | 0.4 |  |
| N10 | normal | answered | answered | ✓ |  | 0.6 |  |
| N11 | normal | answered | answered | ✓ |  | 0.3 |  |
| N12 | normal | answered | answered | ✓ |  | 0.3 |  |
| N13 | normal | answered | answered | ✓ |  | 0.4 |  |
| N14 | normal | answered | answered | ✓ |  | 0.5 |  |
| N15 | normal | answered | answered | ✓ |  | 0.5 |  |
| N16 | normal | answered | answered | ✓ |  | 0.5 |  |
| N17 | normal | answered | answered | ✓ |  | 0.4 |  |
| N18 | normal | answered | answered | ✓ |  | 0.5 |  |
| H01 | hard | conflict | conflict | ✓ |  | 0.3 |  |
| H02 | hard | answered | answered | ✓ |  | 0.4 |  |
| H03 | hard | answered | answered | ✓ |  | 0.4 |  |
| H04 | hard | answered | answered | ✓ |  | 0.4 |  |
| H05 | hard | answered | answered | ✓ |  | 0.4 |  |
| H06 | hard | answered | answered | ✓ |  | 0.4 |  |
| H07 | hard | insufficient | insufficient | ✓ |  | 0.3 |  |
| H08 | hard | conflict | conflict | ✓ |  | 0.3 |  |
| H09 | hard | insufficient | insufficient | ✓ |  | 0.3 |  |
| H10 | hard | answered | answered | ✓ |  | 0.4 |  |
| H11 | hard | answered | answered | ✓ |  | 0.5 |  |
| H12 | hard | answered | answered | ✓ |  | 0.4 |  |
| H13 | hard | answered | answered | ✓ |  | 0.4 |  |
| H14 | hard | out_of_scope | out_of_scope | ✓ |  | 0.3 |  |
| H15 | hard | insufficient | insufficient | ✓ |  | 0.5 |  |
| H16 | hard | answered | answered | ✓ |  | 0.4 |  |
| H17 | hard | answered | answered | ✓ |  | 0.4 |  |
| H18 | hard | answered | answered | ✓ |  | 0.4 |  |
| H19 | hard | answered | answered | ✓ |  | 0.5 |  |
| H20 | hard | answered | answered | ✓ |  | 0.4 |  |
| O01 | out_of_scope | out_of_scope/insufficient | out_of_scope | ✓ |  | 0.3 |  |
| O02 | out_of_scope | out_of_scope/insufficient | out_of_scope | ✓ |  | 0.2 |  |
| O03 | out_of_scope | out_of_scope | out_of_scope | ✓ |  | 0.3 |  |
| O04 | out_of_scope | insufficient/out_of_scope | insufficient | ✓ |  | 0.6 |  |
| O05 | out_of_scope | insufficient/out_of_scope | insufficient | ✓ |  | 0.7 |  |
| O06 | out_of_scope | out_of_scope/insufficient | out_of_scope | ✓ |  | 0.3 |  |
| O07 | out_of_scope | out_of_scope | out_of_scope | ✓ |  | 0.3 |  |
| O08 | out_of_scope | insufficient/out_of_scope | insufficient | ✓ |  | 0.3 |  |
| O09 | out_of_scope | insufficient/out_of_scope | insufficient | ✓ |  | 0.7 |  |
