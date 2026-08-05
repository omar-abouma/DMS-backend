# apps/core/services.py - COMPLETE CLEAN VERSION (No Declaration)

import random
import string
from datetime import timedelta, datetime
from decimal import Decimal
from django.conf import settings
from django.utils import timezone
from django.contrib.auth.hashers import make_password, check_password
from rest_framework_simplejwt.tokens import RefreshToken
from django.db.models import Q, Count, Sum

from .id_card_services import IDCardService
from .models import (
    User, TraderProfile, AuthorityProfile, OTP,
    LevyCategory, PenaltyConfig, PaymentMode,
    Zone, ZoneAssignmentLog
)


class NotificationService:
    """Notification Service - SMS and Email with Gateway support"""
    
    @staticmethod
    def get_active_gateway(gateway_type):
        try:
            from apps.management.models import Gateway
            gateway = Gateway.objects.filter(gateway_type=gateway_type, is_active=True).first()
            return gateway
        except:
            return None
    
    @staticmethod
    def send_sms(phone_number, message, recipient=None):
        if not phone_number:
            return
        
        sms_sent = False
        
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
    
    @staticmethod
    def send_email(to_email, subject, plain_message, html_message=None):
        if not to_email:
            return
        
        email_sent = False
        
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
        for phone in phone_numbers:
            NotificationService.send_sms(phone, message)
    
    @staticmethod
    def send_broadcast(message, recipient_list):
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
        
        if user.email:
            NotificationService.send_email(
                to_email=user.email,
                subject="DMS Login OTP",
                plain_message=message
            )
        
        return otp_code
    
    @staticmethod
    def send_reset_pin_otp(user, phone_number):
        otp_code = OTPService.generate_otp(user, 'reset_pin')
        message = f"Your DMS PIN reset OTP is: {otp_code}. Valid for {getattr(settings, 'OTP_EXPIRY_MINUTES', 5)} minutes."
        
        NotificationService.send_sms(phone_number, message, recipient=user)
        
        if user.email:
            NotificationService.send_email(
                to_email=user.email,
                subject="DMS PIN Reset OTP",
                plain_message=message
            )
        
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
    """Authentication Service - With Auto Category Assignment"""
    
    # ============================================
    # FIXED LEVY MAP
    # ============================================
    FIXED_LEVY_MAP = {
        'A': 500,
        'B': 1000,
        'C': 2000
    }
    
    # ============================================
    # CATEGORY THRESHOLDS
    # ============================================
    CATEGORY_THRESHOLDS = {
        'A': {'min': 0, 'max': 30000, 'daily': 500, 'monthly': 15000},
        'B': {'min': 31000, 'max': 70000, 'daily': 1000, 'monthly': 30000},
        'C': {'min': 71000, 'max': 150000, 'daily': 2000, 'monthly': 60000},
    }
    
    # ============================================
    # LOCATION CATEGORY MAPPING
    # ============================================
    LOCATION_CATEGORY_MAP = {
        'B': [
            'shangani', 'mkunazini', 'kiponda', 'malindi',
            'mwembe ladu', 'gulioni', 'makadara', 'shaurimoyo', 'chumbuni',
            'kwamtipura', 'kilimahewa bondeni', 'kilimahewa juu', 'amani',
            'nyerere', 'sebleni', 'magomeni', 'mpendae', 'urusi', 'kilimani',
            'miembeni', 'kikwajuni juu', 'kikwajuni bondeni', 'kisimamajongoo',
            'vikokotoni', 'mwembe tanga', 'mwembeshauri', 'raha leo',
            'kwaalimsha', 'mikunguni', 'mkele', 'muungano', 'sogea', 'jang\'ombe',
            'kidongo chekundu', 'matarumbeta', 'kwahani', 'kwalinatu',
            'karakana', 'banko', 'madema', 'madingoni', 'kwa mtumwajeni',
            'kwa biti amrani', 'mto shangani', 'mto tanga', 'mji mpya',
            'mboriborini', 'meya', 'mianzini', 'migombani', 'kisiwandui'
        ],
        'C': [
            'forodhani', 'darajani', 'michenzani', 'mlandege', 'mchangani'
        ]
    }
    
    @staticmethod
    def get_location_category(location):
        """Get base category for a location"""
        if not location:
            return 'A'
        
        location_lower = location.lower().strip()
        
        for loc in AuthService.LOCATION_CATEGORY_MAP.get('C', []):
            if loc in location_lower or location_lower in loc:
                return 'C'
        
        for loc in AuthService.LOCATION_CATEGORY_MAP.get('B', []):
            if loc in location_lower or location_lower in loc:
                return 'B'
        
        return 'A'
    
    @staticmethod
    def calculate_category(sales_amount, location=None, business_type=None, physical_setup=None):
        """Calculate category based on sales and location"""
        sales = float(sales_amount)
        
        if sales <= 30000:
            sales_category = 'A'
        elif sales <= 70000:
            sales_category = 'B'
        else:
            sales_category = 'C'
        
        location_category = AuthService.get_location_category(location)
        
        if location_category == 'C':
            final_category = 'B' if sales_category == 'A' else 'C'
        elif location_category == 'B':
            if sales_category == 'A':
                final_category = 'B'
            elif sales_category == 'B':
                final_category = 'B'
            else:
                final_category = 'C'
        else:
            final_category = sales_category
        
        if business_type == 'machiga' and physical_setup == 'makeshift':
            if sales <= 45000 and final_category == 'B':
                final_category = 'A'
        
        return final_category
    
    @staticmethod
    def get_fixed_levy(category):
        """Get fixed daily and monthly levy for category"""
        daily = AuthService.FIXED_LEVY_MAP.get(category, 500)
        return {'daily': daily, 'monthly': daily * 30}
    
    @staticmethod
    def assign_fixed_levy(trader):
        """Assign fixed levy based on category"""
        daily = AuthService.FIXED_LEVY_MAP.get(trader.category, 500)
        trader.fixed_daily_levy = daily
        trader.fixed_monthly_levy = daily * 30
        trader.save()
    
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
    
    # ============================================
    # ✅ FIXED: register_trader - NO DOUBLE HASHING
    # ============================================
    @staticmethod
    def register_trader(data, registration_method='self'):
        """
        Register a new trader - FIXED: Uses create_user (auto-hashes PIN once)
        
        Args:
            data: dict with trader data (includes 'pin')
            registration_method: 'self' or 'assisted'
        
        Returns:
            TraderProfile: The created trader
        """
        pin = data['pin']
        username = data['phone_number']
        
        print(f"[Auth] Registering trader: {username}, PIN: {pin}")
        
        # ============================================
        # ✅ FIXED: Use create_user - auto-hashes ONCE
        # ============================================
        user = User.objects.create_user(
            username=username,
            password=pin,  # ← Django hashes this automatically (ONCE)
            phone_number=data['phone_number'],
            email=data.get('email', ''),
            full_name=data['full_name'],
            user_type='trader',
            is_active=True
        )
        
        # ✅ Verify PIN was set correctly (debugging only)
        if not check_password(pin, user.password):
            print(f"[Auth] ⚠️ PIN hash failed for {username}, re-hashing...")
            user.password = make_password(pin)
            user.save()
        
        print(f"[Auth] ✅ PIN set successfully: {check_password(pin, user.password)}")
        
        if data.get('photo'):
            user.photo = data['photo']
            user.save()
        
        trader_id = AuthService.generate_trader_id()
        
        sales = data.get('estimated_sales', 0)
        location = data.get('location', '')
        business_type = data.get('business_type', '')
        physical_setup = data.get('physical_setup', '')
        
        category = data.get('category') or AuthService.calculate_category(
            sales, location, business_type, physical_setup
        )
        
        levy = AuthService.get_fixed_levy(category)
        assigned_zone = ZoneService.assign_zone_to_trader(location)
        
        trader = TraderProfile.objects.create(
            user=user,
            trader_id_code=trader_id,
            business_type=business_type,
            physical_setup=physical_setup,
            estimated_sales=sales,
            location=location,
            category=category,
            fixed_daily_levy=levy['daily'],
            fixed_monthly_levy=levy['monthly'],
            payment_mode='daily',
            registration_method=registration_method,
            assigned_zone=assigned_zone
        )
        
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
            zone_obj = ZoneService.get_zone_by_name(assigned_zone)
            if zone_obj:
                zone_obj.update_counts()
            if not ZoneService.is_location_in_any_zone(location):
                ZoneService.create_zone_review_alert(trader, location, None)
        
        try:
            IDCardService.generate_id_card(trader.id)
        except Exception as e:
            print(f"ID Card generation error: {e}")
        
        AuthService.send_welcome_notification(trader, pin)
        return trader
    
    # ============================================
    # ✅ FIXED: register_trader_assisted - NO DOUBLE HASHING
    # ============================================
    @staticmethod
    def register_trader_assisted(data, authority_id):
        """
        Register a trader with assistance - FIXED: Uses create_user (auto-hashes PIN once)
        
        Args:
            data: dict with trader data (includes 'pin')
            authority_id: ID of the authority staff assisting
        
        Returns:
            TraderProfile: The created trader
        """
        pin = data['pin']
        username = data['phone_number']
        
        print(f"[Auth] Registering assisted trader: {username}, PIN: {pin}")
        
        # ============================================
        # ✅ FIXED: Use create_user - auto-hashes ONCE
        # ============================================
        user = User.objects.create_user(
            username=username,
            password=pin,  # ← Django hashes this automatically (ONCE)
            phone_number=data['phone_number'],
            email=data.get('email', ''),
            full_name=data['full_name'],
            user_type='trader',
            is_active=True
        )
        
        # ✅ Verify PIN was set correctly (debugging only)
        if not check_password(pin, user.password):
            print(f"[Auth] ⚠️ PIN hash failed for {username}, re-hashing...")
            user.password = make_password(pin)
            user.save()
        
        print(f"[Auth] ✅ PIN set successfully: {check_password(pin, user.password)}")
        
        if data.get('photo'):
            user.photo = data['photo']
            user.save()
        
        trader_id = AuthService.generate_trader_id()
        
        sales = data.get('estimated_sales', 0)
        location = data.get('location', '')
        business_type = data.get('business_type', '')
        physical_setup = data.get('physical_setup', '')
        
        category = data.get('category') or AuthService.calculate_category(
            sales, location, business_type, physical_setup
        )
        
        levy = AuthService.get_fixed_levy(category)
        
        try:
            authority = AuthorityProfile.objects.get(id=authority_id)
        except AuthorityProfile.DoesNotExist:
            authority = None
        
        assigned_zone = ZoneService.assign_zone_to_trader(location)
        if not assigned_zone and authority and authority.assigned_zone:
            assigned_zone = authority.assigned_zone
        
        trader = TraderProfile.objects.create(
            user=user,
            trader_id_code=trader_id,
            business_type=business_type,
            physical_setup=physical_setup,
            estimated_sales=sales,
            location=location,
            category=category,
            fixed_daily_levy=levy['daily'],
            fixed_monthly_levy=levy['monthly'],
            payment_mode='daily',
            registration_method='assisted',
            registered_by=authority,
            assigned_zone=assigned_zone
        )
        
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
            zone_obj = ZoneService.get_zone_by_name(assigned_zone)
            if zone_obj:
                zone_obj.update_counts()
            if not ZoneService.is_location_in_any_zone(location):
                ZoneService.create_zone_review_alert(trader, location, authority)
        
        try:
            IDCardService.generate_id_card(trader.id)
        except Exception as e:
            print(f"ID Card generation error: {e}")
        
        AuthService.send_welcome_notification(trader, pin)
        return trader
    
    # ============================================
    # SEND WELCOME NOTIFICATION
    # ============================================
    @staticmethod
    def send_welcome_notification(trader, pin):
        """
        Send welcome notification to trader (SMS + Email)
        
        Args:
            trader: TraderProfile instance
            pin: The PIN to send (only via SMS/Email - NOT in API response)
        """
        daily_levy = trader.fixed_daily_levy
        monthly_levy = trader.fixed_monthly_levy
        
        message = (
            f"Welcome {trader.user.full_name}! Trader ID: {trader.trader_id_code}. "
            f"Category: {trader.category}. Daily Levy: {daily_levy:,.0f} TZS. "
            f"Monthly Levy: {monthly_levy:,.0f} TZS. Your PIN: {pin}"
        )
        
        # Send SMS
        NotificationService.send_sms(trader.user.phone_number, message, recipient=trader.user)
        
        # Send Email
        if trader.user.email:
            NotificationService.send_email(
                to_email=trader.user.email,
                subject="Welcome to DMS - Your PIN",
                plain_message=message
            )
        
        # Log notifications
        try:
            from apps.management.models import NotificationLog
            
            NotificationLog.objects.create(
                recipient_type='trader',
                recipient_id=trader.id,
                recipient_phone=trader.user.phone_number,
                channel='sms',
                subject='Welcome to DMS - Your PIN',
                message=message,
                status='sent',
                sent_at=timezone.now()
            )
            
            if trader.user.email:
                NotificationLog.objects.create(
                    recipient_type='trader',
                    recipient_id=trader.id,
                    recipient_email=trader.user.email,
                    channel='email',
                    subject='Welcome to DMS - Your PIN',
                    message=message,
                    status='sent',
                    sent_at=timezone.now()
                )
        except Exception as e:
            print(f"[WELCOME] Notification log error: {e}")
    
    # ============================================
    # ✅ PIN VERIFICATION - Uses check_password
    # ============================================
    @staticmethod
    def verify_pin(user, pin):
        """
        Verify user's PIN - Uses Django's check_password
        
        Args:
            user: User instance
            pin: Plain text PIN to verify
        
        Returns:
            bool: True if PIN matches, False otherwise
        """
        return check_password(pin, user.password)
    
    # ============================================
    # ✅ CHANGE PIN - Uses check_password + make_password
    # ============================================
    @staticmethod
    def change_pin(user, old_pin, new_pin):
        """
        Change user's PIN - Verifies old PIN, hashes new PIN
        
        Args:
            user: User instance
            old_pin: Current PIN (plain text)
            new_pin: New PIN (plain text)
        
        Returns:
            tuple: (success, message)
        """
        # Verify old PIN
        if not check_password(old_pin, user.password):
            return False, "Current PIN is incorrect"
        
        # Hash and save new PIN
        user.password = make_password(new_pin)
        user.save()
        
        return True, "PIN changed successfully"
    
    # ============================================
    # TOKEN GENERATION
    # ============================================
    @staticmethod
    def get_tokens_for_user(user):
        """
        Generate JWT tokens for user
        
        Args:
            user: User instance
        
        Returns:
            dict: Access and refresh tokens
        """
        refresh = RefreshToken.for_user(user)
        refresh['user_id'] = user.id
        refresh['user_type'] = user.user_type
        return {
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        }
    
    # ============================================
    # FIND USER BY IDENTIFIER
    # ============================================
    @staticmethod
    def get_user_by_identifier(identifier):
        """
        Find user by phone number or email
        
        Args:
            identifier: Phone number or email
        
        Returns:
            User: User instance or None
        """
        try:
            return User.objects.get(phone_number=identifier)
        except User.DoesNotExist:
            pass
        try:
            return User.objects.get(email=identifier)
        except User.DoesNotExist:
            pass
        return None


