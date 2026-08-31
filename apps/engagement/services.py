# apps/engagement/services.py - COMPLETE WITH BUSINESS SUPPORT

from datetime import datetime, timedelta
from django.utils import timezone
from django.db.models import Q, Count, Sum, Avg
from django.conf import settings

from apps.core.models import TraderProfile, AuthorityProfile, Zone, TraderBusiness
from apps.core.services import NotificationService
from apps.trading.models import Excuse, Payment

from .models import (
    Appeal, News, NewsReadStatus, ExcuseRule,
    AutoResolveRule, AppealResponse, NewsCategory, NotificationTemplate
)


# ============================================
# HELPER FUNCTIONS - BUSINESS SUPPORT
# ============================================

def get_business_compliance_status(business, date):
    """
    Check if a business is compliant (paid OR excused) on a specific date.
    
    Args:
        business: TraderBusiness instance
        date: date object
    
    Returns:
        dict: Compliance status
    """
    has_paid = Payment.objects.filter(
        business=business,
        payment_for_date=date,
        status='completed'
    ).exists()
    
    has_excuse = Excuse.objects.filter(
        business=business,
        excuse_date=date,
        status__in=['approved', 'auto_approved']
    ).exists()
    
    return {
        'is_compliant': has_paid or has_excuse,
        'has_paid': has_paid,
        'has_excuse': has_excuse
    }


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
# APPEAL SERVICE - UPDATED WITH BUSINESS SUPPORT
# ============================================

