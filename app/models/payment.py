from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import relationship
import enum

from app.db.session import Base


class PaymentMethod(str, enum.Enum):
    CARD = "card"
    VODAFONE_CASH = "vodafone_cash"
    FAWRY = "fawry"
    INSTAPAY = "instapay"
    SCRATCH_CARD = "scratch_card"
    WALLET = "wallet"  # Internal wallet


class PaymentStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUNDED = "refunded"


class TransactionType(str, enum.Enum):
    LESSON_PAYMENT = "lesson_payment"
    WALLET_TOPUP = "wallet_topup"
    SCRATCH_CARD_REDEEM = "scratch_card_redeem"
    TEACHER_PAYOUT = "teacher_payout"
    SUBSCRIPTION = "subscription"
    REFUND = "refund"


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    lesson_id = Column(Integer, ForeignKey("lessons.id"), nullable=True)
    amount = Column(Float, nullable=False)
    currency = Column(String(10), default="EGP")
    payment_method = Column(SAEnum(PaymentMethod), nullable=False)
    status = Column(SAEnum(PaymentStatus), default=PaymentStatus.PENDING)
    transaction_type = Column(SAEnum(TransactionType), nullable=False)
    paymob_order_id = Column(String(100), nullable=True)
    fawry_ref_number = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime(timezone=True), nullable=True)


class ScratchCard(Base):
    __tablename__ = "scratch_cards"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(20), unique=True, index=True, nullable=False)
    value = Column(Float, nullable=False)  # EGP value
    bonus_value = Column(Float, default=0.0)  # Bonus EGP (e.g., 10% extra)
    is_redeemed = Column(Boolean, default=False)
    redeemed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    redeemed_at = Column(DateTime(timezone=True), nullable=True)
    batch_id = Column(String(50), nullable=True)  # For tracking card batches
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    expires_at = Column(DateTime(timezone=True), nullable=True)


class TeacherPayout(Base):
    __tablename__ = "teacher_payouts"

    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("teacher_profiles.id", ondelete="CASCADE"))
    amount = Column(Float, nullable=False)
    method = Column(String(50), nullable=False)  # vodafone_cash, bank_transfer, instapay
    status = Column(String(20), default="pending")  # pending, processing, completed
    reference = Column(String(100), nullable=True)
    requested_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime(timezone=True), nullable=True)


class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    plan = Column(String(50), nullable=False)  # teacher_pro, parent_insights
    price = Column(Float, nullable=False)
    is_active = Column(Boolean, default=True)
    started_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    expires_at = Column(DateTime(timezone=True), nullable=True)
    auto_renew = Column(Boolean, default=True)
