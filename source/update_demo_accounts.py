"""Update only the original demo accounts, preserving academic records.
Stop the server and back up the database before running this one-time migration.
"""
import os, sqlite3
from pathlib import Path
from init_db import hash_password, ROOT

path=Path(os.environ.get('APP_DB', str(ROOT/'data/app.db')))
if not path.is_file(): raise SystemExit('Database not found; initialize a new one instead.')
password=os.environ.get('DEMO_PASSWORD')
if not password or len(password)<8: raise SystemExit('Set DEMO_PASSWORD (at least 8 characters).')
mapping={'alice':'sv01','bob':'sv02','lecturer':'ly.gia.luan','registrar':'pham.thanh.nhan','auditor':'huynh.quoc.vuong','admin':'quan.tri','lecturer2':'giang.vien.b'}
db=sqlite3.connect(path)
try:
    db.execute('PRAGMA foreign_keys=ON')
    for old,new in mapping.items():
        oldrow=db.execute('SELECT id FROM users WHERE username=?',(old,)).fetchone()
        newrow=db.execute('SELECT id FROM users WHERE username=?',(new,)).fetchone()
        if oldrow and newrow: raise ValueError('Both old and new username exist: '+new)
        if not oldrow and not newrow: raise ValueError('Demo account missing: '+old)
    for old,new in mapping.items():
        db.execute('UPDATE users SET username=?,password_hash=? WHERE username IN (?,?)',(new,hash_password(password),old,new))
    if not db.execute("SELECT 1 FROM users WHERE username='sv03'").fetchone():
        uid=db.execute('INSERT INTO users(username,password_hash) VALUES(?,?)',('sv03',hash_password(password))).lastrowid
        db.execute('INSERT INTO roles(user_id,role) VALUES(?,?)',(uid,'student'))
        db.execute('INSERT INTO students(user_id,name,email) VALUES(?,?,?)',(uid,'Nguyễn Thị C','sv03@example.edu'))
    db.execute('DELETE FROM sessions')
    db.commit(); print('Updated demo accounts. Existing academic records were preserved.')
except Exception:
    db.rollback(); raise
finally: db.close()
