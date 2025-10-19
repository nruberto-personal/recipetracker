import re
import requests
import json
from typing import Dict, Optional


DEFAULT_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
    'Accept-Language': 'en-US,en;q=0.9',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
    'Sec-Fetch-Dest': 'document',
    'Sec-Fetch-Mode': 'navigate',
    'Sec-Fetch-Site': 'none',
}


def _safe_get(url: str, timeout: int = 10) -> Optional[requests.Response]:
    try:
        resp = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout, allow_redirects=True)
        # Instagram sometimes returns 200 with interstitial; keep as-is for parsing
        return resp
    except Exception:
        return None


def _extract_meta(content: str, name: str) -> str:
    # Try both property and name attributes
    pattern = rf'<meta[^>]+(?:property|name)=["\'][{re.escape(name)}]["\'][^>]+content=["\'](.*?)["\'][^>]*>'
    m = re.search(pattern, content, re.IGNORECASE | re.DOTALL)
    return (m.group(1).strip() if m else '')


def _clean_caption_from_og_title(og_title: str) -> str:
    # Common pattern: "username on Instagram: \"caption text\""
    # Extract quoted part if present
    q = re.search(r'“([^”]+)”', og_title)
    if q:
        return q.group(1).strip()
    q = re.search(r'"([^"]+)"', og_title)
    if q:
        return q.group(1).strip()
    return og_title.strip()


def _extract_from_embedded_json(html: str) -> Dict:
    """Try to extract post data from embedded JSON in the page"""
    # Look for window._sharedData or similar embedded JSON
    patterns = [
        r'window\._sharedData\s*=\s*(\{.+?\});',
        r'<script type="application/ld\+json">(.+?)</script>',
        r'"shortcode_media"\s*:\s*(\{.+?\})',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, html, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                
                # Try different paths to caption
                caption = None
                image_url = None
                
                # Path 1: sharedData structure
                if 'entry_data' in data:
                    try:
                        posts = data['entry_data'].get('PostPage', []) or data['entry_data'].get('ProfilePage', [])
                        if posts and len(posts) > 0:
                            media = posts[0].get('graphql', {}).get('shortcode_media') or posts[0].get('media')
                            if media:
                                caption = media.get('edge_media_to_caption', {}).get('edges', [{}])[0].get('node', {}).get('text')
                                image_url = media.get('display_url') or media.get('thumbnail_src')
                    except (KeyError, IndexError, TypeError):
                        pass
                
                # Path 2: Direct shortcode_media
                if not caption and 'edge_media_to_caption' in data:
                    try:
                        edges = data.get('edge_media_to_caption', {}).get('edges', [])
                        if edges:
                            caption = edges[0].get('node', {}).get('text')
                        image_url = data.get('display_url') or data.get('thumbnail_src')
                    except (KeyError, IndexError, TypeError):
                        pass
                
                # Path 3: LD+JSON structure
                if not caption and '@type' in data:
                    if data.get('@type') == 'VideoObject':
                        caption = data.get('description') or data.get('caption')
                        image_url = data.get('thumbnailUrl')
                
                if caption:
                    return {'caption': caption, 'image_url': image_url or ''}
                    
            except json.JSONDecodeError:
                continue
    
    return {'caption': '', 'image_url': ''}


def fetch_reel_caption_and_media(url: str) -> Dict:
    """
    Best-effort public scrape of an Instagram Reel page to get caption and media thumbnail.
    Returns dict with keys: caption, image_url, is_private, is_unavailable, reason.
    """
    resp = _safe_get(url)
    if not resp:
        return {"caption": "", "image_url": "", "is_private": False, "is_unavailable": True, "reason": "network_error"}

    status = resp.status_code
    html = resp.text or ''

    # Heuristics for private/unavailable
    if status == 404:
        return {"caption": "", "image_url": "", "is_private": False, "is_unavailable": True, "reason": "not_found"}
    if status in (401, 403):
        return {"caption": "", "image_url": "", "is_private": True, "is_unavailable": True, "reason": "forbidden"}

    # STRATEGY 1: Try to extract from embedded JSON (most reliable)
    json_data = _extract_from_embedded_json(html)
    if json_data.get('caption'):
        return {
            'caption': json_data['caption'],
            'image_url': json_data.get('image_url', ''),
            'is_private': False,
            'is_unavailable': False,
            'reason': 'ok'
        }

    # STRATEGY 2: Try meta tags
    og_title = _extract_meta(html, 'og:title')
    og_description = _extract_meta(html, 'og:description')
    og_image = _extract_meta(html, 'og:image')

    caption_candidates = []
    if og_description:
        caption_candidates.append(og_description)
    if og_title:
        cleaned_title = _clean_caption_from_og_title(og_title)
        if cleaned_title and cleaned_title != og_title:  # Only if we actually extracted something
            caption_candidates.append(cleaned_title)

    # STRATEGY 3: Regex search for caption in JSON fragments
    if not caption_candidates:
        # Look for caption text in various JSON structures
        caption_patterns = [
            r'"caption"\s*:\s*"((?:[^"\\]|\\.)*)\"',
            r'"text"\s*:\s*"((?:[^"\\]|\\.){20,}?)\"',  # At least 20 chars
        ]
        for pattern in caption_patterns:
            matches = re.findall(pattern, html)
            for match in matches:
                # Unescape and clean
                cleaned = match.replace('\\n', '\n').replace('\\"', '"').replace('\\\\', '\\')
                if len(cleaned.strip()) > 20:  # Minimum caption length
                    caption_candidates.append(cleaned.strip())

    caption = ''
    for c in caption_candidates:
        if c and len(c.strip()) > 10:  # At least 10 chars for valid caption
            caption = c.strip()
            break

    # Determine private/unavailable heuristically if no caption
    is_private = False
    is_unavailable = False
    reason = ''
    if not caption:
        # Don't treat "Log in" page as truly private - the content might still be public
        if re.search(r'This content isn\'t available|content may have been removed', html, re.IGNORECASE):
            is_unavailable = True
            reason = 'removed_or_unavailable'
        else:
            # If we got a 200 but no caption, likely hit the login wall
            # Don't mark as private, mark as scraping failed
            reason = 'scraping_failed'

    return {
        'caption': caption,
        'image_url': og_image or '',
        'is_private': is_private,
        'is_unavailable': is_unavailable,
        'reason': reason or ('ok' if caption else 'scraping_failed')
    }


