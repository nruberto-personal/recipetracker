// API utility functions
// In production (Vercel), use relative path. In development, use localhost
const API_BASE_URL = process.env.NODE_ENV === 'production' 
  ? '/api'  // Relative path for production (Vercel)
  : (process.env.REACT_APP_API_URL || 'http://localhost:5000/api');

export const api = {
  recipes: `${API_BASE_URL}/recipes`,
  extract: `${API_BASE_URL}/extract`,
  extractWithVideo: `${API_BASE_URL}/extract-with-video`,
  extractText: `${API_BASE_URL}/extract-text`,
  usage: `${API_BASE_URL}/usage`,
  checkDuplicates: `${API_BASE_URL}/recipes/check-duplicates`
};

export default api;
