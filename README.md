# University Records — secure access-control assignment

Educational Python 3.10+ reference implementation; no external packages required. Ask the instructor to approve the stack. Do not use real personal data or expose the development server to the Internet.

## Run

In Linux/macOS, from the project directory:

```sh
export DEMO_PASSWORD='@Test123'
python3 source/init_db.py
python3 source/app.py
```

Windows PowerShell: `$env:DEMO_PASSWORD='@Test123'`, then run `python source/init_db.py` and `python source/app.py`. Open http://127.0.0.1:8088. All demo accounts share the chosen demo password; never reuse it. Set it to at least 8 characters. To reset, stop the server and delete `data/app.db` before initializing again. The database and environment settings must not be committed.

| Username | Role | Scope |
| --- | --- | --- |
| SV01 | Student — Lý Gia Luân | Own record |
| SV02 | Student — Phạm Thành Nhân | Own record |
| SV03 | Student — Huỳnh Quốc Vương | Own record |
| GV01 | Lecturer — Huỳnh Thị A | Assigned course 1 |
| GV02 | Lecturer — Nguyễn Văn B | Assigned course 2 |
| GVU01 | Registrar | Records and enrollment |
| KT01 | Auditor | Audit and role configuration |
| QT01 | Administrator | Accounts and roles |

Students can update their own email; an administrator can update student or lecturer email through the administration page. A registrar can create students and enroll them. A lecturer may change grades only in assigned courses. Admins can create/disable users and assign/remove roles. Admin does not imply access to grades. Multiple roles combine scoped permissions. Auditor can view audit events and role assignments.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

The test suite contains the 20 required scenarios and seven additional scenarios, using an isolated temporary database. Read test names and assertions for preconditions, actions and expected results. Capture your own run output and screenshots as evidence.

## Security limitations

This is an educational prototype. SQLite has no database-user privilege model and an actor with write access to the database can remove the audit triggers. For full database least privilege and stronger audit integrity, use a server database with separate restricted application and audit accounts, protected credentials, and independently controlled append-only logs. The development server is not a production server. Use TLS, a production WSGI server and `COOKIE_SECURE=1` in deployment. MFA, rate limiting, encryption at rest, login CSRF protection and strict role-conflict controls are not implemented. The application has no course-management or enrollment-removal UI. These limitations should be described in the report; do not use the system for real academic records.

## Assignment submission

Prepare your own 5–10 page report, screenshots, individual contribution statements, and video. Do not fabricate evidence, commits, group contributions, or instructor approval. See `SECURITY_DESIGN.md` and `TEST_PLAN.md` for starting notes.

## Giao diện tiếng Việt

Các tệp giao diện nằm trong `static/style.css` và `static/app.js`. Để hiển thị đúng ảnh trường và logo, đặt ảnh trường dạng JPEG tại `static/campus.jpg`, logo gốc dạng PNG tại `static/logo.png`; nếu chưa có tệp, trang sử dụng nền đỏ và chữ TDTU thay thế. Logo được lấy từ trang Đại học Tôn Đức Thắng. Ảnh trường chưa đi kèm; thêm tệp campus.jpg theo hướng dẫn ở trên. Giao diện tuân theo quyền đã cấp ở máy chủ; thanh điều hướng chỉ hiển thị chức năng có liên quan đến vai trò.

### Update sample profiles and courses in an existing database

Back up `data/app.db` first, then run `python source/update_demo_accounts.py` followed by `python source/update_sample_data.py`. The latter stops without committing if course IDs are occupied by different courses or a sample enrollment contains an edited nonmatching grade. Sample phone numbers and email addresses are fictional; the shared sample password is for local demos only.
