import urllib.request, json, sys
base='http://127.0.0.1:8888/api/v1'

def req(method, path, data=None, token=None):
    url=base+path
    headers={'Content-Type':'application/json'}
    b=None
    if data is not None:
        b=json.dumps(data).encode()
    r=urllib.request.Request(url, data=b, headers=headers, method=method)
    if token:
        r.add_header('Authorization', f'Bearer {token}')
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            body=resp.read().decode()
            if body:
                return json.loads(body)
            return {}
    except urllib.error.HTTPError as e:
        print('ERR', method, path, e.code, e.read().decode(), file=sys.stderr)
        raise

# Register / login
for role, email, pw, name in [('teacher','teacher-final4@example.com','teach123','Teacher Final4'), ('student','student-final4@example.com','stud123','Student Final4')]:
    try:
        print('Register', role)
        req('POST','/auth/register', {'email':email,'password':pw,'full_name':name,'role':role})
    except Exception:
        pass

teacher_tok=req('POST','/auth/login', {'email':'teacher-final4@example.com','password':'teach123'})['access_token']
student_tok=req('POST','/auth/login', {'email':'student-final4@example.com','password':'stud123'})['access_token']
print('teacher token', teacher_tok[:8], 'student token', student_tok[:8])

# Create lesson
lesson_data={'title':'رياضيات للدراسات','description':'درس تجربى','subject':'math','education_stage':'sec','grade':'12','lesson_type':'live','price':50.0,'max_students':20,'duration_minutes':60}
create_lesson=req('POST','/lessons', lesson_data, token=teacher_tok)
print('created lesson', create_lesson)
lesson_id=create_lesson.get('lesson_id')

# make scratch cards
cards=req('POST','/teacher/scratch-cards/generate', {'count':2,'value':100,'bonus_value':0}, token=teacher_tok)
print('scratch cards', cards)
code=cards.get('sample_codes', [None])[0]
print('use code', code)

# Student redeem code
redeem=req('POST','/wallet/redeem-card', {'code':code}, token=student_tok)
print('redeem', redeem)

# List lessons
ls=req('GET','/lessons', token=student_tok)
print('lessons', ls)

# Enroll
en=req('POST', f'/lessons/{lesson_id}/enroll', None, token=student_tok)
print('enroll', en)

# Balances and revenue
bal=req('GET','/wallet/balance', token=student_tok)
rev=req('GET','/teacher/revenue', token=teacher_tok)
print('balance', bal)
print('revenue', rev)
