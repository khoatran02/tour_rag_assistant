# Trợ lý tư vấn tour – RAG trên dữ liệu không hoàn hảo

Bài làm cho đề "Trợ lý tư vấn tour với dữ liệu không hoàn hảo" ([yeucau.tex](yeucau.tex)).

> **Quan trọng – dữ liệu mẫu.** Thư mục dữ liệu thật của đề chưa có trong repo. Toàn bộ kết quả hiện tại chạy trên
> **bộ dữ liệu MẪU tự sinh** (`scripts/make_sample_data.py`): 30 chương trình tour + FAQ chính sách hủy/đổi + 3 văn bản
> sửa đổi, dạng .docx/.pdf, có cài sẵn 12 loại lỗi dữ liệu thường gặp (danh sách đáp án ở `data/SAMPLE_DATA_KEY.md`).
> Khi có dữ liệu thật: chép vào `data/raw/` rồi chạy lại các bước bên dưới. Parser được viết theo bố cục tài liệu
> mẫu, nên với dữ liệu thật **phải xem lại `docs/data_issues.md` và chỉnh regex** trong `parse_tour.py` / `parse_policy.py`
> (xem mục "Hạn chế" trong báo cáo).

## Chạy nhanh

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
export PYTHONPATH=src

.venv/bin/python scripts/make_sample_data.py                         # (chỉ khi dùng dữ liệu mẫu; cần LibreOffice để xuất PDF)
.venv/bin/python -m tour_assistant.build_kb --as-of 2026-12-09       # -> data/kb.json + docs/data_issues.md

.venv/bin/python -m tour_assistant.cli --as-of 2026-12-09 "Giá tour Đà Lạt tháng 1?"   # 1 câu
.venv/bin/python -m tour_assistant.cli --as-of 2026-12-09                              # hỏi đáp liên tục
.venv/bin/python -m tour_assistant.server --as-of 2026-12-09 --port 8000               # web test console: http://127.0.0.1:8000

.venv/bin/python eval/run_eval.py                                      # bộ dev (47 câu), offline
.venv/bin/python eval/run_eval.py --llm on                             # bộ dev, có Claude (tốn phí, ~2 s/câu)
.venv/bin/python eval/run_eval.py --questions eval/heldout_questions.jsonl --out eval/results/heldout [--llm on]   # held-out
.venv/bin/python -m unittest discover tests                            # test đơn vị
.venv/bin/python scripts/render_report.py --pdf                        # đồng bộ sơ đồ vào báo cáo, xuất HTML/PDF
```

`--as-of` cố định "ngày hôm nay" (dữ liệu mẫu dùng 09/12/2026) để lịch khởi hành và hiệu lực văn bản cho kết quả lặp lại được.

### Chế độ LLM (Claude)

Mặc định (`TOUR_LLM=auto`), trợ lý dùng Claude để viết lại câu trả lời cho tự nhiên hơn **nếu có credential**. Nếu
không có, nó chạy offline bằng template và không tốn phí.

- **Credential:** đặt `CLAUDE_API_KEY=...` (hoặc `ANTHROPIC_API_KEY`) trong file `.env` ở gốc repo. `config.py` tự đọc
  file này; biến môi trường sẵn có được ưu tiên hơn. `.env` đã nằm trong `.gitignore`, không commit file này.
- **Cách khác:** `ant auth login`.
- **Model và effort:** mặc định `claude-haiku-5-5` với effort `low`; đổi bằng `TOUR_LLM_MODEL` và `TOUR_LLM_EFFORT`.
- **Bật/tắt:** cờ `--llm off|on|auto` có trên CLI, server và eval. Trên web, dùng ô "Dùng Claude" cho từng câu.

Claude **không** quyết định trả lời hay từ chối. Mọi con số trong câu trả lời của Claude phải có trong bằng chứng; nếu
không, hệ thống bỏ câu của Claude và dùng câu trả lời template (xem báo cáo).

Kết quả đo với Haiku 5.5 (held-out): độ chính xác 60% (offline 52%), p50/p95 khoảng 1,8/4,6 s, chi phí khoảng
$0,32/1.000 câu.

## Web test console

`python -m tour_assistant.server` mở trang thử nghiệm tại `http://127.0.0.1:8000`. Mỗi tab mở thẳng được bằng URL, ví
dụ `#policy`.

