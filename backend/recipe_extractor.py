import re
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse
import json
import os

# Try to import optional modules, fall back gracefully if not available
try:
    from ai_recipe_extractor import AIRecipeExtractor
    AI_EXTRACTION_AVAILABLE = True
except ImportError:
    AI_EXTRACTION_AVAILABLE = False
    AIRecipeExtractor = None

try:
    from instagram_api import get_instagram_api
    INSTAGRAM_API_AVAILABLE = True
except ImportError:
    INSTAGRAM_API_AVAILABLE = False
    get_instagram_api = None

def extract_recipe(url):
    """
    Extract recipe information from various sources (Instagram, Pinterest, websites)
    Returns a dict with title, ingredients, instructions, image_url
    """
    domain = urlparse(url).netloc.lower()
    
    if 'instagram.com' in domain:
        return extract_from_instagram_enhanced(url)
    elif 'pinterest.com' in domain or 'pin.it' in domain:
        return extract_from_pinterest_enhanced(url)
    else:
        return extract_from_website(url)

def extract_from_instagram_enhanced(url):
    """
    Enhanced Instagram extraction using authenticated API + AI with exact text preservation
    """
    try:
        # Check if required modules are available
        if not AI_EXTRACTION_AVAILABLE or not INSTAGRAM_API_AVAILABLE:
            return {
                'title': 'Instagram Recipe',
                'ingredients': 'Please add ingredients manually',
                'instructions': 'Please add instructions manually',
                'source_url': url,
                'image_url': '',
                'message': 'Instagram extraction not available in this deployment'
            }
        
        # Initialize AI extractor
        ai_extractor = AIRecipeExtractor()
        
        print("Using authenticated Instagram API extraction...")

        # Attempt to fetch caption and media via authenticated API
        ig_api = get_instagram_api()
        data = ig_api.fetch_reel_data(url)

        # Handle authentication errors
        if not data.get('is_authenticated'):
            return {
                'title': 'Instagram Recipe',
                'ingredients': '',
                'instructions': '',
                'source_url': url,
                'image_url': '',
                'notes': f'⚠️ {data.get("error", "Instagram authentication failed")}',
                'manual_input_required': False
            }
        
        # Handle API errors
        if data.get('error'):
            return {
                'title': 'Instagram Recipe',
                'ingredients': '',
                'instructions': '',
                'source_url': url,
                'image_url': data.get('image_url', ''),
                'notes': f'⚠️ {data["error"]}',
                'manual_input_required': False
            }

        caption = (data.get('caption') or '').strip()
        comments = data.get('comments', [])
        image_url = data.get('image_url', '')
        video_url = data.get('video_url', '')

        # If we got a caption, run the AI Instagram hierarchy
        if caption:
            print(f"Instagram API: Got caption ({len(caption)} chars) and {len(comments)} author comments")
            
            result = ai_extractor.extract_from_instagram_hierarchy(
                caption=caption,
                pinned_comments=comments,
                video_description=caption,  # For now, use caption as video description
                source_url=url  # Pass the URL for video analysis
            )
            result['source_url'] = url
            if image_url:
                result['image_url'] = image_url
            if video_url:
                result['video_url'] = video_url
            result['ai_processed'] = True
            return result

        # If no caption found, provide graceful fallback
        return {
            'title': 'Instagram Recipe',
            'ingredients': '',
            'instructions': '',
            'source_url': url,
            'image_url': image_url,
            'notes': 'No caption found on this reel. You can still add the recipe manually.',
            'manual_input_required': False
        }
        
    except Exception as e:
        print(f"Error in enhanced Instagram extraction: {e}")
        return {
            'title': 'Instagram Recipe',
            'ingredients': '',
            'instructions': 'Error extracting recipe. Please add details manually.',
            'source_url': url,
            'image_url': '',
            'notes': f'Extraction error: {str(e)}'
        }

def extract_from_pinterest_enhanced(url):
    """
    Enhanced Pinterest extraction with AI fallback
    Hierarchy: 1. Follow redirect → 2. Current extraction → 3. AI analysis
    """
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
        response = requests.get(url, headers=headers, allow_redirects=True, timeout=10)
        
        # Step 1: If Pinterest redirected us to the actual recipe site, extract from there
        if 'pinterest.com' not in response.url:
            website_result = extract_from_website(response.url)
            if website_result and website_result.get('ingredients') and website_result.get('instructions'):
                return website_result
        
        # Step 2: Try current extraction method on Pinterest page
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Try to find recipe information on Pinterest page itself
        title = soup.find('h1')
        title = title.get_text(strip=True) if title else 'Pinterest Recipe'
        
        # Look for description text
        description = soup.find('meta', {'property': 'og:description'})
        description_text = description.get('content', '') if description else ''
        
        # If we found some text, try AI extraction
        if description_text and AI_EXTRACTION_AVAILABLE:
            ai_extractor = AIRecipeExtractor()
            ai_result = ai_extractor.extract_from_text(description_text, "pinterest")
            
            if ai_result.get('confidence', 0) > 0.5:
                return {
                    'title': ai_result.get('title', title),
                    'ingredients': ai_result.get('ingredients', ''),
                    'instructions': ai_result.get('instructions', ''),
                    'source_url': url,
                    'image_url': '',
                    'notes': f"AI extracted from Pinterest. Confidence: {ai_result.get('confidence', 0):.2f}",
                    'ai_processed': True
                }
        
        # Step 3: Fallback to basic Pinterest extraction
        return {
            'title': title,
            'ingredients': '',
            'instructions': 'Check Pinterest for recipe details',
            'source_url': url,
            'image_url': '',
            'notes': 'Recipe from Pinterest - may need manual entry'
        }
        
    except Exception as e:
        print(f"Error extracting from Pinterest: {e}")
        return {
            'title': 'Pinterest Recipe',
            'ingredients': '',
            'instructions': 'Error extracting recipe. Please add details manually.',
            'source_url': url,
            'image_url': '',
            'notes': f'Extraction error: {str(e)}'
        }

