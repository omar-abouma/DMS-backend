# apps/core/services.py

import random
import string
from datetime import timedelta, datetime
from django.conf import settings
from django.utils import timezone
from django.contrib.auth.hashers import make_password, check_password
from rest_framework_simplejwt.tokens import RefreshToken
from django.db.models import Q, Count, Sum

# Import IDCardService from the new file
from .id_card_services import IDCardService

# Import Zone models
from .models import (
    User, TraderProfile, AuthorityProfile, OTP, 
    InAppNotification, StaffTask, StaffMessage, 
    StaffActivityLog, StaffZone, SystemConfig,
    LevyCategory, PenaltyConfig, PaymentMode, DeclarationSettings,
    Zone, ZoneAssignmentLog  # ← ADDED Zone and ZoneAssignmentLog
)


class NotificationService:
    """Notification Service - SMS and Email with Gateway support (fallback to settings.py)"""
    
    @staticmethod
    def get_active_gateway(gateway_type):
        """Get active gateway from database"""
        try:
            from apps.management.models import Gateway
            gateway = Gateway.objects.filter(gateway_type=gateway_type, is_active=True).first()
            return gateway
        except:
            return None
    
    @staticmethod
    def send_sms(phone_number, message, recipient=None):
        """Send SMS - tries gateway first, then falls back to settings.py"""
        if not phone_number:
            return
        
        sms_sent = False
        
        # Try to use SMS gateway from database first
        try:
            sms_gateway = NotificationService.get_active_gateway('sms')
            
            if sms_gateway and sms_gateway.config.get('enabled', True):
                config = sms_gateway.config
                provider = config.get('provider', 'africastalking')
                
                if provider == 'africastalking':
                    import requests
                    api_key = config.get('api_key', '')
                    username = config.get('username', 'sandbox')
                    sender_id = config.get('sender_id', 'DMS')
                    
                    if api_key:
                        url = "https://api.africastalking.com/version1/messaging"
                        headers = {'ApiKey': api_key, 'Content-Type': 'application/x-www-form-urlencoded'}
                        data = {'username': username, 'to': phone_number, 'message': message, 'from': sender_id}
                        response = requests.post(url, headers=headers, data=data, timeout=5)
                        if response.status_code == 200:
                            sms_sent = True
                            print(f"SMS sent via gateway: {sms_gateway.name}")
                        else:
                            print(f"SMS gateway returned {response.status_code}, using fallback")
                    else:
                        print("SMS gateway has no API key, using fallback")
                else:
                    print(f"SMS provider {provider} not implemented, using fallback")
            else:
                print("No active SMS gateway found, using fallback")
        except Exception as e:
            print(f"SMS gateway error: {str(e)}")
        
        # Fallback to settings.py if gateway failed
        if not sms_sent:
            try:
                import requests
                api_key = getattr(settings, 'SMS_CONFIG', {}).get('API_KEY', '')
                username = getattr(settings, 'SMS_CONFIG', {}).get('USERNAME', 'sandbox')
                sender_id = getattr(settings, 'SMS_CONFIG', {}).get('SENDER_ID', 'DMS')
                
                if api_key:
                    url = "https://api.africastalking.com/version1/messaging"
                    headers = {'ApiKey': api_key, 'Content-Type': 'application/x-www-form-urlencoded'}
                    data = {'username': username, 'to': phone_number, 'message': message, 'from': sender_id}
                    response = requests.post(url, headers=headers, data=data, timeout=5)
                    print(f"SMS sent via settings.py: {response.status_code}")
                else:
                    print(f"[SMS - No API Key] To: {phone_number}, Message: {message}")
            except Exception as e:
                print(f"SMS fallback error: {str(e)}")
                print(f"[SMS] To: {phone_number}, Message: {message}")
        
        # Send email if recipient has email (original behavior)
        if recipient and hasattr(recipient, 'email') and recipient.email:
            NotificationService.send_email(recipient.email, "DMS Notification", message)
    
    @staticmethod
    def send_email(to_email, subject, plain_message, html_message=None):
        """Send email - tries gateway first, then falls back to settings.py"""
        if not to_email:
            return
        
        email_sent = False
        
        # Try to use email gateway from database first
        try:
            email_gateway = NotificationService.get_active_gateway('email')
            
            if email_gateway and email_gateway.config.get('enabled', True):
                config = email_gateway.config
                
                import smtplib
                from email.mime.text import MIMEText
                from email.mime.multipart import MIMEMultipart
                
                msg = MIMEMultipart('alternative')
                subject_prefix = config.get('subject_prefix', '[DMS] ')
                msg['Subject'] = f"{subject_prefix} {subject}"
                msg['From'] = config.get('from_email', settings.DEFAULT_FROM_EMAIL)
                msg['To'] = to_email
                
                msg.attach(MIMEText(plain_message, 'plain'))
                
                if html_message:
                    msg.attach(MIMEText(html_message, 'html'))
                
                host = config.get('host')
                port = config.get('port', 587)
                username = config.get('username')
                password = config.get('password')
                use_tls = config.get('use_tls', True)
                
                if host and username and password:
                    with smtplib.SMTP(host, port) as server:
                        if use_tls:
                            server.starttls()
                        server.login(username, password)
                        server.send_message(msg)
                    
                    email_sent = True
                    print(f"Email sent via gateway: {email_gateway.name}")
                else:
                    print("Email gateway config incomplete, using fallback")
            else:
                print("No active email gateway found, using fallback")
        except Exception as e:
            print(f"Email gateway error: {str(e)}")
        
        # Fallback to settings.py DEFAULT_FROM_EMAIL
        if not email_sent:
            try:
                from django.core.mail import send_mail
                send_mail(subject, plain_message, settings.DEFAULT_FROM_EMAIL, [to_email], 
                          fail_silently=False, html_message=html_message)
                print(f"Email sent via settings.py to {to_email}")
            except Exception as e:
                print(f"Email fallback error: {str(e)}")
    
    @staticmethod
    def send_bulk_sms(phone_numbers, message):
        """Send bulk SMS"""
        for phone in phone_numbers:
            NotificationService.send_sms(phone, message)
    
    @staticmethod
    def send_broadcast(message, recipient_list):
        """Send broadcast to multiple recipients"""
        for recipient in recipient_list:
            NotificationService.send_sms(recipient.phone_number, message, recipient=recipient.user)


