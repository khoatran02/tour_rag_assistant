# Nhật ký sử dụng AI

> Repo này được xây dựng cùng **Claude Code (Claude Opus 5.5)** trong một phiên làm việc. Phần dưới do AI ghi lại
> trung thực những gì đã xảy ra; **ứng viên cần đọc lại, bổ sung trải nghiệm của chính mình và chỉ nộp những gì giải
> thích được** (theo quy định của đề).

## AI đã được dùng cho phần nào

| Phần | AI làm gì | Người cần kiểm tra |
|---|---|---|
| Phân tích đề | Đọc đề, phát hiện thư mục dữ liệu không có trong workspace, hỏi lại người dùng → chọn sinh dữ liệu mẫu | Quyết định dùng dữ liệu mẫu |
| Dữ liệu mẫu | Viết `scripts/make_sample_data.py`: 30 tour, FAQ, 3 văn bản sửa đổi, 12 loại lỗi cài sẵn | Lỗi cài sẵn có giống dữ liệu thật không |
| Kiến trúc | Đề xuất "dữ kiện tất định trước, LLM chỉ diễn đạt", 4 trạng thái trả lời, kiểm tra grounding số | Lý do chọn (báo cáo mục 1) |
| Code | Viết toàn bộ `src/`, CLI, JSON API, web test console 6 tab, test đơn vị | Từng module |
| Bộ đánh giá | Viết 47 câu dev + script chấm tự động; **một agent AI độc lập** (không được đọc code) viết 25 câu held-out từ tài liệu gốc | Đáp án kỳ vọng |
| Báo cáo | Soạn `docs/report.md`, 5 sơ đồ Mermaid (`docs/diagrams/`), script xuất PDF, README, file này | Toàn bộ nội dung; sơ đồ có khớp code không |
| Chạy LLM thật | Chạy cả hai bộ eval với Claude Haiku 5.5 (API key của người dùng trong `.env`), đọc từng câu sai để phân loại lỗi do mô hình hay do bộ chấm | Kết luận "không có con số bịa" ở mục 3.3 báo cáo |

## AI đã sai ở đâu và phát hiện bằng cách nào

