# apps/engagement/views.py

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework import status
from django.utils import timezone
from django.db.models import Q, Count, Sum
from django.core.paginator import Paginator

from apps.core.models import TraderProfile, AuthorityProfile
from apps.core.permissions import IsAuthority, HasPermission
from .models import Appeal, News, NewsCategory, LocationQR, QRScanLog, AutoResolveRule, AppealResponse
from .serializers import (
    AppealSubmitSerializer, AppealListSerializer, AppealDetailSerializer, AppealResolveSerializer,
    NewsListSerializer, NewsDetailSerializer, NewsCategorySerializer, NewsCreateSerializer,
    LocationQRSerializer, LocationQRGenerateSerializer, QRScanSerializer, QRScanLogSerializer,
    AutoResolveRuleSerializer, AutoResolveRuleCreateSerializer, AppealResponseSerializer
)
from .services import AppealService, NewsService, LocationQRService
from .ai.dms_ai_service import DMSTensorFlowAssistant


# =========================
# AI ASSISTANT (TensorFlow)
# =========================

# Initialize assistant once (singleton pattern)
_assistant = None

def get_assistant():
    """Get or create DMS TensorFlow Assistant instance"""
    global _assistant
    if _assistant is None:
        _assistant = DMSTensorFlowAssistant()
    return _assistant


# =========================
# TRADER APPEAL VIEWS
# =========================

class SubmitAppealView(APIView):
    """Submit a new appeal - POST /api/v1/appeal/submit/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can submit appeals'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = AppealSubmitSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        trader = request.user.trader_profile
        
        appeal, message = AppealService.submit_appeal(
            trader_id=trader.id,
            appeal_type=data['appeal_type'],
            written_reason=data['written_reason'],
            evidence=data.get('evidence')
        )
        
        if not appeal:
            return Response({
                'success': False,
                'error': message
            }, status=status.HTTP_400_BAD_REQUEST)
        
        return Response({
            'success': True,
            'message': message,
            'appeal_id': appeal.id,
            'status': appeal.status,
            'auto_resolved': appeal.auto_resolved
        }, status=status.HTTP_201_CREATED)


class AppealListView(APIView):
    """Get all appeals for the logged-in trader - GET /api/v1/appeal/list/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can view appeals'
            }, status=status.HTTP_403_FORBIDDEN)
        
        trader = request.user.trader_profile
        appeals = AppealService.get_appeals_by_trader(trader.id)
        
        status_filter = request.query_params.get('status')
        if status_filter:
            appeals = appeals.filter(status=status_filter)
        
        serializer = AppealListSerializer(appeals, many=True)
        
        return Response({
            'success': True,
            'count': appeals.count(),
            'appeals': serializer.data
        }, status=status.HTTP_200_OK)


class AppealDetailView(APIView):
    """Get appeal details - GET /api/v1/appeal/<appeal_id>/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request, appeal_id):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can view appeals'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            appeal = AppealService.get_appeal_detail(request.user.trader_profile.id, appeal_id)
            serializer = AppealDetailSerializer(appeal)
            return Response({
                'success': True,
                'appeal': serializer.data
            }, status=status.HTTP_200_OK)
        except Appeal.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Appeal not found'
            }, status=status.HTTP_404_NOT_FOUND)


class UploadEvidenceView(APIView):
    """Upload evidence for an appeal - POST /api/v1/appeal/<appeal_id>/evidence/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request, appeal_id):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can upload evidence'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            appeal = Appeal.objects.get(id=appeal_id, trader=request.user.trader_profile)
        except Appeal.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Appeal not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        evidence = request.FILES.get('evidence')
        if not evidence:
            return Response({
                'success': False,
                'error': 'No evidence file provided'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if evidence.size > 5 * 1024 * 1024:
            return Response({
                'success': False,
                'error': 'File too large. Maximum 5MB'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        appeal.evidence = evidence
        appeal.save()
        
        return Response({
            'success': True,
            'message': 'Evidence uploaded successfully'
        }, status=status.HTTP_200_OK)


# =========================
# TRADER NEWS VIEWS
# =========================

class NewsListView(APIView):
    """Get all published news - GET /api/v1/news/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        trader_id = None
        if request.user.user_type == 'trader':
            trader_id = request.user.trader_profile.id
        
        news = NewsService.get_published_news(trader_id)
        
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 10))
        start = (page - 1) * page_size
        end = start + page_size
        paginated_news = news[start:end]
        
        return Response({
            'success': True,
            'count': len(news),
            'page': page,
            'page_size': page_size,
            'news': paginated_news
        }, status=status.HTTP_200_OK)


class NewsDetailView(APIView):
    """Get news details - GET /api/v1/news/<news_id>/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request, news_id):
        trader_id = None
        if request.user.user_type == 'trader':
            trader_id = request.user.trader_profile.id
        
        try:
            news = NewsService.get_news_detail(news_id, trader_id)
            return Response({
                'success': True,
                'news': news
            }, status=status.HTTP_200_OK)
        except News.DoesNotExist:
            return Response({
                'success': False,
                'error': 'News not found'
            }, status=status.HTTP_404_NOT_FOUND)


class NewsCategoriesView(APIView):
    """Get all news categories - GET /api/v1/news/categories/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        categories = NewsCategory.objects.filter(is_active=True)
        serializer = NewsCategorySerializer(categories, many=True)
        
        return Response({
            'success': True,
            'categories': serializer.data
        }, status=status.HTTP_200_OK)


class MarkNewsReadView(APIView):
    """Mark news as read - POST /api/v1/news/<news_id>/read/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request, news_id):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can mark news as read'
            }, status=status.HTTP_403_FORBIDDEN)
        
        NewsService.mark_as_read(news_id, request.user.trader_profile.id)
        
        return Response({
            'success': True,
            'message': 'News marked as read'
        }, status=status.HTTP_200_OK)


