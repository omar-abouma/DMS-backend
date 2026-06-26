# apps/core/views.py - UPDATE IMPORTS at the top

from datetime import datetime, timedelta
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import status
from django.contrib.auth import authenticate
from django.utils import timezone
from django.db.models import Q, Count, Sum
from django.contrib.auth.hashers import make_password
from django.core.cache import cache  # ADD THIS

from .models import (
    User, TraderProfile, AuthorityProfile, AdminProfile,
    InAppNotification, OTP, StaffTask, StaffMessage, 
    StaffActivityLog, StaffZone, IDCard,
    LevyCategory, PenaltyConfig, PaymentMode, DeclarationSettings,
    Zone, ZoneAssignmentLog  # ← ADD THESE
)

# IMPORT Payment from trading app
from apps.trading.models import Payment

from .serializers import (
    TraderRegisterSerializer, TraderAssistedRegisterSerializer,
    LoginSerializer, VerifyOTPSerializer, ResendOTPSerializer,
    ForgotPinSerializer, ResetPinSerializer, ChangePasswordSerializer,
    TraderProfileSerializer, TraderProfileUpdateSerializer,
    InAppNotificationSerializer,
    AuthorityProfileSerializer, AuthorityProfileCreateSerializer,
    StaffTaskSerializer, StaffTaskCreateSerializer,
    StaffMessageSerializer, StaffMessageCreateSerializer,
    StaffActivityLogSerializer, StaffZoneSerializer,
    LevyCategorySerializer, LevyCategoryCreateSerializer,
    PenaltyConfigSerializer, PenaltyConfigUpdateSerializer,
    PaymentModeSerializer, PaymentModeCreateSerializer,
    DeclarationSettingsSerializer,
    ZoneSerializer, ZoneAssignmentLogSerializer  # ← ADD THESE
)

# Import from services.py for all core services
from .services import (
    OTPService, AuthService, TraderService, NotificationService
)

# Import IDCardService from the new file
from .id_card_services import IDCardService

# =========================
# NOTIFICATION SERVICE WRAPPER FOR VIEWS
# =========================

class StaffCommunicationService:
    @staticmethod
    def log_activity(staff, action_type, action_description, affected_entity='', affected_id=None, ip_address=''):
        """Log staff activity - safely handles NULL values"""
        if not staff:
            return None
        
        # Ensure affected_entity is never None (use empty string instead)
        if affected_entity is None:
            affected_entity = ''
        
        # Ensure affected_id is None if not provided (PostgreSQL accepts None)
        if affected_id is None:
            affected_id = None
        
        # Ensure ip_address is empty string if None
        if ip_address is None:
            ip_address = ''
        
        try:
            return StaffActivityLog.objects.create(
                staff=staff,
                action_type=action_type,
                action_description=action_description,
                affected_entity=affected_entity,
                affected_id=affected_id,
                ip_address=ip_address,
                user_agent=''  # Provide empty string for user_agent
            )
        except Exception as e:
            print(f"Error logging activity: {e}")
            # Don't fail the main operation if logging fails
            return None


# =========================
# AUTHENTICATION VIEWS
# =========================

