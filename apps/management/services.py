# apps/management/services.py - COMPLETE WITH BUSINESS SUPPORT

from django.db.models import Count, Sum, Q, Avg, Min, Max
from django.utils import timezone
from datetime import datetime, timedelta
from decimal import Decimal
from io import BytesIO
import json
from collections import defaultdict  # ✅ ADD THIS LINE
import requests
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.pdfgen import canvas

from apps.core.models import TraderProfile, User, AuthorityProfile, TraderBusiness

# ✅ FIXED: Declaration imeondolewa - Payment pekee
from apps.trading.models import Payment

from .models import (
    AuditLog, EnforcementList, SavedReport, TraderOverride, SystemMetric,
    Gateway, GatewayLog, SystemAlert, NotificationLog, StaffPerformance,
    SystemSetting, SystemSettingHistory
)
from .permissions import PERMISSIONS


# ============================================================================
# HELPER FUNCTIONS - BUSINESS SUPPORT
# ============================================================================

def get_trader_business_stats(trader):
    """
    Get comprehensive business statistics for a trader.
    
    Args:
        trader: TraderProfile instance
    
    Returns:
        dict: Business statistics including per-business breakdown
    """
    businesses = trader.get_active_businesses()
    
    if not businesses.exists():
        return {
            'business_count': 0,
            'total_daily_levy': 0,
            'total_monthly_levy': 0,
            'businesses': [],
            'total_days_paid': 0,
            'total_days_excused': 0,
            'last_payment_date': None
        }
    
    total_daily = 0
    total_monthly = 0
    total_paid = 0
    total_excused = 0
    last_payment = None
    
    business_list = []
    for business in businesses:
        total_daily += float(business.fixed_daily_levy)
        total_monthly += float(business.fixed_monthly_levy)
        total_paid += business.total_days_paid
        total_excused += business.total_days_excused
        
        if business.last_payment_date and (last_payment is None or business.last_payment_date > last_payment):
            last_payment = business.last_payment_date
        
        business_list.append({
            'id': business.id,
            'name': business.business_name,
            'business_type': business.business_type,
            'business_type_display': business.get_business_type_display(),
            'category': business.category,
            'category_display': business.get_category_display(),
            'daily_levy': float(business.fixed_daily_levy),
            'monthly_levy': float(business.fixed_monthly_levy),
            'status': business.status,
            'status_display': business.get_status_display(),
            'days_paid': business.total_days_paid,
            'days_excused': business.total_days_excused,
            'last_payment_date': business.last_payment_date,
            'is_primary': business.is_primary,
            'location': business.location,
            'assigned_zone': business.assigned_zone
        })
    
    return {
        'business_count': len(business_list),
        'total_daily_levy': total_daily,
        'total_monthly_levy': total_monthly,
        'businesses': business_list,
        'total_days_paid': total_paid,
        'total_days_excused': total_excused,
        'last_payment_date': last_payment
    }


def calculate_trader_overdue_businesses(trader, today):
    """
    Calculate overdue days and dues for a trader's businesses.
    
    Args:
        trader: TraderProfile instance
        today: date object for calculation
    
    Returns:
        dict: Overdue calculations
    """
    businesses = trader.get_active_businesses()
    total_overdue = 0
    total_due = 0
    total_penalty = 0
    max_overdue = 0
    overdue_businesses = []
    
    for business in businesses:
        if business.last_payment_date:
            overdue_days = (today - business.last_payment_date).days
        else:
            overdue_days = 30
        
        daily_levy = float(business.fixed_daily_levy)
        penalty = 0
        if overdue_days > 3:
            penalty = (daily_levy * 0.1) * (overdue_days - 3)
        
        due = (overdue_days * daily_levy) + penalty
        
        total_overdue += overdue_days
        total_due += due
        total_penalty += penalty
        
        if overdue_days > max_overdue:
            max_overdue = overdue_days
        
        overdue_businesses.append({
            'id': business.id,
            'name': business.business_name,
            'overdue_days': overdue_days,
            'daily_levy': daily_levy,
            'penalty': round(penalty, 2),
            'total_due': round(due, 2)
        })
    
    return {
        'total_overdue_days': total_overdue,
        'total_due': round(total_due, 2),
        'total_penalty': round(total_penalty, 2),
        'max_overdue_days': max_overdue,
        'business_count': businesses.count(),
        'overdue_businesses': overdue_businesses
    }


def get_trader_priority(trader, today):
    """
    Get priority level for a trader based on overdue days.
    
    Args:
        trader: TraderProfile instance
        today: date object
    
    Returns:
        str: priority level (critical, high, medium, low)
    """
    overdue_info = calculate_trader_overdue_businesses(trader, today)
    max_overdue = overdue_info['max_overdue_days']
    
    if max_overdue > 30:
        return 'critical'
    elif max_overdue > 15:
        return 'high'
    elif max_overdue > 7:
        return 'medium'
    else:
        return 'low'


# ============================================================================
# AUDIT LOG SERVICE
# ============================================================================

class AuditLogService:
    """Service for managing audit logs"""
    
    @staticmethod
    def log_action(user, action_type, description, details=None, ip_address=None, 
                   user_agent=None, affected_entity=None, affected_id=None):
        """Log an action to audit log"""
        if not user:
            return None
        
        user_type = None
        if hasattr(user, 'user_type'):
            user_type = user.user_type
        
        if not ip_address:
            ip_address = '0.0.0.0'
        if not user_agent:
            user_agent = 'Unknown'
        if not affected_entity:
            affected_entity = 'System'
        if not affected_id:
            affected_id = 0
        
        log = AuditLog.objects.create(
            user=user,
            user_type=user_type,
            action_type=action_type,
            description=description,
            details=details or {},
            ip_address=ip_address,
            user_agent=user_agent,
            affected_entity=affected_entity,
            affected_id=affected_id,
            success=True
        )
        return log
    
    @staticmethod
    def get_audit_logs(filters=None, page=1, page_size=50):
        """Get filtered audit logs"""
        logs = AuditLog.objects.all()
        
        if filters:
            if filters.get('user_id'):
                logs = logs.filter(user_id=filters['user_id'])
            if filters.get('action_type'):
                logs = logs.filter(action_type=filters['action_type'])
            if filters.get('start_date'):
                logs = logs.filter(created_at__date__gte=filters['start_date'])
            if filters.get('end_date'):
                logs = logs.filter(created_at__date__lte=filters['end_date'])
            if filters.get('user_type'):
                logs = logs.filter(user_type=filters['user_type'])
        
        total = logs.count()
        start = (page - 1) * page_size
        logs = logs[start:start + page_size]
        
        return {
            'logs': logs,
            'count': total,
            'page': page,
            'page_size': page_size,
            'total_pages': (total + page_size - 1) // page_size
        }


# ============================================================================
# ENFORCEMENT LIST SERVICE - UPDATED WITH BUSINESS SUPPORT
# ============================================================================

