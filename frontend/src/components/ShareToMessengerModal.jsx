import React, { useEffect, useState } from "react";
import { Send, Search, X, Users, MessageCircle } from "lucide-react";
import { api } from "../api";

export default function ShareToMessengerModal({ open, onClose, payload, onShared }) {
  const [threads, setThreads] = useState([]);
  const [loading, setLoading] = useState(false);
  const [query, setQuery] = useState("");
  const [sendingId, setSendingId] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setLoading(true);
    setError("");
    api
      .getThreads()
      .then((res) => {
        const list = res?.data?.results || res?.data || [];
        setThreads(Array.isArray(list) ? list : []);
      })
      .catch(() => setError("Could not load Messenger conversations."))
      .finally(() => setLoading(false));
  }, [open]);

  if (!open || !payload) return null;

  const filtered = threads.filter((t) => {
    if (!query.trim()) return true;
    const q = query.toLowerCase();
    const label = (t.title || t.recipient?.full_name || t.recipient?.username || "").toLowerCase();
    return label.includes(q);
  });

  const handleSend = async (thread) => {
    setSendingId(thread.id);
    setError("");
    try {
      await api.sendMessage(thread.id, {
        body: payload.body || payload.title || "Shared from KU Connect",
        message_type: payload.message_type || "AI_CARD",
        metadata: payload.metadata || {},
      });
      if (onShared) onShared(thread);
      onClose();
    } catch (e) {
      setError(e.message || "Failed to share card.");
    } finally {
      setSendingId(null);
    }
  };

  return (
    <div className="ku-modal-backdrop" onClick={onClose}>
      <div className="ku-modal-box" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 440 }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12 }}>
          <div>
            <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>Share to Messenger</h3>
            <p style={{ margin: "2px 0 0", fontSize: 12, color: "var(--text-muted)" }}>
              Send this verified card directly to a peer or study group.
            </p>
          </div>
          <button type="button" className="msg-icon-btn" onClick={onClose} aria-label="Close">
            <X size={16} />
          </button>
        </div>

        <div
          style={{
            padding: "9px 11px",
            borderRadius: 12,
            background: "rgba(13,148,136,0.08)",
            border: "1px solid rgba(13,148,136,0.3)",
            marginBottom: 12,
            fontSize: 12.5,
          }}
        >
          <div style={{ fontWeight: 800, color: "#0d9488", marginBottom: 3 }}>
            {payload.message_type === "QUIZ_RESULT" ? "Quiz Scorecard" : "KU AI Verified Answer"}
          </div>
          <div style={{ fontWeight: 700 }}>{payload.metadata?.title || payload.title || "Shared Card"}</div>
          {payload.metadata?.summary && (
            <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 2 }}>
              {String(payload.metadata.summary).slice(0, 140)}
            </div>
          )}
        </div>

        <div className="msg-search-wrap" style={{ marginBottom: 10 }}>
          <Search size={14} className="msg-search-icon" />
          <input
            type="text"
            className="msg-search-input"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search peers or course groups..."
          />
        </div>

        {error && (
          <div style={{ fontSize: 12, color: "var(--danger)", marginBottom: 8 }}>{error}</div>
        )}

        <div style={{ maxHeight: 260, overflowY: "auto", display: "flex", flexDirection: "column", gap: 6 }}>
          {loading && <div style={{ fontSize: 12.5, color: "var(--text-muted)", padding: 8 }}>Loading chats...</div>}
          {!loading && filtered.length === 0 && (
            <div style={{ fontSize: 12.5, color: "var(--text-muted)", padding: 8 }}>
              No Messenger chats found yet. Start a chat in Messenger first.
            </div>
          )}
          {filtered.map((t) => {
            const name =
              t.thread_type === "GROUP"
                ? t.title || "Course Group"
                : t.recipient?.full_name || t.recipient?.username || "Student";
            return (
              <div
                key={t.id}
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 10,
                  padding: "8px 10px",
                  borderRadius: 12,
                  background: "var(--bg-surface-alt)",
                  border: "1px solid var(--border-color)",
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 8, minWidth: 0 }}>
                  {t.thread_type === "GROUP" ? (
                    <Users size={16} color="var(--brand-blue)" />
                  ) : (
                    <MessageCircle size={16} color="var(--brand-emerald)" />
                  )}
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: 13, fontWeight: 700, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {name}
                    </div>
                    <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
                      {t.thread_type === "GROUP" ? "Study Group" : `@${t.recipient?.username || ""}`}
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  disabled={sendingId === t.id}
                  onClick={() => handleSend(t)}
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 5,
                    padding: "6px 12px",
                    borderRadius: 999,
                    border: "none",
                    background: "var(--brand-blue)",
                    color: "#ffffff",
                    fontSize: 12,
                    fontWeight: 700,
                    cursor: "pointer",
                    flexShrink: 0,
                  }}
                >
                  <Send size={12} /> {sendingId === t.id ? "Sending..." : "Send"}
                </button>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
