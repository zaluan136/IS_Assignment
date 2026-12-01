"""Install/update the requested sample data; refuses to overwrite edited grades.
Back up the database first. This script is only for the assignment's demo database.
"""
import os, sqlite3
from pathlib import Path
from init_db import ROOT
path=Path(os.environ.get('APP_DB', str(ROOT/'data/app.db')))
if not path.is_file(): raise SystemExit('Database not found; initialize it first.')
db=sqlite3.connect(path)
db.execute('PRAGMA foreign_keys=ON')
try:
    db.execute('BEGIN IMMEDIATE')
    expected={'SV01':1,'SV02':2,'SV03':8,'GV01':3,'GV02':7}
    for username, uid in expected.items():
        if not db.execute('SELECT 1 FROM users WHERE id=? AND username=?',(uid,username)).fetchone():
            raise ValueError('Demo account missing or different: '+username+'; run update_demo_accounts.py first.')
    for table, columns in {'students':{'phone':"TEXT NOT NULL DEFAULT ''",'major':"TEXT NOT NULL DEFAULT ''",'faculty':"TEXT NOT NULL DEFAULT ''"},'lecturers':{'email':"TEXT NOT NULL DEFAULT ''",'phone':"TEXT NOT NULL DEFAULT ''"},'courses':{'code':"TEXT NOT NULL DEFAULT ''",'credits':'INTEGER NOT NULL DEFAULT 3'}}.items():
        existing={r[1] for r in db.execute('PRAGMA table_info('+table+')')}
        for column,definition in columns.items():
            if column not in existing: db.execute('ALTER TABLE '+table+' ADD COLUMN '+column+' '+definition)
    courses=[(1,'Nhập môn Bảo mật thông tin',3,'IS101',3),(2,'Cấu trúc dữ liệu và giải thuật',7,'CS201',4),(3,'Hệ cơ sở dữ liệu',3,'DB201',3),(4,'Nhập môn Mạng máy tính',7,'NET101',3)]
    previous={1:('Information Security',3),2:('Databases',7)}
    for cid,name,lecturer,code,credits in courses:
        old=db.execute('SELECT name,lecturer_id FROM courses WHERE id=?',(cid,)).fetchone()
        if old and old not in ((name,lecturer),previous.get(cid)):
            raise ValueError('Course ID '+str(cid)+' is already used by different data; no changes made.')
        db.execute('INSERT INTO courses(id,name,lecturer_id,code,credits) VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,lecturer_id=excluded.lecturer_id,code=excluded.code,credits=excluded.credits',(cid,name,lecturer,code,credits))
    students=[(1,'Lý Gia Luân','lygialuan@student.tdtu.edu','0900000001'),(2,'Phạm Thành Nhân','phamthanhnhan@student.tdtu.edu','0900000002'),(3,'Huỳnh Quốc Vương','huynhquocvuong@student.tdtu.edu','0900000003')]
    for sid,name,email,phone in students:
        if not db.execute('SELECT 1 FROM students WHERE id=? AND user_id=?',(sid,{1:1,2:2,3:8}[sid])).fetchone(): raise ValueError('Student record missing or different: '+str(sid))
        db.execute('UPDATE students SET name=?,email=?,phone=?,major=?,faculty=? WHERE id=?',(name,email,phone,'Kỹ thuật phần mềm','Công nghệ thông tin',sid))
    for uid,email,phone in [(3,'huynhthia@tdtu.edu','0900000101'),(7,'nguyenvanb@tdtu.edu','0900000102')]:
        if not db.execute('SELECT 1 FROM lecturers WHERE user_id=?',(uid,)).fetchone(): raise ValueError('Lecturer profile missing; run update_demo_accounts.py first.')
        db.execute('UPDATE lecturers SET email=?,phone=? WHERE user_id=?',(email,phone,uid))
    grades=[(1,1,8.5),(1,2,7.5),(1,3,8),(1,4,8),(2,1,7),(2,2,9),(2,3,7.5),(2,4,8.5),(3,1,8),(3,2,8),(3,3,9),(3,4,7)]
    for sid,cid,grade in grades:
        old=db.execute('SELECT grade FROM enrollments WHERE student_id=? AND course_id=?',(sid,cid)).fetchone()
        if old and old[0] is not None and old[0] != grade: raise ValueError('Existing grade for student %s course %s differs; no changes made.'%(sid,cid))
        db.execute('INSERT INTO enrollments(student_id,course_id,grade) VALUES(?,?,?) ON CONFLICT(student_id,course_id) DO UPDATE SET grade=excluded.grade',(sid,cid,grade))
    db.commit(); print('Sample profiles and courses updated.')
except Exception:
    db.rollback(); raise
finally: db.close()
