# Báo cáo – Trợ lý tư vấn tour trên dữ liệu không hoàn hảo

**Phạm vi.** Thư mục dữ liệu thật chưa có khi làm bài. Vì vậy mọi kết quả dưới đây chạy trên **bộ dữ liệu mẫu tự sinh**,
gồm 30 tour .docx/.pdf, FAQ hủy/đổi và 3 văn bản sửa đổi, có cài sẵn 12 nhóm lỗi mô phỏng dữ liệu vận hành. Khi có
dữ liệu thật, chỉ cần chép vào `data/raw/` rồi ingest lại; parser có thể cần chỉnh (xem mục 4). Chế độ LLM được đo thật
bằng Claude Haiku 5.5. Các sơ đồ dưới đây lấy từ `docs/diagrams/*.mmd`, cũng là nguồn của tab "Kiến trúc" trên web.

## 1. Kiến trúc

### 1.1 Thành phần

<!-- diagram:1_overview -->

```mermaid
flowchart LR
  subgraph SRC["Nguồn dữ liệu (data/raw)"]
    T["Tài liệu tour<br/>.docx / .pdf"]
    P["FAQ chính sách hủy/đổi<br/>+ văn bản sửa đổi"]
  end
  subgraph ING["Ingest – chạy offline khi dữ liệu đổi"]
    L["loaders.py<br/>trích text, PDF scan,<br/>sửa lỗi mã hóa"]
    B["build_kb.py<br/>khử trùng lặp, parse,<br/>chọn phiên bản, kiểm tra"]
  end
  KB[("data/kb.json<br/>tour × ngày × giá<br/>chính sách hiệu lực<br/>văn bản gốc")]
  ISS["docs/data_issues.md<br/>/api/issues"]
  subgraph RT["Runtime – mỗi câu hỏi"]
    A["assistant.py<br/>guard → hiểu câu hỏi →<br/>bằng chứng → quyết định"]
    R["retrieval.py<br/>BM25 không dấu"]
    G["guard.py<br/>injection, ngoài phạm vi,<br/>grounding số"]
    LLM["llm.py<br/>Claude Haiku 5.5<br/>(chỉ diễn đạt lại)"]
  end
  subgraph UI["Giao diện"]
    CLI["CLI"]
    WEB["Web test console<br/>+ JSON API"]
    ZALO["Website / Zalo OA<br/>(tích hợp sau)"]
  end
  EV["Bộ đánh giá<br/>dev 47 câu · held-out 25 câu"]
  T --> L
  P --> L
  L --> B --> KB
  B --> ISS
  KB --> A
  A <--> R
  A <--> G
  A -. "chỉ khi status = answered" .-> LLM
  CLI --> A
  WEB --> A
  ZALO -.-> WEB
  EV --> A
```

Hệ thống chia làm hai pha:

- **Ingest** chạy một lần mỗi khi dữ liệu đổi. Pha này biến tài liệu lộn xộn thành **dữ kiện có cấu trúc**: bảng tour ×
  ngày × giá và bậc phí hủy (khoảng ngày → %) đã hợp nhất theo ngày hiệu lực. Đồng thời nó sinh báo cáo lỗi dữ liệu cho
  người vận hành. Luồng chi tiết và các điểm quyết định nằm ở Phụ lục B.
- **Runtime** trả lời từng câu hỏi bằng tra cứu tất định trên KB trong bộ nhớ, dưới 1 ms. Claude chỉ được gọi để viết
  lại câu đã có sẵn đáp án.

### 1.2 Hợp đồng với Claude (`llm.py`)


- *Đầu vào:* 6 luật hệ thống (chỉ dùng bằng chứng; giữ nguyên mọi con số; không quy đổi tiền; giữ ghi chú dự thảo/mâu
  thuẫn; ...), câu hỏi, danh sách bằng chứng và bản nháp template.
