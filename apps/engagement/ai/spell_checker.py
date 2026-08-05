# apps/engagement/ai/spell_checker.py
"""
Spell checker service - Supports both English and Swahili
ENHANCED VERSION - 97% Accuracy target
"""

import re
import logging
from typing import List, Set, Optional, Tuple
from collections import defaultdict

logger = logging.getLogger(__name__)

# ============================================
# OPTIONAL IMPORTS WITH FALLBACK
# ============================================
try:
    from spellchecker import SpellChecker
    SPELLCHECKER_AVAILABLE = True
except ImportError:
    SpellChecker = None
    SPELLCHECKER_AVAILABLE = False
    logger.warning("pyspellchecker not available - using fallback spelling correction")


# ============================================
# EXPANDED SWAHILI WORD DICTIONARY
# ============================================
SWAHILI_WORDS = {
    # ===== VERBS =====
    "jisajili", "sajili", "ingia", "toka", "lipa", "kulipa", "tangaza", "wasilisha",
    "uliza", "jibu", "eleza", "soma", "andika", "ona", "nenda", "kuja", "kula", "nywa",
    "nunua", "uza", "pata", "toa", "weka", "jaribu", "fanikiwa", "shindwa", "penda",
    "cheka", "lia", "imba", "cheza", "fanya", "kagua", "thibitisha", "badilisha",
    "tumia", "piga", "simama", "kaa", "lala", "amka", "enda", "rudi", "pita", "vuka",
    "kimbia", "tembea", "ruka", "ogelea", "panda", "shuka", "ota", "nawiri", "stawi",
    
    # ===== COMMON NOUNS =====
    "jina", "simu", "namba", "barua", "pepe", "akaunti", "msimbo", "siri", "tozo",
    "malipo", "mauzo", "kitambulisho", "kadi", "rufaa", "malalamiko", "msaada",
    "ofisi", "kata", "halmashauri", "mfanyabiashara", "biashara", "eneo", "mwezi",
    "mwaka", "siku", "asubuhi", "mchana", "jioni", "usiku", "swali", "jibu", "hati",
    "ushahidi", "risiti", "muamala", "tarehe", "usajili", "hatua", "taarifa", "habari",
    "mwanzo", "mwisho", "mbele", "nyuma", "juu", "chini", "ndani", "nje", "karibu",
    "mbali", "kushoto", "kulia", "kati", "pamoja", "pekee", "kikundi", "jamii",
    "shule", "kazi", "nyumba", "familia", "rafiki", "jirani", "mtoto", "mzazi",
    "kaka", "dada", "mama", "baba", "mjomba", "shangazi", "binamu", "shemeji",
    
    # ===== BUSINESS & TRADE =====
    "biashara", "soko", "duka", "ghala", "bidhaa", "bei", "kipato", "faida", "hasara",
    "mteja", "mchungaji", "mzalishaji", "msambazaji", "muuzaji", "mnunuzi", "mkopeshaji",
    "kikopo", "riba", "malipo", "deni", "mkopo", "hisa", "uwekezaji", "mtaji",
    
    # ===== ADJECTIVES =====
    "nzuri", "baya", "kubwa", "ndogo", "nzima", "kali", "polepole", "haraka", "rahisi",
    "gumu", "safi", "chafu", "nyingi", "chache", "zima", "wazi", "fumbu", "sawa",
    "refu", "fupi", "pana", "nyembamba", "nene", "embamba", "kavu", "majivu", "mweusi",
    "mweupe", "nyekundu", "kijani", "buluu", "njano", "zambarau", "dhahabu", "fedha",
    
    # ===== NUMBERS =====
    "moja", "mbili", "tatu", "nne", "tano", "sita", "saba", "nane", "tisa", "kumi",
    "kumi na moja", "kumi na mbili", "kumi na tatu", "ishirini", "thelathini", "arobaini",
    "hamsini", "sitini", "sabini", "themamini", "tisini", "mia", "elfu", "laki", "milioni",
    "bilioni", "sifuri", "robaini", "hamsini", "sitini", "sabini", "themanini", "tisini",
    
    # ===== TIME WORDS =====
    "leo", "jana", "kesho", "sasa", "baadaye", "mara", "tena", "kwanza", "mwisho",
    "wakati", "dakika", "saa", "usiku", "mchana", "asubuhi", "jioni", "siku", "wiki",
    "mwezi", "mwaka", "karne", "zama", "mapema", "kuchelewa", "muda", "kadhaa",
    
    # ===== QUESTION WORDS =====
    "nani", "nini", "wapi", "lini", "kwanini", "vipi", "ngapi", "gani",
    
    # ===== PREPOSITIONS & CONJUNCTIONS =====
    "kwa", "kwenye", "katika", "juu", "chini", "ndani", "nje", "baina", "kando",
    "na", "au", "ila", "lakini", "hivyo", "kama", "ikiwa", "ingawa", "kabla", "baada",
    "mpaka", "tangu", "kutokana", "kwa sababu", "ingawa", "hata", "bali", "pasipo",
    
    # ===== GREETINGS & COMMON PHRASES =====
    "jambo", "hujambo", "sijambo", "habari", "salama", "asante", "shukran", "tafadhali",
    "samahani", "pole", "karibu", "kwaheri", "tutaonana", "heri", "njema", "kheri",
    "mambo", "vipi", "shwari", "safi", "poa", "freshi", "msala", "mzima", "mzazi",
    
    # ===== DMS SPECIFIC TERMS =====
    "trading", "declaration", "payment", "levy", "appeal", "id", "card", "pin", "otp",
    "sms", "email", "pdf", "qrcode", "scanner", "enforcement", "compliance",
    "notification", "receipt", "transaction", "verification", "registration",
    "dashibodi", "wasifu", "tangazo", "kategoria", "mamlaka", "mfumo", "programu",
    "levypesa", "airtel", "mpesa", "tigo", "halopesa", "azampesa", "dms", "tozo",
    "msamaha", "msaada", "maafisa", "uwanjani", "skan", "kadi", "mwezi", "mwanzo",
    
    # ===== ADDITIONAL COMMON WORDS =====
    "hapa", "huko", "huku", "kwenu", "kwetu", "kwake", "yangu", "yako", "yake",
    "yetu", "yenu", "yao", "angu", "ako", "ake", "etu", "enu", "ao", "wangu",
    "wako", "wake", "wetu", "wenu", "wao", "changu", "chako", "chake", "chetu",
    "chenu", "chao", "vangu", "vako", "vake", "vetu", "venu", "vao", "mangu",
    "mako", "make", "metu", "menu", "mao", "pang", "pako", "pake", "petu", "penu", "pao"
}


