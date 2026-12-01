"""Allow late attendance in an existing PostgreSQL database, without changing rows."""
import os
import psycopg

dsn = os.environ.get('DATABASE_OWNER_URL')
if not dsn:
    raise SystemExit('Set DATABASE_OWNER_URL to the database owner connection string.')
with psycopg.connect(dsn) as db:
    with db.transaction():
        db.execute('ALTER TABLE attendance DROP CONSTRAINT IF EXISTS attendance_status_check')
        db.execute("ALTER TABLE attendance ADD CONSTRAINT attendance_status_check CHECK (status IN ('present','late','absent'))")
print('Attendance status updated; existing records were preserved.')
