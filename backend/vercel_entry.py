# Vercel entry point for the Flask app
import sys
import os

# Add the backend directory to Python path so imports work
sys.path.insert(0, os.path.dirname(__file__))

from app import app
from db_manager import db_manager

# Database initialization happens automatically in db_manager
# If MONGODB_URI is set, uses MongoDB
# Otherwise, uses SQLite (with automatic /tmp handling on Vercel)
print(f"Database initialized: {'MongoDB' if db_manager.use_mongodb else 'SQLite'}")

# This is the entry point that Vercel will use
handler = app