class OTPService:
    """Service for OTP generation and verification"""
    
    @staticmethod
    def generate_otp(user, otp_type):
        otp_code = ''.join(random.choices(string.digits, k=6))
        expires_at = timezone.now() + timedelta(minutes=getattr(settings, 'OTP_EXPIRY_MINUTES', 5))
        
        otp = OTP.objects.create(
            user=user,
            otp_code=otp_code,
            otp_type=otp_type,
            expires_at=expires_at
        )
        return otp_code
    
    @staticmethod
    def send_login_otp(user, phone_number):
        otp_code = OTPService.generate_otp(user, 'login')
        message = f"Your DMS login OTP is: {otp_code}. Valid for {getattr(settings, 'OTP_EXPIRY_MINUTES', 5)} minutes."
        NotificationService.send_sms(phone_number, message, recipient=user)
        return otp_code
    
    @staticmethod
    def send_reset_pin_otp(user, phone_number):
        otp_code = OTPService.generate_otp(user, 'reset_pin')
        message = f"Your DMS PIN reset OTP is: {otp_code}. Valid for {getattr(settings, 'OTP_EXPIRY_MINUTES', 5)} minutes."
        NotificationService.send_sms(phone_number, message, recipient=user)
        return otp_code
    
    @staticmethod
    def verify_otp(user, otp_code, otp_type):
        try:
            otp = OTP.objects.filter(
                user=user,
                otp_code=otp_code,
                otp_type=otp_type,
                is_used=False,
                expires_at__gt=timezone.now()
            ).latest('created_at')
            
            otp.is_used = True
            otp.save()
            return True, "OTP verified successfully"
        except OTP.DoesNotExist:
            return False, "Invalid or expired OTP"


