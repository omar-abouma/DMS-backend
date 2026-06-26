# apps/engagement/services.py

import uuid
import qrcode
from io import BytesIO
from datetime import datetime, timedelta
from django.utils import timezone
from django.core.files.base import ContentFile
from django.db.models import Q, Count, Sum
from django.conf import settings

from apps.core.models import TraderProfile, AuthorityProfile
from apps.core.services import NotificationService
from .models import (
    Appeal, News, NewsReadStatus, LocationQR, QRScanLog,
    AutoResolveRule, AppealResponse, NewsCategory, NotificationTemplate
)


class AppealService:
    """Service for managing appeals"""
    
    @staticmethod
    def submit_appeal(trader_id, appeal_type, written_reason, evidence=None):
        """Submit a new appeal"""
        trader = TraderProfile.objects.get(id=trader_id)
        
        # Check for existing pending appeal of same type
        existing = Appeal.objects.filter(
            trader=trader,
            appeal_type=appeal_type,
            status__in=['pending', 'under_review']
        ).first()
        
        if existing:
            return None, "You already have a pending appeal of this type"
        
        appeal = Appeal.objects.create(
            trader=trader,
            appeal_type=appeal_type,
            written_reason=written_reason,
            evidence=evidence,
            status='pending'
        )
        
        # Try auto-resolution first
        auto_resolved = AppealService.try_auto_resolve(appeal)
        
        if auto_resolved:
            appeal.auto_resolved = True
            appeal.status = 'auto_resolved'
            appeal.save()
            message = "Your appeal has been automatically resolved by the system."
        else:
            message = "Your appeal has been submitted successfully. You will receive updates via SMS/Email."
        
        # Send confirmation notification
        NotificationService.send_sms(
            trader.user.phone_number,
            f"DMS: {message} Appeal ID: {appeal.id}",
            recipient=trader.user
        )
        
        if trader.user.email:
            NotificationService.send_email(
                to_email=trader.user.email,
                subject=f"DMS Appeal Submitted - #{appeal.id}",
                plain_message=f"Dear {trader.user.full_name},\n\n{message}\n\nAppeal ID: {appeal.id}\nType: {appeal.get_appeal_type_display()}\nStatus: {appeal.status}\n\nWe will review your appeal and notify you.\n\nThank you,\nDMS Support"
            )
        
        # In-app notification
        from apps.core.models import InAppNotification
        InAppNotification.objects.create(
            recipient_type='trader',
            recipient_id=trader.id,
            title='Appeal Submitted',
            message=f'Your appeal has been submitted successfully. ID: {appeal.id}',
            notification_type='info',
            action_url='/appeals'
        )
        
        return appeal, message
    
    @staticmethod
    def try_auto_resolve(appeal):
        """Try to resolve appeal automatically based on rules"""
        trader = appeal.trader
        
        if appeal.appeal_type == 'wrong_category':
            # Check if category should be changed based on sales
            declarations = trader.declarations.order_by('-declared_date')[:3]
            if declarations.exists():
                total_sales = sum(d.declared_sales for d in declarations)
                avg_sales = total_sales / declarations.count()
                
                from apps.trading.services import GoldenRuleService
                correct_category = None
                
                if avg_sales <= 150000:
                    correct_category = 'A'
                elif avg_sales <= 300000:
                    if trader.business_type == 'machiga' or trader.physical_setup == 'makeshift':
                        correct_category = 'A'
                    else:
                        correct_category = 'B'
                elif avg_sales <= 900000:
                    correct_category = 'B'
                else:
                    correct_category = 'C'
                
                if correct_category and correct_category != trader.category:
                    trader.category = correct_category
                    trader.save()
                    
                    appeal.resolution = f"Category automatically changed from {trader.category} to {correct_category} based on average sales of {avg_sales:,.0f} TZS."
                    appeal.auto_resolve_reason = "Category mismatch resolved by system"
                    return True
        
        elif appeal.appeal_type == 'payment_not_recorded':
            # Check if payment exists in Levypesa
            from apps.trading.services import LevypesaService
            levypesa = LevypesaService()
            result = levypesa.get_merchant_transactions()
            
            # Search for matching payment
            if result.get('success'):
                for transaction in result.get('transactions', []):
                    if (transaction.get('customer_phone') == trader.user.phone_number and
                        transaction.get('status') == 'completed'):
                        # Create payment record if not exists
                        from apps.trading.models import Payment
                        existing = Payment.objects.filter(
                            trader=trader,
                            transaction_id=transaction.get('transaction_id')
                        ).first()
                        
                        if not existing:
                            payment = Payment.objects.create(
                                trader=trader,
                                amount=transaction.get('amount'),
                                reference=transaction.get('reference'),
                                transaction_id=transaction.get('transaction_id'),
                                status='completed',
                                payment_method='levypesa'
                            )
                            
                            appeal.resolution = f"Payment of {payment.amount:,.0f} TZS found and recorded. Receipt number: {payment.receipt_number or 'generated'}."
                            appeal.auto_resolve_reason = "Missing payment found and recorded"
                            return True
        
        elif appeal.appeal_type == 'duplicate_payment':
            # Check for duplicate payments
            from apps.trading.models import Payment
            # This is a simplified check - in production, you'd need better matching
            payments = Payment.objects.filter(trader=trader).order_by('-payment_date')
            if payments.count() > 1:
                # Check for payments with same amount within short time
                recent = payments.first()
                duplicates = payments.filter(
                    amount=recent.amount,
                    payment_date__gte=recent.payment_date - timedelta(minutes=5)
                ).exclude(id=recent.id)
                
                for dup in duplicates:
                    dup.status = 'failed'
                    dup.metadata = {'duplicate': True, 'original_id': recent.id}
                    dup.save()
                
                if duplicates.exists():
                    appeal.resolution = f"Duplicate payment identified. Original payment ID: {recent.id}. Duplicate marked as failed."
                    appeal.auto_resolve_reason = "Duplicate payment resolved"
                    return True
        
        return False
    
    @staticmethod
    def get_appeals_by_trader(trader_id):
        """Get all appeals for a trader"""
        return Appeal.objects.filter(trader_id=trader_id).order_by('-submitted_date')
    
    @staticmethod
    def get_appeal_detail(trader_id, appeal_id):
        """Get appeal details"""
        return Appeal.objects.get(id=appeal_id, trader_id=trader_id)
    
    @staticmethod
    def resolve_appeal(appeal_id, authority_id, resolution, status, admin_notes=None):
        """Resolve an appeal (Authority only)"""
        appeal = Appeal.objects.get(id=appeal_id)
        authority = AuthorityProfile.objects.get(id=authority_id)
        
        appeal.resolution = resolution
        appeal.status = status
        appeal.resolved_by = authority
        appeal.resolved_date = timezone.now()
        if admin_notes:
            appeal.admin_notes = admin_notes
        appeal.save()
        
        # Notify trader
        message = f"Your appeal #{appeal.id} has been {status}. Resolution: {resolution[:100]}"
        NotificationService.send_sms(appeal.trader.user.phone_number, message, recipient=appeal.trader.user)
        
        if appeal.trader.user.email:
            NotificationService.send_email(
                to_email=appeal.trader.user.email,
                subject=f"DMS Appeal Resolved - #{appeal.id}",
                plain_message=f"Dear {appeal.trader.user.full_name},\n\nYour appeal has been resolved.\n\nAppeal ID: {appeal.id}\nStatus: {status.upper()}\nResolution: {resolution}\n\nThank you for your patience.\n\nDMS Support"
            )
        
        # In-app notification
        from apps.core.models import InAppNotification
        InAppNotification.objects.create(
            recipient_type='trader',
            recipient_id=appeal.trader.id,
            title='Appeal Resolved',
            message=f'Your appeal #{appeal.id} has been {status}.',
            notification_type='success',
            action_url='/appeals'
        )
        
        return appeal
    
    @staticmethod
    def escalate_appeal(appeal_id, authority_id):
        """Escalate appeal to higher level"""
        appeal = Appeal.objects.get(id=appeal_id)
        authority = AuthorityProfile.objects.get(id=authority_id)
        
        appeal.escalation_level += 1
        appeal.escalated_at = timezone.now()
        appeal.save()
        
        # Notify supervisor
        NotificationService.send_sms(
            authority.phone_number,
            f"Appeal #{appeal.id} has been escalated to level {appeal.escalation_level}. Please review.",
            recipient=authority.user
        )
        
        return appeal
    
    @staticmethod
    def get_appeal_statistics(authority_id=None):
        """Get appeal statistics for dashboard"""
        stats = {
            'total': Appeal.objects.count(),
            'pending': Appeal.objects.filter(status='pending').count(),
            'under_review': Appeal.objects.filter(status='under_review').count(),
            'resolved': Appeal.objects.filter(status__in=['approved', 'rejected', 'resolved', 'auto_resolved']).count(),
            'auto_resolved': Appeal.objects.filter(auto_resolved=True).count(),
            'by_type': {}
        }
        
        # Group by type
        for appeal_type, label in Appeal.APPEAL_TYPES:
            stats['by_type'][appeal_type] = {
                'label': label,
                'count': Appeal.objects.filter(appeal_type=appeal_type).count()
            }
        
        return stats


