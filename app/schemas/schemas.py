from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr


# ── Auth Schemas ──
class UserRegister(BaseModel):
    email: str
    phone: Optional[str] = None
    password: str
    full_name: str
    role: str = "student"  # student, teacher, parent


class UserLogin(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


# ── User Schemas ──
class UserOut(BaseModel):
    id: int
    email: str
    phone: Optional[str]
    full_name: str
    role: str
    avatar_url: Optional[str]
    is_active: bool
    is_verified: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ── Teacher Schemas ──
class TeacherProfileCreate(BaseModel):
    bio: Optional[str] = None
    subjects: Optional[list[str]] = []
    education_stages: Optional[list[str]] = []
    years_of_experience: int = 0
    hourly_rate: float = 0.0
    governorate: Optional[str] = None
    intro_video_url: Optional[str] = None


class TeacherProfileOut(BaseModel):
    id: int
    user_id: int
    bio: Optional[str]
    subjects: Optional[str]
    education_stages: Optional[str]
    years_of_experience: int
    hourly_rate: float
    rating: float
    total_reviews: int
    total_students: int
    total_lessons: int
    is_verified: bool
    is_pro: bool
    governorate: Optional[str]
    user: Optional[UserOut] = None

    class Config:
        from_attributes = True


class TeacherSearchParams(BaseModel):
    subject: Optional[str] = None
    education_stage: Optional[str] = None
    governorate: Optional[str] = None
    min_rating: Optional[float] = None
    max_price: Optional[float] = None
    page: int = 1
    per_page: int = 20


# ── Lesson Schemas ──
class LessonCreate(BaseModel):
    title: str
    description: Optional[str] = None
    subject: str
    education_stage: Optional[str] = None
    grade: Optional[str] = None
    lesson_type: str = "live"
    price: float = 0.0
    max_students: int = 50
    scheduled_at: Optional[datetime] = None
    duration_minutes: int = 60


class LessonOut(BaseModel):
    id: int
    teacher_id: int
    title: str
    description: Optional[str]
    subject: str
    education_stage: Optional[str]
    lesson_type: str
    status: str
    price: float
    max_students: int
    scheduled_at: Optional[datetime]
    duration_minutes: int
    recording_url: Optional[str]
    is_drm_protected: bool
    max_watch_count: int
    created_at: datetime

    class Config:
        from_attributes = True


# ── Quiz Schemas ──
class QuizQuestionCreate(BaseModel):
    question_text: str
    question_type: str = "mcq"
    options: Optional[list[str]] = None  # JSON array
    correct_answer: str
    marks: float = 1.0
    explanation: Optional[str] = None


class QuizCreate(BaseModel):
    lesson_id: Optional[int] = None
    title: str
    description: Optional[str] = None
    is_homework: bool = False
    deadline: Optional[datetime] = None
    questions: List[QuizQuestionCreate] = []


class QuizSubmit(BaseModel):
    answers: dict  # {question_id: answer}


# ── Payment Schemas ──
class WalletTopup(BaseModel):
    amount: float
    payment_method: str  # card, vodafone_cash, fawry


class ScratchCardRedeem(BaseModel):
    code: str


class PaymentOut(BaseModel):
    id: int
    amount: float
    currency: str
    payment_method: str
    status: str
    transaction_type: str
    created_at: datetime

    class Config:
        from_attributes = True


# ── AI Schemas ──
class AIGenerateQuestions(BaseModel):
    subject: str
    topic: str
    difficulty: str = "medium"
    count: int = 5
    question_type: str = "mcq"


class AISummarizeLesson(BaseModel):
    content: str
    language: str = "ar"  # ar or en


# ── Assistant Schemas ──
class AssistantCreate(BaseModel):
    email: str
    password: str
    full_name: str
    can_manage_lessons: bool = False
    can_view_payments: bool = False
    can_verify_students: bool = False


# ── Bundle Schemas ──
class BundleCreate(BaseModel):
    title: str
    description: Optional[str] = None
    price: float
    lesson_ids: List[int]


# ── Manual Verification Schemas ──
class ManualPaymentVerify(BaseModel):
    transaction_id: str
    amount: float
    status: str = "approved"  # approved or rejected


class SubscriptionPurchase(BaseModel):
    plan_id: int
    payment_method: str = "fawry"  # fawry, vodafone_cash, orange_cash


class ParentReportRequest(BaseModel):
    child_id: int


class CreateCenter(BaseModel):
    name: str
    governorate: Optional[str] = None
    address: Optional[str] = None
    description: Optional[str] = None


class CreateClassGroup(BaseModel):
    center_id: int
    name: str
    grade: Optional[str] = None
    subject: Optional[str] = None


class CreateSuccessStory(BaseModel):
    student_name: str
    story: str
    rating: float = 5.0


class StartLiveSession(BaseModel):
    lesson_id: int
    host_url: Optional[str] = "https://meet.mockprovider.com/session"


class EndLiveSession(BaseModel):
    session_id: int
    recording_url: Optional[str] = "https://cdn.mockprovider.com/recordings/session-123"