class AuthService:
    """Authentication Service"""
    
    @staticmethod
    def generate_trader_id():
        """Generate unique trader ID"""
        import random
        from datetime import datetime
        
        while True:
            number = random.randint(10000, 99999)
            year = datetime.now().strftime('%y')
            trader_id = f"DML-{number}-{year}"
            if not TraderProfile.objects.filter(trader_id_code=trader_id).exists():
                return trader_id
    
    @staticmethod
    def get_daily_minimum(category):
        """Get daily minimum levy for category"""
        levy_rules = getattr(settings, 'LEVY_CATEGORIES', {})
        return levy_rules.get(category, {}).get('daily_minimum', 500)
    
    @staticmethod
    def calculate_category(sales_amount, business_type, physical_setup):
        sales = float(sales_amount)
        
        if sales <= 150000:
            return 'A'
        elif sales <= 300000:
            if business_type == 'machiga' or physical_setup == 'makeshift':
                return 'A'
            else:
                return 'B'
        elif sales <= 900000:
            return 'B'
        else:
            return 'C'
    
    @staticmethod
    def register_trader(data, registration_method='self'):
        """Register a new trader with AUTO-GENERATED ID CARD and ZONE ASSIGNMENT"""
        hashed_pin = make_password(data['pin'])
        username = data['phone_number']
        
        user = User.objects.create(
            username=username,
            phone_number=data['phone_number'],
            email=data.get('email', ''),
            full_name=data['full_name'],
            user_type='trader',
            is_active=True
        )
        user.password = hashed_pin
        user.save()
        
        if data.get('photo'):
            user.photo = data['photo']
            user.save()
        
        trader_id = AuthService.generate_trader_id()
        
        if data.get('category'):
            category = data['category']
        else:
            category = AuthService.calculate_category(
                data['estimated_sales'],
                data['business_type'],
                data['physical_setup']
            )
        
        # ===== NEW: Auto-assign zone based on location =====
        location = data.get('location', '')
        assigned_zone = ZoneService.assign_zone_to_trader(location)
        
        trader = TraderProfile.objects.create(
            user=user,
            trader_id_code=trader_id,
            business_type=data['business_type'],
            physical_setup=data['physical_setup'],
            estimated_sales=data['estimated_sales'],
            location=location,
            category=category,
            registration_method=registration_method,
            assigned_zone=assigned_zone  # Auto-assigned zone
        )
        
        # ===== NEW: Log zone assignment =====
        if assigned_zone:
            ZoneAssignmentLog.objects.create(
                trader=trader,
                old_zone=None,
                new_zone=assigned_zone,
                assigned_by=None,
                assignment_method='auto',
                reason=f"Auto-assigned from location: {location}",
                location_used=location
            )
            
            # Update zone count
            zone_obj = ZoneService.get_zone_by_name(assigned_zone)
            if zone_obj:
                zone_obj.update_counts()
            
            # Create alert if default zone was used (no match found)
            if not ZoneService.is_location_in_any_zone(location):
                ZoneService.create_zone_review_alert(trader, location, None)
        
        try:
            IDCardService.generate_id_card(trader.id)
        except Exception as e:
            print(f"ID Card generation error: {e}")
        
        AuthService.send_welcome_notification(trader, data['pin'])
        return trader
    
    @staticmethod
    def register_trader_assisted(data, authority_id):
        """Register trader with assistance - also auto-generates ID card and assigns zone"""
        hashed_pin = make_password(data['pin'])
        username = data['phone_number']
        
        user = User.objects.create(
            username=username,
            phone_number=data['phone_number'],
            email=data.get('email', ''),
            full_name=data['full_name'],
            user_type='trader',
            is_active=True
        )
        user.password = hashed_pin
        user.save()
        
        if data.get('photo'):
            user.photo = data['photo']
            user.save()
        
        trader_id = AuthService.generate_trader_id()
        
        if data.get('category'):
            category = data['category']
        else:
            category = AuthService.calculate_category(
                data['estimated_sales'],
                data['business_type'],
                data['physical_setup']
            )
        
        try:
            authority = AuthorityProfile.objects.get(id=authority_id)
        except AuthorityProfile.DoesNotExist:
            authority = None
        
        # ===== NEW: Auto-assign zone based on location =====
        location = data.get('location', '')
        assigned_zone = ZoneService.assign_zone_to_trader(location)
        
        # If authority has a zone, use it as fallback
        if not assigned_zone and authority and authority.assigned_zone:
            assigned_zone = authority.assigned_zone
        
        trader = TraderProfile.objects.create(
            user=user,
            trader_id_code=trader_id,
            business_type=data['business_type'],
            physical_setup=data['physical_setup'],
            estimated_sales=data['estimated_sales'],
            location=location,
            category=category,
            registration_method='assisted',
            registered_by=authority,
            assigned_zone=assigned_zone
        )
        
        # ===== NEW: Log zone assignment =====
        if assigned_zone:
            ZoneAssignmentLog.objects.create(
                trader=trader,
                old_zone=None,
                new_zone=assigned_zone,
                assigned_by=authority,
                assignment_method='auto',
                reason=f"Assisted registration from location: {location}",
                location_used=location
            )
            
            # Update zone count
            zone_obj = ZoneService.get_zone_by_name(assigned_zone)
            if zone_obj:
                zone_obj.update_counts()
            
            # Create alert if default zone was used (no match found)
            if not ZoneService.is_location_in_any_zone(location):
                ZoneService.create_zone_review_alert(trader, location, authority)
        
        try:
            IDCardService.generate_id_card(trader.id)
        except Exception as e:
            print(f"ID Card generation error: {e}")
        
        AuthService.send_welcome_notification(trader, data['pin'])
        return trader
    
    @staticmethod
    def send_welcome_notification(trader, pin):
        message = f"Welcome {trader.user.full_name}! Trader ID: {trader.trader_id_code}. Category: {trader.category}. Daily Levy: {AuthService.get_daily_minimum(trader.category)} TZS. PIN: {pin}"
        NotificationService.send_sms(trader.user.phone_number, message, recipient=trader.user)
        
        InAppNotification.objects.create(
            recipient_type='trader',
            recipient_id=trader.id,
            title='Welcome to DMS!',
            message=f'Welcome {trader.user.full_name}! Your account has been created.',
            notification_type='success',
            action_url='/dashboard'
        )
    
    @staticmethod
    def verify_pin(user, pin):
        return check_password(pin, user.password)
    
    @staticmethod
    def change_pin(user, old_pin, new_pin):
        if not AuthService.verify_pin(user, old_pin):
            return False, "Current PIN is incorrect"
        
        user.password = make_password(new_pin)
        user.save()
        return True, "PIN changed successfully"
    
    @staticmethod
    def get_tokens_for_user(user):
        refresh = RefreshToken.for_user(user)
        refresh['user_id'] = user.id
        refresh['user_type'] = user.user_type
        return {
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        }
    
    @staticmethod
    def get_user_by_identifier(identifier):
        try:
            return User.objects.get(phone_number=identifier)
        except User.DoesNotExist:
            pass
        try:
            return User.objects.get(email=identifier)
        except User.DoesNotExist:
            pass
        return None


class TraderService:
    """Trader Service"""
    
    @staticmethod
    def get_today_levy(category):
        levy_rules = getattr(settings, 'LEVY_CATEGORIES', {})
        return levy_rules.get(category, {}).get('daily_minimum', 500)
    
    @staticmethod
    def generate_trader_id():
        return AuthService.generate_trader_id()
    
    @staticmethod
    def get_dashboard_data(trader_id):
        trader = TraderProfile.objects.select_related('user').get(id=trader_id)
        
        notifications = InAppNotification.objects.filter(
            recipient_type='trader',
            recipient_id=trader_id
        )[:10]
        
        today_levy = TraderService.get_today_levy(trader.category)
        
        return {
            'trader': {
                'id': trader.trader_id_code,
                'full_name': trader.user.full_name,
                'phone_number': trader.user.phone_number,
                'email': trader.user.email,
                'category': trader.category,
                'daily_minimum': today_levy,
                'payment_mode': trader.payment_mode,
                'status': trader.status,
                'photo_url': trader.user.photo.url if trader.user.photo else None,
                'assigned_zone': trader.assigned_zone  # Added zone
            },
            'today_levy': today_levy,
            'recent_notifications': [
                {
                    'id': n.id,
                    'title': n.title,
                    'message': n.message,
                    'is_read': n.is_read,
                    'created_at': n.created_at
                } for n in notifications
            ]
        }
    
    @staticmethod
    def update_profile(trader_id, data):
        trader = TraderProfile.objects.get(id=trader_id)
        
        updatable_fields = ['business_type', 'physical_setup', 'estimated_sales', 'location', 'receive_reminders']
        
        for field in updatable_fields:
            if field in data:
                setattr(trader, field, data[field])
        
        trader.save()
        
        if 'photo' in data and data['photo']:
            trader.user.photo = data['photo']
            trader.user.save()
        
        return trader


