from flask import Flask, request, jsonify
import logging
from flask_cors import CORS
import json
import re
from datetime import datetime
from recipe_extractor import extract_recipe
import os
from dotenv import load_dotenv
from db_manager import db_manager

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app)

# Structured, concise logging for Vercel
logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(asctime)s %(name)s: %(message)s')
logger = logging.getLogger("api")

@app.route('/api/recipes', methods=['GET'])
def get_recipes():
    """Get all recipes with optional search/filter"""
    search = request.args.get('search', '')
    ingredient_filter = request.args.get('ingredient', '')
    logger.info("GET /api/recipes search=%s ingredient=%s", search, ingredient_filter)
    recipes = db_manager.get_all_recipes(search=search, ingredient_filter=ingredient_filter)
    return jsonify(recipes)

def _sanitize_field(value):
    """Convert any field to string for database storage"""
    if value is None:
        return ''
    if isinstance(value, list):
        return '\n'.join(str(item) for item in value)
    return str(value)

@app.route('/api/recipes', methods=['POST'])
def add_recipe():
    """Add a new recipe"""
    data = request.json
    logger.info("POST /api/recipes body_keys=%s", list(data.keys()) if isinstance(data, dict) else type(data))
    
    # Only extract if URL is provided AND recipe data is empty (not already extracted)
    # This avoids redundant AI calls when user already clicked "Extract"
    if data.get('source_url') and not data.get('ingredients'):
        print("Extracting recipe from URL (data not yet extracted)...")
        extracted = extract_recipe(data['source_url'])
        if extracted:
            # Merge extracted data with provided data
            data = {**extracted, **data}
    else:
        if data.get('source_url') and data.get('ingredients'):
            print("Skipping extraction - recipe already extracted")
    
    # Sanitize fields
    recipe_data = {
        'title': _sanitize_field(data.get('title', 'Untitled Recipe')),
        'ingredients': _sanitize_field(data.get('ingredients', '')),
        'instructions': _sanitize_field(data.get('instructions', '')),
        'source_url': _sanitize_field(data.get('source_url', '')),
        'image_url': _sanitize_field(data.get('image_url', '')),
        'tags': _sanitize_field(data.get('tags', '')),
        'notes': _sanitize_field(data.get('notes', ''))
    }
    
    recipe = db_manager.add_recipe(recipe_data)
    return jsonify(recipe), 201

@app.route('/api/recipes/<recipe_id>', methods=['GET'])
def get_recipe(recipe_id):
    """Get a single recipe by ID"""
    logger.info("GET /api/recipes/%s", recipe_id)
    recipe = db_manager.get_recipe(recipe_id)
    
    if recipe is None:
        return jsonify({'error': 'Recipe not found'}), 404
    
    return jsonify(recipe)

@app.route('/api/recipes/<recipe_id>', methods=['PUT'])
def update_recipe(recipe_id):
    """Update a recipe"""
    data = request.json
    logger.info("PUT /api/recipes/%s body_keys=%s", recipe_id, list(data.keys()) if isinstance(data, dict) else type(data))
    recipe = db_manager.update_recipe(recipe_id, data)
    
    if recipe is None:
        return jsonify({'error': 'Recipe not found'}), 404
    
    return jsonify(recipe)

@app.route('/api/recipes/<recipe_id>', methods=['DELETE'])
def delete_recipe(recipe_id):
    """Delete a recipe"""
    logger.info("DELETE /api/recipes/%s", recipe_id)
    success = db_manager.delete_recipe(recipe_id)
    
    if not success:
        return jsonify({'error': 'Recipe not found'}), 404
    
    return jsonify({'message': 'Recipe deleted'}), 200

@app.route('/api/extract', methods=['POST'])
def extract_from_url():
    """Extract recipe data from a URL without saving"""
    data = request.json
    url = data.get('url')
    logger.info("POST /api/extract url=%s", url)
    
    if not url:
        return jsonify({'error': 'URL is required'}), 400
    
    extracted = extract_recipe(url)
    
    if extracted:
        return jsonify(extracted)
    else:
        return jsonify({'error': 'Could not extract recipe from URL'}), 400