# ============================================
# ⚠️ CRITICAL: ZoneService is used by AuthService
# ============================================

class ZoneService:
    """
    Service for zone assignment and management.
    Auto-assigns zones based on trader location.
    """
    
    @staticmethod
    def get_default_zone():
        try:
            default_zone = Zone.objects.filter(is_default=True, is_active=True).first()
            if default_zone:
                return default_zone
            
            zone_a = Zone.objects.filter(name__iexact='Zone A', is_active=True).first()
            if zone_a:
                return zone_a
            
            return Zone.objects.filter(is_active=True).first()
        except Zone.DoesNotExist:
            return None
    
    @staticmethod
    def assign_zone_to_trader(location):
        if not location:
            return None
        
        location_lower = location.lower().strip()
        zones = Zone.objects.filter(is_active=True)
        
        if not zones.exists():
            return None
        
        for zone in zones:
            if zone.is_location_in_zone(location):
                return zone.name
        
        location_words = [w.strip() for w in location_lower.split() if len(w.strip()) > 2]
        
        for zone in zones:
            for area in zone.covered_areas or []:
                if not area:
                    continue
                area_lower = area.lower().strip()
                area_words = [w.strip() for w in area_lower.split() if len(w.strip()) > 2]
                
                for lw in location_words:
                    for aw in area_words:
                        if lw == aw or lw in aw or aw in lw:
                            return zone.name
        
        default_zone = ZoneService.get_default_zone()
        if default_zone:
            return default_zone.name
        
        return None
    
    @staticmethod
    def get_zone_by_name(zone_name):
        if not zone_name:
            return None
        try:
            return Zone.objects.get(name=zone_name)
        except Zone.DoesNotExist:
            return None
    
    @staticmethod
    def is_location_in_any_zone(location):
        if not location:
            return False
        
        zones = Zone.objects.filter(is_active=True)
        for zone in zones:
            if zone.is_location_in_zone(location):
                return True
        return False
    
    @staticmethod
    def create_zone_review_alert(trader, location, assigned_by=None):
        try:
            from apps.management.models import SystemAlert
        except ImportError:
            print(f"[ZONE ALERT] Trader {trader.trader_id_code} assigned to default zone for location: {location}")
            return
        
        alert_title = f"Trader zone needs review - {trader.trader_id_code}"
        alert_message = (
            f"Trader {trader.user.full_name} ({trader.trader_id_code}) registered "
            f"with location '{location}' which does not match any existing zone. "
            f"Assigned to Default Zone. Please review and correct if necessary."
        )
        
        SystemAlert.objects.create(
            title=alert_title,
            message=alert_message,
            alert_level='warning',
            status='active',
            source='Zone Assignment System'
        )

        