# ============================================================================
# PERMISSION SERVICE
# ============================================================================

class PermissionService:
    """Flexible Permission Service"""
    
    @staticmethod
    def get_all_permissions():
        return [
            {'id': 'P001', 'name': 'Verify Payments', 'category': 'Enforcement', 'description': 'Scan trader QR code to verify payment status'},
            {'id': 'P002', 'name': 'View Enforcement List', 'category': 'Enforcement', 'description': 'See non-compliant traders in assigned zone'},
            {'id': 'P003', 'name': 'Set Levy Rules', 'category': 'Configuration', 'description': 'Configure categories, percentages, minimums'},
            {'id': 'P004', 'name': 'Generate Reports', 'category': 'Reporting', 'description': 'Create revenue, compliance, trader reports'},
            {'id': 'P005', 'name': 'Manage Location QR Codes', 'category': 'Registration', 'description': 'Generate and manage QR codes for registration points'},
            {'id': 'P006', 'name': 'View Dashboard', 'category': 'General', 'description': 'Access real-time dashboard'},
            {'id': 'P007', 'name': 'Manage Appeals', 'category': 'Customer Service', 'description': 'Review and resolve trader appeals'},
            {'id': 'P008', 'name': 'Set Payment Mode', 'category': 'Trader Management', 'description': 'Change trader payment mode (daily/monthly)'},
            {'id': 'P009', 'name': 'Override System', 'category': 'Administration', 'description': 'Override in exceptional cases'},
            {'id': 'P010', 'name': 'View Audit Logs', 'category': 'Administration', 'description': 'See all system actions'},
            {'id': 'P011', 'name': 'Manage Traders', 'category': 'Trader Management', 'description': 'Edit, suspend, activate traders'},
            {'id': 'P012', 'name': 'Register Traders', 'category': 'Registration', 'description': 'Assist traders with registration'},
            {'id': 'P013', 'name': 'Print ID Cards', 'category': 'Registration', 'description': 'Generate and print trader ID cards'},
            {'id': 'P014', 'name': 'Manage News', 'category': 'Communication', 'description': 'Create, edit, publish news'},
            {'id': 'P015', 'name': 'View Staff Activities', 'category': 'Supervision', 'description': 'See what other staff are doing'},
            {'id': 'P016', 'name': 'Assign Tasks', 'category': 'Supervision', 'description': 'Assign tasks to other staff'},
            {'id': 'P017', 'name': 'Manage Staff', 'category': 'Administration', 'description': 'Register, edit, deactivate staff'},
            {'id': 'P018', 'name': 'View All Data', 'category': 'Supervision', 'description': 'Access all system data across zones'},
            {'id': 'P019', 'name': 'Export Data', 'category': 'Reporting', 'description': 'Export reports and data'},
            {'id': 'P020', 'name': 'System Configuration', 'category': 'Administration', 'description': 'Change system settings'},
        ]
    
    @staticmethod
    def has_permission(staff, permission_id):
        if not staff or not staff.is_active:
            return False
        return permission_id in staff.permissions
    
    @staticmethod
    def get_staff_by_permission(permission_id):
        return AuthorityProfile.objects.filter(permissions__contains=[permission_id], is_active=True)
    
    @staticmethod
    def get_permissions_by_category():
        permissions = PermissionService.get_all_permissions()
        categories = {}
        for perm in permissions:
            cat = perm['category']
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(perm)
        return categories


# ============================================================================
# STAFF COMMUNICATION SERVICE
# ============================================================================

class StaffCommunicationService:
    """Service for staff internal communication"""
    
    @staticmethod
    def log_activity(staff, action_type, action_description, affected_entity='', affected_id=None, ip_address=''):
        if not staff:
            return None
        
        if affected_entity is None:
            affected_entity = ''
        
        return StaffActivityLog.objects.create(
            staff=staff,
            action_type=action_type,
            action_description=action_description,
            affected_entity=affected_entity,
            affected_id=affected_id,
            ip_address=ip_address or '',
            user_agent=''
        )
    
    @staticmethod
    def send_message(sender, receiver_id=None, receiver_role=None, receiver_zone=None, 
                     message_type='direct', subject='', message_body='', is_urgent=False):
        receiver = None
        if receiver_id:
            try:
                receiver = AuthorityProfile.objects.get(id=receiver_id)
            except AuthorityProfile.DoesNotExist:
                pass
        
        staff_message = StaffMessage.objects.create(
            sender=sender,
            receiver=receiver,
            receiver_role=receiver_role,
            receiver_zone=receiver_zone,
            message_type=message_type,
            subject=subject,
            message=message_body,
            is_urgent=is_urgent
        )
        
        if is_urgent and receiver and receiver.phone_number:
            NotificationService.send_sms(
                receiver.phone_number,
                f"URGENT: {subject} from {sender.full_name}",
                recipient=receiver.user
            )
        
        return staff_message
    
    @staticmethod
    def get_unread_count(staff):
        return StaffMessage.objects.filter(
            Q(receiver=staff) | Q(receiver_role=staff.role_title) | Q(receiver_zone=staff.assigned_zone),
            is_read=False
        ).count()
    
    @staticmethod
    def assign_task(assigned_by, assigned_to_id, title, description, due_date, priority='medium', notes=''):
        try:
            assigned_to = AuthorityProfile.objects.get(id=assigned_to_id)
        except AuthorityProfile.DoesNotExist:
            return None, "Assigned staff not found"
        
        task = StaffTask.objects.create(
            title=title,
            description=description,
            assigned_to=assigned_to,
            assigned_by=assigned_by,
            priority=priority,
            due_date=due_date,
            notes=notes
        )
        
        NotificationService.send_sms(
            assigned_to.phone_number,
            f"New task assigned: {title}. Due: {due_date}",
            recipient=assigned_to.user
        )
        
        StaffCommunicationService.log_activity(
            staff=assigned_by,
            action_type='create',
            action_description=f'Assigned task "{title}" to {assigned_to.full_name}',
            affected_entity='StaffTask',
            affected_id=task.id
        )
        
        return task, "Task created successfully"
    
    @staticmethod
    def get_staff_dashboard(staff):
        tasks = StaffTask.objects.filter(assigned_to=staff)
        
        tasks_summary = {
            'total': tasks.count(),
            'pending': tasks.filter(status='pending').count(),
            'in_progress': tasks.filter(status='in_progress').count(),
            'overdue': tasks.filter(status__in=['pending', 'in_progress'], due_date__lt=timezone.now()).count(),
            'completed': tasks.filter(status='completed').count()
        }
        
        unread_messages = StaffMessage.objects.filter(
            Q(receiver=staff) | Q(receiver_role=staff.role_title) | Q(receiver_zone=staff.assigned_zone),
            is_read=False
        ).count()
        
        recent_activities = StaffActivityLog.objects.filter(
            staff__assigned_zone=staff.assigned_zone
        ).order_by('-created_at')[:10]
        
        zone_stats = {}
        if staff.assigned_zone:
            traders = TraderProfile.objects.filter(assigned_zone=staff.assigned_zone)
            zone_stats = {
                'total_traders': traders.count(),
                'active_traders': traders.filter(status='active').count(),
                'suspended_traders': traders.filter(status='suspended').count()
            }
        
        return {
            'tasks_summary': tasks_summary,
            'unread_messages': unread_messages,
            'recent_activities': [
                {
                    'staff_name': a.staff.full_name,
                    'action': a.action_description,
                    'time': a.created_at
                } for a in recent_activities
            ],
            'zone_stats': zone_stats
        }