- *Đầu ra:* `{status: answered|insufficient, answer}` qua structured output (`messages.parse` + Pydantic). Cấu hình:
  adaptive thinking, effort thấp.
- *Ba lớp chặn:*
  1. Claude không bao giờ thấy câu hỏi đã bị code xếp `conflict`/`insufficient`/`out_of_scope`.
  2. Claude chỉ được **hạ** trạng thái, không được nâng.
  3. Mọi con số trong câu của Claude phải có trong bằng chứng hoặc câu hỏi. Nếu không, câu của Claude bị bỏ và hệ thống
     trả bản template (`llm_rejected_ungrounded`). Lỗi API hay refusal cũng rơi về template, nên hệ thống không bao giờ
     im lặng.

### 1.3 Quyết định chính và lý do

1. **Dữ kiện có cấu trúc trước, RAG sau.** Giá, ngày khởi hành và phí hủy chiếm phần lớn câu hỏi, và sai một con số là
   thiệt hại thật, nên chúng được tra cứu tất định. Chỉ phần mô tả tự do (lịch trình, ghi chú) dùng truy hồi.
2. **Code quyết định trả lời hay từ chối, LLM chỉ diễn đạt.** Khi dữ liệu mâu thuẫn, mô hình không có cơ hội "chọn đại"
   một giá. Hệ thống vẫn chạy đầy đủ khi không có API key, với chi phí 0.
3. **Bốn trạng thái thay vì "trả lời / không biết".** `conflict` cần đội dữ liệu sửa; `insufficient` cần nhân viên tư
   vấn. Trạng thái và các cờ (`price_conflict`, `past_date`...) được trả qua API để kênh Zalo/web tự chuyển cho nhân
   viên.
4. **Chính sách hợp nhất theo ngày hiệu lực** (giả định):
   - văn bản dự thảo hoặc không có ngày hiệu lực thì không áp dụng;
   - văn bản hiệu lực trong tương lai thì chưa áp dụng;
   - nhiều sửa đổi cùng một mục thì văn bản hiệu lực muộn nhất thắng;
   - sửa đổi ghi "giữ nguyên" chỉ thay khoảng được nêu.
5. **BM25 không dấu thay vì vector DB.** Với khoảng 200 đoạn, BM25 trên unigram và bigram chạy dưới 1 ms, giải thích
   được, hiểu cả câu gõ không dấu. Ngưỡng độ phủ ≥ 66% chặn việc trả lời bằng đoạn "na ná".
6. **Giao diện chỉ dùng thư viện chuẩn** (`http.server`): CLI, JSON API và **web test console** 6 tab:
   - hỏi đáp kèm truy vết (ý định, tour, cờ, bằng chứng, bản nháp, grounding) và so sánh offline ↔ Claude;
   - dữ liệu tour;
   - chính sách và máy tính phí hủy;
   - lỗi dữ liệu, upload và ingest lại;
   - chạy eval;
   - sơ đồ kiến trúc, xuất được SVG.

**Giả định khác:**

- "Hôm nay" là tham số `as_of`; eval cố định ngày 09/12/2026.
- Mùng 1 Tết lấy từ bảng cố định (06/02/2027), cửa sổ Tết ±7 ngày.
- Giá USD báo nguyên văn, không quy đổi vì không có tỷ giá.

### 1.4 Pipeline một câu hỏi

Sơ đồ đầy đủ ở Phụ lục A; trình tự gọi ở Phụ lục C.

1. **Chuẩn hóa** câu hỏi: bỏ dấu, chữ thường, sửa lỗi viết liền (dalat → da lat).
2. **Guard:** prompt injection, đòi giảm giá, hoặc câu ngoài phạm vi (thời tiết, tỷ giá, code...) được xếp
   `out_of_scope`.
3. **Hiểu câu hỏi** bằng regex và alias:
   - ý định: giá, ngày, lịch trình, bao gồm, hủy, đổi, hoàn tiền...;
   - tour được nhắc tới (tên, mã, tên file);
   - ngày hoặc số ngày trong câu.
