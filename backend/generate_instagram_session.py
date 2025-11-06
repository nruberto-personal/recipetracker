#!/usr/bin/env python3
"""
Generate a fresh Instagram session ID for use in production environments.

Usage:
    python generate_instagram_session.py

This script will:
1. Log in to Instagram using your credentials from .env
2. Generate a session file (instagram_session.json)
3. Display the session ID to copy to your Vercel environment variables
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

try:
    from instagrapi import Client
    from instagrapi.exceptions import LoginRequired, ClientError, ChallengeRequired
except ImportError:
    print("❌ Error: instagrapi not installed")
    print("\nInstall it with:")
    print("  pip install instagrapi")
    sys.exit(1)


def generate_session():
    """Generate fresh Instagram session"""
    
    username = os.getenv('INSTAGRAM_USERNAME')
    password = os.getenv('INSTAGRAM_PASSWORD')
    
    if not username or not password:
        print("❌ Error: Instagram credentials not found in .env file")
        print("\nPlease add these to your .env file:")
        print("  INSTAGRAM_USERNAME=your_username")
        print("  INSTAGRAM_PASSWORD=your_password")
        sys.exit(1)
    
    print(f"🔐 Logging in as @{username}...")
    
    try:
        client = Client()
        client.delay_range = [1, 3]
        
        # Perform login
        client.login(username, password)
        
        print("✅ Login successful!")
        
        # Save session to file
        session_file = Path(__file__).parent / 'instagram_session.json'
        client.dump_settings(session_file)
        print(f"💾 Session saved to {session_file}")
        
        # Extract and display session ID
        session_id = client.sessionid
        
        print("\n" + "="*60)
        print("✨ SUCCESS! Your Instagram session ID:")
        print("="*60)
        print(f"\n{session_id}\n")
        print("="*60)
        print("\n📋 Next steps:")
        print("1. Copy the session ID above")
        print("2. Go to your Vercel project settings")
        print("3. Add/update environment variable:")
        print(f"   INSTAGRAM_SESSION_ID={session_id}")
        print("4. Redeploy your app")
        print("\n💡 This session ID should work for several weeks/months")
        print("   Re-run this script when it expires.")
        print("="*60 + "\n")
        
    except ChallengeRequired as e:
        print("\n⚠️  Instagram requires additional verification (2FA/challenge)")
        print("This often happens when logging in from a new location/device.")
        print("\nTroubleshooting:")
        print("1. Try logging into Instagram on a browser from this computer")
        print("2. Complete any security challenges")
        print("3. Wait a few minutes and try this script again")
        print(f"\nError details: {e}")
        sys.exit(1)
        
    except LoginRequired as e:
        print("\n❌ Login failed - credentials may be incorrect")
        print(f"Error: {e}")
        sys.exit(1)
        
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        print("\nIf the problem persists, try:")
        print("1. Verify your Instagram credentials are correct")
        print("2. Check if Instagram is blocking automated access")
        print("3. Try logging in via browser first")
        sys.exit(1)


if __name__ == "__main__":
    print("Instagram Session Generator")
    print("=" * 60)
    generate_session()