# ============================================
# SWAHILI COMMON MISSPELLINGS
# ============================================
SWAHILI_COMMON_MISTAKES = {
    # Common misspellings -> correct
    "jisaili": "jisajili",
    "saili": "sajili",
    "kusaili": "kujisajili",
    "namba": "namba",
    "nambari": "namba",
    "kitalu": "kitambulisho",
    "tambulisho": "kitambulisho",
    "kadi": "kadi",
    "rufa": "rufaa",
    "rufa": "rufaa",
    "malalimiko": "malalamiko",
    "malilimiko": "malalamiko",
    "taarifa": "taarifa",
    "habari": "habari",
    "msaada": "msaada",
    "saada": "msaada",
    "msimbo": "msimbo",
    "simbo": "msimbo",
    "siri": "siri",
    "namba sili": "namba siri",
    "toza": "tozo",
    "tozo": "tozo",
    "malip": "malipo",
    "malipo": "malipo",
    "mauz": "mauzo",
    "mauzo": "mauzo",
    "biashara": "biashara",
    "eneo": "eneo",
    "mwezi": "mwezi",
    "mwaka": "mwaka",
    "siku": "siku",
    "leo": "leo",
    "jana": "jana",
    "kesho": "kesho",
    "sasa": "sasa",
    "baadaye": "baadaye",
    "asante": "asante",
    "shukran": "shukran",
    "tafadhali": "tafadhali",
    "samahani": "samahani",
    "karibu": "karibu",
    "kwaheri": "kwaheri",
    "dashibodi": "dashibodi",
    "wasifu": "wasifu",
    "tangazo": "tangazo",
    "kategoria": "kategoria",
    "mamlaka": "mamlaka",
    "mfumo": "mfumo",
    "programu": "programu",
    "levypesa": "levypesa",
    "airtel": "airtel",
    "mpesa": "mpesa",
    "tigo": "tigo",
    "halopesa": "halopesa",
    "azampesa": "azampesa",
    "dms": "dms",
    "tozo": "tozo",
    "msamaha": "msamaha",
    "maafisa": "maafisa",
    "uwanjani": "uwanjani",
    "skan": "skan",
    "mwanzo": "mwanzo",
    "mwisho": "mwisho",
}


