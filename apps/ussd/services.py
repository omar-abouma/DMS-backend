import re
from decimal import Decimal
from django.utils import timezone
from django.db import models  # ADDED - Fix for models.Sum
from django.contrib.auth.hashers import check_password, make_password

from apps.core.models import User, TraderProfile
# FIXED: Import from apps.core.services (NOT apps.core.id_services)
from apps.core.services import AuthService, OTPService
from apps.trading.models import Payment, Declaration
from apps.trading.services import GoldenRuleService, DeclarationService
from apps.engagement.models import Appeal, News
from .menu import MAIN_MENU_UNAUTH
from .models import USSDSession, USSDLog


class USSDSessionService:
    """Service for managing USSD sessions"""
    
    @staticmethod
    def get_or_create_session(session_id, phone_number):
        """Get existing session or create new one"""
        try:
            session = USSDSession.objects.get(session_id=session_id)
            # Update phone number if changed
            if session.phone_number != phone_number:
                session.phone_number = phone_number
                session.save()
            return session
        except USSDSession.DoesNotExist:
            return USSDSession.objects.create(
                session_id=session_id,
                phone_number=phone_number,
                current_menu='welcome'
            )
    
    @staticmethod
    def update_session(session_id, data):
        """Update session data"""
        USSDSession.objects.filter(session_id=session_id).update(**data)
        return USSDSession.objects.get(session_id=session_id)
    
    @staticmethod
    def clear_session(session_id):
        """Clear session data"""
        USSDSession.objects.filter(session_id=session_id).delete()
    
    @staticmethod
    def log_request(session_id, phone_number, request_text, response_text, user_id=None):
        """Log USSD request and response"""
        USSDLog.objects.create(
            session_id=session_id,
            phone_number=phone_number,
            request_text=request_text,
            response_text=response_text,
            user_id=user_id
        )


