import io, sqlite3, sys, tempfile, unittest, os
import psycopg
from pathlib import Path
from urllib.parse import urlencode
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'source'))
import init_db, app

class SecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dsn=os.environ.get('TEST_DATABASE_URL')
        if not dsn: raise unittest.SkipTest('Set TEST_DATABASE_URL to an isolated disposable database ending in _test')
        from psycopg.conninfo import conninfo_to_dict
        test_name=conninfo_to_dict(dsn).get('dbname','')
        owner_dsn=os.environ.get('TEST_OWNER_URL')
        if not test_name.endswith('_test') or not owner_dsn or conninfo_to_dict(owner_dsn).get('dbname') != test_name:
            raise RuntimeError('Both test URLs must target the same disposable database ending in _test')
        os.environ['DATABASE_URL']=dsn
        with psycopg.connect(owner_dsn) as db:
            for (uid,) in db.execute('SELECT id FROM users').fetchall():
                db.execute('UPDATE users SET password_hash=%s WHERE id=%s',(init_db.hash_password('Example-Password-2026'),uid))
    @classmethod
    def tearDownClass(cls): pass
    def request(self,path,method='GET',data=None,cookie=''):
        body=urlencode(data or {}).encode(); result={}
        env={'REQUEST_METHOD':method,'PATH_INFO':path,'CONTENT_LENGTH':str(len(body)),'wsgi.input':io.BytesIO(body),'HTTP_COOKIE':cookie}
        def start(status,headers): result.update(status=int(status.split()[0]),headers=dict(headers))
        result['body']=b''.join(app.application(env,start)).decode()
        return result
    def login(self,name='SV01',password='Example-Password-2026'):
        r=self.request('/login','POST',{'username':name,'password':password})
        if r['status']!=303: return r,'',''
        cookie=r['headers']['Set-Cookie'].split(';')[0]; token=cookie.split('=',1)[1]
        with app.connect() as db: csrf=db.execute('SELECT csrf FROM sessions WHERE token_hash=?',(app.hashlib.sha256(token.encode()).hexdigest(),)).fetchone()[0]
        return r,cookie,csrf
    def post(self,path,cookie,csrf,**data): return self.request(path,'POST',dict(data,csrf=csrf),cookie)
    def grade(self):
        with app.connect() as db: return db.execute('SELECT grade FROM enrollments WHERE student_id=2 AND course_id=2').fetchone()[0]
    def test_00_sample_data(self):
        with app.connect() as db:
            totals=db.execute('SELECT student_id, SUM(grade) FROM enrollments GROUP BY student_id ORDER BY student_id').fetchall()
            self.assertEqual([(row[0],row[1]) for row in totals],[(1,32.0),(2,32.0),(3,32.0)])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM courses WHERE lecturer_id IN (3,7)').fetchone()[0],4)
    def test_email_admin_only(self):
        _,student,st=self.login('SV01'); _,teacher,tt=self.login('GV01'); _,admin,at=self.login('QT01')
        self.assertEqual(self.post('/students/1',student,st,email='x@example.org')['status'],303)
        self.assertEqual(self.post('/students/2',student,st,email='x@example.org')['status'],403)
        self.assertEqual(self.post('/students/1',student,st,name='changed')['status'],403)
        self.assertEqual(self.post('/admin/email',teacher,tt,user_id=1,email='x@example.org')['status'],403)
        self.assertEqual(self.post('/admin/email',admin,at,user_id=1,email='updated@example.org')['status'],303)
        with app.connect() as db: self.assertEqual(db.execute('SELECT email FROM students WHERE id=1').fetchone()[0],'updated@example.org')
    def test_lecturer_profile(self):
        _,cookie,_=self.login('GV01'); response=self.request('/profile',cookie=cookie)
        self.assertEqual(response['status'],200); self.assertIn('Huỳnh Thị A',response['body'])
    def test_admin_cannot_grant_own_role(self):
        _,cookie,csrf=self.login('QT01')
        self.assertEqual(self.post('/admin/role',cookie,csrf,user_id=6,role='lecturer',action='assign')['status'],403)
        self.assertEqual(self.post('/admin/disable',cookie,csrf,user_id=6)['status'],403)
    def test_progress_attendance_authorization(self):
        _,lecturer,csrf=self.login('GV01'); _,other,t=self.login('GV02'); _,student,sc=self.login('SV01')
        self.assertEqual(self.post('/progress',lecturer,csrf,student_id=1,course_id=1,mark1=8,mark2=9)['status'],303)
        self.assertEqual(self.post('/attendance',lecturer,csrf,student_id=1,course_id=1,lesson_date='2026-01-05',week=1,status='present')['status'],303)
        self.assertEqual(self.post('/progress',other,t,student_id=1,course_id=1,mark1=1,mark2=1)['status'],403)
        self.assertEqual(self.post('/attendance',student,sc,student_id=1,course_id=1,lesson_date='2026-01-06',week=2,status='absent')['status'],403)
        body=self.request('/courses/1',cookie=student)['body']
        self.assertIn('2026-01-05',body); self.assertIn('QT1 — Điểm danh',body)
        with app.connect() as db:
            self.assertEqual(db.execute('SELECT mark2 FROM progress_marks WHERE student_id=1 AND course_id=1').fetchone()[0],9)
            self.assertTrue(db.execute("SELECT 1 FROM audit WHERE event='attendance_update' AND result='denied'").fetchone())
    def test_final_exam_scoped(self):
        _,lecturer,csrf=self.login('GV01'); _,other,t=self.login('GV02'); _,student,_=self.login('SV01')
        self.assertEqual(self.post('/final-exam',lecturer,csrf,student_id=1,course_id=1,score=8.5)['status'],303)
        self.assertEqual(self.post('/final-exam',other,t,student_id=1,course_id=1,score=2)['status'],403)
        self.assertIn('Cuối kỳ',self.request('/courses/1',cookie=student)['body'])
        with app.connect() as db: self.assertEqual(db.execute('SELECT score FROM final_exam WHERE student_id=1 AND course_id=1').fetchone()[0],8.5)
    def test_weighted_total(self):
        with psycopg.connect(os.environ['TEST_OWNER_URL']) as db: db.execute('DELETE FROM attendance WHERE student_id=1 AND course_id=1')
        _,c,t=self.login('GV01'); common={'student_id':1,'course_id':1}
        self.assertEqual(self.post('/attendance',c,t,**common,lesson_date='2026-02-01',week=1,status='present')['status'],303)
        self.assertEqual(self.post('/attendance',c,t,**common,lesson_date='2026-02-08',week=2,status='absent')['status'],303)
        self.assertEqual(self.post('/progress',c,t,**common,mark2=8)['status'],303)
        self.assertEqual(self.post('/homework',c,t,**common,score=9)['status'],303)
        self.assertEqual(self.post('/final-exam',c,t,**common,score=7)['status'],303)
        with app.connect() as db: self.assertEqual(app.computed_grade(db,1,1),7.0)
        _,student,_=self.login('SV01'); self.assertIn('7.0',self.request('/courses/1',cookie=student)['body']); self.assertIn('7.0',self.request('/students/1',cookie=student)['body']); self.assertIn('7.0',self.request('/',cookie=student)['body'])
    def test_rejected_grade_attempts_are_audited(self):
        _,teacher,token=self.login('GV01')
        cases=[('/grade','grade_modify',{'grade':'bad'}),('/progress','progress_update',{'mark2':'bad'}),('/homework','homework_update',{'score':'bad'}),('/final-exam','final_exam_update',{'score':'bad'})]
        for path,event,values in cases:
            with self.subTest(path=path):
                common={'student_id':1,'course_id':1,**values}
                self.assertEqual(self.post(path,teacher,token,**common)['status'],400)
                self.assertEqual(self.post(path,teacher,'wrong',**common)['status'],403)
                self.assertEqual(self.post(path,teacher,token,student_id='bad',course_id=1,**values)['status'],400)
                self.assertEqual(self.post(path,teacher,token,student_id=999,course_id=1,**values)['status'],404)
                with app.connect() as db:
                    count=db.execute("SELECT COUNT(*) FROM audit WHERE actor=? AND event=? AND result='denied'",('GV01',event)).fetchone()[0]
                    self.assertGreaterEqual(count,4)
    def test_retired_total_endpoint_does_not_modify_data(self):
        _,c,t=self.login('GV01')
        with app.connect() as db:
            before=db.execute('SELECT grade FROM enrollments WHERE student_id=1 AND course_id=1').fetchone()[0]
        self.assertEqual(self.post('/grade',c,t,student_id=1,course_id=1,grade=4)['status'],410)
        with app.connect() as db:
            self.assertEqual(db.execute('SELECT grade FROM enrollments WHERE student_id=1 AND course_id=1').fetchone()[0],before)
            self.assertTrue(db.execute("SELECT 1 FROM audit WHERE event='grade_modify' AND result='denied' AND details='legacy endpoint retired'").fetchone())
    def test_attendance_rejections_are_logged(self):
        _,c,t=self.login('GV01')
        tests=[({'course_id':1,'week':16,'s_1':'present'},400),({'course_id':1,'week':1,'s_1':'bad'},400),({'course_id':1,'week':1},400),({'course_id':1,'week':1,'s_1':'x'*17000},413)]
        for fields,status in tests:
            self.assertEqual(self.post('/attendance/bulk',c,t,**fields)['status'],status)
        self.assertEqual(self.request('/attendance/bulk','POST',[('csrf',t),('course_id',1),('week',1),('s_1','present'),('s_1','absent')],c)['status'],400)
        with app.connect() as db:
            rows=db.execute("SELECT details FROM audit WHERE actor=? AND event=? AND result='denied'",('GV01','attendance_update')).fetchall()
            details={row['details'] for row in rows}
            self.assertTrue({'invalid course or week','invalid attendance input','invalid roster size','request too large','duplicate fields'} <= details)
    def test_late_attendance_score_and_permissions(self):
        with psycopg.connect(os.environ['TEST_OWNER_URL']) as db: db.execute('DELETE FROM attendance WHERE student_id=1 AND course_id=1')
        _,teacher,token=self.login('GV01'); _,other,other_token=self.login('GV02'); _,student,student_token=self.login('SV01')
        self.assertEqual(self.post('/attendance/bulk',teacher,token,course_id=1,week=1,s_1='late')['status'],303)
        self.assertEqual(self.post('/attendance/bulk',other,other_token,course_id=1,week=1,s_1='present')['status'],403)
        self.assertEqual(self.post('/attendance/bulk',student,student_token,course_id=1,week=1,s_1='present')['status'],403)
        self.assertEqual(self.post('/attendance',teacher,token,student_id=1,course_id=1,lesson_date='2026-09-14',week=2,status='present')['status'],303)
        for path,field in [('/progress','mark2'),('/homework','score'),('/final-exam','score')]:
            self.assertEqual(self.post(path,teacher,token,student_id=1,course_id=1,**{field:10})['status'],303)
        with app.connect() as db: self.assertEqual(app.computed_grade(db,1,1),9.5)
        self.assertIn('Đi trễ',self.request('/courses/1',cookie=student)['body'])
        self.assertIn('Đã lưu: Đi trễ',self.request('/courses/1',cookie=teacher)['body'])
    def test_database_least_privilege(self):
        for statement in ('UPDATE audit SET result=\'changed\'', 'DELETE FROM audit', 'TRUNCATE audit', 'DROP TABLE audit'):
            with self.assertRaises(psycopg.Error):
                with app.connect() as db: db.execute(statement)
    def test_bulk_attendance_permissions_and_atomicity(self):
        _,teacher,token=self.login('GV01'); _,other,other_token=self.login('GV02'); _,student,student_token=self.login('SV01')
        url='/attendance/bulk'
        self.assertEqual(self.post(url,teacher,token,course_id=1,week=1,s_1='present',s_2='absent')['status'],303)
        with app.connect() as db:
            found=db.execute("SELECT student_id,status FROM attendance WHERE course_id=? AND lesson_date=? ORDER BY student_id",(1,'2026-09-07')).fetchall()
            self.assertEqual([(r['student_id'],r['status']) for r in found],[(1,'present'),(2,'absent')])
        self.assertEqual(self.post(url,teacher,token,course_id=1,week=1,s_1='absent',s_999='present')['status'],403)
        self.assertEqual(self.post(url,other,other_token,course_id=1,week=1,s_1='absent')['status'],403)
        self.assertEqual(self.post(url,student,student_token,course_id=1,week=1,s_1='absent')['status'],403)
        self.assertEqual(self.post(url,teacher,'invalid',course_id=1,week=1,s_1='absent')['status'],403)
        self.assertEqual(self.post(url,teacher,token,course_id=1,week=16,s_1='absent')['status'],400)
        with app.connect() as db:
            self.assertEqual(db.execute("SELECT status FROM attendance WHERE student_id=? AND course_id=? AND lesson_date=?",(1,1,'2026-09-07')).fetchone()['status'],'present')
            self.assertIsNone(db.execute("SELECT 1 FROM attendance WHERE student_id=? AND course_id=? AND lesson_date=?",(3,1,'2026-09-07')).fetchone())
    def test_01_correct_login(self): self.assertEqual(self.login()[0]['status'],303)
    def test_02_wrong_password_generic(self):
        a=self.login('SV01','wrong')[0]; b=self.login('unknown','wrong')[0]
        self.assertEqual(a['status'],401); self.assertEqual(a['body'],b['body'])
    def test_03_disabled_login(self):
        with app.connect() as db: db.execute('UPDATE users SET disabled=1 WHERE id=2')
        self.assertEqual(self.login('SV02')[0]['status'],401)
        with app.connect() as db: db.execute('UPDATE users SET disabled=0 WHERE id=2')
    def test_04_logout_revokes(self):
        _,c,t=self.login(); self.assertEqual(self.post('/logout',c,t)['status'],303); self.assertEqual(self.request('/students/1',cookie=c)['status'],303)
    def test_05_hashes(self):
        with app.connect() as db: values=db.execute('SELECT password_hash FROM users').fetchall()
        self.assertTrue(all(x[0].startswith('pbkdf2_sha256$') and 'Example-Password-2026' not in x[0] for x in values)); self.assertEqual(len(set(x[0] for x in values)),len(values))
    def test_06_own_grade(self):
        _,c,_=self.login(); self.assertEqual(self.request('/students/1',cookie=c)['status'],200)
    def test_07_idor(self):
        _,c,_=self.login(); self.assertEqual(self.request('/students/2',cookie=c)['status'],403)
    def test_08_student_grade_denied(self):
        _,c,t=self.login(); self.assertEqual(self.post('/grade',c,t,student_id=1,course_id=1,grade=2)['status'],403)
    def test_09_assigned_roster(self):
        _,c,_=self.login('GV01'); self.assertEqual(self.request('/courses/1',cookie=c)['status'],200)
    def test_10_assigned_grade_and_log(self):
        _,c,t=self.login('GV01'); self.assertEqual(self.post('/progress',c,t,student_id=1,course_id=1,mark2=8.5)['status'],303)
        with app.connect() as db: self.assertTrue(db.execute("SELECT 1 FROM audit WHERE event='progress_update' AND result='success'").fetchone())
    def test_11_unassigned_grade_unchanged(self):
        before=self.grade(); _,c,t=self.login('GV01'); self.assertEqual(self.post('/grade',c,t,student_id=2,course_id=2,grade=1)['status'],403); self.assertEqual(before,self.grade())
    def test_12_registrar_enroll(self):
        with psycopg.connect(os.environ['TEST_OWNER_URL']) as db:
            for table in ('progress_marks','attendance','final_exam','homework_marks'):
                db.execute('DELETE FROM '+table+' WHERE student_id=1 AND course_id=2')
            db.execute('DELETE FROM enrollments WHERE student_id=1 AND course_id=2')
        _,c,t=self.login('GVU01'); self.assertEqual(self.post('/enroll',c,t,student_id=1,course_id=2)['status'],303)
    def test_13_registrar_grade_denied(self):
        _,c,t=self.login('GVU01'); self.assertEqual(self.post('/grade',c,t,student_id=1,course_id=1,grade=2)['status'],403)
    def test_14_auditor_reads_log(self):
        _,c,_=self.login('KT01'); self.assertEqual(self.request('/audit',cookie=c)['status'],200)
    def test_15_auditor_cannot_change_student(self):
        _,c,t=self.login('KT01'); self.assertEqual(self.post('/students/1',c,t,email='a@example.org')['status'],403)
    def test_16_admin_assign_role_logged(self):
        _,c,t=self.login('QT01'); self.assertEqual(self.post('/admin/role',c,t,user_id=7,role='auditor',action='assign')['status'],303)
        with app.connect() as db: self.assertTrue(db.execute("SELECT 1 FROM audit WHERE event='role_assign' AND result='success' AND target='user:7'").fetchone())
    def test_17_admin_no_grades(self):
        _,c,_=self.login('QT01'); self.assertEqual(self.request('/students/1',cookie=c)['status'],403)
    def test_18_sql_injection(self): self.assertEqual(self.login("' OR 1=1 --",'wrong')[0]['status'],401)
    def test_19_xss_output_encoding(self):
        _,c,t=self.login('GVU01'); self.assertEqual(self.post('/students/1',c,t,name='<script>alert(1)</script>')['status'],303)
        body=self.request('/students/1',cookie=c)['body']; self.assertNotIn('<script>alert(1)</script>',body); self.assertIn('&lt;script&gt;',body)
    def test_20_denial_audit(self):
        _,c,t=self.login(); self.post('/grade',c,t,student_id=1,course_id=1,grade=1)
        with app.connect() as db: self.assertTrue(db.execute("SELECT 1 FROM audit WHERE actor='SV01' AND event='grade_modify' AND result='denied'").fetchone())
    def test_21_csrf(self):
        _,c,_=self.login('GV01'); self.assertEqual(self.post('/grade',c,'wrong',student_id=1,course_id=1,grade=1)['status'],403)
    def test_22_audit_append_only(self):
        with app.connect() as db:
            with self.assertRaises(psycopg.Error): db.execute('DELETE FROM audit')
    def test_23_invalid_grade(self):
        _,c,t=self.login('GV01'); self.assertEqual(self.post('/grade',c,t,student_id=1,course_id=1,grade=11)['status'],400)
    def test_24_disabled_session_revoked(self):
        _,bob,_=self.login('SV02'); _,admin,t=self.login('QT01'); self.assertEqual(self.post('/admin/disable',admin,t,user_id=2)['status'],303); self.assertEqual(self.request('/students/2',cookie=bob)['status'],303)
    def test_25_multi_role_grants_scoped_access(self):
        with app.connect() as db: db.execute("INSERT INTO roles VALUES(6,'registrar')")
        _,admin,t=self.login('QT01')
        _,c,csrf=self.login('QT01'); self.assertEqual(self.request('/students/1',cookie=c)['status'],200)
        self.assertEqual(self.post('/grade',c,csrf,student_id=1,course_id=1,grade=1)['status'],403)
    def test_26_explicit_ownership(self):
        _,c,t=self.login('SV01'); self.assertEqual(self.post('/students/2',c,t,email='hacker@example.org')['status'],403)
    def test_27_audit_no_secrets(self):
        with app.connect() as db: text=' '.join(str(tuple(x)) for x in db.execute('SELECT * FROM audit'))
        self.assertNotIn('Example-Password-2026',text); self.assertNotIn('pbkdf2_sha256',text)
if __name__=='__main__': unittest.main(verbosity=2)
