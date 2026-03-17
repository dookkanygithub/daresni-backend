import sqlite3
import json

conn = sqlite3.connect('daresni.db')
c = conn.cursor()

json_cols = {
    'teacher_profiles': ['subjects', 'education_stages'],
    'student_profiles': ['subjects', 'education_stages'],
    'parent_profiles': ['subjects', 'education_stages'],
    'assistant_profiles': ['subjects', 'education_stages'],
    'lessons': ['options'],
    'quiz_questions': ['options'],
    'quiz_results': ['answers'],
}

for table, cols in json_cols.items():
    for col in cols:
        # Check table has column
        try:
            c.execute(f"PRAGMA table_info({table});")
            cols_info = [r[1] for r in c.fetchall()]
            if col not in cols_info:
                continue
        except Exception:
            continue

        c.execute(f"SELECT id, {col} FROM {table}")
        rows = c.fetchall()
        for rid, value in rows:
            if value is None or (isinstance(value, str) and value.strip() == ""):
                c.execute(f"UPDATE {table} SET {col} = ? WHERE id = ?", (json.dumps([]), rid))
                continue
            if isinstance(value, bytes):
                try:
                    value = value.decode('utf-8')
                except Exception:
                    value = ''
            if isinstance(value, str):
                try:
                    parsed = json.loads(value)
                    # if parsed is scalar convert to array
                    if isinstance(parsed, (str, int, float, bool)):
                        c.execute(f"UPDATE {table} SET {col} = ? WHERE id = ?", (json.dumps([parsed]), rid))
                except Exception:
                    # invalid JSON, set to []
                    c.execute(f"UPDATE {table} SET {col} = ? WHERE id = ?", (json.dumps([]), rid))

conn.commit()
conn.close()
print('done')
