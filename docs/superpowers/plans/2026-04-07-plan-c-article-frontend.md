# Plan C: Article Pipeline Frontend

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build all frontend UI components for Article Review mode — mode toggle, article input panel, all stage result displays, editable rewritten article with diff highlights, review report, output generator results, and wire everything into App.jsx.

**Architecture:** A `ModeToggle` switches between existing Q&A mode and new Article Review mode. `ArticleInterface` orchestrates the article mode — it owns article pipeline state and renders `ArticleInput` (submission form) and progressive stage result components (`ArticleStage0` through `ArticleStage3b`, `ArticleOutput`). `ArticleStage3a` is editable with Preview/Edit toggle and a "Send back to Council" loop. All pipeline communication goes through updated `api.js`. Model config from `ModelSelector` (Plan A) is passed into every submission.

**Tech Stack:** React 18, Vite, ReactMarkdown (existing), diff-match-patch (new — for diff highlights), plain CSS

**Prerequisite:** Plans A and B must be complete.

---

## File Map

| Action | Path |
|--------|------|
| Create | `frontend/src/components/ModeToggle.jsx` |
| Create | `frontend/src/components/ModeToggle.css` |
| Create | `frontend/src/components/ArticleInterface.jsx` |
| Create | `frontend/src/components/ArticleInterface.css` |
| Create | `frontend/src/components/ArticleInput.jsx` |
| Create | `frontend/src/components/ArticleInput.css` |
| Create | `frontend/src/components/ArticleStage0.jsx` |
| Create | `frontend/src/components/ArticleStage0.css` |
| Create | `frontend/src/components/ArticleStage1.jsx` |
| Create | `frontend/src/components/ArticleStage1.css` |
| Create | `frontend/src/components/ArticleStage2.jsx` |
| Create | `frontend/src/components/ArticleStage3a.jsx` |
| Create | `frontend/src/components/ArticleStage3a.css` |
| Create | `frontend/src/components/ArticleStage3b.jsx` |
| Create | `frontend/src/components/ArticleStage3b.css` |
| Create | `frontend/src/components/ArticleOutput.jsx` |
| Create | `frontend/src/components/ArticleOutput.css` |
| Modify | `frontend/src/api.js` |
| Modify | `frontend/src/App.jsx` |
| Modify | `frontend/src/App.css` |

---

## Task 1: Install `diff-match-patch` and Create `ModeToggle`

**Files:**
- Create: `frontend/src/components/ModeToggle.jsx`
- Create: `frontend/src/components/ModeToggle.css`

- [ ] **Step 1: Install diff-match-patch**

```bash
cd C:/safhi/llm-council/frontend
npm install diff-match-patch
```

- [ ] **Step 2: Create `ModeToggle.css`**

```css
/* frontend/src/components/ModeToggle.css */
.mode-toggle {
  display: flex;
  border-bottom: 2px solid #e0e0e0;
  background: #fff;
  flex-shrink: 0;
}

.mode-toggle-btn {
  flex: 1;
  padding: 12px 0;
  border: none;
  background: transparent;
  font-size: 14px;
  font-weight: 500;
  color: #777;
  cursor: pointer;
  border-bottom: 3px solid transparent;
  margin-bottom: -2px;
  transition: color 0.15s, border-color 0.15s;
}

.mode-toggle-btn:hover {
  color: #4a90e2;
}

.mode-toggle-btn.active {
  color: #4a90e2;
  border-bottom-color: #4a90e2;
  font-weight: 600;
}
```

- [ ] **Step 3: Create `ModeToggle.jsx`**

```jsx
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
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/ModeToggle.jsx frontend/src/components/ModeToggle.css
git commit -m "feat: add ModeToggle component for Q&A vs Article Review switching"
```

---

## Task 2: Update `frontend/src/api.js` with Article Endpoints

**Files:**
- Modify: `frontend/src/api.js`

- [ ] **Step 1: Add article methods to the `api` object**

Open `frontend/src/api.js`. Add these three methods inside the `api` object, after `sendMessageStream`:

