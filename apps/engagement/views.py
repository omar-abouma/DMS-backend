# apps/engagement/views.py - COMPLETE CORRECTED VERSION
# UPDATED FOR FIXED LEVY SYSTEM - NO DECLARATION
# CORRECTED: Removed admin_notes, added proper escalation flow
# ADMIN IS NOT INVOLVED IN APPEALS - ONLY AUTHORITY WITH P007 PERMISSION

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework import status
from django.utils import timezone
from django.db.models import Q, Count, Sum, Avg
from django.core.paginator import Paginator

from apps.core.models import TraderProfile, AuthorityProfile, Zone
from apps.core.permissions import IsAuthority, HasPermission
from apps.core.services import NotificationService

from .models import (
    Appeal, News, NewsCategory, AutoResolveRule, 
    AppealResponse, ExcuseRule
)
from .serializers import (
    AppealSubmitSerializer, AppealListSerializer, AppealDetailSerializer, 
    AppealResolveSerializer, AppealEscalateSerializer, BulkResolveSerializer,
    NewsListSerializer, NewsDetailSerializer, NewsCategorySerializer, 
    NewsCreateSerializer, NewsUpdateSerializer,
    AutoResolveRuleSerializer, AutoResolveRuleCreateSerializer, 
    AppealResponseSerializer, ExcuseRuleSerializer, ExcuseRuleCreateSerializer
)
from .services import AppealService, NewsService, ExcuseRuleService
from .ai.dms_ai_service import DMSTensorFlowAssistant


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
# TRADER APPEAL VIEWS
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
        
        # Get affected days for excuse requests
        affected_days = data.get('affected_days')
        if data.get('appeal_type') == 'excuse_request' and not affected_days:
            affected_days = [timezone.now().date().isoformat()]
        
        appeal, message = AppealService.submit_appeal(
            trader_id=trader.id,
            appeal_type=data['appeal_type'],
            written_reason=data['written_reason'],
            evidence=data.get('evidence'),
            affected_days=affected_days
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
            'auto_resolved': appeal.auto_resolved,
            'appeal_type': appeal.appeal_type,
            'is_excuse_request': appeal.is_excuse_request(),
            'affected_days': appeal.affected_days,
            'submitted_at': appeal.submitted_date.isoformat()
        }, status=status.HTTP_201_CREATED)


