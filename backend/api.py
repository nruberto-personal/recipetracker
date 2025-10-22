# Vercel API entry point
from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
import json
import re
from datetime import datetime
import os
from dotenv import load_dotenv

# Try to import recipe extraction modules, fall back gracefully if not available
try:
    from recipe_extractor import extract_recipe
    RECIPE_EXTRACTION_AVAILABLE = True
except ImportError as e:
    print(f"Recipe extraction not available: {e}")
    RECIPE_EXTRACTION_AVAILABLE = False
    
    def extract_recipe(url):
        return {
            'title': 'Recipe from URL',
            'ingredients': 'Please add ingredients manually',
            'instructions': 'Please add instructions manually',
            'source_url': url,
            'image_url': '',
            'message': 'Recipe extraction temporarily unavailable'
        }

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app)

DATABASE = 'recipes.db'

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with app.app_context():
        db = get_db()
        db.execute('''
            CREATE TABLE IF NOT EXISTS recipes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                ingredients TEXT,
                instructions TEXT,
                source_url TEXT,
                image_url TEXT,
                tags TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        db.commit()

# Initialize database on startup
init_db()

@app.route('/api/recipes', methods=['GET'])
def get_recipes():
    """Get all recipes with optional search/filter"""
    try:
        search = request.args.get('search', '')
        ingredient_filter = request.args.get('ingredient', '')
        
        db = get_db()
        
        if ingredient_filter:
            query = '''
                SELECT * FROM recipes 
                WHERE LOWER(ingredients) LIKE LOWER(?) 
                ORDER BY created_at DESC
            '''
            recipes = db.execute(query, (f'%{ingredient_filter}%',)).fetchall()
        elif search:
            query = '''
                SELECT * FROM recipes 
                WHERE LOWER(title) LIKE LOWER(?) 
                OR LOWER(ingredients) LIKE LOWER(?) 
                OR LOWER(instructions) LIKE LOWER(?)
                ORDER BY created_at DESC
            '''
            search_term = f'%{search}%'
            recipes = db.execute(query, (search_term, search_term, search_term)).fetchall()
        else:
            recipes = db.execute('SELECT * FROM recipes ORDER BY created_at DESC').fetchall()
        
        return jsonify([dict(recipe) for recipe in recipes])
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/recipes', methods=['POST'])
def add_recipe():
    """Add a new recipe"""
    try:
        data = request.json
        required_fields = ['title']
        
        for field in required_fields:
            if field not in data or not data[field].strip():
                return jsonify({'error': f'{field} is required'}), 400
        
        db = get_db()
        cursor = db.execute('''
            INSERT INTO recipes (title, ingredients, instructions, source_url, image_url, tags, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            data['title'],
            data.get('ingredients', ''),
            data.get('instructions', ''),
            data.get('source_url', ''),
            data.get('image_url', ''),
            data.get('tags', ''),
            data.get('notes', '')
        ))
        db.commit()
        
        recipe_id = cursor.lastrowid
        new_recipe = db.execute('SELECT * FROM recipes WHERE id = ?', (recipe_id,)).fetchone()
        
        return jsonify(dict(new_recipe)), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/recipes/<int:recipe_id>', methods=['PUT'])