```javascript
  async uploadArticle(file) {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${BASE_URL}/api/upload`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Upload failed');
    }
    return res.json(); // { text, filename, char_count }
  },

  async sendArticleStream(conversationId, payload, onEvent) {
    // payload: { article_text, focus_instructions, selected_tier2_ids, model_config_data }
    const res = await fetch(
      `${BASE_URL}/api/article/${conversationId}/review/stream`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      }
    );
    if (!res.ok) throw new Error('Article review request failed');

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop();
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const event = JSON.parse(line.slice(6));
            onEvent(event.type, event);
          } catch {
            // skip malformed
          }
        }
      }
    }
  },

  async runOutputGenerator(conversationId, generatorId, articleText, rewrittenText, modelConfigData) {
    const res = await fetch(
      `${BASE_URL}/api/article/${conversationId}/output/${generatorId}`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          article_text: articleText,
          focus_instructions: rewrittenText, // carries rewritten article to backend
          selected_tier2_ids: [],
          model_config_data: modelConfigData,
        }),
      }
    );
    if (!res.ok) throw new Error(`Output generator ${generatorId} failed`);
    return res.json(); // { generator_id, content }
  },
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/api.js
git commit -m "feat: add uploadArticle, sendArticleStream, runOutputGenerator to api.js"
```

---

## Task 3: Create `ArticleStage0.jsx` — Literature Results

**Files:**
- Create: `frontend/src/components/ArticleStage0.jsx`
- Create: `frontend/src/components/ArticleStage0.css`

- [ ] **Step 1: Create `ArticleStage0.css`**

```css
/* frontend/src/components/ArticleStage0.css */
.stage0 {
  margin-bottom: 20px;
}

.stage0-title {
  font-size: 15px;
  font-weight: 600;
  color: #333;
  margin-bottom: 10px;
}

.stage0-papers {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.stage0-paper {
  padding: 10px 14px;
  border: 1px solid #e0e0e0;
  border-radius: 6px;
  background: #fafafa;
}

.stage0-paper-title {
  font-weight: 600;
  font-size: 13px;
  color: #1a1a1a;
}

.stage0-paper-title a {
  color: #4a90e2;
  text-decoration: none;
}

.stage0-paper-title a:hover {
  text-decoration: underline;
}

.stage0-paper-meta {
  font-size: 12px;
  color: #777;
  margin-top: 2px;
}

.stage0-paper-abstract {
  font-size: 12px;
  color: #555;
  margin-top: 4px;
  line-height: 1.5;
}

.stage0-badge {
  display: inline-block;
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 10px;
  background: #e8f0fe;
  color: #4a90e2;
  margin-left: 6px;
}

.stage0-loading {
  color: #999;
  font-size: 13px;
  font-style: italic;
}
```

- [ ] **Step 2: Create `ArticleStage0.jsx`**

```jsx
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
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/ArticleStage0.jsx frontend/src/components/ArticleStage0.css
git commit -m "feat: add ArticleStage0 literature results component"
```

---

## Task 4: Create `ArticleStage1.jsx` — Subagent Reviews

**Files:**
- Create: `frontend/src/components/ArticleStage1.jsx`
- Create: `frontend/src/components/ArticleStage1.css`

- [ ] **Step 1: Create `ArticleStage1.css`**

```css
/* frontend/src/components/ArticleStage1.css */
.stage1 { margin-bottom: 20px; }

.stage1-title {
  font-size: 15px;
  font-weight: 600;
  color: #333;
  margin-bottom: 10px;
}

.stage1-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 12px;
}

.stage1-tab {
  padding: 5px 12px;
  border: 1px solid #ddd;
  border-radius: 16px;
  background: white;
  font-size: 12px;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 6px;
  transition: background 0.15s;
}

