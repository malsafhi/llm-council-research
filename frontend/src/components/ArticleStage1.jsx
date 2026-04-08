// frontend/src/components/ArticleStage1.jsx
import { useState } from 'react';
import './ArticleStage1.css';

function SeverityBadge({ severity }) {
  return (
    <span className={`severity-badge severity-${severity || 'medium'}`}>
      {severity || 'medium'}
    </span>
  );
}

export default function ArticleStage1({ reviews, loading, expectedCount }) {
  const [activeTab, setActiveTab] = useState(0);

  if (loading && (!reviews || reviews.length === 0)) {
    return (
      <div className="stage1">
        <div className="stage1-title">Stage 1: Subagent Reviews</div>
        <div className="stage1-loading">Running specialized reviewers in parallel...</div>
      </div>
    );
  }

  if (!reviews || reviews.length === 0) return null;

  const active = reviews[activeTab] || reviews[0];

  return (
    <div className="stage1">
      <div className="stage1-title">Stage 1: Subagent Reviews</div>
      {loading && (
        <div className="stage1-progress">
          {reviews.length} / {expectedCount || '?'} reviewers complete...
        </div>
      )}
      <div className="stage1-tabs">
        {reviews.map((review, i) => (
          <button
            key={review.agent_id}
            className={`stage1-tab ${i === activeTab ? 'active' : ''}`}
            onClick={() => setActiveTab(i)}
          >
            {review.agent_label}
            {i !== activeTab && <SeverityBadge severity={review.severity} />}
          </button>
        ))}
      </div>
      {active && (
        <div className="stage1-content">
          <div className="stage1-section">
            <h4>
              Severity: <SeverityBadge severity={active.severity} />
            </h4>
          </div>
          <div className="stage1-section">
            <h4>Findings</h4>
            <p>{active.findings}</p>
          </div>
          <div className="stage1-section">
            <h4>Suggestions</h4>
            <p>{active.suggestions}</p>
          </div>
        </div>
      )}
    </div>
  );
}
