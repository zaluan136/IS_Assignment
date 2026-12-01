"""PostgreSQL connection and compatibility helpers; passwords come from DATABASE_URL."""
import os, sqlite3
import psycopg
from psycopg.rows import dict_row

class Row(dict):
    def __getitem__(self, key):
        if isinstance(key, int): return tuple(self.values())[key]
        return super().__getitem__(key)
class Cursor:
    def __init__(self, cursor): self.cursor=cursor
    @property
    def rowcount(self): return self.cursor.rowcount
    def fetchone(self):
        r=self.cursor.fetchone(); return Row(r) if r is not None else None
    def fetchall(self): return [Row(r) for r in self.cursor.fetchall()]
    def __iter__(self): return iter(self.fetchall())
class Connection:
    def __init__(self, dsn): self.connection=psycopg.connect(dsn,row_factory=dict_row)
    def execute(self, query, params=()):
        # All placeholders in this code are positional. SQL identifiers are never user input.
        return Cursor(self.connection.execute(query.replace('?', '%s'), params))
    def commit(self): self.connection.commit()
    def rollback(self): self.connection.rollback()
    def close(self): self.connection.close()
    def __enter__(self): return self
    def __exit__(self, typ, value, tb):
        try:
            if typ is None: self.commit()
            else: self.rollback()
        finally: self.close()

def connect_postgres():
    dsn=os.environ.get('DATABASE_URL')
    if not dsn: raise RuntimeError('DATABASE_URL must point to the restricted application account')
    return Connection(dsn)

def table_exists(db,name):
    return bool(db.execute("SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_name=?",(name,)).fetchone())
def columns(db,name):
    return {r['column_name'] for r in db.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=?",(name,))}
