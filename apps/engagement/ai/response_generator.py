# apps/engagement/ai/response_generator.py

from .knowledge_base import get_response
from .conversation_memory import ConversationMemory


class ResponseGenerator:
    """Generate responses based on intent and conversation context"""
    
    def __init__(self):
        self.memory = ConversationMemory()
    
    def generate(self, intent, language='en', confidence=0.0):
        """Generate base response for given intent"""
        response = get_response(intent, language)
        
        # Add low confidence note if needed
        if confidence < 0.4 and confidence > 0:
            response = self._add_low_confidence_note(response, language)
        
        return response
    
    def _add_low_confidence_note(self, response, language):
        """Add note when confidence is low"""
        note_en = "\n\nNote: I am not completely sure about this answer. Please verify with official DMS sources."
        note_sw = "\n\nKumbuka: Sina uhakika kabisa na jibu hili. Tafadhali thibitisha na vyanzo rasmi vya DMS."
        
        return response + (note_en if language == 'en' else note_sw)
    
    def generate_with_context(self, intent, language='en', session_id=None, confidence=0.0, user_message=None):
        """Generate response considering conversation context"""
        response = self.generate(intent, language, confidence)
        
        # Add follow-up suggestion based on intent
        follow_up = self._get_follow_up(intent, language)
        if follow_up:
            response = response + "\n\n" + follow_up
        
        return response
    
    def _get_follow_up(self, intent, language):
        """Get follow-up question for common intents"""
        follow_ups = {
            'registration': {
                'en': 'Would you like to know the required documents for registration?',
                'sw': 'Je, ungependa kujua hati zinazohitajika kwa usajili?'
            },
            'payment': {
                'en': 'Would you like to know about payment methods or receipts?',
                'sw': 'Je, ungependa kujua kuhusu njia za malipo au risiti?'
            },
            'declaration': {
                'en': 'Would you like to know the declaration deadline?',
                'sw': 'Je, ungependa kujua tarehe ya mwisho ya kutangaza?'
            },
            'id_card': {
                'en': 'Would you like to know how to download your ID card?',
                'sw': 'Je, ungependa kujua jinsi ya kupakua kitambulisho chako?'
            },
            'pin_reset': {
                'en': 'Would you like me to explain the PIN reset steps again?',
                'sw': 'Je, ungependa nikueleze tena hatua za kubadilisha namba siri?'
            },
            'appeals': {
                'en': 'Would you like to know how to track your appeal status?',
                'sw': 'Je, ungependa kujua jinsi ya kufuatilia hali ya rufaa yako?'
            }
        }
        
        return follow_ups.get(intent, {}).get(language, '')