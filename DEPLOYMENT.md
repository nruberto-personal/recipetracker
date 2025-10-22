# 🚀 Vercel Deployment Guide

## Prerequisites
- Vercel account
- GitHub repository with your code
- OpenAI API key

## Step 1: Get Your MongoDB Connection String

### Create a Free MongoDB Atlas Cluster:
1. Go to [MongoDB Atlas](https://www.mongodb.com/cloud/atlas)
2. Sign up or log in
3. Create a new **FREE** cluster (M0 Sandbox - 512MB free forever)
4. Create a database user (username + password)
5. Whitelist all IPs (`0.0.0.0/0`) for Vercel access
6. Click "Connect" → "Connect your application"
7. Copy your connection string: `mongodb+srv://username:password@cluster.mongodb.net/`
8. Add database name at the end: `mongodb+srv://username:password@cluster.mongodb.net/recipetracker`

## Step 2: Environment Variables
In your Vercel dashboard, add these environment variables:

### Backend Environment Variables (Required):
- `MONGODB_URI` = `mongodb+srv://username:password@cluster.mongodb.net/recipetracker` (**Required for persistence**)
- `OPENAI_API_KEY` = `your_openai_api_key_here` (Required for AI recipe extraction)

### Frontend Environment Variables:
- No frontend environment variables needed! The app automatically uses relative paths (`/api`) in production.

## Step 3: Deploy to Vercel

### Option A: Deploy via Vercel CLI
```bash
# Install Vercel CLI
npm i -g vercel

# Login to Vercel
vercel login

# Deploy
vercel

# Set environment variables
vercel env add REACT_APP_API_URL
vercel env add OPENAI_API_KEY
vercel env add FLASK_ENV
```

### Option B: Deploy via GitHub
1. Connect your GitHub repository to Vercel
2. Vercel will automatically detect the `vercel.json` configuration
3. Add environment variables in the Vercel dashboard
4. Deploy!

## Step 4: How Database Works

### Automatic Database Selection:

The app **automatically** chooses the right database:

**With `MONGODB_URI` set (Production - Recommended):**
- ✅ Uses MongoDB Atlas for **permanent** storage
- ✅ All recipes persist forever
- ✅ Works across all Vercel instances
- ✅ Free tier (512MB) is more than enough

**Without `MONGODB_URI` (Local Development):**
- Uses SQLite (`recipes.db`) for local testing
- Perfect for development

### Why MongoDB?

- **Free Forever**: 512MB free tier
- **Zero Configuration**: No schema migrations needed
- **Global Access**: Works from anywhere
- **Reliable**: Managed by MongoDB Atlas
- **Simple Setup**: Just add the connection string

## Step 5: Features & Status

### ✅ What Works:
- Full MongoDB persistence (recipes never disappear!)
- AI-powered recipe extraction
- Instagram & Pinterest recipe import
- Search and filter recipes
- Batch import from multiple URLs
- Beautiful, responsive UI
- Automatic database switching (MongoDB in production, SQLite locally)

### ⚠️ Limitations on Vercel:
- Instagram/Pinterest scraping may have CORS issues (use the AI text extraction feature instead)
- Token usage tracking resets on cold starts (stored in `/tmp`)

### 🔄 Local Development Options:

**Option A: MongoDB Everywhere (Recommended for consistency)**
- Use MongoDB for both local and production
- Same data everywhere, work from multiple computers
- See `LOCAL_MONGODB_SETUP.md` for setup
- Add `MONGODB_URI` to your local `.env` file

**Option B: SQLite Locally (Simpler for offline work)**
- Don't set `MONGODB_URI` locally
- Uses SQLite (`recipes.db`) automatically
- Good for development without internet
- Note: Different data than production

## Step 6: Test Your Deployment

After deployment, test these:
1. Visit `https://your-app.vercel.app/`
2. Try adding a recipe manually
3. Check if it persists after refreshing
4. Test the AI recipe extraction feature

### Troubleshooting:

**"Error loading recipes"**
- Check that `MONGODB_URI` is set correctly in Vercel dashboard
- Verify MongoDB Atlas IP whitelist includes `0.0.0.0/0`
- Check Vercel function logs for connection errors

**Recipes disappear after a while**
- `MONGODB_URI` environment variable is not set
- App is falling back to SQLite (ephemeral on Vercel)

**"Cannot connect to MongoDB"**
- Verify connection string format: `mongodb+srv://user:pass@cluster.mongodb.net/recipetracker`
- Check database user credentials
- Ensure network access is configured in MongoDB Atlas