def update_recipe(recipe_id):
    """Update an existing recipe"""
    try:
        data = request.json
        db = get_db()
        
        # Check if recipe exists
        existing = db.execute('SELECT * FROM recipes WHERE id = ?', (recipe_id,)).fetchone()
        if not existing:
            return jsonify({'error': 'Recipe not found'}), 404
        
        db.execute('''
            UPDATE recipes 
            SET title = ?, ingredients = ?, instructions = ?, source_url = ?, 
                image_url = ?, tags = ?, notes = ?
            WHERE id = ?
        ''', (
            data.get('title', existing['title']),
            data.get('ingredients', existing['ingredients']),
            data.get('instructions', existing['instructions']),
            data.get('source_url', existing['source_url']),
            data.get('image_url', existing['image_url']),
            data.get('tags', existing['tags']),
            data.get('notes', existing['notes']),
            recipe_id
        ))
        db.commit()
        
        updated_recipe = db.execute('SELECT * FROM recipes WHERE id = ?', (recipe_id,)).fetchone()
        return jsonify(dict(updated_recipe))
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/recipes/<int:recipe_id>', methods=['DELETE'])
def delete_recipe(recipe_id):
    """Delete a recipe"""
    try:
        db = get_db()
        
        # Check if recipe exists
        existing = db.execute('SELECT * FROM recipes WHERE id = ?', (recipe_id,)).fetchone()
        if not existing:
            return jsonify({'error': 'Recipe not found'}), 404
        
        db.execute('DELETE FROM recipes WHERE id = ?', (recipe_id,))
        db.commit()
        
        return jsonify({'message': 'Recipe deleted successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/extract', methods=['POST'])
def extract_recipe_endpoint():
    """Extract recipe from URL"""
    try:
        data = request.json
        url = data.get('url', '')
        
        if not url:
            return jsonify({'error': 'URL is required'}), 400
        
        # Use the actual recipe extraction function
        result = extract_recipe(url)
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/extract-with-video', methods=['POST'])
def extract_recipe_with_video():
    """Extract recipe from video URL"""
    try:
        data = request.json
        url = data.get('url', '')
        
        if not url:
            return jsonify({'error': 'URL is required'}), 400
        
        if 'instagram.com/reel/' not in url:
            return jsonify({'error': 'Video analysis only available for Instagram reels'}), 400
        
        # Try to import AI extraction modules
        try:
            from ai_recipe_extractor import AIRecipeExtractor
            from instagram_api import get_instagram_api
        except ImportError as e:
            return jsonify({
                'error': 'AI extraction not available in this deployment',
                'message': 'Please add recipe details manually'
            }), 503
        
        # Initialize AI extractor
        ai_extractor = AIRecipeExtractor()
        
        # Get Instagram data
        ig_api = get_instagram_api()
        instagram_data = ig_api.fetch_reel_data(url)
        
        if not instagram_data.get('is_authenticated'):
            return jsonify({
                'error': 'Instagram authentication required',
                'stage': 'authentication_failed'
            }), 401
        
        if not instagram_data.get('success'):
            return jsonify({
                'error': f"Failed to fetch reel data: {instagram_data.get('error', 'Unknown error')}",
                'stage': 'instagram_error'
            }), 400
        
        # Extract recipe using AI
        result = ai_extractor.extract_from_instagram_reel(instagram_data)
        
        if result.get('confidence', 0) < 0.3:
            return jsonify({
                'error': 'Could not extract recipe from video',
                'stage': 'extraction_failed',
                'message': 'The video may not contain a clear recipe'
            }), 400
        
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/extract-text', methods=['POST'])
def extract_from_text():
    """Extract recipe from text using AI"""
    try:
        data = request.json
        text = data.get('text', '')
        source_type = data.get('source_type', 'general')
        source_url = data.get('source_url', '')
        
        if not text:
            return jsonify({'error': 'Text is required'}), 400
        
        # Try to import AI extraction modules
        try:
            from ai_recipe_extractor import AIRecipeExtractor
            from token_monitor import token_monitor
        except ImportError as e:
            return jsonify({
                'error': 'AI text extraction not available in this deployment',
                'message': 'Please add recipe details manually'
            }), 503
        
        # Check token limits before processing
        estimated_tokens = token_monitor.estimate_tokens(text) + 1000
        allowed, reason = token_monitor.check_limits(estimated_tokens)
        
        if not allowed:
            return jsonify({
                'error': 'Token limit exceeded',
                'message': reason
            }), 429
        
        # Initialize AI extractor
        ai_extractor = AIRecipeExtractor()
        
        # Extract recipe from text
        result = ai_extractor.extract_from_text(text, source_type)
        
        if result.get('confidence', 0) < 0.3:
            return jsonify({
                'error': 'Could not extract recipe from text',
                'message': 'The text may not contain a clear recipe'
            }), 400
        
        # Add source URL if provided
        if source_url:
            result['source_url'] = source_url
        
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/usage', methods=['GET'])
def get_usage():
    """Get usage statistics"""
    try:
        # Try to import token monitor
        try:
            from token_monitor import token_monitor
            usage_data = token_monitor.get_usage_summary()
            return jsonify(usage_data)
        except ImportError:
            # Fallback if token monitor not available
            return jsonify({
                'total_recipes': 0,
                'total_extractions': 0,
                'ai_tokens_used': 0,
                'last_reset': datetime.now().isoformat(),
                'message': 'Usage tracking not available in this deployment'
            })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/usage/reset', methods=['POST'])
def reset_usage():
    """Reset usage statistics"""
    try:
        # Try to import token monitor
        try:
            from token_monitor import token_monitor
            token_monitor.reset_usage()
            return jsonify({'message': 'Usage data reset successfully'})
        except ImportError:
            return jsonify({'message': 'Usage tracking not available in this deployment'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/recipes/check-duplicates', methods=['POST'])
def check_duplicate_urls():
    """Check if any of the provided URLs already exist in the database"""
    try:
        data = request.json
        urls = data.get('urls', [])
        
        if not urls:
            return jsonify({'duplicates': []})
        
        db = get_db()
        
        # Create placeholders for the SQL query
        placeholders = ','.join(['?' for _ in urls])
        query = f"SELECT source_url FROM recipes WHERE source_url IN ({placeholders})"
        
        existing_recipes = db.execute(query, urls).fetchall()
        existing_urls = [recipe['source_url'] for recipe in existing_recipes]
        
        return jsonify({
            'duplicates': existing_urls,
            'total_checked': len(urls),
            'duplicates_found': len(existing_urls)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/ingredients', methods=['GET'])
def get_ingredients():
    """Get all unique ingredients from recipes"""
    try:
        db = get_db()
        recipes = db.execute('SELECT ingredients FROM recipes WHERE ingredients IS NOT NULL AND ingredients != ""').fetchall()
        
        all_ingredients = set()
        for recipe in recipes:
            ingredients_text = recipe['ingredients']
            if ingredients_text:
                # Simple ingredient extraction - split by common separators
                ingredients = re.split(r'[,\n\r]+', ingredients_text)
                for ingredient in ingredients:
                    ingredient = ingredient.strip()
                    if ingredient:
                        all_ingredients.add(ingredient)
        
        return jsonify(sorted(list(all_ingredients)))
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Vercel handler
def handler(request):
    return app(request)

if __name__ == '__main__':
    app.run(debug=True)
