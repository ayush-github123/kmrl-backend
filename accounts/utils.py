"""
Utility functions for KMRL Accounts App
"""

import re
import hashlib
import random
import string
from django.conf import settings
from django.utils import timezone
from django.core.mail import send_mail
from django.template.loader import render_to_string
from .models import UserActivity


def get_client_ip(request):
    """
    Get client IP address from request
    """
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0].strip()
    else:
        ip = request.META.get('REMOTE_ADDR', '127.0.0.1')
    return ip


def get_user_agent(request):
    """
    Get user agent from request
    """
    return request.META.get('HTTP_USER_AGENT', '')[:500]  # Limit length


def generate_employee_id(department_code, sequence_number=None):
    """
    Generate employee ID based on department and sequence
    Format: DEPT-YYYY-NNNN
    """
    current_year = timezone.now().year
    
    if sequence_number is None:
        # Get next sequence number for the department and year
        from .models import User
        last_user = User.objects.filter(
            employee_id__startswith=f"{department_code}-{current_year}-"
        ).order_by('employee_id').last()
        
        if last_user:
            # Extract sequence number from last employee ID
            parts = last_user.employee_id.split('-')
            if len(parts) == 3:
                try:
                    sequence_number = int(parts[2]) + 1
                except ValueError:
                    sequence_number = 1
            else:
                sequence_number = 1
        else:
            sequence_number = 1
    
    return f"{department_code}-{current_year}-{sequence_number:04d}"


def validate_employee_id_format(employee_id):
    """
    Validate employee ID format
    """
    pattern = r'^[A-Z]{2,10}-\d{4}-\d{4}$'
    return bool(re.match(pattern, employee_id))


def generate_secure_password(length=12):
    """
    Generate a secure random password
    """
    # Ensure password has at least one character from each category
    lowercase = string.ascii_lowercase
    uppercase = string.ascii_uppercase
    digits = string.digits
    special = "!@#$%^&*"
    
    # Guarantee at least one from each category
    password = [
        random.choice(lowercase),
        random.choice(uppercase),
        random.choice(digits),
        random.choice(special)
    ]
    
    # Fill the rest randomly
    all_chars = lowercase + uppercase + digits + special
    for _ in range(length - 4):
        password.append(random.choice(all_chars))
    
    # Shuffle the password list
    random.shuffle(password)
    return ''.join(password)


def hash_sensitive_data(data):
    """
    Hash sensitive data for logging/audit purposes
    """
    return hashlib.sha256(str(data).encode()).hexdigest()[:16]


def log_user_activity(user, activity_type, description, affected_object_type=None, 
                     affected_object_id=None, request=None, additional_data=None):
    """
    Log user activity for audit trail
    """
    activity_data = {
        'user': user,
        'activity_type': activity_type,
        'activity_description': description,
        'affected_object_type': affected_object_type or '',
        'affected_object_id': affected_object_id or '',
        'additional_data': additional_data or {}
    }
    
    if request:
        activity_data.update({
            'ip_address': get_client_ip(request),
            'user_agent': get_user_agent(request)
        })
    else:
        activity_data.update({
            'ip_address': '127.0.0.1',
            'user_agent': 'System'
        })
    
    try:
        UserActivity.objects.create(**activity_data)
    except Exception as e:
        # Log the error but don't raise it to avoid breaking main functionality
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to log user activity: {e}")


def send_notification_email(user, subject, template_name, context=None, html_template=None):
    """
    Send notification email to user
    """
    if not user.receive_email_notifications or not user.email:
        return False
    
    context = context or {}
    context.update({
        'user': user,
        'site_name': getattr(settings, 'SITE_NAME', 'KMRL Train Induction System'),
        'site_url': getattr(settings, 'SITE_URL', 'https://kmrl.example.com')
    })
    
    try:
        # Render text message
        message = render_to_string(template_name, context)
        
        # Render HTML message if template provided
        html_message = None
        if html_template:
            html_message = render_to_string(html_template, context)
        
        send_mail(
            subject=f"KMRL - {subject}",
            message=message,
            html_message=html_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False
        )
        return True
        
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to send email to {user.email}: {e}")
        return False


def send_sms_notification(user, message):
    """
    Send SMS notification to user
    Placeholder implementation - integrate with your SMS provider
    """
    if not user.receive_sms_notifications or not user.phone_number:
        return False
    
    # TODO: Integrate with SMS provider (Twilio, AWS SNS, etc.)
    try:
        # Placeholder for SMS sending logic
        print(f"SMS to {user.phone_number}: {message}")
        return True
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to send SMS to {user.phone_number}: {e}")
        return False


def send_whatsapp_notification(user, message):
    """
    Send WhatsApp notification to user
    Placeholder implementation - integrate with WhatsApp Business API
    """
    if not user.receive_whatsapp_notifications or not user.phone_number:
        return False
    
    # TODO: Integrate with WhatsApp Business API
    try:
        # Placeholder for WhatsApp sending logic
        print(f"WhatsApp to {user.phone_number}: {message}")
        return True
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to send WhatsApp to {user.phone_number}: {e}")
        return False


def notify_user(user, subject, message, channels=None, email_template=None, html_template=None):
    """
    Send notification to user via multiple channels
    """
    if channels is None:
        channels = ['email']  # Default to email only
    
    results = {}
    
    if 'email' in channels:
        results['email'] = send_notification_email(
            user, subject, email_template or 'accounts/emails/notification.txt',
            {'message': message}, html_template
        )
    
    if 'sms' in channels:
        results['sms'] = send_sms_notification(user, f"{subject}: {message}")
    
    if 'whatsapp' in channels:
        results['whatsapp'] = send_whatsapp_notification(user, f"{subject}: {message}")
    
    return results


