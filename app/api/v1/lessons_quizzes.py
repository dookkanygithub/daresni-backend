from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from datetime import datetime, timezone

from app.db.session import get_db_session
from app.api.v1.auth_teachers import get_current_user
from app.models.user import User, UserRole, TeacherProfile, StudentProfile
from app.models.lesson import (
    Lesson,
    LessonStatus,
    Enrollment,
    Quiz,
    QuizQuestion,
    QuizResult,
    Attendance,
    Bundle,
    BundleLesson,
    SubscriptionPlan,
    UserSubscription,
    Center,
    ClassGroup,
    SuccessStory,
    LiveSession,
)
from app.models.payment import Payment, PaymentMethod, PaymentStatus, TransactionType
from app.schemas.schemas import (
    LessonCreate,
    LessonOut,
    QuizCreate,
    QuizSubmit,
    BundleCreate,
    SubscriptionPurchase,
    ParentReportRequest,
    CreateCenter,
    CreateClassGroup,
    CreateSuccessStory,
    StartLiveSession,
    EndLiveSession,
)
from app.services.ai_service import ai_service
from app.services.lesson_service import lesson_service
from app.services.notification_service import notification_service

router = APIRouter()


# ═══════════════════════════════ LESSONS ═══════════════════════════════

@router.post("/lessons", tags=["Lessons"])
async def create_lesson(
    data: LessonCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a new lesson (teacher only)."""
    if current_user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="فقط المدرسين يمكنهم إنشاء حصص")

    result = await db.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == current_user.id)
    )
    teacher = result.scalar_one_or_none()
    if not teacher:
        raise HTTPException(status_code=404, detail="الملف الشخصي غير موجود")

    lesson = Lesson(
        teacher_id=teacher.id,
        title=data.title,
        description=data.description,
        subject=data.subject,
        education_stage=data.education_stage,
        grade=data.grade,
        lesson_type=data.lesson_type,
        price=data.price,
        max_students=data.max_students,
        scheduled_at=data.scheduled_at,
        duration_minutes=data.duration_minutes,
    )
    db.add(lesson)
    await db.commit()
    await db.refresh(lesson)

    # Update teacher stats
    teacher.total_lessons += 1
    await db.commit()

    return {"message": "تم إنشاء الحصة بنجاح", "lesson_id": lesson.id}


@router.get("/lessons", tags=["Lessons"])
async def list_lessons(
    subject: str = None,
    education_stage: str = None,
    teacher_id: int = None,
    status: str = None,
    page: int = 1,
    per_page: int = 20,
    db: AsyncSession = Depends(get_db_session),
):
    """List available lessons with filters."""
    query = select(Lesson).options(selectinload(Lesson.teacher).selectinload(TeacherProfile.user))

    if subject:
        query = query.where(Lesson.subject == subject)
    if education_stage:
        query = query.where(Lesson.education_stage == education_stage)
    if teacher_id:
        query = query.where(Lesson.teacher_id == teacher_id)
    if status:
        query = query.where(Lesson.status == status)

    query = query.order_by(Lesson.scheduled_at.desc()).offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(query)
    lessons = result.scalars().all()

    return [
        {
            "id": l.id,
            "title": l.title,
            "subject": l.subject,
            "education_stage": l.education_stage,
            "lesson_type": l.lesson_type,
            "status": l.status,
            "price": l.price,
            "max_students": l.max_students,
            "scheduled_at": str(l.scheduled_at) if l.scheduled_at else None,
            "duration_minutes": l.duration_minutes,
            "teacher_name": l.teacher.user.full_name if l.teacher and l.teacher.user else "Unknown",
        }
        for l in lessons
    ]


@router.post("/lessons/{lesson_id}/enroll", tags=["Lessons"])
async def enroll_in_lesson(
    lesson_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Enroll a student in a lesson."""
    if current_user.role != UserRole.STUDENT:
        raise HTTPException(status_code=403, detail="فقط الطلاب يمكنهم التسجيل في الحصص")

    # Get lesson
    lesson_result = await db.execute(select(Lesson).where(Lesson.id == lesson_id))
    lesson = lesson_result.scalar_one_or_none()
    if not lesson:
        raise HTTPException(status_code=404, detail="الحصة غير موجودة")

    # Get student profile
    student_result = await db.execute(
        select(StudentProfile).where(StudentProfile.user_id == current_user.id)
    )
    student = student_result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="الملف الشخصي غير موجود")

    # Check if already enrolled
    existing = await db.execute(
        select(Enrollment).where(
            Enrollment.student_id == student.id,
            Enrollment.lesson_id == lesson_id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="أنت مسجل بالفعل في هذه الحصة")

    # Check wallet balance
    if lesson.price > 0 and student.wallet_balance < lesson.price:
        raise HTTPException(status_code=402, detail="رصيد المحفظة غير كافي. يرجى شحن المحفظة أولاً")

    # Deduct from wallet
    if lesson.price > 0:
        student.wallet_balance -= lesson.price

        # Create lesson payment record for teacher revenue tracking
        lesson_payment = Payment(
            user_id=current_user.id,
            lesson_id=lesson.id,
            amount=lesson.price,
            payment_method=PaymentMethod.WALLET.value,
            status=PaymentStatus.COMPLETED,
            transaction_type=TransactionType.LESSON_PAYMENT,
        )
        db.add(lesson_payment)

    enrollment = Enrollment(student_id=student.id, lesson_id=lesson_id)
    db.add(enrollment)
    student.total_lessons_attended += 1
    student.xp_points += 10  # Gamification: XP for enrolling

    await db.commit()
    return {"message": "تم التسجيل في الحصة بنجاح", "remaining_balance": student.wallet_balance}


@router.post("/lessons/{lesson_id}/attendance", tags=["Attendance"])
async def mark_attendance(
    lesson_id: int,
    joined_seconds: int = 0,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    if current_user.role != UserRole.STUDENT:
        raise HTTPException(status_code=403, detail="فقط الطلاب")

    result = await db.execute(select(Lesson).where(Lesson.id == lesson_id))
    lesson = result.scalar_one_or_none()
    if not lesson:
        raise HTTPException(status_code=404, detail="الحصة غير موجودة")

    attendance = Attendance(
        lesson_id=lesson_id,
        student_id=current_user.id,
        joined_at=datetime.now(timezone.utc),
        left_at=datetime.now(timezone.utc),
        duration_seconds=joined_seconds,
    )
    db.add(attendance)
    await db.commit()

    return {"message": "تم تسجيل الحضور", "lesson_id": lesson_id}


@router.get("/lessons/{lesson_id}/access", tags=["Lessons"])
async def access_lesson(
    lesson_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """DRM Bridge: Check if student can watch the lesson (without incrementing watch count)."""
    if current_user.role != UserRole.STUDENT:
        raise HTTPException(status_code=403, detail="فقط الطلاب يمكنهم مشاهدة الحصص")

    # Get student profile
    student_result = await db.execute(
        select(StudentProfile).where(StudentProfile.user_id == current_user.id)
    )
    student = student_result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="ملف الطالب غير موجود")

    result = await lesson_service.grant_lesson_access(db, lesson_id, student.id)
    return result


@router.post("/lessons/{lesson_id}/start-watch", tags=["Lessons"])
async def start_lesson_watch(
    lesson_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Trigger the watch count decrement when student explicitly presses Play."""
    if current_user.role != UserRole.STUDENT:
        raise HTTPException(status_code=403, detail="فقط الطلاب يمكنهم التفاعل مع الحصص")

    # Get student profile
    student_result = await db.execute(
        select(StudentProfile).where(StudentProfile.user_id == current_user.id)
    )
    student = student_result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="ملف الطالب غير موجود")

    result = await lesson_service.start_lesson_watch(db, lesson_id, student.id)
    return result

# ═══════════════════════════════ BUNDLES ═══════════════════════════════

@router.post("/bundles", tags=["Lessons", "Bundles"])
async def create_bundle(
    data: BundleCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a bundled lessons package (Teacher only)."""
    if current_user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="فقط المدرسين يمكنهم إنشاء باقات")

    teacher_result = await db.execute(select(TeacherProfile).where(TeacherProfile.user_id == current_user.id))
    teacher = teacher_result.scalar_one_or_none()

    bundle = Bundle(
        teacher_id=teacher.id,
        title=data.title,
        description=data.description,
        price=data.price,
    )
    db.add(bundle)
    await db.flush()

    # Link lessons
    for item in data.lesson_ids:
        db.add(BundleLesson(bundle_id=bundle.id, lesson_id=item))

    await db.commit()
    return {"message": "تم إنشاء الباقة بنجاح", "bundle_id": bundle.id}


@router.post("/bundles/{bundle_id}/purchase", tags=["Lessons", "Bundles"])
async def purchase_bundle(
    bundle_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Purchase a bundle (Student only)."""
    if current_user.role != UserRole.STUDENT:
        raise HTTPException(status_code=403, detail="فقط الطلاب يمكنهم شراء الباقات")

    # Get student
    student_result = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    student = student_result.scalar_one_or_none()

    # Get Bundle and its Lessons
    bundle_result = await db.execute(select(Bundle).options(selectinload(Bundle.lessons)).where(Bundle.id == bundle_id))
    bundle = bundle_result.scalar_one_or_none()
    
    if not bundle or not bundle.is_active:
        raise HTTPException(status_code=404, detail="الباقة غير موجودة أو غير مفعلة")

    # Check balance
    if student.wallet_balance < bundle.price:
        raise HTTPException(status_code=402, detail="رصيد المحفظة غير كافي. يرجى شحن المحفظة أولاً")

    student.wallet_balance -= bundle.price

    # Enroll in all lessons inside bundle securely ignoring already enrolled
    enrolled_count = 0
    for lesson in bundle.lessons:
        existing = await db.execute(select(Enrollment).where(Enrollment.student_id == student.id, Enrollment.lesson_id == lesson.id))
        if not existing.scalar_one_or_none():
            db.add(Enrollment(student_id=student.id, lesson_id=lesson.id))
            enrolled_count += 1

    student.xp_points += (20 * enrolled_count)  # Gamification

    await db.commit()
    
    await notification_service.notify_bundle_purchase(current_user.email, "0123456789 (Parent)", bundle.title)
    
    return {"message": f"تم شراء الباقة بنجاح وتسجيلك في {enrolled_count} حصص", "remaining_balance": student.wallet_balance}


# ═══════════════════════════════ QUIZZES ═══════════════════════════════

@router.post("/quizzes", tags=["Quizzes"])
async def create_quiz(
    data: QuizCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Create a quiz or homework (teacher only)."""
    if current_user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="فقط المدرسين يمكنهم إنشاء اختبارات")

    teacher_result = await db.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == current_user.id)
    )
    teacher = teacher_result.scalar_one_or_none()

    # Calculate total marks
    total_marks = sum(q.marks for q in data.questions) if data.questions else 100.0

    quiz = Quiz(
        lesson_id=data.lesson_id,
        teacher_id=teacher.id,
        title=data.title,
        description=data.description,
        is_homework=data.is_homework,
        deadline=data.deadline,
        total_marks=total_marks,
    )
    db.add(quiz)
    await db.flush()

    # Add questions
    for i, q in enumerate(data.questions):
        question = QuizQuestion(
            quiz_id=quiz.id,
            question_text=q.question_text,
            question_type=q.question_type,
            options=q.options,
            correct_answer=q.correct_answer,
            marks=q.marks,
            explanation=q.explanation,
            order=i,
        )
        db.add(question)

    await db.commit()
    return {"message": "تم إنشاء الاختبار بنجاح", "quiz_id": quiz.id, "total_questions": len(data.questions)}


