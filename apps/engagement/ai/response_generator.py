# apps/engagement/ai/response_generator.py
"""
DMS RESPONSE GENERATOR - Generates responses based on intent and context
"""

import logging
from typing import Optional, Dict, Any

from .knowledge_base import get_response

logger = logging.getLogger(__name__)

# ============================================
# OPTIONAL CONVERSATION MEMORY
# ============================================
try:
    from .conversation_memory import ConversationMemory
    MEMORY_AVAILABLE = True
except ImportError:
    ConversationMemory = None
    MEMORY_AVAILABLE = False
    logger.warning("ConversationMemory not available - using simple memory")


class ResponseGenerator:
    """
    Generate responses based on intent and conversation context
    
    Features:
    - Base response generation from knowledge base
    - Low confidence warnings
    - Follow-up suggestions
    - Conversation context (if memory available)
    """
    
    def __init__(self):
        """Initialize the response generator"""
        self.memory = None
        
        # Initialize memory if available
        if MEMORY_AVAILABLE and ConversationMemory is not None:
            try:
                self.memory = ConversationMemory()
                logger.info("ResponseGenerator initialized with ConversationMemory")
            except Exception as e:
                logger.warning(f"Failed to initialize ConversationMemory: {e}")
                self.memory = None
        else:
            logger.info("ResponseGenerator initialized in simple mode (no conversation memory)")
    
    def generate(self, intent: str, language: str = 'en', confidence: float = 0.0) -> str:
        """
        Generate base response for given intent
        
        Args:
            intent: Detected intent name
            language: 'en' or 'sw'
            confidence: Confidence score from classifier
            
        Returns:
            Response string
        """
        try:
            # Get base response from knowledge base
            response = get_response(intent, language)
            
            # Add low confidence note if needed
            if confidence < 0.4 and confidence > 0:
                response = self._add_low_confidence_note(response, language)
            
            return response
            
        except Exception as e:
            logger.error(f"Error generating response: {e}")
            return self._get_fallback_response(language)
    
    def _add_low_confidence_note(self, response: str, language: str) -> str:
        """Add note when confidence is low"""
        note_en = "\n\n⚠️ Note: I am not completely sure about this answer. Please verify with official DMS sources."
        note_sw = "\n\n⚠️ Kumbuka: Sina uhakika kabisa na jibu hili. Tafadhali thibitisha na vyanzo rasmi vya DMS."
        
        return response + (note_en if language == 'en' else note_sw)
    
    def generate_with_context(
        self, 
        intent: str, 
        language: str = 'en', 
        session_id: Optional[str] = None,
        confidence: float = 0.0, 
        user_message: Optional[str] = None
    ) -> str:
        """
        Generate response considering conversation context
        
        Args:
            intent: Detected intent name
            language: 'en' or 'sw'
            session_id: Session identifier for context
            confidence: Confidence score from classifier
            user_message: Original user message
            
        Returns:
            Response string with context
        """
        try:
            # Generate base response
            response = self.generate(intent, language, confidence)
            
            # Add follow-up suggestion based on intent
            follow_up = self._get_follow_up(intent, language)
            if follow_up:
                response = response + "\n\n" + follow_up
            
            # Add context from memory if available
            if session_id and self.memory:
                context = self.memory.get_context(session_id)
                if context:
                    response = self._add_context_note(response, context, language)
            
            return response
            
        except Exception as e:
            logger.error(f"Error generating response with context: {e}")
            return self._get_fallback_response(language)
    
    def _add_context_note(self, response: str, context: Dict[str, Any], language: str) -> str:
        """Add context-aware note to response"""
        # Simple context note
        if context.get('last_intent'):
            note_en = f"\n\n💡 Based on our previous conversation about {context['last_intent']}..."
            note_sw = f"\n\n💡 Kulingana na mazungumzo yetu ya awali kuhusu {context['last_intent']}..."
            return response + (note_en if language == 'en' else note_sw)
        
        return response
    
    def _get_follow_up(self, intent: str, language: str) -> str:
        """
        Get follow-up question for common intents
        
        Args:
            intent: Intent name
            language: 'en' or 'sw'
            
        Returns:
            Follow-up question string
        """
        follow_ups = {
            'registration': {
                'en': '💡 Would you like to know the required documents for registration?',
                'sw': '💡 Je, ungependa kujua hati zinazohitajika kwa usajili?'
            },
            'registration_requirements': {
                'en': '💡 Would you like me to list all registration requirements?',
                'sw': '💡 Je, ungependa niorodheshe mahitaji yote ya usajili?'
            },
            'payment': {
                'en': '💡 Would you like to know about payment methods or receipts?',
                'sw': '💡 Je, ungependa kujua kuhusu njia za malipo au risiti?'
            },
            'payment_amount': {
                'en': '💡 Would you like to know the fixed levy rates for each category?',
                'sw': '💡 Je, ungependa kujua viwango vya tozo kwa kila aina?'
            },
            'payment_methods': {
                'en': '💡 Would you like to know which payment method is fastest?',
                'sw': '💡 Je, ungependa kujua ni njia gani ya malipo iliyo haraka?'
            },
            'payment_today': {
                'en': '💡 Would you like to pay your today\'s levy now?',
                'sw': '💡 Je, ungependa kulipa tozo yako ya leo sasa?'
            },
            'id_card': {
                'en': '💡 Would you like to know how to download or share your ID card?',
                'sw': '💡 Je, ungependa kujua jinsi ya kupakua au kushiriki kitambulisho chako?'
            },
            'pin_reset': {
                'en': '💡 Would you like me to explain the PIN reset steps again?',
                'sw': '💡 Je, ungependa nikueleze tena hatua za kubadilisha namba siri?'
            },
            'pin_change': {
                'en': '💡 Would you like to know how to change your PIN securely?',
                'sw': '💡 Je, ungependa kujua jinsi ya kubadilisha namba siri yako kwa usalama?'
            },
            'pin_locked': {
                'en': '💡 Would you like to know how to unlock your PIN?',
                'sw': '💡 Je, ungependa kujua jinsi ya kufungua namba siri yako?'
            },
            'appeals': {
                'en': '💡 Would you like to know how to track your appeal status?',
                'sw': '💡 Je, ungependa kujua jinsi ya kufuatilia hali ya rufaa yako?'
            },
            'excuse_request': {
                'en': '💡 Would you like to know when you can request an excuse?',
                'sw': '💡 Je, ungependa kujua lini unaweza kuomba msamaha?'
            },
            'categories': {
                'en': '💡 Would you like to know more about each category\'s fixed rates?',
                'sw': '💡 Je, ungependa kujua zaidi kuhusu viwango vya kila aina?'
            },
            'levy_calculation': {
                'en': '💡 Would you like to see how your levy is calculated?',
                'sw': '💡 Je, ungependa kuona jinsi tozo yako inavyohesabiwa?'
            },
            'news': {
                'en': '💡 Would you like to view the latest news and announcements?',
                'sw': '💡 Je, ungependa kuona habari na matangazo ya hivi karibuni?'
            },
            'contact': {
                'en': '💡 Would you like to contact DMS support?',
                'sw': '💡 Je, ungependa kuwasiliana na msaada wa DMS?'
            },
            'about': {
                'en': '💡 Would you like to know more about DMS features?',
                'sw': '💡 Je, ungependa kujua zaidi kuhusu vipengele vya DMS?'
            },
            'help': {
                'en': '💡 Is there anything specific about DMS you\'d like to know?',
                'sw': '💡 Je, kuna kitu maalum kuhusu DMS ungependa kujua?'
            },
            'greeting': {
                'en': '💡 How can I help you with DMS today?',
                'sw': '💡 Ninaweza kukusaidia vipi na DMS leo?'
            },
            'thank_you': {
                'en': '💡 Is there anything else I can help you with?',
                'sw': '💡 Je, kuna kitu kingine ninaweza kukusaidia nacho?'
            }
        }
        
        return follow_ups.get(intent, {}).get(language, '')
    
    def _get_fallback_response(self, language: str) -> str:
        """Get fallback response when an error occurs"""
        if language == 'sw':
            return """🤔 Samahani, nimekumbana na hitilafu. Tafadhali jaribu tena.

💡 Unaweza kuuliza:
• Jinsi ya kulipa tozo?
• Jinsi ya kujisajili?
• Jinsi ya kupata kitambulisho?
• Jinsi ya kuwasilisha rufaa?"""
        else:
            return """🤔 Sorry, I encountered an error. Please try again.

💡 You can ask:
• How to pay levy?
• How to register?
• How to get ID card?
• How to submit an appeal?"""
    
    def get_supported_intents(self) -> list:
        """Get list of supported intents with follow-ups"""
        return list(self._get_follow_up('', 'en').keys() if hasattr(self, '_get_follow_up') else [])
    
    def get_status(self) -> dict:
        """Get generator status information"""
        return {
            'memory_available': MEMORY_AVAILABLE and self.memory is not None,
            'memory_type': 'ConversationMemory' if self.memory else 'SimpleMemory',
            'supported_languages': ['en', 'sw'],
            'has_memory': self.memory is not None
        }


# ============================================
# SINGLETON INSTANCE
# ============================================

_generator_instance = None


def get_response_generator_instance() -> ResponseGenerator:
    """
    Get or create the singleton response generator instance
    
    Returns:
        ResponseGenerator instance
    """
    global _generator_instance
    if _generator_instance is None:
        _generator_instance = ResponseGenerator()
    return _generator_instance