@app.route('/api/extract-with-video', methods=['POST'])
def extract_with_video_analysis():
    """Extract recipe data with video analysis for Instagram reels"""
    data = request.json
    url = data.get('url')
    logger.info("POST /api/extract-with-video url=%s", url)
    
    if not url:
        return jsonify({'error': 'URL is required'}), 400
    
    if 'instagram.com/reel/' not in url:
        return jsonify({'error': 'Video analysis only available for Instagram reels'}), 400
    
    try:
        from ai_recipe_extractor import AIRecipeExtractor
        from instagram_api import get_instagram_api
        
        # Initialize AI extractor
        ai_extractor = AIRecipeExtractor()
        
        # Get Instagram data
        ig_api = get_instagram_api()
        instagram_data = ig_api.fetch_reel_data(url)
        
        if not instagram_data.get('is_authenticated'):
            return jsonify({
                'error': 'Instagram authentication required',
                'stage': 'authentication_failed'
            }), 400
        
        if instagram_data.get('error'):
            return jsonify({
                'error': instagram_data['error'],
                'stage': 'instagram_error'
            }), 400
        
        caption = (instagram_data.get('caption') or '').strip()
        comments = instagram_data.get('comments', [])
        
        # Run the full Instagram hierarchy with video analysis
        result = ai_extractor.extract_from_instagram_hierarchy(
            caption=caption,
            pinned_comments=comments,
            video_description=caption
        )
        
        result['source_url'] = url
        if instagram_data.get('image_url'):
            result['image_url'] = instagram_data['image_url']
        if instagram_data.get('video_url'):
            result['video_url'] = instagram_data['video_url']
        
        # Add progress information
        if result.get('extraction_method') == 'video_analysis':
            result['progress'] = {
                'stage': 'video_analysis_complete',
                'message': 'Video analysis completed successfully'
            }
        elif result.get('extraction_method') == 'incomplete':
            result['progress'] = {
                'stage': 'incomplete',
                'message': 'Some information missing - video analysis may be needed'
            }
        else:
            result['progress'] = {
                'stage': 'text_extraction_complete',
                'message': 'Recipe extracted from caption/comments'
            }
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({
            'error': f'Extraction failed: {str(e)}',
            'stage': 'error'
        }), 500

# Global progress tracking
video_analysis_progress = {}

@app.route('/api/video-progress/<path:url>', methods=['GET'])
def get_video_progress(url):
    """Get progress of video analysis"""
    progress = video_analysis_progress.get(url, {
        'status': 'not_started',
        'step': 0,
        'total_steps': 5,
        'message': 'Waiting to start...',
        'estimated_remaining': 0
    })
    return jsonify(progress)

def update_video_progress(url, step, total_steps, message, estimated_remaining=0):
    """Update video analysis progress"""
    video_analysis_progress[url] = {
        'status': 'in_progress',
        'step': step,
        'total_steps': total_steps,
        'message': message,
        'estimated_remaining': estimated_remaining,
        'progress_percent': (step / total_steps) * 100
    }