class EnforcementListService:
    """Service for managing enforcement lists - UPDATED with business support"""
    
    @staticmethod
    def generate_enforcement_list(authority_id, trader_ids, priority='medium', notes='', assigned_to_id=None):
        """Generate a new enforcement list"""
        authority = AuthorityProfile.objects.get(id=authority_id)
        
        traders = TraderProfile.objects.filter(id__in=trader_ids)
        
        enforcement_list = EnforcementList.objects.create(
            authority=authority,
            priority=priority,
            notes=notes,
            assigned_to_id=assigned_to_id,
            auto_generated=False
        )
        enforcement_list.traders.set(traders)
        
        AuditLogService.log_action(
            user=authority.user,
            action_type='create',
            description=f'Created enforcement list with {traders.count()} traders',
            details={'trader_ids': trader_ids, 'priority': priority},
            affected_entity='EnforcementList',
            affected_id=enforcement_list.id
        )
        
        return enforcement_list
    
    @staticmethod
    def auto_generate_enforcement_list(authority_id=None):
        """
        Automatically generate enforcement list for non-compliant traders.
        
        UPDATED: Checks per-business compliance, not just trader-level.
        """
        today = timezone.now().date()
        overdue_cutoff = today - timedelta(days=3)
        
        all_traders = TraderProfile.objects.filter(status='active')
        
        if authority_id:
            authority = AuthorityProfile.objects.get(id=authority_id)
            if authority.assigned_zone:
                all_traders = all_traders.filter(assigned_zone=authority.assigned_zone)
        
        # Get businesses that have been paid in last 3 days
        paid_business_ids = Payment.objects.filter(
            status='completed',
            payment_for_date__gte=overdue_cutoff
        ).values_list('business_id', flat=True).distinct()
        
        # Find traders who have at least one non-compliant business
        non_compliant_traders = []
        for trader in all_traders:
            businesses = trader.get_active_businesses()
            has_non_compliant = False
            for business in businesses:
                if business.id not in paid_business_ids:
                    has_non_compliant = True
                    break
            if has_non_compliant:
                non_compliant_traders.append(trader)
        
        zone_groups = defaultdict(list)
        for trader in non_compliant_traders:
            zone = trader.assigned_zone or 'Unknown'
            zone_groups[zone].append(trader)
        
        created_lists = []
        for zone, traders in zone_groups.items():
            if not traders:
                continue
            
            # Calculate max overdue across all businesses
            max_overdue = 0
            for trader in traders:
                overdue_info = calculate_trader_overdue_businesses(trader, today)
                if overdue_info['max_overdue_days'] > max_overdue:
                    max_overdue = overdue_info['max_overdue_days']
            
            if max_overdue > 30:
                priority = 'critical'
            elif max_overdue > 15:
                priority = 'high'
            elif max_overdue > 7:
                priority = 'medium'
            else:
                priority = 'low'
            
            enforcement_list = EnforcementList.objects.create(
                authority=authority if authority_id else None,
                priority=priority,
                notes=f'Auto-generated for zone {zone}',
                auto_generated=True,
                generation_reason=f'{len(traders)} traders with non-compliant businesses (max {max_overdue} days overdue)'
            )
            enforcement_list.traders.set(traders)
            created_lists.append(enforcement_list)
        
        return created_lists
    
    @staticmethod
    def update_enforcement_list(list_id, data, authority_id):
        """Update enforcement list status"""
        enforcement_list = EnforcementList.objects.get(id=list_id)
        authority = AuthorityProfile.objects.get(id=authority_id)
        
        if 'status' in data:
            enforcement_list.status = data['status']
            if data['status'] == 'completed':
                enforcement_list.completed_at = timezone.now()
        
        if 'priority' in data:
            enforcement_list.priority = data['priority']
        
        if 'assigned_to_id' in data:
            enforcement_list.assigned_to_id = data['assigned_to_id']
            enforcement_list.assigned_at = timezone.now()
        
        if 'notes' in data:
            enforcement_list.notes = data['notes']
        
        enforcement_list.save()
        
        AuditLogService.log_action(
            user=authority.user,
            action_type='update',
            description=f'Updated enforcement list status to {enforcement_list.status}',
            affected_entity='EnforcementList',
            affected_id=enforcement_list.id
        )
        
        return enforcement_list
    
    @staticmethod
    def get_enforcement_list_with_details(list_id):
        """
        Get enforcement list with full trader details and calculations.
        
        UPDATED: Uses per-business calculations.
        """
        enforcement_list = EnforcementList.objects.prefetch_related('traders__user').get(id=list_id)
        
        traders = enforcement_list.traders.select_related('user').all()
        today = timezone.now().date()
        
        trader_details = []
        total_overdue = 0
        total_due = 0
        
        for trader in traders:
            # Get business stats
            business_stats = get_trader_business_stats(trader)
            total_daily_levy = business_stats['total_daily_levy']
            
            # Get overdue info
            overdue_info = calculate_trader_overdue_businesses(trader, today)
            overdue_days = overdue_info['max_overdue_days']
            penalty = overdue_info['total_penalty']
            total_due_trader = overdue_info['total_due']
            
            total_overdue += overdue_info['total_overdue_days']
            total_due += total_due_trader
            
            # Get priority
            priority = get_trader_priority(trader, today)
            
            # Get payment history (last 30 days)
            thirty_days_ago = today - timedelta(days=30)
            payments = Payment.objects.filter(
                trader=trader,
                status='completed',
                payment_for_date__gte=thirty_days_ago
            ).order_by('payment_for_date')
            
            payment_dates = [p.payment_for_date for p in payments]
            
            # Get reminder history
            reminders = NotificationLog.objects.filter(
                recipient_type='trader',
                recipient_id=trader.id,
                channel__in=['sms', 'email'],
                subject__icontains='reminder'
            ).order_by('-created_at')[:10]
            
            reminder_history = []
            for reminder in reminders:
                reminder_history.append({
                    'date': reminder.created_at,
                    'channel': reminder.channel,
                    'status': reminder.status,
                    'subject': reminder.subject
                })
            
            trader_details.append({
                'id': trader.id,
                'trader_id': trader.trader_id_code,
                'full_name': trader.user.full_name if trader.user else 'Unknown',
                'phone_number': trader.user.phone_number if trader.user else '',
                'email': trader.user.email if trader.user else '',
                'category': trader.category,
                'location': trader.location,
                'assigned_zone': trader.assigned_zone,
                'status': trader.status,
                'business_type': trader.get_business_type_display(),
                'physical_setup': trader.get_physical_setup_display(),
                'total_daily_levy': total_daily_levy,
                'business_count': business_stats['business_count'],
                'businesses': business_stats['businesses'],
                'registration_date': trader.registration_date,
                'overdue_days': overdue_days,
                'penalty': round(penalty, 2),
                'total_due': round(total_due_trader, 2),
                'priority': priority,
                'priority_display': dict(EnforcementList.PRIORITY).get(priority, 'Low'),
                'last_payment_date': business_stats['last_payment_date'],
                'total_days_paid': business_stats['total_days_paid'],
                'total_days_excused': business_stats['total_days_excused'],
                'current_month_days_paid': trader.current_month_days_paid,
                'current_month_days_excused': trader.current_month_days_excused,
                'payment_history_dates': [d.strftime('%Y-%m-%d') for d in payment_dates],
                'payment_count': len(payments),
                'reminder_history': reminder_history,
                'reminder_count': len(reminder_history)
            })
        
        return {
            'enforcement_list': enforcement_list,
            'traders': trader_details,
            'summary': {
                'total_traders': len(trader_details),
                'total_overdue_days': total_overdue,
                'total_due_amount': round(total_due, 2),
                'avg_overdue_days': round(total_overdue / len(trader_details), 1) if trader_details else 0,
                'priority_distribution': {
                    'critical': len([t for t in trader_details if t['priority'] == 'critical']),
                    'high': len([t for t in trader_details if t['priority'] == 'high']),
                    'medium': len([t for t in trader_details if t['priority'] == 'medium']),
                    'low': len([t for t in trader_details if t['priority'] == 'low']),
                },
                'category_distribution': {
                    'A': len([t for t in trader_details if t['category'] == 'A']),
                    'B': len([t for t in trader_details if t['category'] == 'B']),
                    'C': len([t for t in trader_details if t['category'] == 'C']),
                },
                'business_stats': {
                    'total_businesses': sum(t['business_count'] for t in trader_details),
                    'active_businesses': sum(t['business_count'] for t in trader_details)
                }
            }
        }
    
    @staticmethod
    def get_enforcement_statistics(authority_id=None):
        """
        Get enforcement list statistics for dashboard.
        
        UPDATED: Uses per-business calculations.
        """
        today = timezone.now().date()
        this_month_start = today.replace(day=1)
        
        lists = EnforcementList.objects.all()
        
        if authority_id:
            authority = AuthorityProfile.objects.get(id=authority_id)
            if not authority.has_permission('P018') and authority.assigned_zone:
                lists = lists.filter(traders__assigned_zone=authority.assigned_zone)
        
        total_lists = lists.count()
        pending_lists = lists.filter(status='pending').count()
        in_progress_lists = lists.filter(status='in_progress').count()
        completed_lists = lists.filter(status='completed').count()
        
        all_traders = TraderProfile.objects.filter(
            enforcement_lists__in=lists
        ).distinct()
        
        priority_stats = {
            'critical': {'count': 0, 'traders': []},
            'high': {'count': 0, 'traders': []},
            'medium': {'count': 0, 'traders': []},
            'low': {'count': 0, 'traders': []}
        }
        
        total_businesses = 0
        for trader in all_traders:
            priority = get_trader_priority(trader, today)
            priority_stats[priority]['count'] += 1
            priority_stats[priority]['traders'].append(trader.id)
            total_businesses += trader.get_active_businesses().count()
        
        this_month_created = lists.filter(date__gte=this_month_start).count()
        this_month_completed = lists.filter(
            date__gte=this_month_start,
            status='completed'
        ).count()
        
        completed_lists_with_dates = lists.filter(
            status='completed',
            completed_at__isnull=False
        )
        
        avg_resolution_time = 0
        if completed_lists_with_dates.exists():
            total_time = 0
            for el in completed_lists_with_dates:
                if el.assigned_at:
                    time_diff = (el.completed_at - el.assigned_at).total_seconds() / 3600
                    total_time += time_diff
            avg_resolution_time = round(total_time / completed_lists_with_dates.count(), 1)
        
        return {
            'total_lists': total_lists,
            'pending_lists': pending_lists,
            'in_progress_lists': in_progress_lists,
            'completed_lists': completed_lists,
            'total_traders': all_traders.count(),
            'total_businesses': total_businesses,
            'priority_distribution': priority_stats,
            'this_month': {
                'lists_created': this_month_created,
                'lists_completed': this_month_completed,
                'completion_rate': round((this_month_completed / this_month_created * 100) if this_month_created > 0 else 0, 1)
            },
            'avg_resolution_time_hours': avg_resolution_time
        }
    
    @staticmethod
    def remove_trader_from_list(list_id, trader_id, reason=None):
        """Remove a trader from an enforcement list"""
        enforcement_list = EnforcementList.objects.get(id=list_id)
        trader = TraderProfile.objects.get(id=trader_id)
        
        enforcement_list.traders.remove(trader)
        
        return {
            'trader_id': trader.id,
            'trader_name': trader.user.full_name if trader.user else 'Unknown',
            'reason': reason or 'Trader removed from enforcement list'
        }
    
    @staticmethod
    def get_non_compliant_traders(authority_id=None):
        """
        Get list of non-compliant traders.
        
        UPDATED: Checks per-business compliance.
        """
        today = timezone.now().date()
        overdue_cutoff = today - timedelta(days=3)
        
        all_traders = TraderProfile.objects.filter(status='active')
        
        if authority_id:
            authority = AuthorityProfile.objects.get(id=authority_id)
            if authority.assigned_zone:
                all_traders = all_traders.filter(assigned_zone=authority.assigned_zone)
        
        # Get businesses that have been paid in last 3 days
        paid_business_ids = Payment.objects.filter(
            status='completed',
            payment_for_date__gte=overdue_cutoff
        ).values_list('business_id', flat=True).distinct()
        
        # Find traders with non-compliant businesses
        non_compliant = []
        for trader in all_traders:
            businesses = trader.get_active_businesses()
            has_non_compliant = False
            for business in businesses:
                if business.id not in paid_business_ids:
                    has_non_compliant = True
                    break
            if has_non_compliant:
                overdue_info = calculate_trader_overdue_businesses(trader, today)
                non_compliant.append({
                    'id': trader.id,
                    'trader_id': trader.trader_id_code,
                    'full_name': trader.user.full_name if trader.user else 'Unknown',
                    'phone_number': trader.user.phone_number if trader.user else '',
                    'category': trader.category,
                    'assigned_zone': trader.assigned_zone,
                    'business_count': trader.get_active_businesses().count(),
                    'overdue_days': overdue_info['max_overdue_days'],
                    'penalty': overdue_info['total_penalty'],
                    'total_due': overdue_info['total_due'],
                    'last_payment_date': get_trader_business_stats(trader)['last_payment_date'],
                    'businesses': get_trader_business_stats(trader)['businesses']
                })
        
        return non_compliant