class NewsService:
    """Service for managing news"""
    
    @staticmethod
    def get_published_news(trader_id=None):
        """Get published news with read status for trader"""
        now = timezone.now()
        
        # Base query: published and not expired
        news = News.objects.filter(
            is_published=True,
            published_at__lte=now
        )
        
        # Exclude expired news
        news = news.filter(
            Q(expiry_date__isnull=True) | Q(expiry_date__gt=now)
        ).order_by('-priority', '-published_at')
        
        if trader_id:
            # Add read status for each news item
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
                    'priority': item.priority,
                    'image_url': item.image.url if item.image else None,
                    'published_at': item.published_at,
                    'view_count': item.view_count,
                    'is_read': item.id in read_news_ids
                })
            return result
        
        return news
    
    @staticmethod
    def get_news_detail(news_id, trader_id=None):
        """Get news details and mark as read if trader provided"""
        news = News.objects.get(id=news_id)
        
        # Increment view count
        news.view_count += 1
        news.save()
        
        # Mark as read for trader
        if trader_id:
            NewsReadStatus.objects.get_or_create(
                news=news,
                trader_id=trader_id
            )
        
        return {
            'id': news.id,
            'title': news.title,
            'summary': news.summary,
            'content': news.content,
            'category': news.category.name if news.category else None,
            'priority': news.priority,
            'image_url': news.image.url if news.image else None,
            'author': news.author.user.full_name if news.author else None,
            'published_at': news.published_at,
            'view_count': news.view_count,
            'send_notification': news.send_notification,
            'notification_sent': news.notification_sent
        }
    
    @staticmethod
    def get_unread_count(trader_id):
        """Get unread news count for trader"""
        now = timezone.now()
        
        published_news_ids = News.objects.filter(
            is_published=True,
            published_at__lte=now
        ).values_list('id', flat=True)
        
        read_news_ids = NewsReadStatus.objects.filter(
            trader_id=trader_id,
            news_id__in=published_news_ids
        ).values_list('news_id', flat=True)
        
        return len(published_news_ids) - len(read_news_ids)
    
    @staticmethod
    def mark_as_read(news_id, trader_id):
        """Mark a news item as read"""
        NewsReadStatus.objects.get_or_create(
            news_id=news_id,
            trader_id=trader_id
        )
        return True
    
    @staticmethod
    def create_news(data, authority_id):
        """Create new news (Authority only)"""
        authority = AuthorityProfile.objects.get(id=authority_id)
        
        news = News.objects.create(
            title=data['title'],
            summary=data.get('summary', ''),
            content=data['content'],
            category_id=data.get('category_id'),
            image=data.get('image'),
            author=authority,
            priority=data.get('priority', 'normal'),
            is_published=data.get('is_published', False),
            send_notification=data.get('send_notification', False),
            schedule_publish=data.get('schedule_publish', False),
            scheduled_publish_at=data.get('scheduled_publish_at'),
            expiry_date=data.get('expiry_date')
        )
        
        # Handle scheduled publishing
        if news.schedule_publish and news.scheduled_publish_at:
            # Will be handled by celery task
            pass
        elif news.is_published and not news.published_at:
            news.published_at = timezone.now()
            news.save()
            
            # Send notifications if required
            if news.send_notification:
                NewsService.send_news_notifications(news)
        
        return news
    
    @staticmethod
    def update_news(news_id, data, authority_id):
        """Update existing news"""
        news = News.objects.get(id=news_id)
        
        updatable_fields = ['title', 'summary', 'content', 'category_id', 'image',
                           'priority', 'is_published', 'send_notification',
                           'schedule_publish', 'scheduled_publish_at', 'expiry_date']
        
        for field in updatable_fields:
            if field in data:
                setattr(news, field, data[field])
        
        # Handle publishing
        if news.is_published and not news.published_at:
            news.published_at = timezone.now()
            news.save()
            
            if news.send_notification and not news.notification_sent:
                NewsService.send_news_notifications(news)
        else:
            news.save()
        
        return news
    
    @staticmethod
    def publish_news(news_id):
        """Publish news immediately"""
        news = News.objects.get(id=news_id)
        news.is_published = True
        news.published_at = timezone.now()
        news.save()
        
        if news.send_notification and not news.notification_sent:
            NewsService.send_news_notifications(news)
        
        return news
    
    @staticmethod
    def send_news_notifications(news):
        """Send notifications for news to all traders"""
        if news.notification_sent:
            return
        
        # Get all active traders
        traders = TraderProfile.objects.filter(status='active')
        
        sms_count = 0
        email_count = 0
        
        for trader in traders:
            # Send SMS
            if trader.receive_reminders and trader.user.phone_number:
                message = f"[DMS] {news.title}: {news.summary[:100]}"
                NotificationService.send_sms(trader.user.phone_number, message, recipient=trader.user)
                sms_count += 1
            
            # Send Email
            if trader.receive_reminders and trader.user.email:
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
        
        news.notification_sent = True
        news.save()
        
        print(f"Notifications sent: {sms_count} SMS, {email_count} Email")


