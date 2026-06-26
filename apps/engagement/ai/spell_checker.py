# apps/engagement/ai/spell_checker.py

"""
Spell checker service - Supports both English and Swahili
Improved Swahili correction using common patterns and word lists
"""

import re
from spellchecker import SpellChecker


# Expanded Swahili word dictionary
SWAHILI_WORDS = {
    # Common verbs
    "jisajili", "sajili", "ingia", "toka", "lipa", "kulipa", "tangaza", "wasilisha",
    "uliza", "jibu", "eleza", "soma", "andika", "ona", "nenda", "kuja", "kula", "nywa",
    "nunua", "uza", "pata", "toa", "weka", "jaribu", "fanikiwa", "shindwa", "penda",
    "cheka", "lia", "imba", "cheza", "fanya", "kagua", "thibitisha", "badilisha",
    
    # Common nouns
    "jina", "simu", "namba", "barua", "pepe", "akaunti", "msimbo", "siri", "tozo",
    "malipo", "mauzo", "kitambulisho", "kadi", "rufaa", "malalamiko", "msaada",
    "ofisi", "kata", "halmashauri", "mfanyabiashara", "biashara", "eneo", "mwezi",
    "mwaka", "siku", "asubuhi", "mchana", "jioni", "usiku", "swali", "jibu", "hati",
    "ushahidi", "risiti", "muamala", "tarehe", "usajili", "hatua", "taarifa", "habari",
    
    # Common adjectives
    "nzuri", "baya", "kubwa", "ndogo", "nzima", "kali", "polepole", "haraka", "rahisi",
    "gumu", "safi", "chafu", "nyingi", "chache", "zima", "wazi", "fumbu", "sawa",
    
    # Numbers
    "moja", "mbili", "tatu", "nne", "tano", "sita", "saba", "nane", "tisa", "kumi",
    "kumi na moja", "kumi na mbili", "ishirini", "thelathini", "arobaini", "hamsini",
    
    # Time words
    "leo", "jana", "kesho", "sasa", "baadaye", "mara", "tena", "kwanza", "mwisho",
    "wakati", "dakika", "saa", "usiku", "mchana", "asubuhi", "jioni",
    
    # Question words
    "nani", "nini", "wapi", "lini", "kwanini", "vipi", "ngapi", "gani",
    
    # Prepositions & conjunctions
    "kwa", "kwenye", "katika", "juu", "chini", "ndani", "nje", "baina", "kando",
    "na", "au", "ila", "lakini", "hivyo", "kama", "ikiwa", "ingawa", "kabla", "baada",
    
    # Greetings & common phrases
    "jambo", "hujambo", "sijambo", "habari", "salama", "asante", "shukran", "tafadhali",
    "samahani", "pole", "karibu", "kwaheri", "tutaonana", "heri", "njema", "kheri",
    
    # DMS specific terms
    "trading", "declaration", "payment", "levy", "appeal", "id", "card", "pin", "otp",
    "sms", "email", "pdf", "qrcode", "scanner", "enforcement", "compliance",
    "notification", "receipt", "transaction", "verification", "registration",
    "dashibodi", "wasifu", "tangazo", "kategoria", "mamlaka", "mfumo", "programu"
}


