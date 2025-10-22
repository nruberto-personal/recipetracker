# Vercel entry point for the Flask app
import sys
import os

# Ensure backend directory is importable
sys.path.insert(0, os.path.dirname(__file__))

from app import app  # Flask WSGI application
from db_manager import db_manager

# Log which database backend is active
print(f"Database initialized: {'MongoDB' if db_manager.use_mongodb else 'SQLite'}")

# Export the WSGI app as `app` for @vercel/python
# Do NOT export `handler` to avoid mis-detection as a BaseHTTPRequestHandler
# The runtime will look for `app` by default for WSGI
