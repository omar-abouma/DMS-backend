# apps/ussd/services.py - COMPLETE FIXED VERSION
# PURE FIXED LEVY SYSTEM - NO DECLARATION

import re
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from django.utils import timezone
from django.db.models import Sum
from django.conf import settings

from apps.core.models import TraderProfile, User, AuthorityProfile
from apps.core.services import NotificationService, OTPService
from apps.trading.models import Payment, Excuse
from apps.trading.services import LevypesaService, ReceiptService

from apps.engagement.models import Appeal


class USSDService:
    """
    USSD Service - Handles USSD session logic for traders.
    No Declarations - Pure Fixed Levy System.
    """
    
    # Session storage (in production, use Redis or database)
    _sessions = {}
    
    # USSD Menu States
    MAIN_MENU = 'main'
    CHECK_BALANCE = 'check_balance'
    PAY_LEVY = 'pay_levy'
    PAY_AMOUNT = 'pay_amount'
    PAY_CONFIRM = 'pay_confirm'
    PAY_PIN = 'pay_pin'
    PAYMENT_HISTORY = 'payment_history'
    EXCUSE_REQUEST = 'excuse_request'
    EXCUSE_REASON = 'excuse_reason'
    EXCUSE_TYPE = 'excuse_type'
    EXCUSE_CONFIRM = 'excuse_confirm'
    CHECK_EXCUSE_STATUS = 'check_excuse_status'
    LANGUAGE = 'language'
    HELP = 'help'
    LOGIN = 'login'
    LOGIN_PIN = 'login_pin'
    REGISTER = 'register'
    REGISTER_NAME = 'register_name'
    REGISTER_BUSINESS = 'register_business'
    REGISTER_SALES = 'register_sales'
    REGISTER_LOCATION = 'register_location'
    REGISTER_PIN = 'register_pin'
    REGISTER_CONFIRM = 'register_confirm'
    
    @classmethod
    def get_session(cls, session_id):
        """Get or create session data"""
        if session_id not in cls._sessions:
            cls._sessions[session_id] = {
                'state': cls.MAIN_MENU,
                'phone_number': None,
                'trader': None,
                'data': {},
                'language': 'sw',  # Default to Swahili
                'authenticated': False,
                'created_at': timezone.now()
            }
        return cls._sessions[session_id]
    
    @classmethod
    def clear_session(cls, session_id):
        """Clear session data"""
        if session_id in cls._sessions:
            del cls._sessions[session_id]
    
    @classmethod
    def process_session(cls, session_id, phone_number, text):
        """
        Process USSD session and return response.
        """
        # Get or create session
        session = cls.get_session(session_id)
        session['phone_number'] = phone_number
        
        # Get trader if exists
        trader = cls.get_trader_by_phone(phone_number)
        if trader:
            session['trader'] = trader
            session['authenticated'] = True
        
        # Parse text input
        if text == '':
            # First visit - show welcome
            return cls.show_welcome(session)
        
        # Split text by * to get menu path
        inputs = text.split('*')
        
        # Get current state based on input depth
        current_state = cls.get_state_from_inputs(inputs, session)
        session['state'] = current_state
        
        # Process based on state
        response = cls.process_state(session, inputs)
        
        return response
    
    @classmethod
    def get_state_from_inputs(cls, inputs, session):
        """Determine current state based on input depth and session state"""
        if len(inputs) == 1:
            # First level input
            user_input = inputs[0]
            if user_input == '1':
                return cls.CHECK_BALANCE
            elif user_input == '2':
                return cls.PAY_LEVY
            elif user_input == '3':
                return cls.PAYMENT_HISTORY
            elif user_input == '4':
                return cls.EXCUSE_REQUEST
            elif user_input == '5':
                return cls.CHECK_EXCUSE_STATUS
            elif user_input == '6':
                return cls.HELP
            elif user_input == '7':
                return cls.LANGUAGE
            elif user_input == '8':
                # Logout
                cls.clear_session(session.get('id', 'unknown'))
                return cls.MAIN_MENU
            else:
                return cls.MAIN_MENU
        
        elif len(inputs) == 2:
            # Second level input
            user_input = inputs[1]
            if session.get('state') == cls.PAY_LEVY:
                return cls.PAY_AMOUNT
            elif session.get('state') == cls.EXCUSE_REQUEST:
                return cls.EXCUSE_TYPE
            elif session.get('state') == cls.REGISTER:
                return cls.REGISTER_NAME
        
        elif len(inputs) == 3:
            # Third level input
            if session.get('state') == cls.PAY_AMOUNT:
                return cls.PAY_CONFIRM
            elif session.get('state') == cls.EXCUSE_TYPE:
                return cls.EXCUSE_REASON
        
        elif len(inputs) == 4:
            # Fourth level input
            if session.get('state') == cls.PAY_CONFIRM:
                return cls.PAY_PIN
            elif session.get('state') == cls.EXCUSE_REASON:
                return cls.EXCUSE_CONFIRM
        
        return session.get('state', cls.MAIN_MENU)
    
    @classmethod
    def process_state(cls, session, inputs):
        """Process current state"""
        state = session.get('state', cls.MAIN_MENU)
        
        if state == cls.MAIN_MENU:
            return cls.show_main_menu(session)
        
        elif state == cls.CHECK_BALANCE:
            return cls.show_balance(session)
        
        elif state == cls.PAY_LEVY:
            return cls.show_pay_menu(session, inputs)
        
        elif state == cls.PAY_AMOUNT:
            return cls.process_pay_amount(session, inputs)
        
        elif state == cls.PAY_CONFIRM:
            return cls.process_pay_confirm(session, inputs)
        
        elif state == cls.PAY_PIN:
            return cls.process_pay_pin(session, inputs)
        
        elif state == cls.PAYMENT_HISTORY:
            return cls.show_payment_history(session)
        
        elif state == cls.EXCUSE_REQUEST:
            return cls.show_excuse_menu(session, inputs)
        
        elif state == cls.EXCUSE_TYPE:
            return cls.process_excuse_type(session, inputs)
        
        elif state == cls.EXCUSE_REASON:
            return cls.process_excuse_reason(session, inputs)
        
        elif state == cls.EXCUSE_CONFIRM:
            return cls.process_excuse_confirm(session, inputs)
        
        elif state == cls.CHECK_EXCUSE_STATUS:
            return cls.show_excuse_status(session)
        
        elif state == cls.LANGUAGE:
            return cls.process_language(session, inputs)
        
        elif state == cls.HELP:
            return cls.show_help(session)
        
        elif state == cls.LOGIN:
            return cls.show_login(session, inputs)
        
        elif state == cls.LOGIN_PIN:
            return cls.process_login_pin(session, inputs)
        
        elif state == cls.REGISTER:
            return cls.show_register(session, inputs)
        
        elif state == cls.REGISTER_NAME:
            return cls.process_register_name(session, inputs)
        
        elif state == cls.REGISTER_BUSINESS:
            return cls.process_register_business(session, inputs)
        
        elif state == cls.REGISTER_SALES:
            return cls.process_register_sales(session, inputs)
        
        elif state == cls.REGISTER_LOCATION:
            return cls.process_register_location(session, inputs)
        
        elif state == cls.REGISTER_PIN:
            return cls.process_register_pin(session, inputs)
        
        elif state == cls.REGISTER_CONFIRM:
            return cls.process_register_confirm(session, inputs)
        
        else:
            return cls.show_main_menu(session)
    
    # ============================================
    # LANGUAGE & TRANSLATIONS
    # ============================================
    
    @classmethod
    def get_lang(cls, session):
        """Get session language"""
        return session.get('language', 'sw')
    
    @classmethod
    def t(cls, key, session, **kwargs):
        """Translate text based on session language"""
        lang = cls.get_lang(session)
        
        translations = {
            'sw': {
                'welcome': "Karibu DMS!",
                'main_menu': "Chagua huduma:\n1. Angalia Salio\n2. Lipa Ushuru\n3. Historia ya Malipo\n4. Omba Msamaha\n5. Angalia Msamaha\n6. Msaada\n7. Badilisha Lugha\n8. Toka",
                'select_option': "Chagua:",
                'back': "0. Rudi",
                'main': "0. Mwanzo",
                'exit': "99. Toka",
                'balance': "Salio lako: {amount} TZS\nSiku za mwezi: {days_paid}/{days_in_month}\nHali: {status}",
                'pay': "Ingiza kiasi cha kulipa (TZS):",
                'pay_confirm': "Thibitisha malipo ya {amount} TZS?\n1. Ndiyo\n2. Hapana",
                'pay_pin': "Ingiza PIN yako (namba 4):",
                'pay_success': "Malipo ya {amount} TZS yamekamilika!\nNambari ya Stakabadhi: {receipt}",
                'pay_failed': "Malipo yameshindwa. Tafadhali jaribu tena.",
                'history': "Historia ya Malipo:\n{history}",
                'history_empty': "Huna historia ya malipo.",
                'excuse_menu': "Chagua aina ya msamaha:\n1. Ugonjwa\n2. Dharura ya Familia\n3. Safari\n4. Sikukuu\n5. Nyingine",
                'excuse_reason': "Andika sababu ya msamaha (herufi 10+):",
                'excuse_confirm': "Thibitisha msamaha wa {type}?\nSababu: {reason}\n1. Ndiyo\n2. Hapana",
                'excuse_success': "Ombi lako la msamaha limewasilishwa. Utapata arifa.",
                'excuse_status': "Hali ya msamaha:\n{statuses}",
                'excuse_empty': "Huna ombi la msamaha.",
                'help': "Msaada:\n1. Malipo ya kila siku\n2. Kuomba msamaha\n3. Kuangalia salio\n4. Wasiliana nasi\n5. Rudi",
                'help_payment': "Lipa ushuru wako wa kila siku kwa kuchagua 2 kwenye menu kuu.",
                'help_excuse': "Omba msamaha ikiwa huna uwezo wa kulipa kwa siku.",
                'help_balance': "Angalia salio lako na hali ya mwezi.",
                'help_contact': "Wasiliana nasi: 0800-123-456",
                'language_changed': "Lugha imebadilishwa. Choose language:\n1. Kiswahili\n2. English",
                'lang_sw': "Lugha imebadilishwa kuwa Kiswahili.",
                'lang_en': "Language changed to English.",
                'invalid': "Chaguo si sahihi. Tafadhali jaribu tena.",
                'goodbye': "Asante kwa kutumia DMS! Kwaheri.",
                'pin_invalid': "PIN si sahihi. Tafadhali jaribu tena.",
                'no_trader': "Haujasajiliwa kama mfanyabiashara. Tafadhali wasiliana na mamlaka.",
                'login': "Karibu tena! Ingiza PIN yako:",
                'login_success': "Kuingia kumefanikiwa!",
                'register': "Karibu! Jisajili kwa DMS.\nIngiza jina lako kamili:",
                'register_name': "Ingiza jina lako kamili:",
                'register_business': "Aina ya biashara:\n1. Rejareja\n2. Jumla\n3. Machicha\n4. Nyingine",
                'register_sales': "Kadiria mauzo yako kwa mwezi (TZS):",
                'register_location': "Eneo la biashara lako:",
                'register_pin': "Weka PIN yako (namba 4):",
                'register_confirm': "Thibitisha usajili wako?\nJina: {name}\nBiashara: {business}\nEneo: {location}\n1. Ndiyo\n2. Hapana",
                'register_success': "Usajili umekamilika!\nID yako: {trader_id}\nKategoria: {category}\nUshuru: {daily_levy} TZS/siku"
            },
            'en': {
                'welcome': "Welcome to DMS!",
                'main_menu': "Choose service:\n1. Check Balance\n2. Pay Levy\n3. Payment History\n4. Request Excuse\n5. Check Excuse\n6. Help\n7. Change Language\n8. Logout",
                'select_option': "Select:",
                'back': "0. Back",
                'main': "0. Main",
                'exit': "99. Exit",
                'balance': "Your balance: {amount} TZS\nDays of month: {days_paid}/{days_in_month}\nStatus: {status}",
                'pay': "Enter amount to pay (TZS):",
                'pay_confirm': "Confirm payment of {amount} TZS?\n1. Yes\n2. No",
                'pay_pin': "Enter your PIN (4 digits):",
                'pay_success': "Payment of {amount} TZS completed!\nReceipt: {receipt}",
                'pay_failed': "Payment failed. Please try again.",
                'history': "Payment History:\n{history}",
                'history_empty': "You have no payment history.",
                'excuse_menu': "Select excuse type:\n1. Sickness\n2. Family Emergency\n3. Travel\n4. Holiday\n5. Other",
                'excuse_reason': "Enter reason for excuse (10+ characters):",
                'excuse_confirm': "Confirm {type} excuse?\nReason: {reason}\n1. Yes\n2. No",
                'excuse_success': "Your excuse request has been submitted. You will receive notification.",
                'excuse_status': "Excuse status:\n{statuses}",
                'excuse_empty': "You have no excuse requests.",
                'help': "Help:\n1. Daily payments\n2. Request excuse\n3. Check balance\n4. Contact us\n5. Back",
                'help_payment': "Pay your daily levy by selecting 2 from main menu.",
                'help_excuse': "Request excuse if you can't pay for a day.",
                'help_balance': "Check your balance and monthly status.",
                'help_contact': "Contact us: 0800-123-456",
                'language_changed': "Lugha imebadilishwa. Choose language:\n1. Kiswahili\n2. English",
                'lang_sw': "Language changed to Swahili.",
                'lang_en': "Language changed to English.",
                'invalid': "Invalid option. Please try again.",
                'goodbye': "Thank you for using DMS! Goodbye.",
                'pin_invalid': "Invalid PIN. Please try again.",
                'no_trader': "You are not registered as a trader. Please contact authority.",
                'login': "Welcome back! Enter your PIN:",
                'login_success': "Login successful!",
                'register': "Welcome! Register for DMS.\nEnter your full name:",
                'register_name': "Enter your full name:",
                'register_business': "Business type:\n1. Retail\n2. Wholesale\n3. Machicha\n4. Other",
                'register_sales': "Estimate your monthly sales (TZS):",
                'register_location': "Your business location:",
                'register_pin': "Set your PIN (4 digits):",
                'register_confirm': "Confirm your registration?\nName: {name}\nBusiness: {business}\nLocation: {location}\n1. Yes\n2. No",
                'register_success': "Registration complete!\nID: {trader_id}\nCategory: {category}\nLevy: {daily_levy} TZS/day"
            }
        }
        
        text = translations.get(lang, translations['sw']).get(key, key)
        if kwargs:
            text = text.format(**kwargs)
        return text
    
    # ============================================
    # DISPLAY METHODS
    # ============================================
    
    @classmethod
    def show_welcome(cls, session):
        """Show welcome message"""
        lang = cls.get_lang(session)
        
        # Check if trader is registered
        trader = session.get('trader')
        if trader:
            welcome = cls.t('welcome', session)
            menu = cls.t('main_menu', session)
            return cls.respond(f"{welcome}\n{menu}", session)
        else:
            # New user - show registration/login
            return cls.respond(
                cls.t('welcome', session) + "\n" +
                "1. Login\n" +
                "2. Register\n" +
                "0. Exit",
                session
            )
    
    @classmethod
    def show_main_menu(cls, session):
        """Show main menu"""
        trader = session.get('trader')
        if not trader:
            return cls.respond(
                "1. Login\n2. Register\n0. Exit",
                session
            )
        
        menu = cls.t('main_menu', session)
        return cls.respond(menu, session)
    
    @classmethod
    def show_balance(cls, session):
        """Show trader balance"""
        trader = session.get('trader')
        if not trader:
            return cls.respond(cls.t('no_trader', session) + "\n" + cls.t('main_menu', session), session)
        
        today = timezone.now().date()
        month_start = today.replace(day=1)
        
        # ✅ FIXED: Use Payment model - no Declaration
        days_paid = Payment.objects.filter(
            trader=trader,
            status='completed',
            payment_for_date__gte=month_start,
            payment_for_date__lte=today
        ).count()
        
        days_excused = Excuse.objects.filter(
            trader=trader,
            status__in=['approved', 'auto_approved'],
            excuse_date__gte=month_start,
            excuse_date__lte=today
        ).count()
        
        days_in_month = 30
        total_covered = days_paid + days_excused
        
        if total_covered >= days_in_month:
            status_text = "Imekamilika ✓"
        elif total_covered > 0:
            status_text = f"Sehemu ({total_covered}/{days_in_month})"
        else:
            status_text = "Inasubiri"
        
        amount_paid = Payment.objects.filter(
            trader=trader,
            status='completed',
            payment_for_date__gte=month_start,
            payment_for_date__lte=today
        ).aggregate(total=Sum('amount'))['total'] or 0
        
        response = cls.t('balance', session, 
            amount=f"{int(amount_paid):,}",
            days_paid=days_paid,
            days_in_month=days_in_month,
            status=status_text
        )
        
        return cls.respond(response + "\n0. Rudi", session)
    
    @classmethod
    def show_pay_menu(cls, session, inputs):
        """Show payment menu"""
        trader = session.get('trader')
        if not trader:
            return cls.respond(cls.t('no_trader', session), session)
        
        # Check if already paid today
        today = timezone.now().date()
        has_paid = Payment.has_paid_on_date(trader, today)
        
        if has_paid:
            return cls.respond(
                "Umelipa leo ✓\n0. Rudi",
                session
            )
        
        # Check if excused today
        has_excuse = Excuse.objects.filter(
            trader=trader,
            excuse_date=today,
            status__in=['approved', 'auto_approved']
        ).exists()
        
        if has_excuse:
            return cls.respond(
                "Umesamehewa leo\n0. Rudi",
                session
            )
        
        # Show amount to pay
        amount = trader.fixed_daily_levy
        session['data']['pay_amount'] = float(amount)
        
        response = cls.t('pay', session) + f" (TZS {int(amount):,})"
        return cls.respond(response + "\n0. Rudi", session)
    
    @classmethod
    def process_pay_amount(cls, session, inputs):
        """Process payment amount"""
        if len(inputs) < 2:
            return cls.respond(cls.t('invalid', session), session)
        
        try:
            amount = Decimal(inputs[1])
            if amount <= 0:
                raise ValueError()
        except:
            return cls.respond("Kiasi si sahihi. Tafadhali ingiza tena.", session)
        
        session['data']['pay_amount'] = float(amount)
        
        response = cls.t('pay_confirm', session, amount=f"{int(amount):,}")
        return cls.respond(response + "\n0. Rudi", session)
    
    @classmethod
    def process_pay_confirm(cls, session, inputs):
        """Process payment confirmation"""
        if len(inputs) < 3:
            return cls.respond(cls.t('invalid', session), session)
        
        choice = inputs[2]
        if choice == '1':
            # Confirm payment - ask for PIN
            return cls.respond(cls.t('pay_pin', session) + "\n0. Rudi", session)
        elif choice == '2':
            return cls.respond(cls.t('main_menu', session), session)
        else:
            return cls.respond(cls.t('invalid', session), session)
    
    @classmethod
    def process_pay_pin(cls, session, inputs):
        """Process payment PIN"""
        if len(inputs) < 4:
            return cls.respond(cls.t('invalid', session), session)
        
        pin = inputs[3]
        trader = session.get('trader')
        
        if not trader:
            return cls.respond(cls.t('no_trader', session), session)
        
        # Verify PIN
        from apps.core.services import AuthService
        if not AuthService.verify_pin(trader.user, pin):
            return cls.respond(cls.t('pin_invalid', session), session)
        
        # Process payment
        amount = session['data'].get('pay_amount', float(trader.fixed_daily_levy))
        today = timezone.now().date()
        
        # Create payment
        reference = f"USSD-{trader.trader_id_code}-{int(timezone.now().timestamp())}"
        
        payment = Payment.objects.create(
            trader=trader,
            amount=amount,
            reference=reference,
            status='pending',
            payment_method='ussd',
            payment_for_date=today
        )
        
        # Use Levypesa to process payment
        levypesa = LevypesaService()
        result = levypesa.initiate_payment(
            amount=amount,
            phone_number=session['phone_number'],
            reference=reference
        )
        
        if result.get('success'):
            payment.checkout_id = result.get('checkout_id')
            payment.transaction_id = result.get('transaction_id')
            payment.save()
            
            # Complete payment
            payment.complete()
            
            # Generate receipt
            receipt = ReceiptService.generate_receipt(payment.id)
            
            response = cls.t('pay_success', session,
                amount=f"{int(amount):,}",
                receipt=receipt.receipt_number if receipt else reference
            )
            
            # Clear payment data
            session['data'].pop('pay_amount', None)
            
            return cls.respond(response + "\n0. Rudi", session)
        else:
            payment.status = 'failed'
            payment.save()
            return cls.respond(cls.t('pay_failed', session) + "\n0. Rudi", session)
    
    @classmethod
    def show_payment_history(cls, session):
        """Show payment history"""
        trader = session.get('trader')
        if not trader:
            return cls.respond(cls.t('no_trader', session), session)
        
        payments = Payment.objects.filter(
            trader=trader,
            status='completed'
        ).order_by('-payment_for_date')[:5]
        
        if not payments:
            return cls.respond(cls.t('history_empty', session) + "\n0. Rudi", session)
        
        history_lines = []
        for p in payments:
            date_str = p.payment_for_date.strftime('%d/%m')
            amount_str = f"{int(p.amount):,}"
            history_lines.append(f"{date_str}: {amount_str} TZS")
        
        history_text = "\n".join(history_lines)
        response = cls.t('history', session, history=history_text)
        
        return cls.respond(response + "\n0. Rudi", session)
    
    @classmethod
    def show_excuse_menu(cls, session, inputs):
        """Show excuse menu"""
        trader = session.get('trader')
        if not trader:
            return cls.respond(cls.t('no_trader', session), session)
        
        # Check if already excused today
        today = timezone.now().date()
        has_excuse = Excuse.objects.filter(
            trader=trader,
            excuse_date=today,
            status__in=['approved', 'auto_approved']
        ).exists()
        
        if has_excuse:
            return cls.respond(
                "Umesamehewa leo ✓\n0. Rudi",
                session
            )
        
        # Check if already paid today
        has_paid = Payment.has_paid_on_date(trader, today)
        if has_paid:
            return cls.respond(
                "Umelipa leo. Hauwezi kuomba msamaha.\n0. Rudi",
                session
            )
        
        menu = cls.t('excuse_menu', session)
        return cls.respond(menu + "\n0. Rudi", session)
    
    @classmethod
    def process_excuse_type(cls, session, inputs):
        """Process excuse type selection"""
        if len(inputs) < 2:
            return cls.respond(cls.t('invalid', session), session)
        
        type_map = {
            '1': 'sickness',
            '2': 'family_emergency',
            '3': 'travel',
            '4': 'holiday',
            '5': 'other'
        }
        
        choice = inputs[1]
        if choice not in type_map:
            return cls.respond(cls.t('invalid', session), session)
        
        excuse_type = type_map[choice]
        session['data']['excuse_type'] = excuse_type
        
        return cls.respond(cls.t('excuse_reason', session) + "\n0. Rudi", session)
    
    @classmethod
    def process_excuse_reason(cls, session, inputs):
        """Process excuse reason"""
        if len(inputs) < 3:
            return cls.respond(cls.t('invalid', session), session)
        
        reason = inputs[2]
        if len(reason) < 10:
            return cls.respond(
                "Sababu lazima iwe na herufi 10+.\n" +
                cls.t('excuse_reason', session) + "\n0. Rudi",
                session
            )
        
        session['data']['excuse_reason'] = reason
        
        excuse_type = session['data'].get('excuse_type', 'other')
        type_display = {
            'sickness': 'Ugonjwa',
            'family_emergency': 'Dharura ya Familia',
            'travel': 'Safari',
            'holiday': 'Sikukuu',
            'other': 'Nyingine'
        }.get(excuse_type, excuse_type)
        
        response = cls.t('excuse_confirm', session,
            type=type_display,
            reason=reason[:50]
        )
        return cls.respond(response + "\n0. Rudi", session)
    
    @classmethod
    def process_excuse_confirm(cls, session, inputs):
        """Process excuse confirmation"""
        if len(inputs) < 4:
            return cls.respond(cls.t('invalid', session), session)
        
        choice = inputs[3]
        if choice == '1':
            # Create excuse request
            trader = session.get('trader')
            if not trader:
                return cls.respond(cls.t('no_trader', session), session)
            
            excuse_type = session['data'].get('excuse_type', 'other')
            reason = session['data'].get('excuse_reason', '')
            today = timezone.now().date()
            
            # Create excuse
            excuse = Excuse.objects.create(
                trader=trader,
                excuse_date=today,
                excuse_type=excuse_type,
                reason=reason,
                status='pending'
            )
            
            # Notify authority
            cls.notify_authorities_about_excuse(excuse)
            
            response = cls.t('excuse_success', session)
            
            # Clear excuse data
            session['data'].pop('excuse_type', None)
            session['data'].pop('excuse_reason', None)
            
            return cls.respond(response + "\n0. Rudi", session)
        
        elif choice == '2':
            return cls.respond(cls.t('main_menu', session), session)
        else:
            return cls.respond(cls.t('invalid', session), session)
    
    @classmethod
    def show_excuse_status(cls, session):
        """Show excuse status"""
        trader = session.get('trader')
        if not trader:
            return cls.respond(cls.t('no_trader', session), session)
        
        excuses = Excuse.objects.filter(
            trader=trader
        ).order_by('-excuse_date')[:5]
        
        if not excuses:
            return cls.respond(cls.t('excuse_empty', session) + "\n0. Rudi", session)
        
        status_lines = []
        status_map = {
            'pending': 'Inasubiri',
            'approved': 'Imeidhinishwa ✓',
            'auto_approved': 'Imeidhinishwa ✓',
            'rejected': 'Imekataliwa ✗'
        }
        
        for e in excuses:
            date_str = e.excuse_date.strftime('%d/%m')
            status_display = status_map.get(e.status, e.status)
            status_lines.append(f"{date_str}: {status_display}")
        
        status_text = "\n".join(status_lines)
        response = cls.t('excuse_status', session, statuses=status_text)
        
        return cls.respond(response + "\n0. Rudi", session)
    
    @classmethod
    def show_help(cls, session):
        """Show help menu"""
        help_menu = cls.t('help', session)
        return cls.respond(help_menu, session)
    
    @classmethod
    def process_language(cls, session, inputs):
        """Process language change"""
        if len(inputs) < 2:
            return cls.respond(cls.t('language_changed', session), session)
        
        choice = inputs[1]
        if choice == '1':
            session['language'] = 'sw'
            return cls.respond(cls.t('lang_sw', session) + "\n" + cls.t('main_menu', session), session)
        elif choice == '2':
            session['language'] = 'en'
            return cls.respond(cls.t('lang_en', session) + "\n" + cls.t('main_menu', session), session)
        else:
            return cls.respond(cls.t('invalid', session), session)
    
    @classmethod
    def show_login(cls, session, inputs):
        """Show login prompt"""
        return cls.respond(cls.t('login', session), session)
    
    @classmethod
    def process_login_pin(cls, session, inputs):
        """Process login PIN"""
        if len(inputs) < 2:
            return cls.respond(cls.t('invalid', session), session)
        
        pin = inputs[1]
        phone = session['phone_number']
        
        try:
            user = User.objects.get(phone_number=phone)
            trader = TraderProfile.objects.get(user=user)
        except (User.DoesNotExist, TraderProfile.DoesNotExist):
            return cls.respond(cls.t('no_trader', session), session)
        
        from apps.core.services import AuthService
        if AuthService.verify_pin(user, pin):
            session['trader'] = trader
            session['authenticated'] = True
            return cls.respond(cls.t('login_success', session) + "\n" + cls.t('main_menu', session), session)
        else:
            return cls.respond(cls.t('pin_invalid', session), session)
    
    @classmethod
    def show_register(cls, session, inputs):
        """Show registration prompt"""
        return cls.respond(cls.t('register_name', session), session)
    
    @classmethod
    def process_register_name(cls, session, inputs):
        """Process registration name"""
        if len(inputs) < 2:
            return cls.respond(cls.t('invalid', session), session)
        
        name = inputs[1]
        if len(name) < 3:
            return cls.respond("Jina lazima liwe na herufi 3+.\n" + cls.t('register_name', session), session)
        
        session['data']['full_name'] = name
        return cls.respond(cls.t('register_business', session), session)
    
    @classmethod
    def process_register_business(cls, session, inputs):
        """Process registration business type"""
        if len(inputs) < 3:
            return cls.respond(cls.t('invalid', session), session)
        
        business_map = {
            '1': 'retail',
            '2': 'wholesale',
            '3': 'machiga',
            '4': 'other'
        }
        
        choice = inputs[2]
        business_type = business_map.get(choice, 'other')
        session['data']['business_type'] = business_type
        
        return cls.respond(cls.t('register_sales', session), session)
    
    @classmethod
    def process_register_sales(cls, session, inputs):
        """Process registration sales estimate"""
        if len(inputs) < 4:
            return cls.respond(cls.t('invalid', session), session)
        
        try:
            sales = Decimal(inputs[3])
            if sales <= 0:
                raise ValueError()
        except:
            return cls.respond("Kiasi si sahihi. Ingiza tena.\n" + cls.t('register_sales', session), session)
        
        session['data']['estimated_sales'] = float(sales)
        return cls.respond(cls.t('register_location', session), session)
    
    @classmethod
    def process_register_location(cls, session, inputs):
        """Process registration location"""
        if len(inputs) < 5:
            return cls.respond(cls.t('invalid', session), session)
        
        location = inputs[4]
        if len(location) < 3:
            return cls.respond("Eneo lazima liwe na herufi 3+.\n" + cls.t('register_location', session), session)
        
        session['data']['location'] = location
        return cls.respond(cls.t('register_pin', session), session)
    
    @classmethod
    def process_register_pin(cls, session, inputs):
        """Process registration PIN"""
        if len(inputs) < 6:
            return cls.respond(cls.t('invalid', session), session)
        
        pin = inputs[5]
        if len(pin) != 4 or not pin.isdigit():
            return cls.respond("PIN lazima iwe namba 4.\n" + cls.t('register_pin', session), session)
        
        session['data']['pin'] = pin
        
        data = session['data']
        business_display = {
            'retail': 'Rejareja',
            'wholesale': 'Jumla',
            'machiga': 'Machicha',
            'other': 'Nyingine'
        }.get(data.get('business_type'), 'Nyingine')
        
        response = cls.t('register_confirm', session,
            name=data.get('full_name', ''),
            business=business_display,
            location=data.get('location', '')
        )
        return cls.respond(response + "\n0. Rudi", session)
    
    @classmethod
    def process_register_confirm(cls, session, inputs):
        """Process registration confirmation"""
        if len(inputs) < 7:
            return cls.respond(cls.t('invalid', session), session)
        
        choice = inputs[6]
        if choice == '1':
            # Complete registration
            data = session['data']
            
            from apps.core.services import AuthService
            
            # Register trader
            trader_data = {
                'phone_number': session['phone_number'],
                'full_name': data.get('full_name'),
                'email': '',
                'pin': data.get('pin'),
                'estimated_sales': data.get('estimated_sales', 0),
                'location': data.get('location', ''),
                'business_type': data.get('business_type', 'retail'),
                'physical_setup': 'permanent',
                'category': None
            }
            
            trader = AuthService.register_trader(trader_data, registration_method='ussd')
            
            response = cls.t('register_success', session,
                trader_id=trader.trader_id_code,
                category=trader.category,
                daily_levy=int(trader.fixed_daily_levy)
            )
            
            session['trader'] = trader
            session['authenticated'] = True
            
            # Clear registration data
            session['data'] = {}
            
            return cls.respond(response + "\n0. Rudi", session)
        
        elif choice == '2':
            return cls.respond(cls.t('main_menu', session), session)
        else:
            return cls.respond(cls.t('invalid', session), session)
    
    # ============================================
    # HELPER METHODS
    # ============================================
    
    @classmethod
    def get_trader_by_phone(cls, phone_number):
        """Get trader by phone number"""
        try:
            user = User.objects.get(phone_number=phone_number)
            return TraderProfile.objects.get(user=user)
        except (User.DoesNotExist, TraderProfile.DoesNotExist):
            return None
    
    @classmethod
    def notify_authorities_about_excuse(cls, excuse):
        """Notify authorities about excuse request"""
        supervisors = AuthorityProfile.objects.filter(
            permissions__contains=['P007'],
            is_active=True
        )
        
        for supervisor in supervisors:
            if supervisor.phone_number:
                message = (
                    f"DMS: Ombi la msamaha kutoka {excuse.trader.user.full_name} "
                    f"({excuse.trader.trader_id_code}) kwa {excuse.excuse_date.strftime('%d/%m/%Y')}. "
                    f"Aina: {excuse.get_excuse_type_display()}"
                )
                NotificationService.send_sms(
                    supervisor.phone_number,
                    message,
                    recipient=supervisor.user
                )
    
    @classmethod
    def respond(cls, message, session):
        """
        Format USSD response.
        Returns dict with proper USSD response format.
        """
        # Check if user wants to exit
        if message.endswith("99. Toka") or message.endswith("99. Exit"):
            return {
                'text': message,
                'type': 'end'
            }
        
        # Check if user wants to go back
        if "0. Rudi" in message or "0. Back" in message:
            # Add back option
            if "0. Rudi" not in message and "0. Back" not in message:
                back_text = "0. Rudi" if session.get('language') == 'sw' else "0. Back"
                message = f"{message}\n{back_text}"
        
        return {
            'text': message,
            'type': 'continue'
        }
    
    
    @classmethod
    def process_payment_callback(cls, phone_number, amount, reference, status, payment_for_date=None):
        """
        Process payment callback from USSD.
        
        ✅ FIXED: Uses Payment model - no Declaration
        """
        try:
            # Find payment by reference
            payment = Payment.objects.get(reference=reference)
        except Payment.DoesNotExist:
            return {'success': False, 'error': 'Payment not found'}
        
        if status == 'success':
            # Complete payment
            payment.complete()
            
            # Generate receipt
            receipt = ReceiptService.generate_receipt(payment.id)
            
            return {
                'success': True,
                'message': 'Payment completed',
                'receipt_number': receipt.receipt_number if receipt else None
            }
        else:
            payment.status = 'failed'
            payment.save()
            return {'success': False, 'error': 'Payment failed'}