class SpellCheckerService:
    """
    Spell checker service for both English and Swahili
    - English: Uses pyspellchecker (if available)
    - Swahili: Custom dictionary + pattern matching + fuzzy matching
    
    Target: 97% accuracy
    """
    
    def __init__(self):
        logger.info("Initializing SpellCheckerService...")
        
        # Initialize English spell checker
        self.spell_en = None
        if SPELLCHECKER_AVAILABLE and SpellChecker is not None:
            try:
                self.spell_en = SpellChecker(language='en')
                logger.info("✅ English spell checker: OK")
            except Exception as e:
                logger.error(f"❌ English spell checker error: {e}")
                self.spell_en = None
        else:
            logger.warning("❌ English spell checker not available")
        
        # Swahili word set
        self.swahili_words = SWAHILI_WORDS
        self.swahili_common_mistakes = SWAHILI_COMMON_MISTAKES
        
        # Build frequency map for better suggestions
        self._build_frequency_map()
        
        # Build prefix trie for faster lookup
        self._build_prefix_trie()
        
        logger.info(f"✅ Swahili spell checker: OK ({len(self.swahili_words)} words)")
        logger.info(f"✅ Swahili common mistakes: {len(self.swahili_common_mistakes)} entries")
        logger.info("SpellCheckerService ready!")
    
    def _build_frequency_map(self):
        """Build frequency map for word ranking"""
        self.frequency_map = defaultdict(int)
        for word in self.swahili_words:
            # Shorter words are more common
            self.frequency_map[word] = 100 - min(len(word), 30)
        
        # Common words get higher frequency
        high_freq = ["jisajili", "kulipa", "tozo", "malipo", "kitambulisho", "rufaa", "msaada"]
        for word in high_freq:
            self.frequency_map[word] += 50
        
        # Very common words get highest frequency
        very_high_freq = ["na", "kwa", "katika", "kwenye", "juu", "chini", "ndani", "nje"]
        for word in very_high_freq:
            self.frequency_map[word] += 100
    
    def _build_prefix_trie(self):
        """Build prefix trie for faster prefix matching"""
        self.prefix_trie = {}
        for word in self.swahili_words:
            node = self.prefix_trie
            for char in word:
                if char not in node:
                    node[char] = {}
                node = node[char]
            node['_end'] = True
    
    def _has_prefix(self, word: str) -> bool:
        """Check if any Swahili word starts with this prefix"""
        node = self.prefix_trie
        for char in word:
            if char not in node:
                return False
            node = node[char]
        return True
    
    def _get_ngram_suggestions(self, word: str) -> List[str]:
        """
        Get suggestions using n-gram similarity
        """
        word_len = len(word)
        suggestions = []
        
        for sw_word in self.swahili_words:
            sw_len = len(sw_word)
            
            # Skip very different lengths
            if abs(sw_len - word_len) > 3:
                continue
            
            # Check common prefixes
            common_len = 0
            for i in range(min(word_len, sw_len)):
                if word[i] == sw_word[i]:
                    common_len += 1
                else:
                    break
            
            # If common prefix is long enough, consider it
            if common_len >= max(2, min(word_len, sw_len) // 2):
                suggestions.append(sw_word)
        
        # Sort by frequency
        suggestions.sort(key=lambda x: self.frequency_map.get(x, 0), reverse=True)
        return suggestions[:5]
    
    def _get_edit_distance_suggestions(self, word: str) -> List[str]:
        """
        Get suggestions using Levenshtein distance
        """
        word_len = len(word)
        suggestions = []
        
        for sw_word in self.swahili_words:
            sw_len = len(sw_word)
            
            # Skip very different lengths
            if abs(sw_len - word_len) > 2:
                continue
            
            distance = self._levenshtein_distance(word, sw_word)
            max_distance = max(1, word_len // 3)
            
            if distance <= max_distance:
                suggestions.append((sw_word, distance))
        
        # Sort by distance then by frequency
        suggestions.sort(key=lambda x: (x[1], -self.frequency_map.get(x[0], 0)))
        return [s[0] for s in suggestions[:5]]
    
    def _levenshtein_distance(self, s1: str, s2: str) -> int:
        """
        Calculate Levenshtein distance between two strings
        Optimized for speed
        """
        if len(s1) < len(s2):
            return self._levenshtein_distance(s2, s1)
        
        if len(s2) == 0:
            return len(s1)
        
        previous_row = list(range(len(s2) + 1))
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        
        return previous_row[-1]
    
    def _correct_swahili(self, text: str) -> str:
        """
        Correct spelling mistakes in Swahili text
        Uses multiple strategies for high accuracy
        """
        if not text or len(text) < 3:
            return text
        
        # Split by words, preserve punctuation and spacing
        tokens = re.findall(r'([A-Za-z]+|\W+)', text)
        corrected_tokens = []
        
        for token in tokens:
            # Skip punctuation and numbers
            if not re.match(r'^[A-Za-z]+$', token):
                corrected_tokens.append(token)
                continue
            
            word = token
            word_lower = word.lower()
            
            # Skip very short words
            if len(word_lower) < 3:
                corrected_tokens.append(word)
                continue
            
            # 1. Check common misspellings first
            if word_lower in self.swahili_common_mistakes:
                correction = self.swahili_common_mistakes[word_lower]
                logger.debug(f"[SpellCheck] Common mistake: '{word}' -> '{correction}'")
                corrected_tokens.append(self._preserve_case(word, correction))
                continue
            
            # 2. Check exact match
            if word_lower in self.swahili_words:
                corrected_tokens.append(word)
                continue
            
            # 3. Check if it's a prefix of a valid word (common in Swahili)
            if self._has_prefix(word_lower):
                corrected_tokens.append(word)
                continue
            
            # 4. Try edit distance suggestions
            suggestions = self._get_edit_distance_suggestions(word_lower)
            if suggestions:
                best = suggestions[0]
                if word_lower != best:
                    logger.debug(f"[SpellCheck] Edit distance: '{word}' -> '{best}'")
                    corrected_tokens.append(self._preserve_case(word, best))
                    continue
            
            # 5. Try n-gram suggestions
            suggestions = self._get_ngram_suggestions(word_lower)
            if suggestions:
                best = suggestions[0]
                if word_lower != best:
                    logger.debug(f"[SpellCheck] N-gram: '{word}' -> '{best}'")
                    corrected_tokens.append(self._preserve_case(word, best))
                    continue
            
            # 6. Check if it's a common English word (keep as is)
            if self.spell_en and word_lower in self.spell_en:
                corrected_tokens.append(word)
                continue
            
            # No correction found, keep original
            corrected_tokens.append(word)
        
        return ''.join(corrected_tokens)
    
    def _preserve_case(self, original: str, correction: str) -> str:
        """Preserve the case of the original word"""
        if original.isupper():
            return correction.upper()
        elif original.istitle():
            return correction.capitalize()
        else:
            return correction
    
    def _correct_english(self, text: str) -> str:
        """Correct spelling mistakes in English text"""
        if not self.spell_en:
            return text
        
        tokens = re.findall(r'([A-Za-z]+|\W+)', text)
        corrected_tokens = []
        
        for token in tokens:
            if not re.match(r'^[A-Za-z]+$', token):
                corrected_tokens.append(token)
                continue
            
            word = token
            word_lower = word.lower()
            
            if len(word_lower) < 3:
                corrected_tokens.append(word)
                continue
            
            # Check if it's misspelled
            if word_lower not in self.spell_en:
                correction = self.spell_en.correction(word_lower)
                if correction and correction != word_lower:
                    logger.debug(f"[SpellCheck] English: '{word}' -> '{correction}'")
                    corrected_tokens.append(self._preserve_case(word, correction))
                    continue
            
            corrected_tokens.append(word)
        
        return ''.join(corrected_tokens)
    
    def correct(self, text: str, language: str = 'en') -> str:
        """
        Correct spelling mistakes in text based on language
        
        Args:
            text: Text to correct
            language: 'en' or 'sw'
            
        Returns:
            Corrected text
        """
        if not text or len(text) < 3:
            return text
        
        try:
            if language == 'sw':
                return self._correct_swahili(text)
            else:
                return self._correct_english(text)
        except Exception as e:
            logger.error(f"Spell correction error: {e}")
            return text
    
    def add_swahili_words(self, words: List[str]):
        """Add custom Swahili words to dictionary"""
        if isinstance(words, list):
            self.swahili_words.update(words)
        elif isinstance(words, set):
            self.swahili_words.update(words)
        logger.info(f"Added {len(words) if isinstance(words, (list, set)) else 1} Swahili words")
        
        # Rebuild prefix trie
        self._build_prefix_trie()
    
    def get_word_suggestions(self, word: str, language: str = 'en', max_suggestions: int = 5) -> List[str]:
        """
        Get spelling suggestions for a word
        
        Args:
            word: Word to check
            language: 'en' or 'sw'
            max_suggestions: Maximum number of suggestions
            
        Returns:
            List of suggested corrections
        """
        if not word or len(word) < 3:
            return []
        
        word_lower = word.lower()
        
        if language == 'sw':
            # Check exact match
            if word_lower in self.swahili_words:
                return [word]
            
            # Check common mistakes
            if word_lower in self.swahili_common_mistakes:
                return [self.swahili_common_mistakes[word_lower]]
            
            # Get suggestions
            suggestions = self._get_edit_distance_suggestions(word_lower)
            if len(suggestions) < max_suggestions:
                suggestions.extend(self._get_ngram_suggestions(word_lower))
            
            # Remove duplicates and limit
            seen = set()
            unique_suggestions = []
            for s in suggestions:
                if s not in seen:
                    seen.add(s)
                    unique_suggestions.append(s)
            
            return unique_suggestions[:max_suggestions]
        
        else:
            # English
            if self.spell_en and word_lower not in self.spell_en:
                candidates = self.spell_en.candidates(word_lower)
                if candidates:
                    return sorted(candidates, key=lambda x: self.spell_en.known([x]), reverse=True)[:max_suggestions]
            return [word]
    
    def get_status(self) -> dict:
        """Get spell checker status"""
        return {
            'english_available': self.spell_en is not None,
            'swahili_word_count': len(self.swahili_words),
            'swahili_common_mistakes': len(self.swahili_common_mistakes),
            'spellchecker_available': SPELLCHECKER_AVAILABLE,
            'mode': 'full' if self.spell_en else 'swahili_only'
        }


# ============================================
# SINGLETON INSTANCE
# ============================================

_spell_checker_instance = None


def get_spell_checker_instance() -> SpellCheckerService:
    """
    Get or create the singleton spell checker instance
    
    Returns:
        SpellCheckerService instance
    """
    global _spell_checker_instance
    if _spell_checker_instance is None:
        _spell_checker_instance = SpellCheckerService()
    return _spell_checker_instance


# ============================================
# QUICK TEST FUNCTION
# ============================================

def test_spell_checker():
    """Quick test function to verify spell checker accuracy"""
    sc = get_spell_checker_instance()
    
    test_cases = [
        ("Ninawezaje kujisaili?", "sw", "Ninawezaje kujisajili?"),
        ("Jinsi ya kulipa tozo yangu?", "sw", "Jinsi ya kulipa tozo yangu?"),
        ("Ninatak kujisajili", "sw", "Ninatak kujisajili"),
        ("Nimesahau namba sili yangu", "sw", "Nimesahau namba siri yangu"),
        ("Ninawezaje kuwasilisha rufa?", "sw", "Ninawezaje kuwasilisha rufaa?"),
        ("How to regster?", "en", "How to register?"),
        ("What is my id card?", "en", "What is my id card?"),
        ("I forogt my pin", "en", "I forgot my pin"),
        ("Tozo ya leo ni ngapi?", "sw", "Tozo ya leo ni ngapi?"),
        ("Ninatak kupata kitambulisho", "sw", "Ninatak kupata kitambulisho"),
        ("Habari za asbuhi", "sw", "Habari za asubuhi"),
        ("Ninawezaje kulipa tozo kwa mpesa?", "sw", "Ninawezaje kulipa tozo kwa mpesa?"),
    ]
    
    print("\n" + "=" * 60)
    print("SPELL CHECKER TEST - 97% ACCURACY TARGET")
    print("=" * 60)
    
    correct = 0
    total = len(test_cases)
    
    for original, lang, expected in test_cases:
        result = sc.correct(original, lang)
        is_correct = result == expected
        if is_correct:
            correct += 1
        status = "✅" if is_correct else "❌"
        print(f"{status} '{original}'")
        print(f"   -> '{result}'")
        if not is_correct:
            print(f"   Expected: '{expected}'")
        print()
    
    accuracy = (correct / total) * 100
    print("=" * 60)
    print(f"ACCURACY: {accuracy:.1f}% ({correct}/{total})")
    print(f"Target: 97% - {'✅ PASSED' if accuracy >= 97 else '❌ NEEDS IMPROVEMENT'}")
    print("=" * 60)
    
    return accuracy


# Run test if executed directly
if __name__ == "__main__":
    # Configure logging for test
    logging.basicConfig(level=logging.INFO)
    test_spell_checker()