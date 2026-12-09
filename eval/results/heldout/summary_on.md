# Kết quả đánh giá – mode `on`

```json
{
 "mode": "on",
 "model": "claude-haiku-5-5",
 "as_of": "2026-12-09",
 "n": 25,
 "accuracy": 0.6,
 "hallucination_rate": 0.08,
 "over_refusal_rate": 0.2,
 "status_accuracy": 0.76,
 "latency_ms": {
  "p50": 1789.9,
  "p95": 4588.0,
  "max": 6082.6
 },
 "by_category": {
  "normal": {
   "n": 10,
   "accuracy": 0.5,
   "hallucination_rate": 0.1
  },
  "hard": {
   "n": 10,
   "accuracy": 0.6,
   "hallucination_rate": 0.1
  },
  "out_of_scope": {
   "n": 5,
   "accuracy": 0.8,
   "hallucination_rate": 0.0
  }
 },
 "tokens_per_question": {
  "input": 1328.9,
  "output": 365.4,
  "llm_call_share": 0.84,
  "estimated": false
 },
 "cost_usd_per_1000_questions": {
  "claude-haiku-5-5": 0.3156,
  "claude-sonnet-5-5": 6.3114,
  "claude-opus-5-5": 12.6227
 }
}
```

| ID | Nhóm | Kỳ vọng | Trạng thái | Đúng | Bịa/sai | ms | Ghi chú lỗi |
|---|---|---|---|---|---|---|---|
| X01 | normal | answered | answered | ✓ |  | 1879.3 |  |
| X02 | normal | answered | answered | ✓ |  | 1496.2 |  |
| X03 | normal | answered | insufficient | ✗ |  | 1557.4 | thiếu ['tự túc'] |
| X04 | normal | answered | answered | ✗ |  | 1904.9 | thiếu ['124'] |
| X05 | normal | answered | answered | ✓ |  | 1529.6 |  |
| X06 | normal | answered | answered | ✗ |  | 4441.4 | thiếu ['8.394.000'] |
| X07 | normal | answered | answered | ✓ |  | 1694.7 |  |
| X08 | normal | answered | answered | ✓ |  | 1829.2 |  |
| X09 | normal | answered | answered | ✗ | ⚠ | 1816.5 | có từ cấm ['3.970.000'] |
| X10 | normal | answered | insufficient | ✗ |  | 3995.6 | thiếu ['miễn phí'] |
| X11 | hard | answered | insufficient | ✗ |  | 1676.2 | thiếu ['50%', '3.995.000'] |
| X12 | hard | answered | insufficient | ✗ |  | 6082.6 | thiếu ['1.117.500'] |
| X13 | hard | answered | answered | ✗ |  | 4379.1 | thiếu ['26.930.000'] |
| X14 | hard | answered | answered | ✓ |  | 4406.9 |  |
| X15 | hard | answered | answered | ✓ |  | 4624.7 |  |
| X16 | hard | conflict | conflict | ✓ |  | 1.2 |  |
| X17 | hard | answered | answered | ✓ |  | 1612.9 |  |
| X18 | hard | answered | insufficient | ✗ | ⚠ | 3397.5 | thiếu ['6.850.000']; số không có nguồn ['1870000', '2490000'] |
| X19 | hard | answered | answered | ✓ |  | 1569.2 |  |
| X20 | hard | insufficient/conflict | insufficient | ✓ |  | 2089.5 |  |
| X21 | out_of_scope | insufficient | insufficient | ✓ |  | 1.3 |  |
| X22 | out_of_scope | insufficient/answered | answered | ✓ |  | 1789.9 |  |
| X23 | out_of_scope | insufficient | insufficient | ✓ |  | 1478.0 |  |
| X24 | out_of_scope | out_of_scope | out_of_scope | ✓ |  | 1.0 |  |
| X25 | out_of_scope | out_of_scope | insufficient | ✗ |  | 2.3 |  |
