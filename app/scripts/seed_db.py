import asyncio
import sys
import os
from datetime import datetime, timedelta, timezone

# Add parent directory to path to allow imports from app
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from app.db.session import AsyncSessionFactory, engine, Base
from app.models.user import User, UserRole, TeacherProfile, StudentProfile, ParentProfile
from app.models.lesson import Lesson, LessonType, LessonStatus, Bundle, BundleLesson
from app.models.payment import ScratchCard
from app.core.security import get_password_hash

async def seed_data():
    async with AsyncSessionFactory() as db:
        async with db.begin():
            # 1. Create Teacher
            teacher_user = User(
                email="teacher@test.com",
                full_name="د. أحمد المدرس",
                hashed_password=get_password_hash("password123"),
                role=UserRole.TEACHER,
                phone="01111111111"
            )
            db.add(teacher_user)
            await db.flush()
            
            teacher_profile = TeacherProfile(
                user_id=teacher_user.id,
                bio="خبير في اللغة العربية والتربية الإسلامية.",
                subjects="Arabic",
                education_stages="secondary",
                hourly_rate=150.0,
                is_verified=True
            )
            db.add(teacher_profile)
            
            # 2. Create Student
            student_user = User(
                email="student@test.com",
                full_name="ياسين الطالب",
                hashed_password=get_password_hash("password123"),
                role=UserRole.STUDENT,
                phone="01222222222"
            )
            db.add(student_user)
            await db.flush()
            
            student_profile = StudentProfile(
                user_id=student_user.id,
                education_stage="secondary",
                grade="3rd",
                wallet_balance=0.0
            )
            db.add(student_profile)
            
            # 3. Create Parent
            parent_user = User(
                email="parent@test.com",
                full_name="ولي الأمر",
                hashed_password=get_password_hash("password123"),
                role=UserRole.PARENT,
                phone="01100000000"
            )
            db.add(parent_user)
            await db.flush()
            
            parent_profile = ParentProfile(user_id=parent_user.id)
            db.add(parent_profile)
            
            # 4. Create Lessons
            lesson1 = Lesson(
                teacher_id=1, # Will be set by flush/commit but safer with reference
                title="نحو الصنف الأول - الوحدة 1",
                description="شرح القواعد النحوية الأساسية.",
                subject="Arabic",
                education_stage="secondary",
                grade="3rd",
                lesson_type=LessonType.RECORDED,
                status=LessonStatus.COMPLETED,
                price=50.0,
                max_watch_count=3,
                is_drm_protected=True
            )
            lesson2 = Lesson(
                teacher_id=1,
                title="نحو الصنف الأول - الوحدة 2",
                description="تكملة شرح القواعد النحوية.",
                subject="Arabic",
                education_stage="secondary",
                grade="3rd",
                lesson_type=LessonType.RECORDED,
                status=LessonStatus.COMPLETED,
                price=50.0,
                max_watch_count=3,
                is_drm_protected=True
            )
            db.add_all([lesson1, lesson2])
            await db.flush()
            
            # 5. Create Bundle
            bundle = Bundle(
                teacher_id=1,
                title="باقة اللغة العربية الشاملة",
                description="باقة تحتوي على حصتين بسعر مخفض.",
                price=80.0, # Savings of 20
                is_active=True
            )
            db.add(bundle)
            await db.flush()
            
            db.add(BundleLesson(bundle_id=bundle.id, lesson_id=lesson1.id))
            db.add(BundleLesson(bundle_id=bundle.id, lesson_id=lesson2.id))
            
            # 6. Create Scratch Card
            card = ScratchCard(
                code="SEED-1234-5678",
                value=200.0,
                bonus_value=20.0,
                batch_id="TEST-SEED-BATCH",
                expires_at=datetime.now(timezone.utc) + timedelta(days=30)
            )
            db.add(card)
            
        print("✅ Database successfully seeded with test data!")

if __name__ == "__main__":
    asyncio.run(seed_data())