4. **Thu thập bằng chứng**, theo loại câu hỏi:
   - chính sách: bậc phí nội địa, quốc tế hoặc Tết hiệu lực tại `as_of`, kèm ghi chú dự thảo;
   - tour: giá theo ngày, lịch sắp tới đã lọc ngày qua, lịch trình;
   - danh sách hoặc so sánh tour: lọc theo vùng, điểm đi, ngân sách, tháng, Tết;
   - câu tự do: BM25.
5. **Code quyết định trạng thái:** `conflict`, `insufficient` hoặc `answered`. Kết quả `answered` kèm bản nháp template
   và nguồn.
6. **Nếu bật LLM, chỉ với câu `answered`:** Claude viết lại, rồi qua kiểm tra grounding số. Đầu ra cuối gồm status,
   answer, sources, flags, mode, latency và usage.

## 2. Vấn đề dữ liệu phát hiện và cách xử lý

`build_kb` sinh `docs/data_issues.md`: 17 vấn đề, trong đó 2 ở mức error. Kết quả **phát hiện đủ 12/12 nhóm lỗi cài
sẵn**. Tuy vậy, một reviewer độc lập tìm thêm 6 mâu thuẫn ngữ nghĩa mà bộ phát hiện bỏ sót (mục 3.4).

| Vấn đề | Ví dụ | Xử lý |
|---|---|---|
| Hai phiên bản cùng ngày cập nhật, giá khác nhau | Phú Quốc `.docx` và `_final_v2.docx`, lệch 300.000đ | **Không tin tên file** ("final_v2"). Đánh dấu `price_conflict`, không báo giá, vẫn báo ngày khởi hành vì hai bản thống nhất |
| Phiên bản cũ/mới | Nha Trang `_cu` (09/2026) và `_capnhat_T11` (11/2026) | Lấy bản có ngày "Cập nhật" mới nhất |
| Bản sao y hệt | `Copy of Tour_CatBa...` | Khử trùng lặp theo SHA-256 |
| Giá quảng cáo khác bảng giá | Đà Nẵng "chỉ từ 5.490.000đ", bảng thấp nhất 5.990.000đ | Chỉ dùng giá trong bảng; đính chính khi khách hỏi về khuyến mãi |
| Ngày không tồn tại | Quảng Bình 31/02/2027 | Loại khỏi lịch; nếu khách hỏi đúng ngày đó thì nói rõ |
| Ngày đã qua | Đà Lạt 07/11 và 21/11/2026 | Không đưa vào "lịch sắp tới"; gợi ý ngày gần nhất |
| Định dạng giá lẫn lộn | "2,49 triệu", "39900000 VND", "USD 2,390" | Chuẩn hóa thành số + đơn vị; USD giữ nguyên |
| Không có giá | Côn Đảo ghi "Liên hệ" | Trả `insufficient`, chuyển nhân viên |
| Số ngày không thống nhất | Sa Pa: "4N3D", mã 4N3D, lịch trình 3 ngày, tên file 3N2D | Hỏi số ngày → `conflict`; hỏi lịch trình → trả lời kèm LƯU Ý |
| PDF scan không có text | Mông Cổ | Ghi nhận theo tên file; khách hỏi thì báo "có tài liệu nhưng chưa đọc được" |
| Lỗi mã hóa | Mộc Châu (UTF-8 đọc nhầm thành cp1252) | Tự sửa ngược, giữ cảnh báo |
| File nháp rỗng | `Tour_moi_DRAFT.docx` | Bỏ qua, ghi vào báo cáo |
| Văn bản dự thảo | Sửa đổi 03/2026 "miễn phí hủy" | Không áp dụng; nói rõ là dự thảo khi khách hỏi đúng chủ đề |
| Một mục bị sửa nhiều lần | Mục 4.1 hoàn tiền: 7 → 10 → 15 ngày | Lấy văn bản hiệu lực muộn nhất |

