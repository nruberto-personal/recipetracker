"""
Token usage monitoring and rate limiting for OpenAI API calls
Protects against runaway costs and ensures reasonable usage
"""

import os
import json
import time
from datetime import datetime, timedelta
from typing import Dict, Tuple

class TokenMonitor:
    def __init__(self):
        # Use /tmp directory on Vercel (read-only filesystem elsewhere)
        if os.environ.get('VERCEL'):
            self.usage_file = '/tmp/token_usage.json'
        else:
            self.usage_file = 'token_usage.json'
        self.daily_limit = int(os.getenv('DAILY_TOKEN_LIMIT', '500000'))  # Default: ~$0.30/day with GPT-4o-mini
        self.hourly_limit = int(os.getenv('HOURLY_TOKEN_LIMIT', '100000'))  # Default: ~$0.06/hour with GPT-4o-mini
        self.request_limit = int(os.getenv('REQUEST_TOKEN_LIMIT', '10000'))  # Default: ~$0.006/request with GPT-4o-mini
        self.cost_per_1k_tokens = 0.00015  # GPT-4o-mini pricing (input tokens - $0.150 per 1M)
        
        # Load existing usage data
        self.usage_data = self._load_usage_data()
    
    def _load_usage_data(self) -> Dict:
        """Load usage data from file"""
        try:
            if os.path.exists(self.usage_file):
                with open(self.usage_file, 'r') as f:
                    return json.load(f)
        except Exception as e:
            print(f"Error loading usage data: {e}")
        
        return {
            'daily': {},
            'hourly': {},
            'total_cost': 0.0,
            'last_reset': datetime.now().isoformat()
        }
    
    def _save_usage_data(self):
        """Save usage data to file"""
        try:
            with open(self.usage_file, 'w') as f:
                json.dump(self.usage_data, f, indent=2)
        except Exception as e:
            print(f"Error saving usage data: {e}")
    
    def _cleanup_old_data(self):
        """Remove old hourly data (keep only last 24 hours)"""
        now = datetime.now()
        cutoff = now - timedelta(hours=24)
        
        # Clean up hourly data
        self.usage_data['hourly'] = {
            k: v for k, v in self.usage_data['hourly'].items()
            if datetime.fromisoformat(k) > cutoff
        }
        
        # Clean up daily data
        self.usage_data['daily'] = {
            k: v for k, v in self.usage_data['daily'].items()
            if datetime.fromisoformat(k) > cutoff
        }
    
    def _get_current_periods(self) -> Tuple[str, str]:
        """Get current daily and hourly period keys"""
        now = datetime.now()
        daily_key = now.strftime('%Y-%m-%d')
        hourly_key = now.strftime('%Y-%m-%d-%H')
        return daily_key, hourly_key
    
    def check_limits(self, estimated_tokens: int) -> Tuple[bool, str]:
        """
        Check if request is within limits
        Returns: (allowed, reason)
        """
        self._cleanup_old_data()
        
        daily_key, hourly_key = self._get_current_periods()
        
        # Initialize periods if they don't exist
        if daily_key not in self.usage_data['daily']:
            self.usage_data['daily'][daily_key] = {'tokens': 0, 'requests': 0, 'cost': 0.0}
        if hourly_key not in self.usage_data['hourly']:
            self.usage_data['hourly'][hourly_key] = {'tokens': 0, 'requests': 0, 'cost': 0.0}
        
        daily_usage = self.usage_data['daily'][daily_key]
        hourly_usage = self.usage_data['hourly'][hourly_key]
        
        # Check per-request limit
        if estimated_tokens > self.request_limit:
            return False, f"Request too large: {estimated_tokens} tokens (limit: {self.request_limit})"
        
        # Check daily limit
        if daily_usage['tokens'] + estimated_tokens > self.daily_limit:
            return False, f"Daily limit exceeded: {daily_usage['tokens']}/{self.daily_limit} tokens"
        
        # Check hourly limit
        if hourly_usage['tokens'] + estimated_tokens > self.hourly_limit:
            return False, f"Hourly limit exceeded: {hourly_usage['tokens']}/{self.hourly_limit} tokens"
        
        return True, "OK"
    
    def record_usage(self, tokens_used: int, cost: float = None):
        """Record actual token usage"""
        if cost is None:
            cost = (tokens_used / 1000) * self.cost_per_1k_tokens
        
        daily_key, hourly_key = self._get_current_periods()
        
        # Update usage data
        self.usage_data['daily'][daily_key]['tokens'] += tokens_used
        self.usage_data['daily'][daily_key]['requests'] += 1
        self.usage_data['daily'][daily_key]['cost'] += cost
        
        self.usage_data['hourly'][hourly_key]['tokens'] += tokens_used
        self.usage_data['hourly'][hourly_key]['requests'] += 1
        self.usage_data['hourly'][hourly_key]['cost'] += cost
        
        self.usage_data['total_cost'] += cost
        
        self._save_usage_data()
        
        print(f"Token usage recorded: {tokens_used} tokens, ${cost:.4f} cost")
    
    def get_usage_summary(self) -> Dict:
        """Get current usage summary"""
        self._cleanup_old_data()
        
        daily_key, hourly_key = self._get_current_periods()
        
        daily_usage = self.usage_data['daily'].get(daily_key, {'tokens': 0, 'requests': 0, 'cost': 0.0})
        hourly_usage = self.usage_data['hourly'].get(hourly_key, {'tokens': 0, 'requests': 0, 'cost': 0.0})
        
        return {
            'daily': {
                'tokens_used': daily_usage['tokens'],
                'tokens_limit': self.daily_limit,
                'tokens_remaining': max(0, self.daily_limit - daily_usage['tokens']),
                'requests': daily_usage['requests'],
                'cost': daily_usage['cost'],
                'cost_remaining': max(0, (self.daily_limit * self.cost_per_1k_tokens / 1000) - daily_usage['cost'])
            },
            'hourly': {
                'tokens_used': hourly_usage['tokens'],
                'tokens_limit': self.hourly_limit,
                'tokens_remaining': max(0, self.hourly_limit - hourly_usage['tokens']),
                'requests': hourly_usage['requests'],
                'cost': hourly_usage['cost']
            },
            'total_cost': self.usage_data['total_cost'],
            'limits': {
                'daily_limit': self.daily_limit,
                'hourly_limit': self.hourly_limit,
                'request_limit': self.request_limit,
                'cost_per_1k_tokens': self.cost_per_1k_tokens
            }
        }
    
    def estimate_tokens(self, text: str) -> int:
        """Rough estimate of token count (1 token ≈ 4 characters)"""
        return len(text) // 4
    
    def reset_usage(self):
        """Reset all usage data (emergency function)"""
        self.usage_data = {
            'daily': {},
            'hourly': {},
            'total_cost': 0.0,
            'last_reset': datetime.now().isoformat()
        }
        self._save_usage_data()
        print("Usage data reset!")

# Global instance
token_monitor = TokenMonitor()
