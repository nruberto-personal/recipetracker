import React, { useState, useEffect } from 'react';
import './App.css';
import RecipeList from './components/RecipeList';
import RecipeForm from './components/RecipeForm';
import SearchBar from './components/SearchBar';
import BatchImport from './components/BatchImport';
import UsageMonitor from './components/UsageMonitor';

const API_URL = 'http://localhost:5000/api';

function App() {
  const [recipes, setRecipes] = useState([]);
  const [filteredRecipes, setFilteredRecipes] = useState([]);
  const [showAddForm, setShowAddForm] = useState(false);
  const [showBatchImport, setShowBatchImport] = useState(false);
  const [selectedRecipe, setSelectedRecipe] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchRecipes();
  }, []);

  const fetchRecipes = async (searchTerm = '', ingredientFilter = '') => {
    try {
      setLoading(true);
      let url = `${API_URL}/recipes`;
      const params = new URLSearchParams();
      
      if (searchTerm) params.append('search', searchTerm);
      if (ingredientFilter) params.append('ingredient', ingredientFilter);
      
      if (params.toString()) url += `?${params.toString()}`;
      
      const response = await fetch(url);
      const data = await response.json();
      setRecipes(data);
      setFilteredRecipes(data);
    } catch (error) {
      console.error('Error fetching recipes:', error);
    } finally {
      setLoading(false);
    }
  };

  const addRecipe = async (recipeData) => {
    try {
      const response = await fetch(`${API_URL}/recipes`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(recipeData),
      });
      
      if (response.ok) {
        await fetchRecipes();
        setShowAddForm(false);
      }
    } catch (error) {
      console.error('Error adding recipe:', error);
    }
  };

  const updateRecipe = async (id, recipeData) => {
    try {
      const response = await fetch(`${API_URL}/recipes/${id}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(recipeData),
      });
      
      if (response.ok) {
        await fetchRecipes();
        setSelectedRecipe(null);
      }
    } catch (error) {
      console.error('Error updating recipe:', error);
    }
  };

  const deleteRecipe = async (id) => {
    if (!window.confirm('Are you sure you want to delete this recipe?')) {
      return;
    }
    
    try {
      const response = await fetch(`${API_URL}/recipes/${id}`, {
        method: 'DELETE',
      });
      
      if (response.ok) {
        await fetchRecipes();
      }
    } catch (error) {
      console.error('Error deleting recipe:', error);
    }
  };

  const handleSearch = (searchTerm, ingredientFilter) => {
    fetchRecipes(searchTerm, ingredientFilter);
  };

  return (
    <div className="App">
      <header className="app-header">
        <div className="header-content">
          <h1>🍳 Recipe Tracker</h1>
          <p>Your personal recipe collection, organized and searchable</p>
        </div>
      </header>

      <main className="app-main">
        <div className="container">
          <UsageMonitor />

          <div className="actions-bar">
            <SearchBar onSearch={handleSearch} />
            <div className="action-buttons">
              <button 
                className="btn btn-primary"
                onClick={() => {
                  setShowAddForm(!showAddForm);
                  setShowBatchImport(false);
                  setSelectedRecipe(null);
                }}
              >
                {showAddForm ? '✕ Cancel' : '+ Add Recipe'}
              </button>
              <button 
                className="btn btn-secondary"
                onClick={() => {
                  setShowBatchImport(!showBatchImport);
                  setShowAddForm(false);
                  setSelectedRecipe(null);
                }}
              >
                {showBatchImport ? '✕ Cancel' : '📦 Batch Import'}
              </button>
            </div>
          </div>

          {showBatchImport && (
            <div className="form-container">
              <BatchImport
                onClose={() => setShowBatchImport(false)}
                onImportComplete={() => {
                  setShowBatchImport(false);
                  fetchRecipes();
                }}
              />
            </div>
          )}

          {showAddForm && (
            <div className="form-container">
              <RecipeForm
                onSubmit={addRecipe}
                onCancel={() => setShowAddForm(false)}
              />
            </div>
          )}

          {selectedRecipe && (
            <div className="form-container">
              <RecipeForm
                recipe={selectedRecipe}
                onSubmit={(data) => updateRecipe(selectedRecipe.id, data)}
                onCancel={() => setSelectedRecipe(null)}
              />
            </div>
          )}

          {loading ? (
            <div className="loading">Loading recipes...</div>
          ) : (
            <RecipeList
              recipes={filteredRecipes}
              onEdit={setSelectedRecipe}
              onDelete={deleteRecipe}
            />
          )}
        </div>
      </main>
    </div>
  );
}

export default App;

