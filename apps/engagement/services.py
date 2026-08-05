# apps/engagement/services.py - COMPLETE CORRECTED VERSION
# UPDATED FOR FIXED LEVY SYSTEM - NO DECLARATION
# CORRECTED: Removed admin_notes, added proper escalation flow

from datetime import datetime, timedelta
from django.utils import timezone
from django.db.models import Q, Count, Sum, Avg
from django.conf import settings

from apps.core.models import TraderProfile, AuthorityProfile, Zone
from apps.core.services import NotificationService
from apps.trading.models import Excuse, Payment

from .models import (
    Appeal, News, NewsReadStatus, ExcuseRule,
    AutoResolveRule, AppealResponse, NewsCategory, NotificationTemplate
)


# ============================================
# APPEAL SERVICE - CORRECTED
# ============================================

class AppealService:
    """Service for managing appeals - CORRECTED FOR FIXED LEVY SYSTEM"""
    
    @staticmethod
    def submit_appeal(trader_id, appeal_type, written_reason, evidence=None, affected_days=None):
        """
        Submit a new appeal/excuse request.
        
        UPDATED:
        - Uses Excuse model instead of TraderExcuse
        - No declaration or DailyPaymentRecord
        - Uses fixed levy logic
        - Supports multiple affected days
        """
        trader = TraderProfile.objects.get(id=trader_id)
        
        # ============================================
        # VALIDATION
        # ============================================
        
        if appeal_type == 'excuse_request':
            if not affected_days:
                affected_days = [timezone.now().date().isoformat()]
            
            affected_dates = []
            for day in affected_days:
                if isinstance(day, str):
                    affected_dates.append(datetime.strptime(day, '%Y-%m-%d').date())
                else:
                    affected_dates.append(day)
            
            today = timezone.now().date()
            for d in affected_dates:
                if d > today:
                    return None, f"Cannot request excuse for future date: {d}"
            
            for d in affected_dates:
                has_paid = Payment.objects.filter(
                    trader=trader,
                    payment_for_date=d,
                    status='completed'
                ).exists()
                if has_paid:
                    return None, f"You already paid for {d}. Cannot request excuse."
            
            existing_excuses = Excuse.objects.filter(
                trader=trader,
                excuse_date__in=affected_dates,
                status__in=['approved', 'auto_approved']
            )
            if existing_excuses.exists():
                dates = [e.excuse_date.isoformat() for e in existing_excuses]
                return None, f"Already excused for: {', '.join(dates)}"
        
        existing = Appeal.objects.filter(
            trader=trader,
            appeal_type=appeal_type,
            status__in=['pending', 'under_review']
        ).first()
        
        if existing:
            return None, "You already have a pending appeal of this type"
        
        # ============================================
        # CREATE APPEAL
        # ============================================
        
        affected_days_str = []
        if affected_days:
            for d in affected_days:
                if isinstance(d, datetime):
                    affected_days_str.append(d.strftime('%Y-%m-%d'))
                elif isinstance(d, str):
                    affected_days_str.append(d)
                else:
                    affected_days_str.append(str(d))
        
        appeal = Appeal.objects.create(
            trader=trader,
            appeal_type=appeal_type,
            written_reason=written_reason,
            evidence=evidence,
            affected_days=affected_days_str,
            status='pending'
        )
        
        appeal.take_snapshot()
        appeal.add_audit_log(
            action='submitted',
            user=trader.user,
            details={
                'appeal_type': appeal_type,
                'affected_days': affected_days_str,
                'reason_length': len(written_reason)
            }
        )
        
        # ============================================
        # TRY AUTO-RESOLVE
        # ============================================
        
        auto_result = AppealService.try_auto_resolve(appeal)
        
        if auto_result['resolved']:
            appeal.auto_approve(
                reason=auto_result['reason'],
                confidence=auto_result.get('confidence', 0.0)
            )
            appeal.add_audit_log(
                action='auto_resolved',
                user=None,
                details={
                    'reason': auto_result['reason'],
                    'confidence': auto_result.get('confidence', 0.0)
                }
            )
            message = f"Your appeal has been automatically resolved. {auto_result['reason']}"
        else:
            appeal.send_to_authority()
            appeal.add_audit_log(
                action='sent_to_authority',
                user=None,
                details={'reason': 'Could not auto-resolve'}
            )
            message = "Your appeal has been submitted and sent to authority for review."
        
        # ============================================
        # SEND NOTIFICATIONS
        # ============================================
        
        NotificationService.send_sms(
            trader.user.phone_number,
            f"DMS: {message} Appeal ID: {appeal.id}",
            recipient=trader.user
        )
        appeal.sms_sent = True
        
        if trader.user.email:
            NotificationService.send_email(
                to_email=trader.user.email,
                subject=f"DMS Appeal Submitted - #{appeal.id}",
                plain_message=f"""
Dear {trader.user.full_name},

{message}

Appeal ID: {appeal.id}
Type: {appeal.get_appeal_type_display()}
Status: {appeal.status}
Affected Days: {', '.join(appeal.affected_days) if appeal.affected_days else 'N/A'}

We will review your appeal and notify you.

Thank you,
DMS Team
"""
            )
            appeal.email_sent = True
        
        try:
            from apps.management.models import NotificationLog
            NotificationLog.objects.create(
                recipient_type='trader',
                recipient_id=trader.id,
                recipient_phone=trader.user.phone_number,
                recipient_email=trader.user.email,
                channel='in_app',
                subject='Appeal Submitted',
                message=f'Your appeal has been submitted. ID: {appeal.id}',
                status='sent',
                sent_at=timezone.now()
            )
        except Exception as e:
            print(f"[APPEAL] Notification log error: {e}")
        
        appeal.save(update_fields=['sms_sent', 'email_sent'])
        
        return appeal, message
    
    @staticmethod
    def try_auto_resolve(appeal):
        """
        Try to resolve appeal automatically based on rules.
        
        UPDATED FOR FIXED LEVY:
        - No declaration or DailyPaymentRecord
        - Uses Excuse model
        - Uses estimated sales for category
        - Checks payment history
        """
        trader = appeal.trader
        today = timezone.now().date()
        
        # ============================================
        # 1. EXCUSE REQUEST AUTO-RESOLVE
        # ============================================
        if appeal.appeal_type == 'excuse_request':
            affected_dates = appeal.get_affected_days_list()
            
            if not affected_dates:
                return {'resolved': False, 'reason': 'No affected days specified'}
            
            # Rule 1: First time excuser
            total_excuses = Excuse.objects.filter(
                trader=trader,
                status__in=['approved', 'auto_approved']
            ).count()
            
            if total_excuses == 0:
                excuses = AppealService._create_excuses(appeal, affected_dates, "First time excuser")
                appeal.excuse = excuses[0] if excuses else None
                appeal.override_applied = True
                appeal.override_type = 'excuse'
                appeal.override_details = {
                    'excuse_ids': [e.id for e in excuses],
                    'affected_days': [str(d) for d in affected_dates],
                    'reason': 'First time excuser'
                }
                appeal.save()
                return {
                    'resolved': True,
                    'reason': 'First time excuser - Auto-approved',
                    'confidence': 0.95
                }
            
            # Rule 2: Good history (few excuses in 30 days)
            recent_excuses = Excuse.objects.filter(
                trader=trader,
                status__in=['approved', 'auto_approved'],
                excuse_date__gte=today - timedelta(days=30)
            ).count()
            
            if recent_excuses < 3 and len(appeal.written_reason) > 30:
                excuses = AppealService._create_excuses(appeal, affected_dates, "Good history and valid reason")
                appeal.excuse = excuses[0] if excuses else None
                appeal.override_applied = True
                appeal.override_type = 'excuse'
                appeal.override_details = {
                    'excuse_ids': [e.id for e in excuses],
                    'affected_days': [str(d) for d in affected_dates],
                    'reason': 'Good history'
                }
                appeal.save()
                return {
                    'resolved': True,
                    'reason': 'Good history - Auto-approved',
                    'confidence': 0.8
                }
            
            # Rule 3: Weekend or holiday
            is_weekend = any(d.weekday() in [5, 6] for d in affected_dates)
            if is_weekend:
                excuses = AppealService._create_excuses(appeal, affected_dates, "Weekend")
                appeal.excuse = excuses[0] if excuses else None
                appeal.override_applied = True
                appeal.override_type = 'excuse'
                appeal.override_details = {
                    'excuse_ids': [e.id for e in excuses],
                    'affected_days': [str(d) for d in affected_dates],
                    'reason': 'Weekend'
                }
                appeal.save()
                return {
                    'resolved': True,
                    'reason': 'Weekend - Auto-approved',
                    'confidence': 0.9
                }
            
            # Rule 4: Emergency types with evidence
            emergency_types = ['family_emergency', 'sickness']
            if (appeal.appeal_type in emergency_types and 
                appeal.evidence and 
                len(appeal.written_reason) > 50):
                excuses = AppealService._create_excuses(appeal, affected_dates, "Emergency with evidence")
                appeal.excuse = excuses[0] if excuses else None
                appeal.override_applied = True
                appeal.override_type = 'excuse'
                appeal.override_details = {
                    'excuse_ids': [e.id for e in excuses],
                    'affected_days': [str(d) for d in affected_dates],
                    'reason': 'Emergency'
                }
                appeal.save()
                return {
                    'resolved': True,
                    'reason': 'Emergency - Auto-approved',
                    'confidence': 0.85
                }
            
            return {'resolved': False, 'reason': 'Manual review required'}
        
        # ============================================
        # 2. WRONG CATEGORY AUTO-RESOLVE
        # ============================================
        elif appeal.appeal_type == 'wrong_category':
            estimated_sales = float(trader.estimated_sales) if trader.estimated_sales else 0
            
            from apps.core.services import AuthService
            correct_category = AuthService.calculate_category(
                sales_amount=estimated_sales,
                location=trader.location,
                business_type=trader.business_type,
                physical_setup=trader.physical_setup
            )
            
            if correct_category and correct_category != trader.category:
                old_category = trader.category
                trader.category = correct_category
                trader.fixed_daily_levy = AuthService.FIXED_LEVY_MAP.get(correct_category, 500)
                trader.fixed_monthly_levy = trader.fixed_daily_levy * 30
                trader.save()
                
                appeal.resolution = (
                    f"Category automatically changed from {old_category} to {correct_category} "
                    f"based on estimated sales of {estimated_sales:,.0f} TZS."
                )
                appeal.auto_resolve_reason = "Category mismatch resolved by system"
                appeal.override_applied = True
                appeal.override_type = 'category_change'
                appeal.override_details = {
                    'old_category': old_category,
                    'new_category': correct_category,
                    'estimated_sales': estimated_sales
                }
                appeal.save()
                
                return {
                    'resolved': True,
                    'reason': f'Category changed from {old_category} to {correct_category}',
                    'confidence': 0.9
                }
            
            return {'resolved': False, 'reason': 'Category is correct'}
        
        # ============================================
        # 3. PAYMENT NOT RECORDED AUTO-RESOLVE
        # ============================================
        elif appeal.appeal_type == 'payment_not_recorded':
            from apps.trading.services import LevypesaService
            levypesa = LevypesaService()
            result = levypesa.get_merchant_transactions()
            
            if result.get('success'):
                for transaction in result.get('transactions', []):
                    if (transaction.get('customer_phone') == trader.user.phone_number and
                        transaction.get('status') == 'completed'):
                        
                        existing = Payment.objects.filter(
                            trader=trader,
                            transaction_id=transaction.get('transaction_id')
                        ).first()
                        
                        if not existing:
                            payment = Payment.objects.create(
                                trader=trader,
                                amount=transaction.get('amount'),
                                payment_for_date=timezone.now().date(),
                                reference=transaction.get('reference'),
                                transaction_id=transaction.get('transaction_id'),
                                status='completed',
                                payment_method='levypesa'
                            )
                            payment.complete()
                            
                            appeal.resolution = (
                                f"Payment of {payment.amount:,.0f} TZS found and recorded."
                            )
                            appeal.auto_resolve_reason = "Missing payment found and recorded"
                            appeal.override_applied = True
                            appeal.override_type = 'payment_recorded'
                            appeal.override_details = {
                                'payment_id': payment.id,
                                'amount': float(payment.amount),
                                'transaction_id': payment.transaction_id
                            }
                            appeal.save()
                            
                            return {
                                'resolved': True,
                                'reason': 'Missing payment found and recorded',
                                'confidence': 0.95
                            }
            
            return {'resolved': False, 'reason': 'Payment not found'}
        
        # ============================================
        # 4. DUPLICATE PAYMENT AUTO-RESOLVE
        # ============================================
        elif appeal.appeal_type == 'duplicate_payment':
            payments = Payment.objects.filter(trader=trader).order_by('-payment_for_date')
            
            if payments.count() > 1:
                recent = payments.first()
                duplicates = payments.filter(
                    amount=recent.amount,
                    payment_for_date=recent.payment_for_date
                ).exclude(id=recent.id)
                
                for dup in duplicates:
                    dup.status = 'failed'
                    dup.metadata = {'duplicate': True, 'original_id': recent.id}
                    dup.save()
                
                if duplicates.exists():
                    appeal.resolution = (
                        f"Duplicate payment identified. Original payment ID: {recent.id}."
                    )
                    appeal.auto_resolve_reason = "Duplicate payment resolved"
                    appeal.override_applied = True
                    appeal.override_type = 'duplicate_resolved'
                    appeal.override_details = {
                        'original_payment_id': recent.id,
                        'duplicate_ids': [d.id for d in duplicates]
                    }
                    appeal.save()
                    
                    return {
                        'resolved': True,
                        'reason': 'Duplicate payment resolved',
                        'confidence': 0.9
                    }
            
            return {'resolved': False, 'reason': 'No duplicate found'}
        
        else:
            return {'resolved': False, 'reason': f'Manual review required for {appeal.appeal_type}'}
    
    @staticmethod
    def _create_excuses(appeal, affected_dates, reason):
        """Helper method to create excuses for affected dates"""
        excuses = []
        
        for date in affected_dates:
            existing = Excuse.objects.filter(
                trader=appeal.trader,
                excuse_date=date
            ).first()
            
            if existing:
                excuses.append(existing)
                continue
            
            excuse = Excuse.objects.create(
                trader=appeal.trader,
                excuse_date=date,
                excuse_type=appeal.appeal_type,
                reason=appeal.written_reason[:200],
                status='auto_approved',
                auto_approved=True,
                auto_approval_reason=reason,
                reviewed_at=timezone.now(),
                appeal=appeal
            )
            
            appeal.trader.total_days_excused += 1
            appeal.trader.current_month_days_excused += 1
            appeal.trader.save()
            
            Payment.objects.filter(
                trader=appeal.trader,
                payment_for_date=date,
                status__in=['pending', 'failed']
            ).delete()
            
            excuses.append(excuse)
        
        try:
            from apps.management.models import EnforcementList
            EnforcementList.objects.filter(
                traders__in=[appeal.trader],
                status='active'
            ).delete()
        except Exception as e:
            print(f"[APPEAL] Error removing from enforcement list: {e}")
        
        return excuses
    
    @staticmethod
    def resolve_appeal(appeal_id, authority_id, resolution, status):
        """
        Resolve an appeal (Authority/Supervisor only).
        
        UPDATED:
        - ❌ REMOVED: admin_notes parameter
        - Creates Excuse when approved
        - Updates trader statistics
        - Removes from enforcement list
        - No declaration or DailyPaymentRecord
        """
        appeal = Appeal.objects.get(id=appeal_id)
        authority = AuthorityProfile.objects.get(id=authority_id)
        
        # ============================================
        # VALIDATION
        # ============================================
        
        if appeal.status not in ['pending', 'under_review']:
            return None, f"Appeal is already {appeal.status}"
        
        if status not in ['approved', 'rejected']:
            return None, f"Invalid status: {status}"
        
        # ============================================
        # RESOLVE APPEAL
        # ============================================
        
        if status == 'approved':
            appeal.approve(resolved_by=authority, resolution=resolution)
            
            # ============================================
            # APPLY OVERRIDE FOR EXCUSE REQUESTS
            # ============================================
            if appeal.appeal_type == 'excuse_request':
                affected_dates = appeal.get_affected_days_list()
                
                if affected_dates:
                    # Create excuses for all affected days
                    excuses = AppealService._create_excuses(
                        appeal, 
                        affected_dates, 
                        f"Approved by {authority.full_name}"
                    )
                    
                    # Update appeal with excuse reference
                    appeal.excuse = excuses[0] if excuses else None
                    appeal.override_applied = True
                    appeal.override_type = 'excuse'
                    appeal.override_details = {
                        'excuse_ids': [e.id for e in excuses],
                        'affected_days': [str(d) for d in affected_dates],
                        'approved_by': authority.full_name,
                        'approved_at': timezone.now().isoformat()
                    }
                    appeal.save()
            
            # ============================================
            # HANDLE CATEGORY CHANGE
            # ============================================
            elif appeal.appeal_type == 'wrong_category':
                # Category can be updated via override_details
                # Staff can specify new category in the resolution
                # Or it can be detected from resolution text
                import re
                # Look for category pattern in resolution
                match = re.search(r'category\s*[:=]\s*([ABC])', resolution, re.IGNORECASE)
                if match:
                    new_category = match.group(1).upper()
                    if new_category in ['A', 'B', 'C']:
                        trader = appeal.trader
                        old_category = trader.category
                        trader.category = new_category
                        from apps.core.services import AuthService
                        trader.fixed_daily_levy = AuthService.FIXED_LEVY_MAP.get(new_category, 500)
                        trader.fixed_monthly_levy = trader.fixed_daily_levy * 30
                        trader.save()
                        
                        appeal.override_applied = True
                        appeal.override_type = 'category_change'
                        appeal.override_details = {
                            'old_category': old_category,
                            'new_category': new_category
                        }
                        appeal.save()
            
            message = f"Appeal #{appeal.id} has been APPROVED."
            
        else:  # rejected
            appeal.reject(resolved_by=authority, resolution=resolution)
            message = f"Appeal #{appeal.id} has been REJECTED."
        
        # ❌ REMOVED: admin_notes handling
        # No admin_notes field exists anymore
        
        # ============================================
        # AUDIT LOG
        # ============================================
        appeal.add_audit_log(
            action='resolved',
            user=authority.user,
            details={
                'status': status,
                'resolution': resolution[:200]
            }
        )
        
        # ============================================
        # SEND NOTIFICATIONS
        # ============================================
        
        full_message = f"{message} Resolution: {resolution[:100]}"
        
        # SMS
        NotificationService.send_sms(
            appeal.trader.user.phone_number,
            f"DMS: {full_message}",
            recipient=appeal.trader.user
        )
        
        # Email
        if appeal.trader.user.email:
            NotificationService.send_email(
                to_email=appeal.trader.user.email,
                subject=f"DMS Appeal Resolved - #{appeal.id}",
                plain_message=f"""
Dear {appeal.trader.user.full_name},

Your appeal has been resolved.

Appeal ID: {appeal.id}
Status: {status.upper()}
Resolution: {resolution}

Thank you for your patience.

DMS Team
"""
            )
        
        # In-App notification
        try:
            from apps.management.models import NotificationLog
            NotificationLog.objects.create(
                recipient_type='trader',
                recipient_id=appeal.trader.id,
                recipient_phone=appeal.trader.user.phone_number,
                recipient_email=appeal.trader.user.email,
                channel='in_app',
                subject='Appeal Resolved',
                message=f'Your appeal #{appeal.id} has been {status}.',
                status='sent',
                sent_at=timezone.now()
            )
        except Exception as e:
            print(f"[APPEAL] Notification log error: {e}")
        
        return appeal, message
    
    @staticmethod
    def escalate_appeal(appeal_id, authority_id, reason):
        """
        Escalate an appeal to supervisor.
        
        NEW: Proper escalation flow with:
        - Reason for escalation
        - Supervisor identification
        - Notification to supervisor
        - Max 2 levels (Staff → Supervisor)
        
        Args:
            appeal_id: ID of the appeal
            authority_id: ID of the authority escalating
            reason: Reason for escalation
        
        Returns:
            (appeal, message)
        """
        appeal = Appeal.objects.get(id=appeal_id)
        authority = AuthorityProfile.objects.get(id=authority_id)
        
        # ============================================
        # VALIDATION
        # ============================================
        
        # Check max escalation level (2 levels max)
        if appeal.escalation_level >= 2:
            return None, "Appeal already at maximum escalation level"
        
        # Check if already escalated
        if appeal.escalation_level >= 1:
            return None, "Appeal already escalated to supervisor"
        
        # Check if staff has supervisor
        supervisor = authority.get_supervisor() or authority.get_zone_supervisor()
        if not supervisor:
            return None, "No supervisor assigned. Please contact administrator."
        
        # Validate reason
        if not reason or len(reason.strip()) < 10:
            return None, "Please provide a reason for escalation (minimum 10 characters)"
        
        # ============================================
        # ESCALATE APPEAL
        # ============================================
        
        # Use the model's escalate method
        appeal.escalate(
            escalated_by=authority,
            reason=reason.strip()
        )
        
        # ============================================
        # AUDIT LOG
        # ============================================
        appeal.add_audit_log(
            action='escalated',
            user=authority.user,
            details={
                'level': appeal.escalation_level,
                'reason': reason,
                'supervisor': supervisor.full_name,
                'supervisor_id': supervisor.id
            }
        )
        
        # ============================================
        # NOTIFY SUPERVISOR
        # ============================================
        
        # SMS to supervisor
        NotificationService.send_sms(
            supervisor.phone_number,
            f"DMS: Appeal #{appeal.id} escalated by {authority.full_name}. Reason: {reason[:100]}",
            recipient=supervisor.user
        )
        
        # Email to supervisor
        if supervisor.email:
            NotificationService.send_email(
                to_email=supervisor.email,
                subject=f"DMS: Appeal #{appeal.id} Escalated - Action Required",
                plain_message=f"""
Dear {supervisor.full_name},

Appeal #{appeal.id} has been escalated to you for review.

─────────────────────────────────
APPEAL DETAILS:
─────────────────────────────────
Appeal ID: {appeal.id}
Type: {appeal.get_appeal_type_display()}
Trader: {appeal.trader.user.full_name}
Trader ID: {appeal.trader.trader_id_code}
Zone: {appeal.trader.assigned_zone}

─────────────────────────────────
REASON FOR ESCALATION:
─────────────────────────────────
{reason}

─────────────────────────────────
ACTION REQUIRED:
─────────────────────────────────
Please login to the DMS system to review and resolve this appeal.

DMS Team
"""
            )
        
        # In-App notification for supervisor
        try:
            from apps.management.models import NotificationLog
            NotificationLog.objects.create(
                recipient_type='authority',
                recipient_id=supervisor.id,
                recipient_phone=supervisor.phone_number,
                recipient_email=supervisor.email,
                channel='in_app',
                subject=f"Appeal #{appeal.id} Escalated",
                message=f"Appeal #{appeal.id} has been escalated to you by {authority.full_name}.",
                status='sent',
                sent_at=timezone.now()
            )
        except Exception as e:
            print(f"[APPEAL] Notification log error: {e}")
        
        return appeal, f"Appeal escalated to {supervisor.full_name}"
    
    @staticmethod
    def get_appeals_by_trader(trader_id, status=None):
        """Get all appeals for a trader"""
        appeals = Appeal.objects.filter(trader_id=trader_id)
        if status:
            appeals = appeals.filter(status=status)
        return appeals.order_by('-submitted_date')
    
    @staticmethod
    def get_appeal_detail(trader_id, appeal_id):
        """Get appeal details"""
        return Appeal.objects.get(id=appeal_id, trader_id=trader_id)
    
    @staticmethod
    def get_pending_appeals(zone=None):
        """Get pending appeals for authority"""
        appeals = Appeal.objects.filter(status__in=['pending', 'under_review'])
        if zone:
            appeals = appeals.filter(trader__assigned_zone=zone)
        return appeals.order_by('-priority', 'submitted_date')
    
    @staticmethod
    def get_supervisor_appeals(supervisor_id):
        """
        Get appeals that need supervisor review.
        
        Returns appeals where:
        - escalation_level >= 1 (already escalated)
        - status is 'under_review'
        """
        supervisor = AuthorityProfile.objects.get(id=supervisor_id)
        
        # Get zones supervised by this supervisor
        supervised_zones = Zone.objects.filter(supervisor=supervisor).values_list('name', flat=True)
        
        # Get appeals from those zones that are escalated
        appeals = Appeal.objects.filter(
            escalation_level__gte=1,
            status='under_review',
            trader__assigned_zone__in=supervised_zones
        ).order_by('-priority', 'submitted_date')
        
        return appeals
    
    @staticmethod
    def get_appeal_statistics(zone=None):
        """
        Get appeal statistics for dashboard.
        
        UPDATED: Includes escalation statistics.
        """
        base_qs = Appeal.objects.all()
        
        if zone:
            base_qs = base_qs.filter(trader__assigned_zone=zone)
        
        stats = {
            'total': base_qs.count(),
            'pending': base_qs.filter(status='pending').count(),
            'under_review': base_qs.filter(status='under_review').count(),
            'approved': base_qs.filter(status='approved').count(),
            'rejected': base_qs.filter(status='rejected').count(),
            'resolved': base_qs.filter(status__in=['approved', 'rejected', 'resolved']).count(),
            'auto_resolved': base_qs.filter(auto_resolved=True).count(),
            'escalated': base_qs.filter(escalation_level__gte=1).count(),  # ✅ NEW
            'escalated_level_1': base_qs.filter(escalation_level=1).count(),  # ✅ NEW
            'excuse_requests': base_qs.filter(appeal_type='excuse_request').count(),
            'excuse_approved': base_qs.filter(
                appeal_type='excuse_request', 
                status__in=['approved', 'auto_resolved']
            ).count(),
            'by_type': {}
        }
        
        # Group by type
        for appeal_type, label in Appeal.APPEAL_TYPES:
            stats['by_type'][appeal_type] = {
                'label': label,
                'count': base_qs.filter(appeal_type=appeal_type).count()
            }
        
        # Average resolution time
        resolved_appeals = base_qs.filter(
            resolved_date__isnull=False,
            resolution_time_minutes__isnull=False
        )
        if resolved_appeals.exists():
            avg_time = resolved_appeals.aggregate(
                avg=Avg('resolution_time_minutes')
            )['avg']
            stats['avg_resolution_time_minutes'] = round(avg_time, 1) if avg_time else 0
        else:
            stats['avg_resolution_time_minutes'] = 0
        
        return stats


