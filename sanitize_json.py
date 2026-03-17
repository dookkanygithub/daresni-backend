import sqlite3

conn = sqlite3.connect('daresni.db')
c = conn.cursor()
cols = [
    ('teacher_profiles', 'subjects'),
    ('teacher_profiles', 'education_stages'),
    ('student_profiles', 'subjects'),
    ('student_profiles', 'education_stages'),
    ('lessons', 'options'),
    ('quiz_questions', 'options'),
    ('quiz_results', 'answers'),
]

for t, cname in cols:
    try:
        c.execute(f"UPDATE {t} SET {cname}='[]' WHERE {cname}='' OR {cname} IS NULL")
    except Exception:
        pass

conn.commit()
conn.close()
print('sanitized')