| # | Sai lầm của AI | Phát hiện bằng | Sửa |
|---|---|---|---|
| 1 | Bộ nhận diện tiêu đề mục coi ô tiêu đề bảng "Ghi chú" (nằm riêng một dòng khi trích PDF) là tiêu đề mục → **toàn bộ 8 tour dạng PDF mất bảng giá** | `docs/data_issues.md` báo "Không tìm thấy bảng giá" đúng ở 8 file PDF – quá trùng hợp để là lỗi dữ liệu | Chỉ coi là tiêu đề nếu viết HOA hoặc kết thúc bằng ":" |
| 2 | PDF ngắt dòng giữa câu làm chính sách trẻ em bị cắt đôi và lẫn tiêu đề cột "Giá trẻ em 5–11 tuổi (VNĐ)" | In thử `kb.json`, thấy câu cụt "tuổi trở lên: tính như người lớn." | Hàm `unwrap()` nối dòng bắt đầu bằng chữ thường; loại dòng tiêu đề bảng |
| 3 | Phiên bản đầu của script sinh lỗi mã hóa dùng `errors="replace"` → mất byte, lỗi **không thể** sửa ngược (chữ "Đ", "ề", "ọ" đều thành `�`) | Khi thiết kế hàm sửa: thử liệt kê các byte có thể → nhận ra nhập nhằng | Sinh lỗi theo kiểu "sloppy cp1252" (giống công cụ thực tế) để có thể khôi phục; nếu dữ liệu thật mất byte thì báo lỗi, không đoán |
| 4 | Danh sách từ khóa "ngoài phạm vi" ban đầu có `benh`, `thuoc` → sẽ chặn nhầm "dịch bệnh" (chính sách bất khả kháng) và chữ "thuộc" (bỏ dấu = "thuoc") | Rà lại code trước khi chạy | Bỏ hai từ khóa đó |
| 5 | Kiểm tra grounding báo nhầm "2.000.000đ" là số bịa khi khách hỏi "dưới 2 triệu" | Bộ đánh giá (câu N18) | Cho phép các số tiền đọc được từ chính câu hỏi |
| 6 | Câu "đang khuyến mãi chỉ từ 5.490.000đ đúng không?" không được nhận là câu hỏi về giá → trả lời tổng quan, không cảnh báo giá quảng cáo sai | Bộ đánh giá (H03) | Thêm "khuyến mãi"/số tiền vào nhận diện ý định giá |
| 7 | Ngưỡng độ phủ từ khóa 0.5 quá lỏng: "Công ty có tuyển hướng dẫn viên không?" được trả lời bằng mục "không bao gồm tiền tip hướng dẫn viên" | Bộ đánh giá (O09) | Nâng ngưỡng lên 0.66. **Rủi ro: tinh chỉnh trên chính bộ dev** → vì vậy có bộ held-out |
| 8 | Bộ lọc "tour dịp Tết" và câu so sánh 2 tour bị bỏ qua (liệt kê tất cả tour / trả lời tổng quan) | Thử tay các câu ngoài bộ eval | Thêm lọc Tết và phần so sánh giá |
| 9 | Dùng `locals().get(...)` như một cờ trạng thái – chạy được nhưng khó đọc, dễ sai | Tự rà lại code | Thay bằng biến cờ tường minh |
| 11 | Regex ý định khớp theo chuỗi con sau khi bỏ dấu: "bao **lu**ôn" khớp "bão lũ" → chèn điều khoản bất khả kháng vào câu hỏi về visa | Bộ held-out (X22) | **Chưa sửa** (giữ held-out sạch) – ghi vào hướng cải tiến |
| 12 | Hệ thống không tính toán (tiền cọc, phí hủy "hôm nay", tổng tiền), không áp luật "từ 12 tuổi tính người lớn" | Bộ held-out (X06, X09, X11–X13, X18) | **Chưa sửa** – ghi vào hướng cải tiến |
| 13 | Bộ chấm báo nhầm "số không có nguồn" khi tài liệu ghi "2,49 triệu" còn câu trả lời ghi 2.490.000đ | Đọc lại từng câu sai của held-out | Ghi rõ trong báo cáo; chưa sửa bộ chấm để không thay đổi số liệu đã chạy |
| 10 | Rủi ro phương pháp: cùng một AI viết hệ thống **và** bộ câu hỏi dev → điểm dev 100% không đáng tin | Nhận thức khi thấy điểm tuyệt đối | Tách bộ held-out do agent độc lập viết, chạy **một lần, không tinh chỉnh**: 52% đúng, 16% bịa/sai (so với 100%/0% trên dev) |
| 14 | Ước tính token cho chế độ LLM (2,5 ký tự/token cộng 150 token suy nghĩ) **thấp hơn thực tế khoảng 2 lần**: ước 527, đo được 1.031 token vào mỗi câu. Chi phí thật của Haiku là $0,23–0,32 mỗi 1.000 câu, không phải $0,17 | Chạy eval với API thật, so với số ước tính cũ | Báo cáo dùng số đo; bộ chấm ưu tiên `usage` thật, chỉ ước tính khi chạy offline |
| 15 | Prompt yêu cầu Claude giữ ghi chú "dự thảo không áp dụng", nhưng Claude vẫn bỏ mất ghi chú này ở H10 | Eval chế độ LLM | **Chưa sửa.** Đề xuất trong báo cáo: code kiểm tra mọi dòng "Lưu ý" của bản nháp còn trong câu trả lời |
| 16 | Claude hạ trạng thái xuống `insufficient` với câu chỉ trả lời được một phần (H04, H06, H18; held-out tăng từ chối thừa từ 0% lên 20%) | Eval chế độ LLM, đọc từng câu | Phần lớn là từ chối trung thực vì bản nháp thiếu đáp án; ghi trong báo cáo, chưa đổi luật |
| 17 | Tự động chấm báo "bịa/sai" ở N08/H16 (Claude nhắc mức cũ "thay cho 30%") và X18 (2,49 triệu so với 2.490.000đ). Nếu đọc số liệu thô sẽ tưởng là bịa | Đọc từng câu bị gắn cờ | Báo cáo ghi rõ: kiểm tra thủ công 72 câu LLM, không có con số bịa |
| 18 | Thử dựng sơ đồ bằng mermaid-cli (Chrome chạy `--no-sandbox`); lệnh bị bộ phân loại an toàn của môi trường chặn | Lệnh bị từ chối | Không thử lách. Chuyển sang vẽ Mermaid trong trình duyệt (tab Kiến trúc, tải SVG), xuất PDF bằng Chrome headless chạy sandbox bình thường (`scripts/render_report.py`) |
| 19 | Sơ đồ pipeline ban đầu thiếu nhánh "Claude chỉ được hạ trạng thái" và mô hình dữ liệu thiếu `grounding`, `cost_usd` | Đối chiếu sơ đồ với `assistant.py` khi viết báo cáo | Sửa `.mmd`. Báo cáo lấy sơ đồ trực tiếp từ các file `.mmd` để không lệch nhau |
| 20 | Bản báo cáo đầu có sơ đồ dài 7 trang, vượt giới hạn 5 trang | Đếm trang PDF bằng pypdf và xem ảnh từng trang | Thân bài giữ sơ đồ tổng quan; các sơ đồ chi tiết chuyển sang Phụ lục A–D |
## Những gì AI chưa làm được / chưa kiểm chứng

- **Chế độ LLM đã chạy thật** với Haiku 5.5 trên cả hai bộ eval. Model lớn hơn (Sonnet, Opus) **chưa chạy**; chi phí
  của chúng trong báo cáo được tính từ số token đo với Haiku.
- **Chưa chạy trên dữ liệu thật** của đề.
- **Web test console được kiểm tra bằng:**
  - curl cho mọi endpoint, gồm các trường hợp lỗi: upload sai thư mục, sai đuôi file, đường dẫn `../`, base64 hỏng,
    chạy hai lượt eval cùng lúc;
  - ảnh chụp headless Chrome cho từng tab;
  - 4 test đơn vị gọi trực tiếp các handler.

  Chưa có test tự động cho phần JavaScript ngoài kiểm tra cú pháp bằng `node --check`.
- **File `.env`:** AI không đọc và không in API key. Key chỉ được `config.py` nạp vào biến môi trường lúc chạy.