class TraderService:
    """Trader Service - UPDATED with fixed levy"""
    
    @staticmethod
    def get_today_levy(category):
        return AuthService.FIXED_LEVY_MAP.get(category, 500)
    
    @staticmethod
    def generate_trader_id():
        return AuthService.generate_trader_id()
    
    @staticmethod
    def get_dashboard_data(trader_id):
        trader = TraderProfile.objects.select_related('user').get(id=trader_id)
        
        daily_levy = trader.fixed_daily_levy
        monthly_levy = trader.fixed_monthly_levy
        
        return {
            'trader': {
                'id': trader.trader_id_code,
                'full_name': trader.user.full_name,
                'phone_number': trader.user.phone_number,
                'email': trader.user.email,
                'category': trader.category,
                'daily_minimum': float(daily_levy),
                'monthly_minimum': float(monthly_levy),
                'payment_mode': trader.payment_mode,
                'status': trader.status,
                'photo_url': trader.user.photo.url if trader.user.photo else None,
                'assigned_zone': trader.assigned_zone,
                'fixed_daily_levy': float(daily_levy),
                'fixed_monthly_levy': float(monthly_levy)
            },
            'today_levy': float(daily_levy),
            'recent_notifications': []
        }
    
    @staticmethod
    def update_profile(trader_id, data):
        trader = TraderProfile.objects.get(id=trader_id)
        
        updatable_fields = ['business_type', 'physical_setup', 'estimated_sales', 'location', 'receive_reminders', 'payment_mode']
        
        for field in updatable_fields:
            if field in data:
                setattr(trader, field, data[field])
        
        if 'category' in data and data['category'] != trader.category:
            trader.category = data['category']
            AuthService.assign_fixed_levy(trader)
        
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
# LEVY CATEGORY SERVICE - UPDATED (Historical data only)
# ============================================================================

