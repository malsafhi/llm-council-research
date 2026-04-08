// frontend/src/components/ArticleStage2.jsx
import { useState } from 'react';
// Reuses Stage2.css class names for consistency
import './Stage2.css';

export default function ArticleStage2({ stage2Results, labelToAgent }) {
  const [activeTab, setActiveTab] = useState(0);

  if (!stage2Results || stage2Results.length === 0) return null;

  const active = stage2Results[activeTab];

  return (
    <div className="stage2">
      <h3 className="stage2-title">Stage 2: Peer Ranking of Reviews</h3>
      <p className="stage2-explanation">
        Each reviewer anonymously ranked the other reviews. Bold labels are
        for readability — original evaluations used anonymous "Review A/B/C" labels.
      </p>

      <div className="stage2-tabs">
        {stage2Results.map((result, i) => (
          <button
            key={result.agent_id}
            className={`stage2-tab ${i === activeTab ? 'active' : ''}`}
            onClick={() => setActiveTab(i)}
          >
            {result.agent_label}
          </button>
        ))}
      </div>

      {active && (
        <div className="stage2-content">
          <div className="stage2-raw">
            <pre>{active.ranking}</pre>
          </div>
          {active.parsed_ranking && active.parsed_ranking.length > 0 && (
            <div className="stage2-parsed">
              <strong>Extracted Ranking:</strong>
              <ol>
                {active.parsed_ranking.map((label, i) => {
                  const agentId = labelToAgent?.[label];
                  return (
                    <li key={i}>
                      {agentId ? <strong>{agentId}</strong> : label}
                    </li>
                  );
                })}
              </ol>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
