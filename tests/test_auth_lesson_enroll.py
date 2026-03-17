from fastapi.testclient import TestClient

from app.main import app
from app.db.session import create_tables


def setup_module(module):
    import asyncio
    asyncio.run(create_tables())


import uuid


def test_register_login_create_lesson_and_enroll():
    client = TestClient(app)
    teacher_email = f"teacher+{uuid.uuid4().hex[:8]}@test.com"
    student_email = f"student+{uuid.uuid4().hex[:8]}@test.com"

    # Register teacher
    r = client.post("/api/v1/auth/register", json={
        "email": teacher_email,
        "password": "secret123",
        "full_name": "أ. محمد",
        "role": "teacher",
    })
    assert r.status_code == 200
    teacher_token = r.json()["access_token"]

    # Create lesson
    r = client.post(
        "/api/v1/lessons",
        json={
            "title": "دروس فيزياء",
            "description": "درس سرعة الحركة",
            "subject": "فيزياء",
            "education_stage": "secondary",
            "grade": "3",
            "lesson_type": "live",
            "price": 100.0,
            "max_students": 20,
            "duration_minutes": 60,
        },
        headers={"Authorization": f"Bearer {teacher_token}", "x-csrf-token": "secure_token_please_change"},
    )
    assert r.status_code == 200
    lesson_id = r.json().get("lesson_id")
    assert lesson_id is not None

    # Register student
    r = client.post("/api/v1/auth/register", json={
        "email": student_email,
        "password": "secret123",
        "full_name": "أ. علي",
        "role": "student",
    })
    assert r.status_code == 200
    student_token = r.json()["access_token"]

    # Top up student wallet to pay for the lesson
    r = client.post(
        "/api/v1/wallet/topup",
        json={"amount": 200.0, "payment_method": "card"},
        headers={"Authorization": f"Bearer {student_token}", "x-csrf-token": "secure_token_please_change"},
    )
    assert r.status_code == 200

    # Enroll student
    r = client.post(
        f"/api/v1/lessons/{lesson_id}/enroll",
        headers={"Authorization": f"Bearer {student_token}", "x-csrf-token": "secure_token_please_change"},
    )
    assert r.status_code == 200
    assert "remaining_balance" in r.json()
