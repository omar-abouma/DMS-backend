# apps/trading/services.py - COMPLETE WORKING VERSION WITH DAILY PAYMENT TRACKING
import os
import requests
import json
import uuid
import random
import string
import qrcode
import base64
import traceback
from io import BytesIO
from datetime import datetime, timedelta
from decimal import Decimal
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from django.template.loader import render_to_string
from django.core.files.base import ContentFile
from reportlab.lib.pagesizes import A5
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.lib.colors import HexColor
from xhtml2pdf import pisa

# Import pdfkit for better PDF generation
try:
    import pdfkit
    PDFKIT_AVAILABLE = True
except ImportError:
    PDFKIT_AVAILABLE = False
    print("[PDF] pdfkit not installed. Install with: pip install pdfkit")

from apps.core.models import TraderProfile, PaymentMode, LevyCategory, InAppNotification
from apps.core.services import NotificationService, PenaltyConfigService, DeclarationSettingsService
from .models import Payment, Declaration, DigitalReceipt, TransactionLog, PaymentSchedule, DailyPaymentRecord


# Helper function to convert Decimal for JSON serialization
def convert_decimal_for_json(obj):
    """Convert Decimal objects to float for JSON serialization"""
    if isinstance(obj, Decimal):
        return float(obj)
    elif isinstance(obj, dict):
        return {k: convert_decimal_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_decimal_for_json(item) for item in obj]
    elif isinstance(obj, datetime):
        return obj.isoformat()
    return obj


# ============================================================================
# EMAIL SERVICE - WITH PROPER TEMPLATE
# ============================================================================

class EmailService:
    """Email Service for sending payment confirmations with proper formatting"""
    
    @staticmethod
    def send_payment_confirmation(payment, receipt):
        """
        Send payment confirmation email with the exact structure requested.
        Email format matches the required design:
        - DIGITAL MICRO-LEVY SYSTEM (DMS) header
        - PAYMENT CONFIRMATION subtitle
        - Dashed line separator
        - Dear [NAME] in uppercase
        - Payment details with dividers
        """
        try:
            trader = payment.trader
            user = trader.user
            
            # Format the trader name in uppercase as requested
            trader_name_upper = user.full_name.upper() if user.full_name else "VALUED CUSTOMER"
            
            # Format date
            if payment.payment_date:
                formatted_date = payment.payment_date.strftime('%Y-%m-%dT%H:%M:%S.%f+00:00')
            else:
                formatted_date = timezone.now().strftime('%Y-%m-%dT%H:%M:%S.%f+00:00')
            
            # Format amount
            formatted_amount = f"{int(payment.amount):,}".replace(',', ',')
            
            # Build email subject
            subject = "DIGITAL MICRO-LEVY SYSTEM (DMS) - PAYMENT CONFIRMATION"
            
            # Plain text version - EXACT format as requested
            plain_message = f"""
DIGITAL MICRO-LEVY SYSTEM (DMS)
PAYMENT CONFIRMATION
─────────────────────────────────

Dear {trader_name_upper},

Your payment has been completed successfully.

PAYMENT DETAILS:
─────────────────────────────────
Receipt Number: {receipt.receipt_number}
Amount: {formatted_amount} TZS
Transaction Reference: {payment.transaction_id or 'N/A'}
Date: {formatted_date}
─────────────────────────────────

You can view your receipt in the app.

Thank you for using DMS!

Best regards,
DMS Team
"""
            
            # HTML version with professional styling
            html_message = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        body {{
            font-family: 'Segoe UI', Arial, sans-serif;
            line-height: 1.6;
            color: #212121;
            max-width: 600px;
            margin: 0 auto;
            padding: 20px;
            background: #ffffff;
        }}
        .email-container {{
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            overflow: hidden;
        }}
        .header {{
            text-align: center;
            background: #1A5F7A;
            color: white;
            padding: 25px 20px;
        }}
        .logo {{
            font-size: 22px;
            font-weight: bold;
            letter-spacing: 2px;
        }}
        .subtitle {{
            font-size: 14px;
            opacity: 0.9;
            margin-top: 5px;
        }}
        .content {{
            padding: 25px;
        }}
        .greeting {{
            font-size: 16px;
            margin-bottom: 20px;
        }}
        .greeting strong {{
            color: #1A5F7A;
        }}
        .section {{
            margin: 20px 0;
        }}
        .section-title {{
            font-weight: bold;
            color: #1A5F7A;
            margin-bottom: 12px;
            font-size: 14px;
        }}
        .divider {{
            border-top: 1px solid #E8B30F;
            margin: 12px 0;
        }}
        .details-box {{
            background: #F8F9FA;
            padding: 15px;
            border-radius: 8px;
        }}
        .detail-row {{
            margin-bottom: 10px;
            font-size: 14px;
        }}
        .detail-label {{
            font-weight: bold;
            display: inline-block;
            width: 140px;
            color: #555;
        }}
        .detail-value {{
            display: inline-block;
            color: #212121;
        }}
        .thankyou {{
            text-align: center;
            font-weight: bold;
            color: #1A5F7A;
            margin: 25px 0 15px;
            font-size: 16px;
        }}
        .footer {{
            text-align: center;
            padding: 15px;
            background: #F8F9FA;
            font-size: 11px;
            color: #999;
            border-top: 1px solid #e0e0e0;
        }}
        .footer p {{
            margin: 5px 0;
        }}
        @media only screen and (max-width: 480px) {{
            .detail-label {{
                display: block;
                width: 100%;
                margin-bottom: 4px;
            }}
            .detail-value {{
                display: block;
                margin-left: 0;
            }}
        }}
    </style>
</head>
<body>
    <div class="email-container">
        <div class="header">
            <div class="logo">DIGITAL MICRO-LEVY SYSTEM (DMS)</div>
            <div class="subtitle">PAYMENT CONFIRMATION</div>
        </div>
        <div class="content">
            <div class="greeting">
                Dear <strong>{trader_name_upper}</strong>,
            </div>
            <p>Your payment has been completed successfully.</p>
            
            <div class="section">
                <div class="section-title">PAYMENT DETAILS:</div>
                <div class="divider"></div>
                <div class="details-box">
                    <div class="detail-row">
                        <span class="detail-label">Receipt Number:</span>
                        <span class="detail-value">{receipt.receipt_number}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Amount:</span>
                        <span class="detail-value">{formatted_amount} TZS</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Transaction Reference:</span>
                        <span class="detail-value">{payment.transaction_id or 'N/A'}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Date:</span>
                        <span class="detail-value">{formatted_date}</span>
                    </div>
                </div>
                <div class="divider"></div>
            </div>
            
            <div class="thankyou">
                Thank you for using DMS!
            </div>
        </div>
        <div class="footer">
            <p>Best regards,</p>
            <p><strong>DMS Team</strong></p>
            <p style="font-size: 10px;">This is an automated message, please do not reply.</p>
        </div>
    </div>