def extract_from_website(url):
    """
    Extract recipe from a standard recipe website using schema.org markup and common patterns
    """
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Try to find JSON-LD schema.org Recipe markup (most reliable)
        recipe_data = extract_from_schema(soup)
        if recipe_data:
            recipe_data['source_url'] = url
            return recipe_data
        
        # Fallback: Try common recipe website patterns
        title = soup.find('h1')
        title = title.get_text(strip=True) if title else 'Web Recipe'
        
        # Try to find ingredients
        ingredients = []
        ingredient_sections = soup.find_all(['ul', 'div'], class_=re.compile('ingredient', re.I))
        for section in ingredient_sections:
            items = section.find_all(['li', 'p'])
            for item in items:
                text = item.get_text(strip=True)
                if text and len(text) < 200:  # Avoid grabbing paragraphs
                    ingredients.append(text)
        
        # Try to find instructions
        instructions = []
        instruction_sections = soup.find_all(['ol', 'div'], class_=re.compile('instruction|direction|method|step', re.I))
        for section in instruction_sections:
            items = section.find_all(['li', 'p'])
            for item in items:
                text = item.get_text(strip=True)
                if text:
                    instructions.append(text)
        
        # Try to find recipe image
        image_url = ''
        img = soup.find('img', class_=re.compile('recipe|featured', re.I))
        if img and img.get('src'):
            image_url = img['src']
        
        return {
            'title': title,
            'ingredients': '\n'.join(ingredients) if ingredients else '',
            'instructions': '\n'.join(f"{i+1}. {inst}" for i, inst in enumerate(instructions)) if instructions else '',
            'source_url': url,
            'image_url': image_url,
            'notes': ''
        }
    except Exception as e:
        print(f"Error extracting from website: {e}")
        return None

def extract_from_schema(soup):
    """
    Extract recipe data from schema.org JSON-LD markup
    """
    try:
        # Find all script tags with type application/ld+json
        scripts = soup.find_all('script', type='application/ld+json')
        
        for script in scripts:
            try:
                data = json.loads(script.string)
                
                # Handle both single objects and arrays
                if isinstance(data, list):
                    for item in data:
                        if item.get('@type') == 'Recipe':
                            return parse_recipe_schema(item)
                elif data.get('@type') == 'Recipe':
                    return parse_recipe_schema(data)
                elif data.get('@graph'):
                    # Some sites use @graph
                    for item in data['@graph']:
                        if item.get('@type') == 'Recipe':
                            return parse_recipe_schema(item)
            except json.JSONDecodeError:
                continue
        
        return None
    except Exception as e:
        print(f"Error extracting schema: {e}")
        return None

def parse_recipe_schema(data):
    """
    Parse a schema.org Recipe object into our format
    """
    ingredients = []
    if 'recipeIngredient' in data:
        ingredients = data['recipeIngredient']
    elif 'ingredients' in data:
        ingredients = data['ingredients']
    
    instructions = []
    if 'recipeInstructions' in data:
        inst_data = data['recipeInstructions']
        if isinstance(inst_data, list):
            for item in inst_data:
                if isinstance(item, dict):
                    if 'text' in item:
                        instructions.append(item['text'])
                    elif 'itemListElement' in item:
                        for step in item['itemListElement']:
                            if isinstance(step, dict) and 'text' in step:
                                instructions.append(step['text'])
                elif isinstance(item, str):
                    instructions.append(item)
        elif isinstance(inst_data, str):
            instructions = [inst_data]
    
    image_url = ''
    if 'image' in data:
        img = data['image']
        if isinstance(img, list) and len(img) > 0:
            image_url = img[0] if isinstance(img[0], str) else img[0].get('url', '')
        elif isinstance(img, dict):
            image_url = img.get('url', '')
        elif isinstance(img, str):
            image_url = img
    
    return {
        'title': data.get('name', 'Recipe'),
        'ingredients': '\n'.join(ingredients) if isinstance(ingredients, list) else ingredients,
        'instructions': '\n'.join(f"{i+1}. {inst}" for i, inst in enumerate(instructions)) if instructions else '',
        'image_url': image_url,
        'notes': data.get('description', '')
    }