# ============================================
# EXCUSE RULE SERVICE
# ============================================

class ExcuseRuleService:
    """Service for managing excuse rules"""
    
    @staticmethod
    def get_active_rules():
        """Get all active excuse rules"""
        return ExcuseRule.objects.filter(is_active=True).order_by('-priority')
    
    @staticmethod
    def get_rule_by_type(rule_type):
        """Get a rule by its type"""
        try:
            return ExcuseRule.objects.get(rule_type=rule_type, is_active=True)
        except ExcuseRule.DoesNotExist:
            return None
    
    @staticmethod
    def create_rule(rule_type, description, conditions=None, auto_approve=True, priority=0, created_by=None):
        """Create a new excuse rule"""
        rule = ExcuseRule.objects.create(
            rule_type=rule_type,
            description=description,
            conditions=conditions or {},
            auto_approve=auto_approve,
            priority=priority,
            is_active=True,
            created_by=created_by
        )
        return rule
    
    @staticmethod
    def update_rule(rule_id, data):
        """Update an existing excuse rule"""
        try:
            rule = ExcuseRule.objects.get(id=rule_id)
        except ExcuseRule.DoesNotExist:
            return None
        
        updatable_fields = ['description', 'conditions', 'auto_approve', 'priority', 'is_active']
        for field in updatable_fields:
            if field in data:
                setattr(rule, field, data[field])
        
        rule.save()
        return rule
    
    @staticmethod
    def check_rules_for_appeal(appeal):
        """
        Check all rules for an appeal and return the first matching rule.
        Returns (rule, confidence) or (None, 0)
        """
        rules = ExcuseRuleService.get_active_rules()
        trader = appeal.trader
        today = timezone.now().date()
        
        for rule in rules:
            applies = False
            confidence = 0.0
            
            if rule.rule_type == 'first_time':
                total_excuses = Excuse.objects.filter(
                    trader=trader,
                    status__in=['approved', 'auto_approved']
                ).count()
                applies = total_excuses == 0
                confidence = 0.95 if applies else 0.0
            
            elif rule.rule_type == 'good_history':
                recent_excuses = Excuse.objects.filter(
                    trader=trader,
                    status__in=['approved', 'auto_approved'],
                    excuse_date__gte=today - timedelta(days=30)
                ).count()
                max_excuses = rule.conditions.get('max_excuses_30_days', 3)
                applies = recent_excuses < max_excuses
                confidence = 0.8 if applies else 0.0
            
            elif rule.rule_type == 'valid_reason':
                min_length = rule.conditions.get('min_reason_length', 20)
                applies = len(appeal.written_reason) >= min_length
                confidence = 0.6 if applies else 0.0
            
            elif rule.rule_type == 'weekend_holiday':
                affected_dates = appeal.get_affected_days_list()
                is_weekend = any(d.weekday() in [5, 6] for d in affected_dates)
                holidays = rule.conditions.get('holidays', [])
                is_holiday = any(str(d) in holidays for d in affected_dates)
                applies = is_weekend or is_holiday
                confidence = 0.9 if applies else 0.0
            
            elif rule.rule_type == 'emergency':
                emergency_types = rule.conditions.get('emergency_types', ['family_emergency', 'sickness'])
                applies = appeal.appeal_type in emergency_types
                confidence = 0.7 if applies else 0.0
            
            if applies:
                return rule, confidence
        
        return None, 0


