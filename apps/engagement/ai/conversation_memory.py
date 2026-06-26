# apps/engagement/ai/conversation_memory.py

from collections import deque
from datetime import datetime, timedelta


class ConversationMemory:
    """Store conversation history for context awareness"""
    
    def __init__(self, max_history=10, timeout_minutes=30):
        self.max_history = max_history
        self.timeout_minutes = timeout_minutes
        self.sessions = {}  # session_id -> deque of messages
    
    def add_message(self, session_id, message, is_user=True):
        """Add message to conversation history"""
        if not session_id:
            return
        
        if session_id not in self.sessions:
            self.sessions[session_id] = deque(maxlen=self.max_history)
        
        self.sessions[session_id].append({
            'text': message,
            'is_user': is_user,
            'timestamp': datetime.now()
        })
    
    def get_context(self, session_id):
        """Get conversation context as string"""
        if not session_id or session_id not in self.sessions:
            return ""
        
        # Check if session expired
        if self.sessions[session_id]:
            last_msg = self.sessions[session_id][-1]
            if datetime.now() - last_msg['timestamp'] > timedelta(minutes=self.timeout_minutes):
                del self.sessions[session_id]
                return ""
        
        # Build context string
        context = []
        for msg in self.sessions[session_id]:
            prefix = "User: " if msg['is_user'] else "Assistant: "
            context.append(prefix + msg['text'])
        
        return "\n".join(context)
    
    def clear_session(self, session_id):
        """Clear conversation history for a session"""
        if session_id and session_id in self.sessions:
            del self.sessions[session_id]
            return True
        return False
    
    def get_last_user_message(self, session_id):
        """Get last user message from session"""
        if not session_id or session_id not in self.sessions:
            return None
        
        for msg in reversed(self.sessions[session_id]):
            if msg['is_user']:
                return msg['text']
        return None
    
    def get_last_assistant_message(self, session_id):
        """Get last assistant message from session"""
        if not session_id or session_id not in self.sessions:
            return None
        
        for msg in reversed(self.sessions[session_id]):
            if not msg['is_user']:
                return msg['text']
        return None