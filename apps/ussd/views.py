from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from .services import USSDSessionService, USSDMenuService
from .menu import MAIN_MENU_UNAUTH


@method_decorator(csrf_exempt, name='dispatch')
class USSDCallbackView(APIView):
    """
    USSD Callback endpoint for Africa's Talking USSD gateway
    POST /api/v1/ussd/callback/
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        # Get USSD parameters from Africa's Talking
        session_id = request.data.get('sessionId')
        phone_number = request.data.get('phoneNumber')
        user_input = request.data.get('text', '').strip()
        
        print(f"\n=== USSD REQUEST ===")
        print(f"Session ID: {session_id}")
        print(f"Phone Number: {phone_number}")
        print(f"User Input: '{user_input}'")
        print(f"==================")
        
        # Get or create session
        session = USSDSessionService.get_or_create_session(session_id, phone_number)
        
        # Process user input
        if user_input == '':
            # First request - show welcome menu
            response_text, is_end = USSDMenuService.get_menu_text('welcome', session, MAIN_MENU_UNAUTH)
        else:
            # Process the input
            response_text, is_end = USSDMenuService.process_input(session, user_input, MAIN_MENU_UNAUTH)
        
        # Log the request and response
        USSDSessionService.log_request(
            session_id=session_id,
            phone_number=phone_number,
            request_text=user_input,
            response_text=response_text,
            user_id=session.user_id
        )
        
        # Format response for Africa's Talking
        # CON: Continue session (user can reply)
        # END: End session
        response_type = 'END' if is_end else 'CON'
        
        # Africa's Talking expects: CON or END followed by space then message
        full_response = f"{response_type} {response_text}"
        
        print(f"Response Type: {response_type}")
        print(f"Response Text: {response_text[:100]}...")
        print(f"==================")
        
        # Return response as plain text (Africa's Talking expects text/plain)
        return Response(full_response, content_type='text/plain', status=status.HTTP_200_OK)