# ============================================================================
# STAFF ZONE SERVICE (Legacy - kept for backward compatibility)
# ============================================================================

class StaffZoneService:
    """Service for zone management (Legacy)"""
    
    @staticmethod
    def get_all_zones():
        return StaffZone.objects.filter(is_active=True)
    
    @staticmethod
    def get_zone_by_code(code):
        try:
            return StaffZone.objects.get(code=code, is_active=True)
        except StaffZone.DoesNotExist:
            return None
    
    @staticmethod
    def get_staff_by_zone(zone_name):
        return AuthorityProfile.objects.filter(assigned_zone=zone_name, is_active=True)
    
    @staticmethod
    def get_zone_statistics(zone_name):
        traders = TraderProfile.objects.filter(assigned_zone=zone_name)
        staff_count = AuthorityProfile.objects.filter(assigned_zone=zone_name, is_active=True).count()
        
        from apps.trading.models import Payment
        payments = Payment.objects.filter(trader__assigned_zone=zone_name, status='completed')
        total_collected = payments.aggregate(total=Sum('amount'))['total'] or 0
        
        return {
            'zone_name': zone_name,
            'total_traders': traders.count(),
            'active_traders': traders.filter(status='active').count(),
            'suspended_traders': traders.filter(status='suspended').count(),
            'staff_count': staff_count,
            'total_collected': total_collected
        }


# ============================================================================
# SYSTEM CONFIG SERVICE
# ============================================================================

class SystemConfigService:
    """Service for system configuration management"""
    
    @staticmethod
    def get_config(key, default=None):
        try:
            config = SystemConfig.objects.get(config_key=key, is_active=True)
            return config.config_value
        except SystemConfig.DoesNotExist:
            return default
    
    @staticmethod
    def set_config(key, value, description='', updated_by=None):
        defaults = {
            'config_value': value,
            'description': description,
            'updated_by': updated_by,
            'is_active': True
        }
        config, created = SystemConfig.objects.update_or_create(
            config_key=key,
            defaults=defaults
        )
        return config


# ============================================================================
# AUTOMATED ENFORCEMENT SERVICE
# ============================================================================

class AutomatedEnforcementService:
    """Service for automated enforcement list generation"""
    
    @staticmethod
    def generate_enforcement_list(zone=None):
        from apps.trading.models import Declaration
        
        overdue_filter = Q(payment_status='pending') | Q(payment_status='overdue')
        if zone:
            overdue_filter &= Q(trader__assigned_zone=zone)
        
        overdue_traders = Declaration.objects.filter(
            overdue_filter,
            calculated_levy__gt=0
        ).select_related('trader').distinct('trader_id')
        
        enforcement_list = []
        for declaration in overdue_traders:
            days_overdue = (timezone.now().date() - declaration.declared_date).days
            if days_overdue > 7:
                enforcement_list.append({
                    'trader_id': declaration.trader.trader_id_code,
                    'trader_name': declaration.trader.user.full_name,
                    'phone_number': declaration.trader.user.phone_number,
                    'zone': declaration.trader.assigned_zone,
                    'days_overdue': days_overdue,
                    'amount_due': declaration.calculated_levy,
                    'category': declaration.trader.category
                })
        
        return enforcement_list
    
    @staticmethod
    def send_reminders():
        from apps.trading.models import Declaration
        
        three_days_ago = timezone.now().date() - timedelta(days=3)
        seven_days_ago = timezone.now().date() - timedelta(days=7)
        
        reminders_sent = []
        
        three_day_overdue = Declaration.objects.filter(
            declared_date=three_days_ago,
            payment_status='pending'
        )
        for decl in three_day_overdue:
            NotificationService.send_sms(
                decl.trader.user.phone_number,
                f"REMINDER: Your levy of {decl.calculated_levy} TZS is due in 3 days.",
                recipient=decl.trader.user
            )
            reminders_sent.append({'trader': decl.trader.trader_id_code, 'days': 3})
        
        seven_day_overdue = Declaration.objects.filter(
            declared_date=seven_days_ago,
            payment_status='pending'
        )
        for decl in seven_day_overdue:
            penalty = decl.calculated_levy * 0.1
            NotificationService.send_sms(
                decl.trader.user.phone_number,
                f"URGENT: Your levy of {decl.calculated_levy} TZS is overdue. Penalty of {penalty} TZS will be added in 7 days.",
                recipient=decl.trader.user
            )
            reminders_sent.append({'trader': decl.trader.trader_id_code, 'days': 7})
        
        return reminders_sent


