import React, { useState } from 'react';
import './RecipeList.css';
import RecipeCard from './RecipeCard';

function RecipeList({ recipes, onEdit, onDelete }) {
  if (recipes.length === 0) {
    return (
      <div className="no-recipes">
        <div className="no-recipes-content">
          <span className="no-recipes-icon">🍽️</span>
          <h3>No recipes found</h3>
          <p>Start by adding your first recipe or try a different search.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="recipe-list">
      <div className="recipe-count">
        Found {recipes.length} recipe{recipes.length !== 1 ? 's' : ''}
      </div>
      <div className="recipe-grid">
        {recipes.map(recipe => (
          <RecipeCard
            key={recipe.id}
            recipe={recipe}
            onEdit={onEdit}
            onDelete={onDelete}
          />
        ))}
      </div>
    </div>
  );
}

export default RecipeList;