class USSDMenuService:
    """Service for processing USSD menu navigation"""
    
    @staticmethod
    def process_input(session, user_input, menu_config=MAIN_MENU_UNAUTH):
        """Process user input and return next menu response"""
        current_menu = session.current_menu
        menu = menu_config.get(current_menu, menu_config.get('welcome'))
        
        # Handle back navigation
        if user_input == '0' and '0' in menu.get('next', {}):
            next_menu_key = menu['next']['0']
            if next_menu_key == 'welcome':
                # Clear session data on back to main menu
                session.data = {}
                session.user_id = None
                session.save()
            session.current_menu = next_menu_key
            session.save()
            return USSDMenuService.get_menu_text(next_menu_key, session, menu_config)
        
        # Handle option selection
        if 'next' in menu:
            next_menu = menu['next']
            
            # Check if next is a dictionary (menu with options)
            if isinstance(next_menu, dict):
                if user_input in next_menu:
                    next_menu_key = next_menu[user_input]
                    
                    # Check if this is a data collection step
                    if 'save_as' in menu:
                        field_name = menu['save_as']
                        session.data[field_name] = user_input
                        
                        # Map option values if options exist
                        if 'options' in menu and user_input in menu['options']:
                            session.data[field_name] = menu['options'][user_input]
                        session.save()
                    
                    # Check if this is processing step (login)
                    if next_menu_key == 'login_processing':
                        return USSDMenuService.process_login(session, menu_config)
                    
                    session.current_menu = next_menu_key
                    session.save()
                    return USSDMenuService.get_menu_text(next_menu_key, session, menu_config)
                else:
                    # Invalid option
                    return USSDMenuService.get_menu_text('error', session, menu_config)
            
            # If next is a string (single path)
            elif isinstance(next_menu, str):
                if 'save_as' in menu:
                    session.data[menu['save_as']] = user_input
                    session.save()
                
                # Check if this is registration completion
                if next_menu == 'register_complete':
                    return USSDMenuService.process_registration(session, menu_config)
                
                # Check if this is declaration confirmation
                if next_menu == 'declare_complete':
                    return USSDMenuService.process_declaration(session, menu_config)
                
                # Check if this is payment
                if next_menu == 'pay_result':
                    return USSDMenuService.process_payment(session, menu_config)
                
                # Check if this is appeal submission
                if next_menu == 'submit_appeal_result':
                    return USSDMenuService.process_appeal(session, menu_config)
                
                # Check if this is PIN change
                if next_menu == 'change_pin_result':
                    return USSDMenuService.process_pin_change(session, menu_config)
                
                session.current_menu = next_menu
                session.save()
                return USSDMenuService.get_menu_text(next_menu, session, menu_config)
        
        # Default case - show current menu
        return USSDMenuService.get_menu_text(current_menu, session, menu_config)
    
    @staticmethod
    def get_menu_text(menu_key, session, menu_config):
        """Get formatted menu text with data substitution"""
        menu = menu_config.get(menu_key, menu_config.get('error'))
        text = menu['text']
        
        # Substitute variables
        for key, value in session.data.items():
            text = text.replace(f'{{{key}}}', str(value))
        
        # Add user-specific data
        if session.user_id:
            try:
                trader = TraderProfile.objects.get(user_id=session.user_id)
                text = text.replace('{trader_id}', trader.trader_id_code)
                text = text.replace('{name}', trader.user.full_name)
                text = text.replace('{category}', trader.category)
            except TraderProfile.DoesNotExist:
                pass
        
        # Add payment status
        if '{status}' in text and session.user_id:
            try:
                trader = TraderProfile.objects.get(user_id=session.user_id)
                current_month = timezone.now().month
                current_year = timezone.now().year
                declaration = Declaration.objects.filter(
                    trader=trader,
                    month=current_month,
                    year=current_year
                ).first()
                
                if declaration and declaration.payment_status == 'paid':
                    status = 'PAID - Current month levy paid'
                elif declaration:
                    status = f'PENDING - Due: {declaration.calculated_levy:,.0f} TZS'
                else:
                    status = 'NOT DECLARED - Please declare sales first'
                text = text.replace('{status}', status)
            except:
                text = text.replace('{status}', 'Unable to retrieve status')
        
        # Add balance
        if '{balance}' in text and session.user_id:
            try:
                trader = TraderProfile.objects.get(user_id=session.user_id)
                payments = Payment.objects.filter(
                    trader=trader,
                    status='completed'
                ).aggregate(total=models.Sum('amount'))['total'] or 0
                text = text.replace('{balance}', f"{payments:,.0f}")
            except:
                text = text.replace('{balance}', '0')
        
        # Add news list
        if '{news_list}' in text:
            news_items = News.objects.filter(is_published=True)[:5]
            news_text = '\n'.join([f"{i+1}. {n.title[:30]}" for i, n in enumerate(news_items)]) or 'No news'
            text = text.replace('{news_list}', news_text)
        
        # Add announcements list
        if '{announcements_list}' in text:
            announcements = News.objects.filter(is_published=True, category__name='Announcement')[:5]
            ann_text = '\n'.join([f"{i+1}. {a.title[:30]}" for i, a in enumerate(announcements)]) or 'No announcements'
            text = text.replace('{announcements_list}', ann_text)
        
        # Add appeals list
        if '{appeals_list}' in text and session.user_id:
            try:
                trader = TraderProfile.objects.get(user_id=session.user_id)
                appeals = Appeal.objects.filter(trader=trader)[:5]
                appeal_text = '\n'.join([f"{i+1}. #{a.id} - {a.get_status_display()}" for i, a in enumerate(appeals)]) or 'No appeals'
                text = text.replace('{appeals_list}', appeal_text)
            except:
                text = text.replace('{appeals_list}', 'No appeals')
        
        # Add amount due
        if '{amount_due}' in text and session.user_id:
            try:
                trader = TraderProfile.objects.get(user_id=session.user_id)
                current_month = timezone.now().month
                current_year = timezone.now().year
                declaration = Declaration.objects.filter(
                    trader=trader,
                    month=current_month,
                    year=current_year
                ).first()
                
                if declaration:
                    amount = declaration.calculated_levy
                else:
                    amount = 0
                text = text.replace('{amount_due}', f"{amount:,.0f}")
            except:
                text = text.replace('{amount_due}', '0')
        
        # Add appeal type display
        if '{type}' in text and 'appeal_type' in session.data:
            type_map = {
                '1': 'Wrong Levy Amount', '2': 'Wrong Penalty', '3': 'Payment Not Recorded',
                '4': 'Duplicate Payment', '5': 'Wrong Category', '6': 'Harassment', '7': 'Other'
            }
            text = text.replace('{type}', type_map.get(session.data.get('appeal_type', ''), 'Unknown'))
        
        return text, menu['is_end']
    
    @staticmethod
    def process_login(session, menu_config):
        """Process user login"""
        pin = session.data.get('pin', '')
        
        try:
            user = User.objects.get(phone_number=session.phone_number, user_type='trader')
            
            if AuthService.verify_pin(user, pin):
                session.user_id = user.id
                session.current_menu = 'main_menu_authenticated'
                session.save()
                
                # Send login notification
                text = f"Login successful! Welcome back {user.full_name}.\n"
                text += USSDMenuService.get_menu_text('main_menu_authenticated', session, menu_config)[0]
                return text, False
            else:
                session.data = {}
                session.save()
                return "Invalid PIN. Please try again.\n0. Main Menu", True
        except User.DoesNotExist:
            session.data = {}
            session.save()
            return "User not found. Please register first.\n0. Main Menu", True
    
    @staticmethod
    def process_registration(session, menu_config):
        """Process trader registration"""
        data = session.data
        
        # Validate PIN match
        if data.get('pin') != data.get('confirm_pin'):
            session.data = {}
            session.save()
            return "PINs do not match. Registration cancelled.\n0. Main Menu", True
        
        # Prepare registration data
        registration_data = {
            'full_name': data.get('full_name', ''),
            'phone_number': data.get('phone_number', session.phone_number),
            'business_type': data.get('business_type', 'other'),
            'physical_setup': data.get('physical_setup', 'makeshift'),
            'estimated_sales': Decimal(data.get('estimated_sales', 0)),
            'location': data.get('location', ''),
            'pin': data.get('pin', ''),
            'confirm_pin': data.get('confirm_pin', '')
        }
        
        try:
            trader = AuthService.register_trader(registration_data, registration_method='ussd')
            
            # Clear session data but keep user logged in
            session.user_id = trader.user.id
            session.data = {}
            session.current_menu = 'main_menu_authenticated'
            session.save()
            
            # Format success message
            daily_levy = AuthService.get_daily_minimum(trader.category)
            text = f"Registration successful!\nTrader ID: {trader.trader_id_code}\nCategory: {trader.category}\nDaily Levy: {daily_levy} TZS\nPIN: {data.get('pin')}\n\nKeep your PIN safe!\n0. Main Menu"
            return text, True
        except Exception as e:
            session.data = {}
            session.save()
            return f"Registration failed: {str(e)}\n0. Main Menu", True
    
    @staticmethod
    def process_declaration(session, menu_config):
        """Process monthly declaration"""
        if not session.user_id:
            return "Session expired. Please login again.\n0. Main Menu", True
        
        try:
            trader = TraderProfile.objects.get(user_id=session.user_id)
            
            declared_sales = Decimal(session.data.get('declared_sales', 0))
            current_month = timezone.now().month
            current_year = timezone.now().year
            days_in_month = 30
            
            # Check if already declared
            existing = Declaration.objects.filter(
                trader=trader,
                month=current_month,
                year=current_year
            ).first()
            
            if existing:
                return f"Declaration already submitted for this month.\nLevy due: {existing.calculated_levy:,.0f} TZS\n0. Main Menu", True
            
            # Calculate levy
            levy_result = GoldenRuleService.calculate_levy(
                trader.category,
                declared_sales,
                days_in_month
            )
            
            # Save declaration
            declaration = Declaration.objects.create(
                trader=trader,
                month=current_month,
                year=current_year,
                days_in_month=days_in_month,
                declared_sales=declared_sales,
                calculated_percentage=levy_result['percentage'],
                calculated_minimum=levy_result['minimum'],
                calculated_levy=levy_result['final_levy'],
                rule_applied=levy_result['rule_applied'],
                payment_status='pending'
            )
            
            session.data['declared'] = True
            session.save()
            
            daily_amount = levy_result['final_levy'] / days_in_month
            if trader.payment_mode == 'daily':
                amount_text = f"{daily_amount:,.0f} TZS every day"
            else:
                amount_text = f"{levy_result['final_levy']:,.0f} TZS"
            
            text = f"Declaration successful!\nYour levy is {amount_text}\nRule applied: {levy_result['rule_applied'].upper()}\nPay via main menu.\n0. Main Menu"
            return text, True
        except Exception as e:
            return f"Declaration failed: {str(e)}\n0. Main Menu", True
    
    @staticmethod
    def process_payment(session, menu_config):
        """Process payment"""
        if not session.user_id:
            return "Session expired. Please login again.\n0. Main Menu", True
        
        try:
            trader = TraderProfile.objects.get(user_id=session.user_id)
            amount = Decimal(session.data.get('payment_amount', 0))
            method = session.data.get('payment_method', '1')
            
            method_map = {'1': 'Levypesa', '2': 'Airtel Money', '3': 'M-Pesa'}
            method_name = method_map.get(method, 'Levypesa')
            
            # Generate reference
            from datetime import datetime
            reference = f"USSDPAY_{trader.trader_id_code}_{int(datetime.now().timestamp())}"
            
            # Create payment record
            payment = Payment.objects.create(
                trader=trader,
                amount=amount,
                reference=reference,
                status='pending',
                payment_method='levypesa'
            )
            
            # Update payment status (simulate success for USSD)
            payment.status = 'completed'
            payment.save()
            
            receipt_number = f"USSD-{payment.id}-{timezone.now().strftime('%Y%m%d')}"
            
            text = f"Payment {amount:,.0f} TZS via {method_name} successful!\nReceipt: {receipt_number}\n0. Main Menu"
            return text, True
        except Exception as e:
            return f"Payment failed: {str(e)}\n0. Main Menu", True
    
    @staticmethod
    def process_appeal(session, menu_config):
        """Process appeal submission"""
        if not session.user_id:
            return "Session expired. Please login again.\n0. Main Menu", True
        
        try:
            trader = TraderProfile.objects.get(user_id=session.user_id)
            
            type_map = {
                '1': 'wrong_levy', '2': 'wrong_penalty', '3': 'payment_not_recorded',
                '4': 'duplicate_payment', '5': 'wrong_category', '6': 'harassment', '7': 'other'
            }
            appeal_type = type_map.get(session.data.get('appeal_type', '7'), 'other')
            reason = session.data.get('appeal_reason', '')
            
            appeal = Appeal.objects.create(
                trader=trader,
                appeal_type=appeal_type,
                written_reason=reason,
                status='pending'
            )
            
            session.data.pop('appeal_type', None)
            session.data.pop('appeal_reason', None)
            session.save()
            
            text = f"Appeal #{appeal.id} submitted!\nYou will be notified via SMS.\n0. Main Menu"
            return text, True
        except Exception as e:
            return f"Appeal submission failed: {str(e)}\n0. Main Menu", True
    
    @staticmethod
    def process_pin_change(session, menu_config):
        """Process PIN change"""
        if not session.user_id:
            return "Session expired. Please login again.\n0. Main Menu", True
        
        try:
            user = User.objects.get(id=session.user_id)
            current_pin = session.data.get('current_pin', '')
            new_pin = session.data.get('new_pin', '')
            confirm_pin = session.data.get('confirm_pin', '')
            
            if not AuthService.verify_pin(user, current_pin):
                return "Current PIN is incorrect.\n0. Main Menu", True
            
            if new_pin != confirm_pin:
                return "New PINs do not match.\n0. Main Menu", True
            
            if len(new_pin) != 4 or not new_pin.isdigit():
                return "PIN must be 4 digits.\n0. Main Menu", True
            
            user.password = make_password(new_pin)
            user.save()
            
            session.data = {}
            session.save()
            
            return "PIN changed successfully!\n0. Main Menu", True
        except Exception as e:
            return f"PIN change failed: {str(e)}\n0. Main Menu", True