from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from fastapi import HTTPException

from app.models.lesson import Lesson, Enrollment

class LessonService:
    @staticmethod
    async def grant_lesson_access(db: AsyncSession, lesson_id: int, student_id: int) -> dict:
        """
        DRM Bridge Check: Validate student access to lesson content and handle max watch count.
        """
        result = await db.execute(select(Lesson).where(Lesson.id == lesson_id))
        lesson = result.scalar_one_or_none()
        
        if not lesson:
            raise HTTPException(status_code=404, detail="الحصة غير موجودة")

        # Check Enrollment with joinedload on student to ensure we query efficiently if needed (not strictly needed here but following constraints)
        enrollment_result = await db.execute(
            select(Enrollment)
            .options(joinedload(Enrollment.student))
            .where(Enrollment.lesson_id == lesson_id, Enrollment.student_id == student_id)
        )
        enrollment = enrollment_result.scalar_one_or_none()

        if not enrollment:
            raise HTTPException(status_code=403, detail="غير مصرح لك بمشاهدة هذه الحصة. يرجى الاشتراك أولاً.")

        # DRM Check
        if lesson.is_drm_protected:
            if enrollment.watch_count >= lesson.max_watch_count:
                raise HTTPException(status_code=403, detail="لقد استنفدت عدد مرات المشاهدة المتاحة لهذه الحصة.")

        return {
            "success": True,
            "message": "Access Granted",
            "video_url": lesson.recording_url or "https://player.vimeo.com/video/mock_video_id", # Mock secure streaming string
            "remaining_watches": max(0, lesson.max_watch_count - enrollment.watch_count) if lesson.is_drm_protected else "Unlimited",
            "total_watched": enrollment.watch_count
        }

    @staticmethod
    async def start_lesson_watch(db: AsyncSession, lesson_id: int, student_id: int) -> dict:
        """
        Actually trigger the watch action and decrement available views.
        Called when video explicitly plays.
        """
        result = await db.execute(select(Lesson).where(Lesson.id == lesson_id))
        lesson = result.scalar_one_or_none()
        
        if not lesson:
            raise HTTPException(status_code=404, detail="الحصة غير موجودة")

        enrollment_result = await db.execute(select(Enrollment).where(Enrollment.lesson_id == lesson_id, Enrollment.student_id == student_id))
        enrollment = enrollment_result.scalar_one_or_none()

        if not enrollment:
            raise HTTPException(status_code=403, detail="تسجيل الدخول غير معروف")

        if lesson.is_drm_protected:
            if enrollment.watch_count >= lesson.max_watch_count:
                raise HTTPException(status_code=403, detail="لقد استنفدت عدد مرات المشاهدة المتاحة لهذه الحصة.")
            
            enrollment.watch_count += 1
            await db.commit()
            
        return {
            "success": True,
            "message": "Watch count updated dynamically",
            "remaining_watches": max(0, lesson.max_watch_count - enrollment.watch_count) if lesson.is_drm_protected else "Unlimited"
        }

lesson_service = LessonService()
