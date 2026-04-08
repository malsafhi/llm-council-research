// frontend/src/components/ArticleOutput.jsx
import { useState, useCallback } from 'react';
import ReactMarkdown from 'react-markdown';
import './ArticleOutput.css';

const GENERATORS = [
  { id: 'research_grants', label: 'Research Grant' },
  { id: 'scientific_slides', label: 'Slides' },
  { id: 'clinical_reports', label: 'Clinical Report' },
  { id: 'market_research_reports', label: 'Market Research' },
];

export default function ArticleOutput({ conversationId, articleText, rewrittenText, modelConfigData, onGenerate }) {
  const [results, setResults] = useState({});
  const [loading, setLoading] = useState({});

  const handleGenerate = useCallback(async (generatorId) => {
    setLoading((prev) => ({ ...prev, [generatorId]: true }));
    try {
      const result = await onGenerate(conversationId, generatorId, articleText, rewrittenText, modelConfigData);
      setResults((prev) => ({ ...prev, [generatorId]: result.content }));
    } catch (err) {
      setResults((prev) => ({ ...prev, [generatorId]: `Error: ${err.message}` }));
    } finally {
      setLoading((prev) => ({ ...prev, [generatorId]: false }));
    }
  }, [conversationId, articleText, rewrittenText, modelConfigData, onGenerate]);

  const handleDownload = useCallback((generatorId, content) => {
    const blob = new Blob([content], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${generatorId}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }, []);

  if (!articleText) return null;

  return (
    <div className="article-output">
      <div className="article-output-title">Generate Output Artifacts</div>
      <div className="output-generator-buttons">
        {GENERATORS.map(({ id, label }) => (
          <button
            key={id}
            className={`output-gen-btn ${loading[id] ? 'loading' : ''}`}
            onClick={() => handleGenerate(id)}
            disabled={!!loading[id]}
          >
            {loading[id] ? `Generating ${label}...` : label}
          </button>
        ))}
      </div>

      {GENERATORS.filter(({ id }) => results[id]).map(({ id, label }) => (
        <div key={id} className="output-result">
          <div className="output-result-header">
            {label}
            <button
              className="output-download-btn"
              onClick={() => handleDownload(id, results[id])}
            >
              ↓ Download
            </button>
          </div>
          <div className="output-result-body markdown-content">
            <ReactMarkdown>{results[id]}</ReactMarkdown>
          </div>
        </div>
      ))}
    </div>
  );
}
