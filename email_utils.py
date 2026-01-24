# email_utils.py
import os
import smtplib
from itsdangerous import URLSafeTimedSerializer
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.environ.get("SECRET_KEY")
MAIL_SERVER = os.environ.get("MAIL_SERVER")
MAIL_PORT = int(os.environ.get("MAIL_PORT", 587))
MAIL_USERNAME = os.environ.get("MAIL_USERNAME")
MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD")
MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "True").lower() in ("true", "1", "yes")
MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", MAIL_USERNAME)
FRONTEND_BASE_URL = os.environ.get("FRONTEND_BASE_URL", "http://127.0.0.1:5000")

ts = URLSafeTimedSerializer(SECRET_KEY)

def generate_token(email, purpose="verify"):
    return ts.dumps({"email": email, "purpose": purpose})

def confirm_token(token, expiration=3600):
    try:
        data = ts.loads(token, max_age=expiration)
        return data
    except Exception:
        return None

def send_email(subject, recipient, html_body, text_body=None):
    # If EMAIL credentials missing, print the link for local dev
    if not MAIL_USERNAME or not MAIL_PASSWORD or not MAIL_SERVER:
        print("EMAIL NOT CONFIGURED. Email content below:")
        print("To:", recipient)
        print("Subject:", subject)
        print(html_body)
        return

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = MAIL_DEFAULT_SENDER
    msg["To"] = recipient

    if text_body is None:
        text_body = html_body

    part1 = MIMEText(text_body, "plain")
    part2 = MIMEText(html_body, "html")
    msg.attach(part1)
    msg.attach(part2)

    with smtplib.SMTP(MAIL_SERVER, MAIL_PORT) as server:
        if MAIL_USE_TLS:
            server.starttls()
        server.login(MAIL_USERNAME, MAIL_PASSWORD)
        server.sendmail(MAIL_DEFAULT_SENDER, recipient, msg.as_string())
