import React, { useState } from 'react';
import './RecipeCard.css';

function RecipeCard({ recipe, onEdit, onDelete }) {
  const [expanded, setExpanded] = useState(false);

  const ingredientsList = recipe.ingredients 
    ? recipe.ingredients.split('\n').filter(i => i.trim())
    : [];
  
  const instructionsList = recipe.instructions
    ? recipe.instructions.split('\n').filter(i => i.trim())
    : [];

  const displayIngredients = expanded ? ingredientsList : ingredientsList.slice(0, 5);
  const hasMoreIngredients = ingredientsList.length > 5;

  return (
    <div className="recipe-card">
      {recipe.image_url && (
        <div className="recipe-image">
          <img src={recipe.image_url} alt={recipe.title} />
        </div>
      )}
      
      <div className="recipe-content">
        <h3 className="recipe-title">{recipe.title}</h3>
        
        {recipe.tags && (
          <div className="recipe-tags">
            {recipe.tags.split(',').map((tag, index) => (
              <span key={index} className="tag">
                {tag.trim()}
              </span>
            ))}
          </div>
        )}

        {ingredientsList.length > 0 && (
          <div className="recipe-section">
            <h4>Ingredients:</h4>
            <ul className="ingredients-list">
              {displayIngredients.map((ingredient, index) => (
                <li key={index}>{ingredient}</li>
              ))}
            </ul>
            {hasMoreIngredients && !expanded && (
              <button 
                onClick={() => setExpanded(true)}
                className="expand-btn"
              >
                + {ingredientsList.length - 5} more
              </button>
            )}
            {expanded && hasMoreIngredients && (
              <button 
                onClick={() => setExpanded(false)}
                className="expand-btn"
              >
                Show less
              </button>
            )}
          </div>
        )}

        {expanded && instructionsList.length > 0 && (
          <div className="recipe-section">
            <h4>Instructions:</h4>
            <div className="instructions">
              {instructionsList.map((instruction, index) => (
                <p key={index}>{instruction}</p>
              ))}
            </div>
          </div>
        )}

        {expanded && recipe.notes && (
          <div className="recipe-section">
            <h4>Notes:</h4>
            <p className="notes">{recipe.notes}</p>
          </div>
        )}

        {recipe.source_url && (
          <div className="recipe-source">
            <a 
              href={recipe.source_url} 
              target="_blank" 
              rel="noopener noreferrer"
              className="source-link"
            >
              🔗 View Source
            </a>
          </div>
        )}
      </div>

      <div className="recipe-actions">
        <button onClick={() => setExpanded(!expanded)} className="btn btn-secondary">
          {expanded ? '▲ Show Less' : '▼ Show More'}
        </button>
        <button onClick={() => onEdit(recipe)} className="btn btn-secondary">
          ✏️ Edit
        </button>
        <button onClick={() => onDelete(recipe.id)} className="btn btn-danger">
          🗑️ Delete
        </button>
      </div>
    </div>
  );
}

export default RecipeCard;


