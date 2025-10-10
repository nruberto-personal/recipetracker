"""
Simple setup for AI-only recipe extraction
No Instagram/Pinterest APIs needed!
"""

import os

def setup_ai_only():
    print("Recipe Tracker - AI-Only Setup")
    print("=" * 40)
    print()
    print("This setup uses AI to extract recipes from text.")
    print("No complex APIs needed - just OpenAI!")
    print()
    print("How it works:")
    print("1. You paste Instagram/Pinterest URLs")
    print("2. App extracts what it can automatically")
    print("3. For Instagram: You copy/paste caption + comments")
    print("4. AI extracts the exact recipe from your text")
    print()
    
    # Get OpenAI API key
    openai_key = input("Enter your OpenAI API key: ").strip()
    
    if not openai_key:
        print("ERROR: OpenAI API key is required!")
        print("Get one at: https://platform.openai.com/api-keys")
        print("Cost: ~$5-10/month for moderate use")
        return
    
    # Create .env file
    env_content = f"""# OpenAI API (Required for AI-powered extraction)
OPENAI_API_KEY={openai_key}

# Flask
FLASK_SECRET_KEY=your_secret_key_here_change_this_in_production

# Instagram/Pinterest APIs not needed - using AI-only approach
"""
    
    try:
        with open('backend/.env', 'w') as f:
            f.write(env_content)
        
        print("\nSUCCESS: .env file created!")
        print("Location: backend/.env")
        print()
        print("Next steps:")
        print("1. Restart your Flask backend")
        print("2. Test with Instagram/Pinterest URLs")
        print("3. For Instagram: Copy/paste captions when prompted")
        print()
        print("Benefits of this approach:")
        print("✅ No complex API setup")
        print("✅ No account risks")
        print("✅ Works with any text you provide")
        print("✅ AI preserves exact recipe text")
        print("✅ No rate limits or restrictions")
        
    except Exception as e:
        print(f"ERROR: {e}")

if __name__ == '__main__':
    setup_ai_only()
