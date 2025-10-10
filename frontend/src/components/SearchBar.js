import React, { useState } from 'react';

function SearchBar({ onSearch }) {
  const [searchTerm, setSearchTerm] = useState('');
  const [ingredientFilter, setIngredientFilter] = useState('');

  const handleSearch = () => {
    onSearch(searchTerm, ingredientFilter);
  };

  const handleClear = () => {
    setSearchTerm('');
    setIngredientFilter('');
    onSearch('', '');
  };

  return (
    <div className="search-bar">
      <div className="search-inputs">
        <input
          type="text"
          placeholder="Search recipes..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          onKeyPress={(e) => e.key === 'Enter' && handleSearch()}
          className="search-input"
        />
        <input
          type="text"
          placeholder="Filter by ingredient..."
          value={ingredientFilter}
          onChange={(e) => setIngredientFilter(e.target.value)}
          onKeyPress={(e) => e.key === 'Enter' && handleSearch()}
          className="search-input"
        />
      </div>
      <div className="search-buttons">
        <button onClick={handleSearch} className="btn btn-primary">
          🔍 Search
        </button>
        {(searchTerm || ingredientFilter) && (
          <button onClick={handleClear} className="btn btn-secondary">
            Clear
          </button>
        )}
      </div>
    </div>
  );
}

export default SearchBar;


