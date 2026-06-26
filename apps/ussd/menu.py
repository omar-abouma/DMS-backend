"""
USSD Menu Structure for DMS
Dial *152# to access
"""

# USSD Code
USSD_CODE = '*152#'

# Main Menu - Unauthenticated
MAIN_MENU_UNAUTH = {
    'welcome': {
        'text': 'Welcome to DMS\n1. Register\n2. Login\n3. Help',
        'next': {
            '1': 'register_name',
            '2': 'login_pin',
            '3': 'help'
        },
        'is_end': False
    },
    'help': {
        'text': 'DMS Help\n1. About DMS\n2. How to Register\n3. How to Pay\n4. Contact Support\n0. Back',
        'next': {
            '1': 'about',
            '2': 'how_to_register',
            '3': 'how_to_pay',
            '4': 'contact_support',
            '0': 'welcome'
        },
        'is_end': False
    },
    'about': {
        'text': 'Digital Micro-Levy System (DMS)\nCollects daily/monthly levies from small traders.\nDial *152# to access.\n0. Back',
        'next': {'0': 'help'},
        'is_end': True
    },
    'how_to_register': {
        'text': 'To register:\n1. Have your phone number ready\n2. Select Register from main menu\n3. Enter your full name\n4. Enter your phone number\n5. Select business type\n6. Enter location\n7. Create 4-digit PIN\n\n0. Back',
        'next': {'0': 'help'},
        'is_end': True
    },
    'how_to_pay': {
        'text': 'To pay levy:\n1. Login with PIN\n2. Select "Pay Levy"\n3. Enter amount\n4. Confirm payment\n\n0. Back',
        'next': {'0': 'help'},
        'is_end': True
    },
    'contact_support': {
        'text': 'Contact DMS Support:\nPhone: 0800 123 456\nEmail: support@dms.go.tz\n\n0. Back',
        'next': {'0': 'help'},
        'is_end': True
    },
    
    # Registration Flow
    'register_name': {
        'text': 'Enter your full name:',
        'next': 'register_phone',
        'is_end': False,
        'save_as': 'full_name'
    },
    'register_phone': {
        'text': 'Enter your phone number:',
        'next': 'register_business',
        'is_end': False,
        'save_as': 'phone_number'
    },
    'register_business': {
        'text': 'Select business type:\n1. Machiga (Mobile Vendor)\n2. Market Stall\n3. Food Vendor\n4. Other',
        'next': 'register_setup',
        'is_end': False,
        'save_as': 'business_type',
        'options': {
            '1': 'machiga',
            '2': 'market_stall',
            '3': 'food_vendor',
            '4': 'other'
        }
    },
    'register_setup': {
        'text': 'Select physical setup:\n1. Makeshift/Street\n2. Market Stall\n3. Permanent Shop',
        'next': 'register_sales',
        'is_end': False,
        'save_as': 'physical_setup',
        'options': {
            '1': 'makeshift',
            '2': 'market_stall',
            '3': 'permanent'
        }
    },
    'register_sales': {
        'text': 'Enter your estimated monthly sales (TZS):',
        'next': 'register_location',
        'is_end': False,
        'save_as': 'estimated_sales'
    },
    'register_location': {
        'text': 'Enter your trading location (e.g., Stone Town Market):',
        'next': 'register_pin',
        'is_end': False,
        'save_as': 'location'
    },
    'register_pin': {
        'text': 'Create a 4-digit PIN:',
        'next': 'register_confirm_pin',
        'is_end': False,
        'save_as': 'pin'
    },
    'register_confirm_pin': {
        'text': 'Confirm your 4-digit PIN:',
        'next': 'register_complete',
        'is_end': False,
        'save_as': 'confirm_pin'
    },
    'register_complete': {
        'text': 'Registration successful!\nTrader ID: {trader_id}\nCategory: {category}\nDaily Levy: {daily_levy} TZS\nYou can now login.\n0. Main Menu',
        'next': {'0': 'welcome'},
        'is_end': True
    },
    
    # Login Flow
    'login_pin': {
        'text': 'Enter your PIN:',
        'next': 'login_processing',
        'is_end': False
    },
    'login_processing': {
        'text': 'Processing...',
        'next': 'main_menu_authenticated',
        'is_end': False
    },
    
    # Authenticated Main Menu
    'main_menu_authenticated': {
        'text': 'Main Menu\n1. Declare Sales\n2. Pay Levy\n3. Check Payment Status\n4. My Appeals\n5. News\n6. My Profile\n7. Logout',
        'next': {
            '1': 'declare_sales',
            '2': 'pay_levy',
            '3': 'payment_status',
            '4': 'appeals_menu',
            '5': 'news_menu',
            '6': 'profile_menu',
            '7': 'logout'
        },
        'is_end': False
    },
    
    # Declaration Flow
    'declare_sales': {
        'text': 'Enter your total sales for this month (TZS):',
        'next': 'declare_confirm',
        'is_end': False,
        'save_as': 'declared_sales'
    },
    'declare_confirm': {
        'text': 'Sales: {sales} TZS\nLevy: {levy} TZS\nConfirm? (1. Yes, 2. No)',
        'next': 'declare_complete',
        'is_end': False
    },
    'declare_complete': {
        'text': 'Declaration successful!\nYour levy is {levy} TZS\nPay via *152# or DMS App\n0. Main Menu',
        'next': {'0': 'main_menu_authenticated'},
        'is_end': True
    },
    
    # Payment Flow
    'pay_levy': {
        'text': 'Pay levy\nAmount due: {amount_due} TZS\nEnter amount to pay:',
        'next': 'pay_method',
        'is_end': False,
        'save_as': 'payment_amount'
    },
    'pay_method': {
        'text': 'Select payment method:\n1. Levypesa\n2. Airtel Money\n3. M-Pesa',
        'next': 'pay_confirm',
        'is_end': False,
        'save_as': 'payment_method'
    },
    'pay_confirm': {
        'text': 'Pay {amount} TZS via {method}?\n1. Confirm\n2. Cancel',
        'next': 'pay_result',
        'is_end': False
    },
    'pay_result': {
        'text': 'Payment {status}!\nReceipt: {receipt}\n0. Main Menu',
        'next': {'0': 'main_menu_authenticated'},
        'is_end': True
    },
    
    # Payment Status
    'payment_status': {
        'text': 'Payment Status\n{status}\n0. Main Menu\n1. Refresh',
        'next': {'0': 'main_menu_authenticated', '1': 'payment_status'},
        'is_end': True
    },
    
    # Appeals Menu
    'appeals_menu': {
        'text': 'Appeals\n1. View Appeals\n2. Submit Appeal\n0. Back',
        'next': {
            '1': 'view_appeals',
            '2': 'submit_appeal_type',
            '0': 'main_menu_authenticated'
        },
        'is_end': False
    },
    'view_appeals': {
        'text': 'Your Appeals:\n{appeals_list}\n0. Back',
        'next': {'0': 'appeals_menu'},
        'is_end': True
    },
    'submit_appeal_type': {
        'text': 'Select appeal type:\n1. Wrong Levy Amount\n2. Wrong Penalty\n3. Payment Not Recorded\n4. Duplicate Payment\n5. Wrong Category\n6. Harassment\n7. Other',
        'next': 'submit_appeal_reason',
        'is_end': False,
        'save_as': 'appeal_type'
    },
    'submit_appeal_reason': {
        'text': 'Describe your issue (max 200 characters):',
        'next': 'submit_appeal_confirm',
        'is_end': False,
        'save_as': 'appeal_reason'
    },
    'submit_appeal_confirm': {
        'text': 'Submit appeal?\nType: {type}\nReason: {reason}\n1. Submit\n2. Cancel',
        'next': 'submit_appeal_result',
        'is_end': False
    },
    'submit_appeal_result': {
        'text': 'Appeal #{appeal_id} submitted!\nYou will be notified via SMS.\n0. Main Menu',
        'next': {'0': 'main_menu_authenticated'},
        'is_end': True
    },
    
    # News Menu
    'news_menu': {
        'text': 'News\n1. Latest News\n2. Announcements\n0. Back',
        'next': {
            '1': 'latest_news',
            '2': 'announcements',
            '0': 'main_menu_authenticated'
        },
        'is_end': False
    },
    'latest_news': {
        'text': 'Latest News:\n{news_list}\n0. Back',
        'next': {'0': 'news_menu'},
        'is_end': True
    },
    'announcements': {
        'text': 'Announcements:\n{announcements_list}\n0. Back',
        'next': {'0': 'news_menu'},
        'is_end': True
    },
    
    # Profile Menu
    'profile_menu': {
        'text': 'My Profile\n1. View Balance\n2. View ID Card\n3. Change PIN\n0. Back',
        'next': {
            '1': 'view_balance',
            '2': 'view_id_card',
            '3': 'change_pin_current',
            '0': 'main_menu_authenticated'
        },
        'is_end': False
    },
    'view_balance': {
        'text': 'Your balance: {balance} TZS\n0. Back',
        'next': {'0': 'profile_menu'},
        'is_end': True
    },
    'view_id_card': {
        'text': 'ID Card\nTrader ID: {trader_id}\nName: {name}\nCategory: {category}\n0. Back',
        'next': {'0': 'profile_menu'},
        'is_end': True
    },
    'change_pin_current': {
        'text': 'Enter current PIN:',
        'next': 'change_pin_new',
        'is_end': False
    },
    'change_pin_new': {
        'text': 'Enter new 4-digit PIN:',
        'next': 'change_pin_confirm',
        'is_end': False,
        'save_as': 'new_pin'
    },
    'change_pin_confirm': {
        'text': 'Confirm new PIN:',
        'next': 'change_pin_result',
        'is_end': False,
        'save_as': 'confirm_pin'
    },
    'change_pin_result': {
        'text': 'PIN changed successfully!\n0. Main Menu',
        'next': {'0': 'main_menu_authenticated'},
        'is_end': True
    },
    
    # Logout
    'logout': {
        'text': 'You have been logged out.\nThank you for using DMS!\n0. Main Menu',
        'next': {'0': 'welcome'},
        'is_end': True
    },
    
    # Error Messages
    'error': {
        'text': 'Invalid option. Please try again.\n0. Back',
        'is_end': True
    },
    'session_expired': {
        'text': 'Session expired. Please dial *152# again.',
        'is_end': True
    }
}