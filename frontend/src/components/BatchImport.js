import React, { useState } from 'react';
import './BatchImport.css';
import { api } from '../utils/api';

  const MAX_BATCH_SIZE = 1000; // Doubled limit to handle doubling issue

function BatchImport({ onClose, onImportComplete }) {
  const [urls, setUrls] = useState('');
  const [importing, setImporting] = useState(false);
  const [progress, setProgress] = useState({ current: 0, total: 0, results: [] });
  const [extractedLinks, setExtractedLinks] = useState([]);

  const extractLinksFromText = (text) => {
    console.log('🔍 Starting link extraction from text...');
    console.log(`📝 Text length: ${text.length} characters`);
    
    // Proper regex patterns for valid URLs only - ordered from most specific to least specific
    const patterns = [
      /https?:\/\/www\.instagram\.com\/reel\/[A-Za-z0-9_-]+\/?[^\s]*/g,
      /https?:\/\/www\.instagram\.com\/p\/[A-Za-z0-9_-]+\/?[^\s]*/g,
      /https?:\/\/pin\.it\/[A-Za-z0-9_-]+/g,
      // General URLs - exclude Instagram to avoid duplicates
      /https?:\/\/(?!www\.instagram\.com)[a-zA-Z0-9][a-zA-Z0-9-]*[a-zA-Z0-9]*\.[a-zA-Z]{2,}(?:\/[^\s]*)?/g
    ];
    
    const allLinks = new Set();
    
    patterns.forEach((pattern, index) => {
      const matches = text.match(pattern);
      if (matches) {
        console.log(`📋 Pattern ${index + 1} found ${matches.length} matches`);
        matches.forEach(link => {
          // Clean up the link
          const cleanLink = link.replace(/[.,;!?]+$/, '').trim();
          
          // Proper URL validation - must be a valid URL structure
          if (cleanLink.length > 15 && 
              cleanLink.startsWith('http') && 
              cleanLink.includes('.') &&
              !cleanLink.includes(' ') &&
              !cleanLink.includes('\n') &&
              !cleanLink.includes('\t') &&
              // Ensure it's actually a URL by checking for proper structure
              /^https?:\/\/[a-zA-Z0-9][a-zA-Z0-9-]*[a-zA-Z0-9]*\.[a-zA-Z]{2,}/.test(cleanLink)) {
            
            
            allLinks.add(cleanLink);
            console.log(`✅ Valid URL found: ${cleanLink}`);
          } else {
            console.log(`❌ Invalid URL rejected: ${cleanLink}`);
          }
        });
      }
    });
    
    const extractedLinks = Array.from(allLinks);
    console.log(`🎯 Final result: ${extractedLinks.length} valid URLs extracted`);
    return extractedLinks;
  };

  const handleExtractLinks = async () => {
    const links = extractLinksFromText(urls);
    setExtractedLinks(links);
    
    // Automatically start import after extracting links
    if (links.length > 0) {
      // Small delay to show the extraction briefly
      setTimeout(() => {
        handleImport();
      }, 500);
    }
  };

  const isValidUrl = (string) => {
    // Robust URL validation
    try {
      // Must start with http:// or https://
      if (!string.startsWith('http://') && !string.startsWith('https://')) {
        return false;
      }
      
      // Try to parse as URL
      const url = new URL(string);
      
      // Must have a valid hostname with at least one dot (e.g., instagram.com)
      if (!url.hostname || !url.hostname.includes('.')) {
        return false;
      }
      
      // Must have a valid TLD (at least 2 characters)
      const tldMatch = url.hostname.match(/\.([a-zA-Z]{2,})$/);
      if (!tldMatch) {
        return false;
      }
      
      // Additional checks for common recipe sources
      const validDomains = ['instagram.com', 'pinterest.com', 'pin.it'];
      const isKnownDomain = validDomains.some(domain => url.hostname.includes(domain));
      
      // If it's a known domain, it's definitely valid
      if (isKnownDomain) {
        return true;
      }
      
      // For other domains, just ensure it's a proper URL structure
      return true;
    } catch (e) {
      return false;
    }
  };

  const checkForDuplicates = async (urlList) => {
    try {
      const response = await fetch(api.checkDuplicates, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ urls: urlList }),
      });

      if (response.ok) {
        const data = await response.json();
        return data.duplicates || [];
      }
      return [];
    } catch (error) {
      console.error('Error checking for duplicates:', error);
      return [];
    }
  };

  const handleImport = async () => {
    console.log('🚀 Starting batch import process...');
    
    let urlList;
    
    if (extractedLinks.length > 0) {
      // Use extracted links
      urlList = extractedLinks;
      console.log(`📋 Using ${extractedLinks.length} extracted links`);
    } else {
      // Split URLs by newlines and filter empty lines
      urlList = urls
        .split('\n')
        .map(url => url.trim())
        .filter(url => url.length > 0);
      console.log(`📋 Using ${urlList.length} manually entered URLs`);
    }

    // Filter out non-URLs
    const originalCount = urlList.length;
    urlList = urlList.filter(url => {
      const valid = isValidUrl(url);
      if (!valid) {
        console.log(`⚠️ Skipping invalid URL: ${url}`);
      }
      return valid;
    });
    
    const filteredCount = originalCount - urlList.length;
    if (filteredCount > 0) {
      console.log(`🧹 Filtered out ${filteredCount} invalid URLs`);
    }

    if (urlList.length === 0) {
      console.log('❌ No valid URLs to process');
      alert('No valid URLs found. Please enter at least one valid URL (starting with http:// or https://)');
      return;
    }

    if (urlList.length > MAX_BATCH_SIZE) {
      console.log(`❌ Too many URLs: ${urlList.length} > ${MAX_BATCH_SIZE}`);
      alert(`Please enter no more than ${MAX_BATCH_SIZE} URLs at once`);
      return;
    }

    console.log(`✅ Processing ${urlList.length} URLs`);

    // Check for duplicates
    setImporting(true);
    setProgress({ current: 0, total: urlList.length, results: [] });
    
    console.log('🔍 Checking for duplicate URLs...');
    const duplicateUrls = await checkForDuplicates(urlList);
    
    if (duplicateUrls.length > 0) {
      console.log(`⚠️ Found ${duplicateUrls.length} duplicate URLs`);
      const proceed = window.confirm(
        `Found ${duplicateUrls.length} duplicate URLs that already exist in your collection:\n\n` +
        duplicateUrls.slice(0, 5).join('\n') +
        (duplicateUrls.length > 5 ? `\n... and ${duplicateUrls.length - 5} more` : '') +
        '\n\nDo you want to skip duplicates and continue with the import?'
      );
      
      if (!proceed) {
        console.log('❌ User cancelled due to duplicates');
        setImporting(false);
        return;
      }
      
      // Filter out duplicates
      urlList = urlList.filter(url => !duplicateUrls.includes(url));
      console.log(`✅ Filtered out ${duplicateUrls.length} duplicates. Processing ${urlList.length} unique URLs.`);
      
      // Update progress with filtered list
      setProgress({ current: 0, total: urlList.length, results: [] });
    } else {
      console.log('✅ No duplicates found');
    }

    const results = [];
    const CONCURRENT_REQUESTS = 4; // Process 4 URLs in parallel

    // Helper function to process a single URL
    const processSingleUrl = async (url, index) => {
      console.log(`\n🔄 Processing URL ${index + 1}/${urlList.length}: ${url}`);
      
      try {
        // Check if this is an Instagram reel that might need video extraction
        const isInstagramReel = url.includes('instagram.com/reel/');
        console.log(`📱 Instagram reel detected: ${isInstagramReel}`);
        
        let recipeData = { source_url: url };
        
        if (isInstagramReel) {
          console.log('🎬 Processing Instagram reel...');
          // For Instagram reels, try basic extraction first
          const extractResponse = await fetch(api.extract, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url }),
          });

          if (extractResponse.ok) {
            const extracted = await extractResponse.json();
            console.log(`📊 Extraction response received for ${url}`);
            console.log(`📝 Title: ${extracted.title || 'No title'}`);
            console.log(`🥘 Ingredients length: ${extracted.ingredients ? extracted.ingredients.length : 0}`);
            console.log(`📋 Instructions length: ${extracted.instructions ? extracted.instructions.length : 0}`);
            
            // Check if we got valid recipe data
            const hasValidIngredients = extracted.ingredients && 
                                      typeof extracted.ingredients === 'string' && 
                                      extracted.ingredients.trim() !== '';
            const hasValidInstructions = extracted.instructions && 
                                       typeof extracted.instructions === 'string' && 
                                       extracted.instructions.trim() !== '';
            
            console.log(`✅ Valid ingredients: ${hasValidIngredients}`);
            console.log(`✅ Valid instructions: ${hasValidInstructions}`);
            
            if (hasValidIngredients && hasValidInstructions) {
              // We have complete recipe data, proceed with adding
              console.log('✅ Complete recipe data found, proceeding to add...');
              recipeData = { ...extracted, source_url: url };
            } else {
              // Incomplete data - needs video extraction (BLOCKED in batch mode)
              console.log('🎥 Incomplete data detected - BLOCKING video extraction in batch mode');
              return { 
                url, 
                status: 'video_required', 
                title: 'Instagram Recipe',
                message: 'Recipe requires video extraction - please input this link individually as computational power is heavier'
              };
            }
          } else {
            // If basic extraction fails, it needs video analysis (BLOCKED in batch mode)
            console.log('❌ Basic extraction failed - BLOCKING video extraction in batch mode');
            return { 
              url, 
              status: 'video_required', 
              title: 'Instagram Recipe',
              message: 'Recipe requires video extraction - please input this link individually as computational power is heavier'
            };
          }
        } else {
          console.log('🌐 Processing non-Instagram URL...');
          // For non-Instagram URLs, try regular extraction
          const extractResponse = await fetch(api.extract, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url }),
          });

          if (extractResponse.ok) {
            const extracted = await extractResponse.json();
            console.log(`📊 Extraction response received for ${url}`);
            console.log(`📝 Title: ${extracted.title || 'No title'}`);
            console.log(`🥘 Ingredients length: ${extracted.ingredients ? extracted.ingredients.length : 0}`);
            console.log(`📋 Instructions length: ${extracted.instructions ? extracted.instructions.length : 0}`);
            
            // Only proceed if we have valid recipe data
            const hasValidIngredients = extracted.ingredients && 
                                      typeof extracted.ingredients === 'string' && 
                                      extracted.ingredients.trim() !== '';
            const hasValidInstructions = extracted.instructions && 
                                       typeof extracted.instructions === 'string' && 
                                       extracted.instructions.trim() !== '';
            
            console.log(`✅ Valid ingredients: ${hasValidIngredients}`);
            console.log(`✅ Valid instructions: ${hasValidInstructions}`);
            
            if (hasValidIngredients && hasValidInstructions) {
              console.log('✅ Complete recipe data found, proceeding to add...');
              recipeData = { ...extracted, source_url: url };
            } else {
              // Skip incomplete recipes
              console.log('❌ Incomplete recipe data - skipping');
              return { 
                url, 
                status: 'error', 
                title: 'Incomplete Recipe',
                message: 'Could not extract complete recipe data from this URL'
              };
            }
          } else {
            // Skip failed extractions
            console.log('❌ Extraction failed - skipping');
            return { 
              url, 
              status: 'error', 
              title: 'Extraction Failed',
              message: 'Could not extract recipe from this URL'
            };
          }
        }

        // Add the recipe
        console.log('💾 Adding recipe to database...');
        const addResponse = await fetch(api.recipes, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(recipeData),
        });

        if (addResponse.ok) {
          const addedRecipe = await addResponse.json();
          console.log(`✅ Recipe added successfully: ${addedRecipe.title || 'Untitled'}`);
          return { url, status: 'success', title: recipeData.title || 'Untitled' };
        } else {
          const errorText = await addResponse.text().catch(() => 'Failed to add recipe');
          console.log(`❌ Failed to add recipe: ${errorText}`);
          return { url, status: 'error', error: errorText };
        }
      } catch (error) {
        console.log(`❌ Error processing URL: ${error.message}`);
        return { url, status: 'error', error: error.message };
      }
    };

    // Process URLs in batches of CONCURRENT_REQUESTS
    for (let i = 0; i < urlList.length; i += CONCURRENT_REQUESTS) {
      const batch = urlList.slice(i, i + CONCURRENT_REQUESTS);
      console.log(`\n📦 Processing batch ${Math.floor(i / CONCURRENT_REQUESTS) + 1} (${batch.length} URLs in parallel)...`);
      
      // Process all URLs in this batch concurrently
      const batchPromises = batch.map((url, batchIndex) => 
        processSingleUrl(url, i + batchIndex)
      );
      
      const batchResults = await Promise.all(batchPromises);
      results.push(...batchResults);
      
      // Update progress after each batch completes
      console.log(`📊 Progress: ${results.length}/${urlList.length} completed`);
      setProgress({ current: results.length, total: urlList.length, results: [...results] });
    }

    setImporting(false);
    
    // Log final summary
    const successCount = results.filter(r => r.status === 'success').length;
    const videoRequiredCount = results.filter(r => r.status === 'video_required').length;
    const errorCount = results.filter(r => r.status === 'error').length;
    
    console.log('\n🎉 Batch import completed!');
    console.log(`📊 Final Summary:`);
    console.log(`   ✅ Successfully added: ${successCount}`);
    console.log(`   🎥 Video extraction required: ${videoRequiredCount}`);
    console.log(`   ❌ Errors: ${errorCount}`);
    console.log(`   📋 Total processed: ${results.length}`);
    
    if (videoRequiredCount > 0) {
      console.log(`\n📝 Recipes requiring video extraction:`);
      results.filter(r => r.status === 'video_required').forEach((result, index) => {
        console.log(`   ${index + 1}. ${result.url}`);
      });
    }
    
    // Auto-close after a few seconds if all successful
    const allSuccess = results.every(r => r.status === 'success' || r.status === 'video_required');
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
            Paste recipe URLs (one per line) or paste messy text with embedded links. 
            The system will automatically extract Instagram reels, Pinterest pins, and other recipe URLs.
            <br />
            <strong>Note:</strong> Instagram reels requiring video extraction will need manual approval to protect your credits.
          </p>
          
          <textarea
            value={urls}
            onChange={(e) => setUrls(e.target.value)}
            placeholder={`Paste your messy text here with Instagram links, Pinterest pins, and other recipe URLs...\n\nExample:\nrecipes for us <3\n\nBean salad:\nBean medley\nOil\nVinegar\n\nhttps://www.instagram.com/reel/DMAvGEwtoPL/?igsh=MWs3bTdzNWhuNDJ2bQ==\n\nStir fry\nhttps://www.instagram.com/reel/DKMzxPZxj14/?igsh=c2lwc2h2bDNhNmtq`}
            rows="15"
            className="batch-textarea"
            disabled={importing}
          />
          
          <div className="batch-import-info">
            {extractedLinks.length > 0 ? 
              `${extractedLinks.length} links will be imported` : 
              `${urls.split('\n').filter(u => u.trim()).length} lines of text`
            } / {MAX_BATCH_SIZE} max URLs
          </div>

          <div className="batch-import-actions">
            <button 
              onClick={handleExtractLinks} 
              className="btn btn-primary"
              disabled={importing || urls.trim().length === 0}
            >
              🔍 Extract & Import Links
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
                  {result.status === 'success' ? '✓' : 
                   result.status === 'video_required' ? '🎥' : '✗'}
                </span>
                <div className="result-details">
                  <div className="result-title">
                    {result.status === 'success' ? result.title : 
                     result.status === 'video_required' ? result.title : 'Failed'}
                  </div>
                  <div className="result-url">{result.url}</div>
                  {result.message && <div className="result-message">{result.message}</div>}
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


