# apps/engagement/ai/knowledge_base.py

"""
DMS KNOWLEDGE BASE - Q&A Database
"""

INTENTS = {
    "ai_identity": {
        "keywords_en": ["who are you", "what are you", "are you human", "your name", "ai", "assistant", "robot", "chatbot"],
        "keywords_sw": ["wewe ni nani", "wewe ni mtu", "wewe ni robot", "jina lako", "ai", "msaidizi", "robot"],
        "response_en": "I am DMS AI Assistant, an artificial intelligence chatbot created by the ICT Department. I am not a human. I can help you with registration, payments, declarations, ID cards, PIN reset, appeals, and more.",
        "response_sw": "Mimi ni Msaidizi wa AI wa DMS, chatbot ya akili bandia iliyoundwa na Idara ya TEHAMA. Mimi si binadamu. Ninaweza kukusaidia na usajili, malipo, matangazo, vitambulisho, kubadilisha namba siri, rufaa, na zaidi.",
        "embedding": None
    },
    "registration": {
        "keywords_en": ["register", "registration", "sign up", "create account", "how to register", "new account", "become trader"],
        "keywords_sw": ["jisajili", "usajili", "sajili", "fungua akaunti", "jinsi ya kujisajili", "akaunti mpya", "kuwa mfanyabiashara"],
        "response_en": "To register as a trader in DMS:\n\n1. Download the DMS app from Play Store\n2. Tap Register on the welcome screen\n3. Enter your full name\n4. Enter your phone number\n5. Enter email (optional)\n6. Select business type\n7. Select physical setup\n8. Enter estimated monthly sales in TZS\n9. Enter your trading location\n10. Create a 4-digit PIN\n11. Confirm your PIN\n12. Upload your profile photo\n13. Agree to Terms and Conditions\n14. Tap Register\n15. Enter OTP sent to your phone\n\nAfter successful registration, your ID card will be generated automatically.",
        "response_sw": "Kujisajili kama mfanyabiashara kwenye DMS:\n\n1. Pakua app ya DMS kutoka Play Store\n2. Bonyeza Jisajili kwenye screen ya kwanza\n3. Weka jina lako kamili\n4. Weka namba yako ya simu\n5. Weka barua pepe (si lazima)\n6. Chagua aina ya biashara\n7. Chagua mpangilio wa biashara\n8. Weka mauzo yako ya kukadiriwa kwa mwezi kwa TZS\n9. Weka eneo lako la biashara\n10. Unda namba siri ya tarakimu 4\n11. Thibitisha namba siri yako\n12. Pakia picha yako ya wasifu\n13. Kubali Sheria na Masharti\n14. Bonyeza Jisajili\n15. Weka OTP iliyotumwa kwa simu yako\n\nBaada ya usajili kufanikiwa, kitambulisho chako kitatengenezwa kiotomatiki.",
        "embedding": None
    },
    "payment": {
        "keywords_en": ["pay", "payment", "levy", "tozo", "pay levy", "how to pay", "make payment", "daily levy"],
        "keywords_sw": ["lipa", "malipo", "tozo", "kulipa", "jinsi ya kulipa", "tozo ya leo"],
        "response_en": "To pay your levy in DMS:\n\n1. Login to the DMS app\n2. On your dashboard, you will see Today's Levy amount\n3. Tap the PAY LEVY NOW button or Tap to Pay button\n4. Select your preferred payment method: Levypesa, Airtel Money, or M-Pesa\n5. Tap Confirm Payment\n6. Enter your 4-digit PIN\n7. Confirm the payment\n8. You will receive a digital receipt immediately\n\nYour payment status will be updated in real-time. Field officers can verify your payment by scanning the QR code on your ID card.",
        "response_sw": "Kulipa tozo yako kwenye DMS:\n\n1. Ingia kwenye app ya DMS\n2. Kwenye dashibodi yako, utaona kiasi cha Tozo ya Leo\n3. Bonyeza kitufe cha LIPA TOZO SASA au Bonyeza Kulipa\n4. Chagua njia yako ya malipo: Levypesa, Airtel Money, au M-Pesa\n5. Bonyeza Thibitisha Malipo\n6. Weka namba siri yako ya tarakimu 4\n7. Thibitisha malipo\n8. Utapokea risiti ya kidijitali mara moja\n\nHali yako ya malipo itasasishwa kwa wakati halisi. Maafisa wa uwanjani wanaweza kuthibitisha malipo yako kwa kuskani QR code kwenye kitambulisho chako.",
        "embedding": None
    },
    "declaration": {
        "keywords_en": ["declare", "declaration", "sales", "declare sales", "monthly sales", "sales declaration"],
        "keywords_sw": ["tangaza", "tangazo", "mauzo", "tangaza mauzo", "mauzo ya mwezi", "tangazo la mauzo"],
        "response_en": "To declare your monthly sales:\n\n1. Login to DMS app\n2. Tap the Declare tab on the bottom navigation\n3. Select the month and year for declaration\n4. Enter your total sales amount for that month in TZS\n5. Tap Submit Declaration\n6. The system will automatically calculate your levy\n7. You will see your calculated levy amount\n8. Tap Go to Payment to pay your levy\n\nNote: You must declare your sales between the 25th and 30th of each month. Late declaration may incur penalties.",
        "response_sw": "Kutangaza mauzo yako ya mwezi:\n\n1. Ingia kwenye app ya DMS\n2. Bonyeza kichupo cha Tangaza kwenye urambazaji wa chini\n3. Chagua mwezi na mwaka wa kutangaza\n4. Weka jumla ya mauzo yako kwa mwezi huo kwa TZS\n5. Bonyeza Wasilisha Tangazo\n6. Mfumo utakokotoa tozo yako kiotomatiki\n7. Utaona kiasi cha tozo yako kilichokokotolewa\n8. Bonyeza Enda Kulipa kulipa tozo yako\n\nKumbuka: Lazima utangaze mauzo yako kati ya tarehe 25 na 30 ya kila mwezi. Kutangaza kwa kuchelewa kunaweza kusababisha adhabu.",
        "embedding": None
    },
    "id_card": {
        "keywords_en": ["id card", "identification card", "digital id", "trader id", "kitambulisho", "card", "my id", "digital card"],
        "keywords_sw": ["kitambulisho", "kadi ya kitambulisho", "kitambulisho cha kidijitali", "kitambulisho cha mfanyabiashara", "kadi yangu"],
        "response_en": "Your DMS ID Card:\n\n- Generated automatically after successful registration\n- Contains your photo, trader ID, full name, phone number, business type, location, registration date, and category\n- Includes a QR code that field officers can scan to verify your payment status\n- Has front and back sides with card number, issue date, and expiry date (valid for 1 year)\n- Can be viewed from Dashboard or Profile section\n- Can be downloaded as PNG or shared\n\nTo view your ID card:\n1. Login to DMS app\n2. Tap ID Card from Dashboard quick actions or from Profile menu\n3. Flip to see both front and back sides",
        "response_sw": "Kitambulisho chako cha DMS:\n\n- Kinatengenezwa kiotomatiki baada ya usajili kufanikiwa\n- Kinazo picha yako, kitambulisho chako, jina kamili, namba ya simu, aina ya biashara, eneo, tarehe ya usajili, na aina yako\n- Kinayo QR code ambayo maafisa wa uwanjani wanaweza kuskani ili kuthibitisha hali yako ya malipo\n- Ina pande za mbele na nyuma zenye namba ya kadi, tarehe ya toleo, na tarehe ya kuisha (inatumika kwa mwaka 1)\n- Unaweza kukitazama kutoka Dashibodi au sehemu ya Wasifu\n- Unaweza kukipakua kama PNG au kukishiriki\n\nKukitazama kitambulisho chako:\n1. Ingia kwenye app ya DMS\n2. Bonyeza Kitambulisho kutoka kwenye vitendo vya haraka vya Dashibodi au kutoka kwenye menyu ya Wasifu\n3. Geuza kuona pande zote za mbele na nyuma",
        "embedding": None
    },
    "pin_reset": {
        "keywords_en": ["forgot pin", "reset pin", "change pin", "new pin", "pin reset", "forgot password", "change password"],
        "keywords_sw": ["namba siri", "sahau namba siri", "badilisha namba siri", "namba siri mpya", "kuweka upya namba siri"],
        "response_en": "To reset your PIN if forgotten:\n\n1. On the login screen, tap Forgot PIN\n2. Enter your registered phone number\n3. Tap Send Verification Code\n4. You will receive a 6-digit OTP via SMS\n5. Enter the OTP code\n6. Tap Verify\n7. Create a new 4-digit PIN\n8. Confirm your new PIN\n9. Tap Reset PIN\n10. You can now login with your new PIN\n\nNote: Keep your PIN secure and do not share it with anyone. DMS will never ask for your PIN via phone call or SMS.",
        "response_sw": "Kuweka upya namba siri yako ikiwa umesahau:\n\n1. Kwenye screen ya kuingia, bonyeza Umesahau Namba Siri\n2. Weka namba yako ya simu iliyosajiliwa\n3. Bonyeza Tuma Namba ya Uthibitishaji\n4. Utapokea OTP ya tarakimu 6 kupitia SMS\n5. Weka namba ya OTP\n6. Bonyeza Thibitisha\n7. Unda namba siri mpya ya tarakimu 4\n8. Thibitisha namba siri yako mpya\n9. Bonyeza Weka Upya Namba Siri\n10. Sasa unaweza kuingia kwa kutumia namba siri yako mpya\n\nKumbuka: Hifadhi namba siri yako kwa usalama na usiishiriki na mtu yeyote. DMS haitakuuliza namba siri yako kupitia simu au SMS.",
        "embedding": None
    },
    "appeals": {
        "keywords_en": ["appeal", "complaint", "dispute", "submit appeal", "wrong levy", "wrong category", "harassment"],
        "keywords_sw": ["rufaa", "malalamiko", "pinga", "wasilisha rufaa", "tozo si sahihi", "aina si sahihi", "unyanyasaji"],
        "response_en": "To submit an appeal:\n\n1. Login to DMS app\n2. Go to Profile tab\n3. Tap My Appeals\n4. Tap Submit Appeal\n5. Select appeal type\n6. Write your reason for appeal in detail\n7. Upload evidence (photo/document) if available\n8. Tap Submit Appeal\n9. You will receive a reference number\n10. Authority will review your appeal and respond within 7 days\n11. You will be notified via SMS and in-app notification when resolved\n\nAppeal status can be tracked in My Appeals section.",
        "response_sw": "Kuwasilisha rufaa:\n\n1. Ingia kwenye app ya DMS\n2. Nenda kwenye kichupo cha Wasifu\n3. Bonyeza Rufaa Zangu\n4. Bonyeza Wasilisha Rufaa\n5. Chagua aina ya rufaa\n6. Andika sababu yako ya rufaa kwa undani\n7. Pakia ushahidi (picha/hati) kama upo\n8. Bonyeza Wasilisha Rufaa\n9. Utapokea namba ya kumbukumbu\n10. Mamlaka itakagua rufaa yako na kujibu ndani ya siku 7\n11. Utapata taarifa kwa SMS na taarifa za ndani ya app itakapotatuliwa\n\nHali ya rufaa inaweza kufuatiliwa kwenye sehemu ya Rufaa Zangu.",
        "embedding": None
    },
    "categories": {
        "keywords_en": ["category", "categories", "levy category", "category a", "category b", "category c", "aina", "levy rate"],
        "keywords_sw": ["aina", "kategoria", "aina za tozo", "aina a", "aina b", "aina c", "kiwango cha tozo"],
        "response_en": "DMS has three levy categories based on estimated monthly sales:\n\nCATEGORY A:\n- Percentage: 1 percent of sales\n- Daily minimum: 500 TZS\n- Monthly minimum: 15,000 TZS\n- For: Fruits, vegetables, small items traders\n\nCATEGORY B:\n- Percentage: 2 percent of sales\n- Daily minimum: 1,000 TZS\n- Monthly minimum: 30,000 TZS\n- For: Clothes, phone accessories, cooked food traders\n\nCATEGORY C:\n- Percentage: 3 percent of sales\n- Daily minimum: 2,000 TZS\n- Monthly minimum: 60,000 TZS\n- For: Electronics, furniture, wholesale traders\n\nYour category is determined during registration based on your estimated monthly sales.",
        "response_sw": "DMS ina aina tatu za tozo kulingana na mauzo ya kukadiriwa kwa mwezi:\n\nAINA A:\n- Asilimia: 1 asilimia ya mauzo\n- Kiwango cha chini cha siku: 500 TZS\n- Kiwango cha chini cha mwezi: 15,000 TZS\n- Kwa: Wauza matunda, mboga, vitu vidogo\n\nAINA B:\n- Asilimia: 2 asilimia ya mauzo\n- Kiwango cha chini cha siku: 1,000 TZS\n- Kiwango cha chini cha mwezi: 30,000 TZS\n- Kwa: Wauza nguo, vifaa vya simu, chakula kilichopikwa\n\nAINA C:\n- Asilimia: 3 asilimia ya mauzo\n- Kiwango cha chini cha siku: 2,000 TZS\n- Kiwango cha chini cha mwezi: 60,000 TZS\n- Kwa: Wauza vifaa vya elektroniki, samani, biashara ya jumla\n\nAina yako imedhamiriwa wakati wa usajili kulingana na mauzo yako ya kukadiriwa kwa mwezi.",
        "embedding": None
    },
    "contact": {
        "keywords_en": ["contact", "support", "help", "phone", "email", "office", "ward office", "customer care"],
        "keywords_sw": ["wasiliana", "msaada", "simu", "barua pepe", "ofisi", "ofisi ya kata", "huduma kwa wateja"],
        "response_en": "How to contact DMS Support:\n\nOFFICIAL CHANNELS:\n- Email: digitalmicrolevysystem@gmail.com\n- Phone: 0772 117 784 (Toll-free)\n\nPHYSICAL OFFICES:\n- Zanzibar Municipal Council\n- Department of Small Trader Levy Collection\n- Your Local Ward Office\n\nIN-APP SUPPORT:\n- Use Appeals feature for specific cases\n- Check News section for announcements\n- Use this AI Assistant for general questions\n\nOffice hours: Monday to Friday 8am to 5pm, Saturday 9am to 1pm, Sunday closed.",
        "response_sw": "Jinsi ya Kuwasiliana na Msaada wa DMS:\n\nNJIA RASMI:\n- Barua pepe: digitalmicrolevysystem@gmail.com\n- Simu: 0772 117 784 (Bure)\n\nOFISI ZA KIKUU:\n- Halmashauri ya Mji wa Zanzibar\n- Idara ya Ukusanyaji wa Kodi Ndogo\n- Ofisi yako ya Kata\n\nMSAADA NDANI YA APP:\n- Tumia kipengele cha Rufaa kwa kesi maalum\n- Angalia sehemu ya Habari kwa matangazo\n- Tumia Msaidizi huyu wa AI kwa maswali ya jumla\n\nMasaa ya kazi: Jumatatu hadi Ijumaa 8am hadi 5pm, Jumamosi 9am hadi 1pm, Jumapili imefungwa.",
        "embedding": None
    },
    "fallback": {
        "keywords_en": [],
        "keywords_sw": [],
        "response_en": "I am sorry, I did not understand your question. Please try asking about registration, payment, declaration, ID card, PIN reset, appeals, categories, or contact support. How can I help you today?",
        "response_sw": "Samahani, sikuelewa swali lako. Tafadhali jaribu kuuliza kuhusu usajili, malipo, kutangaza, kitambulisho, kubadilisha namba siri, rufaa, aina, au wasiliana na msaada. Naweza kukusaidia vipi leo?",
        "embedding": None
    }
}


def get_response(intent_name, language='en'):
    """Get response for a specific intent"""
    intent = INTENTS.get(intent_name, INTENTS.get('fallback'))
    if language == 'en':
        return intent.get('response_en', INTENTS['fallback']['response_en'])
    else:
        return intent.get('response_sw', INTENTS['fallback']['response_sw'])


def get_all_questions():
    """Get all questions for training embeddings"""
    questions = []
    labels = []
    for intent_name, intent_data in INTENTS.items():
        for keyword in intent_data.get('keywords_en', []):
            if keyword:
                questions.append(keyword)
                labels.append(intent_name)
        for keyword in intent_data.get('keywords_sw', []):
            if keyword:
                questions.append(keyword)
                labels.append(intent_name)
    return questions, labels