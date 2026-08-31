# apps/engagement/views.py - COMPLETE WITH BUSINESS SUPPORT
# apps/engagement/views.py - UPDATED IMPORTS

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework import status
from django.utils import timezone
from django.db.models import Q, Count, Sum, Avg
from django.core.paginator import Paginator

from apps.core.models import TraderProfile, AuthorityProfile, Zone, TraderBusiness
from apps.core.permissions import IsAuthority, HasPermission
from apps.core.services import NotificationService

from .models import (
    Appeal, News, NewsCategory, AutoResolveRule, 
    AppealResponse, ExcuseRule
)
from .serializers import (
    AppealSubmitSerializer, AppealListSerializer, AppealDetailSerializer, 
    AppealResolveSerializer, AppealEscalateSerializer,  # ✅ ADD THIS
    BulkResolveSerializer,
    NewsListSerializer, NewsDetailSerializer, NewsCategorySerializer, 
    NewsCreateSerializer, NewsUpdateSerializer,
    AutoResolveRuleSerializer, AutoResolveRuleCreateSerializer, 
    AppealResponseSerializer, ExcuseRuleSerializer, ExcuseRuleCreateSerializer
)
from .services import AppealService, NewsService, ExcuseRuleService
from .ai.dms_ai_service import DMSTensorFlowAssistant

# ============================================
# HELPER FUNCTIONS - BUSINESS SUPPORT
# ============================================

def get_trader_business_summary(trader):
    """
    Get business summary for a trader.
    
    Args:
        trader: TraderProfile instance
    
    Returns:
        dict: Business summary
    """
    businesses = trader.get_active_businesses()
    
    if not businesses.exists():
        return {
            'business_count': 0,
            'businesses': [],
            'total_daily_levy': 0
        }
    
    return {
        'business_count': businesses.count(),
        'businesses': [
            {
                'id': b.id,
                'name': b.business_name,
                'business_type': b.get_business_type_display(),
                'category': b.category,
                'category_display': b.get_category_display(),
                'daily_levy': float(b.fixed_daily_levy),
                'status': b.status,
                'status_display': b.get_status_display(),
                'is_primary': b.is_primary
            }
            for b in businesses
        ],
        'total_daily_levy': sum(float(b.fixed_daily_levy) for b in businesses)
    }


# ============================================
# AI ASSISTANT (TensorFlow)
# ============================================

_assistant = None

def get_assistant():
    global _assistant
    if _assistant is None:
        _assistant = DMSTensorFlowAssistant()
    return _assistant


# ============================================
# TRADER APPEAL VIEWS - UPDATED WITH BUSINESS
# ============================================

