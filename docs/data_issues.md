# Báo cáo vấn đề dữ liệu (tự động sinh bởi `build_kb`)

- Thư mục dữ liệu: `/home/workspace/works/projects/assignments/vietravel/tour_rag_assistant/data/raw`  
- Ngày tham chiếu (as_of): 2026-12-09  
- Số file: 38 · tour hợp lệ: 29 · văn bản chính sách: 4 · không đọc được: 2

| Mức | File | Vấn đề |
|---|---|---|
| error | `tours/Tour_MongCo_6N5D_scan.pdf` | PDF không có lớp text (nhiều khả năng là bản scan) – cần OCR hoặc xin bản gốc. |
| error | `tours/Tour_PhuQuoc_3N2D.docx + tours/Tour_PhuQuoc_3N2D_final_v2.docx` | MÂU THUẪN: 2 phiên bản của NDSGN-PQC-3N2D cùng ngày cập nhật 2026-11-15 nhưng giá khác nhau – trợ lý không chọn giá, chuyển nhân viên xác nhận. |
| warn | `chinh_sach/` | chinh_sach/DuThao_SuaDoi_03-2026.docx: là DỰ THẢO/chưa ban hành – KHÔNG áp dụng khi tư vấn. |
| warn | `tours/Tour_ConDao_2N1D.docx` | Không có giá cụ thể (ghi 'Liên hệ'). |
| warn | `tours/Tour_DaLat_4N3D.docx` | Ngày khởi hành đã qua: 07/11/2026 – không đưa vào lịch sắp tới. |
| warn | `tours/Tour_DaLat_4N3D.docx` | Ngày khởi hành đã qua: 21/11/2026 – không đưa vào lịch sắp tới. |
| warn | `tours/Tour_DaNang_HoiAn_4N3D.pdf` | Giá quảng cáo (5.490.000) thấp hơn giá thấp nhất trong bảng giá (5.990.000) – trợ lý chỉ dùng giá trong bảng theo ngày. |
| warn | `tours/Tour_MocChau_2N1D.docx` | Văn bản bị lỗi mã hóa (UTF-8 đọc nhầm cp1252) – đã tự động sửa, cần kiểm tra lại bản gốc. |
| warn | `tours/Tour_NhatBan_6N5D.docx` | Giá ghi theo định dạng không chuẩn (vd: 35910000 VND, 39900000 VND, 41290000 VND) – đã chuẩn hóa về số đồng. |
| warn | `tours/Tour_PhanThiet_MuiNe_3N2D.docx` | Giá ghi theo định dạng không chuẩn (vd: 1,87 triệu, 2,49 triệu, 2,52 triệu) – đã chuẩn hóa về số đồng. |
| warn | `tours/Tour_QuangBinh_3N2D.docx` | Ngày khởi hành không tồn tại: 31/02/2027 – đã loại khỏi lịch khởi hành. |
| warn | `tours/Tour_Sapa_3N2D.docx` | Số ngày không thống nhất: mục Thời gian=4, số ngày trong lịch trình=3, mã tour=4, tên file=3. |
| warn | `tours/Tour_Uc_7N6D.pdf` | Giá niêm yết bằng USD – dữ liệu không có tỷ giá, trợ lý giữ nguyên USD. |
| warn | `tours/Tour_moi_DRAFT.docx` | Tài liệu tour gần như rỗng (bản nháp?) – bỏ qua. |
| info | `chinh_sach/` | Mục 4.1 bị sửa đổi 2 lần (Văn bản sửa đổi số 01/2025 hiệu lực 01/07/2025; Văn bản sửa đổi số 02/2025 hiệu lực 15/11/2025) – áp dụng văn bản có hiệu lực muộn nhất. |
| info | `tours/Tour_CatBa_3N2D.docx` | Trùng y hệt nội dung với tours/Copy of Tour_CatBa_3N2D.docx – bỏ qua bản sao. |
| info | `tours/Tour_NhaTrang_4N3D_cu.docx` | Phiên bản cũ của NDSGN-NTR-4N3D (cập nhật 2026-09-02) – đã thay bằng tours/Tour_NhaTrang_4N3D_capnhat_T11.docx (cập nhật 2026-11-25). |
