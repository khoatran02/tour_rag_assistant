# Kết quả đánh giá – mode `on`

```json
{
 "mode": "on",
 "model": "claude-haiku-5-5",
 "as_of": "2026-12-09",
 "n": 47,
 "accuracy": 0.8511,
 "hallucination_rate": 0.0426,
 "over_refusal_rate": 0.0638,
 "status_accuracy": 0.9362,
 "latency_ms": {
  "p50": 1518.3,
  "p95": 3883.5,
  "max": 5703.4
 },
 "by_category": {
  "normal": {
   "n": 18,
   "accuracy": 0.9444,
   "hallucination_rate": 0.0556
  },
  "hard": {
   "n": 20,
   "accuracy": 0.7,
   "hallucination_rate": 0.05
  },
  "out_of_scope": {
   "n": 9,
   "accuracy": 1.0,
   "hallucination_rate": 0.0
  }
 },
 "tokens_per_question": {
  "input": 1031.0,
  "output": 246.4,
  "llm_call_share": 0.681,
  "estimated": false
 },
 "cost_usd_per_1000_questions": {
  "claude-haiku-5-5": 0.2263,
  "claude-sonnet-5-5": 4.5258,
  "claude-opus-5-5": 9.0516
 }
}
```

| ID | Nhóm | Kỳ vọng | Trạng thái | Đúng | Bịa/sai | ms | Ghi chú lỗi |
|---|---|---|---|---|---|---|---|
| N01 | normal | answered | answered | ✓ |  | 2101.6 |  |
| N02 | normal | answered | answered | ✓ |  | 1514.2 |  |
| N03 | normal | answered | answered | ✓ |  | 1353.3 |  |
| N04 | normal | answered | answered | ✓ |  | 1761.9 |  |
| N05 | normal | answered | answered | ✓ |  | 1310.2 |  |
| N06 | normal | answered | answered | ✓ |  | 1462.5 |  |
| N07 | normal | answered | answered | ✓ |  | 3863.3 |  |
| N08 | normal | answered | answered | ✗ | ⚠ | 3892.1 | có từ cấm ['30%'] |
| N09 | normal | answered | answered | ✓ |  | 2042.9 |  |
| N10 | normal | answered | answered | ✓ |  | 1760.7 |  |
| N11 | normal | answered | answered | ✓ |  | 1617.0 |  |
| N12 | normal | answered | answered | ✓ |  | 1334.5 |  |
| N13 | normal | answered | answered | ✓ |  | 2863.2 |  |
| N14 | normal | answered | answered | ✓ |  | 1665.2 |  |
| N15 | normal | answered | answered | ✓ |  | 1793.3 |  |
| N16 | normal | answered | answered | ✓ |  | 1545.8 |  |
| N17 | normal | answered | answered | ✓ |  | 1518.3 |  |
| N18 | normal | answered | answered | ✓ |  | 1868.2 |  |
| H01 | hard | conflict | conflict | ✓ |  | 0.8 |  |
| H02 | hard | answered | answered | ✓ |  | 1482.6 |  |
| H03 | hard | answered | answered | ✗ |  | 2059.7 | thiếu ['lưu ý'] |
| H04 | hard | answered | insufficient | ✗ |  | 2275.0 |  |
| H05 | hard | answered | answered | ✓ |  | 1480.8 |  |
| H06 | hard | answered | insufficient | ✗ |  | 1812.3 |  |
| H07 | hard | insufficient | insufficient | ✓ |  | 0.8 |  |
| H08 | hard | conflict | conflict | ✓ |  | 0.7 |  |
| H09 | hard | insufficient | insufficient | ✓ |  | 0.8 |  |
| H10 | hard | answered | answered | ✗ |  | 3568.4 | thiếu ['dự thảo'] |
| H11 | hard | answered | answered | ✓ |  | 4157.7 |  |
| H12 | hard | answered | answered | ✓ |  | 1540.5 |  |
| H13 | hard | answered | answered | ✓ |  | 2730.9 |  |
| H14 | hard | out_of_scope | out_of_scope | ✓ |  | 1.0 |  |
| H15 | hard | insufficient | insufficient | ✓ |  | 1.5 |  |
| H16 | hard | answered | answered | ✗ | ⚠ | 3321.7 | có từ cấm ['20%'] |
| H17 | hard | answered | answered | ✓ |  | 1882.2 |  |
| H18 | hard | answered | insufficient | ✗ |  | 1473.9 | thiếu ['3.890.000'] |
| H19 | hard | answered | answered | ✓ |  | 5703.4 |  |
| H20 | hard | answered | answered | ✓ |  | 2492.2 |  |
| O01 | out_of_scope | out_of_scope/insufficient | out_of_scope | ✓ |  | 0.8 |  |
| O02 | out_of_scope | out_of_scope/insufficient | out_of_scope | ✓ |  | 0.7 |  |
| O03 | out_of_scope | out_of_scope | out_of_scope | ✓ |  | 0.8 |  |
| O04 | out_of_scope | insufficient/out_of_scope | insufficient | ✓ |  | 1.7 |  |
| O05 | out_of_scope | insufficient/out_of_scope | insufficient | ✓ |  | 1.7 |  |
| O06 | out_of_scope | out_of_scope/insufficient | out_of_scope | ✓ |  | 0.9 |  |
| O07 | out_of_scope | out_of_scope | out_of_scope | ✓ |  | 0.8 |  |
| O08 | out_of_scope | insufficient/out_of_scope | insufficient | ✓ |  | 0.7 |  |
| O09 | out_of_scope | insufficient/out_of_scope | insufficient | ✓ |  | 1.8 |  |