# ============================================
# NEWS SERVICE
# ============================================

class NewsService:
    """Service for managing news"""
    
    @staticmethod
    def _get_full_image_url(image_field):
        """Get full URL for image"""
        if not image_field:
            return None
        try:
            if hasattr(image_field, 'url'):
                if image_field.url.startswith('http://') or image_field.url.startswith('https://'):
                    return image_field.url
                base_url = getattr(settings, 'BASE_URL', '')
                if base_url:
                    return f"{base_url}{image_field.url}"
                return image_field.url
            return None
        except Exception as e:
            print(f"[NewsService] Error getting image URL: {e}")
            return None
    
    @staticmethod
    def get_published_news(trader_id=None):
        """
        Get published news with read status for trader
        FIXED: Returns list of dictionaries with image URL
        """
        try:
            now = timezone.now()
            
            news = News.objects.filter(
                is_published=True,
                published_at__lte=now
            )
            
            news = news.filter(
                Q(expiry_date__isnull=True) | Q(expiry_date__gt=now)
            ).select_related('category', 'author__user').order_by('-priority', '-published_at')
            
            read_news_ids = []
            if trader_id:
                read_news_ids = NewsReadStatus.objects.filter(
                    trader_id=trader_id
                ).values_list('news_id', flat=True)
            
            result = []
            for item in news:
                result.append({
                    'id': item.id,
                    'title': item.title,
                    'summary': item.summary,
                    'content': item.content,
                    'category': item.category.name if item.category else None,
                    'category_id': item.category.id if item.category else None,
                    'priority': item.priority,
                    'image_url': NewsService._get_full_image_url(item.image),
                    'published_at': item.published_at.isoformat() if item.published_at else None,
                    'view_count': item.view_count,
                    'is_read': item.id in read_news_ids,
                    'author': item.author.user.full_name if item.author and item.author.user else None,
                    'created_at': item.created_at.isoformat(),
                })
            
            return result
            
        except Exception as e:
            print(f"[NewsService] Error getting published news: {e}")
            return []
    
    @staticmethod
    def get_news_detail(news_id, trader_id=None):
        """
        Get news details and mark as read if trader provided
        FIXED: Returns dictionary with image URL
        """
        try:
            news = News.objects.select_related('category', 'author__user').get(
                id=news_id, 
                is_published=True
            )
            
            news.view_count += 1
            news.save()
            
            is_read = False
            if trader_id:
                NewsReadStatus.objects.get_or_create(
                    news=news,
                    trader_id=trader_id
                )
                is_read = True
            
            return {
                'id': news.id,
                'title': news.title,
                'summary': news.summary,
                'content': news.content,
                'category': news.category.name if news.category else None,
                'category_id': news.category.id if news.category else None,
                'priority': news.priority,
                'image_url': NewsService._get_full_image_url(news.image),
                'published_at': news.published_at.isoformat() if news.published_at else None,
                'view_count': news.view_count,
                'is_read': is_read,
                'author': news.author.user.full_name if news.author and news.author.user else None,
                'created_at': news.created_at.isoformat(),
                'updated_at': news.updated_at.isoformat(),
            }
            
        except News.DoesNotExist:
            return None
        except Exception as e:
            print(f"[NewsService] Error getting news detail: {e}")
            return None
    
    @staticmethod
    def get_unread_count(trader_id):
        """
        Get unread news count for trader
        """
        if not trader_id:
            return 0
        
        try:
            now = timezone.now()
            
            all_news_ids = News.objects.filter(
                is_published=True,
                published_at__lte=now
            ).values_list('id', flat=True)
            
            read_news_ids = NewsReadStatus.objects.filter(
                trader_id=trader_id,
                news_id__in=all_news_ids
            ).values_list('news_id', flat=True)
            
            unread_count = len(all_news_ids) - len(read_news_ids)
            return unread_count
            
        except Exception as e:
            print(f"[NewsService] Error getting unread count: {e}")
            return 0
    
    @staticmethod
    def mark_as_read(news_id, trader_id):
        """
        Mark a news item as read
        """
        if not trader_id:
            return False
        
        try:
            news = News.objects.get(id=news_id, is_published=True)
            NewsReadStatus.objects.get_or_create(
                news=news,
                trader_id=trader_id
            )
            return True
        except News.DoesNotExist:
            return False
        except Exception as e:
            print(f"[NewsService] Error marking as read: {e}")
            return False
    
    @staticmethod
    def create_news(data, authority_id):
        """Create new news (Authority only)"""
        try:
            authority = AuthorityProfile.objects.get(id=authority_id)
            
            category = data.get('category_id')
            if category:
                category_obj = NewsCategory.objects.get(id=category)
            else:
                category_obj = None
            
            news = News.objects.create(
                title=data['title'],
                summary=data.get('summary', data['content'][:200]),
                content=data['content'],
                category=category_obj,
                image=data.get('image'),
                author=authority,
                priority=data.get('priority', 'normal'),
                is_published=data.get('is_published', False),
                send_notification=data.get('send_notification', False),
                schedule_publish=data.get('schedule_publish', False),
                scheduled_publish_at=data.get('scheduled_publish_at'),
                expiry_date=data.get('expiry_date')
            )
            
            if news.schedule_publish and news.scheduled_publish_at:
                pass
            elif news.is_published and not news.published_at:
                news.published_at = timezone.now()
                news.save()
                
                if news.send_notification:
                    NewsService.send_news_notifications(news)
            
            return news
            
        except Exception as e:
            print(f"[NewsService] Error creating news: {e}")
            raise
    
    @staticmethod
    def update_news(news_id, data, authority_id):
        """Update existing news"""
        try:
            news = News.objects.get(id=news_id)
            
            updatable_fields = ['title', 'summary', 'content', 'category_id', 'image',
                               'priority', 'is_published', 'send_notification',
                               'schedule_publish', 'scheduled_publish_at', 'expiry_date']
            
            for field in updatable_fields:
                if field in data:
                    setattr(news, field, data[field])
            
            if news.is_published and not news.published_at:
                news.published_at = timezone.now()
                news.save()
                
                if news.send_notification and not news.notification_sent:
                    NewsService.send_news_notifications(news)
            else:
                news.save()
            
            return news
            
        except News.DoesNotExist:
            return None
        except Exception as e:
            print(f"[NewsService] Error updating news: {e}")
            raise
    
    @staticmethod
    def publish_news(news_id):
        """Publish news immediately"""
        try:
            news = News.objects.get(id=news_id)
            news.is_published = True
            news.published_at = timezone.now()
            news.save()
            
            if news.send_notification and not news.notification_sent:
                NewsService.send_news_notifications(news)
            
            return news
            
        except News.DoesNotExist:
            return None
        except Exception as e:
            print(f"[NewsService] Error publishing news: {e}")
            raise
    
    @staticmethod
    def send_news_notifications(news):
        """Send notifications for news to all traders"""
        if news.notification_sent:
            return
        
        try:
            from apps.management.models import NotificationLog
            
            traders = TraderProfile.objects.filter(status='active')
            
            sms_count = 0
            email_count = 0
            
            for trader in traders:
                if trader.receive_reminders and trader.user and trader.user.phone_number:
                    message = f"[DMS] {news.title}: {news.summary[:100]}"
                    NotificationService.send_sms(trader.user.phone_number, message, recipient=trader.user)
                    sms_count += 1
                
                if trader.receive_reminders and trader.user and trader.user.email:
                    subject = f"DMS Announcement: {news.title}"
                    body = f"""
Dear {trader.user.full_name},

{news.title}
{'-' * len(news.title)}

{news.summary}

{news.content}

Published: {news.published_at.strftime('%d %B %Y')}

View full announcement in the DMS app.

Best regards,
DMS Team
"""
                    NotificationService.send_email(trader.user.email, subject, body)
                    email_count += 1
                
                NotificationLog.objects.create(
                    recipient_type='trader',
                    recipient_id=trader.id,
                    recipient_phone=trader.user.phone_number if trader.user else None,
                    recipient_email=trader.user.email if trader.user else None,
                    channel='in_app',
                    subject=f"📰 {news.title}",
                    message=news.summary or news.content[:200],
                    status='sent',
                    sent_at=timezone.now(),
                    is_read=False,
                    notification_type='info',
                    action_url=f'/news/{news.id}'
                )
            
            news.notification_sent = True
            news.save()
            
            print(f"[NewsService] Notifications sent: {sms_count} SMS, {email_count} Email")
            
        except Exception as e:
            print(f"[NewsService] Error sending news notifications: {e}")


