"""Initialize an empty dedicated PostgreSQL database; optionally copy a SQLite backup.
DATABASE_OWNER_URL and APP_DB_PASSWORD are needed only for setup, not the web app.
"""
import argparse, os, sqlite3, tempfile
from pathlib import Path
import psycopg
from psycopg import sql
from init_db import ROOT, initialize

TABLES=('users','roles','lecturers','students','courses','enrollments','audit','progress_marks','attendance','final_exam','homework_marks')
p=argparse.ArgumentParser(); p.add_argument('--sqlite',help='Path to existing SQLite database to copy'); args=p.parse_args()
owner=os.environ.get('DATABASE_OWNER_URL'); password=os.environ.get('APP_DB_PASSWORD')
if not owner or not password or len(password)<12: raise SystemExit('Set DATABASE_OWNER_URL and APP_DB_PASSWORD (at least 12 characters).')
# Seed a temporary database only when no existing database is supplied.
tmp=None
if args.sqlite: source=Path(args.sqlite)
else:
    demo=os.environ.get('DEMO_PASSWORD')
    if not demo: raise SystemExit('Set DEMO_PASSWORD for demo accounts, or use --sqlite to preserve existing accounts.')
    tmp=tempfile.TemporaryDirectory(); source=Path(tmp.name)/'seed.db'; initialize(source,demo)
if not source.is_file(): raise SystemExit('SQLite database not found.')
source_db=sqlite3.connect('file:'+str(source.resolve())+'?mode=ro',uri=True); source_db.row_factory=sqlite3.Row
try:
 with psycopg.connect(owner) as db:
  if db.execute("SELECT to_regclass('public.users')").fetchone()[0] is not None: raise SystemExit('Target database is not empty. No changes made.')
  if db.execute("SELECT 1 FROM pg_roles WHERE rolname='university_app'").fetchone(): raise SystemExit('Role university_app already exists. Use a new isolated PostgreSQL instance or review it manually.')
  db.execute(sql.SQL('CREATE ROLE university_app LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT').format(sql.Literal(password)))
  db.execute((ROOT/'database/postgres-schema.sql').read_text(),prepare=False)
  for table in TABLES:
   if not source_db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone(): continue
   columns={r[1] for r in source_db.execute('PRAGMA table_info('+table+')')}
   target={r[0] for r in db.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=%s",(table,))}
   selected=sorted(columns & target)
   if not selected: continue
   query=sql.SQL('INSERT INTO {} ({}) VALUES ({})').format(sql.Identifier(table),sql.SQL(',').join(map(sql.Identifier,selected)),sql.SQL(',').join(sql.Placeholder()*len(selected)))
   for row in source_db.execute('SELECT '+','.join('"'+c+'"' for c in selected)+' FROM "'+table+'"'):
    db.execute(query,tuple(row[c] for c in selected))
  # Identity sequences must follow explicitly migrated IDs.
  for table in ('users','students','courses','audit'):
   db.execute(sql.SQL("SELECT setval(pg_get_serial_sequence({}, 'id'), COALESCE((SELECT MAX(id) FROM {}),0)+1, false)").format(sql.Literal(table),sql.Identifier(table)))
  database_name=db.execute('SELECT current_database()').fetchone()[0]
  db.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(database_name)))
  db.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO university_app').format(sql.Identifier(database_name)))
  db.execute('REVOKE ALL ON SCHEMA public FROM PUBLIC')
  db.execute('GRANT USAGE ON SCHEMA public TO university_app')
  db.execute('GRANT SELECT, INSERT ON users, students TO university_app')
  db.execute('GRANT UPDATE(disabled) ON users TO university_app')
  db.execute('GRANT UPDATE(name,email) ON students TO university_app')
  db.execute('GRANT SELECT, INSERT, DELETE ON roles TO university_app')
  db.execute('GRANT SELECT ON lecturers, courses TO university_app')
  db.execute('GRANT UPDATE(email) ON lecturers TO university_app')
  db.execute('GRANT SELECT, INSERT ON enrollments, progress_marks, attendance, final_exam, homework_marks TO university_app')
  db.execute('GRANT UPDATE(grade) ON enrollments TO university_app')
  db.execute('GRANT UPDATE(mark2) ON progress_marks TO university_app')
  db.execute('GRANT UPDATE(week,status) ON attendance TO university_app')
  db.execute('GRANT UPDATE(score) ON final_exam, homework_marks TO university_app')
  db.execute('GRANT SELECT, INSERT, DELETE ON sessions TO university_app')
  db.execute('GRANT SELECT, INSERT ON audit TO university_app')
  db.execute('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO university_app')
 print('PostgreSQL initialized. SQLite source was not changed; existing sessions are not copied.')
finally:
 source_db.close()
 if tmp: tmp.cleanup()
