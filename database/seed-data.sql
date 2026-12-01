-- Tài khoản và salt mật khẩu được tạo bởi source/init_db.py; tệp này phụ thuộc bảng users đã có.
-- Sử dụng source/setup_postgres.py theo README để khởi tạo PostgreSQL.
INSERT INTO roles(user_id, role) VALUES (1,'student'),(2,'student'),(3,'lecturer'),(4,'registrar'),(5,'auditor'),(6,'admin'),(8,'student');
INSERT INTO lecturers(user_id,name,email,phone) VALUES (3,'Huỳnh Thị A','huynhthia@tdtu.edu','0900000101'),(7,'Nguyễn Văn B','nguyenvanb@tdtu.edu','0900000102');
INSERT INTO students(id,user_id,name,email,phone,major,faculty) VALUES (1,1,'Lý Gia Luân','lygialuan@student.tdtu.edu','0900000001','Kỹ thuật phần mềm','Công nghệ thông tin'),(2,2,'Phạm Thành Nhân','phamthanhnhan@student.tdtu.edu','0900000002','Kỹ thuật phần mềm','Công nghệ thông tin'),(3,8,'Huỳnh Quốc Vương','huynhquocvuong@student.tdtu.edu','0900000003','Kỹ thuật phần mềm','Công nghệ thông tin');
INSERT INTO courses(id,name,lecturer_id,code,credits) VALUES (1,'Nhập môn Bảo mật thông tin',3,'IS101',3),(2,'Cấu trúc dữ liệu và giải thuật',7,'CS201',4),(3,'Hệ cơ sở dữ liệu',3,'DB201',3),(4,'Nhập môn Mạng máy tính',7,'NET101',3);
INSERT INTO enrollments(student_id,course_id,grade) VALUES (1,1,8.5),(1,2,7.5),(1,3,8),(1,4,8),(2,1,7),(2,2,9),(2,3,7.5),(2,4,8.5),(3,1,8),(3,2,8),(3,3,9),(3,4,7);
