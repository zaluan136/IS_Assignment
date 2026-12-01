# Kế hoạch kiểm thử bảo mật

## Điều kiện chung

Dùng PostgreSQL với database thử nghiệm riêng có tên kết thúc bằng `_test`, được tạo mới từ dữ liệu demo. **Không chạy trên database đang sử dụng**: bộ kiểm thử thay đổi tài khoản, điểm và dữ liệu đăng ký. Hướng dẫn thiết lập hai URL `TEST_DATABASE_URL`, `TEST_OWNER_URL` có trong README. Các kiểm thử gửi yêu cầu WSGI, sử dụng tài khoản ứng dụng PostgreSQL bị giới hạn quyền.

Chạy:

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```

Mỗi tên kiểm thử tương ứng với hành động, điều kiện và giá trị mong đợi trong mã `tests/test_security.py`. Dòng `ok`, `FAIL` hoặc `ERROR` là kết quả thực tế của lần chạy. Hãy lưu đầu ra và ảnh chụp của chính nhóm để làm bằng chứng.

## Các nhóm kiểm thử

| Nhóm | Các trường hợp chính | Kết quả mong đợi |
| --- | --- | --- |
| Xác thực T01–T05 | Đúng/sai mật khẩu, tài khoản bị khóa, dùng lại phiên, kiểm tra hash | Đăng nhập hợp lệ; trường hợp sai bị từ chối và không lộ mật khẩu |
| Phân quyền T06–T17 | Sinh viên, giảng viên, giáo vụ, kiểm toán, quản trị | Đúng vai trò và phạm vi được phép; yêu cầu ngoài quyền bị từ chối |
| Đầu vào T18–T19 | SQL injection và nội dung script | Không truy cập trái phép; script không chạy |
| Nhật ký T20 | Thao tác đặc quyền bị từ chối | Có sự kiện từ chối trong nhật ký |
| Bổ sung | CSRF, điểm không hợp lệ, thu hồi phiên, đa vai trò, quyền sở hữu | Trả về kết quả đúng, không thay đổi dữ liệu trái phép |
| Điểm và điểm danh | Nhập điểm danh, bài tập, giữa kỳ, cuối kỳ; sửa ngoài môn | Đúng phạm vi, tính tổng đúng, yêu cầu trái phép bị từ chối |
| Quyền database | Tài khoản ứng dụng thử UPDATE/DELETE/TRUNCATE/DROP nhật ký | PostgreSQL từ chối |

Đối với yêu cầu nộp bài, nhóm cần ghi thêm tiền điều kiện, tài khoản, thao tác, kết quả mong đợi, kết quả thực tế, đạt/không đạt và bằng chứng cho **từng** trường hợp. Ảnh chụp không thay thế mã nguồn hoặc bài kiểm thử có thể chạy lại.