class UnreadNewsCountView(APIView):
    """Get unread news count - GET /api/v1/news/unread/count/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can get unread count'
            }, status=status.HTTP_403_FORBIDDEN)
        
        count = NewsService.get_unread_count(request.user.trader_profile.id)
        
        return Response({
            'success': True,
            'unread_count': count
        }, status=status.HTTP_200_OK)


# =========================
# LOCATION QR VIEWS
# =========================

class ScanQRView(APIView):
    """Scan location QR code - POST /api/v1/location-qr/scan/"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = QRScanSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        trader_id = None
        
        if request.user and request.user.is_authenticated and request.user.user_type == 'trader':
            trader_id = request.user.trader_profile.id
        
        result = LocationQRService.scan_qr_code(
            qr_code_id=data['qr_code_id'],
            phone_number=data['phone_number'],
            trader_id=trader_id,
            device_info=data.get('device_info'),
            location_lat=data.get('location_lat'),
            location_lng=data.get('location_lng')
        )
        
        if result['success']:
            return Response(result, status=status.HTTP_200_OK)
        else:
            return Response(result, status=status.HTTP_400_BAD_REQUEST)


class RegisterFromQRView(APIView):
    """Register trader from QR code - POST /api/v1/location-qr/register/"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        qr_code_id = request.data.get('qr_code_id')
        phone_number = request.data.get('phone_number')
        
        if not qr_code_id or not phone_number:
            return Response({
                'success': False,
                'error': 'qr_code_id and phone_number are required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        result = LocationQRService.register_from_qr(qr_code_id, phone_number)
        
        if result['success']:
            return Response(result, status=status.HTTP_200_OK)
        else:
            return Response(result, status=status.HTTP_400_BAD_REQUEST)


# =========================
# AUTHORITY APPEAL VIEWS (P007 required)
# =========================

class AuthorityAppealListView(APIView):
    """Get all appeals (Authority) - GET /api/v1/authority/appeals/"""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def get(self, request):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        appeals = Appeal.objects.all().select_related('trader', 'trader__user')
        
        if not staff.has_permission('P018') and staff.assigned_zone:
            appeals = appeals.filter(trader__assigned_zone=staff.assigned_zone)
        
        status_filter = request.query_params.get('status')
        if status_filter:
            appeals = appeals.filter(status=status_filter)
        
        type_filter = request.query_params.get('type')
        if type_filter:
            appeals = appeals.filter(appeal_type=type_filter)
        
        priority = request.query_params.get('priority')
        if priority:
            appeals = appeals.filter(priority=priority)
        
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        start = (page - 1) * page_size
        end = start + page_size
        
        total = appeals.count()
        paginated_appeals = appeals[start:end]
        
        serializer = AppealListSerializer(paginated_appeals, many=True)
        
        stats = {
            'total': total,
            'pending': appeals.filter(status='pending').count(),
            'under_review': appeals.filter(status='under_review').count(),
            'resolved': appeals.filter(status__in=['approved', 'rejected', 'resolved']).count(),
            'auto_resolved': appeals.filter(auto_resolved=True).count()
        }
        
        return Response({
            'success': True,
            'count': total,
            'page': page,
            'page_size': page_size,
            'statistics': stats,
            'appeals': serializer.data
        }, status=status.HTTP_200_OK)


class ResolveAppealView(APIView):
    """Resolve an appeal (Authority) - PUT /api/v1/authority/appeals/<appeal_id>/resolve/"""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def put(self, request, appeal_id):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = AppealResolveSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            data = serializer.validated_data
            appeal = AppealService.resolve_appeal(
                appeal_id=appeal_id,
                authority_id=staff.id,
                resolution=data['resolution'],
                status=data['status'],
                admin_notes=data.get('admin_notes')
            )
            
            return Response({
                'success': True,
                'message': 'Appeal resolved successfully',
                'appeal_id': appeal.id,
                'status': appeal.status
            }, status=status.HTTP_200_OK)
        except Appeal.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Appeal not found'
            }, status=status.HTTP_404_NOT_FOUND)


class EscalateAppealView(APIView):
    """Escalate an appeal - POST /api/v1/authority/appeals/<appeal_id>/escalate/"""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def post(self, request, appeal_id):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            appeal = AppealService.escalate_appeal(appeal_id, staff.id)
            
            return Response({
                'success': True,
                'message': f'Appeal escalated to level {appeal.escalation_level}',
                'appeal_id': appeal.id,
                'escalation_level': appeal.escalation_level
            }, status=status.HTTP_200_OK)
        except Appeal.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Appeal not found'
            }, status=status.HTTP_404_NOT_FOUND)


class AppealStatisticsView(APIView):
    """Get appeal statistics - GET /api/v1/authority/appeals/statistics/"""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def get(self, request):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        stats = AppealService.get_appeal_statistics()
        
        return Response({
            'success': True,
            'statistics': stats
        }, status=status.HTTP_200_OK)


# =========================
# AUTHORITY NEWS VIEWS (P014 required)
# =========================

class CreateNewsView(APIView):
    """Create news (Authority) - POST /api/v1/authority/news/create/"""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def post(self, request):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P014'):
            return Response({
                'success': False,
                'error': 'Permission denied. P014 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = NewsCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        news = NewsService.create_news(data, staff.id)
        
        return Response({
            'success': True,
            'message': 'News created successfully',
            'news_id': news.id,
            'is_published': news.is_published
        }, status=status.HTTP_201_CREATED)


class UpdateNewsView(APIView):
    """Update news (Authority) - PUT /api/v1/authority/news/<news_id>/update/"""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def put(self, request, news_id):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P014'):
            return Response({
                'success': False,
                'error': 'Permission denied. P014 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = NewsCreateSerializer(data=request.data, partial=True)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            news = NewsService.update_news(news_id, serializer.validated_data, staff.id)
            return Response({
                'success': True,
                'message': 'News updated successfully',
                'news_id': news.id
            }, status=status.HTTP_200_OK)
        except News.DoesNotExist:
            return Response({
                'success': False,
                'error': 'News not found'
            }, status=status.HTTP_404_NOT_FOUND)


class PublishNewsView(APIView):
    """Publish news (Authority) - POST /api/v1/authority/news/<news_id>/publish/"""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def post(self, request, news_id):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P014'):
            return Response({
                'success': False,
                'error': 'Permission denied. P014 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            news = NewsService.publish_news(news_id)
            return Response({
                'success': True,
                'message': 'News published successfully',
                'news_id': news.id,
                'notification_sent': news.notification_sent
            }, status=status.HTTP_200_OK)
        except News.DoesNotExist:
            return Response({
                'success': False,
                'error': 'News not found'
            }, status=status.HTTP_404_NOT_FOUND)


class AuthorityNewsListView(APIView):
    """Get all news (Authority) - GET /api/v1/authority/news/"""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def get(self, request):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P014'):
            return Response({
                'success': False,
                'error': 'Permission denied. P014 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        news = News.objects.all().order_by('-created_at')
        
        status_filter = request.query_params.get('status')
        if status_filter == 'published':
            news = news.filter(is_published=True)
        elif status_filter == 'draft':
            news = news.filter(is_published=False)
        
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        start = (page - 1) * page_size
        end = start + page_size
        paginated_news = news[start:end]
        
        serializer = NewsListSerializer(paginated_news, many=True)
        
        return Response({
            'success': True,
            'count': news.count(),
            'page': page,
            'page_size': page_size,
            'news': serializer.data
        }, status=status.HTTP_200_OK)


# =========================
# AUTHORITY LOCATION QR VIEWS (P005 required)
# =========================

class GenerateLocationQRView(APIView):
    """Generate location QR code (Authority) - POST /api/v1/authority/location-qr/generate/"""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def post(self, request):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P005'):
            return Response({
                'success': False,
                'error': 'Permission denied. P005 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = LocationQRGenerateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        qr_code = LocationQRService.generate_qr_code(
            location_code=data['location_code'],
            location_name=data['location_name'],
            levy_category=data['levy_category'],
            generated_by_id=staff.id,
            address=data.get('address', ''),
            zone=data.get('zone', '')
        )
        
        return Response({
            'success': True,
            'message': 'QR code generated successfully',
            'qr_code': {
                'id': qr_code.id,
                'location_code': qr_code.location_code,
                'location_name': qr_code.location_name,
                'levy_category': qr_code.levy_category,
                'qr_code_url': qr_code.qr_code_image.url if qr_code.qr_code_image else None
            }
        }, status=status.HTTP_201_CREATED)


class LocationQRListView(APIView):
    """List all location QR codes (Authority) - GET /api/v1/authority/location-qr/list/"""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def get(self, request):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P005'):
            return Response({
                'success': False,
                'error': 'Permission denied. P005 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        qr_codes = LocationQR.objects.all().order_by('-generated_date')
        
        status_filter = request.query_params.get('status')
        if status_filter == 'active':
            qr_codes = qr_codes.filter(is_active=True)
        elif status_filter == 'inactive':
            qr_codes = qr_codes.filter(is_active=False)
        
        category = request.query_params.get('category')
        if category:
            qr_codes = qr_codes.filter(levy_category=category)
        
        serializer = LocationQRSerializer(qr_codes, many=True)
        stats = LocationQRService.get_qr_statistics()
        
        return Response({
            'success': True,
            'count': qr_codes.count(),
            'statistics': stats,
            'qr_codes': serializer.data
        }, status=status.HTTP_200_OK)


class ToggleLocationQRView(APIView):
    """Toggle QR code status - PATCH /api/v1/authority/location-qr/<qr_id>/toggle/"""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def patch(self, request, qr_id):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P005'):
            return Response({
                'success': False,
                'error': 'Permission denied. P005 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            qr_code = LocationQR.objects.get(id=qr_id)
            qr_code.is_active = not qr_code.is_active
            qr_code.save()
            
            return Response({
                'success': True,
                'message': f'QR code {"activated" if qr_code.is_active else "deactivated"}',
                'is_active': qr_code.is_active
            }, status=status.HTTP_200_OK)
        except LocationQR.DoesNotExist:
            return Response({
                'success': False,
                'error': 'QR code not found'
            }, status=status.HTTP_404_NOT_FOUND)


class DeleteLocationQRView(APIView):
    """Delete QR code - DELETE /api/v1/authority/location-qr/<qr_id>/delete/"""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def delete(self, request, qr_id):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P005'):
            return Response({
                'success': False,
                'error': 'Permission denied. P005 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            qr_code = LocationQR.objects.get(id=qr_id)
            qr_code.delete()
            
            return Response({
                'success': True,
                'message': 'QR code deleted successfully'
            }, status=status.HTTP_200_OK)
        except LocationQR.DoesNotExist:
            return Response({
                'success': False,
                'error': 'QR code not found'
            }, status=status.HTTP_404_NOT_FOUND)


class QRScanLogsView(APIView):
    """Get QR scan logs - GET /api/v1/authority/location-qr/scans/"""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def get(self, request):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P005'):
            return Response({
                'success': False,
                'error': 'Permission denied. P005 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        scans = QRScanLog.objects.all().order_by('-created_at')
        
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 50))
        start = (page - 1) * page_size
        end = start + page_size
        paginated_scans = scans[start:end]
        
        serializer = QRScanLogSerializer(paginated_scans, many=True)
        
        return Response({
            'success': True,
            'count': scans.count(),
            'page': page,
            'page_size': page_size,
            'scans': serializer.data
        }, status=status.HTTP_200_OK)


# =========================
# AUTO RESOLVE RULES VIEWS (Admin only)
# =========================

class AutoResolveRuleListView(APIView):
    """Get all auto-resolve rules - GET /api/v1/admin/auto-resolve-rules/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Only admin can view auto-resolve rules'
            }, status=status.HTTP_403_FORBIDDEN)
        
        rules = AutoResolveRule.objects.all()
        serializer = AutoResolveRuleSerializer(rules, many=True)
        
        return Response({
            'success': True,
            'rules': serializer.data
        }, status=status.HTTP_200_OK)


