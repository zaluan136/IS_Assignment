"""Educational university records application. Python 3.10+, standard library only."""
import hashlib, hmac, html, os, re, secrets, sqlite3, time
from contextvars import ContextVar
from datetime import date, timedelta
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server
from init_db import hash_password
from db import connect_postgres, table_exists, columns as db_columns
import psycopg

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = os.environ.get('APP_DB', str(ROOT/'data/app.db'))
DUMMY_HASH = hash_password('not-a-real-password')
ROLES = {'student','lecturer','registrar','auditor','admin'}
# Lịch minh họa cho bốn học phần mẫu; không đại diện lịch chính thức.
DEMO_SCHEDULE={'IS101':(0,'Thứ 2','Ca 1 · 07:00–09:30'), 'CS201':(1,'Thứ 3','Ca 2 · 09:45–12:15'), 'DB201':(2,'Thứ 4','Ca 3 · 13:00–15:30'), 'NET101':(3,'Thứ 5','Ca 4 · 15:45–18:15')}
def demo_lesson(code,week):
    if code not in DEMO_SCHEDULE or not 1<=week<=15: return None
    offset,weekday,shift=DEMO_SCHEDULE[code]
    return ((date(2026,9,7)+timedelta(weeks=week-1,days=offset)).isoformat(),weekday,shift)


def verify_password(password, encoded):
    try:
        name, rounds, salt, expected = encoded.split('$')
        if name != 'pbkdf2_sha256': return False
        value = hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),int(rounds))
        return hmac.compare_digest(value,bytes.fromhex(expected))
    except (ValueError, TypeError): return False

def connect():
    return connect_postgres()

def audit(db, actor, event, target, result, details=''):
    db.execute('INSERT INTO audit(actor,event,target,result,details) VALUES(?,?,?,?,?)',(str(actor),event,target,result,details))

def computed_grade(db, sid, cid):
    """Return weighted total only when all components and attendance exist."""
    required=('attendance','progress_marks','homework_marks','final_exam')
    for table_name in required:
        if not table_exists(db,table_name): return None
    a=db.execute("SELECT COUNT(*) AS total, SUM(CASE WHEN status='present' THEN 1.0 WHEN status='late' THEN 0.5 ELSE 0 END) AS present FROM attendance WHERE student_id=? AND course_id=?",(sid,cid)).fetchone()
    middle=db.execute('SELECT mark2 FROM progress_marks WHERE student_id=? AND course_id=?',(sid,cid)).fetchone()
    homework=db.execute('SELECT score FROM homework_marks WHERE student_id=? AND course_id=?',(sid,cid)).fetchone()
    final=db.execute('SELECT score FROM final_exam WHERE student_id=? AND course_id=?',(sid,cid)).fetchone()
    if not a['total'] or not middle or middle['mark2'] is None or not homework or not final: return None
    return round((float(a['present'])/a['total']*10)*.2 + homework['score']*.1 + middle['mark2']*.2 + final['score']*.5,2)

def esc(value): return html.escape(str(value),quote=True)
ui_context = ContextVar('ui_context', default=None)
TITLES = {'University Records — Login':'Đăng nhập', 'Login failed':'Đăng nhập không thành công', 'University Records':'Tổng quan', 'Students':'Hồ sơ sinh viên', 'Student record':'Hồ sơ sinh viên', 'Courses':'Học phần', 'My course':'Học phần của tôi', 'Course roster':'Danh sách sinh viên', 'Audit log':'Nhật ký bảo mật', 'Role assignments':'Cấu hình vai trò', 'Administration':'Tài khoản và phân quyền'}
LABELS = {'Sign in':'Đăng nhập','Log out':'Đăng xuất','Create student':'Tạo hồ sơ sinh viên','Update':'Cập nhật','Enroll student':'Đăng ký học phần','Set grade':'Cập nhật điểm','Create user':'Tạo tài khoản','Change role':'Thay đổi vai trò','Disable user':'Vô hiệu hóa','Home':'Trang chủ','Students':'Hồ sơ sinh viên','Courses':'Học phần','Audit':'Nhật ký bảo mật','Administration':'Quản trị','Access policy':'Cấu hình vai trò','Enrollments and grades':'Học phần và điểm','id':'Mã','name':'Tên học phần','email':'Email','grade':'Điểm','code':'Mã học phần','credits':'Số tín chỉ','lecturer_id':'Mã giảng viên','timestamp':'Thời gian','actor':'Người thực hiện','event':'Sự kiện','target':'Đối tượng','result':'Kết quả','details':'Chi tiết','username':'Tên đăng nhập','password':'Mật khẩu','disabled':'Vô hiệu hóa','role':'Vai trò','user_id':'Mã tài khoản','student_id':'Mã sinh viên','course_id':'Mã học phần','New email':'Email mới','Name':'Họ và tên','Existing user ID':'Mã tài khoản','Grade 0–10':'Điểm từ 0 đến 10'}
def label(value): return LABELS.get(str(value),str(value))
ICONS={
 'home':'<path d="m3 10 9-7 9 7v9a2 2 0 0 1-2 2h-4v-6H9v6H5a2 2 0 0 1-2-2z"/>',
 'book':'<path d="M4 5a2 2 0 0 1 2-2h14v16H6a2 2 0 0 0-2 2zm0 14a2 2 0 0 1 2-2h14M8 7h8M8 11h8"/>',
 'users':'<circle cx="9" cy="8" r="3"/><path d="M3 20v-2a6 6 0 0 1 12 0v2M17 4a3 3 0 0 1 0 6m1 3a5 5 0 0 1 3 5v2"/>',
 'shield':'<path d="M12 2 4 5v6c0 5 3 8 8 11 5-3 8-6 8-11V5zM9 12l2 2 4-4"/>',
 'settings':'<circle cx="12" cy="12" r="3"/><path d="M19 12a7 7 0 0 0-.1-1l2-1-2-3-2 1a7 7 0 0 0-2-1l-.3-2h-4l-.4 2a7 7 0 0 0-2 1L6 7l-2 3 2 1a7 7 0 0 0 0 2l-2 1 2 3 2-1a7 7 0 0 0 2 1l.4 2h4l.4-2a7 7 0 0 0 2-1l2 1 2-3-2-1a7 7 0 0 0 0-1z"/>',
 'logout':'<path d="M10 4H5v16h5M14 8l4 4-4 4M8 12h10"/>',
 'user':'<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
 'lock':'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
 'edit':'<path d="m4 20 4-.8L19 8l-3-3L5 16zM14 7l3 3"/>',
 'mail':'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
 'phone':'<path d="M6 3h3l2 5-2 2c1 3 2 4 5 5l2-2 5 2v3a3 3 0 0 1-3 3C10 20 4 14 3 6a3 3 0 0 1 3-3z"/>',
}
def icon(name): return '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+ICONS[name]+'</svg>'
def page(title, content):
    ctx=ui_context.get(); translated=TITLES.get(title,title)
    header='<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc(translated)+'</title><link rel="stylesheet" href="/static/style.css"><script defer src="/static/app.js"></script></head><body>'
    logo=('<img class="logo" src="/static/logo.png" alt="Đại học Tôn Đức Thắng">' if (ROOT/'static/logo.png').is_file() else '<span class="brand-mark">TDTU</span>')
    if not ctx:
        return (header+'<main class="login"><section class="login-hero"><div class="login-university">ĐẠI HỌC TÔN ĐỨC THẮNG</div><div class="login-title"><span class="login-divider"></span><h1>HỆ THỐNG QUẢN LÝ<br>HỒ SƠ SINH VIÊN</h1><p>Quản lý thông tin học tập, điểm số và hồ sơ đào tạo tập trung.</p></div><div class="login-caption">HỆ THỐNG THÔNG TIN ĐÀO TẠO · TDTU</div></section><section class="login-main"><div class="login-card">'+logo+'<h2>'+esc(translated)+'</h2><p>Truy cập hệ thống quản lý hồ sơ sinh viên</p>'+content+'</div></section></main></body></html>').encode()
    roles=ctx['roles']; path=ctx['path']; links=[('/','Tổng quan','home')]
    if roles & {'student','registrar'}: links.append(('/students','Hồ sơ sinh viên','users'))
    if roles & {'student','registrar','lecturer'}: links.append(('/courses','Môn được phân công' if 'lecturer' in roles and 'student' not in roles else 'Học phần','book'))
    if 'lecturer' in roles: links.append(('/profile','Hồ sơ giảng viên','user'))
    if 'auditor' in roles: links.extend([('/audit','Nhật ký bảo mật','shield'),('/policy','Cấu hình truy cập','settings')])
    if 'admin' in roles: links.append(('/admin','Tài khoản và vai trò','settings'))
    nav=''.join('<a class="nav-link '+('active' if path==url else '')+'" href="'+url+'">'+icon(i)+'<span>'+esc(text)+'</span></a>' for url,text,i in links)
    names={'student':'Sinh viên','lecturer':'Giảng viên','registrar':'Giáo vụ','auditor':'Kiểm toán bảo mật','admin':'Quản trị hệ thống'}
    role_text=', '.join(names[x] for x in sorted(roles)); display=ctx.get('display_name',ctx['user'])
    top='<header class="topbar '+('topbar-blue' if roles & {'registrar','auditor','admin'} and not roles & {'student','lecturer'} else '')+'"><a href="/" class="brand">'+logo+'<span>ĐẠI HỌC<br>TÔN ĐỨC THẮNG</span></a><div class="top-content"><span class="role-pill">'+icon('user')+esc(role_text)+'</span><span class="top-title">HỆ THỐNG QUẢN LÝ HỒ SƠ SINH VIÊN</span><div class="account"><span class="account-avatar">'+esc(display[:1])+'</span><span><strong>'+esc(display)+'</strong><small>'+esc(ctx['user'])+'</small></span></div></div></header>'
    sidebar='<aside class="sidebar '+('sidebar-blue' if roles & {'registrar','auditor','admin'} and not roles & {'student','lecturer'} else '')+'"><div class="sidebar-label">MENU CHỨC NĂNG</div><nav>'+nav+'</nav><div class="sidebar-footer">'+form('/logout',ctx['csrf'],'','Log out')+'<small>© Đại học Tôn Đức Thắng</small></div></aside>'
    return (header+top+'<div class="layout">'+sidebar+'<main class="content"><h1 class="page-heading">'+esc(translated)+'</h1>'+content+'</main></div></body></html>').encode()
