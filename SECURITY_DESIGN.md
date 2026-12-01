# Thiết kế và đánh giá bảo mật

## 1. Sơ đồ luồng và ranh giới tin cậy

```mermaid
flowchart LR
    B[Trình duyệt người dùng] -->|Yêu cầu HTTP; HTTPS khi triển khai| A[Ứng dụng Python]
    A --> P[Kiểm tra phiên, vai trò và phạm vi dữ liệu]
    P -->|Truy vấn tham số bằng tài khoản university_app| D[(PostgreSQL)]
    A -->|Thêm sự kiện| L[(Bảng nhật ký audit)]
    O[Chủ sở hữu PostgreSQL] -.->|Tạo cấu trúc, phân quyền, sao lưu| D
```

Mọi dữ liệu gửi từ trình duyệt, kể cả ID, cookie và giá trị form, phải được xem là không tin cậy. Máy chủ đối chiếu tài khoản, vai trò, chủ sở hữu hồ sơ và giảng viên được phân công trước khi truy cập dữ liệu. PostgreSQL kiểm tra ràng buộc và quyền của tài khoản `university_app`.

## 2. Mô hình đe dọa

| Tài sản / đe dọa | Tác động | Biện pháp trong bản mẫu hoặc hướng cải thiện |
| --- | --- | --- |
| Tài khoản bị chiếm | Mạo danh, lộ hồ sơ | Băm PBKDF2 với salt ngẫu nhiên; cần thêm MFA và giới hạn đăng nhập |
| Leo thang đặc quyền | Xem hoặc sửa dữ liệu ngoài quyền | Kiểm tra vai trò ở server, mặc định từ chối, ghi nhật ký thay đổi vai trò |
| Đổi ID hồ sơ (IDOR) | Xem dữ liệu sinh viên khác | Kiểm tra `students.user_id` theo tài khoản đang đăng nhập |
| SQL injection | Đọc hoặc phá dữ liệu | Tham số hóa giá trị truy vấn; kiểm tra đầu vào và ràng buộc database |
| XSS | Chạy mã trong trình duyệt | Mã hóa HTML đầu ra và chính sách CSP |
| Sửa điểm trái phép | Sai lệch kết quả học tập | Kiểm tra môn được phân công và đăng ký học; ghi thành công/từ chối |
| Sửa hoặc xóa nhật ký | Che giấu hành vi | Tài khoản ứng dụng chỉ được đọc và thêm; trigger chặn sửa/xóa |
| Lộ thông tin đăng nhập hoặc hồ sơ | Mất riêng tư, chiếm tài khoản | Không commit mật khẩu; thông báo lỗi chung; cần triển khai HTTPS và quản lý bí mật |
| Dùng lại phiên sau đăng xuất | Truy cập trái phép | Lưu phiên phía server, thu hồi khi đăng xuất và vô hiệu hóa |
| CSRF sau đăng nhập | Gửi thao tác thay người dùng | Token CSRF gắn phiên cho form thay đổi dữ liệu; cookie SameSite |

## 3. Ma trận phân quyền

| Thao tác | Sinh viên | Giảng viên | Giáo vụ | Kiểm toán | Quản trị |
| --- | --- | --- | --- | --- | --- |
| Xem hồ sơ/điểm | Của mình | Danh sách, điểm môn được phân công | Được xem | Không | Không tự động |
| Cập nhật email sinh viên | Của mình | Không | Không | Không | Được |
| Tạo/sửa hồ sơ sinh viên | Không | Không | Được | Không | Không tự động |
| Tạo đăng ký học | Không | Không | Được | Không | Không |
| Sửa điểm, điểm danh | Không | Môn được phân công | Không | Không | Không tự động |
| Xem nhật ký và cấu hình vai trò | Không | Không | Không | Chỉ đọc | Không tự động |
| Quản lý tài khoản và vai trò | Không | Không | Không | Không | Được |

Mặc định từ chối nếu không có quyền. Người dùng nhiều vai trò nhận hợp các quyền, nhưng mỗi quyền vẫn bị giới hạn phạm vi. Quản trị viên không thể tự cấp vai trò cho mình qua ứng dụng; tuy nhiên quản trị viên khác vẫn có thể cấp các vai trò mạnh. Một chính sách thực tế cần quy định xung đột vai trò và phê duyệt độc lập.

## 4. Quyền PostgreSQL

Chủ sở hữu database tạo bảng và cấp quyền. Ứng dụng kết nối bằng `university_app`, không phải chủ sở hữu: có quyền đọc/ghi cần thiết theo từng bảng, chỉ được `SELECT` và `INSERT` trên `audit`, không được tạo bảng, sửa/xóa/truncate nhật ký. Trigger từ chối thay đổi nhật ký kể cả khi có người cố cấp nhầm quyền ghi thông thường. Kiểm thử sử dụng tài khoản ứng dụng để xác minh các lệnh thay đổi nhật ký bị từ chối.

Quyền của tài khoản ứng dụng **không bảo vệ khỏi chủ sở hữu database hoặc quản trị viên PostgreSQL**. Tài khoản ứng dụng còn có thể thêm nhật ký giả nếu bị chiếm. Để bảo vệ mạnh hơn cần dịch vụ ghi log độc lập, tài khoản ghi/chỉ đọc riêng, lưu trữ bất biến và giám sát.

## 5. Rủi ro còn lại

| Hạn chế | Khả năng | Tác động | Mức rủi ro | Cải thiện đề xuất | Đã làm? |
| --- | --- | --- | --- | --- | --- |
| Chưa MFA hoặc giới hạn đăng nhập sai | Cao | Cao | Cao | MFA, giới hạn theo tài khoản/IP và cảnh báo | Chưa |
| Nhật ký cùng database, chủ sở hữu có thể can thiệp | Trung bình | Cao | Cao | Chuyển log sang hệ thống độc lập, chống sửa đổi | Chưa |
| Máy chủ phát triển; HTTPS chưa thiết lập | Trung bình | Cao | Cao | Máy chủ production, TLS, cookie Secure và cấu hình proxy an toàn | Chưa |
| Chưa có sao lưu/mã hóa dữ liệu ở trạng thái nghỉ | Trung bình | Cao | Cao | Sao lưu mã hóa, quản lý khóa riêng và diễn tập khôi phục | Chưa |
| Có thể cấp vai trò mạnh cho người khác | Trung bình | Cao | Cao | Quy tắc xung đột vai trò và phê duyệt độc lập | Chưa |
| Mật khẩu demo có thể dùng chung | Cao | Cao | Cao | Mỗi người dùng mật khẩu mạnh riêng, chỉ dùng demo cục bộ | Chưa |

Không có hệ thống nào đảm bảo an toàn tuyệt đối; các mức trên là đánh giá định tính cho đồ án, không phải kết quả kiểm định thực tế.