class CreateAutoResolveRuleView(APIView):
    """Create auto-resolve rule - POST /api/v1/admin/auto-resolve-rules/create/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Only admin can create auto-resolve rules'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = AutoResolveRuleCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        rule = AutoResolveRule.objects.create(
            rule_type=data['rule_type'],
            description=data['description'],
            conditions=data['conditions'],
            action_taken=data['action_taken'],
            is_active=data.get('is_active', True)
        )
        
        return Response({
            'success': True,
            'message': 'Auto-resolve rule created',
            'rule': AutoResolveRuleSerializer(rule).data
        }, status=status.HTTP_201_CREATED)


# ============================================
#  AI ASSISTANT VIEWS (TensorFlow)
# ============================================

class AIAssistantChatView(APIView):
    """
    AI Assistant Chat Endpoint - TensorFlow (Stateless, No API Keys)
    POST /api/v1/ai/chat/
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        assistant = get_assistant()
        
        message = request.data.get('message', '').strip()
        language = request.data.get('language', 'en')
        session_id = request.data.get('session_id', str(request.user.id))
        
        if language not in ['en', 'sw']:
            language = 'en'
        
        if not message:
            return Response({
                'success': False,
                'response': 'Tafadhali andika swali lako.' if language == 'sw' else 'Please enter your question.',
                'language': language
            }, status=status.HTTP_400_BAD_REQUEST)
        
        result = assistant.chat(message, session_id, language)
        
        return Response({
            'success': result.get('success', True),
            'response': result.get('response', ''),
            'intent': result.get('intent', 'fallback'),
            'confidence': result.get('confidence', 0.0),
            'language': result.get('language', language)
        }, status=status.HTTP_200_OK)