## 3. Đánh giá và phân tích lỗi

### 3.1 Cách chấm

Bộ chấm tự động nằm trong `src/tour_assistant/evaluation.py`.

- **Đúng:** trạng thái nằm trong danh sách chấp nhận, câu trả lời chứa mọi chuỗi bắt buộc và không chứa chuỗi cấm (giá
  cũ, mức phí đã bị sửa).
- **Bịa/sai:** câu trả lời chứa chuỗi cấm, hoặc khẳng định khi lẽ ra phải từ chối, hoặc có con số không có trong nguồn
  được trích dẫn.

Có hai bộ câu hỏi:

- **Dev** (47 câu): tôi tự viết và dùng để sửa lỗi, nên kết quả lạc quan.
- **Held-out** (25 câu): một agent độc lập viết chỉ từ tài liệu gốc, không xem code. Mỗi chế độ chạy đúng một lần, không
  tinh chỉnh.

### 3.2 Kết quả đo

| Bộ · chế độ | Chính xác | Bịa/sai (tự động) | Trạng thái đúng | Từ chối thừa | p50 / p95 | $ / 1.000 câu |
|---|---|---|---|---|---|---|
| **Held-out · offline** | **52%** | 16% | 88% | 0% | 0,5 / 0,8 ms | 0 |
| **Held-out · Claude Haiku 5.5** | **60%** | 8% | 76% | 20% | 1,8 / 4,6 s | **0,32** |
| Dev · offline | 100% | 0% | 100% | 0% | 0,4 / 0,7 ms | 0 |
| Dev · Claude Haiku 5.5 | 85% | 4% | 94% | 6% | 1,5 / 3,9 s | 0,23 |

Chi phí đo từ `usage` thật của API.

- **Token mỗi câu:** dev 1.031 vào / 246 ra, có 68% câu gọi Claude; held-out 1.329 vào / 365 ra, có 84% câu gọi Claude.
- **Model khác, cho 1.000 câu:** Sonnet 5.5 khoảng $4,5–6,3; Opus 5.5 khoảng $9,1–12,6.
- **Ước tính trước khi có API key thấp hơn thực tế khoảng 2 lần** (527 so với 1.031 token vào).
- Chi phí LLM không phải điểm nghẽn: dùng Haiku, 1 triệu câu hết khoảng 300 USD. Thứ đắt là một câu báo sai giá.
- Độ trễ chủ yếu do lời gọi Claude (p95 khoảng 4–5 s); có thể giảm bằng streaming ra kênh chat.

**Con số đáng tin là held-out: 52% (offline) và 60% (có Claude).** Khoảng cách giữa dev và held-out cho thấy phần hiểu
câu hỏi viết bằng luật đã bị "học thuộc" bộ dev.

### 3.3 Phân tích lỗi

**Offline, held-out: 12 câu sai, nhóm theo nguyên nhân gốc.**

| Nguyên nhân | Câu | Biểu hiện | Gốc rễ |
|---|---|---|---|
| **Không tự tính toán** | X06, X11–X13, X18 | Đưa đúng nguyên liệu (giá, bậc phí, luật cọc) nhưng không ra con số cuối (vd. 50% × 7.990.000) | Cố ý không cho LLM tự tính, nhưng còn thiếu bước tính tất định (số ngày làm việc tới ngày khởi hành, × giá × số khách) |
| **Định tuyến ý định sai** | X03, X04, X10, X25 | "dời ngày" không được nhận là đổi ngày; ý định "giá" lấn các ý định khác; "viết caption Facebook" bị xếp `insufficient` | Regex ý định dựa trên từ khóa của bộ dev |
| **Sai luật trẻ em** | X09 ⚠ | Bé 12 tuổi nhưng vẫn liệt kê giá trẻ em | Code không đọc tuổi trong câu hỏi |
| **Trả lời lạc đề** | X23 ⚠ | Hỏi phụ thu phòng đơn (tài liệu không có mức) thì nhận về bảng giá tour | Thiếu bước kiểm tra "câu trả lời có chứa thứ khách hỏi không" |
| Bất đồng nhãn | X20 ⚠ | Hỏi ngày 31/02: hệ thống trả "ngày không tồn tại" kèm ngày gần nhất | Câu trả lời an toàn; nhãn dev và held-out mâu thuẫn nhau ở chính ca này |