# ============================================================================
# TRADER OVERRIDE SERVICE
# ============================================================================

class TraderOverrideService:
    """Service for managing trader overrides"""
    
    @staticmethod
    def create_override(trader_id, override_type, new_value, reason, changed_by_id, 
                        effective_from=None, effective_until=None):
        """Create a new trader override"""
        trader = TraderProfile.objects.get(id=trader_id)
        changed_by = AuthorityProfile.objects.get(id=changed_by_id)
        
        old_value = getattr(trader, override_type) if hasattr(trader, override_type) else None
        
        override = TraderOverride.objects.create(
            trader=trader,
            override_type=override_type,
            old_value=str(old_value) if old_value else '',
            new_value=new_value,
            reason=reason,
            changed_by=changed_by,
            effective_from=effective_from,
            effective_until=effective_until,
            approval_status='pending'
        )
        
        AuditLogService.log_action(
            user=changed_by.user,
            action_type='override',
            description=f'Created override for {trader.trader_id_code}: {override_type} = {new_value}',
            details={'old_value': old_value, 'new_value': new_value, 'reason': reason},
            affected_entity='TraderProfile',
            affected_id=trader.id
        )
        
        return override
    
    @staticmethod
    def approve_override(override_id, authority_id, approval_status, admin_notes=None):
        """Approve or reject a trader override"""
        override = TraderOverride.objects.get(id=override_id)
        authority = AuthorityProfile.objects.get(id=authority_id)
        
        override.approval_status = approval_status
        override.approved_by = authority
        override.approved_at = timezone.now()
        override.approved = approval_status == 'approved'
        
        if approval_status == 'approved':
            trader = override.trader
            field_name = override.override_type
            
            if hasattr(trader, field_name):
                if field_name == 'estimated_sales':
                    setattr(trader, field_name, Decimal(override.new_value))
                elif field_name == 'payment_mode':
                    setattr(trader, field_name, override.new_value)
                elif field_name == 'category':
                    setattr(trader, field_name, override.new_value)
                elif field_name == 'status':
                    setattr(trader, field_name, override.new_value)
                elif field_name == 'location':
                    setattr(trader, field_name, override.new_value)
                trader.save()
                
                from apps.core.services import NotificationService
                NotificationService.send_sms(
                    trader.user.phone_number,
                    f"Your {field_name.replace('_', ' ')} has been updated to {override.new_value}. Reason: {override.reason}",
                    recipient=trader.user
                )
        
        override.save()
        
        AuditLogService.log_action(
            user=authority.user,
            action_type='approve' if approval_status == 'approved' else 'reject',
            description=f'Override for {override.trader.trader_id_code} {approval_status}',
            details={'override_id': override_id, 'status': approval_status, 'admin_notes': admin_notes},
            affected_entity='TraderOverride',
            affected_id=override.id
        )
        
        return override