.stage1-tab:hover { background: #f0f4ff; }
.stage1-tab.active { background: #4a90e2; color: white; border-color: #4a90e2; }

.stage1-tab.loading { opacity: 0.5; cursor: default; }

.severity-badge {
  display: inline-block;
  font-size: 10px;
  font-weight: 700;
  padding: 1px 5px;
  border-radius: 8px;
  text-transform: uppercase;
}

.severity-critical { background: #fde8e8; color: #c0392b; }
.severity-high     { background: #fef3cd; color: #d68910; }
.severity-medium   { background: #e8f4f8; color: #2980b9; }
.severity-low      { background: #eafaf1; color: #27ae60; }

.stage1-content {
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 16px;
  background: white;
}

.stage1-section { margin-bottom: 14px; }

.stage1-section h4 {
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  color: #777;
  margin: 0 0 6px 0;
}

.stage1-section p {
  font-size: 13px;
  color: #333;
  line-height: 1.6;
  margin: 0;
  white-space: pre-wrap;
}

.stage1-loading {
  color: #999;
  font-size: 13px;
  font-style: italic;
}

.stage1-progress {
  font-size: 12px;
  color: #777;
  margin-bottom: 8px;
}
```

- [ ] **Step 2: Create `ArticleStage1.jsx`**

```jsx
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
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/ArticleStage1.jsx frontend/src/components/ArticleStage1.css
git commit -m "feat: add ArticleStage1 tabbed subagent reviews with severity badges"
```

---

## Task 5: Create `ArticleStage2.jsx` — Peer Rankings

**Files:**
- Create: `frontend/src/components/ArticleStage2.jsx`

This reuses the visual pattern of the existing `Stage2.jsx` but adapted for review rankings (not model rankings).

- [ ] **Step 1: Create `ArticleStage2.jsx`**

```jsx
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
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/components/ArticleStage2.jsx
git commit -m "feat: add ArticleStage2 peer ranking display"
```

---

## Task 6: Create `ArticleStage3a.jsx` — Editable Rewritten Article

**Files:**
- Create: `frontend/src/components/ArticleStage3a.jsx`
- Create: `frontend/src/components/ArticleStage3a.css`

- [ ] **Step 1: Create `ArticleStage3a.css`**

```css
/* frontend/src/components/ArticleStage3a.css */
.stage3a { margin-bottom: 20px; }

.stage3a-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
  flex-wrap: wrap;
  gap: 8px;
}

.stage3a-title {
  font-size: 15px;
  font-weight: 600;
  color: #333;
}

.stage3a-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.stage3a-btn {
  padding: 6px 14px;
  border: 1px solid #ccc;
  border-radius: 6px;
  background: white;
  font-size: 13px;
  cursor: pointer;
  transition: background 0.15s;
}

.stage3a-btn:hover { background: #f0f4ff; border-color: #4a90e2; color: #4a90e2; }

.stage3a-btn.primary {
  background: #4a90e2;
  color: white;
  border-color: #4a90e2;
}

.stage3a-btn.primary:hover { background: #357abd; }

.stage3a-view-toggle {
  display: flex;
  border: 1px solid #e0e0e0;
  border-radius: 6px;
  overflow: hidden;
  margin-bottom: 10px;
  width: fit-content;
}

.stage3a-view-btn {
  padding: 5px 14px;
  border: none;
  background: white;
  font-size: 13px;
  cursor: pointer;
  color: #777;
}

.stage3a-view-btn.active {
  background: #4a90e2;
  color: white;
}

.stage3a-toolbar {
  display: flex;
  gap: 6px;
  margin-bottom: 8px;
  flex-wrap: wrap;
}

.stage3a-toolbar button {
  padding: 4px 10px;
  border: 1px solid #ddd;
  border-radius: 4px;
  background: white;
  font-size: 13px;
  cursor: pointer;
}

.stage3a-toolbar button:hover { background: #f5f5f5; }

.stage3a-editor {
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 16px;
  background: white;
  min-height: 300px;
  font-size: 14px;
  line-height: 1.7;
  outline: none;
  white-space: pre-wrap;
  overflow-y: auto;
  max-height: 600px;
}

.stage3a-editor:focus { border-color: #4a90e2; }

.stage3a-preview {
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 16px;
  background: white;
  min-height: 300px;
  max-height: 600px;
  overflow-y: auto;
}

/* Diff highlights */
.diff-added { background: #d4edda; color: #155724; border-radius: 2px; }
.diff-removed { background: #f8d7da; color: #721c24; border-radius: 2px; text-decoration: line-through; }

.stage3a-loading {
  color: #999;
  font-size: 13px;
  font-style: italic;
}

.stage3a-resend-note {
  font-size: 12px;
  color: #777;
  margin-top: 8px;
}
```

- [ ] **Step 2: Create `ArticleStage3a.jsx`**

```jsx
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
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/ArticleStage3a.jsx frontend/src/components/ArticleStage3a.css
git commit -m "feat: add ArticleStage3a editable rewritten article with diff view and Send back to Council"
```

---

## Task 7: Create `ArticleStage3b.jsx` — Review Report

**Files:**
- Create: `frontend/src/components/ArticleStage3b.jsx`
- Create: `frontend/src/components/ArticleStage3b.css`

- [ ] **Step 1: Create `ArticleStage3b.css`**

```css
/* frontend/src/components/ArticleStage3b.css */
.stage3b { margin-bottom: 20px; }

.stage3b-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.stage3b-title {
  font-size: 15px;
  font-weight: 600;
  color: #333;
}

.stage3b-content {
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 16px 20px;
  background: #fffef5;
  max-height: 500px;
  overflow-y: auto;
}

.stage3b-loading {
  color: #999;
  font-size: 13px;
  font-style: italic;
}
```

- [ ] **Step 2: Create `ArticleStage3b.jsx`**

```jsx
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
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/ArticleStage3b.jsx frontend/src/components/ArticleStage3b.css
git commit -m "feat: add ArticleStage3b review report component"
```

---

## Task 8: Create `ArticleOutput.jsx` — Output Generators

**Files:**
- Create: `frontend/src/components/ArticleOutput.jsx`
- Create: `frontend/src/components/ArticleOutput.css`

- [ ] **Step 1: Create `ArticleOutput.css`**

```css
/* frontend/src/components/ArticleOutput.css */
.article-output { margin-bottom: 20px; }

.article-output-title {
  font-size: 15px;
  font-weight: 600;
  color: #333;
  margin-bottom: 12px;
}

.output-generator-buttons {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.output-gen-btn {
  padding: 8px 16px;
  border: 1px solid #4a90e2;
  border-radius: 6px;
  background: white;
  color: #4a90e2;
  font-size: 13px;
  cursor: pointer;
  transition: background 0.15s;
}

.output-gen-btn:hover { background: #e8f0fe; }
.output-gen-btn:disabled { opacity: 0.5; cursor: not-allowed; }
.output-gen-btn.loading { background: #e8f0fe; }

.output-result {
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  background: white;
  overflow: hidden;
  margin-bottom: 12px;
}

.output-result-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  background: #f5f5f5;
  border-bottom: 1px solid #e0e0e0;
  font-weight: 600;
  font-size: 13px;
}

.output-result-body {
  padding: 16px;
  max-height: 500px;
  overflow-y: auto;
}

.output-download-btn {
  padding: 4px 10px;
  border: 1px solid #ccc;
  border-radius: 4px;
  background: white;
  font-size: 12px;
  cursor: pointer;
}

.output-download-btn:hover { background: #f0f4ff; }
```

- [ ] **Step 2: Create `ArticleOutput.jsx`**

```jsx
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
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/ArticleOutput.jsx frontend/src/components/ArticleOutput.css
git commit -m "feat: add ArticleOutput component with 4 output generator buttons"
```

---

## Task 9: Create `ArticleInput.jsx` — Submission Form

**Files:**
- Create: `frontend/src/components/ArticleInput.jsx`
- Create: `frontend/src/components/ArticleInput.css`

- [ ] **Step 1: Create `ArticleInput.css`**

```css
/* frontend/src/components/ArticleInput.css */
.article-input {
  padding: 20px;
  border-bottom: 1px solid #e0e0e0;
  background: white;
}

.article-input-label {
  font-size: 13px;
  font-weight: 600;
  color: #555;
  margin-bottom: 6px;
  display: block;
}

.article-input-textarea {
  width: 100%;
  min-height: 180px;
  padding: 12px;
  border: 1px solid #ccc;
  border-radius: 6px;
  font-size: 13px;
  font-family: inherit;
  resize: vertical;
  box-sizing: border-box;
  line-height: 1.6;
}

.article-input-textarea:focus {
  outline: none;
  border-color: #4a90e2;
}

.article-input-upload-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 10px 0;
}

.article-upload-btn {
  padding: 6px 14px;
  border: 1px dashed #4a90e2;
  border-radius: 6px;
  background: white;
  color: #4a90e2;
  font-size: 13px;
  cursor: pointer;
}

.article-upload-btn:hover { background: #e8f0fe; }

.article-upload-filename {
  font-size: 12px;
  color: #555;
}

.article-upload-error {
  font-size: 12px;
  color: #e74c3c;
}

.article-input-focus {
  width: 100%;
  padding: 8px 12px;
  border: 1px solid #ccc;
  border-radius: 6px;
  font-size: 13px;
  font-family: inherit;
  box-sizing: border-box;
  margin: 10px 0;
}

.article-input-focus:focus { outline: none; border-color: #4a90e2; }

.tier2-section {
  margin: 12px 0;
}

.tier2-title {
  font-size: 12px;
  font-weight: 600;
  color: #777;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin-bottom: 8px;
}

.tier2-checkboxes {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.tier2-checkbox-label {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  color: #444;
  cursor: pointer;
  padding: 4px 10px;
  border: 1px solid #ddd;
  border-radius: 14px;
  background: white;
  user-select: none;
}

.tier2-checkbox-label:hover { background: #f0f4ff; }
.tier2-checkbox-label input { cursor: pointer; }

.article-submit-btn {
  width: 100%;
  padding: 12px;
  background: #4a90e2;
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  margin-top: 12px;
  transition: background 0.15s;
}

.article-submit-btn:hover { background: #357abd; }
.article-submit-btn:disabled { background: #a0c4ef; cursor: not-allowed; }

.article-char-count {
  font-size: 11px;
  color: #999;
  text-align: right;
  margin-top: 4px;
}
```

- [ ] **Step 2: Create `ArticleInput.jsx`**

```jsx
// frontend/src/components/ArticleInput.jsx
import { useState, useRef } from 'react';
import { api } from '../api';
import './ArticleInput.css';

const TIER2_ROLES = [
  { id: 'literature_reviewer', label: 'Literature Reviewer' },
  { id: 'statistical_reviewer', label: 'Statistical Reviewer' },
  { id: 'novelty_assessor', label: 'Novelty Assessor' },
  { id: 'figure_table_reviewer', label: 'Figure & Table Reviewer' },
  { id: 'technical_terminology_checker', label: 'Terminology Checker' },
  { id: 'reproducibility_reviewer', label: 'Reproducibility Reviewer' },
  { id: 'hypothesis_generation', label: 'Hypothesis Generator' },
];

export default function ArticleInput({ onSubmit, isLoading }) {
  const [articleText, setArticleText] = useState('');
  const [focusInstructions, setFocusInstructions] = useState('');
  const [selectedTier2, setSelectedTier2] = useState([]);
  const [uploadFilename, setUploadFilename] = useState('');
  const [uploadError, setUploadError] = useState('');
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef(null);

  function toggleTier2(id) {
    setSelectedTier2((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  }

  async function handleFileChange(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadError('');
    setUploading(true);
    try {
      const result = await api.uploadArticle(file);
      setArticleText(result.text);
      setUploadFilename(`${file.name} (${result.char_count.toLocaleString()} chars)`);
    } catch (err) {
      setUploadError(err.message || 'Upload failed');
    } finally {
      setUploading(false);
    }
  }

  function handleSubmit() {
    if (!articleText.trim()) return;
    onSubmit({
      article_text: articleText.trim(),
      focus_instructions: focusInstructions.trim(),
      selected_tier2_ids: selectedTier2,
    });
  }

  return (
    <div className="article-input">
      <label className="article-input-label">Article Text</label>
      <textarea
        className="article-input-textarea"
        placeholder="Paste your research article here..."
        value={articleText}
        onChange={(e) => setArticleText(e.target.value)}
        disabled={isLoading}
      />
      <div className="article-char-count">{articleText.length.toLocaleString()} characters</div>

      <div className="article-input-upload-row">
        <button
          className="article-upload-btn"
          onClick={() => fileInputRef.current?.click()}
          disabled={uploading || isLoading}
        >
          {uploading ? 'Uploading...' : 'Upload File (.pdf, .docx, .txt)'}
        </button>
        {uploadFilename && <span className="article-upload-filename">{uploadFilename}</span>}
        {uploadError && <span className="article-upload-error">{uploadError}</span>}
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx,.txt"
          style={{ display: 'none' }}
          onChange={handleFileChange}
        />
      </div>

      <label className="article-input-label">Focus Instructions (optional)</label>
      <input
        className="article-input-focus"
        type="text"
        placeholder="e.g. Focus on methodology section and citation style"
        value={focusInstructions}
        onChange={(e) => setFocusInstructions(e.target.value)}
        disabled={isLoading}
      />

      <div className="tier2-section">
        <div className="tier2-title">Deep Analysis (optional — slower)</div>
        <div className="tier2-checkboxes">
          {TIER2_ROLES.map(({ id, label }) => (
            <label key={id} className="tier2-checkbox-label">
              <input
                type="checkbox"
                checked={selectedTier2.includes(id)}
                onChange={() => toggleTier2(id)}
                disabled={isLoading}
              />
              {label}
            </label>
          ))}
        </div>
      </div>

      <button
        className="article-submit-btn"
        onClick={handleSubmit}
        disabled={!articleText.trim() || isLoading}
      >
        {isLoading ? 'Council is reviewing...' : 'Submit to Council'}
      </button>
    </div>
  );
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/ArticleInput.jsx frontend/src/components/ArticleInput.css
git commit -m "feat: add ArticleInput form with file upload, tier2 checkboxes, and focus instructions"
```

---

## Task 10: Create `ArticleInterface.jsx` — Orchestrator

**Files:**
- Create: `frontend/src/components/ArticleInterface.jsx`
- Create: `frontend/src/components/ArticleInterface.css`

- [ ] **Step 1: Create `ArticleInterface.css`**

```css
/* frontend/src/components/ArticleInterface.css */
.article-interface {
  flex: 1;
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
}

.article-interface-form {
  overflow-y: auto;
  border-bottom: 1px solid #e0e0e0;
  max-height: 60vh;
}

.article-interface-results {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  background: #f9f9f9;
}

.article-stage-section {
  margin-bottom: 24px;
}

.article-no-conversation {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #999;
  font-size: 15px;
  gap: 12px;
}

.article-no-conversation button {
  padding: 10px 24px;
  background: #4a90e2;
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 14px;
  cursor: pointer;
}
```

- [ ] **Step 2: Create `ArticleInterface.jsx`**

```jsx
// frontend/src/components/ArticleInterface.jsx
import { useState, useCallback } from 'react';
import { api } from '../api';
import { getStoredModelConfig } from './ModelSelector';
import ArticleInput from './ArticleInput';
import ArticleStage0 from './ArticleStage0';
import ArticleStage1 from './ArticleStage1';
import ArticleStage2 from './ArticleStage2';
import ArticleStage3a from './ArticleStage3a';
import ArticleStage3b from './ArticleStage3b';
import ArticleOutput from './ArticleOutput';
import './ArticleInterface.css';

function emptyPipelineState() {
  return {
    originalArticle: '',
    stage0: { papers: [], loading: false },
    stage1: { reviews: [], loading: false, expectedCount: 0 },
    stage2: { results: [], labelToAgent: {}, loading: false },
    stage3a: { text: '', loading: false },
    stage3b: { text: '', loading: false },
    done: false,
  };
}

export default function ArticleInterface({ conversationId, onNewConversation }) {
  const [pipeline, setPipeline] = useState(emptyPipelineState());
  const [isLoading, setIsLoading] = useState(false);

  const runPipeline = useCallback(async ({ article_text, focus_instructions, selected_tier2_ids }) => {
    if (!conversationId) return;

    const modelConfigData = getStoredModelConfig();
    setIsLoading(true);
    setPipeline({ ...emptyPipelineState(), originalArticle: article_text });

    await api.sendArticleStream(
      conversationId,
      { article_text, focus_instructions, selected_tier2_ids, model_config_data: modelConfigData },
      (eventType, event) => {
        switch (eventType) {
          case 'stage0_start':
            setPipeline((p) => ({ ...p, stage0: { papers: [], loading: true } }));
            break;

          case 'stage0_complete':
            setPipeline((p) => ({ ...p, stage0: { papers: event.data || [], loading: false } }));
            break;

          case 'stage1_start':
            setPipeline((p) => ({
              ...p,
              stage1: { reviews: [], loading: true, expectedCount: event.agent_count || 0 },
            }));
            break;

          case 'stage1_agent_complete':
            setPipeline((p) => ({
              ...p,
              stage1: {
                ...p.stage1,
                reviews: [...p.stage1.reviews, event.data],
              },
            }));
            break;

          case 'stage1_complete':
            setPipeline((p) => ({ ...p, stage1: { ...p.stage1, loading: false } }));
            break;

          case 'stage2_start':
            setPipeline((p) => ({ ...p, stage2: { results: [], labelToAgent: {}, loading: true } }));
            break;

          case 'stage2_complete':
            setPipeline((p) => ({
              ...p,
              stage2: { results: event.data || [], labelToAgent: event.label_to_agent || {}, loading: false },
            }));
            break;

          case 'stage3a_start':
            setPipeline((p) => ({ ...p, stage3a: { text: '', loading: true } }));
            break;

          case 'stage3a_complete':
            setPipeline((p) => ({ ...p, stage3a: { text: event.data || '', loading: false } }));
            break;

          case 'stage3b_start':
            setPipeline((p) => ({ ...p, stage3b: { text: '', loading: true } }));
            break;

          case 'stage3b_complete':
            setPipeline((p) => ({ ...p, stage3b: { text: event.data || '', loading: false } }));
            break;

          case 'complete':
            setPipeline((p) => ({ ...p, done: true }));
            setIsLoading(false);
            break;

          case 'error':
            console.error('Article pipeline error:', event.message);
            setIsLoading(false);
            break;

          default:
            break;
        }
      }
    );
  }, [conversationId]);

  const handleSendBackToCouncil = useCallback((editedText) => {
    runPipeline({
      article_text: editedText,
      focus_instructions: '',
      selected_tier2_ids: [],
    });
  }, [runPipeline]);

  if (!conversationId) {
    return (
      <div className="article-interface">
        <div className="article-no-conversation">
          <span>Start a new conversation to use Article Review mode</span>
          <button onClick={onNewConversation}>New Conversation</button>
        </div>
      </div>
    );
  }

  const showResults = pipeline.stage0.papers.length > 0
    || pipeline.stage1.reviews.length > 0
    || pipeline.stage0.loading
    || pipeline.stage1.loading;

  return (
    <div className="article-interface">
      <div className="article-interface-form">
        <ArticleInput onSubmit={runPipeline} isLoading={isLoading} />
      </div>

      {showResults && (
        <div className="article-interface-results">
          <div className="article-stage-section">
            <ArticleStage0
              papers={pipeline.stage0.papers}
              loading={pipeline.stage0.loading}
            />
          </div>

          <div className="article-stage-section">
            <ArticleStage1
              reviews={pipeline.stage1.reviews}
              loading={pipeline.stage1.loading}
              expectedCount={pipeline.stage1.expectedCount}
            />
          </div>

          {(pipeline.stage2.results.length > 0 || pipeline.stage2.loading) && (
            <div className="article-stage-section">
              <ArticleStage2
                stage2Results={pipeline.stage2.results}
                labelToAgent={pipeline.stage2.labelToAgent}
              />
            </div>
          )}

          {(pipeline.stage3a.text || pipeline.stage3a.loading) && (
            <div className="article-stage-section">
              <ArticleStage3a
                rewrittenArticle={pipeline.stage3a.text}
                originalArticle={pipeline.originalArticle}
                loading={pipeline.stage3a.loading}
                onSendBackToCouncil={handleSendBackToCouncil}
              />
            </div>
          )}

          {(pipeline.stage3b.text || pipeline.stage3b.loading) && (
            <div className="article-stage-section">
              <ArticleStage3b
                report={pipeline.stage3b.text}
                loading={pipeline.stage3b.loading}
              />
            </div>
          )}

          {pipeline.done && (
            <div className="article-stage-section">
              <ArticleOutput
                conversationId={conversationId}
                articleText={pipeline.originalArticle}
                rewrittenText={pipeline.stage3a.text}
                modelConfigData={getStoredModelConfig()}
                onGenerate={api.runOutputGenerator.bind(api)}
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/ArticleInterface.jsx frontend/src/components/ArticleInterface.css
git commit -m "feat: add ArticleInterface orchestrator with full streaming pipeline state management"
```

---

## Task 11: Wire Everything into `App.jsx`

**Files:**
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/App.css`

- [ ] **Step 1: Add imports to `App.jsx`**

Add after existing imports:

```jsx
import ModeToggle from './components/ModeToggle';
import ArticleInterface from './components/ArticleInterface';
```

- [ ] **Step 2: Add `mode` state to `App`**

Inside the `App` function, after existing state declarations, add:

```jsx
const [mode, setMode] = useState('qa'); // 'qa' | 'article'
```

- [ ] **Step 3: Replace the `return` JSX in `App.jsx`**

```jsx
return (
  <div className="app">
    <div className="app-sidebar">
      <ModelSelector />
      <Sidebar
        conversations={conversations}
        currentConversationId={currentConversationId}
        onSelectConversation={handleSelectConversation}
        onNewConversation={handleNewConversation}
      />
    </div>
    <div className="app-main">
      <ModeToggle mode={mode} onChange={setMode} />
      {mode === 'qa' ? (
        <ChatInterface
          conversation={currentConversation}
          onSendMessage={handleSendMessage}
          isLoading={isLoading}
        />
      ) : (
        <ArticleInterface
          conversationId={currentConversationId}
          onNewConversation={handleNewConversation}
        />
      )}
    </div>
  </div>
);
```

- [ ] **Step 4: Update `App.css` to add `.app-main`**

Add to `App.css`:

```css
.app-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  min-width: 0;
}
```

Also ensure `.app` has `display: flex` and `height: 100vh`. If it already does, skip.

- [ ] **Step 5: Full smoke test**

```
1. Start backend:  python -m backend.main
2. Start frontend: cd frontend && npm run dev
3. Open http://localhost:5173

Q&A mode test:
- Click "Research Q&A" tab
- Create a new conversation
- Type a question and send
- Verify 3 stages appear with Ollama responses

Article Review mode test:
- Click "Article Review" tab
- Paste a short paragraph of academic text
- Click "Submit to Council"
- Verify Stage 0 loads literature papers
- Verify Stage 1 shows reviewer tabs populating one by one
- Verify Stage 2, Stage 3a (with Preview/Edit/Diff tabs), Stage 3b appear
- In Stage 3a, switch to Edit tab, modify text, switch to Diff tab — verify highlights
- Click "Send back to Council" — verify pipeline reruns
- After completion, click "Research Grant" output button

Model selector test:
- Expand "Model Settings"
- Change Default Model if multiple Ollama models are installed
- Resubmit — verify new model name appears in results
```

- [ ] **Step 6: Commit**

```bash
git add frontend/src/App.jsx frontend/src/App.css
git commit -m "feat: wire ModeToggle and ArticleInterface into App — article review mode complete"
```

---

## Self-Review Against Spec

| Spec Requirement | Implemented |
|-----------------|-------------|
| Mode toggle Q&A / Article Review | ModeToggle.jsx Task 1 |
| Paste text input | ArticleInput.jsx Task 9 |
| File upload .pdf/.docx/.txt | ArticleInput.jsx Task 9 + api.uploadArticle Task 2 |
| Focus instructions field | ArticleInput.jsx Task 9 |
| Tier 2 checkboxes | ArticleInput.jsx Task 9 |
| Stage 0 literature papers | ArticleStage0.jsx Task 3 |
| Stage 1 tabbed reviews + severity | ArticleStage1.jsx Task 4 |
| Stage 1 streams per-agent progressively | ArticleInterface event handler Task 10 |
| Stage 2 peer rankings | ArticleStage2.jsx Task 5 |
| Stage 3a editable rewritten article | ArticleStage3a.jsx Task 6 |
| Preview / Edit / Diff views | ArticleStage3a.jsx Task 6 |
| Send back to Council loop | ArticleStage3a + ArticleInterface Task 6+10 |
| Download .md / .txt | ArticleStage3a.jsx Task 6 |
| Stage 3b review report | ArticleStage3b.jsx Task 7 |
| Output generators (4 types) | ArticleOutput.jsx Task 8 |
| Model selector with per-role overrides | Plan A Task 5 |
| model_config passed to every request | ArticleInterface + api.js Tasks 2+10 |

---

## Plan C Complete

All three plans together deliver:
- Local Ollama inference for both Q&A and Article Review modes
- User-selectable models per role, persisted to localStorage
- 15 specialized subagents (8 core + 7 optional deep analysis)
- Real-time literature search (Semantic Scholar + arXiv)
- 5-stage article review pipeline with progressive SSE streaming
- Editable rewritten article with diff highlights and iterative council loop
- 4 output generators (grants, slides, clinical report, market research)
