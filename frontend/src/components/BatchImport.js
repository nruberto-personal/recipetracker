import React, { useState } from 'react';
import './BatchImport.css';

const MAX_BATCH_SIZE = 20;

function BatchImport({ onClose, onImportComplete }) {
  const [urls, setUrls] = useState('');
  const [importing, setImporting] = useState(false);
  const [progress, setProgress] = useState({ current: 0, total: 0, results: [] });

  const handleImport = async () => {
    // Split URLs by newlines and filter empty lines
    const urlList = urls
      .split('\n')
      .map(url => url.trim())
      .filter(url => url.length > 0);

    if (urlList.length === 0) {
      alert('Please enter at least one URL');
      return;
    }

    if (urlList.length > MAX_BATCH_SIZE) {
      alert(`Please enter no more than ${MAX_BATCH_SIZE} URLs at once`);
      return;
    }

    setImporting(true);
    setProgress({ current: 0, total: urlList.length, results: [] });

    const results = [];

    for (let i = 0; i < urlList.length; i++) {
      const url = urlList[i];
      
      try {
        // Try to extract recipe data from URL
        const extractResponse = await fetch('http://localhost:5000/api/extract', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ url }),
        });

        let recipeData = { source_url: url };
        
        if (extractResponse.ok) {
          const extracted = await extractResponse.json();
          recipeData = { ...extracted, source_url: url };
        }

        // Add the recipe
        const addResponse = await fetch('http://localhost:5000/api/recipes', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(recipeData),
        });

        if (addResponse.ok) {
          results.push({ url, status: 'success', title: recipeData.title || 'Untitled' });
        } else {
          const errorText = await addResponse.text().catch(() => 'Failed to add recipe');
          results.push({ url, status: 'error', error: errorText });
        }
      } catch (error) {
        results.push({ url, status: 'error', error: error.message });
      }

      setProgress({ current: i + 1, total: urlList.length, results: [...results] });
    }

    setImporting(false);
    
    // Auto-close after a few seconds if all successful
    const allSuccess = results.every(r => r.status === 'success');
    if (allSuccess) {
      setTimeout(() => {
        onImportComplete();
      }, 2000);
    }
  };

  return (
    <div className="batch-import">
      <div className="batch-import-header">
        <h2>📦 Batch Import Recipes</h2>
        <button onClick={onClose} className="close-btn" disabled={importing}>✕</button>
      </div>

      {!importing && progress.current === 0 ? (
        <div className="batch-import-form">
          <p className="batch-import-description">
            Paste up to {MAX_BATCH_SIZE} recipe URLs (one per line). Supports Instagram, Pinterest, and recipe websites.
          </p>
          
          <textarea
            value={urls}
            onChange={(e) => setUrls(e.target.value)}
            placeholder={`https://www.instagram.com/reel/example1/\nhttps://www.instagram.com/reel/example2/\nhttps://pin.it/example3/\n...`}
            rows="12"
            className="batch-textarea"
            disabled={importing}
          />
          
          <div className="batch-import-info">
            {urls.split('\n').filter(u => u.trim()).length} / {MAX_BATCH_SIZE} URLs
          </div>

          <div className="batch-import-actions">
            <button 
              onClick={handleImport} 
              className="btn btn-primary"
              disabled={importing || urls.trim().length === 0}
            >
              🚀 Start Import
            </button>
            <button onClick={onClose} className="btn btn-secondary">
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <div className="batch-import-progress">
          <div className="progress-header">
            <h3>Importing Recipes...</h3>
            <div className="progress-stats">
              {progress.current} / {progress.total} completed
            </div>
          </div>

          <div className="progress-bar-container">
            <div 
              className="progress-bar" 
              style={{ width: `${(progress.current / progress.total) * 100}%` }}
            />
          </div>

          <div className="progress-results">
            {progress.results.map((result, index) => (
              <div key={index} className={`result-item ${result.status}`}>
                <span className="result-icon">
                  {result.status === 'success' ? '✓' : '✗'}
                </span>
                <div className="result-details">
                  <div className="result-title">
                    {result.status === 'success' ? result.title : 'Failed'}
                  </div>
                  <div className="result-url">{result.url}</div>
                  {result.error && <div className="result-error">{result.error}</div>}
                </div>
              </div>
            ))}
          </div>

          {!importing && (
            <div className="batch-import-actions">
              <button onClick={onImportComplete} className="btn btn-primary">
                Done
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default BatchImport;