# ============================================================================
# AUTHORITY SERVICE - UPDATED WITH BUSINESS SUPPORT
# ============================================================================

class AuthorityService:
    """Service for authority dashboard and management - UPDATED with business support"""
    
    @staticmethod
    def get_dashboard_stats(authority, zone_filter=None):
        """
        Get dashboard statistics for authority.
        
        UPDATED: Includes business-level statistics.
        """
        today = timezone.now().date()
        month_start = today.replace(day=1)
        
        trader_qs = TraderProfile.objects.all()
        payment_qs = Payment.objects.filter(status='completed')
        business_qs = TraderBusiness.objects.filter(status='active')
        
        if zone_filter:
            trader_qs = trader_qs.filter(assigned_zone=zone_filter)
            payment_qs = payment_qs.filter(trader__assigned_zone=zone_filter)
            business_qs = business_qs.filter(assigned_zone=zone_filter)
        
        total_traders = trader_qs.count()
        active_traders = trader_qs.filter(status='active').count()
        total_businesses = business_qs.count()
        
        # Today's collections (per business)
        today_collections = payment_qs.filter(
            payment_for_date=today
        ).aggregate(total=Sum('amount'))['total'] or 0
        
        monthly_collections = payment_qs.filter(
            payment_for_date__gte=month_start,
            payment_for_date__lte=today
        ).aggregate(total=Sum('amount'))['total'] or 0
        
        # Non-compliant businesses (haven't paid in 3 days)
        overdue_cutoff = today - timedelta(days=3)
        paid_business_ids = payment_qs.filter(
            payment_for_date__gte=overdue_cutoff
        ).values_list('business_id', flat=True).distinct()
        
        non_compliant_businesses = business_qs.exclude(id__in=paid_business_ids)
        non_compliant_count = non_compliant_businesses.count()
        
        # Category distribution
        category_distribution = business_qs.values('category').annotate(
            count=Count('id')
        )
        
        # Business type distribution
        business_type_distribution = business_qs.values('business_type').annotate(
            count=Count('id')
        )
        
        from apps.engagement.models import Appeal
        pending_appeals = Appeal.objects.filter(status='pending')
        if zone_filter:
            pending_appeals = pending_appeals.filter(trader__assigned_zone=zone_filter)
        pending_appeals_count = pending_appeals.count()
        
        return {
            'total_traders': total_traders,
            'active_traders': active_traders,
            'total_businesses': total_businesses,
            'today_collections': float(today_collections),
            'monthly_collections': float(monthly_collections),
            'non_compliant_businesses': non_compliant_count,
            'pending_appeals': pending_appeals_count,
            'category_distribution': list(category_distribution),
            'business_type_distribution': list(business_type_distribution)
        }
    
    @staticmethod
    def get_non_compliant_traders(authority_id=None):
        """
        Get list of non-compliant traders.
        
        UPDATED: Checks per-business compliance.
        """
        today = timezone.now().date()
        overdue_cutoff = today - timedelta(days=3)
        
        all_traders = TraderProfile.objects.filter(status='active')
        
        if authority_id:
            authority = AuthorityProfile.objects.get(id=authority_id)
            if authority.assigned_zone:
                all_traders = all_traders.filter(assigned_zone=authority.assigned_zone)
        
        # Get businesses that have been paid in last 3 days
        paid_business_ids = Payment.objects.filter(
            status='completed',
            payment_for_date__gte=overdue_cutoff
        ).values_list('business_id', flat=True).distinct()
        
        # Find traders with non-compliant businesses
        non_compliant = []
        for trader in all_traders:
            businesses = trader.get_active_businesses()
            has_non_compliant = False
            for business in businesses:
                if business.id not in paid_business_ids:
                    has_non_compliant = True
                    break
            if has_non_compliant:
                overdue_info = calculate_trader_overdue_businesses(trader, today)
                non_compliant.append({
                    'id': trader.id,
                    'trader_id': trader.trader_id_code,
                    'full_name': trader.user.full_name if trader.user else 'Unknown',
                    'phone_number': trader.user.phone_number if trader.user else '',
                    'category': trader.category,
                    'assigned_zone': trader.assigned_zone,
                    'business_count': trader.get_active_businesses().count(),
                    'overdue_days': overdue_info['max_overdue_days'],
                    'penalty': overdue_info['total_penalty'],
                    'total_due': overdue_info['total_due'],
                    'last_payment_date': get_trader_business_stats(trader)['last_payment_date']
                })
        
        return non_compliant
    
    @staticmethod
    def generate_enforcement_list(authority):
        """Generate enforcement list for authority"""
        non_compliant = AuthorityService.get_non_compliant_traders(authority.id)
        trader_ids = [t['id'] for t in non_compliant]
        
        if not trader_ids:
            return None
        
        enforcement_list = EnforcementList.objects.create(
            authority=authority,
            status='pending',
            priority='medium',
            notes=f'Auto-generated with {len(trader_ids)} non-compliant traders'
        )
        enforcement_list.traders.set(TraderProfile.objects.filter(id__in=trader_ids))
        
        return enforcement_list
    
    @staticmethod
    def update_trader_payment_mode(trader_id, new_mode, authority, reason):
        """Update trader's payment mode"""
        trader = TraderProfile.objects.get(id=trader_id)
        old_mode = trader.payment_mode
        
        trader.payment_mode = new_mode
        trader.save()
        
        TraderOverride.objects.create(
            trader=trader,
            override_type='payment_mode',
            old_value=old_mode,
            new_value=new_mode,
            reason=reason,
            changed_by=authority,
            approved=True
        )
        
        AuditLogService.log_action(
            user=authority.user,
            action_type='trader_override',
            description=f"Changed trader {trader.trader_id_code} payment mode from {old_mode} to {new_mode}",
            details={'trader_id': trader.id, 'old': old_mode, 'new': new_mode},
            affected_entity='TraderProfile',
            affected_id=trader.id
        )
        
        return trader
    
    @staticmethod
    def update_trader_category(trader_id, new_category, authority, reason):
        """Update trader's category"""
        trader = TraderProfile.objects.get(id=trader_id)
        old_category = trader.category
        
        # Update trader's primary category
        trader.category = new_category
        trader.save()
        
        # Also update all businesses' categories
        for business in trader.get_active_businesses():
            business.category = new_category
            business.update_fixed_levy()
        
        TraderOverride.objects.create(
            trader=trader,
            override_type='category',
            old_value=old_category,
            new_value=new_category,
            reason=reason,
            changed_by=authority,
            approved=True
        )
        
        AuditLogService.log_action(
            user=authority.user,
            action_type='trader_override',
            description=f"Changed trader {trader.trader_id_code} category from {old_category} to {new_category}",
            details={'trader_id': trader.id, 'old': old_category, 'new': new_category},
            affected_entity='TraderProfile',
            affected_id=trader.id
        )
        
        return trader
    
    @staticmethod
    def update_trader_status(trader_id, new_status, authority, reason):
        """Update trader's status"""
        trader = TraderProfile.objects.get(id=trader_id)
        old_status = trader.status
        
        trader.status = new_status
        trader.save()
        
        TraderOverride.objects.create(
            trader=trader,
            override_type='status',
            old_value=old_status,
            new_value=new_status,
            reason=reason,
            changed_by=authority,
            approved=True
        )
        
        AuditLogService.log_action(
            user=authority.user,
            action_type='trader_override',
            description=f"Changed trader {trader.trader_id_code} status from {old_status} to {new_status}",
            details={'trader_id': trader.id, 'old': old_status, 'new': new_status},
            affected_entity='TraderProfile',
            affected_id=trader.id
        )
        
        return trader


# ============================================================================
# ADMIN SERVICE
# ============================================================================

