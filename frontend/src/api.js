const BASE_URL = 'http://localhost:8001';

export const api = {
  async listConversations() {
    const res = await fetch(`${BASE_URL}/api/conversations`);
    if (!res.ok) throw new Error('Failed to list conversations');
    return res.json();
  },

  async createConversation() {
    const res = await fetch(`${BASE_URL}/api/conversations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({}),
    });
    if (!res.ok) throw new Error('Failed to create conversation');
    return res.json();
  },

  async getConversation(id) {
    const res = await fetch(`${BASE_URL}/api/conversations/${id}`);
    if (!res.ok) throw new Error('Failed to get conversation');
    return res.json();
  },

  async getModels() {
    try {
      const res = await fetch(`${BASE_URL}/api/ollama/models`);
      if (!res.ok) return [];
      const data = await res.json();
      return data.models || [];
    } catch {
      return [];
    }
  },

  async sendMessageStream(conversationId, content, modelConfigData, onEvent) {
    const res = await fetch(
      `${BASE_URL}/api/conversations/${conversationId}/message/stream`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content, model_config_data: modelConfigData }),
      }
    );
    if (!res.ok) throw new Error('Failed to send message');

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
            // skip malformed lines
          }
        }
      }
    }
  },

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
          focus_instructions: rewrittenText,
          selected_tier2_ids: [],
          model_config_data: modelConfigData,
        }),
      }
    );
    if (!res.ok) throw new Error(`Output generator ${generatorId} failed`);
    return res.json(); // { generator_id, content }
  },
};