Ngoài ra, X18 bị bộ chấm đánh dấu "số không có nguồn" vì nguồn ghi "2,49 triệu" còn câu trả lời ghi 2.490.000đ. Đây là
lỗi của bộ chấm; giá trả lời là đúng.

**Claude thay đổi gì trên held-out**

Không có câu nào đang đúng bị làm sai; 2 câu sai được sửa.

| Thay đổi | Chi tiết |
|---|---|
| **Sửa câu lạc đề** | X23 (phụ thu phòng đơn) và X20 (ngày 31/02): Claude nhận ra bản nháp template không trả lời câu hỏi và tự hạ xuống `insufficient` |
| **Cải thiện X09** | Claude nêu đúng "12 tuổi tính như người lớn, 5.290.000đ". Câu trả lời vẫn ghi giá trẻ em "tham khảo", nên bộ chấm vẫn tính là sai |
| **Từ chối thừa tăng từ 0% lên 20%** | X03, X10, X11, X12 và X18 bị hạ xuống `insufficient`. Cả năm câu đều đã sai ở chế độ offline vì bản nháp thiếu đáp án (thiếu phép tính, sai mục). Claude từ chối **trung thực** thay vì trả lời thiếu |
| **Không bịa số** | Kiểm tra thủ công cả 72 câu ở chế độ LLM: **không có con số bịa**. Các cờ ⚠ còn lại là do bộ chấm chặt (X18; N08/H16 nhắc mức cũ "thay cho 30%") |
| **Grounding chặn 1 câu** | N14: Claude viết lại danh sách tour kèm một con số không có trong bằng chứng, nên hệ thống trả bản template |

**Điểm yếu của Claude trên bộ dev** (85% so với 100% offline):

- H10: bỏ mất ghi chú "văn bản dự thảo không áp dụng", vi phạm luật số 4 của prompt. Đây là lỗi thật duy nhất trong
  nhóm này.
- H03: thiếu từ khóa "lưu ý", nhưng nội dung câu trả lời vẫn đúng.
- H04, H06, H18: hạ trạng thái các câu chỉ trả lời được một phần (ngày 31/02, giá USD khi khách hỏi tiền Việt, tour 5N4D
  không có). Các câu trả lời này hợp lý, nhưng lệch nhãn.

### 3.4 Đối chiếu bộ phát hiện lỗi dữ liệu

Agent held-out liệt kê 22 vấn đề dữ liệu. Bộ phát hiện bắt được mọi lỗi cài sẵn nhưng **bỏ sót 6 mâu thuẫn ngữ nghĩa**:

- tour Campuchia đi xe qua cửa khẩu nhưng mục "bao gồm" ghi vé máy bay;
- tour Hạ Long ngủ trên du thuyền nhưng mục "bao gồm" ghi khách sạn 3–4 sao;
- dòng "Phụ thu phòng đơn" bị lặp;
- nhãn "Tết" trong bảng giá ghi không nhất quán;
- sau khi Mục 2.4 bị thay toàn bộ, chính sách cho các dịp lễ khác bị bỏ trống;
- metadata của file không dùng được để xác định phiên bản.

Loại lỗi này cần LLM hoặc người duyệt ở bước ingest.

## 4. Hạn chế và hướng cải tiến

**Hạn chế**

- **Chưa chạy trên dữ liệu thật.** Parser dựa vào bố cục của dữ liệu mẫu (tiêu đề viết HOA, "Mã tour:", mỗi ngày một
  dòng trong bảng giá, "Sửa đổi Mục x.y"). Việc đầu tiên khi có dữ liệu thật: chạy ingest, đọc `data_issues.md` (hoặc
  tab Lỗi dữ liệu), rồi chỉnh parser.