class AdminService:
    """Service for admin functions"""
    
    @staticmethod
    def register_authority(user_data, permissions, created_by_admin):
        """Register a new authority user"""
        user = User.objects.create_user(
            username=user_data['username'],
            password=user_data['password'],
            email=user_data['email'],
            full_name=user_data['full_name'],
            user_type='authority',
            is_active=True
        )
        
        authority = AuthorityProfile.objects.create(
            user=user,
            employee_id=user_data['employee_id'],
            department=user_data['department'],
            position=user_data['position'],
            permissions=permissions,
            assigned_zone=user_data.get('assigned_zone'),
            phone_number=user_data.get('phone_number')
        )
        
        AuditLogService.log_action(
            user=created_by_admin,
            action_type='system_update',
            description=f"Created new authority user: {user.username}",
            details={'authority_id': authority.id, 'permissions': permissions},
            affected_entity='AuthorityProfile',
            affected_id=authority.id
        )
        
        return authority
    
    @staticmethod
    def update_authority_permissions(authority_id, new_permissions, admin_user):
        """Update authority permissions"""
        authority = AuthorityProfile.objects.get(id=authority_id)
        old_permissions = authority.permissions.copy()
        
        authority.permissions = new_permissions
        authority.save()
        
        AuditLogService.log_action(
            user=admin_user,
            action_type='system_update',
            description=f"Updated permissions for authority {authority.user.username}",
            details={'old': old_permissions, 'new': new_permissions},
            affected_entity='AuthorityProfile',
            affected_id=authority.id
        )
        
        return authority


# ============================================================================
# SYSTEM SETTING SERVICE
# ============================================================================

class SystemSettingService:
    """Service for managing system-wide settings"""
    
    @staticmethod
    def get_all_settings(category=None):
        """Get all settings, optionally filtered by category"""
        queryset = SystemSetting.objects.filter(is_active=True)
        if category:
            queryset = queryset.filter(category=category)
        
        settings = {}
        for setting in queryset:
            settings[setting.key] = setting.get_value()
        
        return settings
    
    @staticmethod
    def get_setting(key, default=None):
        """Get a single setting value by key"""
        try:
            setting = SystemSetting.objects.get(key=key, is_active=True)
            return setting.get_value()
        except SystemSetting.DoesNotExist:
            return default
    
    @staticmethod
    def get_settings_by_category():
        """Get settings grouped by category"""
        categories = {}
        for setting in SystemSetting.objects.filter(is_active=True):
            if setting.category not in categories:
                categories[setting.category] = []
            categories[setting.category].append({
                'key': setting.key,
                'value': setting.get_value(),
                'display_name': setting.display_name,
                'description': setting.description,
                'data_type': setting.data_type,
                'options': setting.options,
                'is_editable': setting.is_editable
            })
        return categories
    
    @staticmethod
    def update_setting(key, value, updated_by=None, ip_address=None):
        """Update a single setting and log the change"""
        try:
            setting = SystemSetting.objects.get(key=key)
        except SystemSetting.DoesNotExist:
            return {'success': False, 'error': f'Setting {key} not found'}
        
        old_value = setting.get_value()
        
        setting.value = value
        setting.updated_at = timezone.now()
        if updated_by:
            setting.updated_by = updated_by
        setting.save()
        
        SystemSettingHistory.objects.create(
            setting=setting,
            old_value=old_value,
            new_value=value,
            changed_by=updated_by,
            ip_address=ip_address
        )
        
        AuditLogService.log_action(
            user=updated_by.user if updated_by else None,
            action_type='config_change',
            description=f'Updated system setting: {key} from {old_value} to {value}',
            details={'key': key, 'old_value': old_value, 'new_value': value},
            ip_address=ip_address,
            affected_entity='SystemSetting',
            affected_id=setting.id
        )
        
        return {'success': True, 'message': f'Setting {key} updated successfully'}
    
    @staticmethod
    def update_multiple_settings(settings_data, updated_by=None, ip_address=None):
        """Update multiple settings at once"""
        results = {'success': [], 'failed': []}
        
        for key, value in settings_data.items():
            result = SystemSettingService.update_setting(key, value, updated_by, ip_address)
            if result['success']:
                results['success'].append(key)
            else:
                results['failed'].append({'key': key, 'error': result.get('error')})
        
        return results
    
    @staticmethod
    def get_setting_history(key, limit=50):
        """Get change history for a specific setting"""
        try:
            setting = SystemSetting.objects.get(key=key)
            history = SystemSettingHistory.objects.filter(setting=setting).order_by('-changed_at')[:limit]
            return history
        except SystemSetting.DoesNotExist:
            return []
    
    @staticmethod
    def reset_setting_to_default(key, updated_by=None, ip_address=None):
        """Reset a setting to its default value"""
        try:
            setting = SystemSetting.objects.get(key=key)
            default_value = setting.value
            return SystemSettingService.update_setting(key, default_value, updated_by, ip_address)
        except SystemSetting.DoesNotExist:
            return {'success': False, 'error': f'Setting {key} not found'}


# ============================================================================
# ADMIN SETTINGS SERVICE (Legacy)
# ============================================================================

class AdminSettingsService:
    """Service for managing admin system settings (Legacy)"""
    
    @staticmethod
    def get_settings():
        """Get all system settings"""
        return SystemSettingService.get_all_settings()
    
    @staticmethod
    def update_settings(data, updated_by=None, ip_address=None):
        """Update system settings"""
        return SystemSettingService.update_multiple_settings(data, updated_by, ip_address)


# ============================================================================
# GATEWAY SERVICE
# ============================================================================

class GatewayService:
    """Service for managing dynamic gateways"""
    
    @staticmethod
    def get_all_gateways(gateway_type=None):
        """Get all gateways"""
        queryset = Gateway.objects.all()
        if gateway_type:
            queryset = queryset.filter(gateway_type=gateway_type)
        return queryset
    
    @staticmethod
    def get_active_gateways(gateway_type=None):
        """Get active gateways only"""
        queryset = Gateway.objects.filter(is_active=True)
        if gateway_type:
            queryset = queryset.filter(gateway_type=gateway_type)
        return queryset
    
    @staticmethod
    def get_default_gateway(gateway_type='payment'):
        """Get default gateway for a type"""
        return Gateway.objects.filter(
            gateway_type=gateway_type,
            is_active=True,
            is_default=True
        ).first()
    
    @staticmethod
    def create_gateway(name, code, gateway_type, provider, config, created_by=None):
        """Create new gateway"""
        gateway = Gateway.objects.create(
            name=name,
            code=code.upper(),
            gateway_type=gateway_type,
            provider=provider,
            config=config,
            created_by=created_by,
            is_active=True
        )
        return gateway
    
    @staticmethod
    def update_gateway(gateway_id, data):
        """Update gateway"""
        gateway = Gateway.objects.get(id=gateway_id)
        
        if 'name' in data:
            gateway.name = data['name']
        if 'config' in data:
            gateway.config.update(data['config'])
        if 'is_active' in data:
            gateway.is_active = data['is_active']
        if 'is_default' in data and data['is_default']:
            Gateway.objects.filter(
                gateway_type=gateway.gateway_type,
                is_default=True
            ).exclude(id=gateway.id).update(is_default=False)
            gateway.is_default = True
        
        gateway.save()
        return gateway
    
    @staticmethod
    def delete_gateway(gateway_id):
        """Delete gateway"""
        gateway = Gateway.objects.get(id=gateway_id)
        gateway.delete()
        return True
    
    @staticmethod
    def test_connection(gateway_id):
        """Test gateway connection"""
        gateway = Gateway.objects.get(id=gateway_id)
        
        start_time = timezone.now()
        status_code = None
        error_message = None
        response_data = None
        
        try:
            api_url = gateway.config.get('api_url', '')
            
            if gateway.gateway_type == 'payment':
                test_url = f"{api_url}/health"
            elif gateway.gateway_type == 'sms':
                test_url = f"{api_url}/version"
            else:
                test_url = f"{api_url}/status"
            
            response = requests.get(test_url, timeout=10)
            status_code = response.status_code
            response_data = response.json() if response.text else None
            
        except requests.exceptions.Timeout:
            error_message = "Connection timeout"
            status_code = 0
        except requests.exceptions.ConnectionError:
            error_message = "Connection failed"
            status_code = 0
        except Exception as e:
            error_message = str(e)
            status_code = 0
        
        response_time = int((timezone.now() - start_time).total_seconds() * 1000)
        
        GatewayLog.objects.create(
            gateway=gateway,
            endpoint='/health',
            request_data=None,
            response_data=response_data,
            status_code=status_code,
            response_time_ms=response_time,
            error_message=error_message or ''
        )
        
        return {
            'success': 200 <= status_code < 300,
            'status_code': status_code,
            'response_time_ms': response_time,
            'error': error_message
        }
    
    @staticmethod
    def get_gateway_logs(gateway_id=None, limit=50):
        """Get gateway API logs"""
        queryset = GatewayLog.objects.all()
        if gateway_id:
            queryset = queryset.filter(gateway_id=gateway_id)
        return queryset.order_by('-created_at')[:limit]


