from datetime import datetime, timezone
from typing import Optional, List
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, Enum as SAEnum, JSON
from sqlalchemy.orm import relationship
import enum

from app.db.session import Base


class UserRole(str, enum.Enum):
    STUDENT = "student"
    TEACHER = "teacher"
    PARENT = "parent"
    ADMIN = "admin"
    ASSISTANT = "assistant"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    phone = Column(String(20), unique=True, index=True, nullable=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(SAEnum(UserRole), default=UserRole.STUDENT, nullable=False)
    avatar_url = Column(String(500), nullable=True)
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    teacher_profile = relationship("TeacherProfile", back_populates="user", uselist=False)
    student_profile = relationship("StudentProfile", back_populates="user", uselist=False, foreign_keys="StudentProfile.user_id")
    parent_profile = relationship("ParentProfile", back_populates="user", uselist=False)
    assistant_profile = relationship("AssistantProfile", back_populates="user", uselist=False)


class TeacherProfile(Base):
    __tablename__ = "teacher_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    bio = Column(Text, nullable=True)
    subjects = Column(JSON, default=list, nullable=False)
    education_stages = Column(JSON, default=list, nullable=False)
    years_of_experience = Column(Integer, default=0)
    hourly_rate = Column(Float, default=0.0)  # in EGP
    rating = Column(Float, default=0.0)
    total_reviews = Column(Integer, default=0)
    total_students = Column(Integer, default=0)
    total_lessons = Column(Integer, default=0)
    is_verified = Column(Boolean, default=False)
    is_pro = Column(Boolean, default=False)
    intro_video_url = Column(String(500), nullable=True)
    governorate = Column(String(100), nullable=True)  # Cairo, Alexandria, etc.
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Relationships
    user = relationship("User", back_populates="teacher_profile")
    lessons = relationship("Lesson", back_populates="teacher")
    reviews = relationship("Review", back_populates="teacher")


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    education_stage = Column(String(50), nullable=True)  # primary, preparatory, secondary
    grade = Column(String(20), nullable=True)  # 1st, 2nd, 3rd
    school_name = Column(String(255), nullable=True)
    parent_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    wallet_balance = Column(Float, default=0.0)
    total_lessons_attended = Column(Integer, default=0)
    xp_points = Column(Integer, default=0)  # Gamification
    streak_days = Column(Integer, default=0)  # Consecutive learning days
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Relationships
    user = relationship("User", back_populates="student_profile", foreign_keys=[user_id])
    enrollments = relationship("Enrollment", back_populates="student")
    results = relationship("QuizResult", back_populates="student")


class ParentProfile(Base):
    __tablename__ = "parent_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    is_premium = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Relationships
    user = relationship("User", back_populates="parent_profile")
    children = relationship("StudentProfile", primaryjoin="StudentProfile.parent_id == ParentProfile.user_id", foreign_keys="[StudentProfile.parent_id]")


class AssistantProfile(Base):
    __tablename__ = "assistant_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    teacher_id = Column(Integer, ForeignKey("teacher_profiles.id", ondelete="CASCADE"))
    can_manage_lessons = Column(Boolean, default=False)
    can_view_payments = Column(Boolean, default=False)
    can_verify_students = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Relationships
    user = relationship("User", back_populates="assistant_profile")
    teacher = relationship("TeacherProfile")


class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("teacher_profiles.id", ondelete="CASCADE"))
    student_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    rating = Column(Float, nullable=False)  # 1.0 - 5.0
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    teacher = relationship("TeacherProfile", back_populates="reviews")