class LocationQRService:
    """Service for location QR codes"""
    
    @staticmethod
    def generate_qr_code(location_code, location_name, levy_category, generated_by_id, address='', zone=''):
        """Generate QR code for location"""
        # Create QR code data
        qr_data = {
            'type': 'location_qr',
            'location_code': location_code,
            'location_name': location_name,
            'levy_category': levy_category,
            'registration_url': f"/api/v1/auth/register/",
            'version': '1.0'
        }
        
        # Generate QR code image
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(str(qr_data))
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Save to BytesIO
        buffer = BytesIO()
        img.save(buffer, format='PNG')
        
        # Create filename
        filename = f"qr_{location_code}_{uuid.uuid4().hex[:8]}.png"
        
        # Create LocationQR record
        location_qr = LocationQR.objects.create(
            location_code=location_code,
            location_name=location_name,
            address=address,
            zone=zone,
            levy_category=levy_category,
            generated_by_id=generated_by_id
        )
        
        # Save image
        location_qr.qr_code_image.save(filename, ContentFile(buffer.getvalue()))
        location_qr.save()
        
        return location_qr
    
    @staticmethod
    def scan_qr_code(qr_code_id, phone_number, trader_id=None, device_info=None, location_lat=None, location_lng=None):
        """Log QR code scan"""
        try:
            qr_code = LocationQR.objects.get(id=qr_code_id, is_active=True)
            qr_code.scan_count += 1
            qr_code.save()
            
            # Determine action
            if trader_id:
                action = 'info'
                trader = TraderProfile.objects.get(id=trader_id)
                # Check if already registered
                if trader.registration_method == 'qr':
                    action = 'info'
                else:
                    action = 'registration'
            else:
                action = 'registration'
                trader = None
            
            # Log scan
            scan_log = QRScanLog.objects.create(
                qr_code=qr_code,
                phone_number=phone_number,
                trader=trader,
                action=action,
                device_info=device_info,
                location_lat=location_lat,
                location_lng=location_lng
            )
            
            return {
                'success': True,
                'scan_id': scan_log.id,
                'location_name': qr_code.location_name,
                'levy_category': qr_code.levy_category,
                'address': qr_code.address,
                'zone': qr_code.zone,
                'is_registered': trader_id is not None
            }
        except LocationQR.DoesNotExist:
            return {'success': False, 'error': 'Invalid QR code'}
    
    @staticmethod
    def register_from_qr(qr_code_id, phone_number):
        """Process registration from QR code scan"""
        try:
            qr_code = LocationQR.objects.get(id=qr_code_id, is_active=True)
            qr_code.registration_count += 1
            qr_code.save()
            
            # Log registration
            QRScanLog.objects.create(
                qr_code=qr_code,
                phone_number=phone_number,
                action='registration'
            )
            
            return {
                'success': True,
                'location_name': qr_code.location_name,
                'levy_category': qr_code.levy_category,
                'address': qr_code.address,
                'zone': qr_code.zone,
                'prefill_data': {
                    'location': qr_code.location_name,
                    'category': qr_code.levy_category,
                    'zone': qr_code.zone
                }
            }
        except LocationQR.DoesNotExist:
            return {'success': False, 'error': 'Invalid QR code'}
    
    @staticmethod
    def get_qr_statistics():
        """Get statistics for QR codes"""
        from django.db import models
        
        stats = {
            'total': LocationQR.objects.count(),
            'active': LocationQR.objects.filter(is_active=True).count(),
            'inactive': LocationQR.objects.filter(is_active=False).count(),
            'total_scans': LocationQR.objects.aggregate(total=models.Sum('scan_count'))['total'] or 0,
            'total_registrations': LocationQR.objects.aggregate(total=models.Sum('registration_count'))['total'] or 0,
            'by_category': {}
        }
        
        for category in ['A', 'B', 'C']:
            qrs = LocationQR.objects.filter(levy_category=category)
            stats['by_category'][category] = {
                'count': qrs.count(),
                'scans': qrs.aggregate(total=models.Sum('scan_count'))['total'] or 0,
                'registrations': qrs.aggregate(total=models.Sum('registration_count'))['total'] or 0
            }
        
        return stats