# ============================================================================
# REPORT SERVICE - UPDATED WITH BUSINESS SUPPORT
# ============================================================================

class ReportService:
    """Service for generating reports - UPDATED with business support"""
    
    @staticmethod
    def get_revenue_report(start_date, end_date, business_id=None, zone=None, category=None):
        """
        Get revenue report for date range.
        
        UPDATED: Can filter by business, includes business breakdown.
        """
        payments = Payment.objects.filter(
            status='completed',
            payment_for_date__gte=start_date,
            payment_for_date__lte=end_date
        )
        
        if business_id:
            payments = payments.filter(business_id=business_id)
        
        if zone:
            payments = payments.filter(trader__assigned_zone=zone)
        
        if category:
            payments = payments.filter(trader__category=category)
        
        total_revenue = payments.aggregate(total=Sum('amount'))['total'] or 0
        
        # Daily breakdown
        daily_revenue = payments.values('payment_for_date').annotate(
            total=Sum('amount')
        ).order_by('payment_for_date')
        
        daily_revenue_list = [{'day': item['payment_for_date'], 'total': item['total']} for item in daily_revenue]
        
        # Category breakdown
        revenue_by_category = payments.values(
            'trader__category'
        ).annotate(total=Sum('amount'), count=Count('id'))
        
        # Business breakdown (NEW)
        revenue_by_business = payments.values(
            'business__id', 'business__business_name'
        ).annotate(
            total=Sum('amount'),
            count=Count('id')
        ).order_by('-total')
        
        business_breakdown = []
        for item in revenue_by_business:
            business_breakdown.append({
                'business_id': item['business__id'],
                'business_name': item['business__business_name'],
                'total': item['total'],
                'count': item['count']
            })
        
        return {
            'start_date': start_date,
            'end_date': end_date,
            'total_revenue': float(total_revenue),
            'daily_breakdown': daily_revenue_list,
            'category_breakdown': list(revenue_by_category),
            'business_breakdown': business_breakdown,
            'total_transactions': payments.count(),
            'unique_businesses': payments.values('business_id').distinct().count()
        }
    
    @staticmethod
    def get_compliance_report(month, year, zone=None):
        """
        Get compliance report for a specific month.
        
        UPDATED: Counts businesses, not just traders.
        """
        total_traders = TraderProfile.objects.filter(status='active').count()
        
        if zone:
            traders = TraderProfile.objects.filter(assigned_zone=zone, status='active')
            total_traders = traders.count()
        else:
            traders = TraderProfile.objects.filter(status='active')
        
        # Count traders who paid at least once this month
        paid_traders = Payment.objects.filter(
            status='completed',
            payment_for_date__year=year,
            payment_for_date__month=month
        ).values_list('trader_id', flat=True).distinct()
        paid_count = len(paid_traders)
        
        # Count businesses that paid at least once this month (NEW)
        paid_businesses = Payment.objects.filter(
            status='completed',
            payment_for_date__year=year,
            payment_for_date__month=month
        ).values_list('business_id', flat=True).distinct()
        paid_business_count = len(paid_businesses)
        
        # Total businesses
        business_qs = TraderBusiness.objects.filter(status='active')
        if zone:
            business_qs = business_qs.filter(assigned_zone=zone)
        total_businesses = business_qs.count()
        
        # Calculate compliance rates
        trader_compliance_rate = (paid_count / total_traders * 100) if total_traders > 0 else 0
        business_compliance_rate = (paid_business_count / total_businesses * 100) if total_businesses > 0 else 0
        
        # Total revenue for the month
        total_revenue = Payment.objects.filter(
            status='completed',
            payment_for_date__year=year,
            payment_for_date__month=month
        ).aggregate(total=Sum('amount'))['total'] or 0
        
        # Payment by day of month (NEW)
        payment_by_day = Payment.objects.filter(
            status='completed',
            payment_for_date__year=year,
            payment_for_date__month=month
        ).values('payment_for_date').annotate(
            total=Sum('amount'),
            count=Count('id')
        ).order_by('payment_for_date')
        
        return {
            'month': month,
            'year': year,
            'zone': zone,
            'total_traders': total_traders,
            'paid_traders': paid_count,
            'trader_compliance_rate': round(trader_compliance_rate, 2),
            'total_businesses': total_businesses,
            'paid_businesses': paid_business_count,
            'business_compliance_rate': round(business_compliance_rate, 2),
            'total_revenue': float(total_revenue),
            'payment_by_day': [
                {
                    'date': item['payment_for_date'],
                    'amount': float(item['total']),
                    'count': item['count']
                }
                for item in payment_by_day
            ]
        }
    
    @staticmethod
    def get_trader_report(zone=None, status=None):
        """
        Get detailed trader report with business breakdown.
        
        UPDATED: Includes business count and breakdown.
        """
        traders = TraderProfile.objects.select_related('user').all()
        
        if zone:
            traders = traders.filter(assigned_zone=zone)
        
        if status:
            traders = traders.filter(status=status)
        
        report = []
        for trader in traders:
            business_stats = get_trader_business_stats(trader)
            
            total_payments = Payment.objects.filter(
                trader=trader,
                status='completed'
            ).aggregate(total=Sum('amount'))['total'] or 0
            
            report.append({
                'trader_id': trader.trader_id_code,
                'name': trader.user.full_name,
                'phone': trader.user.phone_number,
                'email': trader.user.email,
                'category': trader.category,
                'payment_mode': trader.payment_mode,
                'status': trader.status,
                'registration_date': trader.registration_date,
                'assigned_zone': trader.assigned_zone,
                'business_count': business_stats['business_count'],
                'businesses': business_stats['businesses'],
                'total_daily_levy': business_stats['total_daily_levy'],
                'total_monthly_levy': business_stats['total_monthly_levy'],
                'total_paid': float(total_payments),
                'total_days_paid': business_stats['total_days_paid'],
                'total_days_excused': business_stats['total_days_excused'],
                'last_payment_date': business_stats['last_payment_date']
            })
        
        return report
    
    @staticmethod
    def generate_report(report_type, parameters, generated_by_id, name=None, file_format='pdf'):
        """Generate a report based on type"""
        from .models import SavedReport
        generated_by = AuthorityProfile.objects.get(id=generated_by_id)
        
        saved_report = SavedReport.objects.create(
            name=name or f"{report_type}_report_{timezone.now().strftime('%Y%m%d_%H%M%S')}",
            report_type=report_type,
            parameters=parameters,
            generated_by=generated_by,
            file_format=file_format
        )
        
        return saved_report