@router.post("/quizzes/{quiz_id}/submit", tags=["Quizzes"])
async def submit_quiz(
    quiz_id: int,
    data: QuizSubmit,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Submit quiz answers and get results."""
    # Get quiz with questions
    quiz_result = await db.execute(
        select(Quiz).options(selectinload(Quiz.questions)).where(Quiz.id == quiz_id)
    )
    quiz = quiz_result.scalar_one_or_none()
    if not quiz:
        raise HTTPException(status_code=404, detail="الاختبار غير موجود")

    # Get student profile
    student_result = await db.execute(
        select(StudentProfile).where(StudentProfile.user_id == current_user.id)
    )
    student = student_result.scalar_one_or_none()

    # Grade the quiz
    score = 0.0
    details = []
    for question in quiz.questions:
        student_answer = data.answers.get(str(question.id), "")
        is_correct = student_answer.strip().lower() == question.correct_answer.strip().lower()
        if is_correct:
            score += question.marks
        details.append({
            "question_id": question.id,
            "correct": is_correct,
            "your_answer": student_answer,
            "correct_answer": question.correct_answer,
            "explanation": question.explanation,
        })

    # Save result
    import json
    result = QuizResult(
        quiz_id=quiz_id,
        student_id=student.id,
        score=score,
        total_marks=quiz.total_marks,
        answers=json.dumps(data.answers),
    )
    db.add(result)

    # Gamification: XP for quiz completion
    student.xp_points += 20
    percentage = (score / quiz.total_marks * 100) if quiz.total_marks > 0 else 0
    if percentage >= 80:
        student.xp_points += 30  # Bonus XP for high score

    await db.commit()

    await db.commit()

    return {
        "score": score,
        "total_marks": quiz.total_marks,
        "percentage": round(percentage, 1),
        "details": details,
        "xp_earned": 20 + (30 if percentage >= 80 else 0),
    }


# ═══════════════════════════════ SUBSCRIPTIONS + PARENTS + CENTERS + LIVE ═══════════════════════════════

@router.get("/subscriptions/plans", tags=["Payments", "Subscriptions"])
async def list_subscription_plans(db: AsyncSession = Depends(get_db_session)):
    result = await db.execute(select(SubscriptionPlan).order_by(SubscriptionPlan.price))
    plans = result.scalars().all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "description": p.description,
            "price": p.price,
            "period_days": p.period_days,
        }
        for p in plans
    ]


@router.post("/subscriptions/purchase", tags=["Payments", "Subscriptions"])
async def purchase_subscription(
    data: SubscriptionPurchase,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    if current_user.role not in (UserRole.STUDENT, UserRole.TEACHER, UserRole.PARENT):
        raise HTTPException(status_code=403, detail="غير مصرح لك")

    plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == data.plan_id))).scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail="الخطة غير موجودة")

    from datetime import timedelta
    start = datetime.now(timezone.utc)
    expires = start + timedelta(days=plan.period_days)

    sub = UserSubscription(
        user_id=current_user.id,
        plan_id=plan.id,
        started_at=start,
        expires_at=expires,
        auto_renew=False,
    )
    db.add(sub)

    payment = Payment(
        user_id=current_user.id,
        amount=plan.price,
        payment_method=data.payment_method,
        status=PaymentStatus.COMPLETED,
        transaction_type=TransactionType.SUBSCRIPTION,
    )
    db.add(payment)
    await db.commit()

    return {
        "message": f"اشتراك {plan.name} مفعل حتى {expires.date()}",
        "subscription_id": sub.id,
    }


@router.post("/parent/report", tags=["Reports", "Parents"])
async def parent_report(
    data: ParentReportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    if current_user.role != UserRole.PARENT:
        raise HTTPException(status_code=403, detail="فقط ولي الأمر")

    child = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == data.child_id))).scalar_one_or_none()
    if not child or child.parent_id != current_user.id:
        raise HTTPException(status_code=404, detail="الطالب غير مرتبط بك")

    attendance_rows = await db.execute(select(Attendance).where(Attendance.student_id == data.child_id).order_by(Attendance.joined_at.desc()).limit(20))
    attendances = attendance_rows.scalars().all()

    quiz_rows = await db.execute(select(QuizResult).where(QuizResult.student_id == child.id).order_by(QuizResult.submitted_at.desc()).limit(10))
    quiz_results = quiz_rows.scalars().all()

    return {
        "student_id": child.id,
        "student_name": child.user.full_name if child.user else "",
        "attendance": [
            {
                "lesson_id": a.lesson_id,
                "joined_at": str(a.joined_at),
                "duration_seconds": a.duration_seconds,
            }
            for a in attendances
        ],
        "quiz_results": [
            {
                "quiz_id": q.quiz_id,
                "score": q.score,
                "total": q.total_marks,
                "submitted_at": str(q.submitted_at),
            }
            for q in quiz_results
        ],
        "tips": [
            "نصائح: راجع الدرس المجدد بعد كل حصة.",
            "نصائح: حل اختبار قصير يومي لتحسين الفهم.",
        ],
    }


@router.post("/centers", tags=["Centers"])
async def create_center(
    data: CreateCenter,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    if current_user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="فقط المدرسين يمكنهم إنشاء سنتر")

    teacher_result = await db.execute(select(TeacherProfile).where(TeacherProfile.user_id == current_user.id))
    teacher = teacher_result.scalar_one_or_none()
    if not teacher:
        raise HTTPException(status_code=404, detail="الملف الشخصي غير موجود")

    center = Center(
        teacher_id=teacher.id,
        name=data.name,
        governorate=data.governorate,
        address=data.address,
        description=data.description,
    )
    db.add(center)
    await db.commit()
    return {"message": "تم إنشاء السنتر بنجاح", "center_id": center.id}


@router.post("/class-groups", tags=["Centers"])
async def create_class_group(
    data: CreateClassGroup,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    if current_user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="فقط المدرسين يمكنهم إنشاء مجموعة")

    center = (await db.execute(select(Center).where(Center.id == data.center_id))).scalar_one_or_none()
    if not center:
        raise HTTPException(status_code=404, detail="السنتر غير موجود")

    group = ClassGroup(
        center_id=center.id,
        name=data.name,
        grade=data.grade,
        subject=data.subject,
    )
    db.add(group)
    await db.commit()

    return {"message": "تم إنشاء مجموعة دراسية بنجاح", "group_id": group.id}


@router.post("/success-stories", tags=["SocialProof"])
async def create_success_story(
    data: CreateSuccessStory,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    if current_user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="فقط المدرسين يمكنهم إضافة قصة نجاح")

    teacher = (await db.execute(select(TeacherProfile).where(TeacherProfile.user_id == current_user.id))).scalar_one_or_none()
    story = SuccessStory(
        teacher_id=teacher.id if teacher else None,
        student_name=data.student_name,
        story=data.story,
        rating=data.rating,
    )
    db.add(story)
    await db.commit()

    return {"message": "تم حفظ قصة النجاح"}


@router.get("/success-stories", tags=["SocialProof"])
async def list_success_stories(db: AsyncSession = Depends(get_db_session)):
    rows = await db.execute(select(SuccessStory).order_by(SuccessStory.created_at.desc()).limit(20))
    stories = rows.scalars().all()
    return [
        {
            "id": s.id,
            "student_name": s.student_name,
            "story": s.story,
            "rating": s.rating,
            "created_at": str(s.created_at),
        }
        for s in stories
    ]


@router.post("/live-sessions/start", tags=["Live"])
async def start_live_session(
    data: StartLiveSession,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    lesson = (await db.execute(select(Lesson).where(Lesson.id == data.lesson_id))).scalar_one_or_none()
    if not lesson:
        raise HTTPException(status_code=404, detail="الحصة غير موجودة")

    session = LiveSession(
        lesson_id=lesson.id,
        host_url=data.host_url,
        start_time=datetime.now(timezone.utc),
        is_recorded=True,
    )
    db.add(session)
    lesson.status = LessonStatus.LIVE
    await db.commit()

    return {"message": "تم بدء البث المباشر", "session_id": session.id}


@router.post("/live-sessions/end", tags=["Live"])
async def end_live_session(
    data: EndLiveSession,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    session = (await db.execute(select(LiveSession).where(LiveSession.id == data.session_id))).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="جلسة لايف غير موجودة")

    session.end_time = datetime.now(timezone.utc)
    session.recording_url = data.recording_url
    await db.commit()

    return {"message": "تم إنهاء البث وتسجيل الفيديو", "recording_url": session.recording_url}


# ═══════════════════════════════ AI ═══════════════════════════════

@router.post("/ai/generate-questions", tags=["AI"])
async def generate_questions(
    subject: str,
    topic: str,
    difficulty: str = "medium",
    count: int = 5,
    current_user: User = Depends(get_current_user),
):
    """AI-powered question generation for teachers."""
    if current_user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="فقط المدرسين يمكنهم استخدام هذه الميزة")

    questions = await ai_service.generate_questions(subject, topic, difficulty, count)
    return {"questions": questions, "count": len(questions)}


@router.post("/ai/summarize", tags=["AI"])
async def summarize_lesson(
    content: str,
    language: str = "ar",
    current_user: User = Depends(get_current_user),
):
    """AI-powered lesson content summarizer."""
    summary = await ai_service.summarize_lesson(content, language)
    return {"summary": summary}
