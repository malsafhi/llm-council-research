import { useState, useEffect } from 'react';
import { api } from '../api';
import './ModelSelector.css';

const STORAGE_KEY = 'llm_council_model_config';

function loadStoredConfig() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    return stored ? JSON.parse(stored) : null;
  } catch {
    return null;
  }
}

function saveConfig(config) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(config));
}

const ROLE_LABELS = [
  { id: 'language_editor', label: 'Language Editor' },
  { id: 'structure_critic', label: 'Structure Critic' },
  { id: 'methodology_reviewer', label: 'Methodology Reviewer' },
  { id: 'argument_evaluator', label: 'Argument Evaluator' },
  { id: 'peer_review', label: 'Peer Reviewer' },
  { id: 'citation_checker', label: 'Citation Checker' },
  { id: 'abstract_reviewer', label: 'Abstract Reviewer' },
  { id: 'conclusion_analyst', label: 'Conclusion Analyst' },
  { id: 'literature_reviewer', label: 'Literature Reviewer' },
  { id: 'statistical_reviewer', label: 'Statistical Reviewer' },
  { id: 'novelty_assessor', label: 'Novelty Assessor' },
  { id: 'figure_table_reviewer', label: 'Figure & Table Reviewer' },
  { id: 'technical_terminology_checker', label: 'Terminology Checker' },
  { id: 'reproducibility_reviewer', label: 'Reproducibility Reviewer' },
  { id: 'hypothesis_generation', label: 'Hypothesis Generator' },
];

export function getStoredModelConfig() {
  return loadStoredConfig();
}

export default function ModelSelector() {
  const [models, setModels] = useState([]);
  const [expanded, setExpanded] = useState(false);
  const [showOverrides, setShowOverrides] = useState(false);
  const [defaultModel, setDefaultModel] = useState('llama3.2');
  const [chairmanModel, setChairmanModel] = useState('llama3.2');
  const [roleOverrides, setRoleOverrides] = useState({});

  useEffect(() => {
    api.getModels().then((result) => {
      setModels(result);
      const stored = loadStoredConfig();
      if (stored) {
        setDefaultModel(stored.default_model || result[0] || 'llama3.2');
        setChairmanModel(stored.chairman_model || result[0] || 'llama3.2');
        setRoleOverrides(stored.role_overrides || {});
      } else if (result.length > 0) {
        setDefaultModel(result[0]);
        setChairmanModel(result[0]);
      }
    });
  }, []);

  useEffect(() => {
    saveConfig({
      default_model: defaultModel,
      chairman_model: chairmanModel,
      role_overrides: roleOverrides,
    });
  }, [defaultModel, chairmanModel, roleOverrides]);

  function handleRoleOverride(roleId, model) {
    setRoleOverrides((prev) => ({
      ...prev,
      [roleId]: model === defaultModel ? undefined : model,
    }));
  }

  return (
    <div className="model-selector">
      <div className="model-selector-header" onClick={() => setExpanded((v) => !v)}>
        <span>Model Settings</span>
        <span>{expanded ? '▲' : '▼'}</span>
      </div>

      {expanded && (
        <div className="model-selector-body">
          {models.length === 0 && (
            <div className="model-no-models">
              No Ollama models found. Make sure Ollama is running at localhost:11434.
            </div>
          )}

          <div className="model-selector-row">
            <label>Default Model</label>
            <select value={defaultModel} onChange={(e) => setDefaultModel(e.target.value)}>
              {models.map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
          </div>

          <div className="model-selector-row">
            <label>Chairman Model</label>
            <select value={chairmanModel} onChange={(e) => setChairmanModel(e.target.value)}>
              {models.map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
          </div>

          <div
            className="model-selector-overrides-toggle"
            onClick={() => setShowOverrides((v) => !v)}
          >
            {showOverrides ? 'Hide' : 'Show'} per-role model overrides
          </div>

          {showOverrides && (
            <div className="model-selector-overrides">
              <h4>Per-Role Overrides (leave as default to use Default Model)</h4>
              {ROLE_LABELS.map(({ id, label }) => (
                <div key={id} className="model-selector-row">
                  <label>{label}</label>
                  <select
                    value={roleOverrides[id] || defaultModel}
                    onChange={(e) => handleRoleOverride(id, e.target.value)}
                  >
                    {models.map((m) => <option key={m} value={m}>{m}</option>)}
                  </select>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
