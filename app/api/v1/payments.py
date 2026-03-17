from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timezone
import secrets
import io

from app.db.session import get_db_session
from app.api.v1.auth_teachers import get_current_user, check_assistant_permission
from app.models.user import User, UserRole, StudentProfile, TeacherProfile
from app.models.lesson import Lesson
from app.models.payment import Payment, PaymentMethod, PaymentStatus, TransactionType, ScratchCard, TeacherPayout
from app.schemas.schemas import WalletTopup, ScratchCardRedeem, PaymentOut, ManualPaymentVerify
from app.services.payment_service import payment_service
from app.services.notification_service import notification_service

router = APIRouter()


# ═══════════════════════════════ WALLET ═══════════════════════════════

@router.get("/wallet/balance", tags=["Payments"])
async def get_wallet_balance(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get current wallet balance."""
    if current_user.role == UserRole.STUDENT:
        result = await db.execute(
            select(StudentProfile).where(StudentProfile.user_id == current_user.id)
        )
        profile = result.scalar_one_or_none()
        return {"balance": profile.wallet_balance if profile else 0.0, "currency": "EGP"}

    return {"balance": 0.0, "currency": "EGP"}


@router.post("/wallet/topup", tags=["Payments"])
async def topup_wallet(
    data: WalletTopup,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Top up wallet balance via card, Vodafone Cash, or Fawry."""
    if data.amount <= 0:
        raise HTTPException(status_code=400, detail="المبلغ يجب أن يكون أكبر من صفر")

    is_manual = data.payment_method in [PaymentMethod.VODAFONE_CASH.value, PaymentMethod.FAWRY.value]
    payment_status = PaymentStatus.PENDING if is_manual else PaymentStatus.COMPLETED

    payment = Payment(
        user_id=current_user.id,
        amount=data.amount,
        payment_method=PaymentMethod(data.payment_method),
        status=payment_status,
        transaction_type=TransactionType.WALLET_TOPUP,
    )
    db.add(payment)

    # Add to wallet only if autocomplete (like credit card stubs)
    student_profile = None
    if current_user.role == UserRole.STUDENT:
        result = await db.execute(
            select(StudentProfile).where(StudentProfile.user_id == current_user.id)
        )
        student_profile = result.scalar_one_or_none()
        if not is_manual and student_profile:
            student_profile.wallet_balance += data.amount

    await db.commit()

    if is_manual:
        await notification_service.notify_payment_pending("010_ASSISTANT", current_user.full_name, data.amount, data.payment_method, "REF-PENDING")

    return {
        "message": "تم إستلام الطلب وجاري المراجعة" if is_manual else f"تم شحن المحفظة بمبلغ {data.amount} جنيه بنجاح",
        "new_balance": student_profile.wallet_balance if student_profile else 0.0,
    }


@router.get('/health', tags=['Health'])
async def health_check(db: AsyncSession = Depends(get_db_session)):
    """Basic health check endpoint."""
    try:
        result = await db.execute(select(User).limit(1))
        _ = result.scalar_one_or_none()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"DB health failed: {str(e)}")
    return {"status": "ok", "db": "ok"}


# ═══════════════════════════════ SCRATCH CARDS ═══════════════════════════════