def get_user_permissions_summary(user):
    """
    Get comprehensive summary of user permissions
    """
    active_roles = user.get_active_roles()
    
    permissions = {
        'is_superuser': user.is_superuser,
        'is_staff': user.is_staff,
        'department': {
            'name': user.department.name,
            'code': user.department.code,
            'has_fitness_authority': user.department.has_fitness_authority,
            'can_approve_maintenance': user.department.can_approve_maintenance
        },
        'roles': [
            {
                'name': role.name,
                'code': role.code,
                'role_type': role.role_type,
                'permissions': {
                    'can_create_induction_plans': role.can_create_induction_plans,
                    'can_approve_induction_plans': role.can_approve_induction_plans,
                    'can_override_decisions': role.can_override_decisions,
                    'can_manage_maintenance': role.can_manage_maintenance,
                    'can_issue_certificates': role.can_issue_certificates,
                    'can_manage_branding': role.can_manage_branding,
                    'can_view_all_data': role.can_view_all_data,
                    'can_export_data': role.can_export_data,
                    'can_manage_users': role.can_manage_users,
                    'can_configure_system': role.can_configure_system
                }
            }
            for role in active_roles
        ]
    }
    
    # Aggregate permissions across all roles
    aggregated_permissions = {
        'can_create_induction_plans': any(role.can_create_induction_plans for role in active_roles),
        'can_approve_induction_plans': any(role.can_approve_induction_plans for role in active_roles),
        'can_override_decisions': any(role.can_override_decisions for role in active_roles),
        'can_manage_maintenance': any(role.can_manage_maintenance for role in active_roles),
        'can_issue_certificates': any(role.can_issue_certificates for role in active_roles),
        'can_manage_branding': any(role.can_manage_branding for role in active_roles),
        'can_view_all_data': any(role.can_view_all_data for role in active_roles),
        'can_export_data': any(role.can_export_data for role in active_roles),
        'can_manage_users': any(role.can_manage_users for role in active_roles),
        'can_configure_system': any(role.can_configure_system for role in active_roles)
    }
    
    permissions['aggregated_permissions'] = aggregated_permissions
    return permissions


def check_password_strength(password):
    """
    Check password strength and return feedback
    """
    feedback = []
    score = 0
    
    if len(password) >= 8:
        score += 1
    else:
        feedback.append("Password should be at least 8 characters long")
    
    if re.search(r'[a-z]', password):
        score += 1
    else:
        feedback.append("Password should contain lowercase letters")
    
    if re.search(r'[A-Z]', password):
        score += 1
    else:
        feedback.append("Password should contain uppercase letters")
    
    if re.search(r'\d', password):
        score += 1
    else:
        feedback.append("Password should contain numbers")
    
    if re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        score += 1
    else:
        feedback.append("Password should contain special characters")
    
    strength_levels = {
        0: 'Very Weak',
        1: 'Weak',
        2: 'Fair',
        3: 'Good',
        4: 'Strong',
        5: 'Very Strong'
    }
    
    return {
        'score': score,
        'max_score': 5,
        'strength': strength_levels.get(score, 'Unknown'),
        'feedback': feedback,
        'is_acceptable': score >= 3  # Minimum acceptable strength
    }


def format_user_display_name(user, format_type='full'):
    """
    Format user display name in various formats
    """
    formats = {
        'full': user.get_full_name(),
        'short': user.get_short_name(),
        'formal': f"{user.last_name}, {user.first_name}",
        'with_id': f"{user.get_full_name()} ({user.employee_id})",
        'with_dept': f"{user.get_full_name()} - {user.department.code}",
        'initials': f"{user.first_name[0]}.{user.last_name[0]}." if user.first_name and user.last_name else user.first_name or user.employee_id
    }
    
    return formats.get(format_type, formats['full'])


def cleanup_expired_sessions():
    """
    Clean up expired user sessions
    """
    from .models import UserSession
    
    # Consider sessions inactive after 24 hours without logout
    cutoff_time = timezone.now() - timezone.timedelta(hours=24)
    
    expired_sessions = UserSession.objects.filter(
        is_active=True,
        logout_time__isnull=True,
        login_time__lt=cutoff_time
    )
    
    count = expired_sessions.count()
    expired_sessions.update(
        is_active=False,
        logout_time=timezone.now()
    )
    
    return count


def cleanup_old_activities(days_to_keep=90):
    """
    Clean up old user activities to prevent database bloat
    """
    cutoff_date = timezone.now() - timezone.timedelta(days=days_to_keep)
    
    old_activities = UserActivity.objects.filter(created_at__lt=cutoff_date)
    count = old_activities.count()
    old_activities.delete()
    
    return count


def validate_phone_number(phone_number):
    """
    Validate phone number format
    """
    # Remove all non-digit characters
    digits_only = re.sub(r'\D', '', phone_number)
    
    # Check if it's a valid Indian mobile number
    if len(digits_only) == 10 and digits_only.startswith(('6', '7', '8', '9')):
        return f"+91{digits_only}"
    elif len(digits_only) == 12 and digits_only.startswith('91'):
        return f"+{digits_only}"
    elif len(digits_only) == 13 and digits_only.startswith('91') and phone_number.startswith('+'):
        return phone_number
    
    return None  # Invalid format