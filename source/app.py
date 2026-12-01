"""Educational university records application. Python 3.10+, standard library only."""
import hashlib, hmac, html, os, re, secrets, sqlite3, time
from contextvars import ContextVar
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server
from init_db import hash_password

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = os.environ.get('APP_DB', str(ROOT/'data/app.db'))
DUMMY_HASH = hash_password('not-a-real-password')
ROLES = {'student','lecturer','registrar','auditor','admin'}

def verify_password(password, encoded):
    try:
        name, rounds, salt, expected = encoded.split('$')
        if name != 'pbkdf2_sha256': return False
        value = hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),int(rounds))
        return hmac.compare_digest(value,bytes.fromhex(expected))
    except (ValueError, TypeError): return False

def connect():
    db = sqlite3.connect(DB_PATH, timeout=5); db.row_factory=sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON'); return db

def audit(db, actor, event, target, result, details=''):
    db.execute('INSERT INTO audit(actor,event,target,result,details) VALUES(?,?,?,?,?)',(str(actor),event,target,result,details))

def esc(value): return html.escape(str(value),quote=True)
ui_context = ContextVar('ui_context', default=None)
TITLES = {'University Records — Login':'Đăng nhập', 'Login failed':'Đăng nhập không thành công', 'University Records':'Tổng quan', 'Students':'Hồ sơ sinh viên', 'Student record':'Hồ sơ sinh viên', 'Courses':'Học phần', 'My course':'Học phần của tôi', 'Course roster':'Danh sách sinh viên', 'Audit log':'Nhật ký bảo mật', 'Role assignments':'Cấu hình vai trò', 'Administration':'Tài khoản và phân quyền'}
LABELS = {'Sign in':'Đăng nhập','Log out':'Đăng xuất','Create student':'Tạo hồ sơ sinh viên','Update':'Cập nhật','Enroll student':'Đăng ký học phần','Set grade':'Cập nhật điểm','Create user':'Tạo tài khoản','Change role':'Thay đổi vai trò','Disable user':'Vô hiệu hóa','Home':'Trang chủ','Students':'Hồ sơ sinh viên','Courses':'Học phần','Audit':'Nhật ký bảo mật','Administration':'Quản trị','Access policy':'Cấu hình vai trò','Enrollments and grades':'Học phần và điểm','id':'Mã','name':'Họ và tên / Học phần','email':'Email','grade':'Điểm','code':'Mã học phần','credits':'Số tín chỉ','lecturer_id':'Mã giảng viên','timestamp':'Thời gian','actor':'Người thực hiện','event':'Sự kiện','target':'Đối tượng','result':'Kết quả','details':'Chi tiết','username':'Tên đăng nhập','password':'Mật khẩu','disabled':'Vô hiệu hóa','role':'Vai trò','user_id':'Mã tài khoản','student_id':'Mã sinh viên','course_id':'Mã học phần','New email':'Email mới','Name':'Họ và tên','Existing user ID':'Mã tài khoản','Grade 0–10':'Điểm từ 0 đến 10'}
def label(value): return LABELS.get(str(value),str(value))
def page(title, content):
    ctx=ui_context.get(); translated=TITLES.get(title,title)
    header='<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc(translated)+'</title><link rel="stylesheet" href="/static/style.css"><script defer src="/static/app.js"></script></head><body>'
    if not ctx:
        return (header+'<main class="login"><section class="login-hero"><span>ĐẠI HỌC TÔN ĐỨC THẮNG</span><h1>HỆ THỐNG QUẢN LÝ HỒ SƠ SINH VIÊN</h1><p>Tra cứu hồ sơ, học phần và kết quả học tập theo quyền được cấp.</p></section><section class="login-main"><div class="login-card">'+('<img class="login-logo" src="/static/logo.png" alt="Logo Đại học Tôn Đức Thắng">' if (ROOT/'static/logo.png').is_file() else '<span class="badge">UNIVERSITY RECORDS</span>')+'<h2>'+esc(translated)+'</h2><p>Vui lòng đăng nhập để tiếp tục.</p>'+content+'</div></section></main></body></html>').encode()
    roles=ctx['roles']; path=ctx['path']; links=[('/','Tổng quan')]
    if roles & {'student','registrar'}: links.append(('/students','Hồ sơ sinh viên'))
    if roles & {'student','registrar','lecturer'}: links.append(('/courses','Học phần'))
    if 'auditor' in roles: links.extend([('/audit','Nhật ký bảo mật'),('/policy','Cấu hình vai trò')])
    if 'admin' in roles: links.append(('/admin','Tài khoản và phân quyền'))
    nav=''.join('<a class="'+('active' if path==url else '')+'" href="'+url+'">'+esc(text)+'</a>' for url,text in links)
    names={'student':'Sinh viên','lecturer':'Giảng viên','registrar':'Giáo vụ','auditor':'Kiểm toán','admin':'Quản trị'}
    role_text=', '.join(names[x] for x in sorted(roles))
    top='<header class="topbar"><div class="brand">'+('<img class="logo" src="/static/logo.png" alt="Logo Đại học Tôn Đức Thắng">' if (ROOT/'static/logo.png').is_file() else '<span class="brand-mark">TDTU</span>')+'<span>ĐẠI HỌC TÔN ĐỨC THẮNG<small>HỆ THỐNG QUẢN LÝ HỒ SƠ SINH VIÊN</small></span></div><div class="account">'+esc(ctx.get('display_name',ctx['user']))+' · '+esc(role_text)+'</div></header>'
    sidebar='<aside class="sidebar '+('sidebar-blue' if roles & {'registrar','auditor','admin'} and not roles & {'student','lecturer'} else '')+'"><div class="sidebar-label">Điều hướng</div>'+nav+form('/logout',ctx['csrf'],'','Log out')+'</aside>'
    return (header+top+'<div class="layout">'+sidebar+'<main class="content"><div class="eyebrow">Hệ thống quản lý hồ sơ sinh viên</div><h1>'+esc(translated)+'</h1>'+content+'</main></div></body></html>').encode()