- **Hiểu câu hỏi bằng luật.** Cách này chính xác và giải thích được nhưng dễ trượt với cách hỏi lạ ("tour đó", nhiều ý
  trong một câu). Hệ thống chưa có hội thoại nhiều lượt.
- **Chưa tính toán.** Hệ thống chưa tính tổng tiền, tiền cọc, hay số ngày làm việc tới ngày khởi hành.
- **Grounding chỉ kiểm tra số.** Một câu sai về chữ (ví dụ đổi "có bao gồm" thành "không bao gồm") hoặc thiếu ghi chú bắt
  buộc (như H10) chưa bị chặn tự động.
- **Eval còn nhỏ.** 25 câu held-out do một agent AI viết, chưa phải câu hỏi thật của khách; nhãn có thể bất đồng (X20 so
  với H04). Điểm dev bị lạc quan vì cùng một AI viết hệ thống và câu hỏi.
- **Thiếu dữ liệu ngoài.** Không có số chỗ trống theo thời gian thực, tỷ giá, hay thông tin visa, nên các câu này luôn
  được chuyển nhân viên.

**Hướng cải tiến** (theo thứ tự ưu tiên)

1. **Bước tính tất định.** Code tính số ngày làm việc tới ngày khởi hành theo Mục 2.1 (cần lịch ngày lễ), phí hủy (% ×
   giá × số khách), tiền cọc và tổng tiền theo tuổi từng khách. LLM chỉ diễn đạt kết quả. Theo phân tích lỗi held-out, bước
   này sửa được 5/12 câu sai.
2. **Kiểm tra đầu ra bằng code.**
   - Mọi dòng "Lưu ý" trong bản nháp (dự thảo, mâu thuẫn) phải còn trong câu của Claude.
   - Chỉ chấp nhận việc Claude hạ trạng thái khi kèm lý do, rồi đưa vào hàng đợi nhân viên.
   - Khớp từ khóa theo ranh giới từ, và thêm từ đồng nghĩa ("dời", "lùi", "bao luôn").
3. **Ingest có người duyệt.**
   - Dùng LLM trích xuất có cấu trúc (theo JSON schema) để thay regex khi bố cục tài liệu đa dạng, và để bắt các mâu thuẫn
     ngữ nghĩa nêu ở mục 3.4.
   - Nhân viên xác nhận trên tab Lỗi dữ liệu trước khi bản mới được đưa vào KB.
   - Về lâu dài, bảng giá nên lấy thẳng từ hệ thống đặt tour.
4. **Hiểu câu hỏi bằng LLM.** Claude phân loại ý định và trích thực thể (structured output); luật hiện tại trở thành lớp
   kiểm tra. Thêm bộ nhớ hội thoại cho kênh Zalo.
5. **Truy hồi lai.** Kết hợp BM25 với embedding đa ngôn ngữ, và thêm reranker khi số tài liệu tăng.
6. **Đánh giá liên tục.**
   - Xây bộ câu hỏi từ log thật, có nhãn của nhân viên tư vấn.
   - Chạy bộ này trước mỗi lần đổi dữ liệu hoặc prompt (đã có sẵn trong tab Đánh giá).
   - Theo dõi tỷ lệ chuyển nhân viên và số khiếu nại sai giá.

<div class="pagebreak"></div>

## Phụ lục A – Pipeline xử lý một câu hỏi

<!-- diagram:3_query -->