# ============================================================================
# LEVY CATEGORY SERVICE
# ============================================================================

class LevyCategoryService:
    """Service for managing levy categories"""
    
    @staticmethod
    def get_all_categories():
        return LevyCategory.objects.filter(is_active=True)
    
    @staticmethod
    def get_category_by_code(code):
        try:
            return LevyCategory.objects.get(code=code.upper())
        except LevyCategory.DoesNotExist:
            return None
    
    @staticmethod
    def create_category(data, created_by):
        category = LevyCategory.objects.create(
            code=data['code'].upper(),
            name=data['name'],
            percentage=data['percentage'],
            daily_minimum=data['daily_minimum'],
            min_daily_sales=data.get('min_daily_sales'),
            max_daily_sales=data.get('max_daily_sales'),
            description=data.get('description', ''),
            display_order=data.get('display_order', 0),
            color=data.get('color', '#1A5F7A'),
            created_by=created_by
        )
        
        PenaltyConfig.objects.create(
            category=category,
            penalty_type='percentage',
            penalty_value=10,
            min_penalty=0,
            max_penalty=None,
            updated_by=created_by
        )
        
        return category
    
    @staticmethod
    def update_category(category, data):
        for key, value in data.items():
            if key != 'code':
                setattr(category, key, value)
        category.save()
        return category
    
    @staticmethod
    def delete_category(category):
        if TraderProfile.objects.filter(category=category.code).exists():
            return False, "Cannot delete category with assigned traders"
        category.delete()
        return True, "Category deleted successfully"
    
    @staticmethod
    def toggle_category_status(category):
        category.is_active = not category.is_active
        category.save()
        return category


# ============================================================================
# PENALTY CONFIG SERVICE
# ============================================================================

class PenaltyConfigService:
    """Service for managing penalty configurations"""
    
    @staticmethod
    def get_penalty_for_category(category):
        try:
            return PenaltyConfig.objects.get(category=category)
        except PenaltyConfig.DoesNotExist:
            return None
    
    @staticmethod
    def update_penalty_config(penalty, data, updated_by):
        penalty.penalty_type = data['penalty_type']
        penalty.penalty_value = data['penalty_value']
        penalty.min_penalty = data.get('min_penalty', 0)
        penalty.max_penalty = data.get('max_penalty')
        penalty.updated_by = updated_by
        penalty.save()
        return penalty


# ============================================================================
# PAYMENT MODE SERVICE
# ============================================================================

class PaymentModeService:
    """Service for managing payment modes"""
    
    @staticmethod
    def get_all_modes():
        return PaymentMode.objects.filter(is_active=True)
    
    @staticmethod
    def get_default_mode():
        try:
            return PaymentMode.objects.get(is_default=True, is_active=True)
        except PaymentMode.DoesNotExist:
            return None
    
    @staticmethod
    def get_mode_by_code(code):
        try:
            return PaymentMode.objects.get(code=code)
        except PaymentMode.DoesNotExist:
            return None
    
    @staticmethod
    def create_mode(data, created_by):
        if data.get('is_default'):
            PaymentMode.objects.filter(is_default=True).update(is_default=False)
        
        mode = PaymentMode.objects.create(
            code=data['code'],
            name=data['name'],
            description=data.get('description', ''),
            interval_days=data.get('interval_days'),
            is_default=data.get('is_default', False),
            allow_switch=data.get('allow_switch', True),
            display_order=data.get('display_order', 0),
            created_by=created_by
        )
        return mode
    
    @staticmethod
    def update_mode(mode, data):
        if data.get('is_default'):
            PaymentMode.objects.filter(is_default=True).exclude(id=mode.id).update(is_default=False)
        
        for key, value in data.items():
            setattr(mode, key, value)
        mode.save()
        return mode
    
    @staticmethod
    def delete_mode(mode):
        if mode.is_default:
            return False, "Cannot delete default payment mode"
        mode.delete()
        return True, "Payment mode deleted successfully"


# ============================================================================
# DECLARATION SETTINGS SERVICE
# ============================================================================

class DeclarationSettingsService:
    """Service for managing declaration settings"""
    
    @staticmethod
    def get_settings():
        settings = DeclarationSettings.objects.first()
        if not settings:
            settings = DeclarationSettings.objects.create()
        return settings
    
    @staticmethod
    def update_settings(data, updated_by):
        settings = DeclarationSettingsService.get_settings()
        
        if 'start_day' in data:
            settings.start_day = data['start_day']
        if 'end_day' in data:
            settings.end_day = data['end_day']
        if 'grace_days' in data:
            settings.grace_days = data['grace_days']
        if 'allow_late_declaration' in data:
            settings.allow_late_declaration = data['allow_late_declaration']
        
        settings.updated_by = updated_by
        settings.save()
        return settings
    
    @staticmethod
    def is_declaration_period():
        settings = DeclarationSettingsService.get_settings()
        current_day = timezone.now().day
        return settings.start_day <= current_day <= settings.end_day


# ============================================================================
# ZONE SERVICE - Auto-assign zones based on location
# ============================================================================

