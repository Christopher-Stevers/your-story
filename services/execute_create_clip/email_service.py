"""
Email service for sending videos via SMTP.
"""
import os
import aiosmtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path
from typing import Optional
from shared.utils import load_env

# Load environment variables
load_env()


async def send_video_email(
    to_email: str,
    video_path: str = "",
    subject: str = "Your Video is Ready!",
    body: str = "Please find your completed video attached."
) -> bool:
    """
    Send an email with a video attachment via SMTP.
    
    Args:
        to_email: Recipient email address
        video_path: Path to the video file to attach
        subject: Email subject line
        body: Email body text
    
    Returns:
        bool: True if email sent successfully, False otherwise
    """
    # Get SMTP configuration from environment
    smtp_host = os.getenv("SMTP_HOST", "mail.privateemail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from = os.getenv("SMTP_FROM", smtp_user)
    
    # Determine if we should use SSL (port 465) or TLS (port 587)
    # Default to TLS for port 587, SSL for port 465
    use_ssl = os.getenv("SMTP_USE_SSL", "").lower() == "true"
    use_tls = os.getenv("SMTP_USE_TLS", "").lower() != "false"  # Default True unless explicitly False
    
    # Auto-detect based on port if not explicitly set
    if not use_ssl and smtp_port == 465:
        use_ssl = True
        use_tls = False
    elif smtp_port == 587 and os.getenv("SMTP_USE_SSL", "").lower() != "true":
        use_tls = True
        use_ssl = False
    
    if not smtp_user or not smtp_password:
        raise ValueError(
            "SMTP_USER and SMTP_PASSWORD environment variables must be set. "
            "Please configure them in your .env file."
        )
    
    # Create message
    message = MIMEMultipart()
    message["From"] = smtp_from
    message["To"] = to_email
    message["Subject"] = subject
    
    # Add body
    message.attach(MIMEText(body, "plain"))
    
    # Attach video file if path is provided and file exists
    if video_path:
        video_file = Path(video_path)
        if video_file.exists():
            with open(video_file, "rb") as attachment:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(attachment.read())
            
            encoders.encode_base64(part)
            part.add_header(
                "Content-Disposition",
                f"attachment; filename= {video_file.name}",
            )
            message.attach(part)
        else:
            # File doesn't exist, send text-only email
            body += f"\n\nNote: Video file not found at {video_path}"
            message = MIMEMultipart()
            message["From"] = smtp_from
            message["To"] = to_email
            message["Subject"] = subject
            message.attach(MIMEText(body, "plain"))
    
    # Send email
    try:
        await aiosmtplib.send(
            message,
            hostname=smtp_host,
            port=smtp_port,
            username=smtp_user,
            password=smtp_password,
            use_tls=use_tls,
            use_ssl=use_ssl,
        )
        print(f"Email sent successfully to {to_email}")
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        raise


async def send_error_email(
    to_email: str,
    error_message: str,
    subject: str = "Video Creation Failed"
) -> bool:
    """
    Send an error notification email.
    
    Args:
        to_email: Recipient email address
        error_message: Error message to include
        subject: Email subject line
    
    Returns:
        bool: True if email sent successfully, False otherwise
    """
    # Get SMTP configuration from environment
    smtp_host = os.getenv("SMTP_HOST", "mail.privateemail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from = os.getenv("SMTP_FROM", smtp_user)
    
    # Determine if we should use SSL (port 465) or TLS (port 587)
    use_ssl = os.getenv("SMTP_USE_SSL", "").lower() == "true"
    use_tls = os.getenv("SMTP_USE_TLS", "").lower() != "false"
    
    # Auto-detect based on port if not explicitly set
    if not use_ssl and smtp_port == 465:
        use_ssl = True
        use_tls = False
    elif smtp_port == 587 and os.getenv("SMTP_USE_SSL", "").lower() != "true":
        use_tls = True
        use_ssl = False
    
    if not smtp_user or not smtp_password:
        raise ValueError(
            "SMTP_USER and SMTP_PASSWORD environment variables must be set. "
            "Please configure them in your .env file."
        )
    
    body = f"We encountered an error while creating your video:\n\n{error_message}\n\nPlease try again or contact support."
    
    # Create message
    message = MIMEMultipart()
    message["From"] = smtp_from
    message["To"] = to_email
    message["Subject"] = subject
    message.attach(MIMEText(body, "plain"))
    
    # Send email
    try:
        await aiosmtplib.send(
            message,
            hostname=smtp_host,
            port=smtp_port,
            username=smtp_user,
            password=smtp_password,
            use_tls=use_tls,
            use_ssl=use_ssl,
        )
        print(f"Error email sent successfully to {to_email}")
        return True
    except Exception as e:
        print(f"Error sending error email: {e}")
        raise

