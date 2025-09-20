"""
Common utilities for KMRL Train Induction System
"""

import qrcode
import json
import hashlib
import uuid
from datetime import datetime, timedelta, date
from decimal import Decimal
from typing import Dict, List, Any, Optional
from io import BytesIO
import base64

from django.core.mail import send_mail, EmailMultiAlternatives
from django.conf import settings
from django.utils import timezone
from django.template.loader import render_to_string
from django.db.models import Q
from django.core.exceptions import ValidationError


def generate_qr_code(data: Dict[str, Any], size: int = 10, border: int = 4) -> str:
    """
    Generate QR code for certificate data
    
    Args:
        data: Dictionary containing data to encode
        size: Size of QR code (default: 10)
        border: Border size (default: 4)
    
    Returns:
        Base64 encoded QR code image
    """
    try:
        # Convert data to JSON string
        json_data = json.dumps(data, default=str)
        
        # Create QR code instance
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=size,
            border=border,
        )
        
        qr.add_data(json_data)
        qr.make(fit=True)
        
        # Create QR code image
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Convert to base64
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        img_str = base64.b64encode(buffered.getvalue()).decode()
        
        return f"data:image/png;base64,{img_str}"
    
    except Exception as e:
        print(f"Error generating QR code: {e}")
        return ""


def send_notification(notification_type: str, title: str, message: str, 
                     recipient_users: List = None, recipient_departments: List = None,
                     certificate=None, trainset=None, inspection_schedule=None,
                     priority: str = 'MEDIUM', channel: str = 'EMAIL',
                     additional_data: Dict = None) -> bool:
    """
    Send notification to users
    
    Args:
        notification_type: Type of notification
        title: Notification title
        message: Notification message
        recipient_users: List of user objects
        recipient_departments: List of department objects
        certificate: Related certificate object
        trainset: Related trainset object
        inspection_schedule: Related inspection schedule
        priority: Notification priority
        channel: Notification channel
        additional_data: Additional data dictionary
    
    Returns:
        Boolean indicating success
    """
    try:
        from fitness_certificate.models import CertificateNotification
        
        # Create notification record
        notification = CertificateNotification.objects.create(
            notification_type=notification_type,
            title=title,
            message=message,
            certificate=certificate,
            trainset=trainset,
            inspection_schedule=inspection_schedule,
            channel=channel,
            priority=priority,
            additional_data=additional_data or {}
        )
        
        # Add recipients
        if recipient_users:
            notification.recipient_users.set(recipient_users)
        
        if recipient_departments:
            notification.recipient_departments.set(recipient_departments)
        
        # Send based on channel
        if channel == 'EMAIL':
            return send_email_notification(notification)
        elif channel == 'SMS':
            return send_sms_notification(notification)
        elif channel == 'SYSTEM':
            # System notification is already created in database
            return True
        
        return True
    
    except Exception as e:
        print(f"Error sending notification: {e}")
        return False


def send_email_notification(notification) -> bool:
    """
    Send email notification
    
    Args:
        notification: CertificateNotification object
    
    Returns:
        Boolean indicating success
    """
    try:
        # Get recipient emails
        recipient_emails = []
        
        for user in notification.recipient_users.all():
            if user.email:
                recipient_emails.append(user.email)
        
        for department in notification.recipient_departments.all():
            # Get emails of users in department
            dept_users = department.users.filter(email__isnull=False).values_list('email', flat=True)
            recipient_emails.extend(dept_users)
        
        if not recipient_emails:
            return False
        
        # Remove duplicates
        recipient_emails = list(set(recipient_emails))
        
        # Create email content
        context = {
            'notification': notification,
            'title': notification.title,
            'message': notification.message,
            'timestamp': notification.sent_at,
        }
        
        # Render email template
        html_content = render_to_string('emails/notification.html', context)
        text_content = render_to_string('emails/notification.txt', context)
        
        # Send email
        msg = EmailMultiAlternatives(
            subject=notification.title,
            body=text_content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=recipient_emails
        )
        msg.attach_alternative(html_content, "text/html")
        
        msg.send()
        
        # Update notification status
        notification.delivery_status = 'SENT'
        notification.save()
        
        return True
    
    except Exception as e:
        print(f"Error sending email notification: {e}")
        notification.delivery_status = 'FAILED'
        notification.save()
        return False


def send_sms_notification(notification) -> bool:
    """
    Send SMS notification (placeholder implementation)
    
    Args:
        notification: CertificateNotification object
    
    Returns:
        Boolean indicating success
    """
    try:
        # Get recipient phone numbers
        recipient_phones = []
        
        for user in notification.recipient_users.all():
            if hasattr(user, 'phone_number') and user.phone_number:
                recipient_phones.append(user.phone_number)
        
        if not recipient_phones:
            return False
        
        # TODO: Implement actual SMS sending logic
        # This would integrate with SMS service provider
        
        # For now, just mark as sent
        notification.delivery_status = 'SENT'
        notification.save()
        
        return True
    
    except Exception as e:
        print(f"Error sending SMS notification: {e}")
        notification.delivery_status = 'FAILED'
        notification.save()
        return False
