// frontend/src/components/ArticleStage0.jsx
import './ArticleStage0.css';

export default function ArticleStage0({ papers, loading }) {
  if (loading) {
    return (
      <div className="stage0">
        <div className="stage0-title">Stage 0: Literature Search</div>
        <div className="stage0-loading">Searching Semantic Scholar and arXiv...</div>
      </div>
    );
  }

  if (!papers || papers.length === 0) return null;

  return (
    <div className="stage0">
      <div className="stage0-title">
        Stage 0: Related Literature
        <span className="stage0-badge">{papers.length} papers found</span>
      </div>
      <div className="stage0-papers">
        {papers.map((paper, i) => (
          <div key={i} className="stage0-paper">
            <div className="stage0-paper-title">
              {paper.url ? (
                <a href={paper.url} target="_blank" rel="noreferrer">
                  {paper.title}
                </a>
              ) : (
                paper.title
              )}
              <span className="stage0-badge">{paper.source}</span>
            </div>
            <div className="stage0-paper-meta">
              {paper.authors && <span>{paper.authors}</span>}
              {paper.year && <span> · {paper.year}</span>}
            </div>
            {paper.abstract && (
              <div className="stage0-paper-abstract">{paper.abstract}</div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