| Tab | Thử được gì |
|---|---|
| Hỏi đáp & truy vết | Hỏi tự do hoặc chọn câu mẫu theo nhóm (thường, chính sách, dữ liệu lỗi, ngoài phạm vi). Mỗi câu hiển thị trạng thái, chế độ, độ trễ, token và chi phí, cùng truy vết đầy đủ: ý định, tour, cờ, nguồn, kiểm tra grounding, bằng chứng, bản nháp template. Có thể đổi `as_of`, bật/tắt Claude, so sánh **offline ↔ Claude** song song |
| Dữ liệu tour | Danh mục tour trong KB và giá thấp nhất sắp tới. Chi tiết từng tour: bảng giá (đánh dấu ngày đã qua, ngày không tồn tại, ngày Tết), các phiên bản, mâu thuẫn giá, văn bản gốc đã trích xuất |
| Chính sách & tính phí | Trạng thái các văn bản (hiệu lực, dự thảo...), điều khoản đã hợp nhất theo Mục và bậc phí hiện hành. Máy tính phí hủy theo phạm vi (nội địa, quốc tế, Tết), số ngày và giá tour |
| Lỗi dữ liệu & ingest | Danh sách vấn đề lọc theo mức độ. **Ingest lại** với `as_of` khác. **Upload** file .docx/.pdf/.txt/.md vào `tours/` hoặc `chinh_sach/` rồi ingest |
| Đánh giá | Chạy bộ dev hoặc held-out (offline hoặc có Claude) với thanh tiến độ. Xem chỉ số và bảng từng câu, lọc câu sai. Mở lại kết quả đã lưu |
| Kiến trúc | 5 sơ đồ Mermaid từ `docs/diagrams/*.mmd`, tải về SVG (cần internet để tải Mermaid từ CDN) |

Server mặc định chỉ nghe trên `127.0.0.1`. Các endpoint ingest, upload và eval dành cho thử nghiệm cục bộ, không có xác
thực.

## API

| Method | Path | Mô tả |
|---|---|---|
| POST | `/api/ask` | `{question, use_llm?, compare?, as_of?}` → `{primary, offline?}`. Mỗi phần gồm `status, answer, sources, flags, intents, tours, mode, latency_ms, usage, cost_usd, grounding, evidence, draft` |
| GET | `/api/health` | as_of, số tour/điều khoản/vấn đề, LLM có sẵn không, model |
| GET | `/api/tours`, `/api/tour?code=` | danh mục tour; chi tiết một tour (bảng giá có `state` past/invalid và `tet`, văn bản gốc) |
| GET | `/api/policy` | văn bản chính sách và điều khoản hợp nhất (kèm văn bản không áp dụng) |
| POST | `/api/fee` | `{scope: domestic\|international\|tet, days, price?}` → `{pct, source, amount, note}` |
| GET | `/api/issues` | vấn đề dữ liệu phát hiện khi ingest |
| POST | `/api/rebuild`, `/api/upload` | ingest lại với `{as_of}`; tải file `{folder, filename, b64}` rồi ingest |
| POST/GET | `/api/eval`, `/api/eval/job?id=`, `/api/eval/saved[?file=]` | chạy eval nền, theo dõi tiến độ, xem kết quả đã lưu |
| GET | `/api/diagrams` | nguồn Mermaid của các sơ đồ kiến trúc |

`status` có 4 giá trị:

- `answered`: đã trả lời;
- `insufficient`: thiếu dữ liệu, chuyển nhân viên;
- `conflict`: dữ liệu mâu thuẫn, hệ thống không tự chọn;
- `out_of_scope`: ngoài phạm vi.

## Cấu trúc

```
scripts/make_sample_data.py   sinh dữ liệu mẫu có lỗi cài sẵn
src/tour_assistant/
  loaders.py        docx/pdf/txt -> text; phát hiện PDF scan, sửa lỗi mã hóa
  textnorm.py       bỏ dấu, tách từ, đọc tiền (đ, triệu, USD), ngày, Tết
  parse_tour.py     tài liệu tour -> bản ghi có cấu trúc + kiểm tra chất lượng
  parse_policy.py   FAQ + văn bản sửa đổi -> chính sách hiệu lực tại ngày as_of, bảng phí hủy
  build_kb.py       ingest, khử trùng lặp, chọn phiên bản, báo cáo lỗi dữ liệu
  retrieval.py      BM25 (unigram + bigram không dấu)
  guard.py          chặn injection/ngoài phạm vi, kiểm tra grounding số liệu
  assistant.py      hiểu câu hỏi -> bằng chứng -> quyết định -> trả lời
  llm.py            Claude (structured output) chỉ để diễn đạt lại
  evaluation.py     chấm điểm tự động (dùng chung cho CLI eval và web)
  cli.py            giao diện dòng lệnh
  server.py         JSON API + web test console (web/index.html)
scripts/render_report.py   đồng bộ sơ đồ vào báo cáo, xuất report.html/.pdf
eval/               bộ câu hỏi dev + held-out, script đánh giá, kết quả
docs/               báo cáo (.md/.html/.pdf), sơ đồ kiến trúc (diagrams/*.mmd), báo cáo lỗi dữ liệu (tự sinh), nhật ký dùng AI
```

Tài liệu: [docs/report.md](docs/report.md) ([PDF](docs/report.pdf)) · [docs/data_issues.md](docs/data_issues.md) · [docs/ai_usage_log.md](docs/ai_usage_log.md)