class SubmitAppealView(APIView):
    """
    Submit a new appeal/excuse request.
    
    POST /api/v1/appeal/submit/
    
    Request body:
    {
        "appeal_type": "excuse_request",
        "written_reason": "I was sick and couldn't go to work",
        "evidence": null,
        "business_id": 1,  # NEW: Required for excuse requests
        "affected_days": ["2026-07-08", "2026-07-09"]
    }
    """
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
        
        # ============================================
        # NEW: Validate business for excuse requests
        # ============================================
        business_id = data.get('business_id')
        business = None
        
        if data.get('appeal_type') == 'excuse_request':
            if not business_id:
                # If no business_id provided, use primary business
                primary = trader.get_primary_business()
                if primary:
                    business_id = primary.id
                else:
                    return Response({
                        'success': False,
                        'error': 'No active business found. Please specify a business.'
                    }, status=status.HTTP_400_BAD_REQUEST)
            
            try:
                business = TraderBusiness.objects.get(id=business_id, trader=trader, status='active')
            except TraderBusiness.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'Business not found or not active'
                }, status=status.HTTP_404_NOT_FOUND)
        
        # Get affected days for excuse requests
        affected_days = data.get('affected_days')
        if data.get('appeal_type') == 'excuse_request' and not affected_days:
            affected_days = [timezone.now().date().isoformat()]
        
        # ============================================
        # NEW: Pass business to service
        # ============================================
        appeal, message = AppealService.submit_appeal(
            trader_id=trader.id,
            appeal_type=data['appeal_type'],
            written_reason=data['written_reason'],
            evidence=data.get('evidence'),
            affected_days=affected_days,
            business=business  # NEW
        )
        
        if not appeal:
            return Response({
                'success': False,
                'error': message
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Get business info for response
        business_info = None
        if business:
            business_info = {
                'id': business.id,
                'name': business.business_name,
                'category': business.category,
                'daily_levy': float(business.fixed_daily_levy)
            }
        
        return Response({
            'success': True,
            'message': message,
            'appeal_id': appeal.id,
            'status': appeal.status,
            'auto_resolved': appeal.auto_resolved,
            'appeal_type': appeal.appeal_type,
            'is_excuse_request': appeal.is_excuse_request(),
            'affected_days': appeal.affected_days,
            'business': business_info,
            'submitted_at': appeal.submitted_date.isoformat()
        }, status=status.HTTP_201_CREATED)


class AppealListView(APIView):
    """
    Get all appeals for the logged-in trader.
    
    GET /api/v1/appeal/list/
    Query params: ?status=pending&business_id=1
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can view appeals'
            }, status=status.HTTP_403_FORBIDDEN)
        
        trader = request.user.trader_profile
        status_filter = request.query_params.get('status')
        business_id = request.query_params.get('business_id')
        
        appeals = AppealService.get_appeals_by_trader(trader.id, status_filter)
        
        # NEW: Filter by business
        if business_id:
            appeals = appeals.filter(trader__businesses__id=business_id)
        
        serializer = AppealListSerializer(appeals, many=True)
        
        # Statistics
        stats = {
            'total': appeals.count(),
            'pending': appeals.filter(status='pending').count(),
            'approved': appeals.filter(status='approved').count(),
            'rejected': appeals.filter(status='rejected').count(),
            'auto_resolved': appeals.filter(auto_resolved=True).count(),
            'excuse_requests': appeals.filter(appeal_type='excuse_request').count()
        }
        
        return Response({
            'success': True,
            'count': appeals.count(),
            'statistics': stats,
            'appeals': serializer.data
        }, status=status.HTTP_200_OK)


class AppealDetailView(APIView):
    """
    Get appeal details.
    
    GET /api/v1/appeal/<appeal_id>/
    """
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
            
            # NEW: Add business info to response
            response_data = serializer.data
            
            # Get business info if this is an excuse request
            if appeal.appeal_type == 'excuse_request' and appeal.affected_days:
                trader = appeal.trader
                business_summary = get_trader_business_summary(trader)
                response_data['business_summary'] = business_summary
            
            return Response({
                'success': True,
                'appeal': response_data
            }, status=status.HTTP_200_OK)
        except Appeal.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Appeal not found'
            }, status=status.HTTP_404_NOT_FOUND)


# ============================================
# UPLOAD EVIDENCE, CANCEL APPEAL (Same as before)
# ============================================

class UploadEvidenceView(APIView):
    """Upload evidence for an appeal."""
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
        
        if appeal.status not in ['pending', 'under_review']:
            return Response({
                'success': False,
                'error': f'Cannot upload evidence for {appeal.status} appeal'
            }, status=status.HTTP_400_BAD_REQUEST)
        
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
        
        valid_types = ['image/jpeg', 'image/png', 'image/gif', 'application/pdf', 'image/jpg']
        if evidence.content_type not in valid_types:
            return Response({
                'success': False,
                'error': f'Invalid file type. Allowed: {", ".join(valid_types)}'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        appeal.evidence = evidence
        appeal.add_audit_log(
            action='evidence_uploaded',
            user=request.user,
            details={
                'file_name': evidence.name,
                'file_size': evidence.size,
                'file_type': evidence.content_type
            }
        )
        appeal.save()
        
        return Response({
            'success': True,
            'message': 'Evidence uploaded successfully',
            'file_name': evidence.name,
            'file_size': evidence.size
        }, status=status.HTTP_200_OK)


class CancelAppealView(APIView):
    """Cancel a pending appeal."""
    permission_classes = [IsAuthenticated]
    
    def post(self, request, appeal_id):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can cancel appeals'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            appeal = Appeal.objects.get(id=appeal_id, trader=request.user.trader_profile)
        except Appeal.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Appeal not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if appeal.status not in ['pending', 'under_review']:
            return Response({
                'success': False,
                'error': f'Cannot cancel {appeal.status} appeal'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        appeal.status = 'resolved'
        appeal.resolution = "Cancelled by trader"
        appeal.resolved_date = timezone.now()
        appeal.add_audit_log(
            action='cancelled',
            user=request.user,
            details={'reason': 'Trader cancelled the appeal'}
        )
        appeal.save()
        
        NotificationService.send_sms(
            appeal.trader.user.phone_number,
            f"DMS: Your appeal #{appeal.id} has been cancelled.",
            recipient=appeal.trader.user
        )
        
        return Response({
            'success': True,
            'message': 'Appeal cancelled successfully'
        }, status=status.HTTP_200_OK)


# ============================================
# AUTHORITY APPEAL VIEWS (P007 REQUIRED) - UPDATED WITH BUSINESS
# ============================================

class AuthorityAppealListView(APIView):
    """
    Get all appeals (Authority only - P007 required).
    
    GET /api/v1/authority/appeals/
    
    Query params:
    - status: pending, under_review, approved, rejected
    - type: excuse_request, wrong_category, etc.
    - priority: low, medium, high, urgent
    - search: trader name, trader ID, phone
    - business_id: filter by business
    - page: 1
    - page_size: 20
    """
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def get(self, request):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 (Manage Appeals) required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        appeals = Appeal.objects.all().select_related(
            'trader', 'trader__user', 'excuse'
        ).prefetch_related('trader__businesses')  # NEW: Prefetch businesses
        
        # Zone filtering
        if staff.has_permission('P018'):
            pass
        else:
            is_supervisor = staff.is_supervisor() or staff.get_zone_supervisor() is not None
            
            if is_supervisor:
                supervised_zones = Zone.objects.filter(
                    supervisor=staff
                ).values_list('name', flat=True)
                
                if supervised_zones:
                    appeals = appeals.filter(trader__assigned_zone__in=supervised_zones)
                else:
                    appeals = appeals.filter(trader__assigned_zone=staff.assigned_zone)
            else:
                if staff.assigned_zone:
                    appeals = appeals.filter(trader__assigned_zone=staff.assigned_zone)
                else:
                    appeals = appeals.none()
        
        # Filters
        status_filter = request.query_params.get('status')
        if status_filter:
            appeals = appeals.filter(status=status_filter)
        
        type_filter = request.query_params.get('type')
        if type_filter:
            appeals = appeals.filter(appeal_type=type_filter)
        
        priority = request.query_params.get('priority')
        if priority:
            appeals = appeals.filter(priority=priority)
        
        # NEW: Filter by business
        business_id = request.query_params.get('business_id')
        if business_id:
            appeals = appeals.filter(trader__businesses__id=business_id)
        
        search = request.query_params.get('search')
        if search:
            appeals = appeals.filter(
                Q(trader__trader_id_code__icontains=search) |
                Q(trader__user__full_name__icontains=search) |
                Q(trader__user__phone_number__icontains=search) |
                Q(written_reason__icontains=search)
            )
        
        # Pagination
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        start = (page - 1) * page_size
        end = start + page_size
        
        total = appeals.count()
        paginated_appeals = appeals[start:end]
        
        data = []
        for appeal in paginated_appeals:
            # NEW: Get business summary
            business_summary = get_trader_business_summary(appeal.trader)
            
            data.append({
                'id': appeal.id,
                'appeal_type': appeal.appeal_type,
                'appeal_type_display': appeal.get_appeal_type_display(),
                'written_reason': appeal.written_reason[:100] + '...' if len(appeal.written_reason) > 100 else appeal.written_reason,
                'evidence': appeal.evidence.url if appeal.evidence else None,
                'status': appeal.status,
                'status_display': appeal.get_status_display(),
                'priority': appeal.priority,
                'priority_display': appeal.get_priority_display(),
                'affected_days': appeal.affected_days,
                'submitted_date': appeal.submitted_date.isoformat(),
                'auto_resolved': appeal.auto_resolved,
                'is_excuse_request': appeal.is_excuse_request(),
                'escalation_level': appeal.escalation_level,
                'trader': {
                    'id': appeal.trader.id,
                    'trader_id': appeal.trader.trader_id_code,
                    'full_name': appeal.trader.user.full_name,
                    'phone_number': appeal.trader.user.phone_number,
                    'category': appeal.trader.category,
                    'assigned_zone': appeal.trader.assigned_zone,
                    # NEW: Business info
                    'business_count': business_summary['business_count'],
                    'businesses': business_summary['businesses'],
                    'total_daily_levy': business_summary['total_daily_levy']
                },
                'excuse': {
                    'id': appeal.excuse.id if appeal.excuse else None,
                    'date': appeal.excuse.excuse_date.isoformat() if appeal.excuse else None,
                    'status': appeal.excuse.status if appeal.excuse else None
                } if hasattr(appeal, 'excuse') and appeal.excuse else None,
                'submitted_days_ago': (timezone.now().date() - appeal.submitted_date.date()).days
            })
        
        # Statistics
        stats = {
            'total': total,
            'pending': appeals.filter(status='pending').count(),
            'under_review': appeals.filter(status='under_review').count(),
            'approved': appeals.filter(status='approved').count(),
            'rejected': appeals.filter(status='rejected').count(),
            'auto_resolved': appeals.filter(auto_resolved=True).count(),
            'escalated': appeals.filter(escalation_level__gte=1).count(),
            'excuse_requests': appeals.filter(appeal_type='excuse_request').count(),
            'excuse_approved': appeals.filter(
                appeal_type='excuse_request',
                status__in=['approved', 'auto_resolved']
            ).count(),
            'avg_resolution_time_minutes': Appeal.objects.filter(
                resolution_time_minutes__isnull=False
            ).aggregate(avg=Avg('resolution_time_minutes'))['avg'] or 0
        }
        
        return Response({
            'success': True,
            'count': total,
            'page': page,
            'page_size': page_size,
            'total_pages': (total + page_size - 1) // page_size if total > 0 else 0,
            'statistics': stats,
            'appeals': data
        }, status=status.HTTP_200_OK)


class AuthorityAppealDetailView(APIView):
    """
    Get appeal details (Authority only - P007 required).
    
    GET /api/v1/authority/appeals/<appeal_id>/
    """
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def get(self, request, appeal_id):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 (Manage Appeals) required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            appeal = Appeal.objects.select_related(
                'trader', 'trader__user', 
                'resolved_by', 'resolved_by__user',
                'excuse'
            ).prefetch_related('trader__businesses').get(id=appeal_id)
            
            # Zone check
            if not staff.has_permission('P018'):
                is_supervisor = staff.is_supervisor() or staff.get_zone_supervisor() is not None
                
                if is_supervisor:
                    supervised_zones = Zone.objects.filter(
                        supervisor=staff
                    ).values_list('name', flat=True)
                    
                    if appeal.trader.assigned_zone not in supervised_zones and appeal.trader.assigned_zone != staff.assigned_zone:
                        return Response({
                            'success': False,
                            'error': 'You do not have permission to view this appeal'
                        }, status=status.HTTP_403_FORBIDDEN)
                else:
                    if appeal.trader.assigned_zone != staff.assigned_zone:
                        return Response({
                            'success': False,
                            'error': 'You do not have permission to view this appeal'
                        }, status=status.HTTP_403_FORBIDDEN)
            
            # NEW: Get business summary
            business_summary = get_trader_business_summary(appeal.trader)
            
            data = {
                'id': appeal.id,
                'appeal_type': appeal.appeal_type,
                'appeal_type_display': appeal.get_appeal_type_display(),
                'written_reason': appeal.written_reason,
                'evidence': appeal.evidence.url if appeal.evidence else None,
                'status': appeal.status,
                'status_display': appeal.get_status_display(),
                'priority': appeal.priority,
                'priority_display': appeal.get_priority_display(),
                'resolution': appeal.resolution,
                'submitted_date': appeal.submitted_date.isoformat() if appeal.submitted_date else None,
                'submitted_to_authority_at': appeal.submitted_to_authority_at.isoformat() if appeal.submitted_to_authority_at else None,
                'resolved_date': appeal.resolved_date.isoformat() if appeal.resolved_date else None,
                'escalation_level': appeal.escalation_level,
                'escalated_at': appeal.escalated_at.isoformat() if appeal.escalated_at else None,
                'escalation_reason': appeal.escalation_reason,
                'auto_resolved': appeal.auto_resolved,
                'auto_resolve_reason': appeal.auto_resolve_reason,
                'auto_resolve_confidence': appeal.auto_resolve_confidence,
                'affected_days': appeal.affected_days,
                'is_excuse_request': appeal.is_excuse_request(),
                'excuse': {
                    'id': appeal.excuse.id if appeal.excuse else None,
                    'date': appeal.excuse.excuse_date.isoformat() if appeal.excuse else None,
                    'status': appeal.excuse.status if appeal.excuse else None,
                    'type': appeal.excuse.excuse_type if appeal.excuse else None,
                } if hasattr(appeal, 'excuse') and appeal.excuse else None,
                'override_applied': appeal.override_applied,
                'override_type': appeal.override_type,
                'override_details': appeal.override_details,
                'trader_history_snapshot': appeal.trader_history_snapshot,
                'audit_log': appeal.audit_log,
                'resolution_time_minutes': appeal.resolution_time_minutes,
                # NEW: Business summary
                'business_summary': business_summary,
                'trader': {
                    'id': appeal.trader.id,
                    'trader_id': appeal.trader.trader_id_code,
                    'full_name': appeal.trader.user.full_name if appeal.trader.user else appeal.trader.full_name,
                    'phone_number': appeal.trader.user.phone_number if appeal.trader.user else appeal.trader.phone_number,
                    'email': appeal.trader.user.email if appeal.trader.user else None,
                    'assigned_zone': appeal.trader.assigned_zone,
                    'category': appeal.trader.category,
                    'fixed_daily_levy': float(appeal.trader.fixed_daily_levy),
                    'fixed_monthly_levy': float(appeal.trader.fixed_monthly_levy),
                    'total_days_paid': appeal.trader.total_days_paid,
                    'total_days_excused': appeal.trader.total_days_excused,
                    'current_month_days_paid': appeal.trader.current_month_days_paid,
                    'current_month_days_excused': appeal.trader.current_month_days_excused,
                }
            }
            
            if appeal.resolved_by:
                data['resolved_by'] = {
                    'id': appeal.resolved_by.id,
                    'full_name': appeal.resolved_by.user.full_name if appeal.resolved_by.user else None,
                    'employee_id': appeal.resolved_by.employee_id,
                }
            
            return Response({
                'success': True,
                'appeal': data
            }, status=status.HTTP_200_OK)
            
        except Appeal.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Appeal not found'
            }, status=status.HTTP_404_NOT_FOUND)


class ResolveAppealView(APIView):
    """
    Resolve an appeal (Authority/Supervisor only - P007 required).
    
    PUT /api/v1/authority/appeals/<appeal_id>/resolve/
    
    Request body:
    {
        "status": "approved",
        "resolution": "Excuse approved. Trader provided valid medical certificate."
    }
    """
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def put(self, request, appeal_id):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 (Manage Appeals) required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = AppealResolveSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            data = serializer.validated_data
            
            # NEW: Pass business ID if available
            business_id = request.data.get('business_id')
            business = None
            if business_id:
                try:
                    appeal_obj = Appeal.objects.get(id=appeal_id)
                    business = TraderBusiness.objects.get(
                        id=business_id, 
                        trader=appeal_obj.trader, 
                        status='active'
                    )
                except (Appeal.DoesNotExist, TraderBusiness.DoesNotExist):
                    pass
            
            appeal, message = AppealService.resolve_appeal(
                appeal_id=appeal_id,
                authority_id=staff.id,
                resolution=data['resolution'],
                status=data['status'],
                business=business  # NEW: Pass business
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
                'resolution': appeal.resolution,
                'override_applied': appeal.override_applied,
                'override_type': appeal.override_type,
                'excuse_created': bool(appeal.excuse),
                'affected_days': appeal.affected_days,
                'resolved_at': appeal.resolved_date.isoformat() if appeal.resolved_date else None
            }, status=status.HTTP_200_OK)
            
        except Appeal.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Appeal not found'
            }, status=status.HTTP_404_NOT_FOUND)


class EscalateAppealView(APIView):
    """
    Escalate an appeal to supervisor (Authority only - P007 required).
    
    POST /api/v1/authority/appeals/<appeal_id>/escalate/
    
    Request body:
    {
        "reason": "Unable to verify medical certificate, needs supervisor review"
    }
    """
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def post(self, request, appeal_id):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 (Manage Appeals) required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = AppealEscalateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            data = serializer.validated_data
            
            appeal, message = AppealService.escalate_appeal(
                appeal_id=appeal_id,
                authority_id=staff.id,
                reason=data['reason']
            )
            
            if not appeal:
                return Response({
                    'success': False,
                    'error': message
                }, status=status.HTTP_400_BAD_REQUEST)
            
            supervisor = staff.get_supervisor() or staff.get_zone_supervisor()
            
            return Response({
                'success': True,
                'message': message,
                'appeal_id': appeal.id,
                'escalation_level': appeal.escalation_level,
                'escalated_at': appeal.escalated_at.isoformat(),
                'escalation_reason': appeal.escalation_reason,
                'supervisor': {
                    'id': supervisor.id if supervisor else None,
                    'name': supervisor.full_name if supervisor else None,
                    'email': supervisor.email if supervisor else None,
                } if supervisor else None
            }, status=status.HTTP_200_OK)
            
        except Appeal.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Appeal not found'
            }, status=status.HTTP_404_NOT_FOUND)


class AppealStatisticsView(APIView):
    """
    Get appeal statistics (Authority only - P007 required).
    
    GET /api/v1/authority/appeals/statistics/
    """
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def get(self, request):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 (Manage Appeals) required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        zone = staff.assigned_zone if not staff.has_permission('P018') else None
        stats = AppealService.get_appeal_statistics(zone=zone)
        
        today = timezone.now().date()
        week_ago = today - timezone.timedelta(days=7)
        
        stats['submitted_today'] = Appeal.objects.filter(
            submitted_date__date=today
        ).count()
        
        stats['submitted_this_week'] = Appeal.objects.filter(
            submitted_date__date__gte=week_ago
        ).count()
        
        stats['resolution_rate'] = round(
            (stats['resolved'] / stats['total'] * 100) if stats['total'] > 0 else 0,
            2
        )
        
        stats['auto_resolution_rate'] = round(
            (stats['auto_resolved'] / stats['total'] * 100) if stats['total'] > 0 else 0,
            2
        )
        
        return Response({
            'success': True,
            'statistics': stats
        }, status=status.HTTP_200_OK)


class BulkResolveAppealsView(APIView):
    """
    Bulk resolve multiple appeals (Authority only - P007 required).
    
    POST /api/v1/authority/appeals/bulk-resolve/
    
    Request body:
    {
        "appeal_ids": [1, 2, 3],
        "status": "approved",
        "resolution": "Bulk approved"
    }
    """
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def post(self, request):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 (Manage Appeals) required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = BulkResolveSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        appeal_ids = data['appeal_ids']
        status_value = data['status']
        resolution = data.get('resolution')
        
        if not appeal_ids:
            return Response({
                'success': False,
                'error': 'No appeal IDs provided'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        results = []
        successful = 0
        
        for appeal_id in appeal_ids:
            try:
                appeal, message = AppealService.resolve_appeal(
                    appeal_id=appeal_id,
                    authority_id=staff.id,
                    resolution=resolution or f"Bulk {status_value}",
                    status=status_value
                )
                
                if appeal:
                    results.append({
                        'appeal_id': appeal.id,
                        'status': appeal.status,
                        'success': True
                    })
                    successful += 1
                else:
                    results.append({
                        'appeal_id': appeal_id,
                        'error': message,
                        'success': False
                    })
            except Exception as e:
                results.append({
                    'appeal_id': appeal_id,
                    'error': str(e),
                    'success': False
                })
        
        return Response({
            'success': True,
            'results': results,
            'processed': len(results),
            'successful': successful,
            'failed': len(results) - successful
        }, status=status.HTTP_200_OK)


# ============================================
# EXCUSE RULE VIEWS (Admin only)
# ============================================

class ExcuseRuleListView(APIView):
    """Get all excuse rules (Admin only)."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Only admin can view excuse rules'
            }, status=status.HTTP_403_FORBIDDEN)
        
        rules = ExcuseRule.objects.filter(is_active=True).order_by('-priority')
        serializer = ExcuseRuleSerializer(rules, many=True)
        
        return Response({
            'success': True,
            'count': rules.count(),
            'rules': serializer.data
        }, status=status.HTTP_200_OK)


