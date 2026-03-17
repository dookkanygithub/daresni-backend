import logging

logger = logging.getLogger(__name__)

class NotificationService:
    @staticmethod
    async def send_whatsapp(phone_number: str, message: str) -> bool:
        """
        MOCK WhatsApp Service.
        Logs the message to the console instead of sending real API requests.
        """
        logger.info(f"🟢 [MOCK WHATSAPP] To: {phone_number} | Message: {message}")
        print(f"🟢 [MOCK WHATSAPP] To: {phone_number} | Message: {message}")
        return True

    @staticmethod
    async def notify_payment_success(phone: str, amount: float, method: str):
        msg = f"مرحباً من درّسني!\nتم شحن محفظتك بمبلغ {amount} جنيه بنجاح عبر {method}."
        return await NotificationService.send_whatsapp(phone, msg)

    @staticmethod
    async def notify_payment_pending(assistant_phone: str, student_name: str, amount: float, method: str, ref: str):
        msg = f"مرحباً (مساعد درّسني) 🚨\nتوجد عملية شحن معلقة تحتاج للتأكيد:\nالطالب: {student_name}\nالمبلغ: {amount} عبر {method}\nالمرجع: {ref}"
        return await NotificationService.send_whatsapp(assistant_phone, msg)

    @staticmethod
    async def notify_bundle_purchase(student_phone: str, parent_phone: str, bundle_title: str):
        student_msg = f"مبروك! 🎉\nلقد اشتركت بنجاح في باقة '{bundle_title}'. استعد للتعلم!"
        parent_msg = f"إشعار من منصة درّسني 📚\nقام ابنكم بشراء الاشتراك في باقة '{bundle_title}'. يمكنكم متابعة التقييمات عبر حسابكم."
        
        await NotificationService.send_whatsapp(student_phone, student_msg)
        if parent_phone:
            await NotificationService.send_whatsapp(parent_phone, parent_msg)

notification_service = NotificationService()
