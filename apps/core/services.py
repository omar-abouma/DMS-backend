# apps/core/services.py - COMPLETE WITH BUSINESS SUPPORT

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
    Zone, ZoneAssignmentLog, TraderBusiness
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


# ============================================
# BUSINESS SERVICE (NEW)
# ============================================

class BusinessService:
    """Service for managing trader businesses"""
    
    @staticmethod
    def get_businesses(trader_id, status=None):
        """Get all businesses for a trader"""
        businesses = TraderBusiness.objects.filter(trader_id=trader_id)
        if status:
            businesses = businesses.filter(status=status)
        return businesses.order_by('-is_primary', 'business_name')
    
    @staticmethod
    def get_active_businesses(trader_id):
        """Get all active businesses for a trader"""
        return TraderBusiness.objects.filter(trader_id=trader_id, status='active')
    
    @staticmethod
    def get_primary_business(trader_id):
        """Get the primary business for a trader"""
        return TraderBusiness.objects.filter(
            trader_id=trader_id,
            is_primary=True,
            status='active'
        ).first()
    
    @staticmethod
    def get_business_by_id(business_id, trader_id=None):
        """Get a business by ID, optionally filtered by trader"""
        queryset = TraderBusiness.objects.filter(id=business_id)
        if trader_id:
            queryset = queryset.filter(trader_id=trader_id)
        return queryset.first()
    
    @staticmethod
    def create_business(trader_id, data):
        """
        Create a new business for a trader.
        
        Args:
            trader_id (int): ID of the trader
            data (dict): Business data
        
        Returns:
            TraderBusiness: The created business
        """
        trader = TraderProfile.objects.get(id=trader_id)
        
        # Check if this is the first business
        is_first = not trader.get_active_businesses().exists()
        
        # Auto-assign category if not provided
        category = data.get('category')
        if not category:
            from .services import AuthService
            category = AuthService.calculate_category(
                sales_amount=data.get('estimated_sales', trader.estimated_sales),
                location=data.get('location', trader.location),
                business_type=data.get('business_type', trader.business_type),
                physical_setup=data.get('physical_setup', trader.physical_setup)
            )
        
        business = TraderBusiness.objects.create(
            trader=trader,
            business_name=data['business_name'],
            business_type=data['business_type'],
            physical_setup=data['physical_setup'],
            location=data.get('location', trader.location),
            category=category,
            estimated_sales=data.get('estimated_sales', trader.estimated_sales),
            payment_mode=data.get('payment_mode', trader.payment_mode),
            is_primary=is_first or data.get('is_primary', False),
            registered_by=data.get('registered_by', trader.registered_by),
            assigned_zone=data.get('assigned_zone', trader.assigned_zone)
        )
        
        # Update levy
        business.update_fixed_levy()
        
        # If this is the first business, set as primary and update legacy fields
        if is_first:
            business.is_primary = True
            business.save()
            
            # Update legacy fields to match
            trader.business_type = business.business_type
            trader.physical_setup = business.physical_setup
            trader.category = business.category
            trader.fixed_daily_levy = business.fixed_daily_levy
            trader.fixed_monthly_levy = business.fixed_monthly_levy
            trader.estimated_sales = business.estimated_sales
            trader.location = business.location
            trader.assigned_zone = business.assigned_zone
            trader.save()
        
        # Log the action
        try:
            from apps.management.models import AuditLog
            AuditLog.objects.create(
                user=trader.user,
                user_type='trader',
                action_type='create',
                description=f'Added new business: {business.business_name}',
                details={
                    'business_id': business.id,
                    'business_type': business.business_type,
                    'category': business.category
                },
                affected_entity='TraderBusiness',
                affected_id=business.id
            )
        except:
            pass
        
        return business
    
    @staticmethod
    def update_business(business_id, trader_id, data):
        """
        Update an existing business.
        
        Args:
            business_id (int): ID of the business
            trader_id (int): ID of the trader (for permission check)
            data (dict): Updated data
        
        Returns:
            TraderBusiness: The updated business
        """
        business = TraderBusiness.objects.get(id=business_id, trader_id=trader_id)
        
        updatable_fields = [
            'business_name', 'business_type', 'physical_setup', 'location',
            'category', 'estimated_sales', 'payment_mode', 'status'
        ]
        
        category_changed = False
        
        for field in updatable_fields:
            if field in data:
                setattr(business, field, data[field])
                if field == 'category':
                    category_changed = True
        
        if category_changed:
            business.update_fixed_levy()
        
        business.save()
        
        # If this is the only business, update legacy fields
        trader = business.trader
        if trader.get_active_businesses().count() == 1 and business.status == 'active':
            trader.business_type = business.business_type
            trader.physical_setup = business.physical_setup
            trader.category = business.category
            trader.fixed_daily_levy = business.fixed_daily_levy
            trader.fixed_monthly_levy = business.fixed_monthly_levy
            trader.estimated_sales = business.estimated_sales
            trader.location = business.location
            trader.assigned_zone = business.assigned_zone
            trader.save()
        
        # Log the action
        try:
            from apps.management.models import AuditLog
            AuditLog.objects.create(
                user=trader.user,
                user_type='trader',
                action_type='update',
                description=f'Updated business: {business.business_name}',
                details={'business_id': business.id, 'updated_fields': list(data.keys())},
                affected_entity='TraderBusiness',
                affected_id=business.id
            )
        except:
            pass
        
        return business
    
    @staticmethod
    def delete_business(business_id, trader_id):
        """
        Delete (deactivate) a business.
        
        Args:
            business_id (int): ID of the business
            trader_id (int): ID of the trader
        
        Returns:
            bool: True if deleted, False if it was the last business
        
        Raises:
            ValueError: If trying to delete the last active business
        """
        business = TraderBusiness.objects.get(id=business_id, trader_id=trader_id)
        trader = business.trader
        
        # Check if this is the last active business
        active_count = trader.get_active_businesses().count()
        if active_count <= 1:
            raise ValueError(
                "Cannot delete the last active business. "
                "Trader must have at least one active business."
            )
        
        # Store business name for logging
        business_name = business.business_name
        
        # Deactivate the business
        business.status = 'inactive'
        business.save()
        
        # If this was the primary business, set another as primary
        if business.is_primary:
            next_business = trader.get_active_businesses().first()
            if next_business:
                next_business.is_primary = True
                next_business.save()
        
        # If there's only one active business left, update legacy fields
        if trader.get_active_businesses().count() == 1:
            remaining = trader.get_active_businesses().first()
            trader.business_type = remaining.business_type
            trader.physical_setup = remaining.physical_setup
            trader.category = remaining.category
            trader.fixed_daily_levy = remaining.fixed_daily_levy
            trader.fixed_monthly_levy = remaining.fixed_monthly_levy
            trader.estimated_sales = remaining.estimated_sales
            trader.location = remaining.location
            trader.assigned_zone = remaining.assigned_zone
            trader.save()
        
        # Log the action
        try:
            from apps.management.models import AuditLog
            AuditLog.objects.create(
                user=trader.user,
                user_type='trader',
                action_type='delete',
                description=f'Removed business: {business_name}',
                details={'business_id': business.id},
                affected_entity='TraderBusiness',
                affected_id=business.id
            )
        except:
            pass
        
        return True
    
    @staticmethod
    def set_primary_business(business_id, trader_id):
        """
        Set a business as the primary business.
        
        Args:
            business_id (int): ID of the business to set as primary
            trader_id (int): ID of the trader
        
        Returns:
            TraderBusiness: The updated business
        """
        business = TraderBusiness.objects.get(id=business_id, trader_id=trader_id)
        business.set_as_primary()
        
        # Log the action
        try:
            from apps.management.models import AuditLog
            AuditLog.objects.create(
                user=business.trader.user,
                user_type='trader',
                action_type='update',
                description=f'Set {business.business_name} as primary business',
                details={'business_id': business.id},
                affected_entity='TraderBusiness',
                affected_id=business.id
            )
        except:
            pass
        
        return business
    
    @staticmethod
    def get_business_summary(trader_id):
        """Get a summary of all businesses for a trader"""
        trader = TraderProfile.objects.get(id=trader_id)
        return trader.get_business_summary()
    
    @staticmethod
    def get_total_levy(trader_id, business_ids=None):
        """
        Get total levy for selected businesses.
        
        Args:
            trader_id (int): ID of the trader
            business_ids (list): List of business IDs to include
        
        Returns:
            dict: Total daily and monthly levy
        """
        if business_ids:
            businesses = TraderBusiness.objects.filter(
                id__in=business_ids,
                trader_id=trader_id,
                status='active'
            )
        else:
            businesses = TraderBusiness.get_active_businesses(
                TraderProfile.objects.get(id=trader_id)
            )
        
        total_daily = sum(b.fixed_daily_levy for b in businesses)
        total_monthly = sum(b.fixed_monthly_levy for b in businesses)
        
        return {
            'total_daily_levy': float(total_daily),
            'total_monthly_levy': float(total_monthly),
            'business_count': businesses.count(),
            'businesses': [
                {
                    'id': b.id,
                    'name': b.business_name,
                    'category': b.category,
                    'daily_levy': float(b.fixed_daily_levy),
                    'monthly_levy': float(b.fixed_monthly_levy)
                }
                for b in businesses
            ]
        }
    
    @staticmethod
    def validate_business_ownership(trader_id, business_ids):
        """
        Validate that all business IDs belong to the trader.
        
        Args:
            trader_id (int): ID of the trader
            business_ids (list): List of business IDs
        
        Returns:
            tuple: (is_valid, invalid_ids, businesses)
        """
        if not business_ids:
            return True, [], None
        
        businesses = TraderBusiness.objects.filter(
            id__in=business_ids,
            trader_id=trader_id,
            status='active'
        )
        
        found_ids = set(businesses.values_list('id', flat=True))
        invalid_ids = set(business_ids) - found_ids
        
        return len(invalid_ids) == 0, list(invalid_ids), businesses