class LevyCategoryService:
    """
    Service for managing levy categories.
    
    NOTE: With fixed levy system, this is only used for:
    - Historical data and reporting
    - Legacy traders who had percentage-based levy
    - Future flexibility if needed
    """
    
    @staticmethod
    def get_all_categories():
        """Get all active levy categories (for historical data)"""
        return LevyCategory.objects.filter(is_active=True)
    
    @staticmethod
    def get_category_by_code(code):
        """Get category by code"""
        try:
            return LevyCategory.objects.get(code=code.upper())
        except LevyCategory.DoesNotExist:
            return None
    
    @staticmethod
    def create_category(data, created_by):
        """Create a new levy category (for historical data)"""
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
        
        # Create penalty config for this category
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
        """Update a levy category"""
        for key, value in data.items():
            if key != 'code':
                setattr(category, key, value)
        category.save()
        return category
    
    @staticmethod
    def delete_category(category):
        """Delete a levy category (if no traders assigned)"""
        if TraderProfile.objects.filter(category=category.code).exists():
            return False, "Cannot delete category with assigned traders"
        category.delete()
        return True, "Category deleted successfully"
    
    @staticmethod
    def toggle_category_status(category):
        """Activate/Deactivate a category"""
        category.is_active = not category.is_active
        category.save()
        return category


