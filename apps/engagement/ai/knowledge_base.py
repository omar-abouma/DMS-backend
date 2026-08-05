# apps/engagement/ai/knowledge_base.py
"""
DMS KNOWLEDGE BASE - Q&A Database
PURE FIXED LEVY SYSTEM - NO DECLARATION/MONTHLY SALES
"""

# ============================================
# INTENT DEFINITIONS - COMPLETE
# ============================================
INTENTS = {
    # ============================================
    # AI IDENTITY
    # ============================================
    "ai_identity": {
        "keywords_en": [
            "who are you", "what are you", "are you human", "your name",
            "ai", "assistant", "robot", "chatbot", "who created you",
            "what is your name", "tell me about yourself"
        ],
        "keywords_sw": [
            "wewe ni nani", "wewe ni mtu", "wewe ni robot", "jina lako",
            "ai", "msaidizi", "robot", "nani alikuumba",
            "jina lako ni nani", "niambie kuhusu wewe"
        ],
        "response_en": """🤖 I am DMS AI Assistant, an artificial intelligence chatbot created by the ICT Department.

📌 I am NOT a human - I'm an AI-powered virtual assistant designed to help traders with:

✅ Registration and account setup
✅ Levy payments (500/1000/2000 TZS fixed rates)
✅ Digital ID cards
✅ PIN reset and security
✅ Appeals and complaints
✅ Excuse requests
✅ News and announcements
✅ Levy categories and rates

💡 Ask me anything about DMS - I'm here 24/7 to help you!""",
        "response_sw": """🤖 Mimi ni Msaidizi wa AI wa DMS, chatbot ya akili bandia iliyoundwa na Idara ya TEHAMA.

📌 Mimi SI binadamu - mimi ni msaidizi wa pepe anayeendeshwa na AI iliyoundwa kusaidia wafanyabiashara kwa:

✅ Usajili na ufunguzi wa akaunti
✅ Malipo ya tozo (viwango vya 500/1000/2000 TZS)
✅ Vitambulisho vya kidijitali
✅ Kubadilisha namba siri na usalama
✅ Rufaa na malalamiko
✅ Maombi ya msamaha
✅ Habari na matangazo
✅ Aina za tozo na viwango

💡 Niulize chochote kuhusu DMS - niko hapa 24/7 kukusaidia!""",
        "embedding": None
    },

    # ============================================
    # REGISTRATION
    # ============================================
    "registration": {
        "keywords_en": [
            "register", "registration", "sign up", "create account",
            "how to register", "new account", "become trader", "join dms",
            "register as trader", "sign up trader", "open account"
        ],
        "keywords_sw": [
            "jisajili", "usajili", "sajili", "fungua akaunti",
            "jinsi ya kujisajili", "akaunti mpya", "kuwa mfanyabiashara",
            "jiunge dms", "jisajili kama mfanyabiashara"
        ],
        "response_en": """📝 To register as a trader in DMS:

📱 STEP-BY-STEP REGISTRATION:

1. Download the DMS app from Google Play Store
2. Tap "Register" on the welcome screen
3. Enter your FULL NAME (as on ID)
4. Enter your PHONE NUMBER (active)
5. Enter EMAIL (optional but recommended)
6. Select BUSINESS TYPE:
   • machiga (Mobile Vendor)
   • market_stall (Market Stall)
   • food_vendor (Food Vendor)
   • other (Other)
7. Select PHYSICAL SETUP:
   • makeshift (Makeshift/Street)
   • market_stall (Market Stall)
   • permanent (Permanent Shop)
8. Enter ESTIMATED SALES (used to determine category)
9. Enter your TRADING LOCATION
10. System generates a 4-digit PIN (sent via SMS)
11. Upload your PROFILE PHOTO
12. Agree to Terms and Conditions
13. Tap REGISTER
14. Enter OTP sent to your phone

✅ After successful registration:
- Your digital ID card is generated automatically
- Your PIN is sent via SMS
- You can start paying your levy immediately
- Your category (A, B, or C) is auto-assigned based on sales and location

⚠️ Requirements:
- Active phone number
- Recent passport-style photo
- Accurate sales estimate

💡 Tip: Have your photo ready before starting registration!""",
        "response_sw": """📝 Kujisajili kama mfanyabiashara kwenye DMS:

📱 USAJILI HATUA KWA HATUA:

1. Pakua app ya DMS kutoka Google Play Store
2. Bonyeza "Jisajili" kwenye screen ya kwanza
3. Weka JINA LAKO KAMILI (kama kwenye kitambulisho)
4. Weka NAMBA YAKO YA SIMU (inayofanya kazi)
5. Weka BARUA PEPE (si lazima lakini inashauriwa)
6. Chagua AINA YA BIASHARA:
   • machiga (Mfanyabiashara wa Simu)
   • market_stall (Duka Sokoni)
   • food_vendor (Mchuzi)
   • other (Nyingine)
7. Chagua MPANGILIO WA BIASHARA:
   • makeshift (Banda/Mtaani)
   • market_stall (Duka Sokoni)
   • permanent (Duka la Kudumu)
8. Weka MAKISIO YA MAUZO (inatumika kuamua aina)
9. Weka ENEO LAKO LA BIASHARA
10. Mfumo unatengeneza namba siri ya tarakimu 4 (inatumwa kwa SMS)
11. Pakia PICHA YAKO YA WASIFU
12. Kubali Sheria na Masharti
13. Bonyeza JISAJILI
14. Weka OTP iliyotumwa kwa simu yako

✅ Baada ya usajili kufanikiwa:
- Kitambulisho chako cha kidijitali kinatengenezwa kiotomatiki
- Namba siri yako inatumwa kwa SMS
- Unaweza kuanza kulipa tozo yako mara moja
- Aina yako (A, B, au C) inaamuliwa kiotomatiki kulingana na mauzo na eneo

⚠️ Mahitaji:
- Namba ya simu inayofanya kazi
- Picha ya karibu kama pasipoti
- Makisio sahihi ya mauzo

💡 Kidokezo: Kuwa na picha yako tayari kabla ya kuanza usajili!""",
        "embedding": None
    },

    # ============================================
    # REGISTRATION REQUIREMENTS
    # ============================================
    "registration_requirements": {
        "keywords_en": [
            "what do i need to register", "registration requirements",
            "documents needed", "requirements for registration",
            "what do i need to sign up", "requirements"
        ],
        "keywords_sw": [
            "ninahitaji nini kujisajili", "mahitaji ya usajili",
            "nyaraka zinazohitajika", "mahitaji ya kujisajili",
            "ninahitaji nini"
        ],
        "response_en": """📋 REGISTRATION REQUIREMENTS:

✅ PHONE NUMBER:
- Active and registered in your name
- Receives SMS (for PIN and OTP)

✅ PROFILE PHOTO:
- Passport-style photo
- Clear and recent
- Max 2MB in size
- JPG, PNG, or GIF format

✅ PERSONAL INFORMATION:
- Full name (as on ID)
- Phone number
- Email address (optional)

✅ BUSINESS INFORMATION:
- Business type
- Physical setup
- Trading location
- Estimated sales (TZS)

✅ ADDITIONAL:
- A device with internet connection
- DMS app installed

💡 Tip: Ensure all information is accurate to avoid issues with your ID card!""",
        "response_sw": """📋 MAHITAJI YA USAJILI:

✅ NAMBA YA SIMU:
- Inayofanya kazi na imesajiliwa kwa jina lako
- Inapokea SMS (kwa namba siri na OTP)

✅ PICHA YA WASIFU:
- Picha ya karibu kama pasipoti
- Wazi na ya hivi karibuni
- Isizidi 2MB
- Aina: JPG, PNG, au GIF

✅ TAARIFA ZA BINAFSI:
- Jina kamili (kama kwenye kitambulisho)
- Namba ya simu
- Barua pepe (si lazima)

✅ TAARIFA ZA BIASHARA:
- Aina ya biashara
- Mpangilio wa biashara
- Eneo la biashara
- Makisio ya mauzo (TZS)

✅ NYINGINEZO:
- Kifaa chenye muunganisho wa intaneti
- App ya DMS imewekwa

💡 Kidokezo: Hakikisha taarifa zote ni sahihi ili kuepuka matatizo na kitambulisho chako!""",
        "embedding": None
    },

    # ============================================
    # PAYMENT
    # ============================================
    "payment": {
        "keywords_en": [
            "pay", "payment", "levy", "tozo", "pay levy", "how to pay",
            "make payment", "daily levy", "monthly levy", "pay tozo",
            "payment methods", "pay today", "pay now"
        ],
        "keywords_sw": [
            "lipa", "malipo", "tozo", "kulipa", "jinsi ya kulipa",
            "tozo ya leo", "tozo ya mwezi", "kulipa tozo",
            "njia za malipo", "lipa leo", "lipa sasa"
        ],
        "response_en": """💳 HOW TO PAY YOUR LEVY:

📱 STEP-BY-STEP PAYMENT:

1. Login to the DMS app
2. On your dashboard, you'll see TODAY'S LEVY amount
3. Tap the "PAY LEVY NOW" button or the Payment Box
4. Select your PAYMENT METHOD:
   • Levypesa (recommended - direct integration)
   • Airtel Money
   • M-Pesa
5. Confirm the amount
6. Enter your 4-digit PIN
7. Confirm payment

✅ AFTER PAYMENT:
- Digital receipt generated immediately
- SMS confirmation sent
- Email notification (if registered)
- Payment status updates in real-time
- Receipt saved in Payment History

💰 FIXED LEVY AMOUNTS BY CATEGORY:
• Category A: 500 TZS/day (15,000 TZS/month)
• Category B: 1,000 TZS/day (30,000 TZS/month)
• Category C: 2,000 TZS/day (60,000 TZS/month)

⚠️ IMPORTANT:
- Fixed levy system - NO percentage calculations
- NO monthly sales declarations needed
- Pay daily or monthly
- Keep your PIN secure
- DMS will never ask for your PIN via phone call

💡 Tip: Field officers can verify your payment by scanning the QR code on your ID card!""",
        "response_sw": """💳 JINSI YA KULIPA TOZO YAKO:

📱 MALIPO HATUA KWA HATUA:

1. Ingia kwenye app ya DMS
2. Kwenye dashibodi yako, utaona TOZO YA LEO
3. Bonyeza kitufe cha "LIPA TOZO SASA" au Sanduku la Malipo
4. Chagua NJIA YA MALIPO:
   • Levypesa (inapendekezwa - muunganisho wa moja kwa moja)
   • Airtel Money
   • M-Pesa
5. Thibitisha kiasi
6. Weka namba siri yako ya tarakimu 4
7. Thibitisha malipo

✅ BAADA YA MALIPO:
- Risiti ya kidijitali inatolewa mara moja
- Uthibitisho wa SMS unatumwa
- Taarifa ya barua pepe (ikiwa umejisajili)
- Hali ya malipo inasasishwa kwa wakati halisi
- Risiti imehifadhiwa kwenye Historia ya Malipo

💰 VIWANGO VYA TOZO KWA AINA:
• Aina A: 500 TZS/siku (15,000 TZS/mwezi)
• Aina B: 1,000 TZS/siku (30,000 TZS/mwezi)
• Aina C: 2,000 TZS/siku (60,000 TZS/mwezi)

⚠️ MUHIMU:
- Mfumo wa viwango visivyobadilika - HAKUNA hesabu za asilimia
- HAKUNA matangazo ya mauzo ya mwezi yanayohitajika
- Lipa kila siku au mwezi
- Hifadhi namba siri yako kwa usalama
- DMS haitakuuliza namba siri yako kupitia simu

💡 Kidokezo: Maafisa wa uwanjani wanaweza kuthibitisha malipo yako kwa kuskani QR code kwenye kitambulisho chako!""",
        "embedding": None
    },

    # ============================================
    # PAYMENT AMOUNT
    # ============================================
    "payment_amount": {
        "keywords_en": [
            "how much", "amount", "how much to pay", "levy amount",
            "payment amount", "how much is levy", "daily amount",
            "monthly amount", "cost", "price"
        ],
        "keywords_sw": [
            "kiasi gani", "kiasi", "kulipa kiasi gani", "kiasi cha tozo",
            "kiasi cha malipo", "tozo ni kiasi gani", "gharama"
        ],
        "response_en": """💰 LEVY AMOUNTS (FIXED RATES):

📊 BY CATEGORY:

CATEGORY A:
• Daily: 500 TZS
• Monthly: 15,000 TZS
• For: Fruits, vegetables, small items traders

CATEGORY B:
• Daily: 1,000 TZS
• Monthly: 30,000 TZS
• For: Clothes, phone accessories, cooked food traders

CATEGORY C:
• Daily: 2,000 TZS
• Monthly: 60,000 TZS
• For: Electronics, furniture, wholesale traders

📌 YOUR CATEGORY:
Determined during registration based on:
- Estimated sales
- Business type
- Physical setup
- Trading location

📌 FIXED LEVY SYSTEM:
- NO percentage calculations
- NO monthly declarations needed
- Pay the fixed rate for your category

💡 Tip: Check your dashboard to see YOUR specific levy amount for today!""",
        "response_sw": """💰 VIWANGO VYA TOZO (VIVYOBADILIKA):

📊 KWA AINA:

AINA A:
• Siku: 500 TZS
• Mwezi: 15,000 TZS
• Kwa: Wauza matunda, mboga, vitu vidogo

AINA B:
• Siku: 1,000 TZS
• Mwezi: 30,000 TZS
• Kwa: Wauza nguo, vifaa vya simu, chakula kilichopikwa

AINA C:
• Siku: 2,000 TZS
• Mwezi: 60,000 TZS
• Kwa: Wauza vifaa vya elektroniki, samani, biashara ya jumla

📌 AINA YAKO:
Inaamuliwa wakati wa usajili kulingana na:
- Makisio ya mauzo
- Aina ya biashara
- Mpangilio wa biashara
- Eneo la biashara

📌 MFUMO WA VIWANGO VISIVYOBADILIKA:
- HAKUNA hesabu za asilimia
- HAKUNA matangazo ya mwezi yanayohitajika
- Lipa kiwango kisichobadilika cha aina yako

💡 Kidokezo: Angalia dashibodi yako kuona kiasi chako mahususi cha tozo kwa leo!""",
        "embedding": None
    },

    # ============================================
    # PAYMENT METHODS
    # ============================================
    "payment_methods": {
        "keywords_en": [
            "payment methods", "how to pay", "payment options",
            "levypesa", "airtel", "mpesa", "tigo pesa", "halopesa",
            "azampesa", "which payment method", "choose payment"
        ],
        "keywords_sw": [
            "njia za malipo", "jinsi ya kulipa", "chaguzi za malipo",
            "levypesa", "airtel", "mpesa", "tigo pesa", "halopesa",
            "azampesa", "njia gani ya malipo", "chagua malipo"
        ],
        "response_en": """📱 PAYMENT METHODS AVAILABLE:

1. LEVYPESA (Recommended)
   • DMS official payment gateway
   • Fast and secure
   • Real-time confirmation
   • Available 24/7
   • Direct integration with DMS

2. AIRTEL MONEY
   • Available for all Airtel customers
   • Widely used in Zanzibar
   • Convenient and reliable
   • Quick confirmation

3. M-PESA
   • Available nationwide
   • Most popular method in Tanzania
   • Trusted and secure
   • Widely accepted

⚠️ NOTE:
- All methods are secure and protected
- You will receive a receipt regardless of method
- Choose the method you use most often
- Make sure you have sufficient balance

💡 Tip: Levypesa is the recommended method as it integrates directly with DMS for faster confirmation!""",
        "response_sw": """📱 NJIA ZA MALIPO ZINAZOPATIKANA:

1. LEVYPESA (Inapendekezwa)
   • Njia rasmi ya malipo ya DMS
   • Haraka na salama
   • Uthibitisho wa wakati halisi
   • Inapatikana 24/7
   • Muunganisho wa moja kwa moja na DMS

2. AIRTEL MONEY
   • Inapatikana kwa wateja wote wa Airtel
   • Inatumika sana Zanzibar
   • Rahisi na ya kuaminika
   • Uthibitisho wa haraka

3. M-PESA
   • Inapatikana nchini kote
   • Njia maarufu zaidi Tanzania
   • Inaaminika na salama
   • Inakubalika sana

⚠️ KUMBUKA:
- Njia zote ni salama na zinalindwa
- Utapokea risiti bila kujali njia
- Chagua njia unayotumia zaidi
- Hakikisha una salio la kutosha

💡 Kidokezo: Levypesa ndiyo njia inayopendekezwa kwa kuwa inaunganishwa moja kwa moja na DMS kwa uthibitisho wa haraka!""",
        "embedding": None
    },

    # ============================================
    # TODAY'S PAYMENT
    # ============================================
    "payment_today": {
        "keywords_en": [
            "today payment", "pay today", "today levy", "daily payment",
            "pay daily", "today's tozo", "pay now"
        ],
        "keywords_sw": [
            "malipo ya leo", "lipa leo", "tozo ya leo", "malipo ya siku",
            "lipa kila siku", "lipa sasa"
        ],
        "response_en": """📅 TODAY'S PAYMENT:

⚡ IMPORTANT INFORMATION:

• Today's levy is the amount you need to pay for TODAY only
• Each day you must pay your daily levy
• Payment can be made anytime before midnight
• Late payment may incur penalties

📋 HOW TO PAY TODAY:

1. Open DMS app
2. Check TODAY'S LEVY on dashboard
3. Tap "PAY LEVY NOW"
4. Select payment method
5. Enter your PIN
6. Confirm payment

✅ AFTER PAYMENT:
• Digital receipt generated immediately
• Payment recorded for today
• Field officers can verify via QR code scan

💡 Tip: Set a daily reminder to pay your levy before the end of the day!""",
        "response_sw": """📅 MALIPO YA LEO:

⚡ TAARIFA MUHIMU:

• Tozo ya leo ni kiasi unachotakiwa kulipa kwa LEO tu
• Kila siku lazima ulipe tozo yako ya kila siku
• Malipo yanaweza kufanywa wakati wowote kabla ya saa 12 usiku
• Kulipa kwa kuchelewa kunaweza kusababisha adhabu

📋 JINSI YA KULIPA LEO:

1. Fungua app ya DMS
2. Angalia TOZO YA LEO kwenye dashibodi
3. Bonyeza "LIPA TOZO SASA"
4. Chagua njia ya malipo
5. Weka namba siri yako
6. Thibitisha malipo

✅ BAADA YA MALIPO:
• Risiti ya kidijitali inatolewa mara moja
• Malipo yameandikwa kwa leo
• Maafisa wa uwanjani wanaweza kuthibitisha kwa kuskani QR code

💡 Kidokezo: Weka kikumbusho cha kila siku kulipa tozo yako kabla ya mwisho wa siku!""",
        "embedding": None
    },

    # ============================================
    # MONTHLY PAYMENT
    # ============================================
    "payment_monthly": {
        "keywords_en": [
            "monthly payment", "pay monthly", "monthly levy",
            "pay for month", "full month", "month payment"
        ],
        "keywords_sw": [
            "malipo ya mwezi", "lipa mwezi", "tozo ya mwezi",
            "lipa kwa mwezi", "mwezi mzima"
        ],
        "response_en": """📆 MONTHLY PAYMENT:

⚡ INFORMATION:

• Monthly payment covers 30 days at once
• Convenient if you trade every day
• No need to worry about daily payments

💰 CALCULATION (FIXED RATES):
• Category A: 500 TZS × 30 = 15,000 TZS/month
• Category B: 1,000 TZS × 30 = 30,000 TZS/month
• Category C: 2,000 TZS × 30 = 60,000 TZS/month

📋 HOW TO PAY MONTHLY:

1. Open DMS app
2. Go to "Pay" section
3. Select "Monthly" payment mode
4. Confirm the amount
5. Select payment method
6. Enter your PIN
7. Confirm payment

⚠️ CAUTION:
• You still need to pay for the whole month
• Even on days you don't trade
• No refunds for unused days

💡 Tip: Monthly payment is recommended for traders who trade every day!""",
        "response_sw": """📆 MALIPO YA MWEZI:

⚡ TAARIFA:

• Malipo ya mwezi yanajumuisha siku 30 mara moja
• Inafaa ikiwa unafanya biashara kila siku
• Hakuna wasiwasi wa malipo ya kila siku

💰 HESABU (VIWANGO VISIVYOBADILIKA):
• Aina A: 500 TZS × 30 = 15,000 TZS/mwezi
• Aina B: 1,000 TZS × 30 = 30,000 TZS/mwezi
• Aina C: 2,000 TZS × 30 = 60,000 TZS/mwezi

📋 JINSI YA KULIPA KWA MWEZI:

1. Fungua app ya DMS
2. Nenda kwenye sehemu ya "Lipa"
3. Chagua njia ya malipo "Mwezi"
4. Thibitisha kiasi
5. Chagua njia ya malipo
6. Weka namba siri yako
7. Thibitisha malipo

⚠️ TAHADHARI:
• Bado unatakiwa kulipa kwa mwezi mzima
• Hata siku ambazo hufanyi biashara
• Hakuna marejesho kwa siku ambazo haujatumia

💡 Kidokezo: Malipo ya mwezi yanapendekezwa kwa wafanyabiashara wanaofanya biashara kila siku!""",
        "embedding": None
    },

    # ============================================
    # PAYMENT CONFIRMATION
    # ============================================
    "payment_confirm": {
        "keywords_en": [
            "confirm payment", "payment confirmation", "verify payment",
            "payment successful", "payment completed"
        ],
        "keywords_sw": [
            "thibitisha malipo", "uthibitisho wa malipo",
            "malipo yamekamilika", "malipo yamefanikiwa"
        ],
        "response_en": """✅ PAYMENT CONFIRMATION:

📱 WHAT HAPPENS AFTER PAYMENT:

1. IMMEDIATE CONFIRMATION
   • Digital receipt generated
   • SMS notification sent
   • In-app notification

2. RECEIPT CONTAINS:
   • Receipt number
   • Amount paid
   • Date and time
   • Payment method
   • Transaction ID
   • QR code for verification

3. YOUR RECEIPT CAN BE:
   • Viewed in app
   • Downloaded as PDF
   • Shared via WhatsApp/Email

⚠️ IMPORTANT:
• Keep your receipt for reference
• Field officers may ask to see it
• Receipt is valid proof of payment

💡 Tip: You can always view your receipt in the "Payment History" section!""",
        "response_sw": """✅ UTHIBITISHO WA MALIPO:

📱 KINACHOFANYIKA BAADA YA MALIPO:

1. UTHIBITISHO WA PAPO HAPO
   • Risiti ya kidijitali inatolewa
   • Taarifa ya SMS inatumwa
   • Taarifa ndani ya app

2. RISITI INA:
   • Namba ya risiti
   • Kiasi kilicholipwa
   • Tarehe na saa
   • Njia ya malipo
   • Namba ya muamala
   • QR code kwa uthibitisho

3. RISITI YAKO INAWEZA:
   • Kuonekana kwenye app
   • Kupakuliwa kama PDF
   • Kushirikiwa kwa WhatsApp/Barua pepe

⚠️ MUHIMU:
• Hifadhi risiti yako kwa kumbukumbu
• Maafisa wa uwanjani wanaweza kuomba kuiona
• Risiti ni uthibitisho halali wa malipo

💡 Kidokezo: Unaweza kuangalia risiti yako wakati wote kwenye sehemu ya "Historia ya Malipo"!""",
        "embedding": None
    },

    # ============================================
    # PAYMENT FAILED
    # ============================================
    "payment_failed": {
        "keywords_en": [
            "payment failed", "failed payment", "payment error",
            "could not pay", "transaction failed"
        ],
        "keywords_sw": [
            "malipo yameshindwa", "malipo yameshindikana",
            "hitilafu ya malipo", "haikuweza kulipa"
        ],
        "response_en": """❌ PAYMENT FAILED - TROUBLESHOOTING:

🔍 COMMON REASONS:

1. INCORRECT PIN
   • Enter your 4-digit PIN correctly
   • If you forgot, use "Forgot PIN"

2. INSUFFICIENT BALANCE
   • Check your mobile money balance
   • Ensure you have enough for the payment

3. NETWORK ISSUES
   • Poor network connection
   • Try again in a few minutes
   • Move to an area with better signal

4. SERVICE UNAVAILABLE
   • Payment gateway temporarily down
   • Try again after 5-10 minutes
   • Check internet connection

✅ WHAT TO DO:

1. Check your transaction history
2. Try again with correct PIN
3. Contact support if issue persists
4. Use "Payment History" to check status

💡 Tip: If you were charged but payment failed, contact support immediately!""",
        "response_sw": """❌ MALIPO YAMESHINDWA - SULUHISHO:

🔍 SABABU ZA KAWAIDA:

1. NAMBA SIRI SI SAHIHI
   • Weka namba siri yako ya tarakimu 4 kwa usahihi
   • Ikiwa umesahau, tumia "Umesahau Namba Siri"

2. SALIO HAITOSHI
   • Angalia salio lako la mobile money
   • Hakikisha una kiasi cha kutosha kwa malipo

3. MATATIZO YA MTANDAO
   • Muunganisho wa mtandao dhaifu
   • Jaribu tena baada ya dakika chache
   • Nenda eneo lenye ishara nzuri

4. HUDUMA HAIPATIKANI
   • Njia ya malipo imeshuka kwa muda
   • Jaribu tena baada ya dakika 5-10
   • Angalia muunganisho wa intaneti

✅ CHA KUFANYA:

1. Angalia historia yako ya muamala
2. Jaribu tena kwa namba siri sahihi
3. Wasiliana na msaada ikiwa tatizo linaendelea
4. Tumia "Historia ya Malipo" kuangalia hali

💡 Kidokezo: Ikiwa umetozwa lakini malipo yameshindwa, wasiliana na msaada mara moja!""",
        "embedding": None
    },

    # ============================================
    # ID CARD
    # ============================================
    "id_card": {
        "keywords_en": [
            "id card", "identification card", "digital id", "trader id",
            "kitambulisho", "card", "my id", "digital card", "trader card",
            "view id card", "download id card"
        ],
        "keywords_sw": [
            "kitambulisho", "kadi ya kitambulisho", "kitambulisho cha kidijitali",
            "kitambulisho cha mfanyabiashara", "kadi yangu", "kadi ya mfanyabiashara",
            "tazama kitambulisho", "pakua kitambulisho"
        ],
        "response_en": """🎫 YOUR DMS ID CARD:

📋 WHAT IT CONTAINS:
• Your passport-style photo
• Trader ID number (format: DML-XXXXX-YY)
• Full name
• Phone number
• Business type
• Trading location
• Registration date
• Category (A, B, or C)
• QR code for verification
• Card number, issue date, expiry date

📱 HOW TO VIEW:
1. Login to DMS app
2. Tap "ID Card" from Dashboard quick actions
3. OR go to Profile → My ID Card
4. Tap the card to flip and see both sides

📥 DOWNLOAD & SHARE:
• Download as PNG image
• Share via WhatsApp, Email, etc.
• Show to field officers for verification
• Card includes QR code for instant verification

📅 CARD STATUS:
• Active: Valid and working
• Suspended: Issues need resolution
• Inactive: Registration issues

💡 Tip: Field officers can scan your QR code to verify your payment status instantly!""",
        "response_sw": """🎫 KITAMBULISHO CHAKO CHA DMS:

📋 KINACHOMO:
• Picha yako ya karibu
• Namba ya kitambulisho (muundo: DML-XXXXX-YY)
• Jina kamili
• Namba ya simu
• Aina ya biashara
• Eneo la biashara
• Tarehe ya usajili
• Aina (A, B, au C)
• QR code kwa uthibitisho
• Namba ya kadi, tarehe ya toleo, tarehe ya kuisha

📱 JINSI YA KUKITAZAMA:
1. Ingia kwenye app ya DMS
2. Bonyeza "Kitambulisho" kutoka kwenye vitendo vya haraka vya Dashibodi
3. AU nenda kwa Wasifu → Kitambulisho Changu
4. Bonyeza kadi kuigeuza kuona pande zote

📥 KUPAKUA NA KUSHIRIKI:
• Pakua kama picha ya PNG
• Shiriki kwa WhatsApp, Barua pepe, n.k.
• Onyesha kwa maafisa wa uwanjani kwa uthibitisho
• Kadi ina QR code kwa uthibitisho wa papo hapo

📅 HALI YA KADI:
• Hai: Halali na inafanya kazi
• Imesimamishwa: Kuna matatizo yanayohitaji kutatuliwa
• Haifanyi kazi: Matatizo ya usajili

💡 Kidokezo: Maafisa wa uwanjani wanaweza kuskani QR code yako kuthibitisha hali yako ya malipo mara moja!""",
        "embedding": None
    },

    # ============================================
    # PIN RESET
    # ============================================
    "pin_reset": {
        "keywords_en": [
            "forgot pin", "reset pin", "change pin", "new pin",
            "pin reset", "forgot password", "change password",
            "pin forgotten", "reset my pin", "forgot my pin"
        ],
        "keywords_sw": [
            "namba siri", "sahau namba siri", "badilisha namba siri",
            "namba siri mpya", "kuweka upya namba siri", "namba siri nimesahau",
            "nimesahau namba siri"
        ],
        "response_en": """🔑 PIN RESET PROCESS:

📱 STEP-BY-STEP:

1. On login screen, tap "FORGOT PIN?"
2. Enter your registered PHONE NUMBER
3. Tap "SEND VERIFICATION CODE"
4. You'll receive a 6-digit OTP via SMS
5. Enter the OTP code
6. Tap "VERIFY"
7. Create a NEW 4-digit PIN
8. Confirm your new PIN
9. Tap "RESET PIN"
10. Login with your new PIN

✅ AFTER RESET:
• Your new PIN is active immediately
• Old PIN is no longer valid
• You can now login

⚠️ IMPORTANT SECURITY TIPS:
• Choose a PIN you can remember
• Don't use obvious numbers (1234, 0000, 1111)
• Never share your PIN with anyone
• DMS will never ask for your PIN via phone call or SMS

💡 Tip: Write your PIN down somewhere safe or use a memorable number!""",
        "response_sw": """🔑 KUBADILISHA NAMBA SIRI:

📱 HATUA KWA HATUA:

1. Kwenye screen ya kuingia, bonyeza "UMESAHUA NAMBA SIRI?"
2. Weka NAMBA YAKO YA SIMU iliyosajiliwa
3. Bonyeza "TUMA NAMBA YA UTHIBITISHAJI"
4. Utapokea OTP ya tarakimu 6 kwa SMS
5. Weka namba ya OTP
6. Bonyeza "THIBITISHA"
7. Unda NAMBA SIRI MPYA ya tarakimu 4
8. Thibitisha namba siri yako mpya
9. Bonyeza "WEKA UPYA NAMBA SIRI"
10. Ingia kwa kutumia namba siri yako mpya

✅ BAADA YA KUBADILISHA:
• Namba siri yako mpya inaanza kutumika mara moja
• Namba siri ya zamani haifanyi kazi tena
• Sasa unaweza kuingia

⚠️ VIDOKEZO MUHIMU VYA USALAMA:
• Chagua namba siri unayoweza kukumbuka
• Usitumie nambari dhahiri (1234, 0000, 1111)
• Usishiriki namba siri yako na mtu yeyote
• DMS haitakuuliza namba siri yako kupitia simu au SMS

💡 Kidokezo: Andika namba siri yako mahali salama au tumia nambari unayokumbuka!""",
        "embedding": None
    },

    # ============================================
    # CHANGE PIN
    # ============================================
    "change_pin": {
        "keywords_en": [
            "change pin", "change my pin", "update pin",
            "change password", "new pin"
        ],
        "keywords_sw": [
            "badilisha namba siri", "badilisha namba siri yangu",
            "sasisha namba siri", "namba siri mpya"
        ],
        "response_en": """🔐 CHANGE YOUR PIN:

📱 HOW TO CHANGE:

1. Login to DMS app
2. Go to PROFILE tab
3. Tap "CHANGE PIN"
4. Enter your CURRENT PIN
5. Enter your NEW PIN (4 digits)
6. Confirm your NEW PIN
7. Tap "CHANGE PIN"

✅ AFTER CHANGE:
• New PIN is active immediately
• Use new PIN for all future payments
• Old PIN is no longer valid

⚠️ SECURITY TIPS:
• Change PIN regularly (every 3 months)
• Use a different PIN from previous
• Don't use obvious patterns (1234, 0000)
• Memorize your PIN

💡 Tip: Change your PIN immediately if you suspect someone knows it!""",
        "response_sw": """🔐 BADILISHA NAMBA SIRI YAKO:

📱 JINSI YA KUBADILISHA:

1. Ingia kwenye app ya DMS
2. Nenda kwenye kichupo cha WASIFU
3. Bonyeza "BADILISHA NAMBA SIRI"
4. Weka NAMBA SIRI YAKO YA SASA
5. Weka NAMBA SIRI MPYA (tarakimu 4)
6. Thibitisha NAMBA SIRI MPYA
7. Bonyeza "BADILISHA NAMBA SIRI"

✅ BAADA YA KUBADILISHA:
• Namba siri mpya inaanza kutumika mara moja
• Tumia namba siri mpya kwa malipo yote ya baadaye
• Namba siri ya zamani haifanyi kazi tena

⚠️ VIDOKEZO VYA USALAMA:
• Badilisha namba siri mara kwa mara (kila baada ya miezi 3)
• Tumia namba siri tofauti na ya awali
• Usitumie mifumo dhahiri (1234, 0000)
• Kumbuka namba siri yako

💡 Kidokezo: Badilisha namba siri yako mara moja ukishuku mtu anaijua!""",
        "embedding": None
    },

    # ============================================
    # PIN LOCKED
    # ============================================
    "pin_locked": {
        "keywords_en": [
            "pin locked", "locked out", "blocked", "too many attempts"
        ],
        "keywords_sw": [
            "namba siri imefungwa", "imezuiwa", "majaribio mengi"
        ],
        "response_en": """🔒 YOUR PIN IS LOCKED:

🔍 WHAT HAPPENED:
• You entered the wrong PIN multiple times (5 attempts)
• Your account is temporarily locked for security

📱 HOW TO UNLOCK:

1. Tap "FORGOT PIN?" on the login screen
2. Enter your registered PHONE NUMBER
3. Tap "SEND VERIFICATION CODE"
4. You'll receive a 6-digit OTP via SMS
5. Enter the OTP code
6. Create a NEW 4-digit PIN
7. Confirm your new PIN
8. Tap "RESET PIN"
9. Login with your new PIN

⚠️ SECURITY REMINDER:
• You have 5 attempts before lock
• Each failed attempt counts
• Use "Forgot PIN" if you're unsure

💡 Tip: Write your PIN down somewhere safe!""",
        "response_sw": """🔒 NAMBA SIRI YAKO IMEFUNGWA:

🔍 KILICHOTOKEA:
• Uliweka namba siri isiyo sahihi mara nyingi (majaribio 5)
• Akaunti yako imefungwa kwa muda kwa usalama

📱 JINSI YA KUFUNGUA:

1. Bonyeza "UMESAHUA NAMBA SIRI?" kwenye screen ya kuingia
2. Weka NAMBA YAKO YA SIMU iliyosajiliwa
3. Bonyeza "TUMA NAMBA YA UTHIBITISHAJI"
4. Utapokea OTP ya tarakimu 6 kwa SMS
5. Weka namba ya OTP
6. Unda NAMBA SIRI MPYA ya tarakimu 4
7. Thibitisha namba siri yako mpya
8. Bonyeza "WEKA UPYA NAMBA SIRI"
9. Ingia kwa kutumia namba siri yako mpya

⚠️ KIKUMBUKO CHA USALAMA:
• Una majaribio 5 kabla ya kufungwa
• Kila jaribio lililoshindwa linahesabiwa
• Tumia "Umesahau Namba Siri" kama huna uhakika

💡 Kidokezo: Andika namba siri yako mahali salama!""",
        "embedding": None
    },

    # ============================================
    # APPEALS
    # ============================================
    "appeals": {
        "keywords_en": [
            "appeal", "complaint", "dispute", "submit appeal",
            "wrong levy", "wrong category", "harassment",
            "payment not recorded", "duplicate payment",
            "wrong penalty", "file appeal"
        ],
        "keywords_sw": [
            "rufaa", "malalamiko", "pinga", "wasilisha rufaa",
            "tozo si sahihi", "aina si sahihi", "unyanyasaji",
            "malipo hayajaandikwa", "malipo yamerudiwa",
            "adhabu si sahihi", "wasilisha malalamiko"
        ],
        "response_en": """📝 SUBMIT AN APPEAL:

📱 HOW TO SUBMIT:

1. Login to DMS app
2. Go to PROFILE tab
3. Tap "MY APPEALS"
4. Tap "NEW APPEAL"
5. Select APPEAL TYPE:
   • excuse_request - Excuse Request (when you couldn't pay)
   • wrong_levy - Wrong Levy Amount
   • wrong_penalty - Wrong Penalty
   • payment_not_recorded - Payment Not Recorded
   • duplicate_payment - Duplicate Payment
   • wrong_category - Wrong Category
   • harassment - Harassment Complaint
   • other - Other
6. Write your REASON (detailed, min 10 characters)
7. Upload EVIDENCE (photo/document, optional)
8. Tap "SUBMIT APPEAL"

✅ AFTER SUBMISSION:
• Reference number provided
• Auto-resolution may apply (first time, good history, weekend)
• Authority reviews within 7 days
• SMS and in-app notification on resolution

📌 APPEAL STATUS:
• pending - Waiting for review
• under_review - Being examined
• approved - Accepted
• rejected - Declined
• auto_resolved - Auto-approved by system

💡 Tip: Provide as much detail and evidence as possible for faster resolution!""",
        "response_sw": """📝 WASILISHA RUFAA:

📱 JINSI YA KUWASILISHA:

1. Ingia kwenye app ya DMS
2. Nenda kwenye kichupo cha WASIFU
3. Bonyeza "RUFAA ZANGU"
4. Bonyeza "RUFAA MPYA"
5. Chagua AINA YA RUFAA:
   • excuse_request - Ombi la Msamaha (wakati haukuweza kulipa)
   • wrong_levy - Kiasi Kikosekana
   • wrong_penalty - Adhabu Kikosekana
   • payment_not_recorded - Malipo Hayajaandikwa
   • duplicate_payment - Malipo Yamerudiwa
   • wrong_category - Aina Kikosekana
   • harassment - Unyanyasaji
   • other - Nyingine
6. Andika SABABU yako (kwa undani, angalau herufi 10)
7. Pakia USHAHIDI (picha/hati, si lazima)
8. Bonyeza "WASILISHA RUFAA"

✅ BAADA YA KUWASILISHA:
• Namba ya kumbukumbu inatolewa
• Uamuzi wa moja kwa moja unaweza kutumika (mara ya kwanza, historia nzuri, mwishoni mwa juma)
• Mamlaka inakagua ndani ya siku 7
• Taarifa ya SMS na ndani ya app inapotatuliwa

📌 HALI YA RUFAA:
• inasubiri - Inasubiri kukaguliwa
• inakaguliwa - Inakaguliwa
• imekubaliwa - Imekubaliwa
• imekataliwa - Imekataliwa
• imetatuliwa_otomatiki - Imekubaliwa na mfumo

💡 Kidokezo: Toa maelezo mengi na ushahidi iwezekanavyo kwa uamuzi wa haraka!""",
        "embedding": None
    },

    # ============================================
    # EXCUSE REQUEST
    # ============================================
    "excuse_request": {
        "keywords_en": [
            "excuse", "excuse request", "missed payment",
            "couldn't pay", "sick", "travel", "emergency",
            "bereavement", "holiday"
        ],
        "keywords_sw": [
            "msamaha", "omba msamaha", "kulipa kwa kuchelewa",
            "haikuweza kulipa", "mgonjwa", "safari", "dharura",
            "msiba", "likizo"
        ],
        "response_en": """📅 EXCUSE REQUEST:

📝 WHEN TO REQUEST:
• You were sick
• Family emergency
• Traveling
• Holiday
• Bereavement
• Other valid reasons

📱 HOW TO REQUEST:

1. Go to APPEALS → NEW APPEAL
2. Select "EXCUSE REQUEST"
3. Select the AFFECTED DATES
4. Explain your reason in detail
5. Upload evidence (if available)
6. Submit

✅ AUTO-APPROVAL:
• First time request: Auto-approved
• Good history: Auto-approved
• Weekend/Holiday: Auto-approved
• Emergency with evidence: Auto-approved

⚠️ MANUAL REVIEW:
• Multiple requests
• Suspicious reasons
• No evidence provided

💡 Tip: Provide evidence (doctor's note, travel ticket, etc.) for faster approval!""",
        "response_sw": """📅 OMBI LA MSAMAHA:

📝 LINAPOOMBA:
• Ulikuwa mgonjwa
• Dharura ya familia
• Safari
• Likizo
• Msiba
• Sababu nyingine halali

📱 JINSI YA KUOMBA:

1. Nenda kwa RUFAA → RUFAA MPYA
2. Chagua "OMBI LA MSAMAHA"
3. Chagua TAREHE ZILIZOATHIRIWA
4. Eleza sababu yako kwa undani
5. Pakia ushahidi (ikiwa unayo)
6. Wasilisha

✅ KUKUBALIWA MOJA KWA MOJA:
• Ombi la kwanza: Linakubaliwa moja kwa moja
• Historia nzuri: Inakubaliwa moja kwa moja
• Mwishoni mwa juma/Likizo: Inakubaliwa moja kwa moja
• Dharura na ushahidi: Inakubaliwa moja kwa moja

⚠️ KUKAGULIWA KWA MIKONO:
• Maombi mengi
• Sababu za kutiliwa shaka
• Hakuna ushahidi uliotolewa

💡 Kidokezo: Toa ushahidi (barua ya daktari, tiketi ya safari, n.k.) kwa idhini ya haraka!""",
        "embedding": None
    },

    # ============================================
    # CATEGORIES
    # ============================================
    "categories": {
        "keywords_en": [
            "category", "categories", "levy category", "category a",
            "category b", "category c", "aina", "levy rate",
            "my category", "what category"
        ],
        "keywords_sw": [
            "aina", "kategoria", "aina za tozo", "aina a",
            "aina b", "aina c", "kiwango cha tozo",
            "aina yangu", "aina gani"
        ],
        "response_en": """📊 LEVY CATEGORIES (FIXED RATES):

🟢 CATEGORY A:
• Daily Levy: 500 TZS
• Monthly Levy: 15,000 TZS
• For: Fruits, vegetables, small items traders
• Physical setup: Makeshift/Street

🟡 CATEGORY B:
• Daily Levy: 1,000 TZS
• Monthly Levy: 30,000 TZS
• For: Clothes, phone accessories, cooked food traders
• Physical setup: Market stall

🔴 CATEGORY C:
• Daily Levy: 2,000 TZS
• Monthly Levy: 60,000 TZS
• For: Electronics, furniture, wholesale traders
• Physical setup: Permanent shop

📌 HOW YOUR CATEGORY IS DETERMINED:
1. Estimated sales
2. Business type
3. Physical setup
4. Trading location

📌 FIXED LEVY SYSTEM:
• NO percentage calculations
• NO monthly declarations needed
• Pay the fixed rate for your category

💡 Tip: Your category is shown on your dashboard and ID card!""",
        "response_sw": """📊 AINA ZA TOZO (VIWANGO VISIVYOBADILIKA):

🟢 AINA A:
• Tozo ya Siku: 500 TZS
• Tozo ya Mwezi: 15,000 TZS
• Kwa: Wauza matunda, mboga, vitu vidogo
• Mpangilio: Banda/Mtaani

🟡 AINA B:
• Tozo ya Siku: 1,000 TZS
• Tozo ya Mwezi: 30,000 TZS
• Kwa: Wauza nguo, vifaa vya simu, chakula kilichopikwa
• Mpangilio: Duka Sokoni

🔴 AINA C:
• Tozo ya Siku: 2,000 TZS
• Tozo ya Mwezi: 60,000 TZS
• Kwa: Wauza vifaa vya elektroniki, samani, biashara ya jumla
• Mpangilio: Duka la Kudumu

📌 JINSI AINA YAKO INAAMULIWA:
1. Makisio ya mauzo
2. Aina ya biashara
3. Mpangilio wa biashara
4. Eneo la biashara

📌 MFUMO WA VIWANGO VISIVYOBADILIKA:
• HAKUNA hesabu za asilimia
• HAKUNA matangazo ya mwezi yanayohitajika
• Lipa kiwango kisichobadilika cha aina yako

💡 Kidokezo: Aina yako inaonyeshwa kwenye dashibodi na kitambulisho chako!""",
        "embedding": None
    },

    # ============================================
    # LEVY CALCULATION
    # ============================================
    "levy_calculation": {
        "keywords_en": [
            "how is levy calculated", "levy calculation", "calculate levy",
            "how much to pay", "levy formula"
        ],
        "keywords_sw": [
            "tozo inahesabiwaje", "hesabu ya tozo", "kokotoa tozo",
            "kulipa kiasi gani", "formula ya tozo"
        ],
        "response_en": """🧮 HOW LEVY IS CALCULATED (FIXED RATES):

📊 CALCULATION FORMULA:

Your levy = Category Fixed Rate

💰 FIXED RATES BY CATEGORY:
• Category A: 500 TZS/day (15,000 TZS/month)
• Category B: 1,000 TZS/day (30,000 TZS/month)
• Category C: 2,000 TZS/day (60,000 TZS/month)

📝 EXAMPLES:

EXAMPLE 1:
• Your category: A
• Daily levy: 500 TZS
• Monthly levy: 500 × 30 = 15,000 TZS

EXAMPLE 2:
• Your category: B
• Daily levy: 1,000 TZS
• Monthly levy: 1,000 × 30 = 30,000 TZS

EXAMPLE 3:
• Your category: C
• Daily levy: 2,000 TZS
• Monthly levy: 2,000 × 30 = 60,000 TZS

📌 KEY POINTS:
• FIXED rates - NO percentage calculations
• NO monthly sales declarations needed
• Rate is determined by your category
• Category is set during registration

💡 Tip: Your category is based on your estimated sales during registration!""",
        "response_sw": """🧮 TOZO INAHESABIWAJE (VIWANGO VISIVYOBADILIKA):

📊 FORMULA YA TOZO:

Tozo yako = Kiwango Kisichobadilika cha Aina Yako

💰 VIWANGO VISIVYOBADILIKA KWA AINA:
• Aina A: 500 TZS/siku (15,000 TZS/mwezi)
• Aina B: 1,000 TZS/siku (30,000 TZS/mwezi)
• Aina C: 2,000 TZS/siku (60,000 TZS/mwezi)

📝 MIFANO:

MFANO 1:
• Aina yako: A
• Tozo ya siku: 500 TZS
• Tozo ya mwezi: 500 × 30 = 15,000 TZS

MFANO 2:
• Aina yako: B
• Tozo ya siku: 1,000 TZS
• Tozo ya mwezi: 1,000 × 30 = 30,000 TZS

MFANO 3:
• Aina yako: C
• Tozo ya siku: 2,000 TZS
• Tozo ya mwezi: 2,000 × 30 = 60,000 TZS

📌 MAELEZO MUHIMU:
• VIWANGO VISIVYOBADILIKA - HAKUNA hesabu za asilimia
• HAKUNA matangazo ya mauzo ya mwezi yanayohitajika
• Kiwango kinaamuliwa na aina yako
• Aina imewekwa wakati wa usajili

💡 Kidokezo: Aina yako inategemea makisio yako ya mauzo wakati wa usajili!""",
        "embedding": None
    },

    # ============================================
    # NEWS
    # ============================================
    "news": {
        "keywords_en": [
            "news", "announcement", "updates", "latest news",
            "read news", "news and updates"
        ],
        "keywords_sw": [
            "habari", "tangazo", "sasisho", "habari mpya",
            "soma habari", "habari na sasisho"
        ],
        "response_en": """📰 NEWS & ANNOUNCEMENTS:

📱 HOW TO VIEW NEWS:

1. Login to DMS app
2. Tap "NEWS" from Dashboard quick actions
3. OR go to Profile → News

📋 NEWS CATEGORIES:
• 📢 Announcement - Official information
• 🤝 Opportunity - Business opportunities
• ✅ Inspection - Inspection information
• 📅 Event - Events and meetings
• 📚 Training - Training and workshops

📌 FEATURES:
• Unread news has a red dot
• Tap to read full article
• Share news with others
• View count shows popularity

💡 Tip: Check news regularly for important updates and announcements!""",
        "response_sw": """📰 HABARI NA MATANGAZO:

📱 JINSI YA KUANGALIA HABARI:

1. Ingia kwenye app ya DMS
2. Bonyeza "HABARI" kutoka kwenye vitendo vya haraka vya Dashibodi
3. AU nenda kwa Wasifu → Habari

📋 KATEGORIA ZA HABARI:
• 📢 Tangazo - Taarifa rasmi
• 🤝 Fursa - Fursa za biashara
• ✅ Ukaguzi - Taarifa za ukaguzi
• 📅 Tukio - Matukio na mikutano
• 📚 Mafunzo - Mafunzo na warsha

📌 VIPENGELE:
• Habari ambazo hazijasomwa zina nukta nyekundu
• Bonyeza kusoma makala kamili
• Shiriki habari na wengine
• Idadi ya kutazamwa inaonyesha umaarufu

💡 Kidokezo: Angalia habari mara kwa mara kwa sasisho na matangazo muhimu!""",
        "embedding": None
    },

    # ============================================
    # CONTACT
    # ============================================
    "contact": {
        "keywords_en": [
            "contact", "support", "help", "phone", "email",
            "office", "ward office", "customer care", "assistance",
            "help desk"
        ],
        "keywords_sw": [
            "wasiliana", "msaada", "simu", "barua pepe",
            "ofisi", "ofisi ya kata", "huduma kwa wateja",
            "usaidizi", "dawati la msaada"
        ],
        "response_en": """📞 CONTACT DMS SUPPORT:

📱 OFFICIAL CHANNELS:

1. EMAIL:
   • digitalmicrolevysystem@gmail.com
   • Response within 24 hours

2. PHONE:
   • 0772 117 784 (Toll-free)
   • Available during office hours

3. PHYSICAL OFFICES:
   • Zanzibar Municipal Council
   • Department of Small Trader Levy Collection
   • Your Local Ward Office

🕐 OFFICE HOURS:
• Monday - Friday: 8:00 AM - 5:00 PM
• Saturday: 9:00 AM - 1:00 PM
• Sunday: CLOSED

📌 IN-APP SUPPORT:
• Appeals feature for specific cases
• News section for announcements
• This AI Assistant for general questions

💡 Tip: For urgent issues, call the toll-free number during office hours!""",
        "response_sw": """📞 WASILIANA NA MSAADA WA DMS:

📱 NJIA RASMI:

1. BARUA PEPE:
   • digitalmicrolevysystem@gmail.com
   • Jibu ndani ya saa 24

2. SIMU:
   • 0772 117 784 (Bure)
   • Inapatikana wakati wa saa za kazi

3. OFISI ZA KIKUU:
   • Halmashauri ya Mji wa Zanzibar
   • Idara ya Ukusanyaji wa Kodi Ndogo
   • Ofisi yako ya Kata

🕐 SAA ZA KAZI:
• Jumatatu - Ijumaa: 8:00 AM - 5:00 PM
• Jumamosi: 9:00 AM - 1:00 PM
• Jumapili: IMEFUNGWA

📌 MSAADA NDANI YA APP:
• Kipengele cha Rufaa kwa kesi maalum
• Sehemu ya Habari kwa matangazo
• Msaidizi huyu wa AI kwa maswali ya jumla

💡 Kidokezo: Kwa masuala ya dharura, piga simu namba ya bure wakati wa saa za kazi!""",
        "embedding": None
    },

    # ============================================
    # ABOUT DMS
    # ============================================
    "about": {
        "keywords_en": [
            "about", "what is dms", "system information", "dms information",
            "about dms", "introduction"
        ],
        "keywords_sw": [
            "kuhusu", "dms ni nini", "taarifa za mfumo", "taarifa za dms",
            "kuhusu dms", "utangulizi"
        ],
        "response_en": """ℹ️ ABOUT DMS:

📌 DIGITAL MICRO-LEVY SYSTEM (DMS)

DMS is a comprehensive digital solution for managing micro-levy collections from small traders using FIXED LEVY rates.

🎯 PURPOSE:
To formalize, simplify, and streamline micro-levy collection for small traders, making it easier for traders to comply and for authorities to collect revenue.

📱 KEY FEATURES:
1. Trader Registration - Easy onboarding
2. Digital ID Cards - Official identification
3. Fixed Levy Payments - 500/1000/2000 TZS rates
4. Appeals Management - Complaint handling
5. Excuse Requests - For missed payments
6. News & Announcements - Important updates
7. AI Assistant - 24/7 support
8. Real-time Verification - QR code scanning

📌 FIXED LEVY SYSTEM:
• Category A: 500 TZS/day (15,000 TZS/month)
• Category B: 1,000 TZS/day (30,000 TZS/month)
• Category C: 2,000 TZS/day (60,000 TZS/month)
• NO monthly sales declarations needed!

👥 USERS:
• Small traders
• Authority staff
• System administrators

💡 DMS is designed to be simple, accessible, and efficient for all traders!""",
        "response_sw": """ℹ️ KUHUSU DMS:

📌 MFUMO WA TOZO NDOGO (DMS)

DMS ni suluhisho kamili la kidijitali la kusimamia ukusanyaji wa tozo ndogo kutoka kwa wafanyabiashara wadogo kwa kutumia VIWANGO VISIVYOBADILIKA.

🎯 LENGO:
Kurasimisha, kurahisisha, na kuboresha ukusanyaji wa tozo ndogo kwa wafanyabiashara wadogo.

📱 VIPENGELE VIKUU:
1. Usajili wa Wafanyabiashara - Kujiandikisha kwa urahisi
2. Vitambulisho vya Kidijitali - Utambulisho rasmi
3. Malipo ya Tozo - Viwango 500/1000/2000 TZS
4. Usimamizi wa Rufaa - Kushughulikia malalamiko
5. Maombi ya Msamaha - Kwa siku zilizokosa
6. Habari na Matangazo - Sasisho muhimu
7. Msaidizi wa AI - Msaada 24/7
8. Uthibitisho wa wakati halisi - Kuskani QR code

📌 MFUMO WA VIWANGO VISIVYOBADILIKA:
• Aina A: 500 TZS/siku (15,000 TZS/mwezi)
• Aina B: 1,000 TZS/siku (30,000 TZS/mwezi)
• Aina C: 2,000 TZS/siku (60,000 TZS/mwezi)
• HAKUNA matangazo ya mauzo ya mwezi yanayohitajika!

👥 WATUMIAJI:
• Wafanyabiashara wadogo
• Wafanyakazi wa mamlaka
• Wasimamizi wa mfumo

💡 DMS imeundwa kuwa rahisi, inayopatikana, na yenye ufanisi kwa wafanyabiashara wote!""",
        "embedding": None
    },

    # ============================================
    # HELP
    # ============================================
    "help": {
        "keywords_en": [
            "help", "help me", "support", "guide", "tutorial",
            "how to", "instructions"
        ],
        "keywords_sw": [
            "msaada", "nisaidie", "usaidizi", "mwongozo", "mafunzo",
            "jinsi ya", "maelekezo"
        ],
        "response_en": """🆘 HOW CAN I HELP YOU?

📌 I CAN ASSIST YOU WITH:

💳 PAYMENTS
• How to pay your levy (FIXED RATES)
• Payment methods (Levypesa, Airtel, M-Pesa)
• Payment amounts by category (500/1000/2000 TZS)
• Daily vs Monthly payment

📝 REGISTRATION
• How to register as a trader
• Registration requirements
• Photo and PIN setup

🎫 ID CARD
• How to view your ID card
• How to download and share
• Card status and verification

🔑 PIN MANAGEMENT
• How to change PIN
• How to reset forgotten PIN
• PIN locked? Here's how to unlock
• PIN security tips

📋 APPEALS
• How to submit an appeal
• Appeal types and process
• Track appeal status

📅 EXCUSE REQUESTS
• When to request an excuse
• How to submit an excuse request
• Auto-approval rules

📰 NEWS
• View latest announcements
• News categories

📞 CONTACT
• Support channels
• Office hours

💡 Just type your question and I'll help!""",
        "response_sw": """🆘 NINAKUSALDIAJE?

📌 NINAWEZA KUKUSALDIA KWA:

💳 MALIPO
• Jinsi ya kulipa tozo yako (VIWANGO VISIVYOBADILIKA)
• Njia za malipo (Levypesa, Airtel, M-Pesa)
• Kiasi cha malipo kwa aina (500/1000/2000 TZS)
• Malipo ya kila siku vs mwezi

📝 USAJILI
• Jinsi ya kujisajili kama mfanyabiashara
• Mahitaji ya usajili
• Usanidi wa picha na namba siri

🎫 KITAMBULISHO
• Jinsi ya kutazama kitambulisho chako
• Jinsi ya kupakua na kushiriki
• Hali ya kadi na uthibitisho

🔑 USIMAMIZI WA NAMBA SIRI
• Jinsi ya kubadilisha namba siri
• Jinsi ya kuweka upya namba siri iliyosahaulika
• Namba siri imefungwa? Jinsi ya kufungua
• Vidokezo vya usalama wa namba siri

📋 RUFAA
• Jinsi ya kuwasilisha rufaa
• Aina za rufaa na mchakato
• Kufuatilia hali ya rufaa

📅 MAOMBI YA MSAMAHA
• Lini kuomba msamaha
• Jinsi ya kuwasilisha ombi la msamaha
• Sheria za kukubaliwa moja kwa moja

📰 HABARI
• Tazama matangazo ya hivi karibuni
• Aina za habari

📞 WASILIANA
• Njia za msaada
• Saa za kazi

💡 Andika swali lako tu na nitakusaidia!""",
        "embedding": None
    },

    # ============================================
    # GREETING
    # ============================================
    "greeting": {
        "keywords_en": [
            "hello", "hi", "hey", "good morning", "good afternoon",
            "good evening", "yo", "what's up"
        ],
        "keywords_sw": [
            "jambo", "habari", "mambo", "vipi", "shwari",
            "sijambo", "hujambo", "habari yako", "njema"
        ],
        "response_en": """👋 Hello! Welcome to DMS - Digital Micro-Levy System!

I'm your AI Assistant, here to help with all things DMS.

📌 You can ask me about:
• Registration
• Payments (FIXED RATES: 500/1000/2000 TZS)
• ID Cards
• PIN Reset
• Appeals
• Excuse Requests
• News & Updates
• Contact Support

💡 What would you like to know today?""",
        "response_sw": """👋 Jambo! Karibu kwenye DMS - Mfumo wa Tozo Ndogo!

Mimi ni Msaidizi wako wa AI, niko hapa kukusaidia na kila kitu cha DMS.

📌 Unaweza kuniuliza kuhusu:
• Usajili
• Malipo (VIWANGO VISIVYOBADILIKA: 500/1000/2000 TZS)
• Vitambulisho
• Kubadilisha namba siri
• Rufaa
• Maombi ya Msamaha
• Habari na Sasisho
• Wasiliana na Msaada

💡 Ungependa kujua nini leo?""",
        "embedding": None
    },

    # ============================================
    # THANK YOU
    # ============================================
    "thank_you": {
        "keywords_en": [
            "thank", "thanks", "thank you", "appreciate", "grateful",
            "thanks a lot", "thankyou"
        ],
        "keywords_sw": [
            "asante", "shukrani", "asante sana", "nafurahi", "naashukuru"
        ],
        "response_en": """😊 You're most welcome! It's my pleasure to help you.

🌟 I'm glad I could assist you today.

💡 If you have any more questions about DMS, don't hesitate to ask.

📌 Remember:
• Pay your levy daily (500/1000/2000 TZS fixed rates)
• Keep your PIN safe
• Check news regularly
• Submit appeals if needed

Karibu tena! 🙏""",
        "response_sw": """😊 Karibu sana! Ni furaha yangu kukusaidia.

🌟 Nimefurahi kuweza kukusaidia leo.

💡 Ikiwa una maswali zaidi kuhusu DMS, usisite kuuliza.

📌 Kumbuka:
• Lipa tozo yako kila siku (viwango 500/1000/2000 TZS)
• Hifadhi namba siri yako salama
• Angalia habari mara kwa mara
• Wasilisha rufaa ikiwa inahitajika

Karibu tena! 🙏""",
        "embedding": None
    },

    # ============================================
    # FALLBACK
    # ============================================
    "fallback": {
        "keywords_en": [],
        "keywords_sw": [],
        "response_en": """🤔 I'm sorry, I didn't understand your question.

📌 I can help you with:
• Registration - How to register as a trader
• Payment - How to pay your levy (FIXED RATES 500/1000/2000 TZS)
• ID Card - How to view, download, or share your ID
• PIN Reset - How to reset forgotten PIN or unlock
• Appeals - How to submit or track appeals
• Excuse Requests - How to request an excuse for missed days
• Categories - Levy categories and fixed rates
• Contact - How to reach DMS support

💡 Please try asking your question in a different way or choose a topic from above.

How can I help you today?""",
        "response_sw": """🤔 Samahani, sikuelewa swali lako.

📌 Ninaweza kukusaidia na:
• Usajili - Jinsi ya kujisajili kama mfanyabiashara
• Malipo - Jinsi ya kulipa tozo yako (VIWANGO 500/1000/2000 TZS)
• Kitambulisho - Jinsi ya kutazama, kupakua, au kushiriki kitambulisho chako
• Namba Siri - Jinsi ya kuweka upya au kufungua namba siri
• Rufaa - Jinsi ya kuwasilisha au kufuatilia rufaa
• Maombi ya Msamaha - Jinsi ya kuomba msamaha kwa siku zilizokosa
• Aina - Aina za tozo na viwango visivyobadilika
• Wasiliana - Jinsi ya kuwasiliana na msaada wa DMS

💡 Tafadhali jaribu kuuliza swali lako kwa njia tofauti au chagua mada kutoka hapo juu.

Naweza kukusaidia vipi leo?""",
        "embedding": None
    }
}