# ============================================
# AUTH SERVICE - UPDATED WITH BUSINESS SUPPORT
# ============================================

class AuthService:
    """Authentication Service - With Auto Category Assignment and Business Support"""
    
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
    # REGISTER TRADER - WITH BUSINESS CREATION
    # ============================================
    @staticmethod
    def register_trader(data, registration_method='self'):
        """
        Register a new trader with initial business creation.
        
        Args:
            data: dict with trader data (includes 'pin')
            registration_method: 'self' or 'assisted'
        
        Returns:
            TraderProfile: The created trader
        """
        pin = data['pin']
        username = data['phone_number']
        
        print(f"[Auth] Registering trader: {username}, PIN: {pin}")
        
        # Create user
        user = User.objects.create_user(
            username=username,
            password=pin,
            phone_number=data['phone_number'],
            email=data.get('email', ''),
            full_name=data['full_name'],
            user_type='trader',
            is_active=True
        )
        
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
        business_type = data.get('business_type', 'other')
        physical_setup = data.get('physical_setup', 'makeshift')
        
        category = data.get('category') or AuthService.calculate_category(
            sales, location, business_type, physical_setup
        )
        
        levy = AuthService.get_fixed_levy(category)
        assigned_zone = ZoneService.assign_zone_to_trader(location)
        
        # Create trader profile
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
        
        # ============================================
        # CREATE INITIAL BUSINESS
        # ============================================
        business_name = data.get('business_name') or f"{data['full_name']}'s Business"
        
        TraderBusiness.objects.create(
            trader=trader,
            business_name=business_name,
            business_type=business_type,
            physical_setup=physical_setup,
            location=location,
            category=category,
            fixed_daily_levy=levy['daily'],
            fixed_monthly_levy=levy['monthly'],
            payment_mode='daily',
            is_primary=True,
            estimated_sales=sales,
            assigned_zone=assigned_zone,
            registered_by=None,
            status='active'
        )
        
        # Zone assignment logging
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
        
        # Generate ID Card
        try:
            IDCardService.generate_id_card(trader.id)
        except Exception as e:
            print(f"ID Card generation error: {e}")
        
        # Send welcome notification
        AuthService.send_welcome_notification(trader, pin)
        
        return trader
    
    # ============================================
    # REGISTER TRADER ASSISTED - WITH BUSINESS CREATION
    # ============================================
    @staticmethod
    def register_trader_assisted(data, authority_id):
        """
        Register a trader with assistance - Creates initial business.
        
        Args:
            data: dict with trader data (includes 'pin')
            authority_id: ID of the authority staff assisting
        
        Returns:
            TraderProfile: The created trader
        """
        pin = data['pin']
        username = data['phone_number']
        
        print(f"[Auth] Registering assisted trader: {username}, PIN: {pin}")
        
        # Create user
        user = User.objects.create_user(
            username=username,
            password=pin,
            phone_number=data['phone_number'],
            email=data.get('email', ''),
            full_name=data['full_name'],
            user_type='trader',
            is_active=True
        )
        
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
        business_type = data.get('business_type', 'other')
        physical_setup = data.get('physical_setup', 'makeshift')
        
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
        
        # Create trader profile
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
        
        # ============================================
        # CREATE INITIAL BUSINESS
        # ============================================
        business_name = data.get('business_name') or f"{data['full_name']}'s Business"
        
        TraderBusiness.objects.create(
            trader=trader,
            business_name=business_name,
            business_type=business_type,
            physical_setup=physical_setup,
            location=location,
            category=category,
            fixed_daily_levy=levy['daily'],
            fixed_monthly_levy=levy['monthly'],
            payment_mode='daily',
            is_primary=True,
            estimated_sales=sales,
            assigned_zone=assigned_zone,
            registered_by=authority,
            status='active'
        )
        
        # Zone assignment logging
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
        
        # Generate ID Card
        try:
            IDCardService.generate_id_card(trader.id)
        except Exception as e:
            print(f"ID Card generation error: {e}")
        
        # Send welcome notification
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
        # Get primary business info
        primary = trader.get_primary_business()
        business_name = primary.business_name if primary else "your business"
        daily_levy = trader.get_total_daily_levy()
        monthly_levy = trader.get_total_monthly_levy()
        business_count = trader.get_business_count()
        
        message = (
            f"Welcome {trader.user.full_name}! Trader ID: {trader.trader_id_code}. "
            f"Business: {business_name}. Category: {trader.category}. "
            f"Daily Levy: {daily_levy:,.0f} TZS. "
            f"Monthly Levy: {monthly_levy:,.0f} TZS. "
            f"Your PIN: {pin}"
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
    # PIN VERIFICATION
    # ============================================
    @staticmethod
    def verify_pin(user, pin):
        """Verify user's PIN using check_password"""
        return check_password(pin, user.password)
    
    # ============================================
    # CHANGE PIN
    # ============================================
    @staticmethod
    def change_pin(user, old_pin, new_pin):
        """Change user's PIN"""
        if not check_password(old_pin, user.password):
            return False, "Current PIN is incorrect"
        
        user.password = make_password(new_pin)
        user.save()
        return True, "PIN changed successfully"
    
    # ============================================
    # TOKEN GENERATION
    # ============================================
    @staticmethod
    def get_tokens_for_user(user):
        """Generate JWT tokens for user"""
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
        """Find user by phone number or email"""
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
# UPDATED TRADER SERVICE - WITH BUSINESS SUPPORT
# ============================================

class TraderService:
    """Trader Service - UPDATED with business support"""
    
    @staticmethod
    def get_today_levy(category):
        return AuthService.FIXED_LEVY_MAP.get(category, 500)
    
    @staticmethod
    def generate_trader_id():
        return AuthService.generate_trader_id()
    
    @staticmethod
    def get_dashboard_data(trader_id):
        """Get dashboard data with business summary"""
        trader = TraderProfile.objects.select_related('user').get(id=trader_id)
        
        # Get business summary
        businesses = trader.get_business_summary()
        total_daily = trader.get_total_daily_levy()
        total_monthly = trader.get_total_monthly_levy()
        business_count = trader.get_business_count()
        has_multiple = trader.has_multiple_businesses()
        
        # Get primary business
        primary = trader.get_primary_business()
        primary_name = primary.business_name if primary else "No business"
        
        return {
            'trader': {
                'id': trader.trader_id_code,
                'full_name': trader.user.full_name,
                'phone_number': trader.user.phone_number,
                'email': trader.user.email,
                'category': trader.category,
                'payment_mode': trader.payment_mode,
                'status': trader.status,
                'photo_url': trader.user.photo.url if trader.user.photo else None,
                'assigned_zone': trader.assigned_zone,
            },
            'business_summary': {
                'total_businesses': business_count,
                'has_multiple_businesses': has_multiple,
                'primary_business': primary_name,
                'total_daily_levy': float(total_daily),
                'total_monthly_levy': float(total_monthly),
                'businesses': businesses
            },
            'today_levy': float(total_daily),
            'recent_notifications': []
        }
    
    @staticmethod
    def update_profile(trader_id, data):
        """Update trader profile - UPDATED with business support"""
        trader = TraderProfile.objects.get(id=trader_id)
        
        # Update trader-level fields
        updatable_fields = ['estimated_sales', 'location', 'receive_reminders', 'payment_mode']
        
        for field in updatable_fields:
            if field in data:
                setattr(trader, field, data[field])
        
        # If category changes, update all businesses or primary
        if 'category' in data and data['category'] != trader.category:
            trader.category = data['category']
            
            # Update all active businesses with new category
            for business in trader.get_active_businesses():
                business.category = data['category']
                business.update_fixed_levy()
            
            AuthService.assign_fixed_levy(trader)
        
        trader.save()
        
        # Update photo if provided
        if 'photo' in data and data['photo']:
            trader.user.photo = data['photo']
            trader.user.save()
        
        return trader
    
    @staticmethod
    def get_business_dashboard(trader_id, business_id=None):
        """Get dashboard data for a specific business or all businesses"""
        trader = TraderProfile.objects.get(id=trader_id)
        
        if business_id:
            try:
                business = TraderBusiness.objects.get(id=business_id, trader=trader)
                return {
                    'business': {
                        'id': business.id,
                        'name': business.business_name,
                        'category': business.category,
                        'daily_levy': float(business.fixed_daily_levy),
                        'monthly_levy': float(business.fixed_monthly_levy),
                        'days_paid_this_month': business.current_month_days_paid,
                        'days_excused_this_month': business.current_month_days_excused,
                        'completion_rate': business.get_monthly_completion(),
                        'has_paid_today': business.has_paid_on_date(timezone.now().date()),
                        'is_compliant_today': business.is_compliant_on_date(timezone.now().date()),
                    }
                }
            except TraderBusiness.DoesNotExist:
                return None
        
        return trader.get_business_summary()


# ============================================
# ZONE SERVICE - KEPT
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


# ============================================
# PERMISSION SERVICE - KEPT
# ============================================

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


# ============================================
# LEVY CATEGORY SERVICE - KEPT
# ============================================

class LevyCategoryService:
    """Service for managing levy categories."""
    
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


# ============================================
# PENALTY CONFIG SERVICE - KEPT
# ============================================

class PenaltyConfigService:
    """Service for managing penalty configurations."""
    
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
    
    @staticmethod
    def calculate_penalty(penalty_config, levy_amount):
        if penalty_config.penalty_type == 'percentage':
            penalty = levy_amount * (penalty_config.penalty_value / 100)
        else:
            penalty = penalty_config.penalty_value
        
        if penalty_config.min_penalty and penalty < penalty_config.min_penalty:
            penalty = penalty_config.min_penalty
        if penalty_config.max_penalty and penalty > penalty_config.max_penalty:
            penalty = penalty_config.max_penalty
        
        return round(penalty, 2)


# ============================================
# PAYMENT MODE SERVICE - KEPT
# ============================================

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