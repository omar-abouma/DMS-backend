# apps/engagement/ai/dms_ai_service.py

"""
DMS TensorFlow AI Assistant - Main Service
Uses Sentence Transformers for intent classification
"""

from .intent_classifier import IntentClassifier
from .response_generator import ResponseGenerator
from .spell_checker import SpellCheckerService
from .conversation_memory import ConversationMemory


class DMSTensorFlowAssistant:
    """DMS AI Assistant using Sentence Transformers (TensorFlow based)"""
    
    def __init__(self):
        print("=" * 50)
        print("Initializing DMS TensorFlow Assistant...")
        print("=" * 50)
        
        # Initialize components
        self.classifier = IntentClassifier()
        self.response_gen = ResponseGenerator()
        self.spell_checker = SpellCheckerService()
        self.memory = ConversationMemory()
        
        print("DMS TensorFlow Assistant ready!")
        print("=" * 50)
    
    def chat(self, message, session_id=None, language='en'):
        """
        Process user message and return response
        """
        if not message or not message.strip():
            return {
                'success': False,
                'response': 'Please enter a message.' if language == 'en' else 'Tafadhali weka ujumbe.',
                'intent': 'fallback',
                'confidence': 0.0,
                'language': language
            }
        
        original_message = message.strip()
        
        # Step 1: Fix spelling mistakes
        corrected_message = self.spell_checker.correct(original_message, language)
        
        # Step 2: Store user message in memory
        if session_id:
            self.memory.add_message(session_id, corrected_message, is_user=True)
        
        # Step 3: Classify intent using TensorFlow
        intent, confidence = self.classifier.classify(corrected_message, language)
        
        # Step 4: Generate response
        response = self.response_gen.generate_with_context(
            intent, language, session_id, confidence, corrected_message
        )
        
        # Step 5: Store assistant response in memory
        if session_id:
            self.memory.add_message(session_id, response, is_user=False)
        
        return {
            'success': True,
            'response': response,
            'intent': intent,
            'confidence': round(confidence, 3),
            'language': language,
            'original_message': original_message,
            'corrected_message': corrected_message if corrected_message != original_message else None
        }
    
    def get_suggestions(self, language='en'):
        """Get suggested questions for users"""
        if language == 'en':
            return [
                "How do I register?",
                "How to pay my levy?",
                "How to declare sales?",
                "How to get my ID card?",
                "I forgot my PIN",
                "How to submit an appeal?",
                "What are the levy categories?",
                "Contact support",
                "Who are you?"
            ]
        else:
            return [
                "Ninawezaje kujisajili?",
                "Jinsi ya kulipa tozo yangu?",
                "Jinsi ya kutangaza mauzo?",
                "Jinsi ya kupata kitambulisho changu?",
                "Nimesahau namba siri yangu",
                "Jinsi ya kuwasilisha rufaa?",
                "Aina za tozo ni zipi?",
                "Wasiliana na msaada",
                "Wewe ni nani?"
            ]
    
    def clear_memory(self, session_id):
        """Clear conversation memory for a session"""
        result = self.memory.clear_session(session_id)
        return {
            'success': result,
            'message': 'Memory cleared successfully' if result else 'Session not found'
        }
    
    def get_system_status(self):
        """Get system status information"""
        return {
            'status': 'online',
            'model': self.classifier.model_name if self.classifier.model else 'Not loaded',
            'model_loaded': self.classifier.model is not None,
            'embeddings_ready': self.classifier.question_embeddings is not None,
            'intents_available': len(self.classifier.labels) if self.classifier.labels else 0,
            'active_sessions': len(self.memory.sessions),
            'spell_checker': 'active (English + Swahili)'
        }