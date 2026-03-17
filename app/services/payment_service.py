import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timezone

from app.models.user import StudentProfile
from app.models.payment import Payment, PaymentMethod, PaymentStatus, TransactionType, ScratchCard

logger = logging.getLogger(__name__)

class PaymentService:
    @staticmethod
    async def redeem_scratch_card(db: AsyncSession, code: str, user_id: int) -> dict:
        """Core logic for redeeming scratch cards."""
        result = await db.execute(
            select(ScratchCard).where(ScratchCard.code == code.strip().upper())
        )
        card = result.scalar_one_or_none()

        if not card:
            return {"success": False, "message": "كود الكارت غير صحيح"}
        if card.is_redeemed:
            return {"success": False, "message": "هذا الكارت تم استخدامه بالفعل"}
        if card.expires_at:
            expires_at = card.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at < datetime.now(timezone.utc):
                return {"success": False, "message": "هذا الكارت منتهي الصلاحية"}

        total_value = card.value + card.bonus_value
        card.is_redeemed = True
        card.redeemed_by = user_id
        card.redeemed_at = datetime.now(timezone.utc)

        # Update student balance
        student_result = await db.execute(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        )
        profile = student_result.scalar_one_or_none()
        if profile:
            profile.wallet_balance += total_value

        payment = Payment(
            user_id=user_id,
            amount=total_value,
            payment_method=PaymentMethod.SCRATCH_CARD,
            status=PaymentStatus.COMPLETED,
            transaction_type=TransactionType.SCRATCH_CARD_REDEEM,
            notes=f"Scratch card {card.code} redeemed",
        )
        db.add(payment)
        await db.commit()

        return {
            "success": True,
            "message": f"تم شحن المحفظة بنجاح بمبلغ {total_value} جنيه",
            "new_balance": profile.wallet_balance if profile else total_value
        }

    @staticmethod
    async def process_manualVerification(db: AsyncSession, payment_id: int, status: str, verified_by: int) -> dict:
        """Approve or reject a manual Vodafone Cash top-up."""
        result = await db.execute(select(Payment).where(Payment.id == payment_id))
        payment = result.scalar_one_or_none()
        
        if not payment:
            return {"success": False, "message": "عملية الدفع غير موجودة"}
            
        if payment.status != PaymentStatus.PENDING:
            return {"success": False, "message": "لا يمكن تعديل حالة عملية مكتملة"}

        if status == "approved":
            payment.status = PaymentStatus.COMPLETED
            payment.completed_at = datetime.now(timezone.utc)
            payment.notes = f"Verified manually by user_id {verified_by}"

            student_result = await db.execute(select(StudentProfile).where(StudentProfile.user_id == payment.user_id))
            profile = student_result.scalar_one_or_none()
            if profile:
                profile.wallet_balance += payment.amount
            
            await db.commit()
            return {"success": True, "message": "تم الاعتماد واضافة الرصيد"}
        
        else:
            payment.status = PaymentStatus.FAILED
            payment.notes = f"Rejected manually by user_id {verified_by}"
            await db.commit()
            return {"success": True, "message": "تم رفض العملية"}

payment_service = PaymentService()