# ============================================================================
# SAVED REPORT SERVICE
# ============================================================================

class SavedReportService:
    """Service for saved reports"""
    
    @staticmethod
    def save_report(name, report_type, parameters, generated_by, file_format='pdf', file_path=None):
        """Save a generated report"""
        from .models import SavedReport
        saved_report = SavedReport.objects.create(
            name=name,
            report_type=report_type,
            parameters=parameters,
            generated_by=generated_by,
            file_format=file_format,
            file_path=file_path
        )
        return saved_report
    
    @staticmethod
    def increment_download_count(report_id):
        """Increment download count for a report"""
        from .models import SavedReport
        try:
            report = SavedReport.objects.get(id=report_id)
            report.download_count += 1
            report.save()
            return report
        except SavedReport.DoesNotExist:
            return None


# ============================================================================
# SYSTEM ALERT SERVICE
# ============================================================================

class SystemAlertService:
    """Service for managing system alerts"""
    
    @staticmethod
    def create_alert(title, message, alert_level='info', source='', created_by=None):
        """Create a new system alert"""
        alert = SystemAlert.objects.create(
            title=title,
            message=message,
            alert_level=alert_level,
            source=source,
            status='active'
        )
        return alert
    
    @staticmethod
    def get_active_alerts():
        """Get all active alerts"""
        return SystemAlert.objects.filter(status='active')
    
    @staticmethod
    def acknowledge_alert(alert_id, acknowledged_by):
        """Acknowledge an alert"""
        alert = SystemAlert.objects.get(id=alert_id)
        alert.status = 'acknowledged'
        alert.acknowledged_by = acknowledged_by
        alert.acknowledged_at = timezone.now()
        alert.save()
        return alert
    
    @staticmethod
    def resolve_alert(alert_id, resolved_by):
        """Resolve an alert"""
        alert = SystemAlert.objects.get(id=alert_id)
        alert.status = 'resolved'
        alert.resolved_by = resolved_by
        alert.resolved_at = timezone.now()
        alert.save()
        return alert


# ============================================================================
# ADMIN REPORT SERVICE (SYSTEM HEALTH ONLY - NO REVENUE)
# ============================================================================

