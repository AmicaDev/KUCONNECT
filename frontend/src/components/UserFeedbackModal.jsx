import React, { useState } from "react";
import { CheckCircle2, MessageSquarePlus, Send, X } from "lucide-react";
import { api } from "../api";

export default function UserFeedbackModal({ open, onClose, onSubmitted }) {
  const [category, setCategory] = useState("TECHNICAL");
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [doneMsg, setDoneMsg] = useState("");

  if (!open) return null;

  const words = message.trim() ? message.trim().split(/\s+/).length : 0;
  const overLimit = words > 200;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!message.trim() || overLimit || submitting) return;
    setSubmitting(true);
    setError("");
    try {
      await api.submitSystemFeedback(category, message.trim());
      setDoneMsg("Your feedback has been forwarded to the Developer to help improve system performance.");
      setMessage("");
      onSubmitted?.();
    } catch (err) {
      setError(err.message || "Could not submit feedback right now.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="ku-modal-backdrop" onClick={onClose}>
      <div className="ku-modal-box" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 460 }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <MessageSquarePlus size={18} color="#4b6bfb" />
            <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>Review &amp; Feedback</h3>
          </div>
          <button type="button" className="msg-icon-btn" onClick={onClose} aria-label="Close">
            <X size={16} />
          </button>
        </div>

        {doneMsg ? (
          <div style={{ padding: 14, borderRadius: 12, background: "rgba(16,185,129,0.12)", border: "1px solid rgba(16,185,129,0.35)" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 800, color: "#059669", marginBottom: 6 }}>
              <CheckCircle2 size={18} /> Feedback Sent
            </div>
            <p style={{ margin: "0 0 12px", fontSize: 13 }}>{doneMsg}</p>
            <button
              type="button"
              onClick={() => {
                setDoneMsg("");
                onClose();
              }}
              className="ku-btn-primary"
            >
              Done
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <label style={{ fontSize: 12, fontWeight: 700 }}>
              Feedback Category
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="msg-field-input"
                style={{ margin: "4px 0 0" }}
              >
                <option value="TECHNICAL">Technical</option>
                <option value="FUNCTIONALITY">Functionality</option>
                <option value="USER_FRIENDLY">User Friendly</option>
              </select>
            </label>

            <div>
              <textarea
                rows={5}
                required
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="Share your review, bug report, or suggestion (max 200 words)..."
                className="msg-field-input"
                style={{ margin: 0 }}
              />
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11.5, marginTop: 4, color: overLimit ? "var(--danger)" : "var(--text-muted)" }}>
                <span>Forwarded directly to the Developer team.</span>
                <strong>{words} / 200 words</strong>
              </div>
            </div>

            {error && <div style={{ fontSize: 12, color: "var(--danger)" }}>{error}</div>}

            <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
              <button type="button" onClick={onClose} className="ku-nav-pill">Cancel</button>
              <button type="submit" disabled={submitting || !message.trim() || overLimit} className="ku-btn-primary">
                <Send size={14} /> {submitting ? "Sending..." : "Submit Feedback"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
