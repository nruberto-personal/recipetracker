import React, { useState, useEffect } from 'react';
import './RecipeForm.css';
import { api } from '../utils/api';
import ManualTextInput from './ManualTextInput';

function RecipeForm({ recipe, onSubmit, onCancel }) {
  const [formData, setFormData] = useState({
    title: '',
    ingredients: '',
    instructions: '',
    source_url: '',
    image_url: '',
    tags: '',
    notes: ''
  });
  const [extracting, setExtracting] = useState(false);
  const [statusMessage, setStatusMessage] = useState('');
  const [lastTriedUrl, setLastTriedUrl] = useState('');
  const [showManualInput, setShowManualInput] = useState(false);
  const [showVideoAnalysis, setShowVideoAnalysis] = useState(false);
  const [videoAnalysisProgress, setVideoAnalysisProgress] = useState(null);

  useEffect(() => {
    if (recipe) {
      setFormData(recipe);
    }
  }, [recipe]);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const handleExtract = async () => {
    if (!formData.source_url) {
      alert('Please enter a URL first');
      return;
    }

    setExtracting(true);
    setStatusMessage('Auto-extracting recipe…');
    try {
      const response = await fetch(api.extract, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ url: formData.source_url }),
      });

      if (response.ok) {
        const extracted = await response.json();
        
        // Check for token limit errors
        if (extracted.error && extracted.error.includes('Token limit exceeded')) {
          alert(`🚨 Token Limit Hit!\n\n${extracted.error}\n\nPlease wait before trying again or adjust your limits.`);
          return;
        }
        
        // Check if manual input is required (Instagram case)
        if (extracted.manual_input_required) {
          // Show the manual input component instead of filling the form
          setShowManualInput(true);
          return;
        }
        
        setFormData(prev => ({
          ...prev,
          title: extracted.title || prev.title,
          ingredients: extracted.ingredients || prev.ingredients,
          instructions: extracted.instructions || prev.instructions,
          image_url: extracted.image_url || prev.image_url,
          notes: extracted.notes || prev.notes
        }));
      } else {
        const errorData = await response.json().catch(() => ({}));
        
        if (response.status === 429) {
          // Token limit exceeded
          alert(`🚨 Token Limit Exceeded!\n\n${errorData.error || 'Request blocked due to token limits'}\n\nPlease wait before trying again.`);
        } else {
          alert('Could not extract recipe. You can still add it manually!');
        }
      }
    } catch (error) {
      console.error('Error extracting recipe:', error);
      alert('Error extracting recipe. Please add details manually.');
    } finally {
      setExtracting(false);
      setStatusMessage('');
    }
  };

  const handleVideoAnalysis = async () => {
    if (!formData.source_url) {
      alert('Please enter an Instagram reel URL first');
      return;
    }

    if (!formData.source_url.includes('instagram.com/reel/')) {
      alert('Video analysis is only available for Instagram reels');
      return;
    }

    // Show confirmation modal
    setShowVideoAnalysis(true);
  };

  const confirmVideoAnalysis = async () => {
    setShowVideoAnalysis(false);
    setExtracting(true);
    setVideoAnalysisProgress({
      stage: 'downloading',
      message: 'Downloading video...',
      progress: 20
    });
    setStatusMessage('Starting video analysis...');

    try {
      const response = await fetch(api.extractWithVideo, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ url: formData.source_url }),
      });

      if (response.ok) {
        const data = await response.json();
        
        // Update progress
        setVideoAnalysisProgress({
          stage: 'analyzing',
          message: 'Analyzing video frames...',
          progress: 60
        });

        // Simulate processing time for better UX
        await new Promise(resolve => setTimeout(resolve, 1000));

        setFormData(prev => ({
          ...prev,
          title: data.title || prev.title,
          ingredients: data.ingredients || prev.ingredients,
          instructions: data.instructions || prev.instructions,
          image_url: data.image_url || prev.image_url,
          notes: data.notes || prev.notes,
          source_url: formData.source_url
        }));

        setVideoAnalysisProgress({
          stage: 'complete',
          message: 'Video analysis completed!',
          progress: 100
        });

        setStatusMessage('Video analysis completed successfully!');
      } else {
        const errorData = await response.json();
        setStatusMessage(`Video analysis failed: ${errorData.error || 'Unknown error'}`);
        setVideoAnalysisProgress({
          stage: 'error',
          message: `Error: ${errorData.error || 'Unknown error'}`,
          progress: 0
        });
      }
    } catch (error) {
      setStatusMessage(`Video analysis failed: ${error.message}`);
      setVideoAnalysisProgress({
        stage: 'error',
        message: `Error: ${error.message}`,
        progress: 0
      });
    } finally {
      setExtracting(false);
      // Clear progress after 3 seconds
      setTimeout(() => setVideoAnalysisProgress(null), 3000);
    }
  };

  const checkForDuplicateUrl = async (url) => {
    if (!url) return false;
    
    try {
      const response = await fetch(api.checkDuplicates, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ urls: [url] }),
      });

      if (response.ok) {
        const data = await response.json();
        return data.duplicates && data.duplicates.length > 0;
      }
      return false;
    } catch (error) {
      console.error('Error checking for duplicate URL:', error);
      return false;
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.title.trim()) {
      alert('Please enter a recipe title');
      return;
    }

    // Check for duplicate URL if source_url is provided
    if (formData.source_url) {
      const isDuplicate = await checkForDuplicateUrl(formData.source_url);
      if (isDuplicate) {
        const proceed = window.confirm(
          `A recipe with this URL already exists in your collection:\n\n${formData.source_url}\n\nDo you want to add it anyway?`
        );
        if (!proceed) {
          return;
        }
      }
    }

    onSubmit(formData);
  };

  // Debounced auto-extraction on Instagram URL paste
  useEffect(() => {
    const url = formData.source_url || '';
    if (!url) return;
    const isInstagram = /instagram\.com\/reel\//i.test(url);
    if (!isInstagram) return;
    if (extracting) return;
    if (lastTriedUrl === url) return;

    const timer = setTimeout(() => {
      setLastTriedUrl(url);
      handleExtract();
    }, 700); // debounce

    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [formData.source_url, extracting, lastTriedUrl]);

  // Show manual input component for Instagram/Pinterest
  if (showManualInput) {
    return (
      <ManualTextInput
        url={formData.source_url}
        onExtract={(result) => {
          setFormData(prev => ({
            ...prev,
            title: result.title || prev.title,
            ingredients: result.ingredients || prev.ingredients,
            instructions: result.instructions || prev.instructions,
            image_url: result.image_url || prev.image_url,
            notes: result.notes || prev.notes
          }));
          setShowManualInput(false);
        }}
        onCancel={() => {
          setShowManualInput(false);
        }}
      />
    );
  }

  return (
    <form onSubmit={handleSubmit} className="recipe-form">
      <h2>{recipe ? 'Edit Recipe' : 'Add New Recipe'}</h2>
      
      <div className="form-group">
        <label htmlFor="source_url">Recipe URL (Instagram, Pinterest, Website)</label>
        <div className="url-input-group">
          <input
            type="url"
            id="source_url"
            name="source_url"
            value={formData.source_url}
            onChange={handleChange}
            placeholder="https://instagram.com/reel/..."
            className="form-input"
          />
          <button
            type="button"
            onClick={handleExtract}
            disabled={extracting || !formData.source_url}
            className="btn btn-secondary extract-btn"
          >
            {extracting ? '⏳ Extracting...' : '✨ Extract'}
          </button>
          {formData.source_url && formData.source_url.includes('instagram.com/reel/') && (
            <button
              type="button"
              onClick={handleVideoAnalysis}
              disabled={extracting}
              className="btn btn-primary video-analysis-btn"
            >
              🎬 Video Analysis
            </button>
          )}
        </div>
        {statusMessage && (
          <small>{statusMessage}</small>
        )}
        {videoAnalysisProgress && (
          <div className="video-progress">
            <div className="progress-bar">
              <div 
                className="progress-fill" 
                style={{ width: `${videoAnalysisProgress.progress}%` }}
              ></div>
            </div>
            <small>{videoAnalysisProgress.message}</small>
          </div>
        )}
        <small>Paste a link and click Extract to auto-fill recipe details. Use Video Analysis for Instagram reels with missing info.</small>
      </div>

      <div className="form-group">
        <label htmlFor="title">Recipe Title *</label>
        <input
          type="text"
          id="title"
          name="title"
          value={formData.title}
          onChange={handleChange}
          placeholder="e.g., Chicken Caesar Salad"
          required
          className="form-input"
        />
      </div>

      <div className="form-group">
        <label htmlFor="ingredients">Ingredients</label>
        <textarea
          id="ingredients"
          name="ingredients"
          value={formData.ingredients}
          onChange={handleChange}
          placeholder="Enter ingredients, one per line..."
          rows="8"
          className="form-textarea"
        />
        <small>Enter each ingredient on a new line</small>
      </div>

      <div className="form-group">
        <label htmlFor="instructions">Instructions</label>
        <textarea
          id="instructions"
          name="instructions"
          value={formData.instructions}
          onChange={handleChange}
          placeholder="Enter cooking instructions..."
          rows="8"
          className="form-textarea"
        />
      </div>

      <div className="form-group">
        <label htmlFor="image_url">Image URL</label>
        <input
          type="url"
          id="image_url"
          name="image_url"
          value={formData.image_url}
          onChange={handleChange}
          placeholder="https://..."
          className="form-input"
        />
      </div>

      <div className="form-group">
        <label htmlFor="tags">Tags</label>
        <input
          type="text"
          id="tags"
          name="tags"
          value={formData.tags}
          onChange={handleChange}
          placeholder="e.g., quick, healthy, chicken"
          className="form-input"
        />
        <small>Separate tags with commas</small>
      </div>

      <div className="form-group">
        <label htmlFor="notes">Notes</label>
        <textarea
          id="notes"
          name="notes"
          value={formData.notes}
          onChange={handleChange}
          placeholder="Any additional notes..."
          rows="3"
          className="form-textarea"
        />
      </div>

      <div className="form-actions">
        <button type="submit" className="btn btn-primary">
          {recipe ? 'Update Recipe' : 'Add Recipe'}
        </button>
        <button type="button" onClick={onCancel} className="btn btn-secondary">
          Cancel
        </button>
      </div>

      {/* Video Analysis Confirmation Modal */}
      {showVideoAnalysis && (
        <div className="modal-overlay">
          <div className="modal">
            <h3>🎬 Video Analysis</h3>
            <p>
              This will download and analyze the Instagram reel video to extract recipe information.
            </p>
            <div className="warning-box">
              <strong>⚠️ Important:</strong>
              <ul>
                <li>Video analysis uses more tokens and may take longer</li>
                <li>Rate limits are set up to protect your wallet</li>
                <li>This will download the video temporarily for analysis</li>
              </ul>
            </div>
            <div className="modal-actions">
              <button 
                onClick={confirmVideoAnalysis}
                className="btn btn-primary"
                disabled={extracting}
              >
                {extracting ? '⏳ Processing...' : 'Proceed with Video Analysis'}
              </button>
              <button 
                onClick={() => setShowVideoAnalysis(false)}
                className="btn btn-secondary"
                disabled={extracting}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </form>
  );
}

export default RecipeForm;