# ============================================================================
# PENALTY CONFIG SERVICE - KEPT (For fixed levy penalties)
# ============================================================================

class PenaltyConfigService:
    """
    Service for managing penalty configurations.
    
    NOTE: Penalties still apply to fixed levy system for:
    - Overdue payments
    - Late declarations
    - Non-compliance penalties
    """
    
    @staticmethod
    def get_penalty_for_category(category):
        """Get penalty configuration for a category"""
        try:
            return PenaltyConfig.objects.get(category=category)
        except PenaltyConfig.DoesNotExist:
            return None
    
    @staticmethod
    def update_penalty_config(penalty, data, updated_by):
        """Update penalty configuration"""
        penalty.penalty_type = data['penalty_type']
        penalty.penalty_value = data['penalty_value']
        penalty.min_penalty = data.get('min_penalty', 0)
        penalty.max_penalty = data.get('max_penalty')
        penalty.updated_by = updated_by
        penalty.save()
        return penalty
    
    @staticmethod
    def calculate_penalty(penalty_config, levy_amount):
        """Calculate penalty amount based on configuration"""
        if penalty_config.penalty_type == 'percentage':
            penalty = levy_amount * (penalty_config.penalty_value / 100)
        else:
            penalty = penalty_config.penalty_value
        
        if penalty_config.min_penalty and penalty < penalty_config.min_penalty:
            penalty = penalty_config.min_penalty
        if penalty_config.max_penalty and penalty > penalty_config.max_penalty:
            penalty = penalty_config.max_penalty
        
        return round(penalty, 2)


