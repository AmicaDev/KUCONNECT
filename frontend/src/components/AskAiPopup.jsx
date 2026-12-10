import React, { useEffect, useRef, useState } from "react";
import { Bot, Check, Copy, ExternalLink, Plus, Send, Sparkles, X } from "lucide-react";
import { api } from "../api";
import { copyToClipboard, getChatTypographyStyle } from "../utils/chatAppearance";

const STARTER_PROMPTS = [
  "What are tuition fees across Kampala University campuses?",
  "How do I apply for admission and what programmes exist?",
  "Where are Kampala University campuses located?",
  "Explain Python loops and SQL SELECT with simple examples",
  "Explain loops and functions in javascript",
];

export function AskAiPopup({ open, prefs, profile, onClose, onOpenFullChatbot }) {
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [copiedId, setCopiedId] = useState(null);
  const chatTypography = getChatTypographyStyle(prefs);

  const handleCopy = async (msg) => {
    const ok = await copyToClipboard(msg.content || "");
    if (ok) {
      setCopiedId(msg.id);
      setTimeout(() => setCopiedId((prev) => (prev === msg.id ? null : prev)), 1800);
    }
  };

  const textareaRef = useRef(null);
  const endRef = useRef(null);

  useEffect(() => {
    if (open) {
      endRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [open, messages.length, sending]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [input, open]);

  if (!open) return null;

  const sendPrompt = async (promptText) => {
    const clean = promptText.trim();
    if (!clean || sending) return;
    setError("");
    setInput("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";

    const tempId = `temp-${Date.now()}`;
    setMessages((prev) => [...prev, { id: tempId, role: "USER", content: clean }]);
    setSending(true);
    try {
      const data = await api.sendChatMessage(clean, sessionId);
      const nextSessionId = data?.session_id || data?.session?.public_id;
      if (nextSessionId) setSessionId(nextSessionId);
      const aiMsg = data?.assistant_message || data?.reply;
      if (aiMsg) {
        setMessages((prev) => [
          ...prev,
          {
            id: aiMsg.public_id || aiMsg.id || `ai-${Date.now()}`,
            role: "ASSISTANT",
            content: aiMsg.content,
            sources: aiMsg.sources || [],
            suggestions: aiMsg.meta?.suggestions || aiMsg.suggestions || [],
          },
        ]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not reach KUCONNECT AI.");
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    sendPrompt(input);
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendPrompt(input);
    }
  };

  return (
    <div className="ku-modal-backdrop" onClick={onClose}>
      <div className="msg-ai-popup" onClick={(e) => e.stopPropagation()}>
        <div className="msg-ai-popup-header">
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <span className="msg-ai-popup-badge">
              <Sparkles size={15} />
            </span>
            <div>
              <h3 style={{ margin: 0, fontSize: "15px", fontWeight: 800 }}>Ask KUCONNECT AI</h3>
              <p style={{ margin: 0, fontSize: "11.5px", color: "var(--text-muted)" }}>
                Kampala University &amp; CS Fundamentals Assistant
              </p>
            </div>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "4px" }}>
            <button
              type="button"
              onClick={() => {
                setSessionId(null);
                setMessages([]);
                setError("");
              }}
              className="msg-icon-btn"
              title="New AI chat"
            >
              <Plus size={16} />
            </button>
            <button
              type="button"
              onClick={onOpenFullChatbot}
              className="msg-icon-btn"
              title="Open Full Chatbot"
            >
              <ExternalLink size={15} />
            </button>
            <button type="button" onClick={onClose} className="msg-icon-btn" title="Close">
              <X size={17} />
            </button>
          </div>
        </div>

        <div className="msg-ai-popup-messages ku-chat-bg-host">
          {profile?.chat_background_url && (
            <>
              <div
                className="ku-chat-bg-layer"
                style={{ backgroundImage: `url(${profile.chat_background_url})` }}
                aria-hidden="true"
              />
              <div className="ku-chat-bg-scrim" aria-hidden="true" />
            </>
          )}
          {messages.length === 0 ? (
            <div style={{ padding: "8px 4px" }}>
              <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "10px" }}>
                <Bot size={20} color="#4b6bfb" />
                <span style={{ fontWeight: 700, fontSize: "14px" }}>
                  Ask anything while chatting with classmates
                </span>
              </div>
              <p style={{ margin: "0 0 12px", fontSize: "12.5px", color: "var(--text-muted)" }}>
                Get verified answers on KU campuses, fees, admissions, or quick help in Python, JS, Java, VB.NET, and SQL.
              </p>
              <div className="msg-ai-chip-grid">
                {STARTER_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => sendPrompt(prompt)}
                    className="ku-starter-btn"
                    style={{ textAlign: "left" }}
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m) => (
              <div key={m.id} className={`ku-chat-row ${m.role === "USER" ? "user" : ""}`}>
                <div className={`ku-chat-bubble ${m.role === "USER" ? "user" : "bot"}`} style={chatTypography}>
                  <div style={{ whiteSpace: "pre-wrap", ...chatTypography }}>{m.content}</div>
                  <div style={{ display: "flex", justifyContent: "flex-end", marginTop: "6px" }}>
                    <button
                      type="button"
                      onClick={() => handleCopy(m)}
                      className="ku-copy-btn"
                      title="Copy reply"
                    >
                      {copiedId === m.id ? <Check size={11} /> : <Copy size={11} />}
                      {copiedId === m.id ? "Copied" : "Copy"}
                    </button>
                  </div>
                  {m.sources?.length > 0 && (
                    <div style={{ marginTop: "8px", paddingTop: "6px", borderTop: "1px solid var(--border-color)", fontSize: "11px", color: "var(--text-muted)" }}>
                      <strong>Sources:</strong> {m.sources.map((s) => s.title || s.name).join(" · ")}
                    </div>
                  )}
                  {m.role === "ASSISTANT" && m.suggestions?.length > 0 && (
                    <div className="ku-suggestions-row">
                      {m.suggestions.map((sug, idx) => (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => sendPrompt(sug)}
                          className="ku-suggestion-chip"
                        >
                          {sug}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))
          )}
          {sending && (
            <div className="ku-chat-row">
              <div className="ku-chat-bubble bot" style={{ color: "var(--text-muted)", fontSize: "13px" }}>
                Thinking...
              </div>
            </div>
          )}
          <div ref={endRef} />
        </div>

        {error && (
          <div style={{ padding: "6px 14px", fontSize: "12px", color: "var(--danger)" }}>{error}</div>
        )}

        <form onSubmit={handleSubmit} className="msg-ai-popup-composer">
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask KUCONNECT AI anything..."
            className="ku-chat-textarea"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="msg-send-btn"
            title="Send to KUCONNECT AI"
          >
            <Send size={15} />
          </button>
        </form>
      </div>
    </div>
  );
}