class AIAssistantHelpView(APIView):
    """Get AI Assistant Help Topics - GET /api/v1/ai/help/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        assistant = get_assistant()
        language = request.query_params.get('language', 'en')
        
        if language not in ['en', 'sw']:
            language = 'en'
        
        suggestions = assistant.get_suggestions(language)
        
        return Response({
            'success': True,
            'topics': suggestions,
            'language': language
        }, status=status.HTTP_200_OK)


class AIAssistantStatusView(APIView):
    """Get AI Assistant System Status - GET /api/v1/ai/status/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        assistant = get_assistant()
        status_info = assistant.get_system_status()
        
        return Response({
            'success': True,
            'status': status_info
        }, status=status.HTTP_200_OK)


class AIAssistantClearMemoryView(APIView):
    """Clear AI Chat Memory - POST /api/v1/ai/clear-memory/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        assistant = get_assistant()
        session_id = request.data.get('session_id', str(request.user.id))
        
        result = assistant.clear_memory(session_id)
        
        return Response(result, status=status.HTTP_200_OK)


class AIFeedbackView(APIView):
    """Submit feedback for AI response - POST /api/v1/ai/feedback/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        question = request.data.get('question', '')
        response_text = request.data.get('response', '')
        was_helpful = request.data.get('was_helpful', False)
        correct_response = request.data.get('correct_response', '')
        
        # Log feedback for analysis
        print(f"[AI Feedback] User: {request.user.id}")
        print(f"  Question: {question[:100]}...")
        print(f"  Helpful: {was_helpful}")
        if not was_helpful and correct_response:
            print(f"  Suggested: {correct_response[:100]}...")
        
        return Response({
            'success': True,
            'message': 'Thank you for your feedback! The DMS team will use it to improve.'
        }, status=status.HTTP_200_OK)