# ============================================
# HELPER FUNCTIONS
# ============================================

def get_response(intent_name, language='en'):
    """Get response for a specific intent"""
    intent = INTENTS.get(intent_name)
    if not intent:
        intent = INTENTS['fallback']
    
    if language == 'sw':
        return intent.get('response_sw', INTENTS['fallback']['response_sw'])
    else:
        return intent.get('response_en', INTENTS['fallback']['response_en'])


def get_intent_by_keyword(keyword, language='en'):
    """Find intent by keyword"""
    keyword_lower = keyword.lower().strip()
    for intent_name, intent_data in INTENTS.items():
        if language == 'sw':
            keywords = intent_data.get('keywords_sw', [])
        else:
            keywords = intent_data.get('keywords_en', [])
        
        for kw in keywords:
            if kw.lower() in keyword_lower or keyword_lower in kw.lower():
                return intent_name
    return 'fallback'


def get_all_questions(language='en'):
    """Get all questions for training embeddings"""
    questions = []
    labels = []
    
    for intent_name, intent_data in INTENTS.items():
        if language == 'sw':
            keywords = intent_data.get('keywords_sw', [])
        else:
            keywords = intent_data.get('keywords_en', [])
        
        for keyword in keywords:
            if keyword:
                questions.append(keyword)
                labels.append(intent_name)
    
    return questions, labels


def get_intent_list():
    """Get list of all intents with descriptions"""
    intents = []
    for intent_name, intent_data in INTENTS.items():
        if intent_name == 'fallback':
            continue
        intents.append({
            'name': intent_name,
            'keywords_en': intent_data.get('keywords_en', [])[:3],
            'keywords_sw': intent_data.get('keywords_sw', [])[:3],
            'has_response': bool(intent_data.get('response_en'))
        })
    return intents