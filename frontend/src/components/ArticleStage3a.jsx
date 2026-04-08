// frontend/src/components/ArticleStage3a.jsx
import { useState, useRef, useCallback } from 'react';
import ReactMarkdown from 'react-markdown';
import { diff_match_patch } from 'diff-match-patch';
import './ArticleStage3a.css';

function buildDiffHtml(original, revised) {
  const dmp = new diff_match_patch();
  const diffs = dmp.diff_main(original, revised);
  dmp.diff_cleanupSemantic(diffs);

  return diffs.map(([op, text], i) => {
    if (op === 1) return <span key={i} className="diff-added">{text}</span>;
    if (op === -1) return <span key={i} className="diff-removed">{text}</span>;
    return <span key={i}>{text}</span>;
  });
}

export default function ArticleStage3a({ rewrittenArticle, originalArticle, loading, onSendBackToCouncil }) {
  const [viewMode, setViewMode] = useState('preview'); // 'preview' | 'edit' | 'diff'
  const [editedText, setEditedText] = useState('');
  const editorRef = useRef(null);

  // Initialise editedText once rewrittenArticle arrives
  const prevRewritten = useRef('');
  if (rewrittenArticle && rewrittenArticle !== prevRewritten.current) {
    prevRewritten.current = rewrittenArticle;
    setEditedText(rewrittenArticle);
  }

  const handleBold = useCallback(() => {
    document.execCommand('bold');
    editorRef.current?.focus();
  }, []);

  const handleItalic = useCallback(() => {
    document.execCommand('italic');
    editorRef.current?.focus();
  }, []);

  const handleDownload = useCallback((format) => {
    const text = editedText || rewrittenArticle || '';
    const blob = new Blob([text], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `revised-article.${format}`;
    a.click();
    URL.revokeObjectURL(url);
  }, [editedText, rewrittenArticle]);

  const handleCopy = useCallback(() => {
    navigator.clipboard.writeText(editedText || rewrittenArticle || '');
  }, [editedText, rewrittenArticle]);

  const handleSendBack = useCallback(() => {
    const text = editedText || rewrittenArticle || '';
    if (onSendBackToCouncil && text) {
      onSendBackToCouncil(text);
    }
  }, [editedText, rewrittenArticle, onSendBackToCouncil]);

  if (loading && !rewrittenArticle) {
    return (
      <div className="stage3a">
        <div className="stage3a-title">Stage 3a: Rewriting Article...</div>
        <div className="stage3a-loading">Chairman is producing improved draft...</div>
      </div>
    );
  }

  if (!rewrittenArticle) return null;

  return (
    <div className="stage3a">
      <div className="stage3a-header">
        <div className="stage3a-title">Stage 3a: Revised Article</div>
        <div className="stage3a-actions">
          <button className="stage3a-btn" onClick={handleCopy}>Copy</button>
          <button className="stage3a-btn" onClick={() => handleDownload('md')}>↓ .md</button>
          <button className="stage3a-btn" onClick={() => handleDownload('txt')}>↓ .txt</button>
          <button className="stage3a-btn primary" onClick={handleSendBack}>
            Send back to Council
          </button>
        </div>
      </div>

      <div className="stage3a-view-toggle">
        {['preview', 'edit', 'diff'].map((mode) => (
          <button
            key={mode}
            className={`stage3a-view-btn ${viewMode === mode ? 'active' : ''}`}
            onClick={() => setViewMode(mode)}
          >
            {mode.charAt(0).toUpperCase() + mode.slice(1)}
          </button>
        ))}
      </div>

      {viewMode === 'edit' && (
        <div className="stage3a-toolbar">
          <button onClick={handleBold}><b>B</b></button>
          <button onClick={handleItalic}><i>I</i></button>
        </div>
      )}

      {viewMode === 'preview' && (
        <div className="stage3a-preview markdown-content">
          <ReactMarkdown>{editedText || rewrittenArticle}</ReactMarkdown>
        </div>
      )}

      {viewMode === 'edit' && (
        <div
          ref={editorRef}
          className="stage3a-editor"
          contentEditable
          suppressContentEditableWarning
          onInput={(e) => setEditedText(e.currentTarget.innerText)}
          dangerouslySetInnerHTML={{ __html: (editedText || rewrittenArticle).replace(/\n/g, '<br/>') }}
        />
      )}

      {viewMode === 'diff' && (
        <div className="stage3a-preview">
          {buildDiffHtml(originalArticle || '', rewrittenArticle)}
        </div>
      )}

      <div className="stage3a-resend-note">
        Edit the article above, then click "Send back to Council" to run another review cycle.
      </div>
    </div>
  );
}
