import argparse, hashlib, os, secrets, sqlite3
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
ITERATIONS = 600_000

def hash_password(password):
    salt = secrets.token_bytes(16)
    value = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, ITERATIONS)
    return f'pbkdf2_sha256${ITERATIONS}${salt.hex()}${value.hex()}'

def initialize(path, password):
    path = Path(path)
    if path.exists(): raise SystemExit('Database already exists; remove it explicitly to reset.')
    if len(password) < 8: raise SystemExit('Demo password must have at least 8 characters.')
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.executescript((ROOT/'database/schema.sql').read_text())
    for uid, name in enumerate(('sv01','sv02','ly.gia.luan','pham.thanh.nhan','huynh.quoc.vuong','quan.tri','giang.vien.b','sv03'), 1):
        db.execute('INSERT INTO users(id,username,password_hash) VALUES(?,?,?)',(uid,name,hash_password(password)))
    db.execute("INSERT INTO roles VALUES(7,'lecturer')")
    db.executescript((ROOT/'database/seed-data.sql').read_text())
    db.commit(); db.close()
    os.chmod(path, 0o600)

if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('--db',default=str(ROOT/'data/app.db')); args=p.parse_args()
    password=os.environ.get('DEMO_PASSWORD')
    if not password: raise SystemExit('Set DEMO_PASSWORD in your environment (at least 8 characters).')
    initialize(args.db,password)
    print('Initialized:',args.db)
