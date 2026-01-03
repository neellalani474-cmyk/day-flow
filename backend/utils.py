from passlib.context import CryptContext
from jose import jwt
from datetime import datetime, timedelta, timezone
import os
import secrets
import asyncio
import resend
import logging

logger = logging.getLogger(__name__)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

JWT_SECRET = os.environ.get('JWT_SECRET', 'your-super-secret-jwt-key')
JWT_REFRESH_SECRET = os.environ.get('JWT_REFRESH_SECRET', 'your-super-secret-refresh-jwt-key')
JWT_ALGORITHM = 'HS256'
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7

RESEND_API_KEY = os.environ.get('RESEND_API_KEY')
SENDER_EMAIL = os.environ.get('SENDER_EMAIL', 'onboarding@resend.dev')
FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://localhost:3000')

resend.api_key = RESEND_API_KEY

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)

def create_refresh_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, JWT_REFRESH_SECRET, algorithm=JWT_ALGORITHM)

def generate_verification_token() -> str:
    return secrets.token_urlsafe(32)

async def send_email(recipient_email: str, subject: str, html_content: str):
    params = {
        "from": SENDER_EMAIL,
        "to": [recipient_email],
        "subject": subject,
        "html": html_content
    }

    try:
        email = await asyncio.to_thread(resend.Emails.send, params)
        logger.info(f"Email sent to {recipient_email}")
        return email
    except Exception as e:
        logger.error(f"Failed to send email to {recipient_email}: {str(e)}")
        return None

async def send_verification_email(email: str, token: str):
    verification_url = f"{FRONTEND_URL}/verify-email?token={token}"
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .button {{ background-color: #4F46E5; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px; display: inline-block; }}
            .footer {{ margin-top: 30px; font-size: 12px; color: #666; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h2>Welcome to Dayflow HRMS!</h2>
            <p>Please verify your email address to activate your account.</p>
            <p><a href="{verification_url}" class="button">Verify Email</a></p>
            <p>Or copy this link: {verification_url}</p>
            <div class="footer">
                <p>If you didn't create this account, please ignore this email.</p>
            </div>
        </div>
    </body>
    </html>
    """
    await send_email(email, "Verify your Dayflow account", html_content)

async def send_password_reset_email(email: str, token: str):
    reset_url = f"{FRONTEND_URL}/reset-password?token={token}"
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .button {{ background-color: #4F46E5; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px; display: inline-block; }}
            .footer {{ margin-top: 30px; font-size: 12px; color: #666; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h2>Password Reset Request</h2>
            <p>You requested to reset your password. Click the button below to proceed.</p>
            <p><a href="{reset_url}" class="button">Reset Password</a></p>
            <p>Or copy this link: {reset_url}</p>
            <p>This link will expire in 1 hour.</p>
            <div class="footer">
                <p>If you didn't request this, please ignore this email.</p>
            </div>
        </div>
    </body>
    </html>
    """
    await send_email(email, "Reset your Dayflow password", html_content)

async def send_leave_notification(email: str, leave_status: str, comment: str = None):
    status_color = "#10B981" if leave_status == "approved" else "#EF4444"
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .status {{ color: {status_color}; font-weight: bold; text-transform: uppercase; }}
            .comment {{ background-color: #f3f4f6; padding: 12px; border-radius: 6px; margin-top: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h2>Leave Request Update</h2>
            <p>Your leave request has been <span class="status">{leave_status}</span>.</p>
            {f'<div class="comment"><strong>Comment:</strong> {comment}</div>' if comment else ''}
            <p>Please check your dashboard for more details.</p>
        </div>
    </body>
    </html>
    """
    await send_email(email, f"Leave Request {leave_status.upper()}", html_content)
