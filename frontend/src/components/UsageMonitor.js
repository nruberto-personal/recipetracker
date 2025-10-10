import React, { useState, useEffect } from 'react';
import './UsageMonitor.css';

function UsageMonitor() {
  const [usage, setUsage] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showDetails, setShowDetails] = useState(false);

  useEffect(() => {
    fetchUsage();
  }, []);

  const fetchUsage = async () => {
    try {
      const response = await fetch('http://localhost:5000/api/usage');
      if (response.ok) {
        const data = await response.json();
        setUsage(data);
      }
    } catch (error) {
      console.error('Error fetching usage:', error);
    } finally {
      setLoading(false);
    }
  };

  const resetUsage = async () => {
    if (!window.confirm('Are you sure you want to reset usage data? This will clear all tracking.')) {
      return;
    }
    
    try {
      const response = await fetch('http://localhost:5000/api/usage/reset', {
        method: 'POST',
      });
      
      if (response.ok) {
        await fetchUsage();
        alert('Usage data reset successfully!');
      }
    } catch (error) {
      console.error('Error resetting usage:', error);
      alert('Error resetting usage data');
    }
  };

  if (loading) {
    return <div className="usage-monitor loading">Loading usage data...</div>;
  }

  if (!usage) {
    return <div className="usage-monitor error">Error loading usage data</div>;
  }

  const dailyUsage = usage.daily;
  const hourlyUsage = usage.hourly;
  const dailyPercent = (dailyUsage.tokens_used / dailyUsage.tokens_limit) * 100;
  const hourlyPercent = (hourlyUsage.tokens_used / hourlyUsage.tokens_limit) * 100;

  return (
    <div className="usage-monitor">
      <div className="usage-header">
        <h3>💰 Token Usage Monitor</h3>
        <button 
          onClick={() => setShowDetails(!showDetails)}
          className="toggle-details"
        >
          {showDetails ? 'Hide Details' : 'Show Details'}
        </button>
      </div>

      <div className="usage-overview">
        <div className="usage-card">
          <div className="usage-title">Today's Usage</div>
          <div className="usage-stats">
            <div className="stat">
              <span className="stat-value">{dailyUsage.tokens_used.toLocaleString()}</span>
              <span className="stat-label">tokens</span>
            </div>
            <div className="stat">
              <span className="stat-value">${dailyUsage.cost.toFixed(2)}</span>
              <span className="stat-label">cost</span>
            </div>
            <div className="stat">
              <span className="stat-value">{dailyUsage.requests}</span>
              <span className="stat-label">requests</span>
            </div>
          </div>
          <div className="progress-bar">
            <div 
              className="progress-fill" 
              style={{ width: `${Math.min(dailyPercent, 100)}%` }}
            />
          </div>
          <div className="progress-text">
            {dailyPercent.toFixed(1)}% used ({dailyUsage.tokens_remaining.toLocaleString()} remaining)
          </div>
        </div>

        <div className="usage-card">
          <div className="usage-title">This Hour</div>
          <div className="usage-stats">
            <div className="stat">
              <span className="stat-value">{hourlyUsage.tokens_used.toLocaleString()}</span>
              <span className="stat-label">tokens</span>
            </div>
            <div className="stat">
              <span className="stat-value">${hourlyUsage.cost.toFixed(2)}</span>
              <span className="stat-label">cost</span>
            </div>
            <div className="stat">
              <span className="stat-value">{hourlyUsage.requests}</span>
              <span className="stat-label">requests</span>
            </div>
          </div>
          <div className="progress-bar">
            <div 
              className="progress-fill hourly" 
              style={{ width: `${Math.min(hourlyPercent, 100)}%` }}
            />
          </div>
          <div className="progress-text">
            {hourlyPercent.toFixed(1)}% used ({hourlyUsage.tokens_remaining.toLocaleString()} remaining)
          </div>
        </div>
      </div>

      {showDetails && (
        <div className="usage-details">
          <h4>Limits & Settings</h4>
          <div className="limits-grid">
            <div className="limit-item">
              <span className="limit-label">Daily Limit:</span>
              <span className="limit-value">{usage.limits.daily_limit.toLocaleString()} tokens (~${(usage.limits.daily_limit * usage.limits.cost_per_1k_tokens / 1000).toFixed(2)})</span>
            </div>
            <div className="limit-item">
              <span className="limit-label">Hourly Limit:</span>
              <span className="limit-value">{usage.limits.hourly_limit.toLocaleString()} tokens (~${(usage.limits.hourly_limit * usage.limits.cost_per_1k_tokens / 1000).toFixed(2)})</span>
            </div>
            <div className="limit-item">
              <span className="limit-label">Per Request:</span>
              <span className="limit-value">{usage.limits.request_limit.toLocaleString()} tokens (~${(usage.limits.request_limit * usage.limits.cost_per_1k_tokens / 1000).toFixed(2)})</span>
            </div>
            <div className="limit-item">
              <span className="limit-label">Total Cost:</span>
              <span className="limit-value">${usage.total_cost.toFixed(2)}</span>
            </div>
          </div>
          
          <div className="usage-actions">
            <button onClick={fetchUsage} className="btn btn-secondary">
              🔄 Refresh
            </button>
            <button onClick={resetUsage} className="btn btn-danger">
              🗑️ Reset Usage
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export default UsageMonitor;
