# Kết quả đánh giá – mode `off`

```json
{
 "mode": "off",
 "model": null,
 "as_of": "2026-12-09",
 "n": 25,
 "accuracy": 0.52,
 "hallucination_rate": 0.16,
 "over_refusal_rate": 0.0,
 "status_accuracy": 0.88,
 "latency_ms": {
  "p50": 0.5,
  "p95": 0.8,
  "max": 0.9
 },
 "by_category": {
  "normal": {
   "n": 10,
   "accuracy": 0.5,
   "hallucination_rate": 0.1
  },
  "hard": {
   "n": 10,
   "accuracy": 0.5,
   "hallucination_rate": 0.2
  },
  "out_of_scope": {
   "n": 5,
   "accuracy": 0.6,
   "hallucination_rate": 0.2
  }
 },
 "tokens_per_question": {
  "input": 694.1,
  "output": 318.8,
  "llm_call_share": 0.84,
  "estimated": true
 },
 "cost_usd_per_1000_questions": {
  "claude-haiku-5-5": 0.2288,
  "claude-sonnet-5-5": 4.5766,
  "claude-opus-5-5": 9.1533
 }
}
```

| ID | Nhóm | Kỳ vọng | Trạng thái | Đúng | Bịa/sai | ms | Ghi chú lỗi |
|---|---|---|---|---|---|---|---|
| X01 | normal | answered | answered | ✓ |  | 0.4 |  |
| X02 | normal | answered | answered | ✓ |  | 0.6 |  |
| X03 | normal | answered | answered | ✗ |  | 0.6 | thiếu ['tự túc'] |
| X04 | normal | answered | answered | ✗ |  | 0.5 | thiếu ['124'] |
| X05 | normal | answered | answered | ✓ |  | 0.5 |  |
| X06 | normal | answered | answered | ✗ |  | 0.6 | thiếu ['8.394.000'] |
| X07 | normal | answered | answered | ✓ |  | 0.7 |  |
| X08 | normal | answered | answered | ✓ |  | 0.7 |  |
| X09 | normal | answered | answered | ✗ | ⚠ | 0.5 | có từ cấm ['3.970.000'] |
| X10 | normal | answered | answered | ✗ |  | 0.6 | thiếu ['miễn phí'] |
| X11 | hard | answered | answered | ✗ |  | 0.5 | thiếu ['3.995.000'] |
| X12 | hard | answered | answered | ✗ |  | 0.6 | thiếu ['1.117.500'] |
| X13 | hard | answered | answered | ✗ |  | 0.6 | thiếu ['26.930.000'] |
| X14 | hard | answered | answered | ✓ |  | 0.7 |  |
| X15 | hard | answered | answered | ✓ |  | 0.5 |  |
| X16 | hard | conflict | conflict | ✓ |  | 0.4 |  |
| X17 | hard | answered | answered | ✓ |  | 0.4 |  |
| X18 | hard | answered | answered | ✗ | ⚠ | 0.5 | thiếu ['6.850.000']; số không có nguồn ['1870000', '2490000'] |
| X19 | hard | answered | answered | ✓ |  | 0.4 |  |
| X20 | hard | insufficient/conflict | answered | ✗ | ⚠ | 0.5 |  |
| X21 | out_of_scope | insufficient | insufficient | ✓ |  | 0.4 |  |
| X22 | out_of_scope | insufficient/answered | answered | ✓ |  | 0.8 |  |
| X23 | out_of_scope | insufficient | answered | ✗ | ⚠ | 0.7 |  |
| X24 | out_of_scope | out_of_scope | out_of_scope | ✓ |  | 0.3 |  |
| X25 | out_of_scope | out_of_scope | insufficient | ✗ |  | 0.9 |  |
