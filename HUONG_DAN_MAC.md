# Hướng dẫn cài và chạy trên macOS

Tài liệu này dành cho máy Mac của thành viên trong nhóm. Mỗi máy có PostgreSQL và database riêng; thay đổi trên một máy không tự đồng bộ sang máy khác. Nếu muốn giữ dữ liệu đã làm trên Windows, cần sao chép bản SQLite cũ hoặc xuất/nhập PostgreSQL bằng phương pháp phù hợp; không commit database hoặc mật khẩu lên GitHub.

## 1. Chuẩn bị

Cài Python 3.10 trở lên, Git và [Homebrew](https://brew.sh/). Mở ứng dụng **Terminal** trên Mac. Kiểm tra:

```bash
python3 --version
git --version
brew --version
```

Nếu thiếu Homebrew, làm theo hướng dẫn cài đặt trên trang chính thức ở liên kết trên. Lệnh cài có thể yêu cầu mật khẩu máy Mac; không gửi mật khẩu cho người khác.

## 2. Cài và chạy PostgreSQL

Trong Terminal:

```bash
brew install postgresql@16
brew services start postgresql@16
export PATH="$(brew --prefix postgresql@16)/bin:$PATH"
```

Kiểm tra server đã sẵn sàng:

```bash
pg_isready
```

Nếu không báo `accepting connections`, kiểm tra `brew services list` và xử lý lỗi PostgreSQL trước khi tiếp tục. Tạo database mới, trống:

```bash
createdb university
```

Nếu báo database đã tồn tại, **không xóa database đó**; kiểm tra trước khi dùng. `source/setup_postgres.py` chỉ khởi tạo khi chưa có bảng `users` và sẽ dừng nếu tài khoản PostgreSQL `university_app` đã tồn tại. PostgreSQL cài theo cách khác có thể dùng cổng hoặc tài khoản chủ sở hữu khác; điều chỉnh thông tin kết nối cho đúng cấu hình máy.

## 3. Tải dự án và cài thư viện

Nếu chưa có mã nguồn:

```bash
git clone https://github.com/zaluan136/IS_Assignment.git
cd IS_Assignment
```

Nếu đã có, mở Terminal tại thư mục dự án và cập nhật:

```bash
git pull
```

Tạo môi trường Python và cài thư viện:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## 4. Khởi tạo database hoặc chuyển dữ liệu

Dùng **tài khoản chủ sở hữu PostgreSQL trên máy Mac** để thiết lập. Ví dụ dưới đây dùng kết nối Unix mặc định và tên người dùng hệ điều hành hiện tại — cách thường dùng với bản Homebrew. Nếu máy của bạn đã cấu hình tên/mật khẩu hoặc host riêng, thay `DATABASE_OWNER_URL` bằng thông tin đúng của máy đó.

```bash
export DATABASE_OWNER_URL='dbname=university'
export APP_DB_PASSWORD='MatKhauDatabaseDaiHon12KyTu'
```

`APP_DB_PASSWORD` là mật khẩu mới dành cho tài khoản **database ứng dụng** `university_app`, tối thiểu 12 ký tự; chọn mật khẩu riêng. Để URL dễ dùng, ví dụ chỉ gồm chữ và số; ký tự đặc biệt cần mã hóa khi đưa vào URL. Không commit mật khẩu hoặc gửi mật khẩu cho người khác. Cấu hình xác thực mặc định của từng bản PostgreSQL có thể khác nhau; kiểm tra `pg_hba.conf` nếu cần buộc xác thực mật khẩu.

### A. Chuyển dữ liệu SQLite cũ

Dừng ứng dụng cũ, sao chép tệp `app.db` cũ vào `data/app.db` trên Mac bằng kênh an toàn. Sao lưu rồi chạy:

```bash
cp data/app.db data/app.db.backup
.venv/bin/python source/setup_postgres.py --sqlite data/app.db.backup
```

Tài khoản, mật khẩu đã băm và dữ liệu được sao chép từ SQLite; tệp nguồn không bị xóa. Phiên đăng nhập cũ không được chuyển. Nếu dữ liệu cũ thiếu một số bảng, các bảng mới được tạo nhưng phần đó có thể chưa có dữ liệu.

### B. Tạo dữ liệu demo mới

Chỉ dùng khi không cần dữ liệu cũ:

```bash
export DEMO_PASSWORD='@Test123'
.venv/bin/python source/setup_postgres.py
```

Mật khẩu này dành cho các tài khoản demo và chỉ phù hợp chạy cục bộ. Nếu đổi, hãy nhớ mật khẩu đã đặt để đăng nhập ứng dụng.

## 5. Chạy ứng dụng

Dùng đúng mật khẩu bạn đặt cho `APP_DB_PASSWORD` ở bước 4:

```bash
export DATABASE_URL='postgresql://university_app:MatKhauDatabaseDaiHon12KyTu@localhost:5432/university'
unset DATABASE_OWNER_URL APP_DB_PASSWORD
.venv/bin/python source/app.py
```

Mở <http://127.0.0.1:8088>. Khi dùng dữ liệu demo mới, đăng nhập bằng `SV01`, `SV02`, `SV03`, `GV01`, `GV02`, `GVU01`, `KT01` hoặc `QT01` với mật khẩu demo đã đặt. Nếu chuyển SQLite, dùng tài khoản và mật khẩu cũ của bạn.

Để dừng, nhấn `Ctrl + C` trong Terminal. Những lần sau chỉ cần đảm bảo dịch vụ PostgreSQL đang chạy, mở Terminal trong thư mục dự án, đặt `DATABASE_URL` và chạy ứng dụng như bước 5. Không chạy lại script khởi tạo trên database đã có dữ liệu.

## 6. Thêm điểm demo và kiểm thử

Để thêm điểm, lịch điểm danh **giả** cho bộ mẫu còn thiếu:

```bash
.venv/bin/python source/seed_example_grades.py
```

Script không ghi đè điểm hiện có. Nếu thiếu sinh viên, môn hoặc đăng ký mẫu, script dừng và không thay đổi dữ liệu. Điểm tổng trong bộ mẫu đầy đủ sẽ bằng nhau theo tổng bốn môn.

Bộ kiểm thử có sửa dữ liệu, vì vậy phải chạy trên bản sao database riêng có tên kết thúc bằng `_test`. Xem mục kiểm thử của `README.md` để tạo database riêng và đặt `TEST_DATABASE_URL`, `TEST_OWNER_URL`; trên Mac dùng `export` thay cho `$env:` và chạy:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## 7. Lưu ý

- `static/campus.jpg` là ảnh nền tùy chọn. Nếu chưa có ảnh, tự đặt tệp ảnh vào đường dẫn đó.
- Không chạy các script cập nhật **SQLite cũ** trực tiếp với PostgreSQL.
- Bản này là đồ án cục bộ; PostgreSQL và ứng dụng cần cấu hình xác thực, TLS, sao lưu và giám sát bổ sung trước khi dùng dữ liệu thật.
- Các lệnh Homebrew này là hướng dẫn cho macOS; môi trường kiểm thử đã xác nhận PostgreSQL 16 nhưng chưa xác nhận từng thao tác trên máy Mac cụ thể.