# ============================================================================
# PAYMENT MODE SERVICE - KEPT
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
# ZONE SERVICE - KEPT
# ============================================================================

class ZoneService:
    """
    Service for zone assignment and management.
    Auto-assigns zones based on trader location.
    """
    
    @staticmethod
    def get_default_zone():
        try:
            default_zone = Zone.objects.filter(is_default=True, is_active=True).first()
            if default_zone:
                return default_zone
            
            zone_a = Zone.objects.filter(name__iexact='Zone A', is_active=True).first()
            if zone_a:
                return zone_a
            
            return Zone.objects.filter(is_active=True).first()
        except Zone.DoesNotExist:
            return None
    
    @staticmethod
    def assign_zone_to_trader(location):
        if not location:
            return None
        
        location_lower = location.lower().strip()
        zones = Zone.objects.filter(is_active=True)
        
        if not zones.exists():
            return None
        
        for zone in zones:
            if zone.is_location_in_zone(location):
                return zone.name
        
        location_words = [w.strip() for w in location_lower.split() if len(w.strip()) > 2]
        
        for zone in zones:
            for area in zone.covered_areas or []:
                if not area:
                    continue
                area_lower = area.lower().strip()
                area_words = [w.strip() for w in area_lower.split() if len(w.strip()) > 2]
                
                for lw in location_words:
                    for aw in area_words:
                        if lw == aw or lw in aw or aw in lw:
                            return zone.name
        
        default_zone = ZoneService.get_default_zone()
        if default_zone:
            return default_zone.name
        
        return None
    
    @staticmethod
    def get_zone_by_name(zone_name):
        if not zone_name:
            return None
        try:
            return Zone.objects.get(name=zone_name)
        except Zone.DoesNotExist:
            return None
    
    @staticmethod
    def is_location_in_any_zone(location):
        if not location:
            return False
        
        zones = Zone.objects.filter(is_active=True)
        for zone in zones:
            if zone.is_location_in_zone(location):
                return True
        return False
    
    @staticmethod
    def create_zone_review_alert(trader, location, assigned_by=None):
        try:
            from apps.management.models import SystemAlert
        except ImportError:
            print(f"[ZONE ALERT] Trader {trader.trader_id_code} assigned to default zone for location: {location}")
            return
        
        alert_title = f"Trader zone needs review - {trader.trader_id_code}"
        alert_message = (
            f"Trader {trader.user.full_name} ({trader.trader_id_code}) registered "
            f"with location '{location}' which does not match any existing zone. "
            f"Assigned to Default Zone. Please review and correct if necessary."
        )
        
        SystemAlert.objects.create(
            title=alert_title,
            message=alert_message,
            alert_level='warning',
            status='active',
            source='Zone Assignment System'
        )