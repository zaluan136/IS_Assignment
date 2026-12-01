"""Add empty attendance and progress tables to an existing database."""
import os, sqlite3
from pathlib import Path
from init_db import ROOT
path=Path(os.environ.get('APP_DB',str(ROOT/'data/app.db')))
if not path.is_file(): raise SystemExit('Database not found')
db=sqlite3.connect(path)
try:
 db.execute('PRAGMA foreign_keys=ON')
 db.execute('CREATE TABLE IF NOT EXISTS progress_marks(student_id INTEGER NOT NULL,course_id INTEGER NOT NULL,mark1 REAL CHECK(mark1 BETWEEN 0 AND 10),mark2 REAL CHECK(mark2 BETWEEN 0 AND 10),PRIMARY KEY(student_id,course_id),FOREIGN KEY(student_id,course_id) REFERENCES enrollments(student_id,course_id))')
 db.execute("CREATE TABLE IF NOT EXISTS attendance(student_id INTEGER NOT NULL,course_id INTEGER NOT NULL,lesson_date TEXT NOT NULL,week INTEGER NOT NULL CHECK(week BETWEEN 1 AND 52),status TEXT NOT NULL CHECK(status IN ('present','late','absent')),PRIMARY KEY(student_id,course_id,lesson_date),FOREIGN KEY(student_id,course_id) REFERENCES enrollments(student_id,course_id))")
 db.execute('CREATE TABLE IF NOT EXISTS final_exam(student_id INTEGER NOT NULL,course_id INTEGER NOT NULL,score REAL NOT NULL CHECK(score BETWEEN 0 AND 10),PRIMARY KEY(student_id,course_id),FOREIGN KEY(student_id,course_id) REFERENCES enrollments(student_id,course_id))')
 db.execute('CREATE TABLE IF NOT EXISTS homework_marks(student_id INTEGER NOT NULL,course_id INTEGER NOT NULL,score REAL NOT NULL CHECK(score BETWEEN 0 AND 10),PRIMARY KEY(student_id,course_id),FOREIGN KEY(student_id,course_id) REFERENCES enrollments(student_id,course_id))')
 db.commit(); print('Đã cập nhật cấu trúc điểm và điểm danh.')
finally: db.close()
