"""
Instagram API helper.
"""

import os
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger("instagram_api")

# Optional dependency: instagrapi
try:
    from instagrapi import Client
    from instagrapi.exceptions import LoginRequired, ClientError
    INSTAGRAPI_AVAILABLE = True
    logger.info("instagrapi imported successfully")
except Exception as _e:  # ImportError or other env issues
    logger.error("instagrapi import failed: %s", _e, exc_info=True)
    Client = None  # type: ignore
    class LoginRequired(Exception):
        pass
    class ClientError(Exception):
        pass
    INSTAGRAPI_AVAILABLE = False


class InstagramAPI:
    """
    Authenticated Instagram API client using persistent session file.
    Requires INSTAGRAM_USERNAME and INSTAGRAM_PASSWORD in environment variables for initial login.
    After first login, session is saved to file and reused (no re-authentication needed).
    """
    
    def __init__(self):
        self.client = None
        self.username = os.getenv('INSTAGRAM_USERNAME')
        self.password = os.getenv('INSTAGRAM_PASSWORD')
        self.session_id = os.getenv('INSTAGRAM_SESSION_ID')
        self.is_authenticated = False
        # Use writable location on Vercel
        if os.getenv('VERCEL'):
            self.session_file = Path('/tmp/instagram_session.json')
        else:
            self.session_file = Path(__file__).parent / 'instagram_session.json'
        
        # If instagrapi is not installed, skip initialization
        if not INSTAGRAPI_AVAILABLE:
            logger.error("Instagram API: instagrapi not available - initialization skipped. Check build logs for import errors.")
            return
        
        # Prefer session id if provided (avoids interactive challenges)
        if self.session_id:
            try:
                self.client = Client()
                self.client.delay_range = [1, 3]
                logger.info("Instagram API: Logging in via session id...")
                self.client.login_by_sessionid(self.session_id)
                # Save settings for reuse during this cold start
                try:
                    self.client.dump_settings(self.session_file)
                except Exception:
                    pass
                self.is_authenticated = True
                logger.info("Instagram API: Session id login successful")
                return
            except Exception as e:
                logger.error("Instagram API: session id login failed: %s - Generate a fresh session ID locally and update INSTAGRAM_SESSION_ID env var", e)
                # Fall through to username/password (but skip on Vercel)

        if self.username and self.password:
            # On Vercel, skip username/password login to avoid interactive challenges
            if os.getenv('VERCEL'):
                logger.warning("Instagram username/password login skipped on Vercel (use INSTAGRAM_SESSION_ID to avoid challenges)")
            else:
                self._initialize_client()
    
    def _initialize_client(self):
        """Initialize the Instagram client with persistent session"""
        try:
            self.client = Client()
            self.client.delay_range = [1, 3]  # Respectful rate limiting
            
            # Try to load existing session from file
            if self.session_file.exists():
                try:
                    print("Instagram API: Loading saved session from file...")
                    self.client.load_settings(self.session_file)
                    self.client.login(self.username, self.password)
                    self.is_authenticated = True
                    print("Instagram API: Successfully authenticated with saved session")
                    return
                except Exception as e:
                    print(f"Instagram API: Saved session invalid, will re-login - {e}")
                    # Continue to fresh login below
            
            # Fresh login if no session file or it failed
            print("Instagram API: Performing fresh login (this only happens once)...")
            self.client.login(self.username, self.password)
            
            # Save session for future use
            self.client.dump_settings(self.session_file)
            print(f"Instagram API: Session saved to {self.session_file}")
            
            self.is_authenticated = True
            print("Instagram API: Successfully authenticated and saved session")
                
        except Exception as e:
            print(f"Instagram API: Failed to initialize client - {e}")
            self.is_authenticated = False
    
    def fetch_reel_data(self, url: str) -> Dict:
        """
        Fetch reel data including caption, comments, and media URLs.
        Returns dict with: caption, comments, image_url, video_url, author, is_authenticated
        """
        if not INSTAGRAPI_AVAILABLE:
            logger.error("Instagram fetch attempted but instagrapi not available")
            return {
                'caption': '',
                'comments': [],
                'image_url': '',
                'video_url': '',
                'author': '',
                'is_authenticated': False,
                'error': 'Instagram API unavailable: instagrapi failed to load. Check Vercel build logs for import errors.'
            }
        
        if not self.is_authenticated:
            logger.warning("Instagram API not authenticated (no credentials or session id)")
            return {
                'caption': '',
                'comments': [],
                'image_url': '',
                'video_url': '',
                'author': '',
                'is_authenticated': False,
                'error': 'Instagram not authenticated. Please add INSTAGRAM_USERNAME and INSTAGRAM_PASSWORD to .env file.'
            }
        
        try:
            # Extract media ID or shortcode from URL
            media_pk = self._extract_media_pk_from_url(url)
            
            if not media_pk:
                return {
                    'caption': '',
                    'comments': [],
                    'image_url': '',
                    'video_url': '',
                    'author': '',
                    'is_authenticated': True,
                    'error': 'Could not extract media ID from URL'
                }
            
            # Fetch media info
            media = self.client.media_info(media_pk)
            
            # Extract caption
            caption = media.caption_text or ''
            
            # Extract thumbnail/image
            image_url = ''
            if media.thumbnail_url:
                image_url = str(media.thumbnail_url)
            
            # Extract video URL if available
            video_url = ''
            if media.video_url:
                video_url = str(media.video_url)
            
            # Get author username
            author = media.user.username if media.user else ''
            
            # Fetch comments (limited to pinned + top comments)
            comments = self._fetch_pinned_comments(media_pk, author)
            
            return {
                'caption': caption,
                'comments': comments,
                'image_url': image_url,
                'video_url': video_url,
                'author': author,
                'is_authenticated': True,
                'error': None
            }
            
        except LoginRequired:
            return {
                'caption': '',
                'comments': [],
                'image_url': '',
                'video_url': '',
                'author': '',
                'is_authenticated': False,
                'error': 'Instagram session expired. Please refresh INSTAGRAM_SESSION_ID in .env'
            }
        except Exception as e:
            print(f"Instagram API: Error fetching reel data - {e}")
            return {
                'caption': '',
                'comments': [],
                'image_url': '',
                'video_url': '',
                'author': '',
                'is_authenticated': True,
                'error': f'Failed to fetch reel data: {str(e)}'
            }
    
    def _extract_media_pk_from_url(self, url: str) -> Optional[int]:
        """Extract media PK (primary key) from Instagram URL"""
        try:
            # instagrapi has a built-in method for this
            media_pk = self.client.media_pk_from_url(url)
            return media_pk
        except Exception as e:
            print(f"Instagram API: Error extracting media PK - {e}")
            return None
    
    def _fetch_pinned_comments(self, media_pk: int, author_username: str, limit: int = 20) -> List[str]:
        """
        Fetch pinned comments and top comments from the post author.
        Returns list of comment texts.
        """
        try:
            # Fetch comments
            comments_obj = self.client.media_comments(media_pk, amount=limit)
            
            author_comments = []
            for comment in comments_obj:
                # Filter for comments by the post author
                if comment.user.username == author_username:
                    author_comments.append(comment.text)
            
            return author_comments
            
        except Exception as e:
            print(f"Instagram API: Error fetching comments - {e}")
            return []


# Singleton instance
_instagram_api_instance = None


def get_instagram_api() -> InstagramAPI:
    """Get or create Instagram API singleton instance"""
    global _instagram_api_instance
    if _instagram_api_instance is None:
        _instagram_api_instance = InstagramAPI()
    return _instagram_api_instance