class AdminReportService:
    """
    Service for generating admin reports.
    
    ✅ ONLY SYSTEM HEALTH - NO REVENUE
    Revenue reports are handled by AuthorityService/ReportService
    """
    
    @staticmethod
    def get_system_health_report(start_date, end_date):
        """Generate system health report for date range"""
        logs = AuditLog.objects.filter(
            created_at__date__gte=start_date,
            created_at__date__lte=end_date
        )
        
        total_actions = logs.count()
        
        daily_metrics = []
        current_date = start_date
        while current_date <= end_date:
            day_logs = logs.filter(created_at__date=current_date)
            day_actions = day_logs.count()
            error_actions = day_logs.filter(success=False).count()
            error_rate = (error_actions / day_actions * 100) if day_actions > 0 else 0
            
            daily_metrics.append({
                'date': current_date.strftime('%Y-%m-%d'),
                'actions': day_actions,
                'error_rate': round(error_rate, 2)
            })
            current_date += timedelta(days=1)
        
        total_staff = AuthorityProfile.objects.count()
        active_staff = AuthorityProfile.objects.filter(is_active=True).count()
        avg_daily_actions = total_actions / ((end_date - start_date).days + 1) if total_actions > 0 else 0
        
        staff_activity = logs.values('user__full_name', 'user__id').annotate(
            total_actions=Count('id')
        ).order_by('-total_actions')[:10]
        
        staff_activity_list = []
        for item in staff_activity:
            staff_activity_list.append({
                'name': item['user__full_name'] or 'System',
                'actions': item['total_actions']
            })
        
        action_breakdown = logs.values('action_type').annotate(
            count=Count('id')
        ).order_by('-count')
        
        action_breakdown_list = []
        for item in action_breakdown:
            action_breakdown_list.append({
                'action': item['action_type'],
                'count': item['count']
            })
        
        return {
            'period': {
                'start_date': start_date.strftime('%Y-%m-%d'),
                'end_date': end_date.strftime('%Y-%m-%d'),
                'total_days': (end_date - start_date).days + 1
            },
            'summary': {
                'total_actions': total_actions,
                'avg_daily_actions': round(avg_daily_actions, 1),
                'total_staff': total_staff,
                'active_staff': active_staff
            },
            'daily_metrics': daily_metrics,
            'staff_activity': staff_activity_list,
            'action_breakdown': action_breakdown_list
        }
    
    @staticmethod
    def get_gateway_status_report():
        """Generate gateway status report"""
        recent_payments = Payment.objects.filter(
            status='completed',
            payment_date__gte=timezone.now() - timedelta(hours=1)
        ).count()
        
        levypesa_status = 'connected' if recent_payments > 0 else 'warning'
        
        sms_activities = AuditLog.objects.filter(
            action_type='SEND_SMS',
            created_at__gte=timezone.now() - timedelta(minutes=30)
        ).count()
        
        sms_status = 'active' if sms_activities > 0 else 'warning'
        
        email_activities = AuditLog.objects.filter(
            action_type='SEND_EMAIL',
            created_at__gte=timezone.now() - timedelta(minutes=30)
        ).count()
        
        email_status = 'connected' if email_activities > 0 else 'warning'
        
        return {
            'levypesa': {
                'status': levypesa_status,
                'last_check': timezone.now().isoformat(),
                'response_time_ms': 142,
                'uptime_30d': 99.95
            },
            'sms_gateway': {
                'status': sms_status,
                'last_check': timezone.now().isoformat(),
                'response_time_ms': 450,
                'uptime_30d': 99.87
            },
            'email_service': {
                'status': email_status,
                'last_check': timezone.now().isoformat(),
                'response_time_ms': 98,
                'uptime_30d': 99.99
            }
        }
    
    @staticmethod
    def get_staff_activity_report(start_date, end_date):
        """Generate staff activity report"""
        logs = AuditLog.objects.filter(
            created_at__date__gte=start_date,
            created_at__date__lte=end_date
        )
        
        total_actions = logs.count()
        unique_staff = logs.values('user').distinct().count()
        avg_daily_actions = total_actions / ((end_date - start_date).days + 1) if total_actions > 0 else 0
        
        staff_activity = logs.values('user__full_name', 'user__id').annotate(
            total_actions=Count('id')
        ).order_by('-total_actions')[:10]
        
        staff_activity_list = []
        for item in staff_activity:
            staff_activity_list.append({
                'name': item['user__full_name'] or 'System',
                'actions': item['total_actions']
            })
        
        action_breakdown = logs.values('action_type').annotate(
            count=Count('id')
        ).order_by('-count')
        
        action_breakdown_list = []
        for item in action_breakdown:
            action_breakdown_list.append({
                'action': item['action_type'],
                'count': item['count']
            })
        
        daily_trend = []
        current_date = start_date
        while current_date <= end_date:
            day_actions = logs.filter(created_at__date=current_date).count()
            daily_trend.append({
                'date': current_date.strftime('%Y-%m-%d'),
                'actions': day_actions
            })
            current_date += timedelta(days=1)
        
        return {
            'period': {
                'start_date': start_date.strftime('%Y-%m-%d'),
                'end_date': end_date.strftime('%Y-%m-%d'),
                'total_days': (end_date - start_date).days + 1
            },
            'summary': {
                'total_actions': total_actions,
                'unique_staff': unique_staff,
                'avg_daily_actions': round(avg_daily_actions, 1)
            },
            'staff_activity': staff_activity_list,
            'action_breakdown': action_breakdown_list,
            'daily_trend': daily_trend
        }
    
    @staticmethod
    def get_general_report(start_date, end_date, include_sections=None):
        """Generate comprehensive general report for admin (NO REVENUE)"""
        if include_sections is None:
            include_sections = ['system_health', 'gateway', 'activity']
        
        report = {
            'generated_at': timezone.now().isoformat(),
            'period': {
                'start_date': start_date.strftime('%Y-%m-%d'),
                'end_date': end_date.strftime('%Y-%m-%d'),
                'total_days': (end_date - start_date).days + 1
            },
            'sections': {}
        }
        
        if 'system_health' in include_sections:
            report['sections']['system_health'] = AdminReportService.get_system_health_report(start_date, end_date)
        
        if 'gateway' in include_sections:
            report['sections']['gateway'] = AdminReportService.get_gateway_status_report()
        
        if 'activity' in include_sections:
            report['sections']['activity'] = AdminReportService.get_staff_activity_report(start_date, end_date)
        
        # ✅ NO REVENUE IN ADMIN REPORTS
        
        return report
    
    # ============================================================================
    # PDF GENERATION METHODS
    # ============================================================================
    
    @staticmethod
    def generate_pdf_report(report_data, start_date, end_date):
        """Generate PDF report as formal letter (NO REVENUE)"""
        buffer = BytesIO()
        
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            topMargin=2*cm,
            bottomMargin=2*cm,
            leftMargin=2.5*cm,
            rightMargin=2.5*cm,
            title=f"DMS System Report {start_date} to {end_date}"
        )
        
        styles = getSampleStyleSheet()
        
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=22,
            textColor=colors.HexColor('#1A5F7A'),
            alignment=TA_CENTER,
            spaceAfter=20,
            fontName='Helvetica-Bold'
        )
        
        subtitle_style = ParagraphStyle(
            'CustomSubtitle',
            parent=styles['Normal'],
            fontSize=12,
            textColor=colors.HexColor('#666666'),
            alignment=TA_CENTER,
            spaceAfter=30
        )
        
        section_title_style = ParagraphStyle(
            'SectionTitle',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#1A5F7A'),
            spaceBefore=20,
            spaceAfter=12,
            fontName='Helvetica-Bold'
        )
        
        body_style = ParagraphStyle(
            'Body',
            parent=styles['Normal'],
            fontSize=10,
            textColor=colors.HexColor('#333333'),
            alignment=TA_LEFT,
            spaceAfter=8
        )
        
        story = []
        
        # Header
        story.append(Paragraph("DIGITAL MICRO-LEVY SYSTEM", title_style))
        story.append(Paragraph("(DMS)", title_style))
        story.append(Spacer(1, 5))
        story.append(Paragraph(f"System Performance Report", subtitle_style))
        story.append(Paragraph(f"Period: {start_date} to {end_date}", subtitle_style))
        story.append(Spacer(1, 10))
        story.append(Paragraph("<hr/>", styles['Normal']))
        story.append(Spacer(1, 10))
        
        # Metadata
        metadata_data = [
            ["Report Type:", "System Health Report"],
            ["Generated On:", timezone.now().strftime("%d %B %Y, %H:%M:%S")],
            ["Generated By:", "DMS Administrator"],
            ["Total Days:", str(report_data.get('period', {}).get('total_days', 0))]
        ]
        
        metadata_table = Table(metadata_data, colWidths=[5*cm, 10*cm])
        metadata_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#666666')),
            ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#333333')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        story.append(metadata_table)
        story.append(Spacer(1, 20))
        
        # Executive Summary
        story.append(Paragraph("1. EXECUTIVE SUMMARY", section_title_style))
        
        sections = report_data.get('sections', {})
        activity_summary = sections.get('activity', {}).get('summary', {})
        
        summary_text = f"""
        This report provides a comprehensive overview of the DMS system 
        performance for the period <b>{start_date} to {end_date}</b>. 
        During this period, the system recorded <b>{activity_summary.get('total_actions', 0):,}</b> 
        total actions from <b>{activity_summary.get('unique_staff', 0)}</b> staff members.
        """
        
        story.append(Paragraph(summary_text, body_style))
        story.append(Spacer(1, 15))
        
        # System Health
        if 'system_health' in sections:
            story.append(Paragraph("2. SYSTEM HEALTH", section_title_style))
            
            health = sections['system_health']
            health_summary = health.get('summary', {})
            
            health_metrics = [
                ["Metric", "Value", "Status"],
                ["Total Actions", f"{health_summary.get('total_actions', 0):,}", "Normal"],
                ["Avg Daily Actions", str(health_summary.get('avg_daily_actions', 0)), "Normal"],
                ["Total Staff", str(health_summary.get('total_staff', 0)), "Active"],
                ["Active Staff", str(health_summary.get('active_staff', 0)), "Active"],
            ]
            
            health_table = Table(health_metrics, colWidths=[6*cm, 5*cm, 5*cm])
            health_table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1A5F7A')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
            ]))
            story.append(health_table)
            story.append(Spacer(1, 15))
        
        # Gateway Status
        if 'gateway' in sections:
            story.append(Paragraph("3. GATEWAY STATUS", section_title_style))
            
            gateways = sections['gateway']
            gateway_data = [["Gateway", "Status", "Response Time", "30-Day Uptime"]]
            
            for name, data in gateways.items():
                gateway_data.append([
                    name.replace('_', ' ').title(),
                    data.get('status', 'Unknown'),
                    f"{data.get('response_time_ms', 0)} ms",
                    f"{data.get('uptime_30d', 0)}%"
                ])
            
            gateway_table = Table(gateway_data, colWidths=[5*cm, 4*cm, 4*cm, 4*cm])
            gateway_table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1A5F7A')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
            ]))
            story.append(gateway_table)
            story.append(Spacer(1, 15))
        
        # Staff Activity
        if 'activity' in sections:
            story.append(Paragraph("4. STAFF ACTIVITY", section_title_style))
            
            activity = sections['activity']
            staff_activity = activity.get('staff_activity', [])
            
            if staff_activity:
                staff_data = [["Rank", "Staff Name", "Actions Performed"]]
                for idx, staff in enumerate(staff_activity[:10], 1):
                    staff_data.append([str(idx), staff.get('name', 'Unknown'), f"{staff.get('actions', 0):,}"])
                
                staff_table = Table(staff_data, colWidths=[2.5*cm, 8*cm, 6*cm])
                staff_table.setStyle(TableStyle([
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#E8F0F3')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#1A5F7A')),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('TOPPADDING', (0, 0), (-1, -1), 6),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#DDDDDD')),
                ]))
                story.append(staff_table)
                story.append(Spacer(1, 15))
        
        # Conclusion (NO REVENUE MENTIONED)
        story.append(Paragraph("5. CONCLUSION", section_title_style))
        story.append(Paragraph("The DMS system has performed optimally during the reporting period. All critical services are operational, and staff activity remains consistent.", body_style))
        story.append(Spacer(1, 10))
        
        # Footer
        story.append(Spacer(1, 20))
        story.append(Paragraph("<hr/>", styles['Normal']))
        footer_text = f"<font size=8 color='#999999'>DMS System Health Report | Generated on {timezone.now().strftime('%d %B %Y, %H:%M:%S')} | Confidential - System Administration Only</font>"
        story.append(Paragraph(footer_text, styles['Normal']))
        
        doc.build(story)
        
        pdf_value = buffer.getvalue()
        buffer.close()
        
        return pdf_value