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
    # #region agent log
    with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
        import json
        f.write(json.dumps({"sessionId":"debug-session","runId":"run1","hypothesisId":"A","location":"email_service.py:38","message":"send_video_email entry","data":{"to_email":to_email,"video_path":video_path},"timestamp":int(__import__('time').time()*1000)}) + '\n')
    # #endregion
    
    # Get SMTP configuration from environment
    # Use defaults matching send_error_email for consistency
    smtp_host = os.getenv("SMTP_HOST", "mail.privateemail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from = os.getenv("SMTP_FROM", smtp_user)
    
    # #region agent log
    with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
        import json
        f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"A","location":"email_service.py:50","message":"SMTP config loaded","data":{"smtp_host":smtp_host,"smtp_port":smtp_port,"has_user":bool(smtp_user),"has_password":bool(smtp_password)},"timestamp":int(__import__('time').time()*1000)}) + '\n')
    # #endregion
    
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
    
    # Send email - simplest approach, let aiosmtplib handle TLS/SSL automatically
    try:
        # #region agent log
        import json, time
        try:
            with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
                f.write(json.dumps({"sessionId":"debug-session","runId":"run1","hypothesisId":"SMTP","location":"email_service.py:99","message":"Before SMTP send","data":{"port":smtp_port,"host":smtp_host},"timestamp":int(time.time()*1000)}) + '\n')
        except: pass
        # #endregion
        
        # Use aiosmtplib.send() - it automatically handles TLS/SSL based on port
        await aiosmtplib.send(
            message,
            hostname=smtp_host,
            port=smtp_port,
            username=smtp_user,
            password=smtp_password,
        )
    
        # #region agent log
        try:
            with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
                f.write(json.dumps({"sessionId":"debug-session","runId":"run1","hypothesisId":"SMTP","location":"email_service.py:135","message":"Email sent successfully","data":{"to_email":to_email},"timestamp":int(time.time()*1000)}) + '\n')
        except: pass
        # #endregion
        
        print(f"Email sent successfully to {to_email}")
        return True
    except Exception as e:
        # #region agent log
        try:
            with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
                f.write(json.dumps({"sessionId":"debug-session","runId":"run1","hypothesisId":"SMTP","location":"email_service.py:140","message":"SMTP error","data":{"error":str(e),"error_type":type(e).__name__,"port":smtp_port},"timestamp":int(time.time()*1000)}) + '\n')
        except: pass
        # #endregion
        
        print(f"Error sending email: {e}")
        import traceback
        traceback.print_exc()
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
    
    # Send email - simplest approach, let aiosmtplib handle TLS/SSL automatically
    try:
        # #region agent log
        import json, time
        try:
            with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
                f.write(json.dumps({"sessionId":"debug-session","runId":"run1","hypothesisId":"SMTP","location":"email_service.py:176","message":"Before SMTP send (error email)","data":{"port":smtp_port,"host":smtp_host},"timestamp":int(time.time()*1000)}) + '\n')
        except: pass
        # #endregion
        
        # Use aiosmtplib.send() - it automatically handles TLS/SSL based on port
        await aiosmtplib.send(
            message,
            hostname=smtp_host,
            port=smtp_port,
            username=smtp_user,
            password=smtp_password,
        )
        
        # #region agent log
        try:
            with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
                f.write(json.dumps({"sessionId":"debug-session","runId":"run1","hypothesisId":"SMTP","location":"email_service.py:212","message":"Error email sent successfully","data":{"to_email":to_email},"timestamp":int(time.time()*1000)}) + '\n')
        except: pass
        # #endregion
        
        print(f"Error email sent successfully to {to_email}")
        return True
    except Exception as e:
        # #region agent log
        try:
            with open(r'd:\Chris\Startups\your-story\.cursor\debug.log', 'a') as f:
                f.write(json.dumps({"sessionId":"debug-session","runId":"run1","hypothesisId":"SMTP","location":"email_service.py:217","message":"SMTP error (error email)","data":{"error":str(e),"error_type":type(e).__name__,"port":smtp_port},"timestamp":int(time.time()*1000)}) + '\n')
        except: pass
        # #endregion
        
        print(f"Error sending error email: {e}")
        import traceback
        traceback.print_exc()
        raise

