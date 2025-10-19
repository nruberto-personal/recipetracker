from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
import json
import re
from datetime import datetime
from recipe_extractor import extract_recipe
import os
from dotenv import load_dotenv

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

@app.route('/api/recipes', methods=['GET'])
def get_recipes():
    """Get all recipes with optional search/filter"""
    search = request.args.get('search', '')
    ingredient_filter = request.args.get('ingredient', '')
    
    db = get_db()
    
    if ingredient_filter:
        # Search by ingredient
        query = "SELECT * FROM recipes WHERE ingredients LIKE ? ORDER BY created_at DESC"
        recipes = db.execute(query, (f'%{ingredient_filter}%',)).fetchall()
    elif search:
        # General search across title, ingredients, and instructions
        query = """
            SELECT * FROM recipes 
            WHERE title LIKE ? OR ingredients LIKE ? OR instructions LIKE ?
            ORDER BY created_at DESC
        """
        search_term = f'%{search}%'
        recipes = db.execute(query, (search_term, search_term, search_term)).fetchall()
    else:
        # Get all recipes
        recipes = db.execute('SELECT * FROM recipes ORDER BY created_at DESC').fetchall()
    
    return jsonify([dict(recipe) for recipe in recipes])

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
    
    db = get_db()
    cursor = db.execute('''
        INSERT INTO recipes (title, ingredients, instructions, source_url, image_url, tags, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (
        _sanitize_field(data.get('title', 'Untitled Recipe')),
        _sanitize_field(data.get('ingredients', '')),
        _sanitize_field(data.get('instructions', '')),
        _sanitize_field(data.get('source_url', '')),
        _sanitize_field(data.get('image_url', '')),
        _sanitize_field(data.get('tags', '')),
        _sanitize_field(data.get('notes', ''))
    ))
    db.commit()
    
    recipe_id = cursor.lastrowid
    recipe = db.execute('SELECT * FROM recipes WHERE id = ?', (recipe_id,)).fetchone()
    
    return jsonify(dict(recipe)), 201

@app.route('/api/recipes/<int:recipe_id>', methods=['GET'])
def get_recipe(recipe_id):
    """Get a single recipe by ID"""
    db = get_db()
    recipe = db.execute('SELECT * FROM recipes WHERE id = ?', (recipe_id,)).fetchone()
    
    if recipe is None:
        return jsonify({'error': 'Recipe not found'}), 404
    
    return jsonify(dict(recipe))

@app.route('/api/recipes/<int:recipe_id>', methods=['PUT'])
def update_recipe(recipe_id):
    """Update a recipe"""
    data = request.json
    db = get_db()
    
    db.execute('''
        UPDATE recipes 
        SET title = ?, ingredients = ?, instructions = ?, source_url = ?, 
            image_url = ?, tags = ?, notes = ?
        WHERE id = ?
    ''', (
        data.get('title'),
        data.get('ingredients'),
        data.get('instructions'),
        data.get('source_url'),
        data.get('image_url'),
        data.get('tags'),
        data.get('notes'),
        recipe_id
    ))
    db.commit()
    
    recipe = db.execute('SELECT * FROM recipes WHERE id = ?', (recipe_id,)).fetchone()
    return jsonify(dict(recipe))

@app.route('/api/recipes/<int:recipe_id>', methods=['DELETE'])
def delete_recipe(recipe_id):
    """Delete a recipe"""
    db = get_db()
    db.execute('DELETE FROM recipes WHERE id = ?', (recipe_id,))
    db.commit()
    
    return jsonify({'message': 'Recipe deleted'}), 200

@app.route('/api/extract', methods=['POST'])
def extract_from_url():
    """Extract recipe data from a URL without saving"""
    data = request.json
    url = data.get('url')
    
    if not url:
        return jsonify({'error': 'URL is required'}), 400
    
    extracted = extract_recipe(url)
    
    if extracted:
        return jsonify(extracted)
    else:
        return jsonify({'error': 'Could not extract recipe from URL'}), 400

@app.route('/api/extract-text', methods=['POST'])
def extract_from_text():
    """Extract recipe data from text using AI"""
    data = request.json
    text = data.get('text')
    source_type = data.get('source_type', 'general')
    source_url = data.get('source_url', '')
    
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
        return jsonify(token_monitor.get_usage_summary())
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/usage/reset', methods=['POST'])
def reset_usage():
    """Reset usage data (admin function)"""
    try:
        from token_monitor import token_monitor
        token_monitor.reset_usage()
        return jsonify({'message': 'Usage data reset successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/ingredients', methods=['GET'])
def get_all_ingredients():
    """Get a list of all unique ingredients across all recipes"""
    db = get_db()
    recipes = db.execute('SELECT ingredients FROM recipes').fetchall()
    
    all_ingredients = set()
    for recipe in recipes:
        if recipe['ingredients']:
            # Split by newlines and clean up
            ingredients = recipe['ingredients'].split('\n')
            for ingredient in ingredients:
                ingredient = ingredient.strip()
                if ingredient:
                    all_ingredients.add(ingredient.lower())
    
    return jsonify(sorted(list(all_ingredients)))

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)

