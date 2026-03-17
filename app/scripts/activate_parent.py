import asyncio
import sys
import os

# Add parent directory to path to allow imports from app
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from app.db.session import AsyncSessionFactory
from app.models.user import User
from app.models.lesson import Lesson  # Required to resolve TeacherProfile relationship

async def activate_parent():
    async with AsyncSessionFactory() as db:
        async with db.begin():
            from sqlalchemy import select
            result = await db.execute(select(User).where(User.email == "parent@test.com"))
            user = result.scalar_one_or_none()
            
            if user:
                user.is_verified = True
                print(f"✅ Parent account {user.email} is now activated and verified!")
            else:
                print("❌ Parent account not found. Please run seed_db.py first.")

if __name__ == "__main__":
    asyncio.run(activate_parent())
