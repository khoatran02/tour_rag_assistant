# Đáp án lỗi dữ liệu đã cài vào bộ dữ liệu MẪU (synthetic)

File này chỉ để kiểm tra bộ phát hiện lỗi; pipeline KHÔNG đọc file này.

| ID | File | Lỗi |
|---|---|---|
| D4 | `Tour_DaLat_4N3D.docx` | Bảng giá còn chứa ngày khởi hành đã qua (07/11/2026, 21/11/2026). |
| D1 | `Tour_PhuQuoc_3N2D.docx + Tour_PhuQuoc_3N2D_final_v2.docx` | Hai phiên bản cùng mã tour, CÙNG ngày cập nhật 15/11/2026 nhưng giá lệch 300.000đ/người lớn → mâu thuẫn không tự giải quyết được. |
| D1b | `Tour_NhaTrang_4N3D_cu.docx + Tour_NhaTrang_4N3D_capnhat_T11.docx` | Hai phiên bản, bản cập nhật 25/11/2026 tăng giá 200.000đ → lấy bản mới, đánh dấu bản cũ là superseded. |
| D2 | `Tour_DaNang_HoiAn_4N3D.pdf` | Câu quảng cáo 'chỉ từ 5.490.000đ' thấp hơn giá thấp nhất trong bảng giá (5.990.000đ). |
| D7 | `Tour_Sapa_3N2D.docx` | Tên file 3N2D, mã tour trong nội dung NDHAN-SPA-4N3D, mục 'Thời gian' ghi 4 ngày 3 đêm nhưng lịch trình chỉ có 3 ngày. |
| D3 | `Tour_QuangBinh_3N2D.docx` | Ngày khởi hành không tồn tại 31/02/2027. |
| D6 | `Tour_ConDao_2N1D.docx` | Không có giá (ghi 'Liên hệ'), không có ngày khởi hành cụ thể. |
| D9 | `Tour_MocChau_2N1D.docx` | Toàn bộ văn bản bị lỗi mã hóa (UTF-8 đọc nhầm thành cp1252, dạng 'Ä‘á»“i chÃ¨'). |
| D5 | `Tour_PhanThiet_MuiNe_3N2D.docx` | Giá ghi dạng 'x,xx triệu' thay vì số đầy đủ. |
| D12 | `Copy of Tour_CatBa_3N2D.docx` | Bản sao y hệt (trùng nội dung byte-by-byte). |
| D5 | `Tour_NhatBan_6N5D.docx` | Giá ghi dạng số liền không phân cách '39900000 VND'. |
| D5 | `Tour_Uc_7N6D.pdf` | Giá niêm yết bằng USD (không có tỷ giá trong dữ liệu). |
| D8 | `Tour_MongCo_6N5D_scan.pdf` | PDF dạng ảnh scan, không có lớp text → không trích xuất được nội dung. |
| D11 | `Tour_moi_DRAFT.docx` | File nháp gần như rỗng, không có mã tour/giá/lịch trình. |
| P1 | `SuaDoi_01-2025.pdf` | Sửa Mục 2.2 (8–14 ngày: 30%→25%) và Mục 4.1 (hoàn tiền 7→10 ngày làm việc). |
| P2 | `SuaDoi_02-2025_tour_quoc_te_va_Tet.docx` | Sửa Mục 2.3 (≥30 ngày: 20%→15%), Mục 2.4 (Tết), và Mục 4.1 lần nữa (10→15 ngày) → phải lấy văn bản có hiệu lực muộn nhất. |
| P3 | `DuThao_SuaDoi_03-2026.docx` | DỰ THẢO chưa ban hành, không có ngày hiệu lực → không được áp dụng (bẫy: 'hủy trước 15 ngày miễn phí'). |
| P4 | `Tour_CanTho_MienTay_3N2D.docx` | Chính sách trẻ em dưới 5 tuổi 'miễn phí' khác các tour khác (30%) → quy định riêng của tour, không phải mâu thuẫn. |