@app.route('/api/extract-text', methods=['POST'])
def extract_from_text():
    """Extract recipe data from text using AI"""
    data = request.json
    text = data.get('text')
    source_type = data.get('source_type', 'general')
    source_url = data.get('source_url', '')
    logger.info("POST /api/extract-text source=%s url=%s text_len=%s", source_type, source_url, len(text) if text else 0)
    
    if not text:
        return jsonify({'error': 'Text is required'}), 400
    
    try:
        from ai_recipe_extractor import AIRecipeExtractor
        from token_monitor import token_monitor
        
        # Check token limits before processing
        estimated_tokens = token_monitor.estimate_tokens(text) + 1000
        allowed, reason = token_monitor.check_limits(estimated_tokens)
        
        if not allowed:
            return jsonify({
                'error': f'Token limit exceeded: {reason}',
                'usage_summary': token_monitor.get_usage_summary()
            }), 429  # Too Many Requests
        
        print(f"DEBUG: Starting AI extraction for source_type: {source_type}")
        print(f"DEBUG: Text length: {len(text)} characters")
        
        try:
            ai_extractor = AIRecipeExtractor()
            print("DEBUG: AIRecipeExtractor initialized successfully")
        except Exception as e:
            print(f"DEBUG: Failed to initialize AIRecipeExtractor: {e}")
            return jsonify({'error': f'AI initialization failed: {str(e)}'}), 500
        
        # Use enhanced Instagram hierarchy if source is Instagram
        if source_type == 'instagram':
            # Split text into caption and comments if possible
            parts = text.split('\n\nComments:\n')
            caption = parts[0].strip()
            comments = parts[1].split('\n') if len(parts) > 1 else []
            comments = [c.strip() for c in comments if c.strip()]
            
            result = ai_extractor.extract_from_instagram_hierarchy(
                caption=caption,
                pinned_comments=comments,
                video_description=caption  # Use caption as video description for now
            )
        else:
            result = ai_extractor.extract_from_text(text, source_type)
        
        # Add source URL to result
        result['source_url'] = source_url
        
        # Add usage summary to response
        result['usage_summary'] = token_monitor.get_usage_summary()
        
        return jsonify(result)
        
    except Exception as e:
        print(f"AI extraction error: {e}")
        return jsonify({'error': f'AI extraction failed: {str(e)}'}), 500

@app.route('/api/usage', methods=['GET'])
def get_usage_summary():
    """Get current token usage summary"""
    try:
        from token_monitor import token_monitor
        summary = token_monitor.get_usage_summary()
        logger.info("GET /api/usage daily=%s hourly=%s total_cost=%s", summary.get('daily',{}).get('tokens_used'), summary.get('hourly',{}).get('tokens_used'), summary.get('total_cost'))
        return jsonify(summary)
    except Exception as e:
        logger.exception("/api/usage error: %s", e)
        return jsonify({'error': str(e)}), 500

@app.route('/api/usage/reset', methods=['POST'])
def reset_usage():
    """Reset usage data (admin function)"""
    try:
        from token_monitor import token_monitor
        token_monitor.reset_usage()
        logger.info("POST /api/usage/reset - reset done")
        return jsonify({'message': 'Usage data reset successfully'})
    except Exception as e:
        logger.exception("/api/usage/reset error: %s", e)
        return jsonify({'error': str(e)}), 500

@app.route('/api/ingredients', methods=['GET'])
def get_all_ingredients():
    """Get a list of all unique ingredients across all recipes"""
    ingredients = db_manager.get_all_ingredients()
    logger.info("GET /api/ingredients count=%s", len(ingredients))
    return jsonify(ingredients)

@app.route('/api/recipes/check-duplicates', methods=['POST'])
def check_duplicate_urls():
    """Check if any of the provided URLs already exist in the database"""
    data = request.json
    urls = data.get('urls', [])
    logger.info("POST /api/recipes/check-duplicates total=%s", len(urls))
    
    if not urls:
        return jsonify({'duplicates': []})
    
    existing_urls = db_manager.check_duplicate_urls(urls)
    
    return jsonify({
        'duplicates': existing_urls,
        'total_checked': len(urls),
        'duplicates_found': len(existing_urls)
    })

@app.route('/api/health', methods=['GET'])
def health():
    """Simple health endpoint with backend status."""
    try:
        backend = 'mongodb' if db_manager.use_mongodb else 'sqlite'
        return jsonify({'ok': True, 'backend': backend}), 200
    except Exception as e:
        logger.exception("/api/health error: %s", e)
        return jsonify({'ok': False, 'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)