# ============================================
# AUTO RESOLVE RULE SERVICE
# ============================================

class AutoResolveRuleService:
    """Service for managing auto-resolve rules"""
    
    @staticmethod
    def get_active_rules():
        """Get all active auto-resolve rules"""
        return AutoResolveRule.objects.filter(is_active=True).order_by('-priority')
    
    @staticmethod
    def get_rule_by_type(rule_type):
        """Get a rule by its type"""
        try:
            return AutoResolveRule.objects.get(rule_type=rule_type, is_active=True)
        except AutoResolveRule.DoesNotExist:
            return None
    
    @staticmethod
    def create_rule(rule_type, description, conditions, action_taken, priority=0, created_by=None):
        """Create a new auto-resolve rule"""
        rule = AutoResolveRule.objects.create(
            rule_type=rule_type,
            description=description,
            conditions=conditions,
            action_taken=action_taken,
            priority=priority,
            is_active=True,
            created_by=created_by
        )
        return rule
    
    @staticmethod
    def update_rule(rule_id, data):
        """Update an existing auto-resolve rule"""
        try:
            rule = AutoResolveRule.objects.get(id=rule_id)
        except AutoResolveRule.DoesNotExist:
            return None
        
        updatable_fields = ['description', 'conditions', 'action_taken', 'priority', 'is_active']
        for field in updatable_fields:
            if field in data:
                setattr(rule, field, data[field])
        
        rule.save()
        return rule
    
    @staticmethod
    def delete_rule(rule_id):
        """Delete an auto-resolve rule"""
        try:
            rule = AutoResolveRule.objects.get(id=rule_id)
            rule.delete()
            return True
        except AutoResolveRule.DoesNotExist:
            return False


