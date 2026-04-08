// frontend/src/components/ArticleStage3b.jsx
import ReactMarkdown from 'react-markdown';
import './ArticleStage3b.css';

export default function ArticleStage3b({ report, loading }) {
  if (loading && !report) {
    return (
      <div className="stage3b">
        <div className="stage3b-title">Stage 3b: Review Report</div>
        <div className="stage3b-loading">Chairman is generating review report...</div>
      </div>
    );
  }
  if (!report) return null;

  return (
    <div className="stage3b">
      <div className="stage3b-header">
        <div className="stage3b-title">Stage 3b: Review Report</div>
      </div>
      <div className="stage3b-content markdown-content">
        <ReactMarkdown>{report}</ReactMarkdown>
      </div>
    </div>
  );
}