class ZoneService:
    """
    Service for zone assignment and management.
    Auto-assigns zones based on trader location.
    
    Features:
    - Auto-assign zone from location string
    - Default zone (Zone A) for unknown locations
    - Bulk assignment for existing traders
    - Zone correction by supervisor
    - Zone statistics
    """
    
    @staticmethod
    def get_default_zone():
        """
        Get the default zone (marked as default or Zone A).
        
        Returns:
            Zone: Default zone object or None
        """
        try:
            # First try to get the zone marked as default
            default_zone = Zone.objects.filter(is_default=True, is_active=True).first()
            if default_zone:
                return default_zone
            
            # Fallback to Zone A by name
            zone_a = Zone.objects.filter(name__iexact='Zone A', is_active=True).first()
            if zone_a:
                return zone_a
            
            # Last resort: get any active zone
            return Zone.objects.filter(is_active=True).first()
        except Zone.DoesNotExist:
            return None
    
    @staticmethod
    def assign_zone_to_trader(location):
        """
        Automatically assign a zone based on trader's location (street/area).
        
        Args:
            location (str): The location/street name entered by trader
            
        Returns:
            str: Zone name or None if no match found (will use default)
        """
        if not location:
            return None
        
        location_lower = location.lower().strip()
        
        # Get all active zones
        zones = Zone.objects.filter(is_active=True)
        
        if not zones.exists():
            return None
        
        # ====== STEP 1: Try exact match ======
        # Check if any covered area is in the location or location is in the area
        for zone in zones:
            if zone.is_location_in_zone(location):
                return zone.name
        
        # ====== STEP 2: Try partial matching ======
        # Split location into words and check against covered areas
        location_words = [w.strip() for w in location_lower.split() if len(w.strip()) > 2]
        
        for zone in zones:
            for area in zone.covered_areas or []:
                if not area:
                    continue
                area_lower = area.lower().strip()
                area_words = [w.strip() for w in area_lower.split() if len(w.strip()) > 2]
                
                # Check if any word matches
                for lw in location_words:
                    for aw in area_words:
                        if lw == aw or lw in aw or aw in lw:
                            return zone.name
        
        # ====== STEP 3: Default Zone ======
        # No match found - return default zone
        default_zone = ZoneService.get_default_zone()
        if default_zone:
            return default_zone.name
        
        return None
    
    @staticmethod
    def get_zone_by_location(location):
        """
        Get zone object for a given location.
        
        Args:
            location (str): The location/street name
            
        Returns:
            Zone: Zone object or None
        """
        zone_name = ZoneService.assign_zone_to_trader(location)
        if zone_name:
            try:
                return Zone.objects.get(name=zone_name)
            except Zone.DoesNotExist:
                pass
        return None
    
    @staticmethod
    def get_zone_by_name(zone_name):
        """Get zone by name"""
        if not zone_name:
            return None
        try:
            return Zone.objects.get(name=zone_name)
        except Zone.DoesNotExist:
            return None
    
    @staticmethod
    def get_zones_with_stats():
        """Get all active zones with statistics"""
        zones = Zone.objects.filter(is_active=True).order_by('display_order', 'name')
        result = []
        for zone in zones:
            result.append({
                'zone': zone,
                'traders_count': TraderProfile.objects.filter(assigned_zone=zone.name).count(),
                'staff_count': AuthorityProfile.objects.filter(assigned_zone=zone.name).count(),
                'active_traders': TraderProfile.objects.filter(
                    assigned_zone=zone.name, 
                    status='active'
                ).count()
            })
        return result
    
    @staticmethod
    def get_traders_by_zone(zone_name):
        """Get all traders in a specific zone"""
        return TraderProfile.objects.filter(assigned_zone=zone_name)
    
    @staticmethod
    def get_traders_by_zone_queryset(zone_name):
        """
        Get filtered queryset of traders in a zone.
        Used for API filtering based on staff's assigned zone.
        
        Args:
            zone_name: Zone name or 'all' for all zones
            
        Returns:
            QuerySet: Filtered TraderProfile queryset
        """
        if zone_name and zone_name != 'all':
            return TraderProfile.objects.filter(assigned_zone=zone_name)
        return TraderProfile.objects.all()
    
    @staticmethod
    def get_zone_statistics(zone_name):
        """
        Get statistics for a specific zone.
        
        Args:
            zone_name (str): Name of the zone
            
        Returns:
            dict: {
                zone_name, total_traders, active_traders, suspended_traders,
                inactive_traders, categories, payment_modes
            }
        """
        traders = TraderProfile.objects.filter(assigned_zone=zone_name)
        
        return {
            'zone_name': zone_name,
            'total_traders': traders.count(),
            'active_traders': traders.filter(status='active').count(),
            'suspended_traders': traders.filter(status='suspended').count(),
            'inactive_traders': traders.filter(status='inactive').count(),
            'categories': {
                'A': traders.filter(category='A').count(),
                'B': traders.filter(category='B').count(),
                'C': traders.filter(category='C').count()
            },
            'payment_modes': {
                'daily': traders.filter(payment_mode='daily').count(),
                'monthly': traders.filter(payment_mode='monthly').count()
            }
        }
    
    @staticmethod
    def get_all_zone_statistics():
        """Get statistics for all active zones"""
        zones = Zone.objects.filter(is_active=True)
        stats = {}
        for zone in zones:
            stats[zone.name] = ZoneService.get_zone_statistics(zone.name)
        return stats
    
    @staticmethod
    def assign_or_update_zone(trader, location=None, assigned_by=None, method='auto', reason=''):
        """
        Assign or update a trader's zone based on location.
        
        Args:
            trader: TraderProfile instance
            location (str): Optional location override
            assigned_by: AuthorityProfile who assigned (for logging)
            method (str): 'auto', 'manual', 'bulk', 'default', 'correction'
            reason (str): Reason for the assignment
            
        Returns:
            str: New zone name or None
        """
        if location is None:
            location = trader.location
        
        new_zone = ZoneService.assign_zone_to_trader(location)
        
        if new_zone and trader.assigned_zone != new_zone:
            old_zone = trader.assigned_zone
            trader.assigned_zone = new_zone
            trader.save(update_fields=['assigned_zone', 'updated_at'])
            
            # Log the assignment
            ZoneAssignmentLog.objects.create(
                trader=trader,
                old_zone=old_zone,
                new_zone=new_zone,
                assigned_by=assigned_by,
                assignment_method=method,
                reason=reason,
                location_used=location
            )
            
            # Update zone counts
            if old_zone:
                old_zone_obj = ZoneService.get_zone_by_name(old_zone)
                if old_zone_obj:
                    old_zone_obj.update_counts()
            
            new_zone_obj = ZoneService.get_zone_by_name(new_zone)
            if new_zone_obj:
                new_zone_obj.update_counts()
            
            # Create alert if this was a default assignment (no match found)
            if method == 'default' or (method == 'auto' and not ZoneService.is_location_in_any_zone(location)):
                ZoneService.create_zone_review_alert(trader, location, assigned_by)
            
            return new_zone
        
        return trader.assigned_zone
    
    @staticmethod
    def is_location_in_any_zone(location):
        """
        Check if a location matches any zone.
        
        Args:
            location (str): The location to check
            
        Returns:
            bool: True if the location matches any zone
        """
        if not location:
            return False
        
        zones = Zone.objects.filter(is_active=True)
        for zone in zones:
            if zone.is_location_in_zone(location):
                return True
        return False
    
    @staticmethod
    def create_zone_review_alert(trader, location, assigned_by=None):
        """
        Create a system alert when a trader is assigned to default zone.
        
        Args:
            trader: TraderProfile instance
            location (str): The location that didn't match any zone
            assigned_by: AuthorityProfile who assigned (or None for system)
        """
        try:
            from apps.management.models import SystemAlert
        except ImportError:
            # If management app is not installed, skip alert
            print(f"[ZONE ALERT] Trader {trader.trader_id_code} assigned to default zone for location: {location}")
            return
        
        if not trader:
            return
        
        alert_title = f"Trader zone needs review - {trader.trader_id_code}"
        alert_message = (
            f"Trader {trader.user.full_name} ({trader.trader_id_code}) registered "
            f"with location '{location}' which does not match any existing zone. "
            f"Assigned to Default Zone A. Please review and correct if necessary."
        )
        
        SystemAlert.objects.create(
            title=alert_title,
            message=alert_message,
            alert_level='warning',
            status='active',
            source='Zone Assignment System'
        )
    
    @staticmethod
    def correct_trader_zone(trader_id, new_zone_name, assigned_by, reason=''):
        """
        Manually correct a trader's zone (Supervisor with P018 only).
        
        Args:
            trader_id: TraderProfile ID
            new_zone_name: New zone name
            assigned_by: AuthorityProfile doing the correction
            reason: Reason for correction
            
        Returns:
            TraderProfile: Updated trader or None
        """
        try:
            trader = TraderProfile.objects.get(id=trader_id)
        except TraderProfile.DoesNotExist:
            return None
        
        # Verify the new zone exists
        new_zone = ZoneService.get_zone_by_name(new_zone_name)
        if not new_zone:
            return None
        
        old_zone = trader.assigned_zone
        trader.assigned_zone = new_zone_name
        trader.save(update_fields=['assigned_zone', 'updated_at'])
        
        # Log the correction
        ZoneAssignmentLog.objects.create(
            trader=trader,
            old_zone=old_zone,
            new_zone=new_zone_name,
            assigned_by=assigned_by,
            assignment_method='correction',
            reason=reason or f"Zone corrected by {assigned_by.full_name}",
            location_used=trader.location
        )
        
        # Update zone counts
        if old_zone:
            old_zone_obj = ZoneService.get_zone_by_name(old_zone)
            if old_zone_obj:
                old_zone_obj.update_counts()
        
        new_zone_obj = ZoneService.get_zone_by_name(new_zone_name)
        if new_zone_obj:
            new_zone_obj.update_counts()
        
        return trader
    
    @staticmethod
    def assign_zones_for_all_traders(batch_size=100, assigned_by=None):
        """
        Bulk assign zones for all traders without zones.
        Useful for initial migration or fixing data.
        
        Args:
            batch_size (int): Number of traders to process per batch
            assigned_by: AuthorityProfile who assigned (for logging)
            
        Returns:
            dict: {total_processed, updated_count, skipped_count, default_count}
        """
        # Get traders without zone
        traders = TraderProfile.objects.filter(
            Q(assigned_zone__isnull=True) | Q(assigned_zone='')
        )
        
        total = traders.count()
        updated = 0
        skipped = 0
        default_count = 0
        
        for i in range(0, total, batch_size):
            batch = traders[i:i+batch_size]
            for trader in batch:
                location = trader.location
                new_zone = ZoneService.assign_zone_to_trader(location)
                
                if new_zone:
                    # Check if it was default assignment
                    if not ZoneService.is_location_in_any_zone(location):
                        default_count += 1
                        method = 'default'
                    else:
                        method = 'bulk'
                    
                    ZoneService.assign_or_update_zone(
                        trader=trader,
                        assigned_by=assigned_by,
                        method=method,
                        reason="Bulk assignment for existing traders"
                    )
                    updated += 1
                else:
                    skipped += 1
        
        return {
            'total_processed': total,
            'updated_count': updated,
            'skipped_count': skipped,
            'default_count': default_count
        }