@router.post("/wallet/redeem-card", tags=["Payments"])
async def redeem_scratch_card(
    data: ScratchCardRedeem,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Redeem a scratch card to add balance to wallet."""
    if current_user.role != UserRole.STUDENT:
        raise HTTPException(status_code=403, detail="فقط الطلاب يمكنهم شحن المحفظة")

    result = await payment_service.redeem_scratch_card(db, data.code, current_user.id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message"))
    
    await notification_service.notify_payment_success(current_user.email, 100.0, "كارت درّسني")
    return result


@router.post("/payments/manual-verify", tags=["Payments", "Assistants"])
async def manual_payment_verify(
    data: ManualPaymentVerify,
    current_user: User = Depends(check_assistant_permission("can_view_payments")),
    db: AsyncSession = Depends(get_db_session),
):
    """(Assistant/Teacher) Manually verify Vodafone cash transactions."""
    # Find payment by ID or Ref (Assuming data.transaction_id maps to Payment.id for simplicity)
    try:
        payment_id = int(data.transaction_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="رقم المعاملة غير صحيح")

    result = await payment_service.process_manualVerification(db, payment_id, data.status, current_user.id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message"))
    
    if data.status == "approved":
        # We don't have user object easily available here without another query, simulating mail send to generic via user reference
        await notification_service.notify_payment_success("STUDENT_PHONE", 0.0, "فودافون كاش")
        
    return result


@router.post("/admin/scratch-cards/generate", tags=["Admin"])
async def generate_scratch_cards(
    count: int = 100,
    value: float = 100.0,
    bonus_value: float = 10.0,
    export_csv: bool = False,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Generate a batch of scratch cards (admin only). Optionally export as CSV."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="فقط المدير يمكنه إنشاء كروت شحن")

    batch_id = f"BATCH-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    cards = []

    for _ in range(count):
        code = f"DR-{secrets.token_hex(4).upper()}"
        card = ScratchCard(
            code=code,
            value=value,
            bonus_value=bonus_value,
            batch_id=batch_id,
        )
        db.add(card)
        cards.append(code)

    await db.commit()
    
    if export_csv:
        output = io.StringIO()
        output.write("Code,Value,Bonus,BatchID\n")
        for code in cards:
            output.write(f"{code},{value},{bonus_value},{batch_id}\n")
        
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=cards_{batch_id}.csv"}
        )

    return {
        "message": f"تم إنشاء {count} كارت شحن بنجاح",
        "batch_id": batch_id,
        "value_per_card": value,
        "bonus_per_card": bonus_value,
        "sample_codes": cards[:5],
    }


# ═══════════════════════════════ PAYMENT HISTORY ═══════════════════════════════

@router.get("/payments/history", tags=["Payments"])
async def payment_history(
    page: int = 1,
    per_page: int = 20,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Get payment history for the current user."""
    result = await db.execute(
        select(Payment)
        .where(Payment.user_id == current_user.id)
        .order_by(Payment.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    payments = result.scalars().all()

    return [
        {
            "id": p.id,
            "amount": p.amount,
            "currency": p.currency,
            "payment_method": p.payment_method.value,
            "status": p.status.value,
            "transaction_type": p.transaction_type.value,
            "created_at": str(p.created_at),
        }
        for p in payments
    ]


# ═══════════════════════════════ TEACHER PAYOUTS ═══════════════════════════════

@router.post("/teacher/payout", tags=["Payments"])
async def request_payout(
    amount: float,
    method: str = "vodafone_cash",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Teacher requests withdrawal of earnings."""
    if current_user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="فقط المدرسين يمكنهم طلب السحب")

    teacher_result = await db.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == current_user.id)
    )
    teacher = teacher_result.scalar_one_or_none()

    payout = TeacherPayout(
        teacher_id=teacher.id,
        amount=amount,
        method=method,
        status="pending",
    )
    db.add(payout)
    await db.commit()

    return {
        "message": f"تم طلب سحب {amount} جنيه عبر {method}. سيتم التحويل خلال 48 ساعة",
        "payout_id": payout.id,
    }


@router.post("/teacher/scratch-cards/generate", tags=["Payments", "Teacher"])
async def teacher_generate_scratch_cards(
    count: int = 20,
    value: float = 50.0,
    bonus_value: float = 5.0,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Teacher can generate scratch cards for students (experimental)."""
    if current_user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="فقط المدرسين يمكنهم إنشاء كروت شحن")

    teacher_result = await db.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == current_user.id)
    )
    teacher = teacher_result.scalar_one_or_none()
    if not teacher:
        raise HTTPException(status_code=404, detail="ملف المدرس غير موجود")

    batch_id = f"TCH-{teacher.id}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    cards = []
    for _ in range(count):
        code = f"DR-{secrets.token_hex(4).upper()}"
        card = ScratchCard(code=code, value=value, bonus_value=bonus_value, batch_id=batch_id)
        db.add(card)
        cards.append(code)

    await db.commit()
    return {
        "message": f"تم إنشاء {count} كارت بنجاح",
        "batch_id": batch_id,
        "sample_codes": cards[:5],
    }


@router.get("/teacher/revenue", tags=["Payments", "Teacher"])
async def get_teacher_revenue(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    if current_user.role != UserRole.TEACHER:
        raise HTTPException(status_code=403, detail="فقط المدرسين يمكنهم رؤية الإيرادات")

    teacher_result = await db.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == current_user.id)
    )
    teacher = teacher_result.scalar_one_or_none()
    if not teacher:
        raise HTTPException(status_code=404, detail="ملف المدرس غير موجود")

    result = await db.execute(select(Lesson.id).where(Lesson.teacher_id == teacher.id))
    lesson_ids = [row[0] for row in result.fetchall()]

    total_earnings = 0.0
    if lesson_ids:
        payment_res = await db.execute(
            select(Payment).where(
                Payment.lesson_id.in_(lesson_ids),
                Payment.transaction_type == TransactionType.LESSON_PAYMENT,
                Payment.status == PaymentStatus.COMPLETED,
            )
        )
        total_earnings = sum(p.amount for p in payment_res.scalars().all())

    payout_res = await db.execute(
        select(TeacherPayout).where(TeacherPayout.teacher_id == teacher.id)
    )
    paid_out = sum(p.amount for p in payout_res.scalars().all() if p.status == "completed")
    pending_payout = sum(p.amount for p in payout_res.scalars().all() if p.status == "pending")

    return {
        "teacher_id": teacher.id,
        "total_earnings": total_earnings,
        "paid_out": paid_out,
        "pending_payout": pending_payout,
        "available_balance": max(0.0, total_earnings - paid_out),
    }