class TraderRegisterView(APIView):
    """Trader self registration - POST /api/v1/auth/register/"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = TraderRegisterSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        
        trader = AuthService.register_trader(data, registration_method='self')
        
        OTPService.send_login_otp(trader.user, trader.user.phone_number)
        
        return Response({
            'success': True,
            'message': 'Registration successful. Please verify with OTP.',
            'user_id': trader.user.id,
            'trader_id': trader.trader_id_code,
            'requires_otp': True
        }, status=status.HTTP_201_CREATED)


class TraderLoginView(APIView):
    """Trader login - POST /api/v1/auth/login/"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        identifier = serializer.validated_data['identifier']
        pin = serializer.validated_data['pin']
        
        user = AuthService.get_user_by_identifier(identifier)
        
        if not user:
            return Response({
                'success': False,
                'error': 'Invalid credentials'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        if not AuthService.verify_pin(user, pin):
            return Response({
                'success': False,
                'error': 'Invalid credentials'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        if user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Invalid user type'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        if not user.is_active:
            return Response({
                'success': False,
                'error': 'Account is deactivated'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        OTPService.send_login_otp(user, user.phone_number)
        
        return Response({
            'success': True,
            'message': 'OTP sent to your phone',
            'requires_otp': True,
            'user_id': user.id
        }, status=status.HTTP_200_OK)


class AuthorityLoginView(APIView):
    """Authority staff login - POST /api/v1/authority/auth/login/"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        
        if not username or not password:
            return Response({
                'success': False,
                'error': 'Username and password are required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        user = authenticate(username=username, password=password)
        
        if not user:
            return Response({
                'success': False,
                'error': 'Invalid credentials'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        if user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = user.authority_profile
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if not staff.is_active:
            return Response({
                'success': False,
                'error': 'Account is deactivated'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        # Get client IP address
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR', '')
        
        staff.last_login_ip = ip
        staff.last_activity = timezone.now()
        staff.save()
        
        # Log activity with safe values - using empty string for affected_entity
        StaffCommunicationService.log_activity(
            staff=staff,
            action_type='login',
            action_description='Staff logged in successfully',
            affected_entity='',  # Empty string instead of None
            affected_id=None,
            ip_address=ip or ''
        )
        
        tokens = AuthService.get_tokens_for_user(user)
        
        return Response({
            'success': True,
            'access_token': tokens['access'],
            'refresh_token': tokens['refresh'],
            'staff': {
                'id': staff.id,
                'employee_id': staff.employee_id,
                'full_name': staff.full_name,
                'role_title': staff.role_title,
                'assigned_zone': staff.assigned_zone,
                'permissions': staff.permissions
            }
        }, status=status.HTTP_200_OK)
    

class AdminLoginView(APIView):
    """Admin login - POST /api/v1/admin/auth/login/"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        
        if not username or not password:
            return Response({
                'success': False,
                'error': 'Username and password are required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        user = authenticate(username=username, password=password)
        
        if not user:
            return Response({
                'success': False,
                'error': 'Invalid credentials'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        if user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Access denied. Admin only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        if not user.is_active:
            return Response({
                'success': False,
                'error': 'Account is deactivated'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        tokens = AuthService.get_tokens_for_user(user)
        
        return Response({
            'success': True,
            'access_token': tokens['access'],
            'refresh_token': tokens['refresh'],
            'user': {
                'id': user.id,
                'username': user.username,
                'full_name': user.full_name,
                'email': user.email,
                'user_type': user.user_type,
            }
        }, status=status.HTTP_200_OK)


class VerifyOTPView(APIView):
    """Verify OTP and get tokens - POST /api/v1/auth/login/verify-otp/"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        user_id = serializer.validated_data['user_id']
        otp_code = serializer.validated_data['otp_code']
        otp_type = serializer.validated_data['otp_type']
        
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({
                'success': False,
                'error': 'User not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        is_valid, message = OTPService.verify_otp(user, otp_code, otp_type)
        
        if not is_valid:
            return Response({
                'success': False,
                'error': message
            }, status=status.HTTP_400_BAD_REQUEST)
        
        tokens = AuthService.get_tokens_for_user(user)
        
        trader = TraderProfile.objects.get(user=user)
        
        return Response({
            'success': True,
            'access_token': tokens['access'],
            'refresh_token': tokens['refresh'],
            'user_type': user.user_type,
            'trader_id': trader.trader_id_code,
            'full_name': user.full_name,
            'category': trader.category
        }, status=status.HTTP_200_OK)


class ResendOTPView(APIView):
    """Resend OTP - POST /api/v1/auth/resend-otp/"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = ResendOTPSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        user_id = serializer.validated_data['user_id']
        otp_type = serializer.validated_data['otp_type']
        
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({
                'success': False,
                'error': 'User not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if otp_type == 'login':
            OTPService.send_login_otp(user, user.phone_number)
        else:
            OTPService.send_reset_pin_otp(user, user.phone_number)
        
        return Response({
            'success': True,
            'message': 'OTP resent successfully'
        }, status=status.HTTP_200_OK)


class ForgotPinView(APIView):
    """Forgot PIN - Request OTP - POST /api/v1/auth/forgot-pin/"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = ForgotPinSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        identifier = serializer.validated_data['identifier']
        
        user = AuthService.get_user_by_identifier(identifier)
        
        if not user:
            return Response({
                'success': False,
                'error': 'User not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        OTPService.send_reset_pin_otp(user, user.phone_number)
        
        return Response({
            'success': True,
            'message': 'OTP sent to your phone',
            'user_id': user.id
        }, status=status.HTTP_200_OK)


class ResetPinView(APIView):
    """Reset PIN with OTP - POST /api/v1/auth/reset-pin/"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        user_id = request.data.get('user_id')
        new_pin = request.data.get('new_pin')
        confirm_pin = request.data.get('confirm_pin')
        
        if not user_id:
            return Response({
                'success': False,
                'error': 'user_id is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if not new_pin:
            return Response({
                'success': False,
                'error': 'new_pin is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if new_pin != confirm_pin:
            return Response({
                'success': False,
                'error': 'PINs do not match'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if len(new_pin) != 4:
            return Response({
                'success': False,
                'error': 'PIN must be 4 digits'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({
                'success': False,
                'error': 'User not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        user.password = make_password(new_pin)
        user.save()
        
        return Response({
            'success': True,
            'message': 'PIN reset successfully'
        }, status=status.HTTP_200_OK)


class ChangePinView(APIView):
    """Change PIN - POST /api/v1/trader/change-pin/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        current_pin = serializer.validated_data['current_pin']
        new_pin = serializer.validated_data['new_pin']
        
        success, message = AuthService.change_pin(request.user, current_pin, new_pin)
        
        if not success:
            return Response({
                'success': False,
                'error': message
            }, status=status.HTTP_400_BAD_REQUEST)
        
        return Response({
            'success': True,
            'message': 'PIN changed successfully'
        }, status=status.HTTP_200_OK)


class LogoutView(APIView):
    """Logout - POST /api/v1/auth/logout/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if hasattr(request.user, 'authority_profile'):
            StaffCommunicationService.log_activity(
                staff=request.user.authority_profile,
                action_type='logout',
                action_description='Staff logged out',
                affected_entity='',  # Empty string instead of None
                affected_id=None
            )
        
        return Response({
            'success': True,
            'message': 'Logged out successfully'
        }, status=status.HTTP_200_OK)


# =========================
# TRADER DASHBOARD VIEWS
# =========================

class TraderDashboardView(APIView):
    """Get trader dashboard data - GET /api/v1/trader/dashboard/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        dashboard_data = TraderService.get_dashboard_data(trader.id)
        
        return Response({
            'success': True,
            'data': dashboard_data
        }, status=status.HTTP_200_OK)


class TraderProfileView(APIView):
    """Get/Update trader profile - GET/PUT /api/v1/trader/profile/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = TraderProfileSerializer(trader)
        
        return Response({
            'success': True,
            'data': serializer.data
        }, status=status.HTTP_200_OK)
    
    def put(self, request):
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = TraderProfileUpdateSerializer(trader, data=request.data, partial=True)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        updated_trader = TraderService.update_profile(trader.id, serializer.validated_data)
        
        return Response({
            'success': True,
            'message': 'Profile updated successfully',
            'data': TraderProfileSerializer(updated_trader).data
        }, status=status.HTTP_200_OK)


class TraderCategoryView(APIView):
    """Get trader category info - GET /api/v1/trader/category/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        categories = {
            'A': {
                'name': 'Category A',
                'percentage': 1,
                'daily_minimum': 500,
                'monthly_minimum': 15000,
                'daily_sales_range': '3,000 - 5,000 TZS',
                'monthly_sales_range': '90,000 - 150,000 TZS',
                'business_types': 'Fruits, vegetables, small items',
                'physical_setup': 'Makeshift/Street'
            },
            'B': {
                'name': 'Category B',
                'percentage': 2,
                'daily_minimum': 1000,
                'monthly_minimum': 30000,
                'daily_sales_range': '8,000 - 10,000 TZS',
                'monthly_sales_range': '240,000 - 300,000 TZS',
                'business_types': 'Clothes, phone accessories, cooked food',
                'physical_setup': 'Market stall'
            },
            'C': {
                'name': 'Category C',
                'percentage': 3,
                'daily_minimum': 2000,
                'monthly_minimum': 60000,
                'daily_sales_range': '15,000 - 30,000 TZS',
                'monthly_sales_range': '450,000 - 900,000 TZS',
                'business_types': 'Electronics, furniture, wholesale',
                'physical_setup': 'Permanent shop'
            }
        }
        
        return Response({
            'success': True,
            'current_category': trader.category,
            'current_category_data': categories.get(trader.category, {}),
            'all_categories': categories
        }, status=status.HTTP_200_OK)


# =========================
# NOTIFICATION VIEWS
# =========================

class NotificationListView(APIView):
    """Get all notifications - GET /api/v1/trader/notifications/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        notifications = InAppNotification.objects.filter(
            recipient_type='trader',
            recipient_id=trader.id
        ).order_by('-created_at')
        
        serializer = InAppNotificationSerializer(notifications, many=True)
        
        return Response({
            'success': True,
            'notifications': serializer.data
        }, status=status.HTTP_200_OK)


class MarkNotificationReadView(APIView):
    """Mark notification as read - PUT /api/v1/trader/notifications/{id}/read/"""
    permission_classes = [IsAuthenticated]
    
    def put(self, request, notification_id):
        try:
            trader = request.user.trader_profile
            notification = InAppNotification.objects.get(
                id=notification_id,
                recipient_type='trader',
                recipient_id=trader.id
            )
        except InAppNotification.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Notification not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save()
        
        return Response({
            'success': True,
            'message': 'Notification marked as read'
        }, status=status.HTTP_200_OK)


class UnreadNotificationCountView(APIView):
    """Get unread notification count - GET /api/v1/trader/notifications/unread/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        count = InAppNotification.objects.filter(
            recipient_type='trader',
            recipient_id=trader.id,
            is_read=False
        ).count()
        
        return Response({
            'success': True,
            'unread_count': count
        }, status=status.HTTP_200_OK)


class MarkAllNotificationsReadView(APIView):
    """Mark all notifications as read - PUT /api/v1/trader/notifications/mark-all-read/"""
    permission_classes = [IsAuthenticated]
    
    def put(self, request):
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        unread_notifications = InAppNotification.objects.filter(
            recipient_type='trader',
            recipient_id=trader.id,
            is_read=False
        )
        
        count = unread_notifications.count()
        unread_notifications.update(is_read=True, read_at=timezone.now())
        
        return Response({
            'success': True,
            'message': f'Successfully marked {count} notification(s) as read',
            'count': count
        }, status=status.HTTP_200_OK)


class DeleteAllReadNotificationsView(APIView):
    """Delete all read notifications - DELETE /api/v1/trader/notifications/delete-read/"""
    permission_classes = [IsAuthenticated]
    
    def delete(self, request):
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        read_notifications = InAppNotification.objects.filter(
            recipient_type='trader',
            recipient_id=trader.id,
            is_read=True
        )
        
        count = read_notifications.count()
        read_notifications.delete()
        
        return Response({
            'success': True,
            'message': f'Successfully deleted {count} read notification(s)',
            'count': count
        }, status=status.HTTP_200_OK)


# =========================
# ADMIN - STAFF MANAGEMENT
# =========================

class StaffRegisterView(APIView):
    """Admin registers authority staff - POST /api/v1/admin/authorities/register/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Only admin can register authority staff'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = AuthorityProfileCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        
        user = User.objects.create_user(
            username=data['username'],
            password=data['password'],
            email=data['email'],
            full_name=data['full_name'],
            user_type='authority',
            is_active=True
        )
        
        staff = AuthorityProfile.objects.create(
            user=user,
            employee_id=data['employee_id'],
            full_name=data['full_name'],
            email=data['email'],
            phone_number=data.get('phone_number', ''),
            role_title=data.get('role_title', ''),
            department=data.get('department', ''),
            permissions=data.get('permissions', []),
            assigned_zone=data.get('assigned_zone', ''),
            supervisor_id=data.get('supervisor_id'),
            is_active=True
        )
        
        return Response({
            'success': True,
            'message': f'Staff {staff.full_name} registered successfully',
            'staff_id': staff.id,
            'permissions_assigned': staff.permissions
        }, status=status.HTTP_201_CREATED)


class StaffListView(APIView):
    """Get all authority staff - GET /api/v1/admin/authorities/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Only admin can view all staff'
            }, status=status.HTTP_403_FORBIDDEN)
        
        staff_list = AuthorityProfile.objects.all()
        
        zone = request.query_params.get('zone')
        if zone:
            staff_list = staff_list.filter(assigned_zone=zone)
        
        is_active = request.query_params.get('is_active')
        if is_active is not None:
            staff_list = staff_list.filter(is_active=is_active.lower() == 'true')
        
        serializer = AuthorityProfileSerializer(staff_list, many=True)
        
        return Response({
            'success': True,
            'count': staff_list.count(),
            'staff': serializer.data
        }, status=status.HTTP_200_OK)


class StaffDetailView(APIView):
    """Get, Update, Delete authority staff - GET/PUT/DELETE /api/v1/admin/authorities/{id}/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request, staff_id):
        """Get authority staff details"""
        if request.user.user_type != 'admin' and not hasattr(request.user, 'authority_profile'):
            return Response({
                'success': False,
                'error': 'Access denied'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = AuthorityProfile.objects.get(id=staff_id)
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = AuthorityProfileSerializer(staff)
        
        return Response({
            'success': True,
            'staff': serializer.data
        }, status=status.HTTP_200_OK)
    
    def put(self, request, staff_id):
        """Update authority staff"""
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Only admin can update staff'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = AuthorityProfile.objects.get(id=staff_id)
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        data = request.data
        
        if 'full_name' in data:
            staff.full_name = data['full_name']
            staff.user.full_name = data['full_name']
            staff.user.save()
        if 'email' in data:
            staff.email = data['email']
            staff.user.email = data['email']
            staff.user.save()
        if 'phone_number' in data:
            staff.phone_number = data['phone_number']
        if 'role_title' in data:
            staff.role_title = data['role_title']
        if 'department' in data:
            staff.department = data['department']
        if 'assigned_zone' in data:
            staff.assigned_zone = data['assigned_zone']
        if 'permissions' in data:
            staff.permissions = data['permissions']
        
        staff.save()
        
        StaffCommunicationService.log_activity(
            staff=request.user.authority_profile if hasattr(request.user, 'authority_profile') else None,
            action_type='edit',
            action_description=f'Updated staff {staff.full_name}',
            affected_entity='AuthorityProfile',
            affected_id=staff.id
        )
        
        return Response({
            'success': True,
            'message': 'Staff updated successfully',
            'staff': AuthorityProfileSerializer(staff).data
        }, status=status.HTTP_200_OK)
    
    def delete(self, request, staff_id):
        """Delete authority staff"""
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Only admin can delete staff'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = AuthorityProfile.objects.get(id=staff_id)
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        staff_name = staff.full_name
        user = staff.user
        staff.delete()
        user.delete()
        
        StaffCommunicationService.log_activity(
            staff=request.user.authority_profile if hasattr(request.user, 'authority_profile') else None,
            action_type='delete',
            action_description=f'Deleted staff {staff_name}',
            affected_entity='AuthorityProfile',
            affected_id=staff_id
        )
        
        return Response({
            'success': True,
            'message': 'Staff deleted successfully'
        }, status=status.HTTP_200_OK)


class UpdateStaffPermissionsView(APIView):
    """Update staff permissions - PUT /api/v1/admin/authorities/{id}/permissions/"""
    permission_classes = [IsAuthenticated]
    
    def put(self, request, staff_id):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Only admin can update staff permissions'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = AuthorityProfile.objects.get(id=staff_id)
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        new_permissions = request.data.get('permissions', [])
        staff.permissions = new_permissions
        staff.save()
        
        StaffCommunicationService.log_activity(
            staff=request.user.authority_profile if hasattr(request.user, 'authority_profile') else None,
            action_type='edit',
            action_description=f'Updated permissions for {staff.full_name}',
            affected_entity='AuthorityProfile',
            affected_id=staff.id
        )
        
        return Response({
            'success': True,
            'message': f'Permissions updated for {staff.full_name}',
            'permissions': staff.permissions
        }, status=status.HTTP_200_OK)


class ToggleStaffStatusView(APIView):
    """Activate/Deactivate staff - PUT /api/v1/admin/authorities/{id}/toggle-status/"""
    permission_classes = [IsAuthenticated]
    
    def put(self, request, staff_id):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Only admin can change staff status'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = AuthorityProfile.objects.get(id=staff_id)
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        staff.is_active = not staff.is_active
        staff.save()
        
        StaffCommunicationService.log_activity(
            staff=request.user.authority_profile if hasattr(request.user, 'authority_profile') else None,
            action_type='edit',
            action_description=f'{"Activated" if staff.is_active else "Deactivated"} staff {staff.full_name}',
            affected_entity='AuthorityProfile',
            affected_id=staff.id
        )
        
        return Response({
            'success': True,
            'message': f'Staff {staff.full_name} {"activated" if staff.is_active else "deactivated"}',
            'is_active': staff.is_active
        }, status=status.HTTP_200_OK)


# =========================
# AUTHORITY - TRADERS MANAGEMENT (P011)
# =========================

class AuthorityTraderListView(APIView):
    """
    Get all traders - GET /api/v1/authority/traders/
    Authority staff with permission P011 can view all traders
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        # Check if user is authority staff
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = request.user.authority_profile
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Check permission P011 (Manage Traders) or P006 (View Basic Data)
        if not staff.has_permission('P011') and not staff.has_permission('P006'):
            return Response({
                'success': False,
                'error': 'Permission denied. P011 or P006 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # Get query parameters for filtering
        zone = request.query_params.get('zone')
        status_filter = request.query_params.get('status')
        category = request.query_params.get('category')
        search = request.query_params.get('search')
        
        # Base queryset
        traders = TraderProfile.objects.select_related('user').all()
        
        # Apply filters
        if zone and staff.has_permission('P018'):
            # P018 (View All Data) can see all zones
            pass
        elif zone:
            traders = traders.filter(assigned_zone=zone)
        elif not staff.has_permission('P018'):
            # Without P018, only see traders in their zone
            traders = traders.filter(assigned_zone=staff.assigned_zone)
        
        if status_filter:
            traders = traders.filter(status=status_filter)
        
        if category:
            traders = traders.filter(category=category)
        
        if search:
            traders = traders.filter(
                Q(trader_id_code__icontains=search) |
                Q(user__full_name__icontains=search) |
                Q(user__phone_number__icontains=search) |
                Q(business_type__icontains=search)
            )
        
        # Order by latest first
        traders = traders.order_by('-created_at')
        
        # Pagination
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        start = (page - 1) * page_size
        end = start + page_size
        total = traders.count()
        
        serializer = TraderProfileSerializer(traders[start:end], many=True)
        
        return Response({
            'success': True,
            'traders': serializer.data,
            'pagination': {
                'current_page': page,
                'page_size': page_size,
                'total_items': total,
                'total_pages': (total + page_size - 1) // page_size
            }
        }, status=status.HTTP_200_OK)


class AuthorityTraderDetailView(APIView):
    """
    Get single trader details - GET /api/v1/authority/traders/<id>/
    Authority staff with permission P011 can view trader details
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, trader_id):
        # Check if user is authority staff
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = request.user.authority_profile
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Check permission P011 (Manage Traders) or P006 (View Basic Data)
        if not staff.has_permission('P011') and not staff.has_permission('P006'):
            return Response({
                'success': False,
                'error': 'Permission denied. P011 or P006 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            trader = TraderProfile.objects.select_related('user').get(id=trader_id)
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Check zone access (unless user has P018)
        if not staff.has_permission('P018') and trader.assigned_zone != staff.assigned_zone:
            return Response({
                'success': False,
                'error': 'Access denied. Trader not in your zone.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = TraderProfileSerializer(trader)
        
        return Response({
            'success': True,
            'trader': serializer.data
        }, status=status.HTTP_200_OK)


class AuthorityTraderCreateView(APIView):
    """
    Create new trader - POST /api/v1/authority/traders/create/
    Authority staff with permission P012 can register new traders
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        # Check if user is authority staff
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = request.user.authority_profile
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Check permission P012 (Register Traders)
        if not staff.has_permission('P012'):
            return Response({
                'success': False,
                'error': 'Permission denied. P012 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        data = request.data
        
        # Validate required fields
        required_fields = ['full_name', 'phone_number', 'pin', 'business_type', 'category']
        for field in required_fields:
            if not data.get(field):
                return Response({
                    'success': False,
                    'error': f'{field} is required'
                }, status=status.HTTP_400_BAD_REQUEST)
        
        # Check if phone number already exists
        if User.objects.filter(phone_number=data['phone_number']).exists():
            return Response({
                'success': False,
                'error': 'Phone number already registered'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Create user
        user = User.objects.create_user(
            username=data['phone_number'],
            password=make_password(data['pin']),
            phone_number=data['phone_number'],
            full_name=data['full_name'],
            email=data.get('email', ''),
            user_type='trader',
            is_active=True
        )
        
        # Create trader profile
        trader = TraderProfile.objects.create(
            user=user,
            trader_id_code=AuthService.generate_trader_id(),
            business_type=data.get('business_type', ''),
            physical_setup=data.get('physical_setup', ''),
            location=data.get('location', ''),
            category=data.get('category', 'B'),
            payment_mode=data.get('payment_mode', 'daily'),
            estimated_sales=data.get('estimated_sales', 0),
            assigned_zone=staff.assigned_zone,
            registered_by=staff,
            status='active'
        )
        
        StaffCommunicationService.log_activity(
            staff=staff,
            action_type='create',
            action_description=f'Registered new trader: {trader.user.full_name} (ID: {trader.trader_id_code})',
            affected_entity='TraderProfile',
            affected_id=trader.id
        )
        
        return Response({
            'success': True,
            'message': f'Trader {trader.user.full_name} registered successfully',
            'trader_id': trader.trader_id_code,
            'trader': {
                'id': trader.id,
                'trader_id': trader.trader_id_code,
                'full_name': trader.user.full_name,
                'phone_number': trader.user.phone_number,
                'email': trader.user.email,
                'business_type': trader.business_type,
                'physical_setup': trader.physical_setup,
                'location': trader.location,
                'category': trader.category,
                'payment_mode': trader.payment_mode,
                'estimated_sales': trader.estimated_sales,
                'status': trader.status,
            },
            'temporary_pin': data['pin']
        }, status=status.HTTP_201_CREATED)


# apps/core/views.py - Update AuthorityTraderUpdateView

class AuthorityTraderUpdateView(APIView):
    """
    Update trader - PUT /api/v1/authority/traders/<id>/update/
    Authority staff with permission P011 can update traders
    """
    permission_classes = [IsAuthenticated]
    
    def put(self, request, trader_id):
        # Check if user is authority staff
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = request.user.authority_profile
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Check permission P011 (Manage Traders)
        if not staff.has_permission('P011'):
            return Response({
                'success': False,
                'error': 'Permission denied. P011 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            trader = TraderProfile.objects.select_related('user').get(id=trader_id)
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        data = request.data
        
        # ✅ Update User fields
        if 'full_name' in data:
            trader.user.full_name = data['full_name']
            trader.user.save()
        
        if 'phone_number' in data:
            if User.objects.filter(phone_number=data['phone_number']).exclude(id=trader.user.id).exists():
                return Response({
                    'success': False,
                    'error': 'Phone number already registered to another user'
                }, status=status.HTTP_400_BAD_REQUEST)
            trader.user.phone_number = data['phone_number']
            trader.user.save()
        
        if 'email' in data and data['email']:
            if User.objects.filter(email=data['email']).exclude(id=trader.user.id).exists():
                return Response({
                    'success': False,
                    'error': 'Email already registered to another user'
                }, status=status.HTTP_400_BAD_REQUEST)
            trader.user.email = data['email']
            trader.user.save()
        
        # ✅ Update TraderProfile fields
        updatable_fields = [
            'business_type', 'physical_setup', 'location', 
            'category', 'payment_mode', 'estimated_sales'
        ]
        
        # Track if location changed
        location_changed = False
        old_location = trader.location
        
        for field in updatable_fields:
            if field in data:
                setattr(trader, field, data[field])
                if field == 'location' and data[field] != old_location:
                    location_changed = True
        
        # ✅ AUTO-ASSIGN ZONE IF LOCATION CHANGED
        if location_changed:
            from .services import ZoneService
            new_zone = ZoneService.assign_zone_to_trader(trader.location)
            
            if new_zone and trader.assigned_zone != new_zone:
                old_zone = trader.assigned_zone
                trader.assigned_zone = new_zone
                
                # Log zone change
                from .models import ZoneAssignmentLog
                ZoneAssignmentLog.objects.create(
                    trader=trader,
                    old_zone=old_zone,
                    new_zone=new_zone,
                    assigned_by=staff,
                    assignment_method='auto',
                    reason=f'Zone auto-assigned from location: {trader.location}',
                    location_used=trader.location
                )
                
                # Update zone counts
                if old_zone:
                    old_zone_obj = ZoneService.get_zone_by_name(old_zone)
                    if old_zone_obj:
                        old_zone_obj.update_counts()
                
                if new_zone:
                    new_zone_obj = ZoneService.get_zone_by_name(new_zone)
                    if new_zone_obj:
                        new_zone_obj.update_counts()
        
        trader.save()
        
        # ✅ Log activity
        from .services import StaffCommunicationService
        StaffCommunicationService.log_activity(
            staff=staff,
            action_type='edit',
            action_description=f'Updated trader: {trader.user.full_name} (ID: {trader.trader_id_code})',
            affected_entity='TraderProfile',
            affected_id=trader.id
        )
        
        # ✅ Get zone details for response
        zone_info = None
        if trader.assigned_zone:
            try:
                from .models import Zone
                zone = Zone.objects.get(name=trader.assigned_zone)
                zone_info = {
                    'name': zone.name,
                    'code': zone.code,
                    'region': zone.region,
                    'district': zone.district
                }
            except Zone.DoesNotExist:
                pass
        
        # ✅ Return updated trader data
        return Response({
            'success': True,
            'message': 'Trader updated successfully',
            'trader': {
                'id': trader.id,
                'trader_id': trader.trader_id_code,
                'full_name': trader.user.full_name,
                'phone_number': trader.user.phone_number,
                'email': trader.user.email,
                'business_type': trader.business_type,
                'physical_setup': trader.physical_setup,
                'location': trader.location,
                'category': trader.category,
                'payment_mode': trader.payment_mode,
                'estimated_sales': trader.estimated_sales,
                'status': trader.status,
                'assigned_zone': trader.assigned_zone,
                'zone_info': zone_info,
                'photo_url': trader.user.photo.url if trader.user.photo else None,
            }
        }, status=status.HTTP_200_OK)

class AuthorityTraderDeleteView(APIView):
    """
    Delete trader - DELETE /api/v1/authority/traders/<id>/delete/
    Authority staff with permission P011 can delete traders
    """
    permission_classes = [IsAuthenticated]
    
    def delete(self, request, trader_id):
        # Check if user is authority staff
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = request.user.authority_profile
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Check permission P011 (Manage Traders)
        if not staff.has_permission('P011'):
            return Response({
                'success': False,
                'error': 'Permission denied. P011 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            trader = TraderProfile.objects.get(id=trader_id)
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # ✅ FIXED: Use trader.user.full_name (not trader.full_name)
        trader_name = trader.user.full_name
        trader_id_code = trader.trader_id_code
        user = trader.user
        
        trader.delete()
        user.delete()
        
        StaffCommunicationService.log_activity(
            staff=staff,
            action_type='delete',
            action_description=f'Deleted trader: {trader_name} (ID: {trader_id_code})',
            affected_entity='TraderProfile',
            affected_id=trader_id
        )
        
        return Response({
            'success': True,
            'message': 'Trader deleted successfully'
        }, status=status.HTTP_200_OK)


class AuthorityTraderUploadPhotoView(APIView):
    """Upload trader photo - POST /api/v1/authority/traders/<id>/upload-photo/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request, trader_id):
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = request.user.authority_profile
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if not staff.has_permission('P011'):
            return Response({
                'success': False,
                'error': 'Permission denied. P011 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            trader = TraderProfile.objects.get(id=trader_id)
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        photo = request.FILES.get('photo')
        if not photo:
            return Response({
                'success': False,
                'error': 'No photo provided'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Save photo to user model
        trader.user.photo = photo
        trader.user.save()
        
        return Response({
            'success': True,
            'message': 'Photo uploaded successfully',
            'photo_url': trader.user.photo.url if trader.user.photo else None
        }, status=status.HTTP_200_OK)


# =========================
# STAFF TASK MANAGEMENT
# =========================

class TaskCreateView(APIView):
    """Create task for staff - POST /api/v1/authority/tasks/create/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if not hasattr(request.user, 'authority_profile'):
            return Response({
                'success': False,
                'error': 'Only authority staff can create tasks'
            }, status=status.HTTP_403_FORBIDDEN)
        
        staff = request.user.authority_profile
        if not staff.has_permission('P016'):
            return Response({
                'success': False,
                'error': 'You do not have permission to assign tasks'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = StaffTaskCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        
        task = StaffTask.objects.create(
            title=data['title'],
            description=data['description'],
            assigned_to_id=data['assigned_to'],
            assigned_by=staff,
            priority=data.get('priority', 'medium'),
            due_date=data['due_date'],
            notes=data.get('notes', '')
        )
        
        if task.assigned_to.phone_number:
            NotificationService.send_sms(
                phone_number=task.assigned_to.phone_number,
                message=f"New task assigned: {task.title}. Due: {task.due_date}",
                recipient=task.assigned_to.user
            )
        
        StaffCommunicationService.log_activity(
            staff=staff,
            action_type='create',
            action_description=f'Created task "{task.title}" for {task.assigned_to.full_name}',
            affected_entity='StaffTask',
            affected_id=task.id
        )
        
        return Response({
            'success': True,
            'message': 'Task created successfully',
            'task_id': task.id
        }, status=status.HTTP_201_CREATED)


class MyTasksView(APIView):
    """Get tasks assigned to current staff - GET /api/v1/authority/tasks/my/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if not hasattr(request.user, 'authority_profile'):
            return Response({
                'success': False,
                'error': 'Only authority staff can view tasks'
            }, status=status.HTTP_403_FORBIDDEN)
        
        staff = request.user.authority_profile
        tasks = StaffTask.objects.filter(assigned_to=staff).order_by('-priority', 'due_date')
        
        status_filter = request.query_params.get('status')
        if status_filter:
            tasks = tasks.filter(status=status_filter)
        
        serializer = StaffTaskSerializer(tasks, many=True)
        
        return Response({
            'success': True,
            'count': tasks.count(),
            'tasks': serializer.data
        }, status=status.HTTP_200_OK)


class UpdateTaskStatusView(APIView):
    """Update task status - PUT /api/v1/authority/tasks/{id}/status/"""
    permission_classes = [IsAuthenticated]
    
    def put(self, request, task_id):
        if not hasattr(request.user, 'authority_profile'):
            return Response({
                'success': False,
                'error': 'Only authority staff can update tasks'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            task = StaffTask.objects.get(id=task_id)
        except StaffTask.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Task not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        staff = request.user.authority_profile
        if task.assigned_to.id != staff.id and task.assigned_by.id != staff.id:
            return Response({
                'success': False,
                'error': 'You are not authorized to update this task'
            }, status=status.HTTP_403_FORBIDDEN)
        
        new_status = request.data.get('status')
        if new_status:
            task.status = new_status
            if new_status == 'completed':
                task.completed_at = timezone.now()
            task.save()
            
            StaffCommunicationService.log_activity(
                staff=staff,
                action_type='edit',
                action_description=f'Updated task "{task.title}" status to {new_status}',
                affected_entity='StaffTask',
                affected_id=task.id
            )
        
        return Response({
            'success': True,
            'message': 'Task updated successfully',
            'status': task.status
        }, status=status.HTTP_200_OK)


# =========================
# STAFF MESSAGING
# =========================

class SendMessageView(APIView):
    """Send message to staff - POST /api/v1/authority/messages/send/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if not hasattr(request.user, 'authority_profile'):
            return Response({
                'success': False,
                'error': 'Only authority staff can send messages'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = StaffMessageCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        sender = request.user.authority_profile
        
        receiver = None
        receiver_role = None
        receiver_zone = None
        
        if 'receiver_id' in data and data['receiver_id']:
            receiver = AuthorityProfile.objects.get(id=data['receiver_id'])
        if 'receiver_role' in data:
            receiver_role = data['receiver_role']
        if 'receiver_zone' in data:
            receiver_zone = data['receiver_zone']
        
        message = StaffMessage.objects.create(
            sender=sender,
            receiver=receiver,
            receiver_role=receiver_role,
            receiver_zone=receiver_zone,
            message_type=data.get('message_type', 'direct'),
            subject=data['subject'],
            message=data['message'],
            is_urgent=data.get('is_urgent', False)
        )
        
        if message.is_urgent and receiver and receiver.phone_number:
            NotificationService.send_sms(
                phone_number=receiver.phone_number,
                message=f"URGENT: {message.subject} from {sender.full_name}",
                recipient=receiver.user
            )
        
        return Response({
            'success': True,
            'message': 'Message sent successfully',
            'message_id': message.id
        }, status=status.HTTP_201_CREATED)


class InboxView(APIView):
    """Get received messages - GET /api/v1/authority/messages/inbox/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if not hasattr(request.user, 'authority_profile'):
            return Response({
                'success': False,
                'error': 'Only authority staff can view messages'
            }, status=status.HTTP_403_FORBIDDEN)
        
        staff = request.user.authority_profile
        messages = StaffMessage.objects.filter(
            Q(receiver=staff) | Q(receiver_role=staff.role_title) | Q(receiver_zone=staff.assigned_zone)
        ).order_by('-created_at')
        
        mark_read = request.query_params.get('mark_read')
        if mark_read:
            messages.filter(is_read=False).update(is_read=True, read_at=timezone.now())
        
        serializer = StaffMessageSerializer(messages, many=True)
        
        unread_count = StaffMessage.objects.filter(
            Q(receiver=staff) | Q(receiver_role=staff.role_title) | Q(receiver_zone=staff.assigned_zone),
            is_read=False
        ).count()
        
        return Response({
            'success': True,
            'unread_count': unread_count,
            'messages': serializer.data
        }, status=status.HTTP_200_OK)


class MarkMessageReadView(APIView):
    """Mark message as read - PUT /api/v1/authority/messages/{id}/read/"""
    permission_classes = [IsAuthenticated]
    
    def put(self, request, message_id):
        if not hasattr(request.user, 'authority_profile'):
            return Response({
                'success': False,
                'error': 'Only authority staff can mark messages'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            message = StaffMessage.objects.get(id=message_id)
        except StaffMessage.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Message not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        message.is_read = True
        message.read_at = timezone.now()
        message.save()
        
        return Response({
            'success': True,
            'message': 'Message marked as read'
        }, status=status.HTTP_200_OK)


# =========================
# STAFF ACTIVITY FEED
# =========================

class StaffActivityFeedView(APIView):
    """Get staff activity feed - GET /api/v1/authority/activities/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if not hasattr(request.user, 'authority_profile'):
            return Response({
                'success': False,
                'error': 'Only authority staff can view activities'
            }, status=status.HTTP_403_FORBIDDEN)
        
        staff = request.user.authority_profile
        
        if staff.has_permission('P015'):
            activities = StaffActivityLog.objects.all()
        else:
            activities = StaffActivityLog.objects.filter(
                staff__assigned_zone=staff.assigned_zone
            )
        
        activities = activities.order_by('-created_at')[:50]
        
        serializer = StaffActivityLogSerializer(activities, many=True)
        
        return Response({
            'success': True,
            'activities': serializer.data
        }, status=status.HTTP_200_OK)


# =========================
# ZONE MANAGEMENT
# =========================

class ZoneListView(APIView):
    """Get all zones - GET /api/v1/authority/zones/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        zones = StaffZone.objects.filter(is_active=True)
        serializer = StaffZoneSerializer(zones, many=True)
        
        return Response({
            'success': True,
            'zones': serializer.data
        }, status=status.HTTP_200_OK)

# apps/core/views.py - Add after AuthorityScanVerifyView

# =========================
# TRADER LOCATION TRACKING (Real-time via Cache)
# =========================

# In-memory cache key for trader locations
TRADER_LOCATIONS_CACHE_KEY = 'trader_locations'

class TraderUpdateLocationView(APIView):
    """
    Trader updates location - stored in cache only (no database)
    POST /api/v1/trader/location/update/
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        # Check if user is trader
        if not hasattr(request.user, 'trader_profile'):
            return Response({
                'success': False,
                'error': 'Only traders can update location'
            }, status=403)
        
        trader = request.user.trader_profile
        
        latitude = request.data.get('latitude')
        longitude = request.data.get('longitude')
        accuracy = request.data.get('accuracy', 0)
        
        if not latitude or not longitude:
            return Response({
                'success': False,
                'error': 'Latitude and longitude are required'
            }, status=400)
        
        # Get current cached locations
        locations = cache.get(TRADER_LOCATIONS_CACHE_KEY, {})
        
        # Update trader location in cache
        locations[trader.id] = {
            'trader_id': trader.trader_id_code,
            'trader_name': trader.user.full_name,
            'phone_number': trader.user.phone_number,
            'latitude': float(latitude),
            'longitude': float(longitude),
            'accuracy': int(accuracy),
            'last_update': timezone.now().isoformat(),
            'zone': trader.assigned_zone,
            'is_active': True,
            'status': trader.status,
        }
        
        # Save back to cache (expires after 10 minutes if no update)
        cache.set(TRADER_LOCATIONS_CACHE_KEY, locations, timeout=600)
        
        return Response({
            'success': True,
            'message': 'Location updated',
            'timestamp': timezone.now().isoformat(),
        })


class AuthorityTradersLocationsView(APIView):
    """
    Get real-time trader locations from cache
    GET /api/v1/authority/traders/locations/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        # Check if user is authority
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=403)
        
        staff = request.user.authority_profile
        
        # Get locations from cache
        locations = cache.get(TRADER_LOCATIONS_CACHE_KEY, {})
        
        # Filter by zone (unless P018)
        if not staff.has_permission('P018') and staff.assigned_zone:
            locations = {
                k: v for k, v in locations.items() 
                if v.get('zone') == staff.assigned_zone
            }
        
        # Convert to list
        traders = list(locations.values())
        
        return Response({
            'success': True,
            'count': len(traders),
            'traders': traders,
            'last_update': timezone.now().isoformat(),
        })


class AuthorityTraderLocationHistoryView(APIView):
    """
    Get movement history for a specific trader (from cache)
    GET /api/v1/authority/traders/locations/history/?trader_id=xxx
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=403)
        
        trader_id = request.query_params.get('trader_id')
        if not trader_id:
            return Response({
                'success': False,
                'error': 'trader_id is required'
            }, status=400)
        
        # Get history from cache (or you can maintain a separate cache for history)
        history_key = f'trader_location_history_{trader_id}'
        history = cache.get(history_key, [])
        
        # Return last 50 locations
        return Response({
            'success': True,
            'trader_id': trader_id,
            'history': history[-50:],
        })


class ZoneCreateView(APIView):
    """Create new zone - POST /api/v1/admin/zones/create/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Only admin can create zones'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = StaffZoneSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        zone = serializer.save()
        
        return Response({
            'success': True,
            'message': 'Zone created successfully',
            'zone': serializer.data
        }, status=status.HTTP_201_CREATED)


# =========================
# AUTHORITY SETTINGS - LEVY CATEGORIES (P003)
# =========================

class LevyCategoryListView(APIView):
    """Get all levy categories - GET /api/v1/authority/settings/categories/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if hasattr(request.user, 'authority_profile'):
            if not request.user.authority_profile.has_permission('P003'):
                return Response({
                    'success': False,
                    'error': 'Permission denied. P003 required.'
                }, status=status.HTTP_403_FORBIDDEN)
        
        categories = LevyCategory.objects.all()
        serializer = LevyCategorySerializer(categories, many=True)
        
        return Response({
            'success': True,
            'count': categories.count(),
            'categories': serializer.data
        }, status=status.HTTP_200_OK)


class LevyCategoryCreateView(APIView):
    """Create new levy category - POST /api/v1/authority/settings/categories/create/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if not request.user.authority_profile.has_permission('P003'):
            return Response({
                'success': False,
                'error': 'Permission denied. P003 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = LevyCategoryCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        
        category = LevyCategory.objects.create(
            code=data['code'],
            name=data['name'],
            percentage=data['percentage'],
            daily_minimum=data['daily_minimum'],
            min_daily_sales=data.get('min_daily_sales'),
            max_daily_sales=data.get('max_daily_sales'),
            description=data.get('description', ''),
            display_order=data.get('display_order', 0),
            color=data.get('color', '#1A5F7A'),
            created_by=request.user.authority_profile
        )
        
        PenaltyConfig.objects.create(
            category=category,
            penalty_type='percentage',
            penalty_value=10,
            min_penalty=0,
            max_penalty=None,
            updated_by=request.user.authority_profile
        )
        
        return Response({
            'success': True,
            'message': f'Category {category.code} created successfully',
            'category': LevyCategorySerializer(category).data
        }, status=status.HTTP_201_CREATED)


class LevyCategoryDetailView(APIView):
    """Get, update, delete levy category - GET/PUT/DELETE /api/v1/authority/settings/categories/{code}/"""
    permission_classes = [IsAuthenticated]
    
    def get_category(self, code):
        try:
            return LevyCategory.objects.get(code=code.upper())
        except LevyCategory.DoesNotExist:
            return None
    
    def get(self, request, code):
        category = self.get_category(code)
        if not category:
            return Response({
                'success': False,
                'error': 'Category not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = LevyCategorySerializer(category)
        return Response({
            'success': True,
            'category': serializer.data
        }, status=status.HTTP_200_OK)
    
    def put(self, request, code):
        if not request.user.authority_profile.has_permission('P003'):
            return Response({
                'success': False,
                'error': 'Permission denied. P003 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        category = self.get_category(code)
        if not category:
            return Response({
                'success': False,
                'error': 'Category not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = LevyCategoryCreateSerializer(data=request.data, partial=True)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        
        for key, value in data.items():
            setattr(category, key, value)
        
        category.save()
        
        return Response({
            'success': True,
            'message': f'Category {category.code} updated successfully',
            'category': LevyCategorySerializer(category).data
        }, status=status.HTTP_200_OK)
    
    def delete(self, request, code):
        if not request.user.authority_profile.has_permission('P003'):
            return Response({
                'success': False,
                'error': 'Permission denied. P003 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        category = self.get_category(code)
        if not category:
            return Response({
                'success': False,
                'error': 'Category not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if TraderProfile.objects.filter(category=category.code).exists():
            return Response({
                'success': False,
                'error': f'Cannot delete category {code}. There are traders assigned to this category.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        category.delete()
        
        return Response({
            'success': True,
            'message': f'Category {code} deleted successfully'
        }, status=status.HTTP_200_OK)


class LevyCategoryToggleView(APIView):
    """Activate/Deactivate category - PATCH /api/v1/authority/settings/categories/{code}/toggle/"""
    permission_classes = [IsAuthenticated]
    
    def patch(self, request, code):
        if not request.user.authority_profile.has_permission('P003'):
            return Response({
                'success': False,
                'error': 'Permission denied. P003 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            category = LevyCategory.objects.get(code=code.upper())
        except LevyCategory.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Category not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        category.is_active = not category.is_active
        category.save()
        
        return Response({
            'success': True,
            'message': f'Category {code} {"activated" if category.is_active else "deactivated"}',
            'is_active': category.is_active
        }, status=status.HTTP_200_OK)


# =========================
# AUTHORITY SETTINGS - PENALTIES
# =========================

class PenaltyConfigListView(APIView):
    """Get all penalty configurations - GET /api/v1/authority/settings/penalties/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        penalties = PenaltyConfig.objects.select_related('category').all()
        serializer = PenaltyConfigSerializer(penalties, many=True)
        
        return Response({
            'success': True,
            'penalties': serializer.data
        }, status=status.HTTP_200_OK)


class PenaltyConfigUpdateView(APIView):
    """Update penalty configuration - PUT /api/v1/authority/settings/penalties/{category_code}/"""
    permission_classes = [IsAuthenticated]
    
    def put(self, request, category_code):
        if not request.user.authority_profile.has_permission('P003'):
            return Response({
                'success': False,
                'error': 'Permission denied. P003 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            category = LevyCategory.objects.get(code=category_code.upper())
            penalty = PenaltyConfig.objects.get(category=category)
        except LevyCategory.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Category not found'
            }, status=status.HTTP_404_NOT_FOUND)
        except PenaltyConfig.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Penalty configuration not found for this category'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = PenaltyConfigUpdateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        
        penalty.penalty_type = data['penalty_type']
        penalty.penalty_value = data['penalty_value']
        penalty.min_penalty = data.get('min_penalty', 0)
        penalty.max_penalty = data.get('max_penalty')
        penalty.updated_by = request.user.authority_profile
        penalty.save()
        
        return Response({
            'success': True,
            'message': f'Penalty configuration updated for Category {category_code}',
            'penalty': PenaltyConfigSerializer(penalty).data
        }, status=status.HTTP_200_OK)


# =========================
# AUTHORITY SETTINGS - PAYMENT MODES (P008)
# =========================

class PaymentModeListView(APIView):
    """Get all payment modes - GET /api/v1/authority/settings/payment-modes/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        modes = PaymentMode.objects.all()
        serializer = PaymentModeSerializer(modes, many=True)
        
        return Response({
            'success': True,
            'count': modes.count(),
            'payment_modes': serializer.data
        }, status=status.HTTP_200_OK)


class PaymentModeCreateView(APIView):
    """Create new payment mode - POST /api/v1/authority/settings/payment-modes/create/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if not request.user.authority_profile.has_permission('P008'):
            return Response({
                'success': False,
                'error': 'Permission denied. P008 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = PaymentModeCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        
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
            created_by=request.user.authority_profile
        )
        
        return Response({
            'success': True,
            'message': f'Payment mode "{mode.name}" created successfully',
            'payment_mode': PaymentModeSerializer(mode).data
        }, status=status.HTTP_201_CREATED)


class PaymentModeDetailView(APIView):
    """Get, update, delete payment mode - GET/PUT/DELETE /api/v1/authority/settings/payment-modes/{id}/"""
    permission_classes = [IsAuthenticated]
    
    def get_mode(self, mode_id):
        try:
            return PaymentMode.objects.get(id=mode_id)
        except PaymentMode.DoesNotExist:
            return None
    
    def get(self, request, mode_id):
        mode = self.get_mode(mode_id)
        if not mode:
            return Response({
                'success': False,
                'error': 'Payment mode not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = PaymentModeSerializer(mode)
        return Response({
            'success': True,
            'payment_mode': serializer.data
        }, status=status.HTTP_200_OK)
    
    def put(self, request, mode_id):
        if not request.user.authority_profile.has_permission('P008'):
            return Response({
                'success': False,
                'error': 'Permission denied. P008 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        mode = self.get_mode(mode_id)
        if not mode:
            return Response({
                'success': False,
                'error': 'Payment mode not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = PaymentModeCreateSerializer(data=request.data, partial=True)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        
        if data.get('is_default'):
            PaymentMode.objects.filter(is_default=True).exclude(id=mode_id).update(is_default=False)
        
        for key, value in data.items():
            setattr(mode, key, value)
        
        mode.save()
        
        return Response({
            'success': True,
            'message': f'Payment mode "{mode.name}" updated successfully',
            'payment_mode': PaymentModeSerializer(mode).data
        }, status=status.HTTP_200_OK)
    
    def delete(self, request, mode_id):
        if not request.user.authority_profile.has_permission('P008'):
            return Response({
                'success': False,
                'error': 'Permission denied. P008 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        mode = self.get_mode(mode_id)
        if not mode:
            return Response({
                'success': False,
                'error': 'Payment mode not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if mode.is_default:
            return Response({
                'success': False,
                'error': 'Cannot delete the default payment mode. Set another mode as default first.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        mode.delete()
        
        return Response({
            'success': True,
            'message': f'Payment mode "{mode.name}" deleted successfully'
        }, status=status.HTTP_200_OK)


# =========================
# AUTHORITY SETTINGS - DECLARATION
# =========================

class DeclarationSettingsView(APIView):
    """Get/Update declaration settings - GET/PUT /api/v1/authority/settings/declaration/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        settings = DeclarationSettings.objects.first()
        if not settings:
            settings = DeclarationSettings.objects.create()
        
        serializer = DeclarationSettingsSerializer(settings)
        
        return Response({
            'success': True,
            'settings': serializer.data
        }, status=status.HTTP_200_OK)
    
    def put(self, request):
        if not request.user.authority_profile.has_permission('P003'):
            return Response({
                'success': False,
                'error': 'Permission denied. P003 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        settings = DeclarationSettings.objects.first()
        if not settings:
            settings = DeclarationSettings.objects.create()
        
        serializer = DeclarationSettingsSerializer(settings, data=request.data, partial=True)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        settings = serializer.save()
        settings.updated_by = request.user.authority_profile
        settings.save()
        
        return Response({
            'success': True,
            'message': 'Declaration settings updated successfully',
            'settings': DeclarationSettingsSerializer(settings).data
        }, status=status.HTTP_200_OK)


# =========================
# ID CARD VIEWS
# =========================

class GetIDCardView(APIView):
    """Get trader's ID card - GET /api/v1/trader/id-card/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            id_card = IDCard.objects.get(trader=trader)
        except IDCard.DoesNotExist:
            id_card = IDCardService.generate_id_card(trader.id)
        
        data = {
            'card_number': id_card.card_number,
            'front_image_url': id_card.front_image.url if id_card.front_image else None,
            'back_image_url': id_card.back_image.url if id_card.back_image else None,
            'qr_code_url': id_card.qr_code.url if id_card.qr_code else None,
            'card_pdf_url': id_card.card_pdf.url if id_card.card_pdf else None,
            'issue_date': id_card.issue_date,
            'expiry_date': id_card.expiry_date,
            'card_status': id_card.status,
            'trader': {
                'trader_id_code': trader.trader_id_code,
                'full_name': trader.user.full_name,
                'phone_number': trader.user.phone_number,
                'email': trader.user.email,
                'business_type': trader.business_type,
                'business_type_display': trader.get_business_type_display(),
                'physical_setup': trader.physical_setup,
                'physical_setup_display': trader.get_physical_setup_display(),
                'location': trader.location,
                'category': trader.category,
                'registration_date': trader.registration_date,
                'status': trader.status,
                'photo_url': trader.user.photo.url if trader.user.photo else None,
            }
        }
        
        return Response({
            'success': True,
            'data': data
        }, status=status.HTTP_200_OK)


class GenerateIDCardView(APIView):
    """Generate new ID card for trader - POST /api/v1/trader/id-card/generate/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        id_card = IDCardService.generate_id_card(trader.id)
        
        return Response({
            'success': True,
            'message': 'ID Card generated successfully',
            'data': {
                'card_number': id_card.card_number,
                'issue_date': id_card.issue_date,
                'expiry_date': id_card.expiry_date,
                'qr_code_url': id_card.qr_code.url if id_card.qr_code else None,
                'card_pdf_url': id_card.card_pdf.url if id_card.card_pdf else None,
            }
        }, status=status.HTTP_201_CREATED)


# =========================
# AUTHORITY SCAN VERIFICATION VIEW - FIXED
# =========================

class AuthorityScanVerifyView(APIView):
    """
    Authority scan QR code to verify trader
    GET /api/v1/authority/scan-verify/<trader_id>/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, trader_id):
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            trader = TraderProfile.objects.select_related('user').get(trader_id_code=trader_id)
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # FIXED: Using datetime.combine instead of timezone.datetime
        today = timezone.now().date()
        today_start = timezone.make_aware(datetime.combine(today, datetime.min.time()))
        today_end = timezone.make_aware(datetime.combine(today, datetime.max.time()))
        
        today_payment = Payment.objects.filter(
            trader=trader,
            status='completed',
            payment_date__range=(today_start, today_end)
        ).first()
        
        from apps.trading.models import Declaration
        current_month = timezone.now().month
        current_year = timezone.now().year
        declaration = Declaration.objects.filter(
            trader=trader,
            month=current_month,
            year=current_year
        ).first()
        
        today_levy = 0
        if declaration:
            days_in_month = declaration.days_in_month or 30
            today_levy = float(declaration.calculated_levy) / days_in_month if days_in_month > 0 else 0
        
        thirty_days_ago = timezone.now() - timedelta(days=30)
        payment_history = Payment.objects.filter(
            trader=trader,
            status='completed',
            payment_date__gte=thirty_days_ago
        ).order_by('-payment_date')
        
        total_paid = payment_history.aggregate(total=Sum('amount'))['total'] or 0
        
        response_data = {
            'success': True,
            'trader': {
                'trader_id': trader.trader_id_code,
                'full_name': trader.user.full_name,
                'phone_number': trader.user.phone_number,
                'email': trader.user.email,
                'category': trader.category,
                'status': trader.status,
                'business_type': trader.get_business_type_display(),
                'physical_setup': trader.get_physical_setup_display(),
                'location': trader.location,
                'registration_date': trader.registration_date,
                'photo_url': trader.user.photo.url if trader.user.photo else None,
            },
            'today_payment': {
                'has_paid': today_payment is not None,
                'amount': float(today_payment.amount) if today_payment else today_levy,
                'payment_date': today_payment.payment_date if today_payment else None,
                'receipt_no': today_payment.receipt_number if today_payment else None,
            },
            'payment_history': [
                {
                    'date': p.payment_date,
                    'amount': float(p.amount),
                    'receipt_no': p.receipt_number,
                    'status': p.status
                } for p in payment_history[:20]
            ],
            'summary': {
                'total_paid': float(total_paid),
                'total_days': payment_history.count(),
                'missed_days': 30 - payment_history.count(),
                'compliance_rate': f"{(payment_history.count() / 30 * 100):.1f}%" if payment_history.count() > 0 else "0%"
            }
        }
        
        return Response(response_data, status=status.HTTP_200_OK)

# apps/core/views.py - Add these Zone Management Views

# =========================
# ZONE MANAGEMENT - ADMIN
# =========================

class AdminZoneListView(APIView):
    """
    Get all zones - GET /api/v1/admin/zones/
    Admin only
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        # Check if user is admin
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Access denied. Admin only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        zones = Zone.objects.filter(is_active=True).order_by('display_order', 'name')
        serializer = ZoneSerializer(zones, many=True)
        
        # Get statistics for each zone
        zone_stats = {}
        for zone in zones:
            traders = TraderProfile.objects.filter(assigned_zone=zone.name)
            zone_stats[zone.name] = {
                'total_traders': traders.count(),
                'active_traders': traders.filter(status='active').count(),
                'suspended_traders': traders.filter(status='suspended').count(),
                'inactive_traders': traders.filter(status='inactive').count(),
            }
        
        return Response({
            'success': True,
            'zones': serializer.data,
            'statistics': zone_stats
        }, status=status.HTTP_200_OK)


class AdminZoneCreateView(APIView):
    """
    Create new zone - POST /api/v1/admin/zones/create/
    Admin only
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Access denied. Admin only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = ZoneSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        zone = serializer.save()
        
        return Response({
            'success': True,
            'message': f'Zone {zone.name} created successfully',
            'zone': serializer.data
        }, status=status.HTTP_201_CREATED)


class AdminZoneDetailView(APIView):
    """
    Get zone details - GET /api/v1/admin/zones/{zone_id}/
    Admin only
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, zone_id):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Access denied. Admin only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            zone = Zone.objects.get(id=zone_id)
        except Zone.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Zone not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = ZoneSerializer(zone)
        
        # Get zone statistics
        traders = TraderProfile.objects.filter(assigned_zone=zone.name)
        stats = {
            'total_traders': traders.count(),
            'active_traders': traders.filter(status='active').count(),
            'suspended_traders': traders.filter(status='suspended').count(),
            'inactive_traders': traders.filter(status='inactive').count(),
            'categories': {
                'A': traders.filter(category='A').count(),
                'B': traders.filter(category='B').count(),
                'C': traders.filter(category='C').count(),
            }
        }
        
        return Response({
            'success': True,
            'zone': serializer.data,
            'statistics': stats
        }, status=status.HTTP_200_OK)


class AdminZoneUpdateView(APIView):
    """
    Update zone - PUT /api/v1/admin/zones/{zone_id}/update/
    Admin only
    """
    permission_classes = [IsAuthenticated]
    
    def put(self, request, zone_id):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Access denied. Admin only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            zone = Zone.objects.get(id=zone_id)
        except Zone.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Zone not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = ZoneSerializer(zone, data=request.data, partial=True)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        zone = serializer.save()
        
        return Response({
            'success': True,
            'message': f'Zone {zone.name} updated successfully',
            'zone': serializer.data
        }, status=status.HTTP_200_OK)


class AdminZoneDeleteView(APIView):
    """
    Delete zone - DELETE /api/v1/admin/zones/{zone_id}/delete/
    Admin only
    """
    permission_classes = [IsAuthenticated]
    
    def delete(self, request, zone_id):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Access denied. Admin only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            zone = Zone.objects.get(id=zone_id)
        except Zone.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Zone not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Check if zone has traders assigned
        if TraderProfile.objects.filter(assigned_zone=zone.name).exists():
            return Response({
                'success': False,
                'error': f'Cannot delete zone {zone.name} because it has traders assigned'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        zone_name = zone.name
        zone.delete()
        
        return Response({
            'success': True,
            'message': f'Zone {zone_name} deleted successfully'
        }, status=status.HTTP_200_OK)


class AdminZoneToggleView(APIView):
    """
    Activate/Deactivate zone - PATCH /api/v1/admin/zones/{zone_id}/toggle/
    Admin only
    """
    permission_classes = [IsAuthenticated]
    
    def patch(self, request, zone_id):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Access denied. Admin only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            zone = Zone.objects.get(id=zone_id)
        except Zone.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Zone not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        zone.is_active = not zone.is_active
        zone.save()
        
        return Response({
            'success': True,
            'message': f'Zone {zone.name} {"activated" if zone.is_active else "deactivated"}',
            'is_active': zone.is_active
        }, status=status.HTTP_200_OK)


class AdminZoneBulkAssignView(APIView):
    """
    Bulk assign zones to all traders - POST /api/v1/admin/zones/bulk-assign/
    Admin only
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Access denied. Admin only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # Get traders without zone
        traders = TraderProfile.objects.filter(
            Q(assigned_zone__isnull=True) | Q(assigned_zone='')
        )
        
        total = traders.count()
        updated = 0
        skipped = 0
        
        for trader in traders:
            location = trader.location
            if not location:
                skipped += 1
                continue
            
            # Assign zone based on location
            from .services import ZoneService
            new_zone = ZoneService.assign_zone_to_trader(location)
            
            if new_zone:
                trader.assigned_zone = new_zone
                trader.save(update_fields=['assigned_zone', 'updated_at'])
                updated += 1
            else:
                skipped += 1
        
        return Response({
            'success': True,
            'message': 'Bulk zone assignment completed',
            'result': {
                'total_processed': total,
                'updated_count': updated,
                'skipped_count': skipped
            }
        }, status=status.HTTP_200_OK)


class AdminZoneStatisticsView(APIView):
    """
    Get zone statistics - GET /api/v1/admin/zones/statistics/
    Admin only
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Access denied. Admin only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        zones = Zone.objects.filter(is_active=True)
        stats = {}
        
        for zone in zones:
            traders = TraderProfile.objects.filter(assigned_zone=zone.name)
            stats[zone.name] = {
                'total_traders': traders.count(),
                'active_traders': traders.filter(status='active').count(),
                'suspended_traders': traders.filter(status='suspended').count(),
                'inactive_traders': traders.filter(status='inactive').count(),
                'categories': {
                    'A': traders.filter(category='A').count(),
                    'B': traders.filter(category='B').count(),
                    'C': traders.filter(category='C').count(),
                },
                'payment_modes': {
                    'daily': traders.filter(payment_mode='daily').count(),
                    'monthly': traders.filter(payment_mode='monthly').count(),
                }
            }
        
        return Response({
            'success': True,
            'statistics': stats
        }, status=status.HTTP_200_OK)


# =========================
# ZONE VIEWS - AUTHORITY (Read Only)
# =========================

class AuthorityZoneListView(APIView):
    """
    Get all zones for authority staff - GET /api/v1/authority/zones/
    Authority staff only - filtered by assigned zone unless P018
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = request.user.authority_profile
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # If staff has P018, show all zones, else only their zone
        if staff.has_permission('P018'):
            zones = Zone.objects.filter(is_active=True).order_by('display_order', 'name')
        else:
            if staff.assigned_zone:
                zones = Zone.objects.filter(name=staff.assigned_zone, is_active=True)
            else:
                zones = Zone.objects.none()
        
        serializer = ZoneSerializer(zones, many=True)
        
        return Response({
            'success': True,
            'zones': serializer.data,
            'assigned_zone': staff.assigned_zone,
            'has_full_access': staff.has_permission('P018')
        }, status=status.HTTP_200_OK)