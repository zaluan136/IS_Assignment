"""Thêm điểm và điểm danh demo còn thiếu, không sửa điểm đã có.
Chỉ chạy trên dữ liệu giả của nhóm, bằng tài khoản PostgreSQL ứng dụng.
"""
from datetime import date, timedelta
from db import connect_postgres

STUDENTS=('SV01','SV02','SV03')
COURSES=('IS101','CS201','DB201','NET101')
# Từng sinh viên có cùng tổng điểm bốn môn nếu các bản ghi còn trống.
HOMEWORK=(7.0,8.0,9.0,8.0)
MIDTERM=(8.0,9.0,7.0,8.0)
FINAL=(9.0,7.0,8.0,8.0)

def seed(db):
    rows=db.execute("SELECT u.username,s.id AS sid,c.id AS cid,c.code FROM users u JOIN students s ON s.user_id=u.id JOIN enrollments e ON e.student_id=s.id JOIN courses c ON c.id=e.course_id WHERE u.username IN (?,?,?) AND c.code IN (?,?,?,?)", STUDENTS+COURSES).fetchall()
    pairs={(r['username'],r['code']):(r['sid'],r['cid']) for r in rows}
    if len(rows)!=12 or set(pairs)!={(u,c) for u in STUDENTS for c in COURSES}:
        raise ValueError('Không đủ 3 sinh viên và 4 học phần mẫu đã đăng ký; không thêm dữ liệu. Kiểm tra lại dữ liệu mẫu trước.')
    counts={'giữa kỳ':0,'bài tập':0,'cuối kỳ':0,'điểm danh':0}
    for i,user in enumerate(STUDENTS):
        for j,code in enumerate(COURSES):
            sid,cid=pairs[user,code]; idx=(i+j)%4
            mid=db.execute('INSERT INTO progress_marks(student_id,course_id,mark2) VALUES(?,?,?) ON CONFLICT(student_id,course_id) DO UPDATE SET mark2=excluded.mark2 WHERE progress_marks.mark2 IS NULL',(sid,cid,MIDTERM[idx])); counts['giữa kỳ']+=mid.rowcount
            hw=db.execute('INSERT INTO homework_marks(student_id,course_id,score) VALUES(?,?,?) ON CONFLICT(student_id,course_id) DO NOTHING',(sid,cid,HOMEWORK[idx])); counts['bài tập']+=hw.rowcount
            final=db.execute('INSERT INTO final_exam(student_id,course_id,score) VALUES(?,?,?) ON CONFLICT(student_id,course_id) DO NOTHING',(sid,cid,FINAL[idx])); counts['cuối kỳ']+=final.rowcount
            existing=db.execute('SELECT 1 FROM attendance WHERE student_id=? AND course_id=? LIMIT 1',(sid,cid)).fetchone()
            if not existing:
                for week in range(1,9):
                    day=(date(2026,9,7)+timedelta(weeks=week-1,days=j)).isoformat()
                    status='absent' if week==((i+j)%8)+1 else 'present'
                    db.execute('INSERT INTO attendance(student_id,course_id,lesson_date,week,status) VALUES(?,?,?,?,?)',(sid,cid,day,week,status)); counts['điểm danh']+=1
    if any(counts.values()):
        db.execute('INSERT INTO audit(actor,event,target,result,details) VALUES(?,?,?,?,?)',('demo_seed','sample_data_create','sample_assessments','success','Dữ liệu minh họa; không ghi đè điểm hiện có'))
    return counts

if __name__=='__main__':
    try:
        with connect_postgres() as db: result=seed(db)
        print('Đã thêm dữ liệu demo còn thiếu:',', '.join(f'{key}: {value}' for key,value in result.items()))
        print('Điểm hoặc điểm danh đã có được giữ nguyên.')
    except ValueError as exc: raise SystemExit(str(exc))
