# Vercel entry point for the Flask app
import sys
import os

# Add the backend directory to Python path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

# Also add the parent directory in case modules are imported from there
parent_dir = os.path.dirname(backend_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

# Try different import approaches
app = None

# Approach 1: Direct import
try:
    from app import app
    print("Successfully imported app from app.py (direct import)")
except ImportError as e:
    print(f"Direct import failed: {e}")
    
    # Approach 2: Import from backend.app
    try:
        from backend.app import app
        print("Successfully imported app from backend.app")
    except ImportError as e2:
        print(f"Backend import failed: {e2}")
        
        # Approach 3: Import from current directory
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location("app", os.path.join(backend_dir, "app.py"))
            app_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(app_module)
            app = app_module.app
            print("Successfully imported app using importlib")
        except Exception as e3:
            print(f"Importlib import failed: {e3}")
            print(f"Current working directory: {os.getcwd()}")
            print(f"Python path: {sys.path}")
            print(f"Files in backend directory: {os.listdir(backend_dir) if os.path.exists(backend_dir) else 'Directory not found'}")
            raise

if app is None:
    raise ImportError("Could not import Flask app from any method")

# Ensure the app is properly configured for Vercel
app.config['ENV'] = 'production'

# Create a proper handler function for Vercel
def handler(request):
    """Vercel handler function"""
    return app(request)

# Also expose the app directly for compatibility
handler.app = app
