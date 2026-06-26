# apps/engagement/ai/intent_classifier.py

import numpy as np
from sentence_transformers import SentenceTransformer, util
from .knowledge_base import get_all_questions


class IntentClassifier:
    """TensorFlow-based intent classifier using Sentence Transformers"""
    
    def __init__(self, model_name='paraphrase-multilingual-MiniLM-L12-v2'):
        print(f"Loading Sentence Transformer model: {model_name}")
        self.model_name = model_name
        self.model = None
        self.question_embeddings = None
        self.questions = []
        self.labels = []
        self._load_model()
    
    def _load_model(self):
        """Load the sentence transformer model"""
        try:
            self.model = SentenceTransformer(self.model_name)
            self._prepare_embeddings()
            print("Model loaded successfully")
        except Exception as e:
            print(f"Error loading model: {e}")
            self.model = None
    
    def _prepare_embeddings(self):
        """Pre-compute embeddings for all questions"""
        self.questions, self.labels = get_all_questions()
        
        if not self.questions or self.model is None:
            self.question_embeddings = None
            return
        
        print(f"Computing embeddings for {len(self.questions)} questions...")
        self.question_embeddings = self.model.encode(
            self.questions, 
            convert_to_tensor=True,
            show_progress_bar=True
        )
        print("Embeddings computed successfully")
    
    def classify(self, text, language='en', threshold=0.5):
        """Classify user message to intent"""
        if not text or self.model is None or self.question_embeddings is None:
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
            print(f"Classification error: {e}")
            return 'fallback', 0.0
    
    def batch_classify(self, texts, threshold=0.5):
        """Classify multiple messages at once (faster for batches)"""
        if not texts or self.model is None or self.question_embeddings is None:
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
            print(f"Batch classification error: {e}")
            return [('fallback', 0.0) for _ in texts]
    
    def get_confidence_score(self, text, language='en'):
        """Get confidence score without classification"""
        if not text or self.model is None or self.question_embeddings is None:
            return 0.0
        
        try:
            user_embedding = self.model.encode(text, convert_to_tensor=True)
            similarities = util.cos_sim(user_embedding, self.question_embeddings)
            return float(similarities[0].max().item())
        except Exception:
            return 0.0