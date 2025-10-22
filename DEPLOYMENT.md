# 🚀 Vercel Deployment Guide

## Prerequisites
- Vercel account
- GitHub repository with your code
- OpenAI API key

## Step 1: Environment Variables
In your Vercel dashboard, add these environment variables:

### Frontend Environment Variables:
- `REACT_APP_API_URL` = `https://your-app-name.vercel.app/api`

### Backend Environment Variables:
- `OPENAI_API_KEY` = `your_openai_api_key_here`
- `FLASK_ENV` = `production`

## Step 2: Deploy to Vercel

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

## Step 3: Database Considerations

⚠️ **Important**: The current setup uses SQLite which won't persist on Vercel. For production, consider:

1. **Vercel Postgres** (Recommended)
2. **MongoDB Atlas**
3. **PlanetScale**
4. **Supabase**

## Step 4: Backend Modifications Needed

The backend needs these changes for Vercel:

1. **Database**: Replace SQLite with a cloud database
2. **File Storage**: Move session files to cloud storage
3. **Environment Variables**: Use Vercel's env vars

## Current Status
✅ Frontend ready for Vercel
✅ API URLs configured for environment
✅ Vercel configuration file created
⚠️ Backend needs database migration
⚠️ Session files need cloud storage

## Quick Test
After deployment, test these endpoints:
- `https://your-app.vercel.app/` (Frontend)
- `https://your-app.vercel.app/api/recipes` (Backend API)