```mermaid
flowchart TD
  Q["Câu hỏi của khách<br/>→ chuẩn hóa: bỏ dấu, chữ thường, sửa viết liền"] --> G{"Prompt injection / đòi giảm giá /<br/>ngoài phạm vi (thời tiết, tỷ giá, code...)?"}
  G -->|có| OOS["out_of_scope<br/>từ chối lịch sự"]
  G -->|không| U["Hiểu câu hỏi (regex + alias)<br/>ý định: giá, ngày, lịch trình, bao gồm, hủy, đổi, hoàn tiền...<br/>tour: tên, mã, tên file · ngày / số ngày trong câu"]
  U --> E1["Chính sách<br/>bậc phí nội địa / quốc tế / Tết<br/>Mục hiệu lực + ghi chú dự thảo"]
  U --> E2["Tour<br/>giá theo ngày, lịch sắp tới,<br/>lịch trình, bao gồm, số ngày"]
  U --> E3["Danh sách / so sánh<br/>vùng, điểm đi, ngân sách,<br/>tháng, Tết"]
  U --> E4["Câu tự do: BM25<br/>điểm ≥ 4, độ phủ từ ≥ 66%"]
  E1 & E2 & E3 & E4 --> D{"Quyết định trạng thái<br/>BẰNG CODE"}
  D -->|"dữ liệu tự mâu thuẫn"| CF["conflict<br/>nêu rõ, chuyển nhân viên"]
  D -->|"thiếu dữ liệu / file không đọc được"| INS["insufficient<br/>chuyển nhân viên"]
  D -->|đủ| ANS["answered<br/>bản nháp template + nguồn"]
  ANS -->|"LLM bật"| C["Claude Haiku 5.5 viết lại<br/>structured output {status, answer}"]
  ANS -->|"LLM tắt"| OUT
  C --> GR{"Mọi con số có<br/>trong bằng chứng?"}
  GR -->|"không"| FB["Dùng bản nháp template<br/>llm_rejected_ungrounded"]
  C -->|"lỗi API / refusal"| FB2["Dùng bản nháp template<br/>llm_error_fallback"]
  GR -->|"có"| DG["Nhận câu của Claude; nếu Claude trả insufficient<br/>thì hạ trạng thái (chỉ được hạ, không được nâng)"]
  DG --> OUT
  FB --> OUT
  FB2 --> OUT
  CF --> OUT
  INS --> OUT
  OOS --> OUT
  OUT(["Trả lời + status + nguồn + cờ"])
```

<div class="pagebreak"></div>

## Phụ lục B – Luồng ingest và kiểm tra dữ liệu

<!-- diagram:2_ingest -->

```mermaid
flowchart TD
  F["File trong data/raw"] --> X{"Định dạng?"}
  X -->|docx| D["python-docx<br/>đoạn + bảng theo thứ tự"]
  X -->|pdf| PD["pypdf extract_text"]
  X -->|txt / md / doc| TX["UTF-8 → cp1258;<br/>.doc qua LibreOffice"]
  D --> M
  PD --> S{"Có lớp text?"}
  S -->|không| UR["Đánh dấu KHÔNG ĐỌC ĐƯỢC<br/>giữ alias từ tên file"]
  S -->|có| M
  TX --> M
  M["Sửa lỗi mã hóa<br/>UTF-8 đọc nhầm cp1252"] --> H{"Trùng SHA-256<br/>với file trước?"}
  H -->|có| DUP["Bỏ bản sao → issue info"]
  H -->|không| C{"Phân loại"}
  C -->|chính sách| PP["parse_policy<br/>số hiệu, ngày hiệu lực,<br/>Mục x.y / Điều n → Sửa đổi Mục x.y"]
  C -->|tour| TP["parse_tour<br/>trường header, lịch trình,<br/>bảng giá theo ngày, bao gồm"]
  C -->|rỗng / không rõ| UR
  TP --> QC["check_tour<br/>số ngày lệch, ngày không tồn tại,<br/>ngày đã qua, giá 'Liên hệ', USD,<br/>giá quảng cáo &lt; bảng giá, định dạng lạ"]
  QC --> V{"Nhiều bản<br/>cùng mã tour?"}
  V -->|1 bản| OK["Bản ghi tour"]
  V -->|ngày cập nhật khác nhau| NEW["Lấy bản mới nhất<br/>bản cũ → superseded"]
  V -->|cùng ngày, giá khác| CF["price_conflict<br/>giữ cả hai, KHÔNG chọn"]
  NEW --> OK
  CF --> OK
  PP --> ST{"Trạng thái văn bản"}
  ST -->|dự thảo / thiếu ngày hiệu lực| IGN["Không áp dụng → issue warn"]
  ST -->|hiệu lực tương lai| FUT["Chưa áp dụng"]
  ST -->|đang hiệu lực| CON["Hợp nhất theo Mục:<br/>sửa đổi muộn nhất thắng;<br/>'giữ nguyên' → chỉ thay khoảng được nêu"]
  CON --> RULE["Bảng bậc phí hủy<br/>(lo, hi, %) theo nội địa / quốc tế / Tết"]
  OK --> KB[("kb.json")]
  RULE --> KB
  UR --> KB
  DUP --> REP["data_issues.md"]
  QC --> REP
  CF --> REP
  IGN --> REP
```

