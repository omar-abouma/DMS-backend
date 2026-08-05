# apps/engagement/ai/dms_ai_service.py
"""
DMS AI SERVICE - Intelligent Assistant for Traders
PURE FIXED LEVY SYSTEM - NO DECLARATION
LIGHTWEIGHT MODE - NO TENSORFLOW DEPENDENCY
"""

import re
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from .knowledge_base import (
    INTENTS, get_response, get_intent_by_keyword,
    get_all_questions, get_intent_list
)

logger = logging.getLogger(__name__)


# ============================================
# DMS AI ASSISTANT CLASS - LIGHTWEIGHT MODE
# ============================================

class DMSTensorFlowAssistant:
    """
    DMS AI Assistant - Intelligent chatbot for traders
    
    Features:
    - Intent detection by keyword matching
    - Multi-language support (English & Swahili)
    - Fallback responses
    - Context-aware responses
    - Session memory
    
    NOTE: Pure Fixed Levy System - NO DECLARATION
    NOTE: Lightweight mode - NO TensorFlow dependency
    """

    def __init__(self, model_path: Optional[str] = None):
        """
        Initialize the DMS AI Assistant
        
        Args:
            model_path: Path to TensorFlow model (optional - NOT USED in lightweight mode)
        """
        self.model = None
        self.model_path = model_path
        self.session_memory = {}
        self.fallback_intent = 'fallback'
        
        # Pre-compile keyword patterns for faster matching
        self._compile_patterns()
        
        logger.info("DMS AI Assistant initialized successfully (Lightweight Mode - Fixed Levy System)")
    
    def _compile_patterns(self):
        """Pre-compile keyword patterns for faster matching"""
        self.keyword_patterns = {}
        
        for intent_name, intent_data in INTENTS.items():
            patterns = []
            
            # English patterns
            for kw in intent_data.get('keywords_en', []):
                if kw:
                    patterns.append(re.compile(r'\b' + re.escape(kw.lower()) + r'\b', re.IGNORECASE))
            
            # Swahili patterns
            for kw in intent_data.get('keywords_sw', []):
                if kw:
                    patterns.append(re.compile(r'\b' + re.escape(kw.lower()) + r'\b', re.IGNORECASE))
            
            self.keyword_patterns[intent_name] = patterns
    
    def _detect_intent(self, message: str, language: str = 'en') -> Tuple[str, float]:
        """
        Detect intent from user message
        
        Args:
            message: User message
            language: 'en' or 'sw'
            
        Returns:
            Tuple of (intent_name, confidence_score)
        """
        if not message or not message.strip():
            return self.fallback_intent, 0.0
        
        message_lower = message.lower().strip()
        best_intent = self.fallback_intent
        best_confidence = 0.0
        
        for intent_name, patterns in self.keyword_patterns.items():
            if intent_name == self.fallback_intent:
                continue
            
            confidence = 0.0
            matched = False
            
            for pattern in patterns:
                if pattern.search(message_lower):
                    matched = True
                    confidence += 0.2
            
            if matched:
                confidence = min(confidence, 0.95)
                
                if intent_name == 'greeting' and confidence >= 0.3:
                    confidence = min(confidence + 0.3, 0.95)
                
                if intent_name == 'thank_you' and confidence >= 0.3:
                    confidence = min(confidence + 0.3, 0.95)
                
                if confidence > best_confidence:
                    best_confidence = confidence
                    best_intent = intent_name
        
        if best_confidence < 0.1:
            return self.fallback_intent, best_confidence
        
        return best_intent, best_confidence
    
    def _get_context_response(self, intent: str, language: str, session_id: str) -> Optional[str]:
        """Get context-aware response based on conversation history"""
        session = self.session_memory.get(session_id, {})
        last_intent = session.get('last_intent')
        
        if last_intent == intent and intent not in ['greeting', 'thank_you']:
            if intent == 'payment':
                return get_response('payment', language) + "\n\nWould you like to know about payment methods or amounts?"
            elif intent == 'registration':
                return get_response('registration', language) + "\n\nWould you like to know about registration requirements?"
            elif intent == 'appeals':
                return get_response('appeals', language) + "\n\nWould you like to know about appeal types or how to track status?"
            elif intent == 'id_card':
                return get_response('id_card', language) + "\n\nYou can view, download, or share your ID card from the app."
            elif intent == 'excuse_request':
                return get_response('excuse_request', language) + "\n\nYou can request an excuse for days you missed payment."
        
        return None
    
    def _update_session(self, session_id: str, intent: str, message: str, response: str):
        """Update session memory with conversation context"""
        if session_id not in self.session_memory:
            self.session_memory[session_id] = {
                'history': [],
                'last_intent': None,
                'created_at': datetime.now().isoformat()
            }
        
        session = self.session_memory[session_id]
        session['history'].append({
            'user_message': message,
            'intent': intent,
            'response': response[:200],
            'timestamp': datetime.now().isoformat()
        })
        
        if len(session['history']) > 10:
            session['history'] = session['history'][-10:]
        
        session['last_intent'] = intent
    
    def chat(self, message: str, session_id: str, language: str = 'en') -> Dict:
        """
        Process a chat message and return response
        
        Args:
            message: User message
            session_id: Session identifier for context
            language: 'en' or 'sw'
            
        Returns:
            Response dictionary with success, response, intent, confidence
        """
        try:
            message = message.strip()
            if not message:
                return {
                    'success': False,
                    'response': 'Please enter a question.' if language == 'en' else 'Tafadhali andika swali lako.',
                    'intent': self.fallback_intent,
                    'confidence': 0.0,
                    'language': language
                }
            
            intent, confidence = self._detect_intent(message, language)
            
            context_response = self._get_context_response(intent, language, session_id)
            
            if context_response:
                response = context_response
            else:
                response = get_response(intent, language)
            
            if intent == self.fallback_intent:
                suggestions = self.get_suggestions(language)
                if language == 'sw':
                    response += "\n\n💡 Unaweza kuuliza:\n" + "\n".join([f"• {s}" for s in suggestions[:5]])
                else:
                    response += "\n\n💡 You can ask:\n" + "\n".join([f"• {s}" for s in suggestions[:5]])
            
            self._update_session(session_id, intent, message, response)
            
            return {
                'success': True,
                'response': response,
                'intent': intent,
                'confidence': confidence,
                'language': language
            }
            
        except Exception as e:
            logger.error(f"Chat error: {e}")
            return {
                'success': False,
                'response': 'Sorry, I encountered an error. Please try again.' if language == 'en' else 'Samahani, nimekumbana na hitilafu. Tafadhali jaribu tena.',
                'intent': 'error',
                'confidence': 0.0,
                'language': language
            }
    
    def get_suggestions(self, language: str = 'en') -> List[str]:
        """Get suggested questions for users"""
        if language == 'sw':
            return [
                'Jinsi ya kulipa tozo?',
                'Jinsi ya kujisajili?',
                'Jinsi ya kupata kitambulisho?',
                'Ninawezaje kubadilisha namba siri?',
                'Nimesahau namba siri nifanye nini?',
                'Jinsi ya kuwasilisha rufaa?',
                'Aina za tozo ni zipi?',
                'Je, ninaweza kuomba msamaha?',
                'Ninawezaje kuwasiliana na msaada?'
            ]
        else:
            return [
                'How to pay levy?',
                'How to register?',
                'How to get ID card?',
                'How to change PIN?',
                'I forgot my PIN, what should I do?',
                'How to submit an appeal?',
                'What are the levy categories?',
                'Can I request an excuse?',
                'How to contact support?'
            ]
    
    def get_system_status(self) -> Dict:
        """Get system status information"""
        return {
            'status': 'online',
            'mode': 'lightweight',
            'system_type': 'fixed_levy',
            'tensorflow_available': False,
            'model_loaded': False,
            'intents_available': len([i for i in INTENTS.keys() if i != 'fallback']),
            'total_keywords': sum(
                len(intent.get('keywords_en', [])) + len(intent.get('keywords_sw', []))
                for intent in INTENTS.values()
            ),
            'session_count': len(self.session_memory),
            'languages': ['en', 'sw'],
            'declaration_feature': False  # Fixed Levy System - NO DECLARATION
        }
    
    def clear_memory(self, session_id: str = None) -> Dict:
        """Clear session memory"""
        if session_id:
            if session_id in self.session_memory:
                del self.session_memory[session_id]
                return {'success': True, 'message': f'Session {session_id} cleared'}
            else:
                return {'success': False, 'message': 'Session not found'}
        else:
            self.session_memory.clear()
            return {'success': True, 'message': 'All sessions cleared'}
    
    def get_intent_list(self) -> List[Dict]:
        """Get list of all available intents"""
        return get_intent_list()
    
    def train(self, questions: List[str], labels: List[str]) -> Dict:
        """
        Train the model with new data
        
        Note: This is a placeholder. In lightweight mode, training is not available.
        To enable training, install TensorFlow and switch to full mode.
        """
        return {
            'success': False,
            'message': 'Training not available in lightweight mode. Install TensorFlow for training capabilities.',
            'mode': 'lightweight'
        }


# ============================================
# SINGLETON INSTANCE
# ============================================

_assistant_instance = None


def get_assistant_instance(model_path: Optional[str] = None) -> DMSTensorFlowAssistant:
    """
    Get or create the singleton assistant instance
    
    Args:
        model_path: Path to TensorFlow model (ignored in lightweight mode)
    
    Returns:
        DMSTensorFlowAssistant instance
    """
    global _assistant_instance
    if _assistant_instance is None:
        _assistant_instance = DMSTensorFlowAssistant(model_path)
    return _assistant_instance