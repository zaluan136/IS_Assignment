# Đối chiếu yêu cầu bài tập

Đây là bảng rà soát để nhóm tiếp tục hoàn thiện; không thay thế đánh giá của giảng viên hoặc báo cáo thực tế.

| Yêu cầu | Tình trạng | Việc cần làm / giới hạn |
| --- | --- | --- |
| Mô hình đe dọa ít nhất 8 nguy cơ; sơ đồ hệ thống | Có tài liệu nền trong `SECURITY_DESIGN.md` | Nhóm kiểm tra, bổ sung vào báo cáo PDF và xuất sơ đồ rõ ràng. |
| Ma trận quyền, giải thích mặc định từ chối và nhiều vai trò | Có tài liệu nền và kiểm tra phía server | Hoàn thiện phần giải thích tối đa hai trang theo đề; kiểm tra xung đột vai trò. |
| Đăng nhập, băm mật khẩu, đăng xuất, tài khoản bị vô hiệu hóa | Có mã và kiểm thử | Tự chạy lại và thu thập bằng chứng. Mật khẩu chung chỉ dùng demo. |
| Phân quyền theo hồ sơ và môn học | Có kiểm tra server và kiểm thử | Kiểm tra lại từng luồng, đặc biệt các tài khoản có nhiều vai trò. |
| Truy vấn tham số, kiểm tra đầu vào và mã hóa đầu ra | Có mã và kiểm thử | Tự thực hiện kiểm tra lại trên phiên bản nộp. |
| Nhật ký chỉ nối thêm | PostgreSQL cấp tài khoản ứng dụng chỉ đọc/thêm trên bảng nhật ký | Chủ sở hữu database vẫn có thể thay đổi cấu trúc; cần nêu giới hạn. Đã kiểm thử ghi nhật ký với yêu cầu sửa điểm bị từ chối do sai quyền, CSRF, dữ liệu không hợp lệ hoặc thiếu đăng ký; yêu cầu điểm danh sai định dạng hoặc quá lớn cũng được ghi; lỗi hạ tầng có thể khiến ghi nhật ký thất bại. |
| Database account quyền tối thiểu | Có `university_app` với quyền giới hạn | Phải thiết lập đúng PostgreSQL, chạy kiểm thử quyền và không chạy ứng dụng bằng `postgres`. |
| Kiểm thử bắt buộc và kiểm thử bổ sung | Có bộ kiểm thử tự động | Nhóm phải chạy trên database `_test` riêng và ghi kết quả thực tế, pass/fail, tiền điều kiện và bằng chứng cho từng trường hợp. |
| Đánh giá ít nhất 3 hạn chế | Có bảng rủi ro trong `SECURITY_DESIGN.md` | Cập nhật theo cấu hình và kết quả thực tế của nhóm. |
| Báo cáo PDF 5–10 trang | Chưa có | Nhóm viết, định dạng, bổ sung nguồn và kết quả. |
| Ảnh chụp bằng chứng | Chưa có bộ bằng chứng của nhóm | Tự chụp các màn hình theo đề; ảnh không thay thế code hoặc test. |
| Đóng góp cá nhân của từng thành viên | Chưa có | Mỗi người tự ghi trung thực công việc, commit, quyết định, thời gian và đóng góp của thành viên khác. |
| Video tối đa 8 phút | Chưa có | Nhóm tự quay theo danh sách nội dung trong đề. |
| Công nghệ được giảng viên chấp thuận | Chưa xác minh | Xin xác nhận nếu giảng viên yêu cầu duyệt stack. |

Thư mục `database/` để nộp cần có `schema.sql` và `seed-data.sql`; kèm mã nguồn `source/setup_postgres.py`, `source/init_db.py` và hướng dẫn trong README vì tệp seed phụ thuộc việc tạo tài khoản. Script `source/seed_example_grades.py` thêm điểm mẫu sau khởi tạo. Không nộp mật khẩu, bản database thật hoặc dữ liệu nhạy cảm. Bài nộp cuối cùng vẫn phải được nhóm rà soát và đổi tên đúng quy định `ClassID_GroupID_StudentID`.
