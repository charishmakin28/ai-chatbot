import { useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

const apiBaseUrl = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '');

function getErrorMessage(data) {
  const detail = data?.detail;
  if (typeof detail === 'string') return detail;
  if (typeof detail?.message === 'string') return detail.message;
  return 'The request could not be completed.';
}

export default function App() {
  const [configured, setConfigured] = useState(null);
  const [messages, setMessages] = useState([]);
  const [history, setHistory] = useState([]);
  const [message, setMessage] = useState('');
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState('');
  const conversationRef = useRef(null);

  useEffect(() => {
    async function checkConfiguration() {
      try {
        const response = await fetch(`${apiBaseUrl}/api/config`);
        const data = await response.json();
        if (!response.ok) throw new Error(getErrorMessage(data));
        setConfigured(data.gemini_configured);
      } catch (loadError) {
        setError(loadError.message || 'Could not connect to the chatbot server.');
        setConfigured(false);
      }
    }

    checkConfiguration();
  }, []);

  useEffect(() => {
    if (conversationRef.current) {
      conversationRef.current.scrollTop = conversationRef.current.scrollHeight;
    }
  }, [messages, isSending]);

  async function sendMessage(event) {
    event.preventDefault();
    const text = message.trim();
    if (!text || isSending || !configured) return;

    setError('');
    setMessages((current) => [...current, { role: 'user', content: text }]);
    setMessage('');
    setIsSending(true);

    try {
      const response = await fetch(`${apiBaseUrl}/api/chat`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          message: text,
          history: history.slice(-8),
        }),
      });
      const data = await response.json();

      if (!response.ok) {
        const errorText = getErrorMessage(data);
        if (response.status === 429) window.alert(errorText);
        setError(errorText);
        return;
      }

      setMessages((current) => [
        ...current,
        { role: 'assistant', content: data.answer },
      ]);
      setHistory((current) => [
        ...current,
        { role: 'user', content: text },
        { role: 'assistant', content: data.answer },
      ]);
    } catch (sendError) {
      setError(sendError.message || 'Could not reach the chatbot server.');
    } finally {
      setIsSending(false);
    }
  }

  function startNewChat() {
    setMessages([]);
    setHistory([]);
    setError('');
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Askora home">
          <span className="brand-mark" aria-hidden="true">A</span>
          <span>Askora</span>
        </a>
      </header>

      <section className="chat-panel" aria-labelledby="page-title">
        <div className="intro">
          <p className="eyebrow">YOUR AI ASSISTANT</p>
          <h1 id="page-title">What can I help with?</h1>
          <p className="intro-copy">
            Ask a question, explore an idea, or get help with a task.
          </p>
        </div>

        <div className="toolbar">
          <span className={`provider-status ${configured ? 'ready' : ''}`}>
            {configured === null
              ? 'Checking Askora...'
              : configured
                ? 'Askora is ready'
                : 'Askora is not configured'}
          </span>
          <button className="clear-button" type="button" onClick={startNewChat}>
            New chat
          </button>
        </div>

        {!configured && configured !== null && (
          <p className="setup-note">
            Configure the AI service credentials on the server to enable chat.
          </p>
        )}

        <section
          ref={conversationRef}
          className="conversation"
          aria-label="Conversation"
          aria-live="polite"
        >
          {messages.length === 0 && !isSending && (
            <div className="empty-state">
              <span className="welcome-icon" aria-hidden="true">✦</span>
              <p className="welcome-title">A fresh space for your ideas</p>
              <p className="empty-hint">Choose a starting point or write your own question below.</p>
              <div className="prompt-grid" aria-label="Suggested prompts">
                <button
                  type="button"
                  onClick={() => setMessage('Explain a complex topic in simple terms')}
                  disabled={configured !== true}
                >
                  <span aria-hidden="true">✳</span>
                  Explain a topic
                </button>
                <button
                  type="button"
                  onClick={() => setMessage('Help me write a clear and engaging message')}
                  disabled={configured !== true}
                >
                  <span aria-hidden="true">↗</span>
                  Help me write
                </button>
                <button
                  type="button"
                  onClick={() => setMessage('Help me make a simple plan for my next project')}
                  disabled={configured !== true}
                >
                  <span aria-hidden="true">◇</span>
                  Plan a project
                </button>
              </div>
            </div>
          )}
          {messages.map((item, index) => (
            <article
              className={`message message-${item.role}`}
              key={`${item.role}-${index}`}
            >
              <span className="message-label">
                {item.role === 'user' ? 'You' : 'Askora'}
              </span>
              <div className={item.role === 'assistant' ? 'message-content markdown-content' : 'message-content'}>
                {item.role === 'assistant'
                  ? <ReactMarkdown remarkPlugins={[remarkGfm]}>{item.content}</ReactMarkdown>
                  : item.content}
              </div>
            </article>
          ))}
          {isSending && (
            <article className="message message-assistant">
              <span className="message-label">Askora</span>
              <div className="thinking">Thinking...</div>
            </article>
          )}
        </section>

        {error && <p className="error-message" role="alert">{error}</p>}

        <form className="composer" onSubmit={sendMessage}>
          <label className="visually-hidden" htmlFor="message">Your message</label>
          <textarea
            id="message"
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            maxLength={1000}
            rows={2}
            placeholder="Message Askora..."
            disabled={isSending || configured !== true}
            required
          />
          <div className="composer-footer">
            <span>Up to 1,000 characters per message</span>
            <button
              type="submit"
              disabled={isSending || !message.trim() || configured !== true}
            >
              <span>{isSending ? 'Sending...' : 'Send'}</span>
              <span aria-hidden="true">&uarr;</span>
            </button>
          </div>
        </form>
        <p className="disclaimer">
          AI responses can be inaccurate. Your conversation is not saved after refresh.
        </p>
      </section>
    </main>
  );
}
