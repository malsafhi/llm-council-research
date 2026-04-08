import React, { useState, useEffect, useRef, useCallback } from 'react';
import ReactMarkdown from 'react-markdown';
import { api } from '../api';
import ModelSelector, { getStoredModelConfig } from './ModelSelector';
import ArticleStage3a from './ArticleStage3a';
import ArticleStage3b from './ArticleStage3b';
import ArticleOutput from './ArticleOutput';
import './ArticleReview.css';

const TIER2_AGENTS = [
  { id: 'literature_reviewer', label: 'Literature Reviewer' },
  { id: 'statistical_reviewer', label: 'Statistical Reviewer' },
  { id: 'novelty_assessor', label: 'Novelty Assessor' },
  { id: 'figure_table_reviewer', label: 'Figure & Table Reviewer' },
  { id: 'technical_terminology_checker', label: 'Terminology Checker' },
  { id: 'reproducibility_reviewer', label: 'Reproducibility Reviewer' },
  { id: 'hypothesis_generation', label: 'Hypothesis Generator' },
];

export default function ArticleReview() {
  const [conversationId, setConversationId] = useState(null);
  const [file, setFile] = useState(null);
  const [articleText, setArticleText] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  const [focusInstructions, setFocusInstructions] = useState('');
  const [selectedTier2, setSelectedTier2] = useState([]);

  const handleTier2Toggle = (id) => {
    setSelectedTier2(prev =>
      prev.includes(id) ? prev.filter(i => i !== id) : [...prev, id]
    );
  };
    original: '',
    rewritten: '',
    report: '',
    loading: {
      stage1: false,
      stage2: false,
      stage3a: false,
      stage3b: false,
    }
  });

  const handleFileChange = (e) => {
    setFile(e.target.files[0]);
  };

  const handleUpload = async () => {
    if (!file) return;
    setIsUploading(true);
    try {
      const result = await api.uploadArticle(file);
      setArticleText(result.text);
    } catch (err) {
      alert('Upload failed: ' + err.message);
    } finally {
      setIsUploading(false);
    }
  };

  const startReview = async () => {
    if (!articleText) return;

    // Create a conversation first if not exists
    let cid = conversationId;
    if (!cid) {
      const newConv = await api.createConversation();
      cid = newConv.id;
      setConversationId(cid);
    }

    setIsReviewing(true);
    setArticleData(prev => ({
      ...prev,
      loading: { stage1: true, stage2: true, stage3a: true, stage3b: true }
    }));

    try {
      await api.sendArticleStream(cid, {
        article_text: articleText,
        focus_instructions: focusInstructions,
        selected_tier2_ids: selectedTier2,
        model_config_data: getStoredModelConfig(),
      }, (type, event) => {
        switch (type) {
          case 'stage1_complete':
            setArticleData(prev => ({ ...prev, loading: { ...prev.loading, stage1: false } }));
            break;
          case 'stage2_complete':
            setArticleData(prev => ({ ...prev, loading: { ...prev.loading, stage2: false } }));
            break;
          case 'stage3a_complete':
            setArticleData(prev => ({
              ...prev,
              rewritten: event.data,
              loading: { ...prev.loading, stage3a: false }
            }));
            break;
          case 'stage3b_complete':
            setArticleData(prev => ({
              ...prev,
              report: event.data,
              loading: { ...prev.loading, stage3b: false }
            }));
            break;
          case 'complete':
            setIsReviewing(false);
            break;
        }
      });
    } catch (err) {
      alert('Review failed: ' + err.message);
      setIsReviewing(false);
    }
  };

  const handleGenerateOutput = async (genId, article, rewritten, config) => {
    try {
      const result = await api.runOutputGenerator(conversationId, genId, article, rewritten, config);
      return result;
    } catch (err) {
      throw err;
    }
  };

  return (
    <div className="article-review-container">
      <div className="upload-section">
        <h2>Research Article Review</h2>
        <div className="file-input-group">
          <input type="file" onChange={handleFileChange} accept=".pdf,.docx,.txt" />
          <button onClick={handleUpload} disabled={!file || isUploading}>
            {isUploading ? 'Uploading...' : 'Upload Article'}
          </button>
        </div>
        {articleText && (
          <div className="text-preview">
            <h3>Article Content</h3>
            <textarea
              value={articleText}
              onChange={(e) => setArticleText(e.target.value)}
            />
            <div className="focus-instructions-group">
              <label>Focus Instructions (Optional)</label>
              <textarea
                className="focus-input"
                value={focusInstructions}
                onChange={(e) => setFocusInstructions(e.target.value)}
                placeholder="e.g. Focus on the methodology section and the clarity of the conclusion..."
              />
            </div>
            <div className="tier2-selector">
              <h4>Deep Analysis Agents (Tier 2)</h4>
              <div className="tier2-grid">
                {TIER2_AGENTS.map(({ id, label }) => (
                  <label key={id} className="tier2-checkbox">
                    <input
                      type="checkbox"
                      checked={selectedTier2.includes(id)}
                      onChange={() => handleTier2Toggle(id)}
                    />
                    {label}
                  </label>
                ))}
              </div>
            </div>
            <button onClick={startReview} disabled={isReviewing} className="primary-btn">
              {isReviewing ? 'Reviewing...' : 'Start Council Review'}
            </button>
          </div>
        )}
      </div>

      {articleText && (
        <div className="review-results">
          <ArticleStage3a
            rewrittenArticle={articleData.rewritten}
            originalArticle={articleText}
            loading={articleData.loading.stage3a}
            onSendBackToCouncil={(text) => {
               // Logic to trigger another stream with updated text
            }}
          />
          <ArticleStage3b
            report={articleData.report}
            loading={articleData.loading.stage3b}
          />
          <ArticleOutput
            conversationId={conversationId}
            articleText={articleText}
            rewrittenText={articleData.rewritten}
            modelConfigData={getStoredModelConfig()}
            onGenerate={handleGenerateOutput}
          />
        </div>
      )}
    </div>
  );
}