</body>
</html>
"""
            
            # Send email using Django's send_mail
            send_mail(
                subject=subject,
                message=plain_message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
                html_message=html_message
            )
            print(f"[EMAIL] Payment confirmation sent to {user.email}")
            return True
            
        except Exception as e:
            print(f"[EMAIL] Failed to send payment confirmation: {e}")
            return False


class LevypesaService:
    """Levypesa Payment Gateway Service - Using correct API format"""
    
    def __init__(self):
        self.base_url = settings.LEVYPESA_CONFIG.get('BASE_URL')
        self.client_id = settings.LEVYPESA_CONFIG.get('CLIENT_ID')
        self.api_key = settings.LEVYPESA_CONFIG.get('API_KEY')
        self.secret_key = settings.LEVYPESA_CONFIG.get('SECRET_KEY')
        self.callback_url = settings.LEVYPESA_CONFIG.get('CALLBACK_URL')
        self.test_mode = settings.LEVYPESA_CONFIG.get('TEST_MODE', True)
    
    def initiate_payment(self, amount, phone_number, reference):
        """POST /payments/initiate/ - DMS sends request, Levypesa returns checkout_id"""
        if self.test_mode:
            result = {
                'success': True,
                'checkout_id': f"CHKT_{reference[:8] if reference else 'TEST'}",
                'status': 'pending',
                'customer_name': 'Test Customer'
            }
            
            try:
                TransactionLog.objects.create(
                    transaction_id=result.get('checkout_id', ''),
                    transaction_type='initiate',
                    request_data=convert_decimal_for_json({'amount': float(amount), 'phone_number': phone_number, 'reference': reference}),
                    response_data=convert_decimal_for_json(result),
                    status='sent'
                )
            except Exception as log_error:
                print(f"Logging error: {log_error}")
            
            return result
        
        url = f"{self.base_url}/api/gateway/v1/payments/initiate/"
        
        data = {
            'phone': phone_number,
            'amount': float(amount),
            'reference': reference
        }
        
        headers = {
            'X-API-KEY': self.api_key,
            'Content-Type': 'application/json'
        }
        
        print(f"\n[LEVYPESA] STEP 1: Initiate Payment")
        print(f"URL: {url}")
        print(f"Data: {data}")
        
        try:
            response = requests.post(url, json=data, headers=headers, timeout=30)
            
            print(f"Response Status: {response.status_code}")
            print(f"Response Text: {response.text[:500] if response.text else 'Empty'}")
            
            if not response.text:
                return {'success': False, 'error': 'Levypesa server returned empty response'}
            
            try:
                result = response.json()
            except json.JSONDecodeError as e:
                return {'success': False, 'error': f'Invalid JSON response: {response.text[:100]}'}
            
            try:
                TransactionLog.objects.create(
                    transaction_id=result.get('checkout_id', ''),
                    transaction_type='initiate',
                    request_data=convert_decimal_for_json(data),
                    response_data=convert_decimal_for_json(result),
                    status='sent'
                )
            except Exception as log_error:
                print(f"Logging error: {log_error}")
            
            if response.status_code == 200 or response.status_code == 201:
                if result.get('success'):
                    return {
                        'success': True,
                        'checkout_id': result.get('checkout_id'),
                        'transaction_id': result.get('transaction_id'),
                        'status': result.get('status', 'pending'),
                        'customer_name': result.get('customer_name')
                    }
                else:
                    return {'success': False, 'error': result.get('error', 'Payment initiation failed')}
            else:
                return {'success': False, 'error': result.get('error', f'HTTP {response.status_code}')}
                
        except requests.exceptions.ConnectionError as e:
            return {'success': False, 'error': f'Cannot connect to Levypesa server at {self.base_url}'}
        except requests.exceptions.Timeout:
            return {'success': False, 'error': 'Levypesa server timeout'}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def confirm_payment(self, checkout_id, pin):
        """POST /payments/confirm/ - Use checkout_id and PIN"""
        if self.test_mode:
            result = {
                'success': True, 
                'status': 'success', 
                'transaction_reference': str(uuid.uuid4())
            }
            
            try:
                TransactionLog.objects.create(
                    transaction_id=result.get('transaction_reference', ''),
                    transaction_type='confirm',
                    request_data=convert_decimal_for_json({'checkout_id': checkout_id, 'pin': pin}),
                    response_data=convert_decimal_for_json(result),
                    status='sent'
                )
            except Exception as log_error:
                print(f"Logging error: {log_error}")
            
            return result
        
        url = f"{self.base_url}/api/gateway/v1/payments/confirm/"
        
        data = {
            'checkout_id': checkout_id,
            'pin': pin
        }
        
        headers = {
            'X-API-KEY': self.api_key,
            'Content-Type': 'application/json'
        }
        
        print(f"\n[LEVYPESA] STEP 2: Confirm Payment")
        print(f"URL: {url}")
        
        try:
            response = requests.post(url, json=data, headers=headers, timeout=30)
            
            print(f"Response Status: {response.status_code}")
            print(f"Response Text: {response.text[:500] if response.text else 'Empty'}")
            
            if not response.text:
                return {'success': False, 'error': 'Levypesa server returned empty response'}
            
            try:
                result = response.json()
            except json.JSONDecodeError as e:
                return {'success': False, 'error': f'Invalid JSON response: {response.text[:100]}'}
            
            try:
                TransactionLog.objects.create(
                    transaction_id=result.get('transaction_reference', checkout_id),
                    transaction_type='confirm',
                    request_data=convert_decimal_for_json(data),
                    response_data=convert_decimal_for_json(result),
                    status='completed' if result.get('success') else 'failed'
                )
            except Exception as log_error:
                print(f"Logging error: {log_error}")
            
            if response.status_code == 200:
                if result.get('success'):
                    transaction_data = result.get('transaction', {})
                    return {
                        'success': True,
                        'status': result.get('status', 'success'),
                        'transaction_reference': transaction_data.get('reference_number'),
                        'amount': transaction_data.get('amount'),
                        'receipt': result.get('receipt')
                    }
                else:
                    return {'success': False, 'error': result.get('error', 'Payment confirmation failed')}
            else:
                return {'success': False, 'error': result.get('error', f'HTTP {response.status_code}')}
                
        except requests.exceptions.ConnectionError as e:
            return {'success': False, 'error': f'Cannot connect to Levypesa server at {self.base_url}'}
        except requests.exceptions.Timeout:
            return {'success': False, 'error': 'Levypesa server timeout'}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def get_merchant_balance(self):
        """GET /merchant/balance/"""
        if self.test_mode:
            return {'success': True, 'balance': 1000000, 'merchant_name': 'DMS', 'currency': 'TZS'}
        
        url = f"{self.base_url}/api/gateway/v1/merchant/balance/"
        headers = {'X-API-KEY': self.api_key}
        
        try:
            response = requests.get(url, headers=headers, timeout=30)
            
            if not response.text:
                return {'success': False, 'error': 'Empty response from Levypesa'}
            
            try:
                result = response.json()
            except json.JSONDecodeError:
                return {'success': False, 'error': 'Invalid JSON response'}
            
            if response.status_code == 200:
                return {
                    'success': True,
                    'balance': result.get('balance', 0),
                    'merchant_name': result.get('merchant_name', 'DMS'),
                    'currency': result.get('currency', 'TZS')
                }
            else:
                return {'success': False, 'error': result.get('error', 'Failed to fetch balance')}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def get_merchant_transactions(self, start_date=None, end_date=None):
        """GET /merchant/transactions/"""
        if self.test_mode:
            return {'success': True, 'transactions': [], 'total_transactions': 0, 'total_amount': 0}
        
        url = f"{self.base_url}/api/gateway/v1/merchant/transactions/"
        headers = {'X-API-KEY': self.api_key}
        params = {}
        if start_date:
            params['start_date'] = start_date
        if end_date:
            params['end_date'] = end_date
        
        try:
            response = requests.get(url, headers=headers, params=params, timeout=30)
            
            if not response.text:
                return {'success': False, 'error': 'Empty response from Levypesa'}
            
            try:
                result = response.json()
            except json.JSONDecodeError:
                return {'success': False, 'error': 'Invalid JSON response'}
            
            if response.status_code == 200:
                return {
                    'success': True,
                    'transactions': result.get('transactions', []),
                    'total_transactions': result.get('total_transactions', 0),
                    'total_amount': result.get('total_amount', 0),
                    'currency': result.get('currency', 'TZS')
                }
            else:
                return {'success': False, 'error': result.get('error', 'Failed to fetch transactions')}
        except Exception as e:
            return {'success': False, 'error': str(e)}


class GoldenRuleService:
    """Golden Rule Calculation - LEVY = MAX(Percentage, Minimum)"""
    
    @staticmethod
    def calculate_percentage(sales, category_percent):
        """Calculate percentage levy"""
        return (sales * category_percent) / 100
    
    @staticmethod
    def calculate_minimum(daily_minimum, days_in_month):
        """Calculate minimum levy (monthly)"""
        return daily_minimum * days_in_month
    
    @staticmethod
    def get_final_levy(percentage, minimum):
        """Get final levy - take the HIGHER"""
        return max(percentage, minimum)
    
    @staticmethod
    def calculate_levy(category, sales, days_in_month):
        """Complete levy calculation using Golden Rule"""
        try:
            category_obj = LevyCategory.objects.get(code=category, is_active=True)
            category_percent = float(category_obj.percentage)
            daily_minimum = float(category_obj.daily_minimum)
        except LevyCategory.DoesNotExist:
            levy_rules = settings.LEVY_CATEGORIES.get(category, {})
            category_percent = levy_rules.get('percentage', 1)
            daily_minimum = levy_rules.get('daily_minimum', 500)
        
        percentage = GoldenRuleService.calculate_percentage(sales, category_percent)
        minimum = GoldenRuleService.calculate_minimum(daily_minimum, days_in_month)
        final_levy = GoldenRuleService.get_final_levy(percentage, minimum)
        
        return {
            'percentage': round(percentage, 2),
            'minimum': round(minimum, 2),
            'final_levy': round(final_levy, 2),
            'rule_applied': 'percentage' if percentage > minimum else 'minimum'
        }
    
    @staticmethod
    def calculate_daily_amount(monthly_levy, days_in_month):
        """Calculate daily payment amount"""
        if days_in_month <= 0:
            return monthly_levy
        return monthly_levy / days_in_month
    
    @staticmethod
    def get_payment_amount(monthly_levy, payment_mode, days_in_month=30):
        """Get amount based on payment mode"""
        if payment_mode == 'daily':
            if days_in_month <= 0:
                return monthly_levy
            return monthly_levy / days_in_month
        else:
            return monthly_levy


class DeclarationService:
    """Service for monthly declarations"""
    
    @staticmethod
    def submit_declaration(trader_id, month, year, declared_sales, days_in_month):
        """Submit monthly declaration"""
        trader = TraderProfile.objects.get(id=trader_id)
        
        levy_result = GoldenRuleService.calculate_levy(
            trader.category,
            declared_sales,
            days_in_month
        )
        
        declaration = Declaration.objects.create(
            trader=trader,
            month=month,
            year=year,
            days_in_month=days_in_month,
            declared_sales=declared_sales,
            calculated_percentage=levy_result['percentage'],
            calculated_minimum=levy_result['minimum'],
            calculated_levy=levy_result['final_levy'],
            rule_applied=levy_result['rule_applied'],
            payment_status='pending'
        )
        
        # ========== NEW: Create daily payment records for daily mode ==========
        if trader.payment_mode == 'daily':
            daily_levy = levy_result['final_levy'] / days_in_month if days_in_month > 0 else 0
            for day in range(1, days_in_month + 1):
                try:
                    payment_date = datetime(year, month, day).date()
                    DailyPaymentRecord.objects.get_or_create(
                        declaration=declaration,
                        payment_date=payment_date,
                        defaults={
                            'amount': daily_levy,
                            'status': 'pending'
                        }
                    )
                except ValueError:
                    continue
            print(f"[DECLARATION] Created {days_in_month} daily payment records")
        # ======================================================================
        
        daily_amount = levy_result['final_levy'] / days_in_month if days_in_month > 0 else 0
        payment_mode_display = 'Daily' if trader.payment_mode == 'daily' else 'Monthly'
        amount_display = daily_amount if trader.payment_mode == 'daily' else levy_result['final_levy']
        period_display = 'every day' if trader.payment_mode == 'daily' else 'as a one-time payment'
        
        message = f"Declaration received for {month}/{year}. Sales: {declared_sales:,.0f} TZS. Your levy is {amount_display:,.0f} TZS {period_display}."
        NotificationService.send_sms(trader.user.phone_number, message, recipient=trader.user)
        
        DeclarationService.update_payment_schedule(declaration)
        
        return declaration, levy_result
    
    @staticmethod
    def update_payment_schedule(declaration):
        """Update or create payment schedule for trader"""
        trader = declaration.trader
        
        try:
            payment_mode = PaymentMode.objects.get(code=trader.payment_mode, is_active=True)
        except PaymentMode.DoesNotExist:
            payment_mode = PaymentMode.objects.filter(is_default=True).first()
            if not payment_mode:
                payment_mode = PaymentMode.objects.first()
        
        if payment_mode:
            period_amount = payment_mode.calculate_period_amount(declaration.calculated_levy)
            
            today = timezone.now().date()
            if payment_mode.code == 'daily':
                next_due = today + timedelta(days=1)
                period_start = today
                period_end = today + timedelta(days=1)
            elif payment_mode.code == 'weekly':
                days_until_next = (7 - today.weekday()) % 7
                if days_until_next == 0:
                    days_until_next = 7
                next_due = today + timedelta(days=days_until_next)
                period_start = today
                period_end = today + timedelta(days=7)
            else:
                if today.day == 1:
                    next_due = today + timedelta(days=32)
                    next_due = next_due.replace(day=1)
                else:
                    next_due = today.replace(day=1) + timedelta(days=32)
                    next_due = next_due.replace(day=1)
                period_start = today
                period_end = next_due - timedelta(days=1)
            
            schedule, created = PaymentSchedule.objects.update_or_create(
                trader=trader,
                defaults={
                    'payment_mode': payment_mode,
                    'next_payment_due': next_due,
                    'current_period_start': period_start,
                    'current_period_end': period_end,
                    'current_period_amount': period_amount,
                    'is_active': True
                }
            )
            return schedule
        
        return None
    
    @staticmethod
    def get_current_month_status(trader_id):
        """Get current month declaration status"""
        now = timezone.now()
        current_month = now.month
        current_year = now.year
        
        try:
            declaration = Declaration.objects.get(
                trader_id=trader_id,
                month=current_month,
                year=current_year
            )
            
            if current_month == 12:
                last_day = datetime(current_year + 1, 1, 1) - timedelta(days=1)
            else:
                last_day = datetime(current_year, current_month + 1, 1) - timedelta(days=1)
            days_remaining = max(0, (last_day.date() - now.date()).days)
            
            # ========== NEW: Get daily payment progress ==========
            days_paid = DailyPaymentRecord.objects.filter(
                declaration=declaration,
                status='paid'
            ).count()
            daily_levy = declaration.calculated_levy / declaration.days_in_month if declaration.days_in_month > 0 else 0
            completion_percentage = (days_paid / declaration.days_in_month * 100) if declaration.days_in_month > 0 else 0
            # ====================================================
            
            return {
                'has_declared': True,
                'declared_sales': declaration.declared_sales,
                'calculated_levy': declaration.calculated_levy,
                'daily_levy': daily_levy,
                'days_paid': days_paid,
                'days_in_month': declaration.days_in_month,
                'completion_percentage': round(completion_percentage, 2),
                'payment_status': declaration.payment_status,
                'declared_date': declaration.declared_date,
                'days_remaining': days_remaining,
                'is_overridden': getattr(declaration, 'is_overridden', False),
                'override_reason': getattr(declaration, 'override_reason', None)
            }
        except Declaration.DoesNotExist:
            if current_month == 12:
                last_day = datetime(current_year + 1, 1, 1) - timedelta(days=1)
            else:
                last_day = datetime(current_year, current_month + 1, 1) - timedelta(days=1)
            days_remaining = max(0, (last_day.date() - now.date()).days)
            
            return {
                'has_declared': False,
                'declaration_deadline': f"{current_month}/25-{last_day.day}",
                'days_remaining': days_remaining
            }
    
    @staticmethod
    def get_declaration_history(trader_id):
        """Get all declarations for a trader"""
        declarations = Declaration.objects.filter(trader_id=trader_id).order_by('-year', '-month')
        
        result = []
        for d in declarations:
            daily_amount = d.calculated_levy / d.days_in_month if d.days_in_month > 0 else 0
            
            # ========== NEW: Get days paid for daily mode ==========
            days_paid = 0
            if d.trader.payment_mode == 'daily':
                days_paid = DailyPaymentRecord.objects.filter(
                    declaration=d,
                    status='paid'
                ).count()
            # ======================================================
            
            result.append({
                'id': d.id,
                'month': d.month,
                'year': d.year,
                'declared_sales': d.declared_sales,
                'calculated_levy': d.calculated_levy,
                'payment_status': d.payment_status,
                'rule_applied': getattr(d, 'rule_applied', 'percentage'),
                'penalty': getattr(d, 'penalty', 0),
                'declared_date': d.declared_date,
                'daily_amount': round(daily_amount, 2),
                'days_paid': days_paid,
                'days_in_month': d.days_in_month,
                'is_overridden': getattr(d, 'is_overridden', False)
            })
        
        return result
    
    @staticmethod
    def get_declaration_by_id(declaration_id, trader_id=None):
        """Get declaration by ID with optional trader check"""
        query = Declaration.objects.filter(id=declaration_id)
        if trader_id:
            query = query.filter(trader_id=trader_id)
        
        try:
            return query.first()
        except Declaration.DoesNotExist:
            return None
    
    @staticmethod
    def check_for_penalties():
        """Automatically apply penalties to overdue declarations"""
        today = timezone.now().date()
        
        settings = DeclarationSettingsService.get_settings()
        
        overdue_declarations = Declaration.objects.filter(
            payment_status='pending',
            is_overridden=False
        )
        
        penalty_count = 0
        for declaration in overdue_declarations:
            if declaration.year < today.year or (declaration.year == today.year and declaration.month < today.month):
                penalty_config = PenaltyConfigService.get_penalty_for_category(declaration.trader.category)
                
                if penalty_config and penalty_config.is_active:
                    penalty_amount = PenaltyConfigService.calculate_penalty(penalty_config, declaration.calculated_levy)
                    
                    if penalty_amount > 0:
                        declaration.penalty = penalty_amount
                        declaration.payment_status = 'overdue'
                        declaration.save()
                        penalty_count += 1
                        
                        NotificationService.send_sms(
                            declaration.trader.user.phone_number,
                            f"URGENT: Your levy of {declaration.calculated_levy:,.0f} TZS is overdue. Penalty of {penalty_amount:,.0f} TZS has been added.",
                            recipient=declaration.trader.user
                        )
        
        return penalty_count


# ============================================================================
# RECEIPT SERVICE - COMPLETE PRODUCTION SECTION
# ============================================================================

class ReceiptService:
    """Complete Receipt Service - Generates receipt for both Trader App and Web Portal"""
    
    # DMS Brand Colors
    PRIMARY_COLOR = '#1A5F7A'
    SECONDARY_COLOR = '#E8B30F'
    
    @classmethod
    def _get_trader_name(cls, user):
        """Get trader name - PRIORITIZE full_name field from User model"""
        if user.full_name and user.full_name.strip():
            return user.full_name.strip()
        
        if user.get_full_name() and user.get_full_name().strip():
            return user.get_full_name().strip()
        
        if user.username and not user.username.replace('+', '').replace('-', '').isdigit():
            return user.username.title()
        
        if user.email and '@' in user.email:
            email_name = user.email.split('@')[0]
            if email_name and not email_name.isdigit():
                return email_name.title()
        
        return f"Trader_{user.id}"
    
    @classmethod
    def _get_receipt_context(cls, receipt):
        """Get context data for receipt template"""
        trader = receipt.trader
        user = trader.user
        
        trader_name = cls._get_trader_name(user)
        qr_base64 = cls._generate_qr_base64(receipt.receipt_number)
        
        generated_at = receipt.generated_at or timezone.now()
        
        return {
            'receipt': receipt,
            'receipt_number': receipt.receipt_number,
            'amount': receipt.amount,
            'amount_formatted': f"{int(receipt.amount):,}",
            'payment_method': receipt.payment_method,
            'payment_method_display': receipt.get_payment_method_display(),
            'payment_type': receipt.payment_type,
            'payment_type_display': receipt.get_payment_type_display(),
            'transaction_id': receipt.transaction_id or 'N/A',
            'status': receipt.status,
            'generated_at': generated_at,
            'date_formatted': generated_at.strftime('%d/%m/%Y %H:%M:%S'),
            'date_display': generated_at.strftime('%d %B %Y'),
            'time_display': generated_at.strftime('%H:%M:%S'),
            'trader_name': trader_name,
            'trader_id': trader.trader_id_code,
            'trader_phone': user.phone_number,
            'trader_email': user.email or '',
            'qr_code_base64': qr_base64,
            'current_year': timezone.now().year,
        }
    
    @classmethod
    def _render_html_template(cls, receipt):
        """Render receipt HTML using the DMS receipt template from media/receipts/dms_receipt.html"""
        context = cls._get_receipt_context(receipt)
        
        # Load template from media/receipts/dms_receipt.html
        template_path = os.path.join(settings.MEDIA_ROOT, 'receipts/dms_receipt.html')
        
        template_content = None
        if os.path.exists(template_path):
            with open(template_path, 'r', encoding='utf-8') as f:
                template_content = f.read()
        
        # If template not found, use the embedded template
        if not template_content:
            template_content = cls._get_embedded_html_template()
        
        # Replace placeholders
        html = template_content
        placeholders = {
            '{{ receipt_number }}': str(context.get('receipt_number', '')),
            '{{ trader_name }}': str(context.get('trader_name', '')),
            '{{ trader_phone }}': str(context.get('trader_phone', '')),
            '{{ trader_id }}': str(context.get('trader_id', '')),
            '{{ amount_formatted }}': str(context.get('amount_formatted', '0')),
            '{{ payment_method_display }}': str(context.get('payment_method_display', '')),
            '{{ transaction_id }}': str(context.get('transaction_id', 'N/A')),
            '{{ date_formatted }}': str(context.get('date_formatted', '')),
            '{{ qr_code_base64 }}': str(context.get('qr_code_base64', '')),
        }
        
        for placeholder, value in placeholders.items():
            html = html.replace(placeholder, value)
        
        return html
    
    @classmethod
    def _get_embedded_html_template(cls):
        """Embedded HTML template (same as media/receipts/dms_receipt.html)"""
        return """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=yes">
    <title>DMS Payment Receipt</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
            background: #F5F7FA;
            padding: 20px;
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
        }
        
        .receipt {
            max-width: 500px;
            width: 100%;
            background: white;
            border-radius: 20px;
            overflow: hidden;
            box-shadow: 0 10px 40px rgba(0,0,0,0.1);
            position: relative;
        }
        
        .watermark {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%) rotate(-45deg);
            opacity: 0.08;
            font-size: 48px;
            font-weight: bold;
            white-space: nowrap;
            color: #1A5F7A;
            pointer-events: none;
            z-index: 0;
        }
        
        .receipt-content {
            padding: 24px;
            position: relative;
            z-index: 1;
        }
        
        /* Header */
        .header {
            text-align: center;
            margin-bottom: 20px;
        }
        
        .logo {
            width: 60px;
            height: 60px;
            background: #1A5F7A;
            border-radius: 12px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            margin-bottom: 12px;
        }
        
        .logo span {
            color: white;
            font-size: 24px;
            font-weight: bold;
        }
        
        .system-title {
            font-size: 14px;
            font-weight: bold;
            color: #1A5F7A;
            letter-spacing: 2px;
            margin-bottom: 8px;
        }
        
        .receipt-badge {
            font-size: 12px;
            font-weight: bold;
            color: #1A5F7A;
            margin-bottom: 16px;
        }
        
        /* Receipt Number - Below header, before lines */
        .receipt-number-row {
            margin-bottom: 12px;
        }
        
        .receipt-number-label {
            font-size: 10px;
            color: #666;
            display: block;
        }
        
        .receipt-number-value {
            font-size: 14px;
            font-weight: bold;
            color: #1A5F7A;
            letter-spacing: 1px;
        }
        
        /* Two Lines - Primary and Secondary together */
        .lines-container {
            margin: 8px 0 20px 0;
        }
        
        .primary-line {
            border-top: 2px solid #1A5F7A;
            margin-bottom: 4px;
        }
        
        .secondary-line {
            border-top: 1px solid #E8B30F;
        }
        
        /* Payment Details - All left aligned */
        .payment-details {
            margin: 0 0 20px 0;
        }
        
        .detail-row {
            display: flex;
            align-items: baseline;
            margin-bottom: 12px;
            font-size: 13px;
            line-height: 1.5;
        }
        
        .detail-label {
            color: #212121;
            font-weight: 600;
            width: 120px;
            flex-shrink: 0;
            text-transform: uppercase;
        }
        
        .detail-value {
            color: #212121;
            font-weight: 400;
            flex: 1;
            word-break: break-word;
            padding-left: 8px;
        }
        
        /* QR Code */
        .qr-section {
            text-align: center;
            margin: 20px 0;
        }
        
        .qr-box {
            display: inline-block;
            padding: 10px;
            background: white;
            border-radius: 12px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        
        .qr-box img {
            width: 100px;
            height: 100px;
        }
        
        .qr-text {
            font-size: 9px;
            color: #999;
            margin-top: 8px;
        }
        
        /* Footer - No line above */
        .footer {
            text-align: center;
            margin-top: 0;
            padding-top: 0;
        }
        
        .thank-you {
            font-size: 12px;
            font-weight: bold;
            color: #1A5F7A;
            margin-bottom: 6px;
        }
        
        .digital-note {
            font-size: 9px;
            color: #666;
            margin-bottom: 4px;
        }
        
        .issue-date {
            font-size: 8px;
            color: #999;
            margin-top: 6px;
        }
        
        @media print {
            body {
                background: white;
                padding: 0;
            }
            .receipt {
                box-shadow: none;
                border-radius: 0;
            }
            .watermark {
                opacity: 0.15;
            }
        }
    </style>
</head>
<body>
    <div class="receipt">
        <div class="watermark">DIGITAL MICRO-LEVY SYSTEM</div>
        <div class="receipt-content">
            <div class="header">
                <div class="logo">
                    <span>DMS</span>
                </div>
                <div class="system-title">DIGITAL MICRO-LEVY SYSTEM</div>
                <div class="receipt-badge">OFFICIAL PAYMENT RECEIPT</div>
            </div>
            
            <div class="receipt-number-row">
                <span class="receipt-number-label">RECEIPT NUMBER</span>
                <div class="receipt-number-value">{{ receipt_number }}</div>
            </div>
            
            <div class="lines-container">
                <div class="primary-line"></div>
                <div class="secondary-line"></div>
            </div>
            
            <div class="payment-details">
                <div class="detail-row">
                    <span class="detail-label">NAME :</span>
                    <span class="detail-value">{{ trader_name }}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">PHONE :</span>
                    <span class="detail-value">{{ trader_phone }}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">TRADER ID :</span>
                    <span class="detail-value">{{ trader_id }}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">AMOUNT :</span>
                    <span class="detail-value">TZS {{ amount_formatted }}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">METHOD :</span>
                    <span class="detail-value">{{ payment_method_display }}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">TRANSACTION ID :</span>
                    <span class="detail-value">{{ transaction_id }}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">DATE :</span>
                    <span class="detail-value">{{ date_formatted }}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">STATUS :</span>
                    <span class="detail-value">COMPLETED</span>
                </div>
            </div>
            
            <div class="qr-section">
                <div class="qr-box">
                    <img src="data:image/png;base64,{{ qr_code_base64 }}" alt="QR Code">
                </div>
                <div class="qr-text">Scan to verify receipt authenticity</div>
            </div>
            
            <div class="footer">
                <div class="thank-you">Thank you for using DMS!</div>
                <div class="digital-note">This is a digitally generated receipt.</div>
                <div class="issue-date">Issued: {{ date_formatted }}</div>
            </div>
        </div>
    </div>
</body>
</html>
"""
    
    # ============================================================
    # PDF GENERATION - MAIN METHOD (CORRECTED DOWNLOAD FLOW)
    # ============================================================
    
    @classmethod
    def _generate_pdf(cls, receipt):
        """
        Generate PDF using ReportLab
        - Logo with border radius (rounded corners)
        - Receipt number TITLE ABOVE the value (No Overlap)
        - Single column layout
        - Grey text for labels, Black text for values, Primary color for Amount
        """
        buffer = BytesIO()
        width, height = A5
        
        c = canvas.Canvas(buffer, pagesize=A5)
        
        primary = HexColor('#1A5F7A')
        secondary = HexColor('#E8B30F')
        text_grey = HexColor('#666666')
        text_black = HexColor('#212121')
        
        # Start top down cleanly
        y = height - 30
        
        # ============================================================
        # 1. DMS LOGO BOX WITH BORDER RADIUS
        # ============================================================
        logo_size = 50
        logo_x = (width / 2) - (logo_size / 2)
        c.setFillColor(primary)
        c.roundRect(logo_x, y - logo_size, logo_size, logo_size, 10, fill=1, stroke=0)
        c.setFillColor(HexColor('#FFFFFF'))
        c.setFont('Helvetica-Bold', 16)
        c.drawCentredString(width / 2, y - (logo_size / 2) - 5, "DMS")
        y -= (logo_size + 20)
        
        # ============================================================
        # 2. TITLE SECTION
        # ============================================================
        c.setFillColor(primary)
        c.setFont('Helvetica-Bold', 11)
        c.drawCentredString(width / 2, y, "DIGITAL MICRO-LEVY SYSTEM")
        y -= 14
        
        c.setFillColor(text_grey)
        c.setFont('Helvetica', 9)
        c.drawCentredString(width / 2, y, "OFFICIAL PAYMENT RECEIPT")
        y -= 25
        
        # ============================================================
        # 3. RECEIPT NUMBER - TITLE ABOVE, VALUE BELOW (FIXED)
        # ============================================================
        c.setFillColor(text_grey)
        c.setFont('Helvetica-Bold', 7)
        c.drawString(25, y, "RECEIPT NUMBER")
        y -= 14  
        
        c.setFillColor(primary)
        c.setFont('Helvetica-Bold', 11)
        c.drawString(25, y, receipt.receipt_number)
        y -= 15  
        
        # ============================================================
        # 4. TWO LINES (Primary: Blue 2px, Secondary: Gold 1px)
        # ============================================================
        c.setStrokeColor(primary)
        c.setLineWidth(2)
        c.line(25, y, width - 25, y)
        
        y -= 4  
        
        c.setStrokeColor(secondary)
        c.setLineWidth(1)
        c.line(25, y, width - 25, y)
        y -= 25  
        
        # ============================================================
        # 5. PAYMENT DETAILS - SINGLE COLUMN (FIXED SPACING & ALIGNMENT)
        # ============================================================
        trader = receipt.trader
        user = trader.user
        trader_name = cls._get_trader_name(user)
        
        details = [
            ("NAME", trader_name),
            ("PHONE", user.phone_number),
            ("TRADER ID", trader.trader_id_code),
            ("AMOUNT", f"TZS {int(receipt.amount):,}"),
            ("METHOD", receipt.get_payment_method_display()),
            ("TRANSACTION ID", receipt.transaction_id if receipt.transaction_id else "N/A"),
            ("DATE", receipt.generated_at.strftime('%d/%m/%Y %H:%M:%S')),
            ("STATUS", "COMPLETED"),
        ]
        
        for label, value in details:
            # Label - Grey text
            c.setFillColor(text_grey)
            c.setFont('Helvetica-Bold', 8)
            c.drawString(25, y, f"{label}:")
            
            # Value - Black text (except AMOUNT which is Primary color)
            if label == "AMOUNT":
                c.setFillColor(primary)
                c.setFont('Helvetica-Bold', 9)
            else:
                c.setFillColor(text_black)
                c.setFont('Helvetica', 8)
            
            # X coordinate at 115 gives plenty of space for long labels
            c.drawString(115, y, value)
            y -= 16  
        
        y -= 10
        
        # ============================================================
        # 6. QR CODE (Centered)
        # ============================================================
        qr = qrcode.QRCode(box_size=4, border=1)
        qr.add_data(f"https://dms.go.tz/verify/{receipt.receipt_number}")
        qr.make()
        qr_img = qr.make_image(fill_color=cls.PRIMARY_COLOR, back_color="white")
        
        qr_buffer = BytesIO()
        qr_img.save(qr_buffer, format='PNG')
        qr_buffer.seek(0)
        
        qr_size = 65
        qr_x = (width / 2) - (qr_size / 2)
        qr_y = y - qr_size
        c.drawImage(ImageReader(qr_buffer), qr_x, qr_y, width=qr_size, height=qr_size)
        y = qr_y - 12
        
        c.setFillColor(text_grey)
        c.setFont('Helvetica', 7)
        c.drawCentredString(width / 2, y, "Scan to verify receipt authenticity")
        y -= 25
        
        # ============================================================
        # 7. FOOTER (No line above)
        # ============================================================
        c.setFillColor(primary)
        c.setFont('Helvetica-Bold', 9)
        c.drawCentredString(width / 2, y, "Thank you for using DMS!")
        y -= 14
        
        c.setFillColor(text_grey)
        c.setFont('Helvetica', 7)
        c.drawCentredString(width / 2, y, "This is a digitally generated receipt.")
        y -= 10
        
        c.setFont('Helvetica', 6)
        c.drawCentredString(width / 2, y, f"Issued: {receipt.generated_at.strftime('%d/%m/%Y %H:%M:%S')}")
        
        c.save()
        
        # CRITICAL RECOVERY: Rewind byte buffer stream to index 0 
        # Without this line, ContentFile reads a 0-byte chunk, creating broken, undownloadable files.
        buffer.seek(0)
        return buffer.getvalue()
    
    # ============================================================
    # QR CODE METHODS
    # ============================================================
    
    @classmethod
    def _generate_qr_base64(cls, receipt_number):
        """Generate QR code as base64 string for HTML embedding"""
        try:
            qr = qrcode.QRCode(box_size=6, border=2)
            qr.add_data(f"https://dms.go.tz/verify/{receipt_number}")
            qr.make()
            qr_img = qr.make_image(fill_color=cls.PRIMARY_COLOR, back_color="white")
            
            buffer = BytesIO()
            qr_img.save(buffer, format='PNG')
            buffer.seek(0)
            
            return base64.b64encode(buffer.getvalue()).decode('utf-8')
        except Exception as e:
            print(f"QR base64 generation error: {e}")
            return ""
    
    @classmethod
    def _generate_qr_code(cls, receipt_number):
        """Generate QR code as PNG bytes for file storage"""
        try:
            qr = qrcode.QRCode(box_size=6, border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
            qr.add_data(f"https://dms.go.tz/verify/{receipt_number}")
            qr.make()
            qr_img = qr.make_image(fill_color=cls.PRIMARY_COLOR, back_color="white")
            buffer = BytesIO()
            qr_img.save(buffer, format='PNG')
            buffer.seek(0)
            return buffer.getvalue()
        except Exception as e:
            print(f"QR Code generation error: {e}")
            return None
    
    # ============================================================
    # RECEIPT GENERATION
    # ============================================================
    
    @classmethod
    def generate_receipt(cls, payment_id):
        """Generate complete digital receipt for a successful payment"""
        payment = Payment.objects.select_related('trader', 'trader__user').get(id=payment_id)
        
        existing_receipt = DigitalReceipt.objects.filter(payment=payment).first()
        if existing_receipt:
            return existing_receipt
        
        receipt_number = cls._generate_receipt_number()
        
        receipt = DigitalReceipt.objects.create(
            receipt_number=receipt_number,
            trader=payment.trader,
            payment=payment,
            amount=payment.amount,
            payment_method=payment.payment_method,
            payment_type='daily',
            transaction_id=payment.transaction_id or '',
            checkout_id=payment.checkout_id or '',
            status='completed',
            generated_at=timezone.now()
        )
        
        qr_image = cls._generate_qr_code(receipt_number)
        if qr_image:
            receipt.qr_code.save(f'qr_{receipt_number}.png', ContentFile(qr_image), save=False)
        
        pdf_content = cls.generate_pdf(receipt)
        if pdf_content:
            receipt.pdf_file.save(f'receipt_{receipt_number}.pdf', ContentFile(pdf_content), save=False)
        
        receipt.html_template = cls._render_html_template(receipt)
        receipt.save()
        
        payment.receipt_number = receipt_number
        payment.receipt_sent = True
        payment.save(update_fields=['receipt_number', 'receipt_sent'])
        
        return receipt
    
    @classmethod
    def _generate_receipt_number(cls):
        date_str = timezone.now().strftime('%Y%m%d')
        random_part = uuid.uuid4().hex[:6].upper()
        return f"DMS-{date_str}-{random_part}"
    
    # ============================================================
    # PUBLIC METHODS
    # ============================================================
    
    @classmethod
    def generate_pdf(cls, receipt):
        """Public method to generate PDF - called from views.py"""
        return cls._generate_pdf(receipt)
    
    @classmethod
    def get_receipt_data(cls, receipt):
        user = receipt.trader.user
        trader_name = cls._get_trader_name(user)
        
        html_content = receipt.html_template
        if not html_content:
            html_content = cls._render_html_template(receipt)
        
        return {
            'success': True,
            'receipt': {
                'data': {
                    'receipt_number': receipt.receipt_number,
                    'receipt_id': receipt.id,
                    'created_at': receipt.generated_at,
                    'trader_id_code': receipt.trader.trader_id_code,
                    'trader_name': trader_name,
                    'trader_phone': user.phone_number,
                    'trader_email': user.email or '',
                    'amount': float(receipt.amount),
                    'payment_method': receipt.payment_method,
                    'payment_method_display': receipt.get_payment_method_display(),
                    'transaction_id': receipt.transaction_id or 'N/A',
                    'status': receipt.status,
                    'qr_code_url': receipt.qr_code.url if receipt.qr_code else None,
                    'pdf_url': receipt.pdf_file.url if receipt.pdf_file else None,
                },
                'html': html_content
            }
        }
    
    @classmethod
    def get_receipt_html(cls, receipt):
        if receipt.html_template:
            return receipt.html_template
        return cls._render_html_template(receipt)
    
    @classmethod
    def get_receipt_by_number(cls, receipt_number, trader_id=None):
        query = DigitalReceipt.objects.filter(receipt_number=receipt_number)
        if trader_id:
            query = query.filter(trader_id=trader_id)
        try:
            return query.first()
        except DigitalReceipt.DoesNotExist:
            return None
    
    # ============================================================
    # NOTIFICATION METHODS
    # ============================================================
    
    @classmethod
    def send_notifications_by_receipt(cls, receipt_id):
        try:
            receipt = DigitalReceipt.objects.select_related(
                'payment', 'payment__trader', 'payment__trader__user'
            ).get(id=receipt_id)
            
            payment = receipt.payment
            trader = payment.trader
            receipt_number = receipt.receipt_number
            
            print(f"[NOTIFICATIONS] Sending notifications for receipt: {receipt_number}")
            
            if trader.user.email:
                try:
                    EmailService.send_payment_confirmation(payment, receipt)
                    print(f"[NOTIFICATIONS] Email sent to {trader.user.email}")
                except Exception as e:
                    print(f"[NOTIFICATIONS] Email error: {e}")
            
            if trader.user.phone_number:
                try:
                    message = f"DMS: Payment of {payment.amount:,.0f} TZS completed. Receipt: {receipt_number}"
                    NotificationService.send_sms(
                        trader.user.phone_number,
                        message,
                        recipient=trader.user
                    )
                    print(f"[NOTIFICATIONS] SMS sent to {trader.user.phone_number}")
                except Exception as e:
                    print(f"[NOTIFICATIONS] SMS error: {e}")
            
            InAppNotification.objects.create(
                recipient_type='trader',
                recipient_id=trader.id,
                title='Payment Successful ✅',
                message=f'Your payment of {payment.amount:,.0f} TZS has been completed successfully. Receipt: {receipt_number}',
                notification_type='success',
                action_url='/receipts'
            )
            print(f"[NOTIFICATIONS] In-App notification sent")
            
        except Exception as e:
            print(f"[NOTIFICATIONS] Error: {e}")
            traceback.print_exc()
    
    @classmethod
    def send_notifications(cls, payment_id):
        try:
            receipt = DigitalReceipt.objects.filter(payment_id=payment_id).first()
            if receipt:
                cls.send_notifications_by_receipt(receipt.id)
        except Exception as e:
            print(f"[NOTIFICATIONS] Error: {e}")


class PaymentScheduleService:
    """Service for managing payment schedules"""
    
    @staticmethod
    def get_current_period_amount(trader):
        """Get amount due for current payment period"""
        try:
            schedule = PaymentSchedule.objects.get(trader=trader, is_active=True)
            return schedule.current_period_amount
        except PaymentSchedule.DoesNotExist:
            current_declaration = Declaration.objects.filter(
                trader=trader,
                year=timezone.now().year,
                month=timezone.now().month
            ).first()
            
            if current_declaration:
                schedule = DeclarationService.update_payment_schedule(current_declaration)
                if schedule:
                    return schedule.current_period_amount
            
            return Decimal('0')
    
    @staticmethod
    def get_next_payment_date(trader):
        """Get next payment due date"""
        try:
            schedule = PaymentSchedule.objects.get(trader=trader, is_active=True)
            return schedule.next_payment_due
        except PaymentSchedule.DoesNotExist:
            return timezone.now().date() + timedelta(days=1)
    
    @staticmethod
    def check_and_update_schedules():
        """Check and update payment schedules daily"""
        today = timezone.now().date()
        
        schedules = PaymentSchedule.objects.filter(
            is_active=True,
            next_payment_due__lte=today
        )
        
        updated_count = 0
        for schedule in schedules:
            if schedule.payment_mode.code == 'daily':
                schedule.next_payment_due = today + timedelta(days=1)
                schedule.current_period_start = today
                schedule.current_period_end = today + timedelta(days=1)
            elif schedule.payment_mode.code == 'weekly':
                schedule.next_payment_due = today + timedelta(days=7)
                schedule.current_period_start = today
                schedule.current_period_end = today + timedelta(days=7)
            else:
                next_month = today.replace(day=28) + timedelta(days=4)
                schedule.next_payment_due = next_month.replace(day=1)
                schedule.current_period_start = today
                schedule.current_period_end = schedule.next_payment_due - timedelta(days=1)
            
            schedule.save()
            updated_count += 1
        
        return updated_count


# Amount to words helper function
def amount_to_words(amount):
    """Convert amount to words for receipt"""
    try:
        from num2words import num2words
        return num2words(amount, lang='en').title() + " Shillings"
    except ImportError:
        return f"{amount:,.0f} TZS"