def form(action, csrf, fields, label):
    return '<form method="post" action="'+esc(action)+'"><input type="hidden" name="csrf" value="'+esc(csrf)+'">'+fields+' <button>'+esc(LABELS.get(label,label))+'</button></form>'
def field(name, placeholder='', typ='text'):
    return '<input name="'+esc(name)+'" type="'+esc(typ)+'"'+(' step="any"' if name=='grade' else '')+' placeholder="'+esc(LABELS.get(placeholder or name,placeholder or name))+'" aria-label="'+esc(LABELS.get(placeholder or name,placeholder or name))+'" required>'
def table(rows, columns):
    return '<div class="table-wrap"><table><tr>'+''.join('<th>'+esc(label(c))+'</th>' for c in columns)+'</tr>'+''.join('<tr>'+''.join('<td>'+esc(row[c])+'</td>' for c in columns)+'</tr>' for row in rows)+'</table></div>'

def application(env, start_response):
    db=None
    ui_context.set(None)
    if env.get('PATH_INFO') in ('/static/style.css','/static/app.js','/static/campus.jpg','/static/logo.png') and (ROOT/'static'/env['PATH_INFO'].rsplit('/',1)[-1]).is_file() and env.get('REQUEST_METHOD') == 'GET':
        name=env['PATH_INFO'].rsplit('/',1)[-1]; data=(ROOT/'static'/name).read_bytes()
        start_response('200 OK',[('Content-Type','text/css; charset=utf-8' if name.endswith('.css') else ('application/javascript; charset=utf-8' if name.endswith('.js') else ('image/jpeg' if name.endswith('.jpg') else 'image/png'))),('Content-Length',str(len(data))),('X-Content-Type-Options','nosniff')]); return [data]
    try:
        db=connect(); method=env.get('REQUEST_METHOD','GET'); path=env.get('PATH_INFO','/')
        if method not in ('GET','POST'): return respond(start_response,405,'Method not allowed')
        if int(env.get('CONTENT_LENGTH') or 0)>16384: return respond(start_response,413,'Request too large')
        raw=env['wsgi.input'].read(int(env.get('CONTENT_LENGTH') or 0)) if method=='POST' else b''
        data={k:v[-1] for k,v in parse_qs(raw.decode('utf-8'),keep_blank_values=True,max_num_fields=30).items()}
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
        if path=='/login' and method=='GET':
            return respond(start_response,200,page('University Records — Login',form('/login','',field('username')+field('password',typ='password'),'Sign in')))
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
        if not session: return redirect(start_response,'/login')
        if method=='POST' and not hmac.compare_digest(data.get('csrf',''),csrf): return respond(start_response,403,'Invalid CSRF token')
        display_name=user
        lecturer=None
        if 'lecturer' in roles and db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='lecturers'").fetchone():
            lecturer=db.execute('SELECT * FROM lecturers WHERE user_id=?',(uid,)).fetchone()
            if lecturer: display_name=lecturer['name']
        ui_context.set({'user':user,'display_name':display_name,'roles':roles,'csrf':csrf,'path':path})
        if path=='/logout' and method=='POST':
            db.execute('DELETE FROM sessions WHERE token_hash=?',(token_hash,)); audit(db,user,'logout','session','success'); db.commit()
            return redirect(start_response,'/login',[('Set-Cookie','session=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict')])
        def deny(event='access_denied', target='resource'):
            audit(db,user,event,target,'denied'); db.commit(); return respond(start_response,403,'Forbidden')
        def student_access(sid):
            return 'registrar' in roles or ('student' in roles and db.execute('SELECT 1 FROM students WHERE id=? AND user_id=?',(sid,uid)).fetchone())
        if path=='/' and method=='GET':
            panels=[]
            if 'student' in roles:
                student=db.execute('SELECT * FROM students WHERE user_id=?',(uid,)).fetchone()
                if student:
                    has_new='code' in {row['name'] for row in db.execute('PRAGMA table_info(courses)')}
                    enrollments=db.execute('SELECT '+('c.code,c.name,c.credits,e.grade' if has_new else 'c.id,c.name,e.grade')+' FROM enrollments e JOIN courses c ON c.id=e.course_id WHERE e.student_id=?',(student['id'],)).fetchall()
                    panels.append('<h2>Sinh viên — Tổng quan</h2><div class="overview"><section class="card"><div class="card-heading">Thông tin cá nhân</div><div class="profile"><div class="avatar">'+esc(student['name'][:1])+'</div><div><strong>'+esc(student['name'])+'</strong><p>Mã sinh viên: '+esc(user)+'</p>'+('<p>Ngành: '+esc(student['major'])+'<br>Khoa: '+esc(student['faculty'])+'</p>' if 'major' in student.keys() else '')+'<span class="badge">Sinh viên</span></div></div></section><section class="card"><div class="card-heading">Thông tin liên hệ</div><p>Email: '+esc(student['email'])+'</p>'+('<p>Số điện thoại: '+esc(student['phone'])+'</p>' if 'phone' in student.keys() else '')+'<a class="outline-button" href="/students/'+str(student['id'])+'">Chỉnh sửa liên hệ</a></section></div><div class="section-title"><h2>Học phần đang học và kết quả</h2><a href="/courses">Xem học phần</a></div>'+table(enrollments,['code','name','credits','grade'] if has_new else ['id','name','grade']))
                else: panels.append('<div class="panel">Tài khoản chưa được liên kết với hồ sơ sinh viên.</div>')
            if 'lecturer' in roles:
                courses=db.execute('SELECT id,name FROM courses WHERE lecturer_id=?',(uid,)).fetchall()
                cards=''.join('<a class="course-link" href="/courses/'+str(c['id'])+'"><strong>'+esc(c['name'])+'</strong><span>Mã học phần: '+str(c['id'])+'</span></a>' for c in courses)
                roster=[]
                if courses:
                    roster=db.execute('SELECT s.id,s.name,e.grade FROM students s JOIN enrollments e ON e.student_id=s.id WHERE e.course_id=?',(courses[0]['id'],)).fetchall()
                course_title=esc(courses[0]['name']) if courses else 'Chưa có học phần'
                roster_link='<p><a class="outline-button" href="/courses/'+str(courses[0]['id'])+'">Mở danh sách và cập nhật điểm</a></p>' if courses else ''
                panels.append('<h2>Giảng viên — Môn được phân công</h2><div class="teaching-grid"><section class="card"><div class="card-heading">Danh sách học phần</div>'+(cards or '<p>Chưa có học phần được phân công.</p>')+'</section><section class="card"><div class="card-heading">'+course_title+' — Danh sách sinh viên</div>'+table(roster,['id','name','grade'])+roster_link+'</section></div>')
            if 'registrar' in roles:
                students=db.execute('SELECT id,name,email FROM students ORDER BY id').fetchall()
                panels.append('<div class="section-title"><h2>Giáo vụ — Hồ sơ sinh viên</h2><a href="/students">Quản lý hồ sơ</a></div>'+table(students,['id','name','email'])+'<p><a href="/courses">Quản lý đăng ký học phần</a></p>')
            if 'auditor' in roles:
                logs=db.execute('SELECT timestamp,actor,event,target,result FROM audit ORDER BY id DESC LIMIT 10').fetchall()
                panels.append('<div class="section-title"><h2>Kiểm toán — Nhật ký bảo mật</h2><a href="/audit">Xem tất cả</a></div>'+table(logs,['timestamp','actor','event','target','result'])+'<p><a href="/policy">Xem cấu hình vai trò</a></p>')
            if 'admin' in roles:
                accounts=db.execute('SELECT id,username,disabled FROM users ORDER BY id').fetchall()
                panels.append('<div class="section-title"><h2>Quản trị — Tài khoản người dùng</h2><a href="/admin">Quản lý tài khoản và vai trò</a></div>'+table(accounts,['id','username','disabled']))
            return respond(start_response,200,page('University Records',''.join(panels)))
        if path=='/students' and method=='GET':
            if 'registrar' in roles: rows=db.execute('SELECT id,name,email FROM students').fetchall()
            elif 'student' in roles: rows=db.execute('SELECT id,name,email FROM students WHERE user_id=?',(uid,)).fetchall()
            else: return deny()
            return respond(start_response,200,page('Students','<p><a href="/">Home</a></p>'+''.join('<p><a href="/students/'+str(r['id'])+'">'+esc(r['name'])+'</a></p>' for r in rows)+(form('/students',csrf,field('user_id','Existing user ID','number')+field('name')+field('email',typ='email'),'Create student') if 'registrar' in roles else '')))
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
                email=data.get('email','').strip(); name=data.get('name',row['name']).strip() if 'registrar' in roles else row['name']
                if not name or len(name)>100 or len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email): return respond(start_response,400,'Invalid student data')
                db.execute('UPDATE students SET name=?,email=? WHERE id=?',(name,email,sid)); audit(db,user,'student_update',target,'success'); db.commit(); return redirect(start_response,path)
            grades=db.execute('SELECT c.id,c.name,e.grade FROM enrollments e JOIN courses c ON c.id=e.course_id WHERE e.student_id=?',(sid,)).fetchall()
            inputs=(field('name','Name') if 'registrar' in roles else '')+field('email','New email','email')
            return respond(start_response,200,page('Student record','<p><a href="/">Home</a></p>'+table([row],['id','name','email'])+'<h2>Enrollments and grades</h2>'+table(grades,['id','name','grade'])+form(path,csrf,inputs,'Update')))
        if path=='/courses' and method=='GET':
            if 'registrar' in roles: rows=db.execute('SELECT id,name,lecturer_id FROM courses').fetchall()
            elif 'lecturer' in roles: rows=db.execute('SELECT id,name,lecturer_id FROM courses WHERE lecturer_id=?',(uid,)).fetchall()
            elif 'student' in roles: rows=db.execute('SELECT c.id,c.name,c.lecturer_id FROM courses c JOIN enrollments e ON e.course_id=c.id JOIN students s ON s.id=e.student_id WHERE s.user_id=?',(uid,)).fetchall()
            else: return deny()
            return respond(start_response,200,page('Courses','<p><a href="/">Home</a></p>'+''.join('<p><a href="/courses/'+str(r['id'])+'">'+esc(r['name'])+'</a></p>' for r in rows)+(form('/enroll',csrf,field('student_id',typ='number')+field('course_id',typ='number'),'Enroll student') if 'registrar' in roles else '')))
        match=re.fullmatch(r'/courses/(\d+)',path)
        if match and method=='GET':
            cid=int(match.group(1)); allowed='registrar' in roles or ('lecturer' in roles and db.execute('SELECT 1 FROM courses WHERE id=? AND lecturer_id=?',(cid,uid)).fetchone())
            if not allowed and 'student' in roles:
                own=db.execute('SELECT c.name,e.grade FROM courses c JOIN enrollments e ON e.course_id=c.id JOIN students s ON s.id=e.student_id WHERE c.id=? AND s.user_id=?',(cid,uid)).fetchall()
                if own: return respond(start_response,200,page('My course','<p><a href="/">Home</a></p>'+table(own,['name','grade'])))
            if not allowed: return deny('record_access','course:'+str(cid))
            rows=db.execute('SELECT s.id,s.name,e.grade FROM students s JOIN enrollments e ON e.student_id=s.id WHERE e.course_id=?',(cid,)).fetchall()
            inputs=field('student_id',typ='number')+field('course_id',typ='number')+field('grade','Grade 0–10','number')
            return respond(start_response,200,page('Course roster','<p><a href="/">Home</a></p>'+table(rows,['id','name','grade'])+(form('/grade',csrf,inputs,'Set grade') if 'lecturer' in roles else '')))
        if path=='/enroll' and method=='POST':
            if 'registrar' not in roles: return deny()
            if not data.get('student_id','').isdigit() or not data.get('course_id','').isdigit(): return respond(start_response,400,'Invalid IDs')
            sid,cid=int(data['student_id']),int(data['course_id']); db.execute('INSERT INTO enrollments(student_id,course_id) VALUES(?,?)',(sid,cid)); audit(db,user,'enrollment_create',f'course:{cid}/student:{sid}','success'); db.commit(); return redirect(start_response,'/courses')
        if path=='/grade' and method=='POST':
            s,c=data.get('student_id',''),data.get('course_id',''); target=f'course:{c[:20]}/student:{s[:20]}'
            if not s.isdigit() or not c.isdigit(): return respond(start_response,400,'Invalid IDs')
            sid,cid=int(s),int(c)
            if 'lecturer' not in roles or not db.execute('SELECT 1 FROM courses WHERE id=? AND lecturer_id=?',(cid,uid)).fetchone(): return deny('grade_modify',target)
            try: grade=float(data.get('grade',''))
            except ValueError: return respond(start_response,400,'Invalid grade')
            if not 0<=grade<=10: return respond(start_response,400,'Invalid grade')
            result=db.execute('UPDATE enrollments SET grade=? WHERE student_id=? AND course_id=?',(grade,sid,cid))
            if not result.rowcount: return respond(start_response,404,'Enrollment not found')
            audit(db,user,'grade_modify',target,'success'); db.commit(); return redirect(start_response,'/courses/'+str(cid))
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
            return respond(start_response,200,page('Administration','<p><a href="/">Home</a></p>'+table(rows,['id','username','disabled'])+form('/admin/user',csrf,field('username')+field('password',typ='password'),'Create user')+form('/admin/role',csrf,field('user_id',typ='number')+field('role')+'<select name="action"><option>assign</option><option>remove</option></select>','Change role')+form('/admin/disable',csrf,field('user_id',typ='number'),'Disable user')))
        if path.startswith('/admin/') and method=='POST':
            if 'admin' not in roles: return deny()
            if path=='/admin/user':
                name=data.get('username',''); password=data.get('password','')
                if not re.fullmatch(r'[A-Za-z0-9_.-]{3,40}',name) or not 8<=len(password)<=1024: return respond(start_response,400,'Invalid username or password')
                db.execute('INSERT INTO users(username,password_hash) VALUES(?,?)',(name,hash_password(password))); audit(db,user,'user_create','user:'+name,'success')
            elif path=='/admin/role':
                role=data.get('role',''); action=data.get('action',''); target=data.get('user_id','')
                if role not in ROLES or action not in ('assign','remove') or not target.isdigit(): return respond(start_response,400,'Invalid role assignment')
                if action=='assign': db.execute('INSERT INTO roles VALUES(?,?)',(int(target),role))
                else: db.execute('DELETE FROM roles WHERE user_id=? AND role=?',(int(target),role))
                audit(db,user,'role_'+action,'user:'+target,'success','role='+role)
            elif path=='/admin/disable':
                target=data.get('user_id','')
                if not target.isdigit(): return respond(start_response,400,'Invalid user ID')
                updated=db.execute('UPDATE users SET disabled=1 WHERE id=?',(int(target),))
                if not updated.rowcount: return respond(start_response,404,'User not found')
                db.execute('DELETE FROM sessions WHERE user_id=?',(int(target),)); audit(db,user,'user_disable','user:'+target,'success')
            else: return respond(start_response,404,'Not found')
            db.commit(); return redirect(start_response,'/admin')
        return respond(start_response,404,'Not found')
    except (sqlite3.IntegrityError, ValueError, UnicodeError):
        if db: db.rollback()
        return respond(start_response,400,'Invalid request or conflicting data')
    except Exception:
        if db: db.rollback()
        return respond(start_response,500,'An internal error occurred')
    finally:
        if db: db.close()

def respond(start,status,body,headers=None):
    if isinstance(body,str): body=page(str(status),esc(body))
    names={200:'OK',400:'Bad Request',401:'Unauthorized',403:'Forbidden',404:'Not Found',405:'Method Not Allowed',413:'Payload Too Large',500:'Internal Server Error'}
    start(f'{status} {names[status]}',[('Content-Type','text/html; charset=utf-8'),('Content-Length',str(len(body))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Content-Security-Policy',"default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")]+(headers or [])); return [body]
def redirect(start,path,headers=None):
    start('303 See Other',[('Location',path),('Cache-Control','no-store')]+(headers or [])); return [b'']
if __name__=='__main__':
    print('Serving at http://127.0.0.1:8088'); make_server('127.0.0.1',8088,application).serve_forever()
