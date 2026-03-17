import urllib.request, json
base='http://127.0.0.1:8888/api/v1'

def post(path, data, token=None):
    data=json.dumps(data).encode()
    req=urllib.request.Request(base+path, data=data, headers={'Content-Type':'application/json'})
    if token:
        req.add_header('Authorization', f'Bearer {token}')
    return json.loads(urllib.request.urlopen(req).read().decode())

def get(path, token=None):
    req=urllib.request.Request(base+path)
    if token:
        req.add_header('Authorization', f'Bearer {token}')
    return json.loads(urllib.request.urlopen(req).read().decode())

for role, email, full_name, pw in [
    ('teacher','teacher-final3@example.com','Teacher Final3','teach123'),
    ('student','student-final3@example.com','Student Final3','stud123')
]:
    try:
        r=post('/auth/register', {'email':email,'password':pw,'role':role,'full_name':full_name})
        print('registered', role, email)
    except Exception as e:
        print('register', role, 'maybe exists', e)

teacher_tok=post('/auth/login', {'email':'teacher-final3@example.com','password':'teach123'})['access_token']
print('teacher token ok')
print('scratch generate', post('/teacher/scratch-cards/generate', {'count':1,'amount':100}, token=teacher_tok))
print('teacher revenue', get('/teacher/revenue', token=teacher_tok))

student_tok=post('/auth/login', {'email':'student-final3@example.com','password':'stud123'})['access_token']
print('student token ok')
print('lessons', get('/lessons', token=student_tok)[:2])
print('wallet', get('/wallet/me', token=student_tok))
