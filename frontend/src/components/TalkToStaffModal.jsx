import React, { useEffect, useState } from "react";
import { CheckCircle2, Headphones, MessageSquare, Send, X } from "lucide-react";
import { api } from "../api";

export default function TalkToStaffModal({ open, onClose, sessionId = null, defaultSubject = "", onCreated }) {
  const [tab, setTab] = useState("new"); // "new" | "my_tickets"
  const [departments, setDepartments] = useState([]);
  const [department, setDepartment] = useState("");
  const [subject, setSubject] = useState("");
  const [description, setDescription] = useState("");
  const [includeTranscript, setIncludeTranscript] = useState(Boolean(sessionId));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [createdTicket, setCreatedTicket] = useState(null);

  const [tickets, setTickets] = useState([]);
  const [selectedTicket, setSelectedTicket] = useState(null);
  const [replyText, setReplyText] = useState("");
  const [replyBusy, setReplyBusy] = useState(false);

  useEffect(() => {
    if (!open) return;
    setError("");
    setCreatedTicket(null);
    setSubject(defaultSubject || "");
    setIncludeTranscript(Boolean(sessionId));
    api.getSupportDepartments().then(setDepartments).catch(() => {});
    api.getSupportTickets().then(setTickets).catch(() => {});
  }, [open, sessionId, defaultSubject]);

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!subject.trim() || !description.trim()) return;
    setSubmitting(true);
    setError("");
    try {
      const res = await api.createSupportTicket({
        subject: subject.trim(),
        description: description.trim(),
        ...(department ? { department } : {}),
        ...(sessionId ? { session_id: sessionId, include_conversation: includeTranscript } : {}),
      });
      setCreatedTicket(res);
      setSubject("");
      setDescription("");
      api.getSupportTickets().then(setTickets).catch(() => {});
      onCreated?.(res);
    } catch (err) {
      setError(err.message || "Could not submit support ticket.");
    } finally {
      setSubmitting(false);
    }
  };

  const openTicketDetail = async (publicId) => {
    try {
      const detail = await api.getSupportTicketDetail(publicId);
      setSelectedTicket(detail);
    } catch {
      // ignore
    }
  };

  const handleReply = async (e) => {
    e.preventDefault();
    if (!selectedTicket || !replyText.trim() || replyBusy) return;
    setReplyBusy(true);
    try {
      const updated = await api.commentSupportTicket(selectedTicket.public_id, replyText.trim(), false);
      setSelectedTicket(updated);
      setReplyText("");
    } catch (err) {
      setError(err.message || "Could not send reply.");
    } finally {
      setReplyBusy(false);
    }
  };

  return (
    <div className="ku-modal-backdrop" onClick={onClose}>
      <div
        className="ku-modal-box"
        onClick={(e) => e.stopPropagation()}
        style={{ maxWidth: 580, maxHeight: "90vh", overflowY: "auto" }}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Headphones size={18} color="#4b6bfb" />
            <div>
              <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>Talk to KU Staff &amp; Support Tickets</h3>
              <p style={{ margin: "2px 0 0", fontSize: 12, color: "var(--text-muted)" }}>
                Escalate missing marks, financial clearance, or ICT issues with your AI chat transcript attached.
              </p>
            </div>
          </div>
          <button type="button" className="msg-icon-btn" onClick={onClose} aria-label="Close">
            <X size={16} />
          </button>
        </div>

        <div style={{ display: "flex", gap: 8, marginBottom: 14 }}>
          <button
            type="button"
            onClick={() => {
              setTab("new");
              setSelectedTicket(null);
            }}
            className={`ku-nav-pill ${tab === "new" ? "active" : ""}`}
            style={{ border: "1px solid var(--border-color)" }}
          >
            New Escalation Ticket
          </button>
          <button
            type="button"
            onClick={() => setTab("my_tickets")}
            className={`ku-nav-pill ${tab === "my_tickets" ? "active" : ""}`}
            style={{ border: "1px solid var(--border-color)" }}
          >
            <MessageSquare size={13} /> My Tickets ({tickets.length})
          </button>
        </div>

        {error && <div style={{ fontSize: 12.5, color: "var(--danger)", marginBottom: 10 }}>{error}</div>}

        {tab === "new" ? (
          createdTicket ? (
            <div style={{ padding: 16, borderRadius: 14, background: "rgba(16, 185, 129, 0.1)", border: "1px solid rgba(16, 185, 129, 0.35)" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 800, color: "#059669", marginBottom: 6 }}>
                <CheckCircle2 size={18} /> Ticket {createdTicket.number} Created
              </div>
              <p style={{ margin: "0 0 12px", fontSize: 13 }}>
                Routed to <strong>{createdTicket.department}</strong>. Staff replies will appear under <strong>My Tickets</strong>.
              </p>
              <button type="button" onClick={() => setTab("my_tickets")} className="ku-btn-primary">
                View My Tickets
              </button>
            </div>
          ) : (
            <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <label style={{ fontSize: 12, fontWeight: 700 }}>
                Department (leave on Auto-Route for smart routing)
                <select value={department} onChange={(e) => setDepartment(e.target.value)} className="msg-field-input" style={{ margin: "4px 0 0" }}>
                  <option value="">Auto-Route (Finance / Registry / ICT)</option>
                  {departments.map((d) => (
                    <option key={d.slug} value={d.slug}>{d.name}</option>
                  ))}
                </select>
              </label>

              <input
                type="text"
                required
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="Subject (e.g., Missing BIT 3102 exam mark or tuition clearance)"
                className="msg-field-input"
                style={{ margin: 0 }}
              />

              <textarea
                rows={4}
                required
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Describe your issue clearly (include registration number, campus, and course unit if relevant)..."
                className="msg-field-input"
                style={{ margin: 0 }}
              />

              {sessionId && (
                <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12.5, fontWeight: 600 }}>
                  <input
                    type="checkbox"
                    checked={includeTranscript}
                    onChange={(e) => setIncludeTranscript(e.target.checked)}
                  />
                  Attach full AI chatbot conversation transcript for staff context
                </label>
              )}

              <button type="submit" disabled={submitting} className="ku-btn-primary" style={{ justifyContent: "center" }}>
                <Send size={14} /> {submitting ? "Routing Ticket..." : "Submit Support Ticket"}
              </button>
            </form>
          )
        ) : selectedTicket ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div>
                <strong>{selectedTicket.number}: {selectedTicket.subject}</strong>
                <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                  {selectedTicket.department?.name || selectedTicket.department_name || "Support"} · Status: <strong>{selectedTicket.status}</strong>
                </div>
              </div>
              <button type="button" onClick={() => setSelectedTicket(null)} className="ku-nav-pill" style={{ fontSize: 12 }}>
                ← Back
              </button>
            </div>
            <div style={{ padding: 10, borderRadius: 10, background: "var(--bg-surface-alt)", fontSize: 13 }}>
              {selectedTicket.description}
            </div>
            <div style={{ maxHeight: 220, overflowY: "auto", display: "flex", flexDirection: "column", gap: 8 }}>
              {(selectedTicket.events || [])
                .filter((ev) => !ev.internal && ev.body)
                .map((ev) => (
                  <div key={ev.id} style={{ padding: "8px 10px", borderRadius: 10, border: "1px solid var(--border-color)", fontSize: 12.5 }}>
                    <div style={{ fontWeight: 700, fontSize: 11.5, color: "var(--text-muted)" }}>
                      {ev.actor_name || ev.kind} · {new Date(ev.created_at).toLocaleString()}
                    </div>
                    <div style={{ marginTop: 3 }}>{ev.body}</div>
                  </div>
                ))}
            </div>
            <form onSubmit={handleReply} style={{ display: "flex", gap: 8 }}>
              <input
                type="text"
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
                placeholder="Write a reply to staff..."
                className="msg-field-input"
                style={{ margin: 0, flex: 1 }}
              />
              <button type="submit" disabled={replyBusy || !replyText.trim()} className="ku-btn-primary">
                Reply
              </button>
            </form>
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {tickets.length === 0 ? (
              <p style={{ fontSize: 13, color: "var(--text-muted)" }}>You have no support tickets yet.</p>
            ) : (
              tickets.map((t) => (
                <button
                  key={t.public_id}
                  type="button"
                  onClick={() => openTicketDetail(t.public_id)}
                  style={{
                    textAlign: "left",
                    padding: "10px 12px",
                    borderRadius: 12,
                    background: "var(--bg-surface-alt)",
                    border: "1px solid var(--border-color)",
                    cursor: "pointer",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12.5, fontWeight: 700 }}>
                    <span>{t.number}: {t.subject}</span>
                    <span style={{ color: "#0d9488" }}>{t.status}</span>
                  </div>
                  <div style={{ fontSize: 11.5, color: "var(--text-muted)", marginTop: 2 }}>
                    {t.department_name || t.department?.name || "Support"} · {new Date(t.created_at).toLocaleDateString()}
                  </div>
                </button>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
}