class CreateExcuseRuleView(APIView):
    """Create an excuse rule (Admin only)."""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Only admin can create excuse rules'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = ExcuseRuleCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        
        rule = ExcuseRule.objects.create(
            rule_type=data['rule_type'],
            description=data['description'],
            conditions=data.get('conditions', {}),
            auto_approve=data.get('auto_approve', True),
            priority=data.get('priority', 0),
            is_active=data.get('is_active', True)
        )
        
        return Response({
            'success': True,
            'message': 'Excuse rule created successfully',
            'rule': ExcuseRuleSerializer(rule).data
        }, status=status.HTTP_201_CREATED)


class UpdateExcuseRuleView(APIView):
    """Update an excuse rule (Admin only)."""
    permission_classes = [IsAuthenticated]
    
    def put(self, request, rule_id):
        if request.user.user_type != 'admin':
            return Response({
                'success': False,
                'error': 'Only admin can update excuse rules'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            rule = ExcuseRule.objects.get(id=rule_id)
        except ExcuseRule.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Rule not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = ExcuseRuleCreateSerializer(data=request.data, partial=True)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        
        updatable_fields = ['description', 'conditions', 'auto_approve', 'priority', 'is_active']
        for field in updatable_fields:
            if field in data:
                setattr(rule, field, data[field])
        
        rule.save()
        
        return Response({
            'success': True,
            'message': 'Excuse rule updated successfully',
            'rule': ExcuseRuleSerializer(rule).data
        }, status=status.HTTP_200_OK)


# ============================================
# TRADER NEWS VIEWS (Unchanged)
# ============================================

class NewsListView(APIView):
    """Get all published news."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        trader_id = None
        if request.user.user_type == 'trader':
            trader_id = request.user.trader_profile.id
        
        news = NewsService.get_published_news(trader_id)
        
        if news is None:
            news = []
        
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
            'total_pages': (len(news) + page_size - 1) // page_size if len(news) > 0 else 0,
            'news': paginated_news
        }, status=status.HTTP_200_OK)


class NewsDetailView(APIView):
    """Get news details."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request, news_id):
        trader_id = None
        if request.user.user_type == 'trader':
            trader_id = request.user.trader_profile.id
        
        try:
            news = NewsService.get_news_detail(news_id, trader_id)
            if news is None:
                return Response({
                    'success': False,
                    'error': 'News not found'
                }, status=status.HTTP_404_NOT_FOUND)
            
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
    """Get all news categories."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        categories = NewsCategory.objects.filter(is_active=True)
        serializer = NewsCategorySerializer(categories, many=True)
        
        return Response({
            'success': True,
            'categories': serializer.data
        }, status=status.HTTP_200_OK)


class MarkNewsReadView(APIView):
    """Mark news as read."""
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
    """Get unread news count."""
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


# ============================================
# AUTHORITY NEWS VIEWS (P014 required) - Unchanged
# ============================================

class CreateNewsView(APIView):
    """Create news (Authority only - P014 required)."""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def post(self, request):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P014'):
            return Response({
                'success': False,
                'error': 'Permission denied. P014 (Manage News) required.'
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
    """Update news (Authority only - P014 required)."""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def put(self, request, news_id):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P014'):
            return Response({
                'success': False,
                'error': 'Permission denied. P014 (Manage News) required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = NewsUpdateSerializer(data=request.data, partial=True)
        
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
    """Publish news (Authority only - P014 required)."""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def post(self, request, news_id):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P014'):
            return Response({
                'success': False,
                'error': 'Permission denied. P014 (Manage News) required.'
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
    """Get all news (Authority only - P014 required)."""
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def get(self, request):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P014'):
            return Response({
                'success': False,
                'error': 'Permission denied. P014 (Manage News) required.'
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


# ============================================
# AUTO RESOLVE RULES VIEWS (Admin only)
# ============================================

class AutoResolveRuleListView(APIView):
    """Get all auto-resolve rules (Admin only)."""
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
    """Create auto-resolve rule (Admin only)."""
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
            priority=data.get('priority', 0),
            is_active=data.get('is_active', True)
        )
        
        return Response({
            'success': True,
            'message': 'Auto-resolve rule created',
            'rule': AutoResolveRuleSerializer(rule).data
        }, status=status.HTTP_201_CREATED)


# ============================================
# AI ASSISTANT VIEWS (Unchanged)
# ============================================

class AIAssistantChatView(APIView):
    """AI Assistant Chat Endpoint."""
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
    """Get AI Assistant Help Topics."""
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
    """Get AI Assistant System Status."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        assistant = get_assistant()
        status_info = assistant.get_system_status()
        
        return Response({
            'success': True,
            'status': status_info
        }, status=status.HTTP_200_OK)


class AIAssistantClearMemoryView(APIView):
    """Clear AI Chat Memory."""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        assistant = get_assistant()
        session_id = request.data.get('session_id', str(request.user.id))
        
        result = assistant.clear_memory(session_id)
        
        return Response(result, status=status.HTTP_200_OK)


class AIFeedbackView(APIView):
    """Submit feedback for AI response."""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        question = request.data.get('question', '')
        response_text = request.data.get('response', '')
        was_helpful = request.data.get('was_helpful', False)
        correct_response = request.data.get('correct_response', '')
        
        print(f"[AI Feedback] User: {request.user.id}")
        print(f"  Question: {question[:100]}...")
        print(f"  Helpful: {was_helpful}")
        if not was_helpful and correct_response:
            print(f"  Suggested: {correct_response[:100]}...")
        
        return Response({
            'success': True,
            'message': 'Thank you for your feedback! The DMS team will use it to improve.'
        }, status=status.HTTP_200_OK)