def form(action, csrf, fields, label):
    return '<form method="post" action="'+esc(action)+'"><input type="hidden" name="csrf" value="'+esc(csrf)+'">'+fields+' <button>'+esc(LABELS.get(label,label))+'</button></form>'
def field(name, placeholder='', typ='text'):
    return '<input name="'+esc(name)+'" type="'+esc(typ)+'"'+(' step="any"' if name=='grade' else '')+' placeholder="'+esc(LABELS.get(placeholder or name,placeholder or name))+'" aria-label="'+esc(LABELS.get(placeholder or name,placeholder or name))+'" required>'
def table(rows, columns):
    return '<div class="table-wrap"><table><tr>'+''.join('<th>'+esc(label(c))+'</th>' for c in columns)+'</tr>'+''.join('<tr>'+''.join('<td>'+('<span class="grade-value">'+esc(row[c])+'</span>' if c=='grade' and row[c] is not None else esc(row[c]) if row[c] is not None else '—')+'</td>' for c in columns)+'</tr>' for row in rows)+'</table></div>'

def application(env, start_response):
    db=None
    ui_context.set(None)
    if env.get('PATH_INFO') in ('/static/style.css','/static/app.js','/static/campus.jpg','/static/logo.png') and (ROOT/'static'/env['PATH_INFO'].rsplit('/',1)[-1]).is_file() and env.get('REQUEST_METHOD') == 'GET':
        name=env['PATH_INFO'].rsplit('/',1)[-1]; data=(ROOT/'static'/name).read_bytes()
        start_response('200 OK',[('Content-Type','text/css; charset=utf-8' if name.endswith('.css') else ('application/javascript; charset=utf-8' if name.endswith('.js') else ('image/jpeg' if name.endswith('.jpg') else 'image/png'))),('Content-Length',str(len(data))),('X-Content-Type-Options','nosniff')]); return [data]
    try:
        db=connect(); method=env.get('REQUEST_METHOD','GET'); path=env.get('PATH_INFO','/')
        if method not in ('GET','POST'): return respond(start_response,405,'Method not allowed')
        try:
            cookie=SimpleCookie(); cookie.load(env.get('HTTP_COOKIE','')); token=cookie['session'].value if 'session' in cookie else ''
        except Exception: token=''
        token_hash=hashlib.sha256(token.encode()).hexdigest()
        session=db.execute('SELECT s.*,u.username,u.disabled FROM sessions s JOIN users u ON u.id=s.user_id WHERE token_hash=? AND expires>?',(token_hash,int(time.time()))).fetchone() if token else None
        if session and session['disabled']: session=None
        user=session['username'] if session else None
        uid=session['user_id'] if session else None
        roles={r['role'] for r in db.execute('SELECT role FROM roles WHERE user_id=?',(uid,))} if uid else set()
        csrf=session['csrf'] if session else ''
        protected_events={'/grade':'grade_modify','/progress':'progress_update','/homework':'homework_update','/final-exam':'final_exam_update','/attendance':'attendance_update','/attendance/bulk':'attendance_update'}
        def reject_early(status, message, detail):
            if method=='POST' and path in protected_events:
                audit(db,user or 'anonymous',protected_events[path],'resource','denied',detail); db.commit()
            return respond(start_response,status,message)
        try: length=int(env.get('CONTENT_LENGTH') or 0)
        except ValueError: return reject_early(400,'Invalid request','invalid content length')
        if length<0: return reject_early(400,'Invalid request','invalid content length')
        if length>16384: return reject_early(413,'Request too large','request too large')
        try:
            raw=env['wsgi.input'].read(length) if method=='POST' else b''
            parsed_data=parse_qs(raw.decode('utf-8'),keep_blank_values=True,max_num_fields=400 if path=='/attendance/bulk' else 30)
        except (UnicodeError,ValueError): return reject_early(400,'Invalid request','invalid form')
        if path=='/attendance/bulk' and any(len(v)!=1 for v in parsed_data.values()): return reject_early(400,'Invalid form','duplicate fields')
        data={k:v[-1] for k,v in parsed_data.items()}
        if path=='/login' and method=='GET':
            return respond(start_response,200,page('University Records — Login',form('/login','', '<label>Tên đăng nhập</label><div class="input-icon">'+icon('user')+field('username')+'</div><label>Mật khẩu</label><div class="input-icon">'+icon('lock')+field('password',typ='password')+'</div>','Sign in')))
        if path=='/login' and method=='POST':
            name=data.get('username','')[:128]; password=data.get('password','')[:1024]
            row=db.execute('SELECT * FROM users WHERE username=?',(name,)).fetchone()
            valid=verify_password(password,row['password_hash'] if row else DUMMY_HASH)
            if not row or not valid or row['disabled']:
                audit(db,'anonymous','login','account','denied'); db.commit()
                return respond(start_response,401,page('Login failed','Tên đăng nhập hoặc mật khẩu không đúng. <a href="/login">Thử lại</a>'))
            token=secrets.token_urlsafe(32); csrf=secrets.token_urlsafe(32)
            db.execute('INSERT INTO sessions VALUES(?,?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),row['id'],csrf,int(time.time())+3600*8))
            audit(db,name,'login','account','success'); db.commit()
            cookie_value='session='+token+'; Path=/; HttpOnly; SameSite=Strict'+('; Secure' if os.environ.get('COOKIE_SECURE')=='1' else '')
            return redirect(start_response,'/',[('Set-Cookie',cookie_value)])
        if not session:
            if method=='POST' and path in protected_events:
                audit(db,'anonymous',protected_events[path],'resource','denied','unauthenticated'); db.commit()
            return redirect(start_response,'/login')
        if method=='POST' and not hmac.compare_digest(data.get('csrf',''),csrf):
            if path in protected_events:
                audit(db,user,protected_events[path],'resource','denied','invalid CSRF'); db.commit()
            return respond(start_response,403,'Invalid CSRF token')
        display_name=user
        if 'student' in roles:
            profile=db.execute('SELECT name FROM students WHERE user_id=?',(uid,)).fetchone()
            if profile: display_name=profile['name']
        lecturer=None
        if 'lecturer' in roles and table_exists(db,'lecturers'):
            lecturer=db.execute('SELECT * FROM lecturers WHERE user_id=?',(uid,)).fetchone()
            if lecturer: display_name=lecturer['name']
        ui_context.set({'user':user,'display_name':display_name,'roles':roles,'csrf':csrf,'path':path})
        if path=='/profile' and method=='GET':
            if 'lecturer' not in roles: return respond(start_response,403,'Forbidden')
            if not lecturer: return respond(start_response,404,'Not found')
            email=lecturer['email'] if 'email' in lecturer.keys() else ''
            phone=lecturer['phone'] if 'phone' in lecturer.keys() else ''
            content='<div class="dashboard-head"><div><span class="breadcrumb">TRANG CHỦ / HỒ SƠ</span><h2>Hồ sơ giảng viên</h2><p>Thông tin tài khoản giảng viên</p></div></div><div class="overview"><section class="card"><div class="card-heading">'+icon('user')+' Thông tin cá nhân</div><div class="profile"><div class="avatar">'+esc(lecturer['name'][:1])+'</div><div><strong>'+esc(lecturer['name'])+'</strong><p>Mã giảng viên: '+esc(user)+'</p><span class="badge">Giảng viên</span></div></div></section><section class="card"><div class="card-heading">'+icon('mail')+' Thông tin liên hệ</div><p>Email: '+esc(email or 'Chưa cập nhật')+'</p><p>Số điện thoại: '+esc(phone or 'Chưa cập nhật')+'</p><p class="muted">Liên hệ quản trị viên để cập nhật thông tin.</p></section></div>'
            return respond(start_response,200,page('Hồ sơ giảng viên',content))
        if path=='/logout' and method=='POST':
            db.execute('DELETE FROM sessions WHERE token_hash=?',(token_hash,)); audit(db,user,'logout','session','success'); db.commit()
            return redirect(start_response,'/login',[('Set-Cookie','session=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict')])
        def deny(event='access_denied', target='resource'):
            audit(db,user,event,target,'denied'); db.commit(); return respond(start_response,403,'Forbidden')
        def reject(event, target, status, message, details):
            audit(db,user,event,target,'denied',details); db.commit()
            return respond(start_response,status,message)
        def student_access(sid):
            return 'registrar' in roles or ('student' in roles and db.execute('SELECT 1 FROM students WHERE id=? AND user_id=?',(sid,uid)).fetchone())
        if path=='/' and method=='GET':
            panels=[]
            if 'student' in roles:
                student=db.execute('SELECT * FROM students WHERE user_id=?',(uid,)).fetchone()
                if student:
                    has_new='code' in db_columns(db,'courses')
                    enrollments=db.execute('SELECT '+('c.code,c.name,c.credits,e.grade' if has_new else 'c.id,c.name,e.grade')+' FROM enrollments e JOIN courses c ON c.id=e.course_id WHERE e.student_id=?',(student['id'],)).fetchall()
                    if has_new and table_exists(db,'homework_marks'):
                        by_code={r['code']:r['id'] for r in db.execute('SELECT id,code FROM courses')}
                        enrollments=[dict(r,grade=computed_grade(db,student['id'],by_code[r['code']])) for r in enrollments]
                    panels.append('<h2>Sinh viên — Tổng quan</h2><div class="overview"><section class="card"><div class="card-heading">'+icon('user')+' Thông tin cá nhân</div><div class="profile"><div class="avatar">'+esc(student['name'][:1])+'</div><div><strong>'+esc(student['name'])+'</strong><p>Mã sinh viên: '+esc(user)+'</p>'+('<p>Ngành: '+esc(student['major'])+'<br>Khoa: '+esc(student['faculty'])+'</p>' if 'major' in student.keys() else '')+'<span class="badge">Sinh viên</span></div></div></section><section class="card"><div class="card-heading">'+icon('mail')+' Thông tin liên hệ</div><p>Email: '+esc(student['email'])+'</p>'+('<p>Số điện thoại: '+esc(student['phone'])+'</p>' if 'phone' in student.keys() else '')+'<a class="outline-button" href="/students/'+str(student['id'])+'">'+icon('edit')+' Cập nhật liên hệ</a></section></div><div class="section-title"><h2>Học phần đang học và kết quả</h2><a href="/courses">Xem học phần</a></div>'+table(enrollments,['code','name','credits','grade'] if has_new else ['id','name','grade']))
                else: panels.append('<div class="panel">Tài khoản chưa được liên kết với hồ sơ sinh viên.</div>')
            if 'lecturer' in roles:
                has_code='code' in db_columns(db,'courses')
                courses=db.execute('SELECT id,name'+(',code,credits' if has_code else '')+' FROM courses WHERE lecturer_id=? ORDER BY id',(uid,)).fetchall()
                cards=''.join('<a class="course-link '+('selected' if index==0 else '')+'" href="/courses/'+str(c['id'])+'"><strong>'+esc(c['code'] if has_code else c['id'])+' — '+esc(c['name'])+'</strong><span>'+((str(c['credits'])+' tín chỉ') if has_code else 'Học phần được phân công')+'</span></a>' for index,c in enumerate(courses))
                roster=[]
                if courses:
                    roster=db.execute('SELECT s.id,s.name,u.username,e.grade FROM students s JOIN users u ON u.id=s.user_id JOIN enrollments e ON e.student_id=s.id WHERE e.course_id=? ORDER BY s.id',(courses[0]['id'],)).fetchall()
                if courses and table_exists(db,'homework_marks'):
                    roster=[dict(r,grade=computed_grade(db,r['id'],courses[0]['id'])) for r in roster]
                course_title=esc(courses[0]['name']) if courses else 'Chưa có học phần'
                rows=''.join('<tr><td>'+esc(r['username'])+'</td><td><strong>'+esc(r['name'])+'</strong></td><td>'+('—' if r['grade'] is None else esc(r['grade']))+'</td><td><a class="table-button" href="/courses/'+str(courses[0]['id'])+'">'+icon('edit')+' Cập nhật</a></td></tr>' for r in roster)
                roster_table='<div class="table-wrap"><table><thead><tr><th>Mã sinh viên</th><th>Họ và tên</th><th>Điểm</th><th>Thao tác</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
                panels.append('<div class="dashboard-head"><div><span class="breadcrumb">TRANG CHỦ / GIẢNG VIÊN</span><h2>Giảng viên — Môn được phân công</h2><p>Quản lý học phần và kết quả học tập của sinh viên.</p></div><span class="status-chip">Học phần phụ trách</span></div><div class="teaching-grid"><section class="card course-panel"><div class="card-heading">'+icon('book')+' Danh sách học phần</div><p class="muted">Chọn học phần để xem danh sách lớp</p>'+(cards or '<p>Chưa có học phần được phân công.</p>')+'</section><section class="card roster-panel"><div class="roster-heading"><div><span class="eyebrow-small">HỌC PHẦN ĐƯỢC PHÂN CÔNG</span><h3>'+course_title+'</h3><p>'+str(len(roster))+' sinh viên đã đăng ký</p></div><span class="status-chip">Được phép cập nhật điểm</span></div><div class="tab-bar"><span>Danh sách sinh viên</span><a href="/courses/'+str(courses[0]['id'])+'">Nhập điểm</a></div>'+roster_table+'</section></div>') if courses else panels.append('<h2>Giảng viên — Môn được phân công</h2><p>Chưa có học phần được phân công.</p>')
            if 'registrar' in roles:
                students=db.execute('SELECT s.id,s.name,s.email,u.username FROM students s JOIN users u ON u.id=s.user_id ORDER BY s.id').fetchall()
                rows=''.join('<tr><td>'+esc(r['username'])+'</td><td><strong>'+esc(r['name'])+'</strong></td><td>'+esc(r['email'])+'</td><td><a class="table-button" href="/students/'+str(r['id'])+'">Xem hồ sơ</a></td></tr>' for r in students)
                student_table='<div class="table-wrap"><table><tr><th>Mã sinh viên</th><th>Họ và tên</th><th>Email</th><th>Thao tác</th></tr>'+rows+'</table></div>'
                panels.append('<div class="dashboard-head"><div><span class="breadcrumb">TRANG CHỦ / GIÁO VỤ</span><h2>Giáo vụ — Quản lý hồ sơ sinh viên</h2><p>Quản lý hồ sơ và đăng ký học phần</p></div><a class="primary-link" href="/students">Quản lý hồ sơ</a></div><div class="panel-tabs"><a class="active" href="/students">Danh sách sinh viên</a><a href="/courses">Quản lý đăng ký học</a></div><section class="card"><div class="card-heading">'+icon('users')+' Danh sách sinh viên <span class="count-chip">'+str(len(students))+'</span></div>'+student_table+'</section>')
            if 'auditor' in roles:
                logs=db.execute('SELECT timestamp,actor,event,target,result FROM audit ORDER BY id DESC LIMIT 10').fetchall()
                panels.append('<div class="dashboard-head"><div><span class="breadcrumb">TRANG CHỦ / KIỂM TOÁN</span><h2>Kiểm toán bảo mật — Nhật ký truy cập</h2><p>Theo dõi các sự kiện bảo mật gần đây</p></div><span class="status-chip">Chế độ chỉ đọc</span></div><div class="panel-tabs"><a class="active" href="/audit">Nhật ký hệ thống</a><a href="/policy">Cấu hình truy cập</a></div><section class="card"><div class="card-heading">'+icon('shield')+' Nhật ký gần đây</div>'+table(logs,['timestamp','actor','event','target','result'])+'<div class="card-footer"><a class="outline-button" href="/audit">Xem toàn bộ nhật ký</a><a class="outline-button" href="/policy">Xem cấu hình vai trò</a></div></section>')
            if 'admin' in roles:
                accounts=db.execute("SELECT u.id,u.username,u.disabled,COALESCE(STRING_AGG(r.role, ', '), '—') AS roles FROM users u LEFT JOIN roles r ON r.user_id=u.id GROUP BY u.id ORDER BY u.id").fetchall()
                role_names={'student':'Sinh viên','lecturer':'Giảng viên','registrar':'Giáo vụ','auditor':'Kiểm toán','admin':'Quản trị'}
                rows=''.join('<tr><td>'+esc(r['username'])+'</td><td>'+esc(', '.join(role_names.get(v,v) for v in r['roles'].split(', ')))+'</td><td><span class="'+('disabled-chip' if r['disabled'] else 'status-chip')+'">'+('Vô hiệu hóa' if r['disabled'] else 'Hoạt động')+'</span></td></tr>' for r in accounts)
                panels.append('<div class="dashboard-head"><div><span class="breadcrumb">TRANG CHỦ / QUẢN TRỊ</span><h2>Quản trị hệ thống — Tài khoản và phân quyền</h2><p>Quản lý tài khoản và vai trò trong hệ thống</p></div><a class="primary-link" href="/admin">Quản lý tài khoản</a></div><div class="panel-tabs"><a class="active" href="/admin">Danh sách tài khoản</a><a href="/admin">Gán hoặc gỡ vai trò</a></div><section class="card"><div class="card-heading">'+icon('users')+' Tài khoản người dùng <span class="count-chip">'+str(len(accounts))+'</span></div><div class="table-wrap"><table><tr><th>Tên đăng nhập</th><th>Vai trò</th><th>Trạng thái</th></tr>'+rows+'</table></div><div class="card-footer"><a class="outline-button" href="/admin">Tạo, vô hiệu hóa hoặc phân quyền</a></div></section>')
            return respond(start_response,200,page('University Records',''.join(panels)))
        if path=='/students' and method=='GET':
            if 'student' in roles and 'registrar' not in roles:
                own=db.execute('SELECT id FROM students WHERE user_id=?',(uid,)).fetchone()
                if own: return redirect(start_response,'/students/'+str(own['id']))
            if 'registrar' in roles: rows=db.execute('SELECT id,name,email FROM students').fetchall()
            elif 'student' in roles: rows=db.execute('SELECT id,name,email FROM students WHERE user_id=?',(uid,)).fetchall()
            else: return deny()
            return respond(start_response,200,page('Students','<p><a href="/">Home</a></p>'+''.join('<p><a href="/students/'+str(r['id'])+'">'+esc(r['name'])+'</a></p>' for r in rows)+(form('/students',csrf,field('user_id','Existing user ID','number')+field('name','Name')+field('email',typ='email'),'Create student') if 'registrar' in roles else '')))
        if path=='/students' and method=='POST':
            if 'registrar' not in roles: return deny()
            name=data.get('name','').strip(); email=data.get('email','').strip(); sid=data.get('user_id','')
            if not name or len(name)>100 or len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or not sid.isdigit(): return respond(start_response,400,'Invalid student data')
            db.execute('INSERT INTO students(user_id,name,email) VALUES(?,?,?)',(int(sid),name,email)); audit(db,user,'student_create','student','success'); db.commit(); return redirect(start_response,'/students')
        match=re.fullmatch(r'/students/(\d+)',path)
        if match:
            sid=int(match.group(1)); target='student:'+str(sid)
            if not student_access(sid): return deny('record_access',target)
            row=db.execute('SELECT id,name,email FROM students WHERE id=?',(sid,)).fetchone()
            if not row: return respond(start_response,404,'Not found')
            if method=='POST':
                owns='student' in roles and bool(db.execute('SELECT 1 FROM students WHERE id=? AND user_id=?',(sid,uid)).fetchone())
                if 'email' in data:
                    if not owns or 'name' in data: return deny('student_update',target)
                    email=data.get('email','').strip()
                    if len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email): return respond(start_response,400,'Invalid email')
                    db.execute('UPDATE students SET email=? WHERE id=? AND user_id=?',(email,sid,uid))
                else:
                    if 'registrar' not in roles: return deny('student_update',target)
                    name=data.get('name','').strip()
                    if not name or len(name)>100: return respond(start_response,400,'Invalid name')
                    db.execute('UPDATE students SET name=? WHERE id=?',(name,sid))
                audit(db,user,'student_update',target,'success'); db.commit(); return redirect(start_response,path)
            grades=db.execute('SELECT c.id,c.name,e.grade FROM enrollments e JOIN courses c ON c.id=e.course_id WHERE e.student_id=?',(sid,)).fetchall()
            grades=[dict(r,grade=computed_grade(db,sid,r['id'])) for r in grades]
            owns='student' in roles and bool(db.execute('SELECT 1 FROM students WHERE id=? AND user_id=?',(sid,uid)).fetchone())
            inputs=field('email','New email','email') if owns else (field('name','Name') if 'registrar' in roles else '')
            heading='<div class="dashboard-head"><div><span class="breadcrumb">TRANG CHỦ / HỒ SƠ</span><h2>Hồ sơ sinh viên</h2><p>Thông tin cá nhân và kết quả học tập</p></div><a class="primary-link" href="/courses">Xem học phần</a></div>'
            profile='<div class="overview"><section class="card"><div class="card-heading">'+icon('user')+' Thông tin cá nhân</div><div class="profile"><div class="avatar">'+esc(row['name'][:1])+'</div><div><strong>'+esc(row['name'])+'</strong><p>Mã hồ sơ: '+str(row['id'])+'</p><span class="badge">Sinh viên</span></div></div></section><section class="card"><div class="card-heading">'+icon('mail')+' Thông tin liên hệ</div><p>Email: '+esc(row['email'])+'</p><p class="muted">Sinh viên có thể cập nhật email của mình.</p></section></div>'
            return respond(start_response,200,page('Student record',heading+profile+'<div class="section-title"><h2>Học phần và kết quả</h2></div>'+table(grades,['id','name','grade'])+(form(path,csrf,inputs,'Update') if inputs else '')))
        if path=='/courses' and method=='GET':
            columns=db_columns(db,'courses')
            extra=',c.code,c.credits' if 'code' in columns else ''
            if 'registrar' in roles: rows=db.execute('SELECT c.id,c.name,c.lecturer_id'+extra+' FROM courses c').fetchall()
            elif 'lecturer' in roles: rows=db.execute('SELECT c.id,c.name,c.lecturer_id'+extra+' FROM courses c WHERE c.lecturer_id=?',(uid,)).fetchall()
            elif 'student' in roles: rows=db.execute('SELECT c.id,c.name,c.lecturer_id'+extra+' FROM courses c JOIN enrollments e ON e.course_id=c.id JOIN students s ON s.id=e.student_id WHERE s.user_id=?',(uid,)).fetchall()
            else: return deny()
            items=''.join('<article class="subject-card"><div class="subject-card-top"><span class="subject-icon">'+icon('book')+'</span><span class="subject-code">'+esc(r['code'] if 'code' in r.keys() else 'HP'+str(r['id']))+'</span></div><h3>'+esc(r['name'])+'</h3><p>'+((str(r['credits'])+' tín chỉ · ') if 'credits' in r.keys() else '')+('Học phần được phân công' if 'lecturer' in roles else 'Thông tin học phần')+'</p><a class="subject-action" href="/courses/'+str(r['id'])+'">'+('Xem danh sách & nhập điểm' if 'lecturer' in roles else 'Xem chi tiết')+'</a></article>' for r in rows)
            body='<div class="dashboard-head"><div><span class="breadcrumb">TRANG CHỦ / HỌC PHẦN</span><h2>'+('Môn học được phân công' if 'lecturer' in roles else 'Học phần của tôi')+'</h2><p>Thông tin các học phần theo quyền truy cập của bạn.</p></div><span class="status-chip">'+str(len(rows))+' học phần</span></div><div class="subject-grid">'+items+'</div>'
            if 'registrar' in roles: body+='<section class="card"><div class="card-heading">Đăng ký học phần</div>'+form('/enroll',csrf,field('student_id',typ='number')+field('course_id',typ='number'),'Enroll student')+'</section>'
            return respond(start_response,200,page('Courses',body))
        match=re.fullmatch(r'/courses/(\d+)',path)
        if match and method=='GET':
            cid=int(match.group(1)); allowed='registrar' in roles or ('lecturer' in roles and db.execute('SELECT 1 FROM courses WHERE id=? AND lecturer_id=?',(cid,uid)).fetchone())
            if not allowed and 'student' in roles:
                own=db.execute('SELECT c.name,e.grade FROM courses c JOIN enrollments e ON e.course_id=c.id JOIN students s ON s.id=e.student_id WHERE c.id=? AND s.user_id=?',(cid,uid)).fetchall()
                if own:
                    course=own[0]
                    sid=db.execute('SELECT id FROM students WHERE user_id=?',(uid,)).fetchone()['id']
                    total=computed_grade(db,sid,cid)
                    content='<div class="dashboard-head"><div><span class="breadcrumb">HỌC PHẦN / CHI TIẾT</span><h2>'+esc(course['name'])+'</h2><p>Thông tin học phần và kết quả của bạn</p></div><a class="primary-link" href="/courses">Danh sách học phần</a></div><section class="card"><div class="card-heading">'+icon('book')+' Kết quả học tập</div><div class="profile"><div class="subject-icon">'+icon('book')+'</div><div><strong>'+esc(course['name'])+'</strong><p>Điểm học phần: <strong>'+('Chưa đủ dữ liệu để tính' if total is None else esc(total))+'</strong></p></div></div></section>'
                    sid=db.execute('SELECT id FROM students WHERE user_id=?',(uid,)).fetchone()['id']
                    available=all(table_exists(db,n) for n in ('progress_marks','attendance'))
                    if available:
                        marks=db.execute('SELECT mark1,mark2 FROM progress_marks WHERE student_id=? AND course_id=?',(sid,cid)).fetchone()
                        has_homework=table_exists(db,'homework_marks')
                        homework=db.execute('SELECT score FROM homework_marks WHERE student_id=? AND course_id=?',(sid,cid)).fetchone() if has_homework else None
                        has_exam=table_exists(db,'final_exam')
                        exam=db.execute('SELECT score FROM final_exam WHERE student_id=? AND course_id=?',(sid,cid)).fetchone() if has_exam else None
                        sessions=db.execute('SELECT lesson_date,week,status FROM attendance WHERE student_id=? AND course_id=? ORDER BY lesson_date',(sid,cid)).fetchall()
                        show=lambda value: 'Chưa có' if value is None else esc(value)
                        present=sum(1 if r['status']=='present' else 0.5 if r['status']=='late' else 0 for r in sessions)
                        qt1=(round(present/len(sessions)*10,2) if sessions else None)
                        content+='<div class="grade-detail"><section class="card"><div class="card-heading">QT1 — Điểm danh (20%)</div><span class="grade-value">'+show(qt1)+'</span></section><section class="card"><div class="card-heading">Giữa kỳ (20%)</div><span class="grade-value">'+show(marks['mark2'] if marks else None)+'</span></section><section class="card"><div class="card-heading">QT2 — Bài tập (10%)</div><span class="grade-value">'+show(homework['score'] if homework else None)+'</span></section><section class="card"><div class="card-heading">Cuối kỳ (50%)</div><span class="grade-value">'+show(exam['score'] if exam else None)+'</span></section></div><section class="card"><div class="card-heading">Điểm danh theo buổi</div>'
                        content+=('<div class="table-wrap"><table><tr><th>Tuần</th><th>Ngày học</th><th>Trạng thái</th></tr>'+''.join('<tr><td>'+str(r['week'])+'</td><td>'+esc(r['lesson_date'])+'</td><td>'+{'present':'Có mặt','late':'Đi trễ','absent':'Vắng mặt'}[r['status']]+'</td></tr>' for r in sessions)+'</table></div>' if sessions else '<p>Chưa có dữ liệu điểm danh.</p>')+'</section>'
                    else: content+='<p>Chạy cập nhật cơ sở dữ liệu để sử dụng điểm quá trình và điểm danh.</p>'
                    return respond(start_response,200,page('My course',content))
            if not allowed: return deny('record_access','course:'+str(cid))
            course=db.execute('SELECT name,lecturer_id,code FROM courses WHERE id=?',(cid,)).fetchone()
            if not course: return respond(start_response,404,'Not found')
            rows=db.execute('SELECT s.id,s.name,u.username,e.grade FROM students s JOIN users u ON u.id=s.user_id JOIN enrollments e ON e.student_id=s.id WHERE e.course_id=? ORDER BY s.id',(cid,)).fetchall()
            can_edit='lecturer' in roles and course['lecturer_id']==uid
            body=''
            for row in rows:
                total=computed_grade(db,row['id'],cid)
                grade='Chưa đủ dữ liệu' if total is None else esc(total)
                action=grade
                body+='<tr><td>'+esc(row['username'])+'</td><td>'+esc(row['name'])+'</td><td>'+action+'</td></tr>'
            panel='<div class="dashboard-head"><div><span class="breadcrumb">HỌC PHẦN / DANH SÁCH LỚP</span><h2>'+esc(course['name'])+'</h2><p>'+str(len(rows))+' sinh viên đã đăng ký</p></div><span class="status-chip">'+('Được phép cập nhật điểm' if can_edit else 'Chỉ xem')+'</span></div><div class="card"><div class="card-heading">'+icon('users')+' Danh sách sinh viên</div><div class="table-wrap"><table><tr><th>Mã sinh viên</th><th>Họ và tên</th><th>Điểm tổng kết'+(' (tự tính)' if can_edit else '')+'</th></tr>'+body+'</table></div></div>'
            has_attendance=all(table_exists(db,n) for n in ('progress_marks','attendance'))
            if can_edit and has_attendance:
                student_options=''.join('<option value="'+str(r['id'])+'">'+esc(r['username']+' — '+r['name'])+'</option>' for r in rows)
                common='<input type="hidden" name="course_id" value="'+str(cid)+'"><select name="student_id" aria-label="Sinh viên">'+student_options+'</select>'
                progress=common+'<input type="number" name="mark2" min="0" max="10" step="0.1" placeholder="Giữa kỳ (20%)" required>'

                homework_fields=common+'<input type="number" name="score" min="0" max="10" step="0.1" placeholder="QT2 — Bài tập" required>'
                exam_fields=common+'<input type="number" name="score" min="0" max="10" step="0.1" placeholder="Điểm cuối kỳ" required>'
                if course['code'] in DEMO_SCHEDULE:
                    q=parse_qs(env.get('QUERY_STRING',''),max_num_fields=5)
                    week_arg=q.get('week',['1'])[-1]
                    week=int(week_arg) if week_arg.isdigit() and 1<=int(week_arg)<=15 else 1
                    lesson,weekday,shift=demo_lesson(course['code'],week)
                    records=db.execute('SELECT student_id,status FROM attendance WHERE course_id=? AND lesson_date=?',(cid,lesson)).fetchall()
                    statuses={r['student_id']:r['status'] for r in records}
                    options=''.join('<option value="'+str(n)+'"'+(' selected' if n==week else '')+'>Tuần '+str(n)+'</option>' for n in range(1,16))
                    select_week='<form method="get" action="/courses/'+str(cid)+'#diem-danh" class="week-picker"><label for="week-choice">Tuần học</label><select id="week-choice" name="week">'+options+'</select><button type="submit">Xem tuần</button></form>'
                    roster=''
                    for r in rows:
                        selected=statuses.get(r['id']); key='s_'+str(r['id'])
                        present=' checked' if selected=='present' else ''
                        late=' checked' if selected=='late' else ''
                        absent=' checked' if selected=='absent' else ''
                        roster+='<tr><td>'+esc(r['username'])+'</td><td>'+esc(r['name'])+'</td><td><label class="attendance-choice"><input type="radio" name="'+key+'" value="present"'+present+'> Có mặt</label></td><td><label class="attendance-choice"><input type="radio" name="'+key+'" value="late"'+late+'> Đi trễ</label></td><td><label class="attendance-choice"><input type="radio" name="'+key+'" value="absent"'+absent+'> Vắng mặt</label></td><td>'+('Chưa điểm danh' if selected is None else ('Đã lưu: '+{'present':'Có mặt','late':'Đi trễ','absent':'Vắng mặt'}[selected]))+'</td></tr>'
                    bulk='<form method="post" action="/attendance/bulk" class="bulk-attendance"><input type="hidden" name="csrf" value="'+esc(csrf)+'"><input type="hidden" name="course_id" value="'+str(cid)+'"><input type="hidden" name="week" value="'+str(week)+'"><div class="attendance-toolbar"><button type="button" data-attendance-all>Chọn tất cả có mặt</button><span>Kiểm tra lại trước khi lưu</span></div><div class="table-wrap"><table><tr><th>Mã sinh viên</th><th>Họ và tên</th><th>Có mặt</th><th>Đi trễ</th><th>Vắng mặt</th><th>Trạng thái đã lưu</th></tr>'+roster+'</table></div><p class="attendance-hint">Đi trễ tính 0,5 buổi có mặt. Sinh viên chưa chọn giữ nguyên trạng thái; không tự tính là vắng.</p><button type="submit">Lưu điểm danh tuần '+str(week)+'</button></form>'
                    attendance_panel='<div class="card-heading">Điểm danh cả lớp</div><p class="attendance-hint">Lịch minh họa · '+esc(weekday)+' · '+esc(shift)+' · mỗi tuần một buổi</p>'+select_week+'<div class="lesson-info">Tuần '+str(week)+' · Ngày '+esc(date.fromisoformat(lesson).strftime('%d/%m/%Y'))+' · '+esc(shift)+'</div>'+bulk
                else:
                    attendance_panel='<div class="card-heading">Điểm danh theo buổi</div><p>Học phần này chưa có lịch mẫu. Dùng biểu mẫu bên dưới để nhập ngày và tuần.</p>'+form('/attendance',csrf,common+'<input type="date" name="lesson_date" required><input type="number" name="week" min="1" max="52" placeholder="Tuần" required><select name="status"><option value="present">Có mặt</option><option value="late">Đi trễ</option><option value="absent">Vắng mặt</option></select>','Lưu điểm danh')
                panel+='<section class="card"><div class="card-heading">Điểm giữa kỳ (20%)</div>'+form('/progress',csrf,progress,'Lưu điểm giữa kỳ')+'</section>'+('<section class="card"><div class="card-heading">QT2 — Điểm bài tập</div>'+form('/homework',csrf,homework_fields,'Lưu điểm bài tập')+'</section>' if table_exists(db,'homework_marks') else '')+'<section class="card" id="diem-danh">'+attendance_panel+'</section>'+('<section class="card"><div class="card-heading">Điểm cuối kỳ</div>'+form('/final-exam',csrf,exam_fields,'Lưu điểm cuối kỳ')+'</section>' if table_exists(db,'final_exam') else '<p>Cần chạy cập nhật cơ sở dữ liệu để nhập điểm cuối kỳ.</p>')
            return respond(start_response,200,page('Course roster',panel))
        if path=='/attendance/bulk' and method=='POST':
            course_id=data.get('course_id',''); week_arg=data.get('week','')
            if not course_id.isascii() or not course_id.isdigit() or len(course_id)>9 or not week_arg.isascii() or not week_arg.isdigit() or len(week_arg)>2 or not 1<=int(week_arg)<=15: return reject('attendance_update','resource',400,'Dữ liệu không hợp lệ','invalid course or week')
            cid,week=int(course_id),int(week_arg); target='course:'+str(cid)
            course=db.execute('SELECT code FROM courses WHERE id=? AND lecturer_id=?',(cid,uid)).fetchone() if 'lecturer' in roles else None
            if not course: return deny('attendance_update',target)
            lesson=demo_lesson(course['code'],week)
            if not lesson: return reject('attendance_update',target,400,'Học phần chưa có lịch mẫu','missing schedule')
            selected={}
            for key,value in data.items():
                if key in ('csrf','course_id','week'): continue
                match=re.fullmatch(r's_([1-9][0-9]{0,8})',key)
                if not match or value not in ('present','late','absent'): return reject('attendance_update',target,400,'Dữ liệu không hợp lệ','invalid attendance input')
                selected[int(match.group(1))]=value
            if not selected or len(selected)>150: return reject('attendance_update',target,400,'Chọn ít nhất một sinh viên; tối đa 150 sinh viên mỗi lần','invalid roster size')
            enrolled={r['student_id'] for r in db.execute('SELECT student_id FROM enrollments WHERE course_id=?',(cid,))}
            if not set(selected).issubset(enrolled): return deny('attendance_update',target)
            for sid,status in selected.items():
                existing=db.execute('SELECT status,week FROM attendance WHERE student_id=? AND course_id=? AND lesson_date=?',(sid,cid,lesson[0])).fetchone()
                if existing and existing['status']==status and existing['week']==week: continue
                db.execute('INSERT INTO attendance(student_id,course_id,lesson_date,week,status) VALUES(?,?,?,?,?) ON CONFLICT(student_id,course_id,lesson_date) DO UPDATE SET week=excluded.week,status=excluded.status',(sid,cid,lesson[0],week,status))
                audit(db,user,'attendance_update',f'course:{cid}/student:{sid}','success',f'week={week}; date={lesson[0]}; status={status}')
            db.commit(); return redirect(start_response,'/courses/'+str(cid)+'?week='+str(week)+'#diem-danh')
        if path in ('/progress','/attendance','/final-exam','/homework') and method=='POST':
            student=data.get('student_id',''); course=data.get('course_id',''); event={'/progress':'progress_update','/attendance':'attendance_update','/final-exam':'final_exam_update','/homework':'homework_update'}[path]
            if not student.isdigit() or not course.isdigit(): return reject(event,'resource',400,'Invalid IDs','invalid identifier')
            sid,cid=int(student),int(course); target=f'course:{cid}/student:{sid}'
            if 'lecturer' not in roles or not db.execute('SELECT 1 FROM courses WHERE id=? AND lecturer_id=?',(cid,uid)).fetchone(): return deny(event,target)
            if not db.execute('SELECT 1 FROM enrollments WHERE student_id=? AND course_id=?',(sid,cid)).fetchone(): return reject(event,target,404,'Enrollment not found','not enrolled')
            if path=='/progress':
                try: m2=float(data.get('mark2',''))
                except ValueError: return reject(event,target,400,'Invalid marks','invalid input')
                if not 0<=m2<=10: return reject(event,target,400,'Invalid marks','invalid input')
                db.execute('INSERT INTO progress_marks(student_id,course_id,mark2) VALUES(?,?,?) ON CONFLICT(student_id,course_id) DO UPDATE SET mark2=excluded.mark2',(sid,cid,m2))
            elif path=='/homework':
                try: score=float(data.get('score',''))
                except ValueError: return reject(event,target,400,'Invalid score','invalid input')
                if not 0<=score<=10: return reject(event,target,400,'Invalid score','invalid input')
                db.execute('INSERT INTO homework_marks VALUES(?,?,?) ON CONFLICT(student_id,course_id) DO UPDATE SET score=excluded.score',(sid,cid,score))
            elif path=='/final-exam':
                try: score=float(data.get('score',''))
                except ValueError: return reject(event,target,400,'Invalid score','invalid input')
                if not 0<=score<=10: return reject(event,target,400,'Invalid score','invalid input')
                db.execute('INSERT INTO final_exam VALUES(?,?,?) ON CONFLICT(student_id,course_id) DO UPDATE SET score=excluded.score',(sid,cid,score))
            else:
                day=data.get('lesson_date',''); week=data.get('week',''); status=data.get('status','')
                try: parsed=date.fromisoformat(day)
                except ValueError: return reject(event,target,400,'Invalid date','invalid input')
                if parsed.isoformat()!=day or not week.isdigit() or not 1<=int(week)<=52 or status not in ('present','late','absent'): return reject(event,target,400,'Invalid attendance','invalid input')
                db.execute('INSERT INTO attendance VALUES(?,?,?,?,?) ON CONFLICT(student_id,course_id,lesson_date) DO UPDATE SET week=excluded.week,status=excluded.status',(sid,cid,day,int(week),status))
            audit(db,user,event,target,'success'); db.commit(); return redirect(start_response,'/courses/'+str(cid))
        if path=='/enroll' and method=='POST':
            if 'registrar' not in roles: return deny()
            if not data.get('student_id','').isdigit() or not data.get('course_id','').isdigit(): return respond(start_response,400,'Invalid IDs')
            sid,cid=int(data['student_id']),int(data['course_id']); db.execute('INSERT INTO enrollments(student_id,course_id) VALUES(?,?)',(sid,cid)); audit(db,user,'enrollment_create',f'course:{cid}/student:{sid}','success'); db.commit(); return redirect(start_response,'/courses')
        if path=='/grade' and method=='POST':
            s,c=data.get('student_id',''),data.get('course_id','')
            if not s.isdigit() or not c.isdigit(): return reject('grade_modify','resource',400,'Invalid IDs','invalid identifier')
            sid,cid=int(s),int(c); target=f'course:{cid}/student:{sid}'
            if 'lecturer' not in roles or not db.execute('SELECT 1 FROM courses WHERE id=? AND lecturer_id=?',(cid,uid)).fetchone(): return deny('grade_modify',target)
            if not db.execute('SELECT 1 FROM enrollments WHERE student_id=? AND course_id=?',(sid,cid)).fetchone(): return reject('grade_modify',target,404,'Enrollment not found','not enrolled')
            try: grade=float(data.get('grade',''))
            except ValueError: return reject('grade_modify',target,400,'Invalid grade','invalid input')
            if not 0<=grade<=10: return reject('grade_modify',target,400,'Invalid grade','invalid input')
            return reject('grade_modify',target,410,'Không thể sửa trực tiếp điểm tổng kết. Hãy cập nhật điểm thành phần và điểm danh.','legacy endpoint retired')
        if path=='/audit' and method=='GET':
            if 'auditor' not in roles: return deny()
            rows=db.execute('SELECT id,timestamp,actor,event,target,result,details FROM audit ORDER BY id DESC LIMIT 500').fetchall()
            return respond(start_response,200,page('Audit log','<p><a href="/">Home</a> · <a href="/policy">Access policy</a></p>'+table(rows,['id','timestamp','actor','event','target','result','details'])))
        if path=='/policy' and method=='GET':
            if 'auditor' not in roles: return deny()
            rows=db.execute('SELECT u.username,r.role FROM users u JOIN roles r ON r.user_id=u.id ORDER BY u.username').fetchall()
            return respond(start_response,200,page('Role assignments',table(rows,['username','role'])))
        if path=='/admin' and method=='GET':
            if 'admin' not in roles: return deny()
            rows=db.execute('SELECT id,username,disabled FROM users ORDER BY id').fetchall()
            return respond(start_response,200,page('Administration','<p><a href="/">Home</a></p>'+table(rows,['id','username','disabled'])+form('/admin/user',csrf,field('username')+field('password',typ='password'),'Create user')+form('/admin/role',csrf,field('user_id',typ='number')+field('role')+'<select name="action"><option>assign</option><option>remove</option></select>','Change role')+form('/admin/disable',csrf,field('user_id',typ='number'),'Disable user')+'<h2>Cập nhật email tài khoản</h2>'+form('/admin/email',csrf,field('user_id',typ='number')+field('email',typ='email'),'Cập nhật email')))
        if path.startswith('/admin/') and method=='POST':
            if 'admin' not in roles: return deny()
            if path=='/admin/email':
                target=data.get('user_id',''); email=data.get('email','').strip()
                if not target.isdigit() or len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email): return respond(start_response,400,'Invalid email')
                sid=int(target); student=db.execute('UPDATE students SET email=? WHERE user_id=?',(email,sid)); teacher=db.execute('UPDATE lecturers SET email=? WHERE user_id=?',(email,sid))
                if not student.rowcount and not teacher.rowcount: return respond(start_response,404,'Profile not found')
                audit(db,user,'contact_update','user:'+target,'success')
            elif path=='/admin/user':
                name=data.get('username',''); password=data.get('password','')
                if not re.fullmatch(r'[A-Za-z0-9_.-]{3,40}',name) or not 8<=len(password)<=1024: return respond(start_response,400,'Invalid username or password')
                db.execute('INSERT INTO users(username,password_hash) VALUES(?,?)',(name,hash_password(password))); audit(db,user,'user_create','user:'+name,'success')
            elif path=='/admin/role':
                role=data.get('role',''); action=data.get('action',''); target=data.get('user_id','')
                if role not in ROLES or action not in ('assign','remove') or not target.isdigit(): return respond(start_response,400,'Invalid role assignment')
                if int(target)==uid: return deny('role_'+action,'user:'+target)
                if action=='assign': db.execute('INSERT INTO roles VALUES(?,?)',(int(target),role))
                else: db.execute('DELETE FROM roles WHERE user_id=? AND role=?',(int(target),role))
                audit(db,user,'role_'+action,'user:'+target,'success','role='+role)
            elif path=='/admin/disable':
                target=data.get('user_id','')
                if not target.isdigit(): return respond(start_response,400,'Invalid user ID')
                if int(target)==uid: return deny('user_disable','user:'+target)
                updated=db.execute('UPDATE users SET disabled=1 WHERE id=?',(int(target),))
                if not updated.rowcount: return respond(start_response,404,'User not found')
                db.execute('DELETE FROM sessions WHERE user_id=?',(int(target),)); audit(db,user,'user_disable','user:'+target,'success')
            else: return respond(start_response,404,'Not found')
            db.commit(); return redirect(start_response,'/admin')
        return respond(start_response,404,'Not found')
    except (sqlite3.IntegrityError, psycopg.IntegrityError, ValueError, UnicodeError):
        if db: db.rollback()
        return respond(start_response,400,'Invalid request or conflicting data')
    except Exception:
        if db: db.rollback()
        return respond(start_response,500,'An internal error occurred')
    finally:
        if db: db.close()

def respond(start,status,body,headers=None):
    if isinstance(body,str): body=page(str(status),esc(body))
    names={200:'OK',400:'Bad Request',401:'Unauthorized',403:'Forbidden',404:'Not Found',405:'Method Not Allowed',410:'Gone',413:'Payload Too Large',500:'Internal Server Error'}
    start(f'{status} {names[status]}',[('Content-Type','text/html; charset=utf-8'),('Content-Length',str(len(body))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Content-Security-Policy',"default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")]+(headers or [])); return [body]
def redirect(start,path,headers=None):
    start('303 See Other',[('Location',path),('Cache-Control','no-store')]+(headers or [])); return [b'']
if __name__=='__main__':
    print('Serving at http://127.0.0.1:8088'); make_server('127.0.0.1',8088,application).serve_forever()
