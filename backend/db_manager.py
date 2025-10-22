"""
Database abstraction layer that works with both SQLite (local) and MongoDB (production)
Automatically detects which database to use based on environment variables
"""

import os
import sqlite3
import logging
from urllib.parse import urlparse
from datetime import datetime
from typing import List, Dict, Optional
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

class DatabaseManager:
    def __init__(self):
        self.mongodb_uri = os.getenv('MONGODB_URI')
        self.use_mongodb = bool(self.mongodb_uri)
        
        if self.use_mongodb:
            logging.info("Using MongoDB for production")
            try:
                # Read TLS/timeout tuning flags from env
                tls_allow_invalid = os.getenv('MONGODB_TLS_ALLOW_INVALID_CERTS', 'false').lower() == 'true'
                tls_insecure = os.getenv('MONGODB_TLS_INSECURE', 'false').lower() == 'true'
                connect_timeout_ms = int(os.getenv('MONGODB_CONNECT_TIMEOUT_MS', '20000'))
                socket_timeout_ms = int(os.getenv('MONGODB_SOCKET_TIMEOUT_MS', '20000'))

                # Resolve conflict: these two cannot be true at the same time
                if tls_allow_invalid and tls_insecure:
                    logging.warning(
                        "Both MONGODB_TLS_ALLOW_INVALID_CERTS and MONGODB_TLS_INSECURE are true; "
                        "disabling tlsAllowInvalidCertificates and keeping tlsInsecure=true to satisfy driver constraints."
                    )
                    tls_allow_invalid = False

                # Sanitize URI for logs (mask credentials)
                try:
                    parsed = urlparse(self.mongodb_uri)
                    netloc_masked = parsed.hostname or 'unknown-host'
                    logging.info(
                        "MongoDB connection options | host=%s tlsInsecure=%s tlsAllowInvalid=%s "
                        "connectTimeoutMS=%s socketTimeoutMS=%s",
                        netloc_masked, tls_insecure, tls_allow_invalid, connect_timeout_ms, socket_timeout_ms
                    )
                except Exception:
                    pass

                # Build kwargs without specifying mutually exclusive TLS flags together
                mongo_kwargs = dict(
                    connectTimeoutMS=connect_timeout_ms,
                    socketTimeoutMS=socket_timeout_ms,
                    serverSelectionTimeoutMS=30000,
                )
                # OCSP checks can fail in some serverless environments
                disable_ocsp = os.getenv('MONGODB_TLS_DISABLE_OCSP', 'true').lower() == 'true'
                if disable_ocsp:
                    mongo_kwargs['tlsDisableOCSPEndpointCheck'] = True
                    logging.info("MongoDB TLS: tlsDisableOCSPEndpointCheck=true")
                if tls_insecure:
                    mongo_kwargs['tlsInsecure'] = True
                    logging.info("MongoDB TLS mode: tlsInsecure=true")
                elif tls_allow_invalid:
                    mongo_kwargs['tlsAllowInvalidCertificates'] = True
                    logging.info("MongoDB TLS mode: tlsAllowInvalidCertificates=true")

                self.client = MongoClient(self.mongodb_uri, **mongo_kwargs)
                # Test connection
                self.client.admin.command('ping')
                self.db = self.client['recipetracker']
                self.recipes = self.db['recipes']
                logging.info("MongoDB connected successfully!")
            except Exception as e:
                logging.exception("MongoDB connection failed; falling back to SQLite: %s", e)
                self.use_mongodb = False
                self._init_sqlite()
        else:
            logging.info("Using SQLite for local development")
            self._init_sqlite()
    
    def _init_sqlite(self):
        """Initialize SQLite database"""
        if os.environ.get('VERCEL'):
            self.db_path = '/tmp/recipes.db'
        else:
            self.db_path = 'recipes.db'
        
        # Create tables if they don't exist
        conn = sqlite3.connect(self.db_path)
        conn.execute('''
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
        conn.commit()
        conn.close()
    
    def _get_sqlite_connection(self):
        """Get SQLite connection with row factory"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def get_all_recipes(self, search: str = '', ingredient_filter: str = '') -> List[Dict]:
        """Get all recipes with optional search/filter"""
        if self.use_mongodb:
            return self._mongo_get_recipes(search, ingredient_filter)
        else:
            return self._sqlite_get_recipes(search, ingredient_filter)
    
    def _mongo_get_recipes(self, search: str = '', ingredient_filter: str = '') -> List[Dict]:
        """MongoDB implementation of get recipes"""
        query = {}
        
        if ingredient_filter:
            query['ingredients'] = {'$regex': ingredient_filter, '$options': 'i'}
        elif search:
            query['$or'] = [
                {'title': {'$regex': search, '$options': 'i'}},
                {'ingredients': {'$regex': search, '$options': 'i'}},
                {'instructions': {'$regex': search, '$options': 'i'}}
            ]
        
        recipes = list(self.recipes.find(query).sort('created_at', -1))
        
        # Convert MongoDB _id to id for compatibility
        for recipe in recipes:
            recipe['id'] = str(recipe['_id'])
            del recipe['_id']
            # Ensure created_at is a string
            if isinstance(recipe.get('created_at'), datetime):
                recipe['created_at'] = recipe['created_at'].isoformat()
        
        return recipes
    
    def _sqlite_get_recipes(self, search: str = '', ingredient_filter: str = '') -> List[Dict]:
        """SQLite implementation of get recipes"""
        conn = self._get_sqlite_connection()
        
        if ingredient_filter:
            query = "SELECT * FROM recipes WHERE ingredients LIKE ? ORDER BY created_at DESC"
            recipes = conn.execute(query, (f'%{ingredient_filter}%',)).fetchall()
        elif search:
            query = """
                SELECT * FROM recipes 
                WHERE title LIKE ? OR ingredients LIKE ? OR instructions LIKE ?
                ORDER BY created_at DESC
            """
            search_term = f'%{search}%'
            recipes = conn.execute(query, (search_term, search_term, search_term)).fetchall()
        else:
            recipes = conn.execute('SELECT * FROM recipes ORDER BY created_at DESC').fetchall()
        
        conn.close()
        return [dict(recipe) for recipe in recipes]
    
    def add_recipe(self, recipe_data: Dict) -> Dict:
        """Add a new recipe"""
        if self.use_mongodb:
            return self._mongo_add_recipe(recipe_data)
        else:
            return self._sqlite_add_recipe(recipe_data)
    
    def _mongo_add_recipe(self, recipe_data: Dict) -> Dict:
        """MongoDB implementation of add recipe"""
        recipe_data['created_at'] = datetime.utcnow()
        result = self.recipes.insert_one(recipe_data)
        recipe_data['id'] = str(result.inserted_id)
        recipe_data['created_at'] = recipe_data['created_at'].isoformat()
        del recipe_data['_id']
        return recipe_data
    
    def _sqlite_add_recipe(self, recipe_data: Dict) -> Dict:
        """SQLite implementation of add recipe"""
        conn = self._get_sqlite_connection()
        cursor = conn.execute('''
            INSERT INTO recipes (title, ingredients, instructions, source_url, image_url, tags, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            recipe_data.get('title', 'Untitled Recipe'),
            recipe_data.get('ingredients', ''),
            recipe_data.get('instructions', ''),
            recipe_data.get('source_url', ''),
            recipe_data.get('image_url', ''),
            recipe_data.get('tags', ''),
            recipe_data.get('notes', '')
        ))
        conn.commit()
        recipe_id = cursor.lastrowid
        recipe = conn.execute('SELECT * FROM recipes WHERE id = ?', (recipe_id,)).fetchone()
        conn.close()
        return dict(recipe)
    
    def get_recipe(self, recipe_id: str) -> Optional[Dict]:
        """Get a single recipe by ID"""
        if self.use_mongodb:
            return self._mongo_get_recipe(recipe_id)
        else:
            return self._sqlite_get_recipe(recipe_id)
    
    def _mongo_get_recipe(self, recipe_id: str) -> Optional[Dict]:
        """MongoDB implementation of get recipe"""
        from bson import ObjectId
        try:
            recipe = self.recipes.find_one({'_id': ObjectId(recipe_id)})
            if recipe:
                recipe['id'] = str(recipe['_id'])
                del recipe['_id']
                if isinstance(recipe.get('created_at'), datetime):
                    recipe['created_at'] = recipe['created_at'].isoformat()
            return recipe
        except:
            return None
    
    def _sqlite_get_recipe(self, recipe_id: str) -> Optional[Dict]:
        """SQLite implementation of get recipe"""
        conn = self._get_sqlite_connection()
        recipe = conn.execute('SELECT * FROM recipes WHERE id = ?', (recipe_id,)).fetchone()
        conn.close()
        return dict(recipe) if recipe else None
    
    def update_recipe(self, recipe_id: str, recipe_data: Dict) -> Optional[Dict]:
        """Update a recipe"""
        if self.use_mongodb:
            return self._mongo_update_recipe(recipe_id, recipe_data)
        else:
            return self._sqlite_update_recipe(recipe_id, recipe_data)
    
    def _mongo_update_recipe(self, recipe_id: str, recipe_data: Dict) -> Optional[Dict]:
        """MongoDB implementation of update recipe"""
        from bson import ObjectId
        try:
            # Remove fields that shouldn't be updated
            update_data = {k: v for k, v in recipe_data.items() if k not in ['id', '_id', 'created_at']}
            
            self.recipes.update_one(
                {'_id': ObjectId(recipe_id)},
                {'$set': update_data}
            )
            return self._mongo_get_recipe(recipe_id)
        except:
            return None
    
    def _sqlite_update_recipe(self, recipe_id: str, recipe_data: Dict) -> Optional[Dict]:
        """SQLite implementation of update recipe"""
        conn = self._get_sqlite_connection()
        conn.execute('''
            UPDATE recipes 
            SET title = ?, ingredients = ?, instructions = ?, source_url = ?, 
                image_url = ?, tags = ?, notes = ?
            WHERE id = ?
        ''', (
            recipe_data.get('title'),
            recipe_data.get('ingredients'),
            recipe_data.get('instructions'),
            recipe_data.get('source_url'),
            recipe_data.get('image_url'),
            recipe_data.get('tags'),
            recipe_data.get('notes'),
            recipe_id
        ))
        conn.commit()
        recipe = conn.execute('SELECT * FROM recipes WHERE id = ?', (recipe_id,)).fetchone()
        conn.close()
        return dict(recipe) if recipe else None
    
    def delete_recipe(self, recipe_id: str) -> bool:
        """Delete a recipe"""
        if self.use_mongodb:
            return self._mongo_delete_recipe(recipe_id)
        else:
            return self._sqlite_delete_recipe(recipe_id)
    
    def _mongo_delete_recipe(self, recipe_id: str) -> bool:
        """MongoDB implementation of delete recipe"""
        from bson import ObjectId
        try:
            result = self.recipes.delete_one({'_id': ObjectId(recipe_id)})
            return result.deleted_count > 0
        except:
            return False
    
    def _sqlite_delete_recipe(self, recipe_id: str) -> bool:
        """SQLite implementation of delete recipe"""
        conn = self._get_sqlite_connection()
        conn.execute('DELETE FROM recipes WHERE id = ?', (recipe_id,))
        conn.commit()
        conn.close()
        return True
    
    def get_all_ingredients(self) -> List[str]:
        """Get a list of all unique ingredients"""
        if self.use_mongodb:
            return self._mongo_get_ingredients()
        else:
            return self._sqlite_get_ingredients()
    
    def _mongo_get_ingredients(self) -> List[str]:
        """MongoDB implementation of get ingredients"""
        recipes = self.recipes.find({}, {'ingredients': 1})
        all_ingredients = set()
        
        for recipe in recipes:
            if recipe.get('ingredients'):
                ingredients = recipe['ingredients'].split('\n')
                for ingredient in ingredients:
                    ingredient = ingredient.strip()
                    if ingredient:
                        all_ingredients.add(ingredient.lower())
        
        return sorted(list(all_ingredients))
    
    def _sqlite_get_ingredients(self) -> List[str]:
        """SQLite implementation of get ingredients"""
        conn = self._get_sqlite_connection()
        recipes = conn.execute('SELECT ingredients FROM recipes').fetchall()
        conn.close()
        
        all_ingredients = set()
        for recipe in recipes:
            if recipe['ingredients']:
                ingredients = recipe['ingredients'].split('\n')
                for ingredient in ingredients:
                    ingredient = ingredient.strip()
                    if ingredient:
                        all_ingredients.add(ingredient.lower())
        
        return sorted(list(all_ingredients))
    
    def check_duplicate_urls(self, urls: List[str]) -> List[str]:
        """Check if any URLs already exist in the database"""
        if self.use_mongodb:
            return self._mongo_check_duplicates(urls)
        else:
            return self._sqlite_check_duplicates(urls)
    
    def _mongo_check_duplicates(self, urls: List[str]) -> List[str]:
        """MongoDB implementation of check duplicates"""
        recipes = self.recipes.find({'source_url': {'$in': urls}}, {'source_url': 1})
        return [recipe['source_url'] for recipe in recipes]
    
    def _sqlite_check_duplicates(self, urls: List[str]) -> List[str]:
        """SQLite implementation of check duplicates"""
        if not urls:
            return []
        
        conn = self._get_sqlite_connection()
        placeholders = ','.join(['?' for _ in urls])
        query = f"SELECT source_url FROM recipes WHERE source_url IN ({placeholders})"
        existing_recipes = conn.execute(query, urls).fetchall()
        conn.close()
        
        return [recipe['source_url'] for recipe in existing_recipes]

# Global database manager instance
db_manager = DatabaseManager()

