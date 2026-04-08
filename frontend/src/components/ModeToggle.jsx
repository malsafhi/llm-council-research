// frontend/src/components/ModeToggle.jsx
import './ModeToggle.css';

export default function ModeToggle({ mode, onChange }) {
  return (
    <div className="mode-toggle">
      <button
        className={`mode-toggle-btn ${mode === 'qa' ? 'active' : ''}`}
        onClick={() => onChange('qa')}
      >
        Research Q&A
      </button>
      <button
        className={`mode-toggle-btn ${mode === 'article' ? 'active' : ''}`}
        onClick={() => onChange('article')}
      >
        Article Review
      </button>
    </div>
  );
}