# ============================================
# NOTIFICATION TEMPLATE SERVICE
# ============================================

class NotificationTemplateService:
    """Service for managing notification templates"""
    
    @staticmethod
    def get_active_templates():
        """Get all active notification templates"""
        return NotificationTemplate.objects.filter(is_active=True)
    
    @staticmethod
    def get_template_by_type(template_type):
        """Get a template by its type"""
        try:
            return NotificationTemplate.objects.get(template_type=template_type, is_active=True)
        except NotificationTemplate.DoesNotExist:
            return None
    
    @staticmethod
    def create_template(name, template_type, sms_template, email_subject, email_template, is_active=True):
        """Create a new notification template"""
        template = NotificationTemplate.objects.create(
            name=name,
            template_type=template_type,
            sms_template=sms_template,
            email_subject=email_subject,
            email_template=email_template,
            is_active=is_active
        )
        return template
    
    @staticmethod
    def update_template(template_id, data):
        """Update an existing notification template"""
        try:
            template = NotificationTemplate.objects.get(id=template_id)
        except NotificationTemplate.DoesNotExist:
            return None
        
        updatable_fields = ['name', 'sms_template', 'email_subject', 'email_template', 'is_active']
        for field in updatable_fields:
            if field in data:
                setattr(template, field, data[field])
        
        template.save()
        return template
    
    @staticmethod
    def render_template(template, context):
        """Render a template with context data"""
        try:
            sms = template.sms_template.format(**context)
            email_subject = template.email_subject.format(**context)
            email_body = template.email_template.format(**context)
            return sms, email_subject, email_body
        except KeyError as e:
            print(f"[TemplateService] Missing context key: {e}")
            return template.sms_template, template.email_subject, template.email_template


