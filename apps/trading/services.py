# apps/trading/services.py - COMPLETE FIXED VERSION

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

try:
    import pdfkit
    PDFKIT_AVAILABLE = True
except ImportError:
    PDFKIT_AVAILABLE = False
    print("[PDF] pdfkit not installed")

from apps.core.models import TraderProfile, PaymentMode, LevyCategory, AuthorityProfile, TraderBusiness
from apps.core.services import NotificationService
from apps.management.models import NotificationLog
from .models import (
    Payment, DigitalReceipt, TransactionLog, Excuse
)


# ============================================
# HELPER FUNCTIONS
# ============================================

def convert_decimal_for_json(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    elif isinstance(obj, dict):
        return {k: convert_decimal_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_decimal_for_json(item) for item in obj]
    elif isinstance(obj, datetime):
        return obj.isoformat()
    return obj


def get_business_breakdown_for_receipt(payment):
    """
    Helper to get business breakdown for receipt.
    
    ✅ FIXED: Returns BOTH 'daily_levy' and 'amount' for compatibility
    """
    if not payment:
        return []
    
    businesses = []
    business_ids = set()
    
    if payment.covered_businesses:
        businesses_from_covered = TraderBusiness.objects.filter(
            id__in=payment.covered_businesses
        )
        for b in businesses_from_covered:
            if b.id not in business_ids:
                business_ids.add(b.id)
                businesses.append(b)
    
    if payment.business and payment.business.id not in business_ids:
        business_ids.add(payment.business.id)
        businesses.append(payment.business)
    
    if not businesses and payment.payment_scope == 'single' and payment.business:
        businesses = [payment.business]
    
    return [
        {
            'id': b.id,
            'name': b.business_name,
            'business_type': b.get_business_type_display(),
            'category': b.category,
            'category_display': b.get_category_display(),
            'daily_levy': float(b.fixed_daily_levy),
            'amount': float(b.fixed_daily_levy),
        }
        for b in businesses
    ]


# ============================================================================
# EMAIL SERVICE
# ============================================================================

class EmailService:
    """Email Service for sending payment confirmations"""
    
    @staticmethod
    def send_payment_confirmation(payment, receipt):
        try:
            trader = payment.trader
            user = trader.user
            
            trader_name_upper = user.full_name.upper() if user.full_name else "VALUED CUSTOMER"
            
            if payment.payment_date:
                formatted_date = payment.payment_date.strftime('%Y-%m-%dT%H:%M:%S.%f+00:00')
            else:
                formatted_date = timezone.now().strftime('%Y-%m-%dT%H:%M:%S.%f+00:00')
            
            formatted_amount = f"{int(payment.amount):,}"
            
            business_breakdown = get_business_breakdown_for_receipt(payment)
            business_details = ""
            if business_breakdown:
                business_details = "\nBUSINESS BREAKDOWN:\n"
                business_details += "─────────────────────────────────\n"
                for b in business_breakdown:
                    levy = b.get('daily_levy', b.get('amount', 0))
                    business_details += f"{b['name']} (Cat {b['category']}): {levy:,.0f} TZS\n"
                business_details += "─────────────────────────────────\n"
            
            subject = "DIGITAL MICRO-LEVY SYSTEM (DMS) - PAYMENT CONFIRMATION"
            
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
{business_details}
Payment Scope: {payment.get_payment_scope_display()}
Transaction Reference: {payment.transaction_id or 'N/A'}
Date: {formatted_date}
─────────────────────────────────

You can view your receipt in the app.

Thank you for using DMS!

Best regards,
DMS Team
"""
            
            business_html = ""
            if business_breakdown:
                business_html = """
                <div class="section">
                    <div class="section-title">BUSINESS BREAKDOWN:</div>
                    <div class="divider"></div>
                    <div class="details-box">
                """
                for b in business_breakdown:
                    levy = b.get('daily_levy', b.get('amount', 0))
                    business_html += f"""
                        <div class="detail-row">
                            <span class="detail-label">{b['name']}:</span>
                            <span class="detail-value">{levy:,.0f} TZS (Cat {b['category']})</span>
                        </div>
                    """
                business_html += """
                    </div>
                    <div class="divider"></div>
                </div>
                """
            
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
                        <span class="detail-label">Payment Scope:</span>
                        <span class="detail-value">{payment.get_payment_scope_display()}</span>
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
            
            {business_html}
            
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


# ============================================================================
# LEVYPESA SERVICE
# ============================================================================

class LevypesaService:
    """Levypesa Payment Gateway Service"""
    
    def __init__(self):
        self.base_url = settings.LEVYPESA_CONFIG.get('BASE_URL')
        self.client_id = settings.LEVYPESA_CONFIG.get('CLIENT_ID')
        self.api_key = settings.LEVYPESA_CONFIG.get('API_KEY')
        self.secret_key = settings.LEVYPESA_CONFIG.get('SECRET_KEY')
        self.callback_url = settings.LEVYPESA_CONFIG.get('CALLBACK_URL')
        self.test_mode = settings.LEVYPESA_CONFIG.get('TEST_MODE', True)
    
    def initiate_payment(self, amount, phone_number, reference):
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


# ============================================================================
# RECEIPT SERVICE - COMPLETE FIXED
# ============================================================================

class ReceiptService:
    """Complete Receipt Service - Generates receipt with business breakdown"""
    
    PRIMARY_COLOR = '#1A5F7A'
    SECONDARY_COLOR = '#E8B30F'
    
    @classmethod
    def _get_trader_name(cls, user):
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
    def _generate_qr_base64(cls, receipt_number):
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
    
    @classmethod
    def _get_receipt_context(cls, receipt):
        trader = receipt.trader
        user = trader.user
        trader_name = cls._get_trader_name(user)
        qr_base64 = cls._generate_qr_base64(receipt.receipt_number)
        generated_at = receipt.generated_at or timezone.now()
        
        business_breakdown = []
        if receipt.payment:
            business_breakdown = get_business_breakdown_for_receipt(receipt.payment)
            for b in business_breakdown:
                if 'amount' not in b:
                    b['amount'] = b.get('daily_levy', 0)
        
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
            'payment_scope': receipt.payment.payment_scope if receipt.payment else 'single',
            'payment_scope_display': receipt.payment.get_payment_scope_display() if receipt.payment else 'Single Business',
            'business_breakdown': business_breakdown,
            'business_count': len(business_breakdown),
        }
    
    @classmethod
    def _get_embedded_html_template(cls):
        return """<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=yes">
    <title>DMS Payment Receipt</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif; background: #F5F7FA; padding: 20px; display: flex; justify-content: center; align-items: center; min-height: 100vh; }
        .receipt { max-width: 500px; width: 100%; background: white; border-radius: 20px; overflow: hidden; box-shadow: 0 10px 40px rgba(0,0,0,0.1); position: relative; }
        .watermark { position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%) rotate(-45deg); opacity: 0.08; font-size: 48px; font-weight: bold; white-space: nowrap; color: #1A5F7A; pointer-events: none; z-index: 0; }
        .receipt-content { padding: 24px; position: relative; z-index: 1; }
        .header { text-align: center; margin-bottom: 20px; }
        .logo { width: 60px; height: 60px; background: #1A5F7A; border-radius: 12px; display: inline-flex; align-items: center; justify-content: center; margin-bottom: 12px; }
        .logo span { color: white; font-size: 24px; font-weight: bold; }
        .system-title { font-size: 14px; font-weight: bold; color: #1A5F7A; letter-spacing: 2px; margin-bottom: 8px; }
        .receipt-badge { font-size: 12px; font-weight: bold; color: #1A5F7A; margin-bottom: 16px; }
        .receipt-number-row { margin-bottom: 12px; }
        .receipt-number-label { font-size: 10px; color: #666; display: block; }
        .receipt-number-value { font-size: 14px; font-weight: bold; color: #1A5F7A; letter-spacing: 1px; }
        .lines-container { margin: 8px 0 20px 0; }
        .primary-line { border-top: 2px solid #1A5F7A; margin-bottom: 4px; }
        .secondary-line { border-top: 1px solid #E8B30F; }
        .payment-details { margin: 0 0 20px 0; }
        .detail-row { display: flex; align-items: baseline; margin-bottom: 12px; font-size: 13px; line-height: 1.5; }
        .detail-label { color: #212121; font-weight: 600; width: 120px; flex-shrink: 0; text-transform: uppercase; }
        .detail-value { color: #212121; font-weight: 400; flex: 1; word-break: break-word; padding-left: 8px; }
        .business-breakdown { margin: 12px 0 20px 0; background: #F8F9FA; border-radius: 8px; padding: 12px 16px; }
        .business-breakdown-title { font-size: 10px; font-weight: bold; color: #1A5F7A; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 8px; }
        .business-item { display: flex; justify-content: space-between; padding: 4px 0; font-size: 12px; border-bottom: 1px solid #f0f0f0; }
        .business-item:last-child { border-bottom: none; }
        .business-name { color: #333; }
        .business-amount { color: #1A5F7A; font-weight: 600; }
        .business-category { font-size: 10px; color: #999; }
        .qr-section { text-align: center; margin: 20px 0; }
        .qr-box { display: inline-block; padding: 10px; background: white; border-radius: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }
        .qr-box img { width: 100px; height: 100px; }
        .qr-text { font-size: 9px; color: #999; margin-top: 8px; }
        .footer { text-align: center; margin-top: 0; padding-top: 0; }
        .thank-you { font-size: 12px; font-weight: bold; color: #1A5F7A; margin-bottom: 6px; }
        .digital-note { font-size: 9px; color: #666; margin-bottom: 4px; }
        .issue-date { font-size: 8px; color: #999; margin-top: 6px; }
        .scope-badge { display: inline-block; background: #E8F0F3; color: #1A5F7A; font-size: 10px; padding: 2px 10px; border-radius: 12px; margin-left: 8px; }
        @media print { body { background: white; padding: 0; } .receipt { box-shadow: none; border-radius: 0; } .watermark { opacity: 0.15; } }
    </style>
</head>
<body>
    <div class="receipt">
        <div class="watermark">DIGITAL MICRO-LEVY SYSTEM</div>
        <div class="receipt-content">
            <div class="header">
                <div class="logo"><span>DMS</span></div>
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
                <div class="detail-row"><span class="detail-label">NAME :</span><span class="detail-value">{{ trader_name }}</span></div>
                <div class="detail-row"><span class="detail-label">PHONE :</span><span class="detail-value">{{ trader_phone }}</span></div>
                <div class="detail-row"><span class="detail-label">TRADER ID :</span><span class="detail-value">{{ trader_id }}</span></div>
                <div class="detail-row"><span class="detail-label">AMOUNT :</span><span class="detail-value">TZS {{ amount_formatted }}</span></div>
                <div class="detail-row"><span class="detail-label">SCOPE :</span><span class="detail-value">{{ payment_scope_display }} <span class="scope-badge">{{ business_count }} business(es)</span></span></div>
                <div class="detail-row"><span class="detail-label">METHOD :</span><span class="detail-value">{{ payment_method_display }}</span></div>
                <div class="detail-row"><span class="detail-label">TRANSACTION ID :</span><span class="detail-value">{{ transaction_id }}</span></div>
                <div class="detail-row"><span class="detail-label">DATE :</span><span class="detail-value">{{ date_formatted }}</span></div>
                <div class="detail-row"><span class="detail-label">STATUS :</span><span class="detail-value">COMPLETED</span></div>
            </div>
            <div class="business-breakdown">
                <div class="business-breakdown-title">📋 Business Breakdown</div>
                {% for business in business_breakdown %}
                <div class="business-item">
                    <span class="business-name">{{ business.name }} <span class="business-category">(Cat {{ business.category }})</span></span>
                    <span class="business-amount">{{ business.amount|floatformat:0 }} TZS</span>
                </div>
                {% endfor %}
                {% if business_breakdown|length == 0 %}
                <div class="business-item">
                    <span class="business-name">Single Business Payment</span>
                </div>
                {% endif %}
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
</html>"""
    
    @classmethod
    def _render_html_template(cls, receipt):
        context = cls._get_receipt_context(receipt)
        
        template_path = os.path.join(settings.MEDIA_ROOT, 'receipts/dms_receipt.html')
        
        template_content = None
        if os.path.exists(template_path):
            with open(template_path, 'r', encoding='utf-8') as f:
                template_content = f.read()
        
        if not template_content:
            template_content = cls._get_embedded_html_template()
        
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
            '{{ payment_scope_display }}': str(context.get('payment_scope_display', 'Single Business')),
            '{{ business_count }}': str(context.get('business_count', 0)),
        }
        
        for placeholder, value in placeholders.items():
            html = html.replace(placeholder, value)
        
        business_breakdown = context.get('business_breakdown', [])
        business_html = ""
        if business_breakdown:
            for b in business_breakdown:
                amount = b.get('amount', b.get('daily_levy', 0))
                business_html += f"""
                <div class="business-item">
                    <span class="business-name">{b['name']} <span class="business-category">(Cat {b['category']})</span></span>
                    <span class="business-amount">{amount:,.0f} TZS</span>
                </div>
                """
        else:
            business_html = """
                <div class="business-item">
                    <span class="business-name">Single Business Payment</span>
                </div>
            """
        
        html = html.replace('{% for business in business_breakdown %}', '')
        html = html.replace('{% endfor %}', '')
        html = html.replace('{% if business_breakdown|length == 0 %}', '')
        html = html.replace('{% endif %}', '')
        
        import re
        pattern = r'<div class="business-breakdown">.*?</div>'
        match = re.search(pattern, html, re.DOTALL)
        if match:
            old_section = match.group(0)
            new_section = f'''<div class="business-breakdown">
                <div class="business-breakdown-title">📋 Business Breakdown</div>
                {business_html}
            </div>'''
            html = html.replace(old_section, new_section)
        
        return html
    
    @classmethod
    def _generate_pdf(cls, receipt):
        buffer = BytesIO()
        width, height = A5
        
        c = canvas.Canvas(buffer, pagesize=A5)
        
        primary = HexColor('#1A5F7A')
        secondary = HexColor('#E8B30F')
        text_grey = HexColor('#666666')
        text_black = HexColor('#212121')
        
        y = height - 30
        
        logo_size = 50
        logo_x = (width / 2) - (logo_size / 2)
        c.setFillColor(primary)
        c.roundRect(logo_x, y - logo_size, logo_size, logo_size, 10, fill=1, stroke=0)
        c.setFillColor(HexColor('#FFFFFF'))
        c.setFont('Helvetica-Bold', 16)
        c.drawCentredString(width / 2, y - (logo_size / 2) - 5, "DMS")
        y -= (logo_size + 20)
        
        c.setFillColor(primary)
        c.setFont('Helvetica-Bold', 11)
        c.drawCentredString(width / 2, y, "DIGITAL MICRO-LEVY SYSTEM")
        y -= 14
        
        c.setFillColor(text_grey)
        c.setFont('Helvetica', 9)
        c.drawCentredString(width / 2, y, "OFFICIAL PAYMENT RECEIPT")
        y -= 25
        
        c.setFillColor(text_grey)
        c.setFont('Helvetica-Bold', 7)
        c.drawString(25, y, "RECEIPT NUMBER")
        y -= 14
        
        c.setFillColor(primary)
        c.setFont('Helvetica-Bold', 11)
        c.drawString(25, y, receipt.receipt_number)
        y -= 15
        
        c.setStrokeColor(primary)
        c.setLineWidth(2)
        c.line(25, y, width - 25, y)
        y -= 4
        
        c.setStrokeColor(secondary)
        c.setLineWidth(1)
        c.line(25, y, width - 25, y)
        y -= 25
        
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
            c.setFillColor(text_grey)
            c.setFont('Helvetica-Bold', 8)
            c.drawString(25, y, f"{label}:")
            
            if label == "AMOUNT":
                c.setFillColor(primary)
                c.setFont('Helvetica-Bold', 9)
            else:
                c.setFillColor(text_black)
                c.setFont('Helvetica', 8)
            
            c.drawString(115, y, value)
            y -= 16
        
        if receipt.payment:
            business_breakdown = get_business_breakdown_for_receipt(receipt.payment)
            if business_breakdown:
                y -= 6
                c.setFillColor(primary)
                c.setFont('Helvetica-Bold', 8)
                c.drawString(25, y, "BUSINESS BREAKDOWN:")
                y -= 12
                
                c.setFillColor(text_grey)
                c.setFont('Helvetica', 7)
                for b in business_breakdown:
                    levy = b.get('daily_levy', b.get('amount', 0))
                    c.drawString(30, y, f"{b['name']} (Cat {b['category']})")
                    c.drawRightString(width - 25, y, f"{levy:,.0f} TZS")
                    y -= 10
                
                y -= 6
        
        y -= 10
        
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
        
        buffer.seek(0)
        return buffer.getvalue()
    
    @classmethod
    def generate_receipt(cls, payment_id):
        try:
            payment = Payment.objects.select_related('trader', 'trader__user').get(id=payment_id)
        except Payment.DoesNotExist:
            print(f"[ReceiptService] ❌ Payment {payment_id} not found")
            return None
        
        existing_receipt = DigitalReceipt.objects.filter(payment=payment).first()
        if existing_receipt:
            print(f"[ReceiptService] ✅ Receipt already exists: {existing_receipt.receipt_number}")
            return existing_receipt
        
        try:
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
                generated_at=timezone.now(),
                payment_date=payment.payment_for_date
            )
            
            print(f"[ReceiptService] ✅ Receipt record created: {receipt_number}")
            
            try:
                qr_image = cls._generate_qr_code(receipt_number)
                if qr_image:
                    receipt.qr_code.save(f'qr_{receipt_number}.png', ContentFile(qr_image), save=False)
                    print(f"[ReceiptService] ✅ QR code generated")
            except Exception as e:
                print(f"[ReceiptService] ⚠️ QR code generation error: {e}")
            
            try:
                pdf_content = cls._generate_pdf(receipt)
                if pdf_content:
                    receipt.pdf_file.save(f'receipt_{receipt_number}.pdf', ContentFile(pdf_content), save=False)
                    print(f"[ReceiptService] ✅ PDF generated")
            except Exception as e:
                print(f"[ReceiptService] ⚠️ PDF generation error: {e}")
            
            try:
                receipt.html_template = cls._render_html_template(receipt)
                print(f"[ReceiptService] ✅ HTML template generated")
            except Exception as e:
                print(f"[ReceiptService] ⚠️ HTML template generation error: {e}")
            
            receipt.save()
            
            payment.receipt_number = receipt_number
            payment.receipt_sent = True
            payment.save(update_fields=['receipt_number', 'receipt_sent'])
            
            print(f"[ReceiptService] ✅ Receipt {receipt_number} completed")
            return receipt
            
        except Exception as e:
            print(f"[ReceiptService] ❌ Receipt generation failed: {e}")
            traceback.print_exc()
            
            try:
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
                    generated_at=timezone.now(),
                    payment_date=payment.payment_for_date
                )
                payment.receipt_number = receipt_number
                payment.receipt_sent = True
                payment.save(update_fields=['receipt_number', 'receipt_sent'])
                print(f"[ReceiptService] ✅ Basic receipt created after error: {receipt_number}")
                return receipt
            except Exception as e2:
                print(f"[ReceiptService] ❌ Even basic receipt failed: {e2}")
                return None
    
    @classmethod
    def _generate_receipt_number(cls):
        date_str = timezone.now().strftime('%Y%m%d')
        random_part = uuid.uuid4().hex[:6].upper()
        return f"DMS-{date_str}-{random_part}"
    
    @classmethod
    def generate_pdf(cls, receipt):
        return cls._generate_pdf(receipt)
    
    @classmethod
    def get_receipt_data(cls, receipt):
        user = receipt.trader.user
        trader_name = cls._get_trader_name(user)
        
        html_content = getattr(receipt, 'html_template', None)
        if not html_content:
            html_content = cls._render_html_template(receipt)
        
        business_breakdown = []
        if receipt.payment:
            business_breakdown = get_business_breakdown_for_receipt(receipt.payment)
            for b in business_breakdown:
                if 'amount' not in b:
                    b['amount'] = b.get('daily_levy', 0)
        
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
                    'payment_scope': receipt.payment.payment_scope if receipt.payment else 'single',
                    'payment_scope_display': receipt.payment.get_payment_scope_display() if receipt.payment else 'Single Business',
                    'business_breakdown': business_breakdown,
                    'business_count': len(business_breakdown),
                },
                'html': html_content
            }
        }
    
    # ============================================
    # ✅ ADDED: send_notifications - Fallback method
    # ============================================
    
    @classmethod
    def send_notifications(cls, payment_id):
        """
        Send notifications for a payment (fallback when receipt_id is not available).
        This is called from PaymentCallbackView when receipt generation fails.
        """
        try:
            payment = Payment.objects.select_related('trader', 'trader__user').get(id=payment_id)
            trader = payment.trader
            amount = payment.amount
            
            business_breakdown = get_business_breakdown_for_receipt(payment)
            business_names = [b['name'] for b in business_breakdown]
            business_names_str = ", ".join(business_names) if business_names else "your business"
            
            print(f"[NOTIFICATIONS] Sending fallback notifications for payment: {payment_id}")
            
            subject = "Payment Successful ✅"
            message = f'Your payment of {amount:,.0f} TZS for {business_names_str} has been completed successfully.'
            
            TraderNotificationService.send_notification(
                trader=trader,
                subject=subject,
                message=message,
                notification_type='success',
                action_url='/trader/dashboard'
            )
            
            print(f"[NOTIFICATIONS] Fallback notifications sent for payment: {payment_id}")
            
        except Exception as e:
            print(f"[NOTIFICATIONS] Fallback notification error: {e}")
            traceback.print_exc()
    
    # ============================================
    # send_notifications_by_receipt - Original method
    # ============================================
    
    @classmethod
    def send_notifications_by_receipt(cls, receipt_id):
        try:
            receipt = DigitalReceipt.objects.select_related(
                'payment', 'payment__trader', 'payment__trader__user'
            ).get(id=receipt_id)
            
            payment = receipt.payment
            trader = payment.trader
            receipt_number = receipt.receipt_number
            amount = payment.amount
            
            business_breakdown = get_business_breakdown_for_receipt(payment)
            business_names = [b['name'] for b in business_breakdown]
            business_names_str = ", ".join(business_names) if business_names else "your business"
            
            print(f"[NOTIFICATIONS] Sending notifications for receipt: {receipt_number}")
            
            subject = "Payment Successful ✅"
            message = f'Your payment of {amount:,.0f} TZS for {business_names_str} has been completed successfully. Receipt: {receipt_number}'
            
            TraderNotificationService.send_notification(
                trader=trader,
                subject=subject,
                message=message,
                notification_type='success',
                action_url=f'/receipt/{receipt_number}'
            )
            
            print(f"[NOTIFICATIONS] All notifications sent for receipt: {receipt_number}")
            
        except Exception as e:
            print(f"[NOTIFICATIONS] Error: {e}")
            traceback.print_exc()


# ============================================================================
# TRADER NOTIFICATION SERVICE
# ============================================================================

class TraderNotificationService:
    """
    Service for sending notifications to traders via ALL 3 channels:
    SMS, Email, In-App
    """
    
    @staticmethod
    def send_notification(trader, subject, message, notification_type='info', action_url=None):
        if not trader:
            return {'sms_sent': False, 'email_sent': False, 'in_app_sent': False}
        
        user = trader.user
        sent_time = timezone.now()
        result = {'sms_sent': False, 'email_sent': False, 'in_app_sent': False}
        
        if user.phone_number:
            try:
                sms_message = message[:160]
                NotificationService.send_sms(user.phone_number, sms_message, recipient=user)
                
                NotificationLog.objects.create(
                    recipient_type='trader',
                    recipient_id=trader.id,
                    recipient_phone=user.phone_number,
                    channel='sms',
                    subject=subject[:100],
                    message=message,
                    status='sent',
                    sent_at=sent_time,
                    notification_type=notification_type,
                    action_url=action_url,
                    is_read=True
                )
                result['sms_sent'] = True
                print(f"[SMS] Sent to {user.phone_number}")
            except Exception as e:
                print(f"[SMS] Error: {e}")
                NotificationLog.objects.create(
                    recipient_type='trader',
                    recipient_id=trader.id,
                    recipient_phone=user.phone_number,
                    channel='sms',
                    subject=subject[:100],
                    message=message,
                    status='failed',
                    error_message=str(e),
                    notification_type=notification_type
                )
        
        if user.email:
            try:
                payment = Payment.objects.filter(trader=trader).order_by('-id').first()
                receipt = DigitalReceipt.objects.filter(trader=trader).order_by('-generated_at').first()
                
                if payment and receipt:
                    business_breakdown = get_business_breakdown_for_receipt(payment)
                    if business_breakdown:
                        business_info = "\n\nBusinesses Paid:\n"
                        for b in business_breakdown:
                            business_info += f"  - {b['name']}: {b.get('daily_levy', b.get('amount', 0)):,.0f} TZS (Cat {b['category']})\n"
                        message_with_business = message + business_info
                    else:
                        message_with_business = message
                    
                    EmailService.send_payment_confirmation(payment, receipt)
                else:
                    NotificationService.send_email(
                        to_email=user.email,
                        subject=f"DMS: {subject}",
                        plain_message=f"""
DMS Notification
─────────────────

{message}

─────────────────
DMS Team
"""
                    )
                
                NotificationLog.objects.create(
                    recipient_type='trader',
                    recipient_id=trader.id,
                    recipient_email=user.email,
                    channel='email',
                    subject=subject,
                    message=message,
                    status='sent',
                    sent_at=sent_time,
                    notification_type=notification_type,
                    action_url=action_url,
                    is_read=True
                )
                result['email_sent'] = True
                print(f"[EMAIL] Sent to {user.email}")
            except Exception as e:
                print(f"[EMAIL] Error: {e}")
                NotificationLog.objects.create(
                    recipient_type='trader',
                    recipient_id=trader.id,
                    recipient_email=user.email,
                    channel='email',
                    subject=subject,
                    message=message,
                    status='failed',
                    error_message=str(e),
                    notification_type=notification_type
                )
        
        try:
            NotificationLog.objects.create(
                recipient_type='trader',
                recipient_id=trader.id,
                channel='in_app',
                subject=subject,
                message=message,
                status='sent',
                sent_at=sent_time,
                is_read=False,
                notification_type=notification_type,
                action_url=action_url
            )
            result['in_app_sent'] = True
            print(f"[IN-APP] Sent to trader {trader.id}")
        except Exception as e:
            print(f"[IN-APP] Error: {e}")
        
        return result
    
    @staticmethod
    def send_bulk_notification(traders, subject, message, notification_type='info', action_url=None):
        results = {
            'total': len(traders),
            'sms_sent': 0,
            'email_sent': 0,
            'in_app_sent': 0
        }
        
        for trader in traders:
            result = TraderNotificationService.send_notification(
                trader=trader,
                subject=subject,
                message=message,
                notification_type=notification_type,
                action_url=action_url
            )
            if result['sms_sent']:
                results['sms_sent'] += 1
            if result['email_sent']:
                results['email_sent'] += 1
            if result['in_app_sent']:
                results['in_app_sent'] += 1
        
        return results