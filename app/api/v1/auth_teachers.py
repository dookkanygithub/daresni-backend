from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload, joinedload

import json
from pydantic import BaseModel

from app.db.session import get_db_session
from app.core.security import verify_password, get_password_hash, create_access_token, decode_access_token, oauth2_scheme
from app.models.user import User, UserRole, TeacherProfile, StudentProfile, ParentProfile, AssistantProfile
from app.schemas.schemas import (
    UserRegister, UserLogin, TokenResponse, UserOut,
    TeacherProfileCreate, TeacherProfileOut, TeacherSearchParams,
    AssistantCreate,
)

class ParentLinkStudent(BaseModel):
    student_email: str

router = APIRouter()


# ── Helper: Get current user ──
async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db_session),
) -> User:
    payload = decode_access_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token")
    result = await db.execute(select(User).where(User.id == int(user_id)))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def check_assistant_permission(required_permission: str):
    async def permission_checker(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db_session),
    ):
        if current_user.role == UserRole.TEACHER or current_user.role == UserRole.ADMIN:
            return current_user

        if current_user.role != UserRole.ASSISTANT:
            raise HTTPException(status_code=403, detail="لا تملك صلاحية الوصول")

        profile_result = await db.execute(select(AssistantProfile).where(AssistantProfile.user_id == current_user.id))
        assistant = profile_result.scalar_one_or_none()

        if not assistant:
            raise HTTPException(status_code=403, detail="الحساب غير مرتبط كمساعد")

        has_permission = getattr(assistant, required_permission, False)
        if not has_permission:
            raise HTTPException(status_code=403, detail="ليس لديك الصلاحية الكافية لإتمام هذه العملية")

        return current_user

    return permission_checker


# ═══════════════════════════════ AUTH ═══════════════════════════════

@router.post("/auth/register", response_model=TokenResponse, tags=["Auth"])
async def register(data: UserRegister, db: AsyncSession = Depends(get_db_session)):
    """Register a new user (student, teacher, or parent)."""
    # Check existing email
    existing_email = await db.execute(select(User).where(User.email == data.email))
    if existing_email.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="البريد الإلكتروني مسجل بالفعل")

    # Check existing phone
    if data.phone:
        existing_phone = await db.execute(select(User).where(User.phone == data.phone))
        if existing_phone.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="رقم الهاتف مسجل بالفعل")

    user = User(
        email=data.email,
        phone=data.phone,
        hashed_password=get_password_hash(data.password),
        full_name=data.full_name,
        role=UserRole(data.role),
    )
    db.add(user)
    await db.flush()

    # Create role-specific profiles
    if data.role == "teacher":
        db.add(TeacherProfile(user_id=user.id))
    elif data.role == "student":
        db.add(StudentProfile(user_id=user.id))
    elif data.role == "parent":
        db.add(ParentProfile(user_id=user.id))
    elif data.role == "assistant":
        db.add(AssistantProfile(user_id=user.id))

    await db.commit()
    await db.refresh(user)

    token = create_access_token({"sub": str(user.id), "role": user.role.value})
    return TokenResponse(
        access_token=token,
        user={"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role.value},
    )


@router.post("/auth/login", response_model=TokenResponse, tags=["Auth"])
async def login(data: UserLogin, db: AsyncSession = Depends(get_db_session)):
    """Login with email and password."""
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="بيانات تسجيل الدخول غير صحيحة")

    token = create_access_token({"sub": str(user.id), "role": user.role.value})
    return TokenResponse(
        access_token=token,
        user={"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role.value},
    )


@router.get("/auth/me", response_model=UserOut, tags=["Auth"])
async def get_me(current_user: User = Depends(get_current_user)):
    """Get current authenticated user."""
    return current_user


# ═══════════════════════════════ TEACHERS ═══════════════════════════════

@router.get("/teachers", tags=["Teachers"])
async def list_teachers(
    subject: str = None,
    education_stage: str = None,
    governorate: str = None,
    min_rating: float = None,
    max_price: float = None,
    page: int = 1,
    per_page: int = 20,
    db: AsyncSession = Depends(get_db_session),
):
    """Search and list teachers with filters."""
    query = select(TeacherProfile).options(joinedload(TeacherProfile.user))

    if subject:
        query = query.where(TeacherProfile.subjects.contains([subject]))
    if education_stage:
        query = query.where(TeacherProfile.education_stages.contains([education_stage]))
    if governorate:
        query = query.where(TeacherProfile.governorate == governorate)
    if min_rating:
        query = query.where(TeacherProfile.rating >= min_rating)
    if max_price:
        query = query.where(TeacherProfile.hourly_rate <= max_price)

    query = query.offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(query)
    teachers = result.scalars().all()

    return [
        {
            "id": t.id,
            "full_name": t.user.full_name if t.user else "Unknown",
            "avatar_url": t.user.avatar_url if t.user else None,
            "bio": t.bio,
            "subjects": t.subjects,
            "education_stages": t.education_stages,
            "hourly_rate": t.hourly_rate,
            "rating": t.rating,
            "total_reviews": t.total_reviews,
            "total_students": t.total_students,
            "governorate": t.governorate,
            "is_verified": t.is_verified,
            "is_pro": t.is_pro,
        }
        for t in teachers
    ]


@router.get("/teachers/{teacher_id}", tags=["Teachers"])
async def get_teacher(teacher_id: int, db: AsyncSession = Depends(get_db_session)):
    """Get a specific teacher's full profile."""
    result = await db.execute(
        select(TeacherProfile)
        .options(joinedload(TeacherProfile.user), selectinload(TeacherProfile.reviews))
        .where(TeacherProfile.id == teacher_id)
    )
    teacher = result.scalar_one_or_none()
    if not teacher:
        raise HTTPException(status_code=404, detail="المدرس غير موجود")

    return {
        "id": teacher.id,
        "full_name": teacher.user.full_name if teacher.user else "Unknown",
        "avatar_url": teacher.user.avatar_url if teacher.user else None,
        "bio": teacher.bio,
        "subjects": teacher.subjects,
        "education_stages": teacher.education_stages,
        "years_of_experience": teacher.years_of_experience,
        "hourly_rate": teacher.hourly_rate,
        "rating": teacher.rating,
        "total_reviews": teacher.total_reviews,
        "total_students": teacher.total_students,
        "total_lessons": teacher.total_lessons,
        "is_verified": teacher.is_verified,
        "is_pro": teacher.is_pro,
        "governorate": teacher.governorate,
        "intro_video_url": teacher.intro_video_url,
        "reviews": [
            {"rating": r.rating, "comment": r.comment, "created_at": str(r.created_at)}
            for r in (teacher.reviews or [])[:10]
        ],
    }


@router.put("/teachers/profile", tags=["Teachers"])
async def update_teacher_profile(
    data: TeacherProfileCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Update the current teacher's profile."""
    if current_user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="ليس لديك صلاحية")

    result = await db.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="الملف الشخصي غير موجود")

    for key, value in data.model_dump(exclude_unset=True).items():
        if key in ["subjects", "education_stages"] and isinstance(value, str):
            try:
                parsed = json.loads(value)
                value = parsed if isinstance(parsed, list) else [value]
            except Exception:
                value = [value]
        setattr(profile, key, value)

    await db.commit()
    await db.refresh(profile)
    return {"message": "تم تحديث الملف الشخصي بنجاح", "profile_id": profile.id}