<div class="pagebreak"></div>

## Phụ lục C – Trình tự một câu hỏi chính sách

<!-- diagram:4_sequence -->

```mermaid
sequenceDiagram
  autonumber
  actor K as Khách (web/Zalo)
  participant API as server.py /api/ask
  participant A as Assistant
  participant KB as kb.json (bộ nhớ)
  participant C as Claude API
  K->>API: "Hủy tour nội địa trước 10 ngày mất bao nhiêu?"
  API->>A: ask(question, use_llm)
  A->>A: guard: không injection, không ngoài phạm vi
  A->>A: ý định = cancel · phạm vi = nội địa · days = 10
  A->>KB: bậc phí Mục 2.2 hiệu lực ngày as_of
  KB-->>A: 8–14 ngày → 25% (Sửa đổi 01/2025 Điều 1)<br/>+ dự thảo 03/2026 không áp dụng
  A->>A: status = answered · câu template + nguồn
  alt LLM bật
    A->>C: system rules + bằng chứng + bản nháp
    C-->>A: {status: answered, answer: "..."}
    A->>A: grounding: 10, 25%, 2.1... đều có trong bằng chứng ✓
  end
  A-->>API: Response(status, answer, sources, flags, mode, latency, usage)
  API-->>K: JSON / hiển thị
```

## Phụ lục D – Mô hình dữ liệu

<!-- diagram:5_datamodel -->

```mermaid
classDiagram
  class Tour {
    code: str
    name: str
    region: domestic|international
    duration_days / nights
    depart_from, transport
    updated: date
    itinerary: list~str~
    prices: list~PriceRow~
    price_status: table|contact|missing
    child_policy, includes, excludes
    headline_prices
    price_conflict: versions|null
    duration_sources: dict
    issues: list~str~
  }
  class PriceRow {
    date: date|null
    adult, child: number
    currency: VND|USD
    note
  }
  class PolicyDoc {
    doc_id, path
    kind: base|amendment
    status: in_force|draft|not_yet_effective|no_effective_date
    effective: date
    clauses: Mục/Điều → text
    targets: Điều → Mục
  }
  class ClauseView {
    clause: "2.2"
    base_text
    amendments: in force, oldest→newest
    rules: list~FeeRule~
    scope: domestic|international|tet|general
  }
  class FeeRule {
    lo, hi: days
    pct: int
    source
  }
  class Response {
    status: answered|insufficient|conflict|out_of_scope
    answer, draft
    sources, flags, intents, tours
    evidence
    mode: offline|llm|llm_rejected_ungrounded|llm_error_fallback
    grounding: checked, ungrounded
    latency_ms, usage, cost_usd
  }
  Tour "1" *-- "many" PriceRow
  PolicyDoc "many" --> "1" ClauseView : hợp nhất
  ClauseView "1" *-- "many" FeeRule
```