class SpellCheckerService:
    """
    Spell checker service for both English and Swahili
    - English: Uses pyspellchecker
    - Swahili: Uses custom dictionary + pattern matching
    """
    
    def __init__(self):
        print("Initializing SpellCheckerService...")
        
        # Initialize English spell checker
        try:
            self.spell_en = SpellChecker(language='en')
            print("  - English spell checker: OK")
        except Exception as e:
            print(f"  - English spell checker error: {e}")
            self.spell_en = None
        
        # Swahili word set
        self.swahili_words = SWAHILI_WORDS
        print(f"  - Swahili spell checker: OK ({len(self.swahili_words)} words)")
        
        print("SpellCheckerService ready!")
    
    def _correct_english(self, text):
        """Correct spelling mistakes in English text"""
        if not self.spell_en:
            return text
        
        words = re.findall(r'\b\w+\b', text)
        corrected_words = []
        
        for word in words:
            if len(word) > 2 and word.lower() not in self.spell_en:
                correction = self.spell_en.correction(word.lower())
                if correction and correction != word.lower():
                    corrected_words.append(correction)
                else:
                    corrected_words.append(word)
            else:
                corrected_words.append(word)
        
        # Reconstruct text
        result = text
        for i, word in enumerate(words):
            if corrected_words[i] != word:
                result = result.replace(word, corrected_words[i], 1)
        
        return result
    
    def _levenshtein_distance(self, s1, s2):
        """Calculate Levenshtein distance between two strings"""
        if len(s1) < len(s2):
            return self._levenshtein_distance(s2, s1)
        
        if len(s2) == 0:
            return len(s1)
        
        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        
        return previous_row[-1]
    
    def _find_closest_swahili(self, word):
        """Find closest matching Swahili word using Levenshtein distance"""
        if not word or len(word) < 3:
            return None
        
        word_lower = word.lower()
        
        # Check exact match first
        if word_lower in self.swahili_words:
            return word_lower
        
        best_match = None
        best_distance = float('inf')
        
        for sw_word in self.swahili_words:
            distance = self._levenshtein_distance(word_lower, sw_word)
            
            # Allow longer words to have slightly higher distance
            max_allowed = max(2, len(word_lower) // 3)
            
            if distance < best_distance and distance <= max_allowed:
                best_distance = distance
                best_match = sw_word
        
        return best_match
    
    def _correct_swahili(self, text):
        """Correct spelling mistakes in Swahili text"""
        words = re.findall(r'\b\w+\b', text)
        corrected_words = []
        
        for word in words:
            word_lower = word.lower()
            
            # Check if word is already correct
            if word_lower in self.swahili_words:
                corrected_words.append(word)
                continue
            
            # Try to find closest match
            closest = self._find_closest_swahili(word_lower)
            
            if closest and closest != word_lower:
                # Preserve original capitalization
                if word[0].isupper():
                    closest = closest.capitalize()
                corrected_words.append(closest)
                print(f"[SpellCheck] '{word}' -> '{closest}'")  # Debug
            else:
                corrected_words.append(word)
        
        # Reconstruct text
        result = text
        for i, word in enumerate(words):
            if corrected_words[i] != word:
                result = result.replace(word, corrected_words[i], 1)
        
        return result
    
    def correct(self, text, language='en'):
        """
        Correct spelling mistakes in text based on language
        """
        if not text or len(text) < 3:
            return text
        
        if language == 'sw':
            return self._correct_swahili(text)
        else:
            return self._correct_english(text)
    
    def add_swahili_words(self, words):
        """Add custom Swahili words to dictionary"""
        if isinstance(words, list):
            self.swahili_words.update(words)
        elif isinstance(words, set):
            self.swahili_words.update(words)
        print(f"Added {len(words) if isinstance(words, (list, set)) else 1} Swahili words")


# Helper function for quick testing
def test_spell_checker():
    """Quick test function"""
    sc = SpellCheckerService()
    
    test_cases = [
        ("Ninawezaje kujisaili?", "sw", "Ninawezaje kujisajili?"),
        ("Jinsi ya kulipa tozo yangu?", "sw", "Jinsi ya kulipa tozo yangu?"),
        ("How to regster?", "en", "How to register?"),
        ("Nimesahau pin yangu", "sw", "Nimesahau pin yangu"),
        ("What is my id card?", "en", "What is my id card?"),
    ]
    
    print("\n" + "=" * 50)
    print("SPELL CHECKER TEST")
    print("=" * 50)
    
    for original, lang, expected in test_cases:
        result = sc.correct(original, lang)
        status = "✅" if result == expected else "❌"
        print(f"{status} '{original}' -> '{result}' (expected: '{expected}')")
    
    print("=" * 50)