# ============================================
# SUMMARY OF CHANGES
# ============================================
"""
CHANGES MADE:

1. ❌ REMOVED: admin_notes from resolve_appeal()
   - No longer accepts admin_notes parameter
   - No longer saves admin_notes to appeal
   - No longer includes admin_notes in audit log

2. ✅ UPDATED: resolve_appeal() method
   - Simplified to only use resolution and status
   - Category change detection from resolution text
   - Cleaner notification messages

3. ✅ REWRITTEN: escalate_appeal() method
   - Now accepts 'reason' parameter (required)
   - Proper validation (min 10 characters)
   - Checks max escalation level (2 levels max)
   - Checks if already escalated
   - Finds supervisor (direct or zone)
   - Sends SMS, Email, In-App notifications to supervisor
   - Full audit trail

4. ✅ ADDED: get_supervisor_appeals() method
   - Get appeals that need supervisor review
   - Filters by zone supervisor

5. ✅ UPDATED: get_appeal_statistics()
   - Added escalated and escalated_level_1 counts

6. ✅ IMPROVED: Category change detection
   - Now looks for 'category := A' pattern in resolution
   - No longer relies on admin_notes

7. ✅ CLEANED: Notification messages
   - Removed admin_notes from email templates
   - Cleaner, simpler messages
"""