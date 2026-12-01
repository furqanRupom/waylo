from datetime import datetime, timezone
from pathlib import Path

from fastapi_mail import (
    ConnectionConfig,
    FastMail,
    MessageSchema,
    MessageType,
    NameEmail,
)
from pydantic import SecretStr

from app.core.config import settings

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates" / "email"

mail_conf = ConnectionConfig(
    MAIL_USERNAME=settings.MAIL_USERNAME,
    MAIL_PASSWORD=SecretStr(settings.MAIL_PASSWORD),
    MAIL_FROM=settings.MAIL_FROM,
    MAIL_PORT=settings.MAIL_PORT,
    MAIL_SERVER=settings.MAIL_SERVER,
    MAIL_STARTTLS=settings.MAIL_STARTTLS,
    MAIL_SSL_TLS=settings.MAIL_SSL_TLS,
    USE_CREDENTIALS=True,
    VALIDATE_CERTS=True,
    TEMPLATE_FOLDER=TEMPLATE_DIR,
)

fast_mail = FastMail(mail_conf)


async def send_otp_email(name: str, email: str, otp: str) -> None:
    message = MessageSchema(
        subject="Waylo Password Reset OTP",
        recipients=[NameEmail(name=name, email=email)],
        template_body={
            "app_name": "Waylo",
            "otp": otp,
            "expires_minutes": 10,
            "year": datetime.now(timezone.utc).year,
        },
        subtype=MessageType.html,
    )
    await fast_mail.send_message(message, template_name="reset_password_otp.html")