# ═══════════════════════════════ ASSISTANTS ═══════════════════════════════

@router.post("/teachers/assistants", tags=["Teachers", "Assistants"])
async def add_assistant(
    data: AssistantCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Add a new assistant (Teacher only)."""
    if current_user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="فقط المدرس يمكنه إضافة مساعدين")

    teacher_result = await db.execute(select(TeacherProfile).where(TeacherProfile.user_id == current_user.id))
    teacher = teacher_result.scalar_one_or_none()

    # Create User
    existing = await db.execute(select(User).where(User.email == data.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="البريد الإلكتروني مستخدم بالفعل")

    user = User(
        email=data.email,
        hashed_password=get_password_hash(data.password),
        full_name=data.full_name,
        role=UserRole.ASSISTANT,
    )
    db.add(user)
    await db.flush()

    # Create Assistant Profile
    assistant_profile = AssistantProfile(
        user_id=user.id,
        teacher_id=teacher.id,
        can_manage_lessons=data.can_manage_lessons,
        can_view_payments=data.can_view_payments,
        can_verify_students=data.can_verify_students,
    )
    db.add(assistant_profile)
    await db.commit()

    return {"message": "تمت إضافة المساعد بنجاح", "assistant_id": user.id}


# ═══════════════════════════════ PARENTS ═══════════════════════════════

@router.post("/parents/link-student", tags=["Parents"])
async def link_student_to_parent(
    data: ParentLinkStudent,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Link a student profile to a parent account via student email."""
    if current_user.role != UserRole.PARENT:
        raise HTTPException(status_code=403, detail="فقط ولي الأمر يمكنه ربط حساب طالب")

    # Find Student by Email
    student_user_result = await db.execute(select(User).where(User.email == data.student_email, User.role == UserRole.STUDENT))
    student_user = student_user_result.scalar_one_or_none()

    if not student_user:
        raise HTTPException(status_code=404, detail="لم يتم العثور على طالب بهذا البريد الإلكتروني")

    # Update Student's Parent ID
    student_profile_result = await db.execute(select(StudentProfile).where(StudentProfile.user_id == student_user.id))
    student_profile = student_profile_result.scalar_one_or_none()

    if not student_profile:
        raise HTTPException(status_code=404, detail="ملف الطالب غير مكتمل")

    if student_profile.parent_id:
        raise HTTPException(status_code=400, detail="هذا الطالب مربوط بحساب ولي أمر آخر بالفعل")

    student_profile.parent_id = current_user.id
    await db.commit()

    return {"message": "تم ربط حساب الطالب بحسابك بنجاح", "student_name": student_user.full_name}
