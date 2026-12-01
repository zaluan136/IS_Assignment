"""Update demo accounts without deleting academic data. Back up the DB first."""
import os, sqlite3
from pathlib import Path
from init_db import hash_password, ROOT
path=Path(os.environ.get('APP_DB', str(ROOT/'data/app.db')))
if not path.is_file(): raise SystemExit('Database not found; initialize a new one instead.')
password=os.environ.get('DEMO_PASSWORD')
if not password or len(password)<8: raise SystemExit('Set DEMO_PASSWORD (at least 8 characters).')
# Accept all previously distributed versions; refuse ambiguous accounts.
accounts=[(('alice','sv01','SV01'),'SV01'),(('bob','sv02','SV02'),'SV02'),(('lecturer','ly.gia.luan','GV01'),'GV01'),(('registrar','pham.thanh.nhan','GVU01'),'GVU01'),(('auditor','huynh.quoc.vuong','KT01'),'KT01'),(('admin','quan.tri','QT01'),'QT01'),(('lecturer2','giang.vien.b','GV02'),'GV02')]
db=sqlite3.connect(path)
try:
    db.execute('PRAGMA foreign_keys=ON')
    for aliases,new in accounts:
        matches=db.execute('SELECT id FROM users WHERE username IN ('+','.join('?' for _ in aliases)+')',aliases).fetchall()
        if len(matches)!=1: raise ValueError('Missing or ambiguous demo account: '+new)
        db.execute('UPDATE users SET username=?,password_hash=? WHERE id=?',(new,hash_password(password),matches[0][0]))
    found=db.execute("SELECT id FROM users WHERE username IN ('sv03','SV03')").fetchall()
    if len(found)>1: raise ValueError('Ambiguous demo account SV03')
    if found:
        db.execute("UPDATE users SET username='SV03',password_hash=? WHERE id=?",(hash_password(password),found[0][0]))
    else:
        uid=db.execute('INSERT INTO users(username,password_hash) VALUES(?,?)',('SV03',hash_password(password))).lastrowid
        db.execute('INSERT INTO roles(user_id,role) VALUES(?,?)',(uid,'student'))
        db.execute('INSERT INTO students(user_id,name,email) VALUES(?,?,?)',(uid,'Huỳnh Quốc Vương','sv03@example.edu'))
    for username,name in [('SV01','Lý Gia Luân'),('SV02','Phạm Thành Nhân'),('SV03','Huỳnh Quốc Vương')]:
        db.execute('UPDATE students SET name=? WHERE user_id=(SELECT id FROM users WHERE username=?)',(name,username))
    db.execute('CREATE TABLE IF NOT EXISTS lecturers(user_id INTEGER PRIMARY KEY REFERENCES users(id), name TEXT NOT NULL)')
    for username,name in [('GV01','Huỳnh Thị A'),('GV02','Nguyễn Văn B')]:
        db.execute('INSERT INTO lecturers(user_id,name) SELECT id,? FROM users WHERE username=? ON CONFLICT(user_id) DO UPDATE SET name=excluded.name',(name,username))
    db.execute('DELETE FROM sessions'); db.commit()
    print('Updated demo accounts and student names. Academic records were preserved.')
except Exception:
    db.rollback(); raise
finally: db.close()
