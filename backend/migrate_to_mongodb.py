"""
One-time migration script to move recipes from SQLite to MongoDB
Run this once to migrate your existing recipes, then use MongoDB everywhere
"""

import sqlite3
import os
from dotenv import load_dotenv
from pymongo import MongoClient
from datetime import datetime

def migrate_sqlite_to_mongodb():
    """Migrate all recipes from SQLite to MongoDB"""
    
    # Load environment variables
    load_dotenv()
    
    mongodb_uri = os.getenv('MONGODB_URI')
    if not mongodb_uri:
        print("❌ Error: MONGODB_URI not found in .env file")
        print("Please add your MongoDB connection string to .env:")
        print("MONGODB_URI=mongodb+srv://user:password@cluster.mongodb.net/recipetracker")
        return
    
    # Check if SQLite database exists
    sqlite_db = 'recipes.db'
    if not os.path.exists(sqlite_db):
        print(f"❌ Error: {sqlite_db} not found")
        print("No recipes to migrate!")
        return
    
    print(f"🔍 Connecting to MongoDB...")
    try:
        # Connect to MongoDB
        client = MongoClient(mongodb_uri)
        client.admin.command('ping')
        db = client['recipetracker']
        recipes_collection = db['recipes']
        print("✅ Connected to MongoDB successfully!")
    except Exception as e:
        print(f"❌ MongoDB connection failed: {e}")
        return
    
    print(f"\n🔍 Reading recipes from {sqlite_db}...")
    try:
        # Connect to SQLite
        conn = sqlite3.connect(sqlite_db)
        conn.row_factory = sqlite3.Row
        cursor = conn.execute('SELECT * FROM recipes ORDER BY created_at')
        recipes = cursor.fetchall()
        conn.close()
        
        if not recipes:
            print("ℹ️  No recipes found in SQLite database")
            return
        
        print(f"📚 Found {len(recipes)} recipes to migrate\n")
        
        # Migrate each recipe
        migrated = 0
        skipped = 0
        
        for recipe in recipes:
            recipe_dict = dict(recipe)
            
            # Check if recipe already exists in MongoDB (by source_url or title)
            existing = None
            if recipe_dict.get('source_url'):
                existing = recipes_collection.find_one({'source_url': recipe_dict['source_url']})
            
            if existing:
                print(f"⏭️  Skipping: '{recipe_dict['title']}' (already exists)")
                skipped += 1
                continue
            
            # Convert created_at to datetime if it's a string
            if isinstance(recipe_dict.get('created_at'), str):
                try:
                    recipe_dict['created_at'] = datetime.fromisoformat(recipe_dict['created_at'])
                except:
                    recipe_dict['created_at'] = datetime.utcnow()
            elif not recipe_dict.get('created_at'):
                recipe_dict['created_at'] = datetime.utcnow()
            
            # Remove SQLite ID (MongoDB will create its own)
            if 'id' in recipe_dict:
                del recipe_dict['id']
            
            # Insert into MongoDB
            result = recipes_collection.insert_one(recipe_dict)
            print(f"✅ Migrated: '{recipe_dict['title']}'")
            migrated += 1
        
        print(f"\n{'='*60}")
        print(f"🎉 Migration complete!")
        print(f"   - Migrated: {migrated} recipes")
        print(f"   - Skipped: {skipped} recipes (already existed)")
        print(f"   - Total in MongoDB: {recipes_collection.count_documents({})}")
        print(f"{'='*60}")
        
        # Ask if user wants to backup SQLite
        print(f"\n💡 Next steps:")
        print(f"   1. Verify recipes in MongoDB Atlas dashboard")
        print(f"   2. Optionally rename {sqlite_db} to {sqlite_db}.backup")
        print(f"   3. From now on, use MongoDB for all operations")
        print(f"   4. Update .env to include MONGODB_URI for local development")
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    print("="*60)
    print("📦 SQLite → MongoDB Migration Script")
    print("="*60)
    print()
    
    migrate_sqlite_to_mongodb()

