import React, { useState } from 'react';
import './ManualTextInput.css';
import { api } from '../utils/api';

function ManualTextInput({ url, onExtract, onCancel }) {
  const [caption, setCaption] = useState('');
  const [comments, setComments] = useState('');
  const [extracting, setExtracting] = useState(false);

  const handleExtract = async () => {
    if (!caption.trim()) {
      alert('Please enter at least the caption text');
      return;
    }

    setExtracting(true);
    
    // Combine caption and comments
    const fullText = `${caption}\n\nComments:\n${comments}`.trim();
    
    try {
      // Call the AI extraction endpoint
      const response = await fetch(api.extractText, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ 
          text: fullText,
          source_type: 'instagram',
          source_url: url
        }),
      });

      if (response.ok) {
        const result = await response.json();
        onExtract(result);
      } else {
        alert('Error extracting recipe. Please try again.');
      }
    } catch (error) {
      console.error('Error:', error);
      alert('Error extracting recipe. Please try again.');
    } finally {
      setExtracting(false);
    }
  };

  return (
    <div className="manual-text-input">
      <div className="manual-input-header">
        <h3>📱 Instagram Recipe Extraction</h3>
        <p>Copy and paste the Instagram caption and comments below for AI extraction.</p>
      </div>

      <div className="input-sections">
        <div className="input-section">
          <label htmlFor="caption">Instagram Caption:</label>
          <textarea
            id="caption"
            value={caption}
            onChange={(e) => setCaption(e.target.value)}
            placeholder="Paste the Instagram caption here..."
            rows="6"
            className="text-input"
          />
        </div>

        <div className="input-section">
          <label htmlFor="comments">Pinned Comments (Optional):</label>
          <textarea
            id="comments"
            value={comments}
            onChange={(e) => setComments(e.target.value)}
            placeholder="Paste any pinned comments from the author here..."
            rows="4"
            className="text-input"
          />
          <small>Look for pinned comments by the post author containing recipe details</small>
        </div>
      </div>

      <div className="manual-input-actions">
        <button 
          onClick={handleExtract} 
          className="btn btn-primary"
          disabled={extracting || !caption.trim()}
        >
          {extracting ? '🤖 AI Extracting...' : '✨ Extract Recipe with AI'}
        </button>
        <button onClick={onCancel} className="btn btn-secondary">
          Cancel
        </button>
      </div>

      <div className="help-text">
        <h4>💡 How the AI Works:</h4>
        <ul>
          <li><strong>Caption First:</strong> AI extracts exact recipe from caption</li>
          <li><strong>Comments Second:</strong> If caption incomplete, checks pinned comments</li>
          <li><strong>Video Analysis:</strong> Uses video + public knowledge for missing info</li>
          <li><strong>Edge Cases:</strong> Automatically interprets missing quantities/ingredients</li>
          <li><strong>Exact Text:</strong> Preserves original text without modifications</li>
        </ul>
      </div>
    </div>
  );
}

export default ManualTextInput;