class AppealListView(APIView):
    """
    Get all appeals for the logged-in trader.
    
    GET /api/v1/appeal/list/
    Query params: ?status=pending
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
        
        appeals = AppealService.get_appeals_by_trader(trader.id, status_filter)
        serializer = AppealListSerializer(appeals, many=True)
        
        # Statistics
        stats = {
            'total': appeals.count(),
            'pending': appeals.filter(status='pending').count(),
            'approved': appeals.filter(status='approved').count(),
            'rejected': appeals.filter(status='rejected').count(),
            'auto_resolved': appeals.filter(auto_resolved=True).count()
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
    """
    Upload evidence for an appeal.
    
    POST /api/v1/appeal/<appeal_id>/evidence/
    """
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
        
        if evidence.size > 5 * 1024 * 1024:  # 5MB
            return Response({
                'success': False,
                'error': 'File too large. Maximum 5MB'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Validate file type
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
    """
    Cancel a pending appeal.
    
    POST /api/v1/appeal/<appeal_id>/cancel/
    """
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
        
        # Send notification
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
# AUTHORITY APPEAL VIEWS (P007 REQUIRED)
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
    - escalated_only: true/false (for supervisors)
    - page: 1
    - page_size: 20
    """
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def get(self, request):
        staff = request.user.authority_profile
        
        # P007 is the appeals management permission
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 (Manage Appeals) required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # Base queryset
        appeals = Appeal.objects.all().select_related(
            'trader', 'trader__user', 'excuse', 'escalated_by'
        )
        
        # ============================================
        # ZONE FILTERING - CORRECTED
        # ============================================
        if staff.has_permission('P018'):
            # Admin/Full access - sees ALL appeals
            pass
        else:
            # Check if user is a supervisor
            is_supervisor = staff.is_supervisor() or staff.get_zone_supervisor() is not None
            
            if is_supervisor:
                # Supervisor - sees appeals from zones they supervise
                supervised_zones = Zone.objects.filter(
                    supervisor=staff
                ).values_list('name', flat=True)
                
                if supervised_zones:
                    appeals = appeals.filter(trader__assigned_zone__in=supervised_zones)
                else:
                    # Fallback: supervisor sees their own zone
                    appeals = appeals.filter(trader__assigned_zone=staff.assigned_zone)
            else:
                # Staff - ONLY their assigned zone
                if staff.assigned_zone:
                    appeals = appeals.filter(trader__assigned_zone=staff.assigned_zone)
                else:
                    # Staff without zone should see nothing
                    appeals = appeals.none()
        
        # ============================================
        # FILTERS
        # ============================================
        status_filter = request.query_params.get('status')
        if status_filter:
            appeals = appeals.filter(status=status_filter)
        
        type_filter = request.query_params.get('type')
        if type_filter:
            appeals = appeals.filter(appeal_type=type_filter)
        
        priority = request.query_params.get('priority')
        if priority:
            appeals = appeals.filter(priority=priority)
        
        # ✅ NEW: Filter for escalated appeals only (supervisor view)
        escalated_only = request.query_params.get('escalated_only')
        if escalated_only and escalated_only.lower() == 'true':
            appeals = appeals.filter(escalation_level__gte=1, status='under_review')
        
        # Search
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
        
        # Build response data
        data = []
        for appeal in paginated_appeals:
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
                # ✅ NEW: Escalation info
                'escalation_level': appeal.escalation_level,
                'escalated_at': appeal.escalated_at.isoformat() if appeal.escalated_at else None,
                'escalated_by': appeal.escalated_by.full_name if appeal.escalated_by else None,
                'trader': {
                    'id': appeal.trader.id,
                    'trader_id': appeal.trader.trader_id_code,
                    'full_name': appeal.trader.user.full_name,
                    'phone_number': appeal.trader.user.phone_number,
                    'category': appeal.trader.category,
                    'assigned_zone': appeal.trader.assigned_zone,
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
            'escalated': appeals.filter(escalation_level__gte=1).count(),  # ✅ NEW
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
                'excuse', 'escalated_by'
            ).get(id=appeal_id)
            
            # Zone check
            if not staff.has_permission('P018'):
                # Check if staff can view this appeal based on zone
                is_supervisor = staff.is_supervisor() or staff.get_zone_supervisor() is not None
                
                if is_supervisor:
                    # Supervisor can view appeals from zones they supervise
                    supervised_zones = Zone.objects.filter(
                        supervisor=staff
                    ).values_list('name', flat=True)
                    
                    if appeal.trader.assigned_zone not in supervised_zones and appeal.trader.assigned_zone != staff.assigned_zone:
                        return Response({
                            'success': False,
                            'error': 'You do not have permission to view this appeal'
                        }, status=status.HTTP_403_FORBIDDEN)
                else:
                    # Staff can only view their own zone
                    if appeal.trader.assigned_zone != staff.assigned_zone:
                        return Response({
                            'success': False,
                            'error': 'You do not have permission to view this appeal'
                        }, status=status.HTTP_403_FORBIDDEN)
            
            # Build response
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
                # ❌ REMOVED: 'admin_notes'
                'resolution': appeal.resolution,
                'submitted_date': appeal.submitted_date.isoformat() if appeal.submitted_date else None,
                'submitted_to_authority_at': appeal.submitted_to_authority_at.isoformat() if appeal.submitted_to_authority_at else None,
                'resolved_date': appeal.resolved_date.isoformat() if appeal.resolved_date else None,
                # ✅ NEW: Escalation details
                'escalation_level': appeal.escalation_level,
                'escalated_at': appeal.escalated_at.isoformat() if appeal.escalated_at else None,
                'escalation_reason': appeal.escalation_reason,
                'escalated_by': {
                    'id': appeal.escalated_by.id if appeal.escalated_by else None,
                    'name': appeal.escalated_by.full_name if appeal.escalated_by else None,
                } if appeal.escalated_by else None,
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
                'trader': {
                    'id': appeal.trader.id,
                    'trader_id': appeal.trader.trader_id_code or appeal.trader.trader_id,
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
    
    ❌ NO admin_notes field
    ✅ Only resolution and status
    """
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def put(self, request, appeal_id):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 (Manage Appeals) required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # ✅ CORRECTED: Use updated serializer without admin_notes
        serializer = AppealResolveSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            data = serializer.validated_data
            
            # ✅ CORRECTED: No admin_notes parameter
            appeal, message = AppealService.resolve_appeal(
                appeal_id=appeal_id,
                authority_id=staff.id,
                resolution=data['resolution'],
                status=data['status']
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
    
    ✅ NEW: Proper escalation with reason
    """
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def post(self, request, appeal_id):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 (Manage Appeals) required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # ✅ NEW: Use EscalateSerializer
        serializer = AppealEscalateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            data = serializer.validated_data
            
            # ✅ NEW: Escalate with reason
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
            
            # Get supervisor info for response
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
        
        # Zone filter
        zone = staff.assigned_zone if not staff.has_permission('P018') else None
        stats = AppealService.get_appeal_statistics(zone=zone)
        
        # Additional stats for authority dashboard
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
    
    ❌ NO admin_notes field
    """
    permission_classes = [IsAuthenticated, IsAuthority]
    
    def post(self, request):
        staff = request.user.authority_profile
        
        if not staff.has_permission('P007'):
            return Response({
                'success': False,
                'error': 'Permission denied. P007 (Manage Appeals) required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # ✅ CORRECTED: Updated serializer without admin_notes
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
                # ✅ CORRECTED: No admin_notes parameter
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
# EXCUSE RULE VIEWS (Admin only - System Configuration)
# ============================================

class ExcuseRuleListView(APIView):
    """
    Get all excuse rules (Admin only).
    
    GET /api/v1/admin/excuse-rules/
    """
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
    """
    Create an excuse rule (Admin only).
    
    POST /api/v1/admin/excuse-rules/create/
    """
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
    """
    Update an excuse rule (Admin only).
    
    PUT /api/v1/admin/excuse-rules/<rule_id>/
    """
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
            'rule': ExcuseRuleSerializer(rule).data        }, status=status.HTTP_200_OK)


# ============================================
# TRADER NEWS VIEWS
# ============================================

class NewsListView(APIView):
    """
    Get all published news.
    
    GET /api/v1/news/
    Query params: ?page=1&page_size=10
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        trader_id = None
        if request.user.user_type == 'trader':
            trader_id = request.user.trader_profile.id
        
        news = NewsService.get_published_news(trader_id)
        
        if news is None:
            news = []
        
        # Pagination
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
    """
    Get news details.
    
    GET /api/v1/news/<news_id>/
    """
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
    """
    Get all news categories.
    
    GET /api/v1/news/categories/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        categories = NewsCategory.objects.filter(is_active=True)
        serializer = NewsCategorySerializer(categories, many=True)
        
        return Response({
            'success': True,
            'categories': serializer.data
        }, status=status.HTTP_200_OK)


class MarkNewsReadView(APIView):
    """
    Mark news as read.
    
    POST /api/v1/news/<news_id>/read/
    """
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
    """
    Get unread news count.
    
    GET /api/v1/news/unread/count/
    """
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
# AUTHORITY NEWS VIEWS (P014 required)
# ============================================

class CreateNewsView(APIView):
    """
    Create news (Authority only - P014 required).
    
    POST /api/v1/authority/news/create/
    """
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
    """
    Update news (Authority only - P014 required).
    
    PUT /api/v1/authority/news/<news_id>/update/
    """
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
    """
    Publish news (Authority only - P014 required).
    
    POST /api/v1/authority/news/<news_id>/publish/
    """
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
    """
    Get all news (Authority only - P014 required).
    
    GET /api/v1/authority/news/
    """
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
# AUTO RESOLVE RULES VIEWS (Admin only - System Config)
# ============================================

class AutoResolveRuleListView(APIView):
    """
    Get all auto-resolve rules (Admin only).
    
    GET /api/v1/admin/auto-resolve-rules/
    """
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
    """
    Create auto-resolve rule (Admin only).
    
    POST /api/v1/admin/auto-resolve-rules/create/
    """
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
# AI ASSISTANT VIEWS
# ============================================

class AIAssistantChatView(APIView):
    """
    AI Assistant Chat Endpoint.
    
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
    """
    Get AI Assistant Help Topics.
    
    GET /api/v1/ai/help/
    """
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
    """
    Get AI Assistant System Status.
    
    GET /api/v1/ai/status/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        assistant = get_assistant()
        status_info = assistant.get_system_status()
        
        return Response({
            'success': True,
            'status': status_info
        }, status=status.HTTP_200_OK)


class AIAssistantClearMemoryView(APIView):
    """
    Clear AI Chat Memory.
    
    POST /api/v1/ai/clear-memory/
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        assistant = get_assistant()
        session_id = request.data.get('session_id', str(request.user.id))
        
        result = assistant.clear_memory(session_id)
        
        return Response(result, status=status.HTTP_200_OK)


class AIFeedbackView(APIView):
    """
    Submit feedback for AI response.
    
    POST /api/v1/ai/feedback/
    """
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


# ============================================
# SUMMARY OF CHANGES
# ============================================
"""
CHANGES MADE:

1. ❌ REMOVED: admin_notes from ResolveAppealView
   - No longer accepts admin_notes in request
   - Removed from resolve_appeal call

2. ❌ REMOVED: admin_notes from BulkResolveAppealsView
   - No longer accepts admin_notes in request

3. ❌ REMOVED: admin_notes from AuthorityAppealDetailView
   - Removed from response data

4. ✅ ADDED: AppealEscalateSerializer import
   - For proper escalation with reason

5. ✅ UPDATED: EscalateAppealView
   - Now accepts 'reason' field (required)
   - Returns escalation details including supervisor info
   - Proper validation

6. ✅ UPDATED: AuthorityAppealListView
   - Added escalated_only filter for supervisors
   - Added escalation fields to response
   - Proper zone-based filtering for supervisors vs staff

7. ✅ UPDATED: AuthorityAppealDetailView
   - Added escalation_reason and escalated_by fields
   - Proper zone permission checks for supervisors

8. ✅ UPDATED: BulkResolveAppealsView
   - Removed admin_notes from resolve_appeal call

9. ✅ UPDATED: Statistics
   - Added escalated count to statistics
"""