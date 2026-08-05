# apps/engagement/ai/intent_classifier.py
"""
DMS INTENT CLASSIFIER - Using Sentence Transformers
Requires: sentence-transformers library
"""

import logging
from typing import List, Tuple, Optional

logger = logging.getLogger(__name__)

# ============================================
# OPTIONAL IMPORTS WITH FALLBACK
# ============================================
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    np = None
    NUMPY_AVAILABLE = False
    logger.warning("NumPy not available")

try:
    from sentence_transformers import SentenceTransformer, util
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SentenceTransformer = None
    util = None
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    logger.warning("Sentence Transformers not available")

from .knowledge_base import get_all_questions


class IntentClassifier:
    """
    TensorFlow-based intent classifier using Sentence Transformers
    
    This classifier uses sentence-transformers for semantic similarity
    matching to classify user messages into intents.
    
    NOTE: Requires sentence-transformers and torch/tensorflow to be installed.
    Falls back to keyword matching if not available.
    """
    
    def __init__(self, model_name: str = 'paraphrase-multilingual-MiniLM-L12-v2'):
        """
        Initialize the intent classifier
        
        Args:
            model_name: Sentence transformer model name
                - 'paraphrase-multilingual-MiniLM-L12-v2' (supports Swahili)
                - 'all-MiniLM-L6-v2' (smaller, faster)
                - 'all-mpnet-base-v2' (larger, more accurate)
        """
        self.model_name = model_name
        self.model = None
        self.question_embeddings = None
        self.questions = []
        self.labels = []
        self.is_available = False
        
        # Check dependencies
        self._check_dependencies()
        
        # Load model if available
        if self.is_available:
            self._load_model()
        else:
            logger.warning("IntentClassifier running in fallback mode (keyword matching only)")
    
    def _check_dependencies(self):
        """Check if all required libraries are available"""
        if not SENTENCE_TRANSFORMERS_AVAILABLE:
            logger.error("sentence-transformers not installed. Install with: pip install sentence-transformers")
            self.is_available = False
            return
        
        if not NUMPY_AVAILABLE:
            logger.error("NumPy not installed. Install with: pip install numpy")
            self.is_available = False
            return
        
        self.is_available = True
        logger.info("All dependencies available for IntentClassifier")
    
    def _load_model(self):
        """Load the sentence transformer model"""
        if not self.is_available:
            return
        
        try:
            logger.info(f"Loading Sentence Transformer model: {self.model_name}")
            self.model = SentenceTransformer(self.model_name)
            self._prepare_embeddings()
            logger.info("Model loaded successfully")
        except Exception as e:
            logger.error(f"Error loading model: {e}")
            self.model = None
            self.is_available = False
    
    def _prepare_embeddings(self):
        """Pre-compute embeddings for all questions"""
        if not self.is_available or self.model is None:
            self.question_embeddings = None
            return
        
        try:
            self.questions, self.labels = get_all_questions()
            
            if not self.questions:
                logger.warning("No questions found in knowledge base")
                self.question_embeddings = None
                return
            
            logger.info(f"Computing embeddings for {len(self.questions)} questions...")
            self.question_embeddings = self.model.encode(
                self.questions, 
                convert_to_tensor=True,
                show_progress_bar=True
            )
            logger.info("Embeddings computed successfully")
        except Exception as e:
            logger.error(f"Error preparing embeddings: {e}")
            self.question_embeddings = None
    
    def classify(self, text: str, language: str = 'en', threshold: float = 0.5) -> Tuple[str, float]:
        """
        Classify user message to intent
        
        Args:
            text: User message to classify
            language: Language of the message ('en' or 'sw')
            threshold: Minimum similarity score to consider (0.0-1.0)
            
        Returns:
            Tuple of (intent_name, confidence_score)
            Returns ('fallback', 0.0) if classification fails
        """
        # Fallback if not available
        if not self.is_available or not text or self.model is None or self.question_embeddings is None:
            return 'fallback', 0.0
        
        try:
            # Encode user message
            user_embedding = self.model.encode(text, convert_to_tensor=True)
            
            # Calculate cosine similarity
            similarities = util.cos_sim(user_embedding, self.question_embeddings)
            best_score = float(similarities[0].max().item())
            best_idx = int(similarities[0].argmax().item())
            
            # Return fallback if score too low
            if best_score < threshold:
                return 'fallback', best_score
            
            return self.labels[best_idx], best_score
            
        except Exception as e:
            logger.error(f"Classification error: {e}")
            return 'fallback', 0.0
    
    def batch_classify(self, texts: List[str], threshold: float = 0.5) -> List[Tuple[str, float]]:
        """
        Classify multiple messages at once (faster for batches)
        
        Args:
            texts: List of messages to classify
            threshold: Minimum similarity score to consider
            
        Returns:
            List of (intent_name, confidence_score) tuples
        """
        # Fallback if not available
        if not self.is_available or not texts or self.model is None or self.question_embeddings is None:
            return [('fallback', 0.0) for _ in texts]
        
        try:
            # Encode all messages
            user_embeddings = self.model.encode(texts, convert_to_tensor=True)
            
            # Calculate similarities
            similarities = util.cos_sim(user_embeddings, self.question_embeddings)
            
            results = []
            for i in range(len(texts)):
                best_score = float(similarities[i].max().item())
                best_idx = int(similarities[i].argmax().item())
                
                if best_score < threshold:
                    results.append(('fallback', best_score))
                else:
                    results.append((self.labels[best_idx], best_score))
            
            return results
            
        except Exception as e:
            logger.error(f"Batch classification error: {e}")
            return [('fallback', 0.0) for _ in texts]
    
    def get_confidence_score(self, text: str, language: str = 'en') -> float:
        """
        Get confidence score without classification
        
        Args:
            text: User message
            language: Language of the message
            
        Returns:
            Confidence score (0.0-1.0)
        """
        if not self.is_available or not text or self.model is None or self.question_embeddings is None:
            return 0.0
        
        try:
            user_embedding = self.model.encode(text, convert_to_tensor=True)
            similarities = util.cos_sim(user_embedding, self.question_embeddings)
            return float(similarities[0].max().item())
        except Exception as e:
            logger.error(f"Confidence score error: {e}")
            return 0.0
    
    def reload_embeddings(self):
        """Reload embeddings from knowledge base (use after KB updates)"""
        logger.info("Reloading embeddings...")
        self._prepare_embeddings()
        return self.is_available
    
    def get_status(self) -> dict:
        """Get classifier status information"""
        return {
            'is_available': self.is_available,
            'model_name': self.model_name if self.is_available else None,
            'model_loaded': self.model is not None,
            'embeddings_ready': self.question_embeddings is not None,
            'total_questions': len(self.questions),
            'total_intents': len(set(self.labels)),
            'dependencies': {
                'numpy': NUMPY_AVAILABLE,
                'sentence_transformers': SENTENCE_TRANSFORMERS_AVAILABLE
            }
        }


# ============================================
# SINGLETON INSTANCE
# ============================================

_classifier_instance = None


def get_classifier_instance(model_name: str = 'paraphrase-multilingual-MiniLM-L12-v2') -> IntentClassifier:
    """
    Get or create the singleton classifier instance
    
    Args:
        model_name: Sentence transformer model name
        
    Returns:
        IntentClassifier instance
    """
    global _classifier_instance
    if _classifier_instance is None:
        _classifier_instance = IntentClassifier(model_name)
    return _classifier_instance