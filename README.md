# HỆ THỐNG QUẢN LÝ HỒ SƠ SINH VIÊN

Đồ án mẫu về xác thực, phân quyền và kiểm thử bảo mật. Ứng dụng web viết bằng Python 3.10 trở lên, dùng PostgreSQL. Hãy xin giảng viên duyệt công nghệ nếu cần. Dữ liệu cá nhân, số điện thoại và tài khoản trong dự án là dữ liệu minh họa.

[Cài trên Windows](#1-cài-đặt-trên-windows) · [Cài trên macOS](#hướng-dẫn-cài-và-chạy-trên-macos)

## 1. Cài đặt trên Windows

1. Cài **Python 3.10+** và chọn tùy chọn thêm Python vào PATH.
2. Cài **PostgreSQL 15 hoặc 16** cùng pgAdmin. Ghi nhớ mật khẩu của tài khoản quản trị PostgreSQL do bạn đặt khi cài.
3. Mở pgAdmin, kết nối PostgreSQL, tạo một cơ sở dữ liệu mới tên `university`. Database này phải trống; không dùng database đang chứa dữ liệu khác.
4. Tải mã nguồn, mở thư mục dự án trong VS Code. Mở Terminal và chọn **PowerShell**.
5. Cài thư viện Python:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

## 2. Tạo database và tài khoản ứng dụng

Các biến dưới đây là ví dụ cho PostgreSQL chạy trên máy của bạn. Thay `MAT_KHAU_POSTGRES` bằng mật khẩu tài khoản `postgres` đã đặt khi cài PostgreSQL. `APP_DB_PASSWORD` là mật khẩu riêng cho tài khoản cơ sở dữ liệu `university_app`, phải dài ít nhất 12 ký tự; chọn mật khẩu khác với mật khẩu đăng nhập ứng dụng. Để dễ cấu hình URL, nên dùng chữ và số; nếu dùng ký tự đặc biệt trong URL phải mã hóa URL đúng cách. **Không đưa mật khẩu thật lên GitHub.**

```powershell
$env:DATABASE_OWNER_URL="postgresql://postgres:MAT_KHAU_POSTGRES@localhost:5432/university"
$env:APP_DB_PASSWORD="MatKhauDatabaseDaiHon12KyTu"
```

Chọn một trong hai cách sau:

### Cách A: chuyển dữ liệu SQLite đang có

Dừng ứng dụng cũ trước. Sao lưu tệp cũ rồi chạy lệnh chuyển; nếu bạn dùng mật khẩu/tên tài khoản khác trước đó, chúng vẫn được giữ. Lệnh chỉ **đọc** bản sao SQLite, không xóa tệp cũ. Phiên đăng nhập cũ không được chuyển.

```powershell
Copy-Item data/app.db data/app.db.backup
.\.venv\Scripts\python source/setup_postgres.py --sqlite data/app.db.backup
```

Nếu database cũ chưa có các bảng điểm quá trình hoặc điểm danh, script vẫn tạo bảng PostgreSQL mới và để trống những phần chưa có. Nếu dữ liệu SQLite cũ chưa có tên giảng viên hoặc thông tin mẫu đã được cập nhật ở các phiên trước, cần bổ sung sau khi chuyển; không chạy các script SQLite cũ với PostgreSQL.

### Cách B: tạo dữ liệu demo mới

Chỉ dùng cách này nếu bạn không cần chuyển dữ liệu cũ. Các tài khoản demo nhận mật khẩu do bạn đặt trong `DEMO_PASSWORD` khi khởi tạo. Mật khẩu `@Test123` là ví dụ theo yêu cầu của nhóm, chỉ dùng để demo cục bộ.

```powershell
$env:DEMO_PASSWORD="@Test123"
.\.venv\Scripts\python source/setup_postgres.py
```

Script chỉ khởi tạo trên database trống và sẽ dừng nếu tài khoản PostgreSQL `university_app` đã tồn tại, để tránh thay đổi tài khoản có sẵn. Nếu bạn cần làm lại, hãy tạo một PostgreSQL instance/database dành riêng cho bài, không xóa dữ liệu cũ khi chưa sao lưu.

## 3. Chạy ứng dụng

Tạo URL cho tài khoản ứng dụng bằng **đúng mật khẩu `APP_DB_PASSWORD` đã đặt ở bước 2**. Ứng dụng chỉ dùng `DATABASE_URL`; không cần cung cấp mật khẩu tài khoản quản trị PostgreSQL khi chạy web. Sau khi thiết lập xong, có thể xóa hai biến quản trị khỏi phiên PowerShell bằng `Remove-Item Env:DATABASE_OWNER_URL, Env:APP_DB_PASSWORD -ErrorAction SilentlyContinue`.

```powershell
$env:DATABASE_URL="postgresql://university_app:MatKhauDatabaseDaiHon12KyTu@localhost:5432/university"
.\.venv\Scripts\python source/app.py
```

Mở <http://127.0.0.1:8088>. Để dừng, bấm vào Terminal đang chạy rồi nhấn `Ctrl + C`. Trong lần mở PowerShell mới, cần đặt lại `DATABASE_URL` trước khi chạy; không cần khởi tạo hoặc chuyển database lần nữa.

| Mã đăng nhập | Tài khoản demo mới |
| --- | --- |
| `SV01` | Lý Gia Luân — sinh viên |
| `SV02` | Phạm Thành Nhân — sinh viên |
| `SV03` | Huỳnh Quốc Vương — sinh viên |
| `GV01` | Huỳnh Thị A — giảng viên |
| `GV02` | Nguyễn Văn B — giảng viên |
| `GVU01` | Giáo vụ |
| `KT01` | Kiểm toán bảo mật |
| `QT01` | Quản trị hệ thống |

Khi **chuyển SQLite**, tên và mật khẩu đăng nhập là những gì đã có trong SQLite; chúng không bị đặt lại thành danh sách trên. Nếu tạo demo mới, mật khẩu là giá trị bạn đặt ở `DEMO_PASSWORD`.

## 4. Kiểm thử

Chỉ chạy kiểm thử trên **database bản sao dùng riêng**, vì kiểm thử có thay đổi tài khoản, điểm và đăng ký học. Không chạy trên database nhóm đang dùng. Tạo bản sao `university_test` từ database mẫu `university` trong pgAdmin/PostgreSQL, sau khi đóng các kết nối tới database mẫu. Ví dụ trong Query Tool kết nối tới database `postgres`:

```sql
CREATE DATABASE university_test TEMPLATE university;
```

Đặt hai URL cùng trỏ tới **university_test**; một URL dùng tài khoản ứng dụng, một URL dùng tài khoản chủ sở hữu cho bước chuẩn bị dữ liệu kiểm thử. Bộ kiểm thử từ chối tên database không kết thúc bằng `_test`. Nó đặt lại mật khẩu của các tài khoản **trong database kiểm thử** và thay đổi dữ liệu tại đó.

```powershell
$env:TEST_DATABASE_URL="postgresql://university_app:MatKhauDatabaseDaiHon12KyTu@localhost:5432/university_test"
$env:TEST_OWNER_URL="postgresql://postgres:MAT_KHAU_POSTGRES@localhost:5432/university_test"
.\.venv\Scripts\python -m unittest discover -s tests -v
```

Để chạy lại từ đầu, dùng một bản sao kiểm thử mới. Không dùng `university` làm database kiểm thử. Xem `TEST_PLAN.md` để đối chiếu từng trường hợp và thu thập bằng chứng.

## 5. Quyền và bảo mật

Tài khoản PostgreSQL `university_app` không sở hữu bảng, không có quyền tạo bảng, không được `UPDATE`, `DELETE` hoặc `TRUNCATE` bảng nhật ký. Ứng dụng dùng truy vấn tham số và kiểm tra quyền ở server; sinh viên chỉ được xem và cập nhật liên hệ của mình, giảng viên chỉ sửa điểm ở môn được phân công. Xem `SECURITY_DESIGN.md` để biết chi tiết và các giới hạn còn lại.

Ứng dụng vẫn là **bản phục vụ bài tập**, không dùng dữ liệu thật và không đưa máy chủ phát triển ra Internet. Chưa có MFA, giới hạn số lần đăng nhập sai, lưu nhật ký độc lập, phục hồi mật khẩu hay triển khai HTTPS hoàn chỉnh. Tài khoản chủ sở hữu database vẫn có thể can thiệp dữ liệu; quyền của ứng dụng không ngăn được quản trị viên PostgreSQL.

## 6. Cấu trúc dự án

- `source/app.py`: giao diện và xử lý yêu cầu.
- `source/db.py`: kết nối PostgreSQL bằng tài khoản ứng dụng.
- `source/setup_postgres.py`: tạo cấu trúc, phân quyền và sao chép từ SQLite.
- `database/schema.sql`, `database/postgres-schema.sql`: cấu trúc PostgreSQL và ràng buộc.
- `database/sqlite-schema.sql`, `database/seed-data.sql`: cấu trúc SQLite cũ dùng để khởi tạo demo và chuyển đổi.
- `tests/`: kiểm thử bảo mật có thể chạy lại.
- `static/`: CSS, JavaScript, logo; có thể đặt ảnh trường vào `static/campus.jpg`.

Bài nộp còn cần báo cáo PDF 5–10 trang, ảnh bằng chứng của nhóm, bảng đóng góp cá nhân, lịch sử commit thực tế và video tối đa 8 phút. Không dùng kết quả mẫu hoặc ảnh minh họa để giả làm bằng chứng đã thực hiện.

## 7. Thêm điểm và điểm danh minh họa

Sau khi đã thiết lập PostgreSQL và đặt `DATABASE_URL`, có thể thêm điểm giữa kỳ, bài tập, cuối kỳ và điểm danh minh họa cho SV01–SV03 bằng lệnh:

```powershell
.\.venv\Scripts\python source/seed_example_grades.py
```

Script chỉ thêm những mục còn thiếu; không ghi đè điểm đã có. Nếu một sinh viên đã có bất kỳ điểm danh nào của một môn, script không thêm điểm danh mẫu cho cặp sinh viên–môn đó. Ngày và số buổi là dữ liệu giả. Trên bộ mẫu trống, tổng điểm bốn môn của mỗi sinh viên bằng 32,6; nếu đã có dữ liệu trước thì kết quả có thể khác. Không dùng lệnh này cho dữ liệu thực.

Các tệp cần nộp trong thư mục `database/` gồm `schema.sql` (PostgreSQL) và `seed-data.sql`. Tệp `seed-data.sql` phụ thuộc tài khoản đã được tạo trước; mật khẩu băm và dữ liệu người dùng mẫu được tạo bởi `source/init_db.py`, rồi `source/setup_postgres.py` chuyển sang PostgreSQL. Muốn tạo điểm thành phần minh họa thì dùng thêm `source/seed_example_grades.py`. Không nộp mật khẩu PostgreSQL hay database chứa dữ liệu thật.

## Hướng dẫn cài và chạy trên macOS

Tài liệu này dành cho máy Mac của thành viên trong nhóm. Mỗi máy có PostgreSQL và database riêng; thay đổi trên một máy không tự đồng bộ sang máy khác. Nếu muốn giữ dữ liệu đã làm trên Windows, cần sao chép bản SQLite cũ hoặc xuất/nhập PostgreSQL bằng phương pháp phù hợp; không commit database hoặc mật khẩu lên GitHub.

### 1. Chuẩn bị

Cài Python 3.10 trở lên, Git và [Homebrew](https://brew.sh/). Mở ứng dụng **Terminal** trên Mac. Kiểm tra:

```bash
python3 --version
git --version
brew --version
```

Nếu thiếu Homebrew, làm theo hướng dẫn cài đặt trên trang chính thức ở liên kết trên. Lệnh cài có thể yêu cầu mật khẩu máy Mac; không gửi mật khẩu cho người khác.

### 2. Cài và chạy PostgreSQL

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

### 3. Tải dự án và cài thư viện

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

### 4. Khởi tạo database hoặc chuyển dữ liệu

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

### 5. Chạy ứng dụng

Dùng đúng mật khẩu bạn đặt cho `APP_DB_PASSWORD` ở bước 4:

```bash
export DATABASE_URL='postgresql://university_app:MatKhauDatabaseDaiHon12KyTu@localhost:5432/university'
unset DATABASE_OWNER_URL APP_DB_PASSWORD
.venv/bin/python source/app.py
```

Mở <http://127.0.0.1:8088>. Khi dùng dữ liệu demo mới, đăng nhập bằng `SV01`, `SV02`, `SV03`, `GV01`, `GV02`, `GVU01`, `KT01` hoặc `QT01` với mật khẩu demo đã đặt. Nếu chuyển SQLite, dùng tài khoản và mật khẩu cũ của bạn.

Để dừng, nhấn `Ctrl + C` trong Terminal. Những lần sau chỉ cần đảm bảo dịch vụ PostgreSQL đang chạy, mở Terminal trong thư mục dự án, đặt `DATABASE_URL` và chạy ứng dụng như bước 5. Không chạy lại script khởi tạo trên database đã có dữ liệu.

### 6. Thêm điểm demo và kiểm thử

Để thêm điểm, lịch điểm danh **giả** cho bộ mẫu còn thiếu:

```bash
.venv/bin/python source/seed_example_grades.py
```

Script không ghi đè điểm hiện có. Nếu thiếu sinh viên, môn hoặc đăng ký mẫu, script dừng và không thay đổi dữ liệu. Điểm tổng trong bộ mẫu đầy đủ sẽ bằng nhau theo tổng bốn môn.

Bộ kiểm thử có sửa dữ liệu, vì vậy phải chạy trên bản sao database riêng có tên kết thúc bằng `_test`. Xem mục kiểm thử phía trên để tạo database riêng và đặt `TEST_DATABASE_URL`, `TEST_OWNER_URL`; trên Mac dùng `export` thay cho `$env:` và chạy:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

### 7. Lưu ý

- `static/campus.jpg` là ảnh nền tùy chọn. Nếu chưa có ảnh, tự đặt tệp ảnh vào đường dẫn đó.
- Không chạy các script cập nhật **SQLite cũ** trực tiếp với PostgreSQL.
- Bản này là đồ án cục bộ; PostgreSQL và ứng dụng cần cấu hình xác thực, TLS, sao lưu và giám sát bổ sung trước khi dùng dữ liệu thật.
- Các lệnh Homebrew này là hướng dẫn cho macOS; môi trường kiểm thử đã xác nhận PostgreSQL 16 nhưng chưa xác nhận từng thao tác trên máy Mac cụ thể.


## Điểm danh cả lớp theo tuần

Đăng nhập giảng viên → **Môn được phân công** → mở học phần → **Điểm danh cả lớp**. Chọn tuần rồi bấm **Xem tuần**; hệ thống hiện ngày và ca của lịch minh họa. Chọn Có mặt hoặc Vắng mặt từng sinh viên, hoặc bấm **Chọn tất cả có mặt** rồi chỉnh lại trường hợp vắng; sau đó bấm **Lưu điểm danh**. Sinh viên chưa được chọn sẽ giữ nguyên trạng thái và không tự tính vắng. Một ca mỗi tuần, 15 tuần bắt đầu từ 07/09/2026, chỉ áp dụng cho bốn học phần demo:

| Môn | Lịch demo |
| --- | --- |
| IS101 | Thứ 2, ca 1: 07:00–09:30 |
| CS201 | Thứ 3, ca 2: 09:45–12:15 |
| DB201 | Thứ 4, ca 3: 13:00–15:30 |
| NET101 | Thứ 5, ca 4: 15:45–18:15 |

Đây là lịch giả, không phải thời khóa biểu thật của trường. Các môn khác dùng biểu mẫu nhập ngày và tuần thủ công. Quyền ghi vẫn được kiểm tra phía server; mọi thay đổi được ghi vào audit.

## Cập nhật bản đã có database: trạng thái đi trễ

Nếu database PostgreSQL được tạo trước khi có trạng thái **Đi trễ**, dừng ứng dụng, sao lưu database rồi chạy lệnh sau **một lần**, sử dụng tài khoản chủ sở hữu database. Không chạy lại `setup_postgres.py` trên database đang có dữ liệu. Lệnh giữ nguyên dữ liệu điểm danh; có thể chạy lại an toàn. Nếu tạo database mới từ bản này thì không cần bước này.

Trên Windows CMD, đặt URL bằng đúng mật khẩu PostgreSQL của bạn (mã hóa ký tự đặc biệt trong URL), rồi chạy:

```cmd
set "DATABASE_OWNER_URL=postgresql://postgres:MAT_KHAU_DA_MA_HOA@localhost:5432/university"
.venv\Scripts\python source\migrate_attendance_late.py
```

Trên PowerShell dùng `$env:DATABASE_OWNER_URL="postgresql://postgres:MAT_KHAU_DA_MA_HOA@localhost:5432/university"` rồi chạy `.\.venv\Scripts\python source\migrate_attendance_late.py`. Trên macOS đặt `export DATABASE_OWNER_URL='...'` theo hướng dẫn chủ sở hữu database phía trên rồi chạy `.venv/bin/python source/migrate_attendance_late.py`. Sau đó khởi động lại ứng dụng.

QT1 = (số buổi có mặt + 0,5 × số buổi đi trễ) / tổng số buổi đã điểm danh × 10; vắng mặt tính 0. Chưa điểm danh không tính vào mẫu số. Điểm tổng được tính từ các điểm thành phần; đường cập nhật tổng điểm cũ `/grade` đã ngừng hoạt động.