class AppealService:
    """Service for managing appeals - UPDATED WITH BUSINESS SUPPORT"""
    
    @staticmethod
    def submit_appeal(trader_id, appeal_type, written_reason, evidence=None, affected_days=None, business=None):
        """
        Submit a new appeal/excuse request.
        
        UPDATED:
        - Supports business parameter
        - Creates business-specific excuses
        - Checks per-business compliance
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
            
            # ============================================
            # NEW: Check per-business payment status
            # ============================================
            if business:
                for d in affected_dates:
                    has_paid = Payment.objects.filter(
                        business=business,
                        payment_for_date=d,
                        status='completed'
                    ).exists()
                    if has_paid:
                        return None, f"This business already paid for {d}. Cannot request excuse."
                
                existing_excuses = Excuse.objects.filter(
                    business=business,
                    excuse_date__in=affected_dates,
                    status__in=['approved', 'auto_approved']
                )
                if existing_excuses.exists():
                    dates = [e.excuse_date.isoformat() for e in existing_excuses]
                    return None, f"Already excused for: {', '.join(dates)}"
            else:
                # Fallback: check trader-level (backward compatible)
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
        
        # NEW: Store business info in metadata
        if business:
            appeal.metadata = {
                'business_id': business.id,
                'business_name': business.business_name,
                'business_category': business.category
            }
            appeal.save()
        
        appeal.take_snapshot()
        appeal.add_audit_log(
            action='submitted',
            user=trader.user,
            details={
                'appeal_type': appeal_type,
                'affected_days': affected_days_str,
                'reason_length': len(written_reason),
                'business_id': business.id if business else None,
                'business_name': business.business_name if business else None
            }
        )
        
        # ============================================
        # TRY AUTO-RESOLVE
        # ============================================
        
        # NEW: Pass business to auto-resolve
        auto_result = AppealService.try_auto_resolve(appeal, business=business)
        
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
        
        business_info = f" for {business.business_name}" if business else ""
        NotificationService.send_sms(
            trader.user.phone_number,
            f"DMS: {message} Appeal ID: {appeal.id}{business_info}",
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
Business: {business.business_name if business else 'All Businesses'}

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
    def try_auto_resolve(appeal, business=None):
        """
        Try to resolve appeal automatically based on rules.
        
        UPDATED WITH BUSINESS SUPPORT:
        - Checks per-business compliance
        - Creates business-specific excuses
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
            
            # ============================================
            # NEW: Check business-specific rules
            # ============================================
            if business:
                # Check if business is already compliant on these days
                for d in affected_dates:
                    compliance = get_business_compliance_status(business, d)
                    if compliance['is_compliant']:
                        return {'resolved': False, 'reason': f'Business already compliant on {d}'}
                
                # Check if business has any previous excuses
                total_excuses = Excuse.objects.filter(
                    business=business,
                    status__in=['approved', 'auto_approved']
                ).count()
            else:
                # Fallback: trader-level (backward compatible)
                total_excuses = Excuse.objects.filter(
                    trader=trader,
                    status__in=['approved', 'auto_approved']
                ).count()
            
            # Rule 1: First time excuser
            if total_excuses == 0:
                excuses = AppealService._create_excuses(appeal, affected_dates, "First time excuser", business)
                appeal.excuse = excuses[0] if excuses else None
                appeal.override_applied = True
                appeal.override_type = 'excuse'
                appeal.override_details = {
                    'excuse_ids': [e.id for e in excuses],
                    'affected_days': [str(d) for d in affected_dates],
                    'reason': 'First time excuser',
                    'business_id': business.id if business else None,
                    'business_name': business.business_name if business else None
                }
                appeal.save()
                return {
                    'resolved': True,
                    'reason': 'First time excuser - Auto-approved',
                    'confidence': 0.95
                }
            
            # Rule 2: Good history (few excuses in 30 days)
            if business:
                recent_excuses = Excuse.objects.filter(
                    business=business,
                    status__in=['approved', 'auto_approved'],
                    excuse_date__gte=today - timedelta(days=30)
                ).count()
            else:
                recent_excuses = Excuse.objects.filter(
                    trader=trader,
                    status__in=['approved', 'auto_approved'],
                    excuse_date__gte=today - timedelta(days=30)
                ).count()
            
            if recent_excuses < 3 and len(appeal.written_reason) > 30:
                excuses = AppealService._create_excuses(appeal, affected_dates, "Good history and valid reason", business)
                appeal.excuse = excuses[0] if excuses else None
                appeal.override_applied = True
                appeal.override_type = 'excuse'
                appeal.override_details = {
                    'excuse_ids': [e.id for e in excuses],
                    'affected_days': [str(d) for d in affected_dates],
                    'reason': 'Good history',
                    'business_id': business.id if business else None,
                    'business_name': business.business_name if business else None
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
                excuses = AppealService._create_excuses(appeal, affected_dates, "Weekend", business)
                appeal.excuse = excuses[0] if excuses else None
                appeal.override_applied = True
                appeal.override_type = 'excuse'
                appeal.override_details = {
                    'excuse_ids': [e.id for e in excuses],
                    'affected_days': [str(d) for d in affected_dates],
                    'reason': 'Weekend',
                    'business_id': business.id if business else None,
                    'business_name': business.business_name if business else None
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
                excuses = AppealService._create_excuses(appeal, affected_dates, "Emergency with evidence", business)
                appeal.excuse = excuses[0] if excuses else None
                appeal.override_applied = True
                appeal.override_type = 'excuse'
                appeal.override_details = {
                    'excuse_ids': [e.id for e in excuses],
                    'affected_days': [str(d) for d in affected_dates],
                    'reason': 'Emergency',
                    'business_id': business.id if business else None,
                    'business_name': business.business_name if business else None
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
                
                # Also update all businesses
                for b in trader.get_active_businesses():
                    b.category = correct_category
                    b.update_fixed_levy()
                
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
                        
                        # Check if business is specified
                        business_id = None
                        if business:
                            business_id = business.id
                        
                        existing = Payment.objects.filter(
                            trader=trader,
                            transaction_id=transaction.get('transaction_id')
                        ).first()
                        
                        if not existing:
                            payment = Payment.objects.create(
                                trader=trader,
                                business_id=business_id,
                                amount=transaction.get('amount'),
                                payment_for_date=timezone.now().date(),
                                reference=transaction.get('reference'),
                                transaction_id=transaction.get('transaction_id'),
                                status='completed',
                                payment_method='levypesa',
                                covered_businesses=[business_id] if business_id else [],
                                payment_scope='single' if business_id else 'all'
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
                                'transaction_id': payment.transaction_id,
                                'business_id': business_id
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
    def _create_excuses(appeal, affected_dates, reason, business=None):
        """
        Helper method to create excuses for affected dates.
        
        UPDATED: Supports business parameter.
        """
        excuses = []
        
        for date in affected_dates:
            # Check if excuse already exists
            existing = Excuse.objects.filter(
                trader=appeal.trader,
                business=business,
                excuse_date=date
            ).first()
            
            if existing:
                excuses.append(existing)
                continue
            
            excuse = Excuse.objects.create(
                trader=appeal.trader,
                business=business,  # NEW: Link to business
                excuse_date=date,
                excuse_type=appeal.appeal_type,
                reason=appeal.written_reason[:200],
                status='auto_approved',
                auto_approved=True,
                auto_approval_reason=reason,
                reviewed_at=timezone.now(),
                appeal=appeal
            )
            
            # Update business statistics if business is specified
            if business:
                business.total_days_excused += 1
                business.current_month_days_excused += 1
                business.save()
            else:
                # Fallback: update trader-level (backward compatible)
                appeal.trader.total_days_excused += 1
                appeal.trader.current_month_days_excused += 1
                appeal.trader.save()
            
            # Delete pending payments for this business on this date
            Payment.objects.filter(
                trader=appeal.trader,
                business=business,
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
    def resolve_appeal(appeal_id, authority_id, resolution, status, business=None):
        """
        Resolve an appeal (Authority/Supervisor only).
        
        UPDATED:
        - Supports business parameter
        - Creates business-specific excuses
        - Updates business statistics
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
                        f"Approved by {authority.full_name}",
                        business  # NEW: Pass business
                    )
                    
                    # Update appeal with excuse reference
                    appeal.excuse = excuses[0] if excuses else None
                    appeal.override_applied = True
                    appeal.override_type = 'excuse'
                    appeal.override_details = {
                        'excuse_ids': [e.id for e in excuses],
                        'affected_days': [str(d) for d in affected_dates],
                        'approved_by': authority.full_name,
                        'approved_at': timezone.now().isoformat(),
                        'business_id': business.id if business else None,
                        'business_name': business.business_name if business else None
                    }
                    appeal.save()
            
            # ============================================
            # HANDLE CATEGORY CHANGE
            # ============================================
            elif appeal.appeal_type == 'wrong_category':
                import re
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
                        
                        # Also update all businesses
                        for b in trader.get_active_businesses():
                            b.category = new_category
                            b.update_fixed_levy()
                        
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
        
        # ============================================
        # AUDIT LOG
        # ============================================
        appeal.add_audit_log(
            action='resolved',
            user=authority.user,
            details={
                'status': status,
                'resolution': resolution[:200],
                'business_id': business.id if business else None,
                'business_name': business.business_name if business else None
            }
        )
        
        # ============================================
        # SEND NOTIFICATIONS
        # ============================================
        
        business_info = f" for {business.business_name}" if business else ""
        full_message = f"{message} Resolution: {resolution[:100]}{business_info}"
        
        NotificationService.send_sms(
            appeal.trader.user.phone_number,
            f"DMS: {full_message}",
            recipient=appeal.trader.user
        )
        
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
Business: {business.business_name if business else 'All Businesses'}

Thank you for your patience.

DMS Team
"""
            )
        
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
        
        UPDATED: Includes business info in escalation.
        """
        appeal = Appeal.objects.get(id=appeal_id)
        authority = AuthorityProfile.objects.get(id=authority_id)
        
        # ============================================
        # VALIDATION
        # ============================================
        
        if appeal.escalation_level >= 2:
            return None, "Appeal already at maximum escalation level"
        
        if appeal.escalation_level >= 1:
            return None, "Appeal already escalated to supervisor"
        
        supervisor = authority.get_supervisor() or authority.get_zone_supervisor()
        if not supervisor:
            return None, "No supervisor assigned. Please contact administrator."
        
        if not reason or len(reason.strip()) < 10:
            return None, "Please provide a reason for escalation (minimum 10 characters)"
        
        # ============================================
        # ESCALATE APPEAL
        # ============================================
        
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
                'supervisor_id': supervisor.id,
                'business_id': appeal.metadata.get('business_id') if appeal.metadata else None,
                'business_name': appeal.metadata.get('business_name') if appeal.metadata else None
            }
        )
        
        # ============================================
        # NOTIFY SUPERVISOR
        # ============================================
        
        business_info = f"Business: {appeal.metadata.get('business_name', 'All')}" if appeal.metadata else "Business: All"
        
        NotificationService.send_sms(
            supervisor.phone_number,
            f"DMS: Appeal #{appeal.id} escalated by {authority.full_name}. {business_info}. Reason: {reason[:100]}",
            recipient=supervisor.user
        )
        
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
Business: {appeal.metadata.get('business_name', 'All') if appeal.metadata else 'All'}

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
        
        supervised_zones = Zone.objects.filter(supervisor=supervisor).values_list('name', flat=True)
        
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
        
        UPDATED: Includes business-related statistics.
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
            'escalated': base_qs.filter(escalation_level__gte=1).count(),
            'escalated_level_1': base_qs.filter(escalation_level=1).count(),
            'excuse_requests': base_qs.filter(appeal_type='excuse_request').count(),
            'excuse_approved': base_qs.filter(
                appeal_type='excuse_request', 
                status__in=['approved', 'auto_resolved']
            ).count(),
            # NEW: Business-specific stats
            'business_specific': base_qs.filter(
                metadata__has_key='business_id'
            ).count() if hasattr(base_qs, 'filter') else 0,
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
# EXCUSE RULE SERVICE - UNCHANGED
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
# NEWS SERVICE - UNCHANGED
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
# AUTO RESOLVE RULE SERVICE - UNCHANGED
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
# NOTIFICATION TEMPLATE SERVICE - UNCHANGED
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