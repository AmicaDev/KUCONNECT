import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  ClipboardList,
  Flag,
  Lock,
  LogOut,
  MessageSquare,
  ShieldAlert,
  Trash2,
  User,
  VolumeX,
} from "lucide-react";
import { api } from "../api";

export function ModeratorWorkspace({ profile, onNavigate, onLogoutConfirmed }) {
  const [tab, setTab] = useState("ai_flags");
  const [aiFlags, setAiFlags] = useState([]);
  const [proctoring, setProctoring] = useState([]);
  const [reports, setReports] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [toast, setToast] = useState("");
  const [logoutConfirm, setLogoutConfirm] = useState(false);

  const notify = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3200);
  };

  const loadTab = async (t = tab) => {
    try {
      if (t === "ai_flags") {
        setAiFlags((await api.modGetAiFlags()) || []);
      } else if (t === "proctoring") {
        setProctoring((await api.modGetProctoring()) || []);
      } else if (t === "reports") {
        setReports((await api.modGetMessageReports()) || []);
      } else if (t === "logs") {
        const res = await api.modGetAuditLogs();
        setAuditLogs(Array.isArray(res) ? res : res?.results || []);
      }
    } catch (err) {
      notify(err.message || "Could not load moderation queue.");
    }
  };

  useEffect(() => {
    loadTab(tab);
  }, [tab]);

  const navTabs = [
    { id: "ai_flags", label: "Flagged AI Responses", icon: <Bot size={15} /> },
    { id: "proctoring", label: "Quiz Proctoring Alerts", icon: <AlertTriangle size={15} /> },
    { id: "reports", label: "Reported Messages", icon: <Flag size={15} /> },
    { id: "logs", label: "Trust & Safety Audit Logs", icon: <ClipboardList size={15} /> },
  ];

  return (
    <div className="ku-container" style={{ maxWidth: "1120px" }}>
      <div className="ku-borderless-card" style={{ marginBottom: "18px", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px" }}>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <ShieldAlert size={20} color="#f59e0b" />
            <h1 style={{ margin: 0, fontSize: "20px", fontWeight: 800 }}>Trust &amp; Safety Moderator Desk</h1>
          </div>
          <p style={{ margin: "4px 0 0", fontSize: "13px", color: "var(--text-muted)" }}>
            Review flagged AI hallucinations, quiz proctoring alerts, reported messages, mute/lock actions, and escalate severe violations.
          </p>
        </div>

        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <button type="button" onClick={() => onNavigate("/chatbot")} className="ku-nav-pill ku-settings-nav-clean">
            <Bot size={15} /> AI Chatbot
          </button>
          <button type="button" onClick={() => onNavigate("/messages")} className="ku-nav-pill ku-settings-nav-clean">
            <MessageSquare size={15} /> Messenger
          </button>
          <button type="button" onClick={() => onNavigate("/profile")} className="ku-nav-pill ku-settings-nav-clean">
            <User size={15} /> {profile?.username}
          </button>
          <button type="button" onClick={() => setLogoutConfirm(true)} className="ku-logout-btn-clean">
            <LogOut size={15} /> Log Out
          </button>
        </div>
      </div>

      <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", marginBottom: "18px" }}>
        {navTabs.map((t) => (
          <button key={t.id} type="button" onClick={() => setTab(t.id)} className={`ku-nav-pill ku-settings-nav-clean ${tab === t.id ? "active" : ""}`}>
            {t.icon} {t.label}
          </button>
        ))}
      </div>

      {tab === "ai_flags" && (
        <div className="ku-borderless-card">
          <h2 style={{ margin: "0 0 12px", fontSize: "16px" }}>Flagged AI Responses ({aiFlags.length})</h2>
          {aiFlags.length === 0 ? (
            <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>No flagged AI responses pending.</p>
          ) : (
            aiFlags.map((f) => (
              <div key={f.id} className="ku-borderless-row" style={{ marginBottom: "10px", flexWrap: "wrap" }}>
                <div style={{ flex: 1, minWidth: "240px" }}>
                  <strong>{f.category} · {f.status}</strong>
                  <div style={{ fontSize: "12px", color: "var(--text-muted)", margin: "2px 0" }}>
                    Reported by @{f.reporter} · {f.details}
                  </div>
                  <div style={{ fontSize: "12.5px" }}>{f.ai_response_excerpt}</div>
                </div>
                <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                  <button type="button" onClick={async () => { await api.modUpdateAiFlag(f.id, { status: "CONFIRMED" }); notify("Flag confirmed"); loadTab("ai_flags"); }} className="ku-btn-primary" style={{ padding: "6px 11px", fontSize: "12px" }}>
                    <CheckCircle2 size={13} /> Confirm
                  </button>
                  <button type="button" onClick={async () => { await api.modUpdateAiFlag(f.id, { status: "DISMISSED" }); notify("Flag dismissed"); loadTab("ai_flags"); }} className="ku-nav-pill ku-settings-nav-clean" style={{ fontSize: "12px" }}>
                    Dismiss
                  </button>
                  <button type="button" onClick={async () => { await api.modUpdateAiFlag(f.id, { status: "ESCALATED", moderator_notes: "Escalated to Super Admin" }); notify("Escalated to Super Admin"); loadTab("ai_flags"); }} className="ku-logout-btn-clean" style={{ padding: "6px 11px", fontSize: "12px" }}>
                    Escalate
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "proctoring" && (
        <div className="ku-borderless-card">
          <h2 style={{ margin: "0 0 12px", fontSize: "16px" }}>Proctoring &amp; Cheating Alerts ({proctoring.length})</h2>
          {proctoring.length === 0 ? (
            <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>No proctoring alerts found.</p>
          ) : (
            proctoring.map((att) => (
              <div key={att.id} className="ku-borderless-row" style={{ marginBottom: "10px", flexWrap: "wrap" }}>
                <div>
                  <strong>@{att.username} · {att.course_code}: {att.quiz_title}</strong>
                  <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                    Score {att.score}/{att.total} · {att.tab_switches} tab switches · {att.duration_seconds}s · <strong>{att.proctor_status}</strong>
                  </div>
                  {att.proctor_notes && <div style={{ fontSize: "12px", color: "var(--danger)" }}>{att.proctor_notes}</div>}
                </div>
                <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                  <button type="button" onClick={async () => { await api.modUpdateProctoring(att.id, { proctor_status: "FLAGGED" }); notify("Attempt flagged"); loadTab("proctoring"); }} className="ku-logout-btn-clean" style={{ padding: "6px 11px", fontSize: "12px" }}>
                    Flag Violation
                  </button>
                  <button type="button" onClick={async () => { await api.modUpdateProctoring(att.id, { proctor_status: "CLEARED" }); notify("Attempt cleared"); loadTab("proctoring"); }} className="ku-nav-pill ku-settings-nav-clean" style={{ fontSize: "12px" }}>
                    Clear
                  </button>
                  <button type="button" onClick={async () => { await api.modUpdateProctoring(att.id, { proctor_status: "ESCALATED" }); notify("Escalated to Super Admin"); loadTab("proctoring"); }} className="ku-btn-primary" style={{ background: "#d97706", padding: "6px 11px", fontSize: "12px" }}>
                    Escalate
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "reports" && (
        <div className="ku-borderless-card">
          <h2 style={{ margin: "0 0 12px", fontSize: "16px" }}>Reported Messages ({reports.length})</h2>
          {reports.length === 0 ? (
            <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>No message reports yet.</p>
          ) : (
            reports.map((r) => (
              <div key={r.id} className="ku-borderless-row" style={{ marginBottom: "10px", flexWrap: "wrap" }}>
                <div style={{ flex: 1, minWidth: "240px" }}>
                  <strong>{r.reason} · {r.status}</strong>
                  <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                    Thread: {r.thread_title} {r.thread_locked ? "(LOCKED)" : ""} · Against @{r.reported_username}
                  </div>
                  <div style={{ fontSize: "12.5px" }}>{r.message_body}</div>
                </div>
                <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                  {r.reported_user_id && (
                    <button type="button" onClick={async () => { await api.modUserAction(r.reported_user_id, "mute", 24, r.reason); notify(`Muted @${r.reported_username} for 24h`); }} className="ku-nav-pill ku-settings-nav-clean" style={{ fontSize: "12px" }}>
                      <VolumeX size={13} /> Mute 24h
                    </button>
                  )}
                  <button type="button" onClick={async () => { await api.modThreadAction(r.thread_id, r.thread_locked ? "unlock" : "lock"); notify("Updated thread lock"); loadTab("reports"); }} className="ku-nav-pill ku-settings-nav-clean" style={{ fontSize: "12px" }}>
                    <Lock size={13} /> {r.thread_locked ? "Unlock" : "Lock Thread"}
                  </button>
                  <button type="button" onClick={async () => { await api.modThreadAction(r.thread_id, "delete"); notify("Thread deleted"); loadTab("reports"); }} className="ku-logout-btn-clean" style={{ padding: "6px 10px", fontSize: "12px" }}>
                    <Trash2 size={13} /> Delete
                  </button>
                  <button type="button" onClick={async () => { await api.modUpdateMessageReport(r.id, { status: "ESCALATED" }); notify("Escalated to Super Admin"); loadTab("reports"); }} className="ku-btn-primary" style={{ background: "#d97706", padding: "6px 10px", fontSize: "12px" }}>
                    Escalate
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "logs" && (
        <div className="ku-borderless-card" style={{ overflowX: "auto" }}>
          <h2 style={{ margin: "0 0 12px", fontSize: "16px" }}>Trust &amp; Safety Audit Logs ({auditLogs.length})</h2>
          <table className="admin-table">
            <thead>
              <tr>
                <th>Action</th>
                <th>Actor</th>
                <th>Target</th>
                <th>Reason</th>
                <th>Time</th>
              </tr>
            </thead>
            <tbody>
              {auditLogs.map((log) => (
                <tr key={log.id}>
                  <td><strong>{log.action}</strong></td>
                  <td>{log.actor_username}</td>
                  <td>{log.object_type} #{log.object_id}</td>
                  <td>{log.reason || "—"}</td>
                  <td>{new Date(log.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {logoutConfirm && (
        <div className="ku-modal-backdrop">
          <div className="ku-modal-box" style={{ maxWidth: "380px" }}>
            <h4 style={{ margin: "0 0 8px" }}>Log Out</h4>
            <p style={{ margin: "0 0 16px", fontSize: "13px", color: "var(--text-muted)" }}>Do you wish to log out of KUCONNECT?</p>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
              <button type="button" onClick={() => setLogoutConfirm(false)} className="ku-nav-pill ku-settings-nav-clean">Cancel</button>
              <button type="button" onClick={onLogoutConfirmed} className="ku-logout-btn-clean">Yes, Log Out</button>
            </div>
          </div>
        </div>
      )}

      {toast && <div className="msg-toast">{toast}</div>}
    </div>
  );
}
