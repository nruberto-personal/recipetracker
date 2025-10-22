# Recipe Tracker 🍳

A beautiful, modern web application for managing your recipe collection with smart recipe extraction from Instagram, Pinterest, and cooking websites.

## 🚀 Recommended Setup: MongoDB Everywhere

**For the best experience, use MongoDB for both local development and production:**

✅ Same data everywhere - work from multiple computers  
✅ Add recipes locally → instantly available on production  
✅ Add recipes on production → instantly available locally  
✅ Free forever (MongoDB Atlas free tier)  

**Quick Setup (5 minutes):**
1. Follow `MONGODB_SETUP.md` to create your free MongoDB Atlas cluster
2. Add `MONGODB_URI` to your `.env` file (see `env.example`)
3. Run `python backend/migrate_to_mongodb.py` to migrate existing recipes
4. Start developing - same data everywhere! 🎉

See `LOCAL_MONGODB_SETUP.md` for detailed instructions.

---

## Features

- 🔍 **Smart Search**: Search recipes by name, ingredient, or any keyword
- 🥘 **Ingredient Filtering**: Find recipes containing specific ingredients
- 📱 **URL Extraction**: Automatically extract recipes from Instagram, Pinterest, and recipe websites
- 🎨 **Beautiful UI**: Modern, responsive design that works on all devices
- 📝 **Easy Management**: Add, edit, and delete recipes with ease
- 🏷️ **Tags**: Organize recipes with custom tags
- 🖼️ **Image Support**: Display recipe images automatically

## Quick Start

### Prerequisites

- Python 3.8 or higher
- Node.js 16 or higher
- npm or yarn

### Installation

1. **Clone or navigate to the project directory:**
   ```bash
   cd recipetracker
   ```

2. **Set up the Backend:**
   ```bash
   # Install Python dependencies
   pip install -r requirements.txt

   # Initialize the database and start the Flask server
   cd backend
   python app.py
   ```
   
   The backend will run on `http://localhost:5000`

3. **Set up the Frontend** (in a new terminal):
   ```bash
   cd frontend
   
   # Install dependencies
   npm install
   
   # Start the development server
   npm start
   ```
   
   The frontend will open automatically at `http://localhost:3000`

### Batch Import Your Existing Recipes

Use the **Batch Import** feature in the app to add multiple recipes at once:

1. Click the **"📦 Batch Import"** button
2. Paste up to 20 recipe URLs (one per line)
3. Click **"Start Import"** and watch as your recipes are automatically extracted and added
4. Repeat as needed until all your recipes are imported

## Usage

### Adding Recipes

**Single Recipe:**
1. Click **"+ Add Recipe"**
2. Paste a URL and click **"✨ Extract"** (or enter manually)
3. Review and save

**Batch Import (10-20 at once):**
1. Click **"📦 Batch Import"**
2. Paste up to 20 URLs (one per line)
3. Click **"Start Import"**
4. Watch progress as recipes are automatically added

### Searching Recipes

- **Search Box**: Search across recipe titles, ingredients, and instructions
- **Ingredient Filter**: Find all recipes containing a specific ingredient
- Click **"Search"** or press Enter to filter results

### Managing Recipes

- **Show More/Less**: Click to expand/collapse recipe details
- **Edit**: Modify recipe information
- **Delete**: Remove recipes you no longer need
- **View Source**: Click the source link to visit the original recipe URL

## Project Structure

```
recipetracker/
├── backend/
│   ├── app.py                 # Flask API server
│   ├── recipe_extractor.py    # Recipe extraction logic
│   └── import_recipes.py      # Import existing recipes
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/        # React components
│   │   ├── App.js            # Main app component
│   │   └── index.js          # Entry point
│   └── package.json
├── requirements.txt           # Python dependencies
└── README.md                 # This file
```

## API Endpoints

- `GET /api/recipes` - Get all recipes (supports `?search=` and `?ingredient=`)
- `POST /api/recipes` - Add a new recipe
- `GET /api/recipes/<id>` - Get a specific recipe
- `PUT /api/recipes/<id>` - Update a recipe
- `DELETE /api/recipes/<id>` - Delete a recipe
- `POST /api/extract` - Extract recipe from URL

## Technologies Used

### Backend
- **Flask**: Python web framework
- **SQLite**: Lightweight database
- **Beautiful Soup**: Web scraping
- **Requests**: HTTP library

### Frontend
- **React**: UI framework
- **CSS3**: Modern styling with gradients and animations
- **Fetch API**: HTTP requests

## Tips & Tricks

### Recipe Extraction
- **Instagram**: Due to Instagram's restrictions, extraction is limited. Use the manual entry or add ingredients yourself.
- **Pinterest**: Often redirects to the original recipe site, which usually works better.
- **Recipe Websites**: Most modern recipe sites use schema.org markup, which extracts very well.

### Ingredient Search
- Search for single ingredients (e.g., "chicken", "garlic") to find all matching recipes
- Use the ingredient filter for precise matches

### Tags
- Add multiple tags separated by commas (e.g., "quick, healthy, chicken")
- Use tags to categorize recipes by meal type, cuisine, dietary restrictions, etc.

## Troubleshooting

### Backend won't start
- Make sure all Python dependencies are installed: `pip install -r requirements.txt`
- Check that port 5000 is available
- Ensure you're in the `backend` directory

### Frontend won't start
- Make sure Node.js is installed: `node --version`
- Install dependencies: `npm install` in the `frontend` directory
- Check that port 3000 is available

### Recipe extraction not working
- Some sites have anti-scraping measures
- Instagram requires authentication for most content
- Try the manual entry option

### Database issues
- Delete `recipes.db` and restart the Flask app to recreate
- Run `import_recipes.py` again to re-import your recipes

## Future Enhancements

- 🤖 AI-powered video analysis for recipe extraction from Instagram reels
- 📊 Meal planning and shopping list generation
- 📤 Export recipes to PDF or share via link
- 🌙 Dark mode
- 📱 Progressive Web App (PWA) for offline access
- 🔐 User authentication for cloud backup

## Contributing

This is a personal project, but feel free to fork and customize for your own use!

## License

MIT License - feel free to use and modify as needed.

---

**Enjoy organizing your recipes!** 🎉

