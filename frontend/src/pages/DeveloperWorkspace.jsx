import React, { useEffect, useState } from "react";
import {
  Activity,
  Bell,
  Bot,
  Database,
  LogOut,
  Megaphone,
  MessageSquare,
  RefreshCw,
  Shield,
  Trash2,
  User,
  UserPlus,
} from "lucide-react";
import { api } from "../api";

export function DeveloperWorkspace({ profile, onNavigate, onLogoutConfirmed }) {
  const [tab, setTab] = useState("overview");
  const [overview, setOverview] = useState(null);
  const [feedbacks, setFeedbacks] = useState([]);
  const [admins, setAdmins] = useState([]);
  const [recycle, setRecycle] = useState({ items: [], auto_purged_30d: 0, retention_days: 30 });
  const [toast, setToast] = useState("");
  const [logoutConfirm, setLogoutConfirm] = useState(false);

  // Marquee form (<= 30 words)
  const [marqueeText, setMarqueeText] = useState("");
  const [marqueeActive, setMarqueeActive] = useState(false);

  // Create Admin / KB Admin form
  const [admUsername, setAdmUsername] = useState("");
  const [admEmail, setAdmEmail] = useState("");
  const [admPassword, setAdmPassword] = useState("");
  const [admFirst, setAdmFirst] = useState("");
  const [admLast, setAdmLast] = useState("");
  const [admRole, setAdmRole] = useState("KNOWLEDGE_ADMIN");

  // Developer broadcast notification form
  const [notifTitle, setNotifTitle] = useState("");
  const [notifMsg, setNotifMsg] = useState("");
  const [notifTarget, setNotifTarget] = useState("all");

  const notify = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3500);
  };

  const loadTab = async (t = tab) => {
    try {
      if (t === "overview") {
        const ov = await api.developerGetOverview();
        setOverview(ov);
        setMarqueeText(ov?.marquee?.text || "");
        setMarqueeActive(Boolean(ov?.marquee?.active));
      } else if (t === "feedbacks") {
        setFeedbacks((await api.developerGetFeedbacks()) || []);
      } else if (t === "admins") {
        setAdmins((await api.developerGetAdmins()) || []);
      } else if (t === "recycle") {
        setRecycle((await api.developerGetRecycle()) || { items: [], auto_purged_30d: 0, retention_days: 30 });
      }
    } catch (err) {
      notify(err.message || "Could not load Developer telemetry.");
    }
  };

  useEffect(() => {
    loadTab(tab);
  }, [tab]);

  const marqueeWords = marqueeText.trim() ? marqueeText.trim().split(/\s+/).length : 0;

  const navTabs = [
    { id: "overview", label: "System & Marquee", icon: <Activity size={15} /> },
    { id: "feedbacks", label: "User Feedbacks", icon: <MessageSquare size={15} /> },
    { id: "admins", label: "Admins & KB Admins", icon: <Shield size={15} /> },
    { id: "recycle", label: "Recycle Container (30d)", icon: <Trash2 size={15} /> },
    { id: "notify", label: "Broadcast Alert", icon: <Bell size={15} /> },
  ];

  return (
    <div className="ku-container" style={{ maxWidth: "1140px" }}>
      <div className="ku-borderless-card" style={{ marginBottom: "18px", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px" }}>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <Activity size={20} color="#0d9488" />
            <h1 style={{ margin: 0, fontSize: "20px", fontWeight: 800 }}>Developer Console</h1>
          </div>
          <p style={{ margin: "4px 0 0", fontSize: "13px", color: "var(--text-muted)" }}>
            Monitor API &amp; database performance, review user feedback, manage Admins/KB Admins, clear cache safely, manage the 30-day Recycle Container, and broadcast top marquee updates.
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
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`ku-nav-pill ku-settings-nav-clean ${tab === t.id ? "active" : ""}`}
          >
            {t.icon} {t.label}
          </button>
        ))}
      </div>

      {tab === "overview" && overview && (
        <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          <div className="admin-stat-grid">
            {[
              { label: "Database Status", val: (overview.health?.database || "unknown").toUpperCase() },
              { label: "Cache Status", val: (overview.health?.cache || "unknown").toUpperCase() },
              { label: "Avg API Latency", val: `${overview.api_performance?.avg_latency_ms ?? 0} ms` },
              { label: "AI Calls / Errors", val: `${overview.api_performance?.total_ai_calls ?? 0} / ${overview.api_performance?.failed_ai_calls ?? 0}` },
              { label: "Total Users", val: overview.totals?.users ?? 0 },
              { label: "Open User Feedbacks", val: overview.totals?.open_feedbacks ?? 0 },
            ].map((k) => (
              <div key={k.label} className="ku-borderless-card">
                <div style={{ fontSize: "11.5px", fontWeight: 700, color: "var(--text-muted)" }}>{k.label}</div>
                <div style={{ fontSize: "22px", fontWeight: 800, marginTop: "4px", color: "#0d9488" }}>{k.val}</div>
              </div>
            ))}
          </div>

          <div className="admin-two-col">
            <div className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              <h2 style={{ margin: 0, fontSize: "16px", display: "flex", alignItems: "center", gap: "7px" }}>
                <Megaphone size={16} color="#4b6bfb" /> Running Top Marquee Banner (Max 30 Words)
              </h2>
              <textarea
                rows={3}
                value={marqueeText}
                onChange={(e) => setMarqueeText(e.target.value)}
                placeholder="e.g., KU Connect is currently being upgraded with faster AI tutoring and Messenger features. Report feedback via the menu!"
                className="msg-field-input"
                style={{ margin: 0 }}
              />
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: "12px", color: marqueeWords > 30 ? "var(--danger)" : "var(--text-muted)" }}>
                <label style={{ display: "inline-flex", alignItems: "center", gap: "6px", fontWeight: 700 }}>
                  <input type="checkbox" checked={marqueeActive} onChange={(e) => setMarqueeActive(e.target.checked)} />
                  Display running marquee on top for all users
                </label>
                <strong>{marqueeWords} / 30 words</strong>
              </div>
              <button
                type="button"
                disabled={marqueeWords > 30}
                onClick={async () => {
                  try {
                    await api.developerUpdateMarquee({ marquee_text: marqueeText.trim(), marquee_active: marqueeActive });
                    notify("Top marquee banner updated.");
                  } catch (err) {
                    notify(err.message || "Could not update marquee.");
                  }
                }}
                className="ku-btn-primary"
              >
                Save Marquee Announcement
              </button>
            </div>

            <div className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              <h2 style={{ margin: 0, fontSize: "16px", display: "flex", alignItems: "center", gap: "7px" }}>
                <Database size={16} color="#059669" /> Cache &amp; Database Maintenance
              </h2>
              <p style={{ margin: 0, fontSize: "13px", color: "var(--text-muted)" }}>
                Clearing the application cache immediately refreshes cached AI responses, presence, and throttles without touching or affecting any PostgreSQL database tables.
              </p>
              <button
                type="button"
                onClick={async () => {
                  const res = await api.developerClearCache();
                  notify(`Cache cleared safely! Database status: ${res.database}`);
                  loadTab("overview");
                }}
                className="ku-btn-primary"
                style={{ background: "#0d9488" }}
              >
                <RefreshCw size={14} /> Clear Application Cache Safely
              </button>
            </div>
          </div>
        </div>
      )}

      {tab === "feedbacks" && (
        <div className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <h2 style={{ margin: 0, fontSize: "16px" }}>User Reviews &amp; Feedback ({feedbacks.length})</h2>
            <button type="button" onClick={() => loadTab("feedbacks")} className="msg-icon-btn"><RefreshCw size={15} /></button>
          </div>
          {feedbacks.length === 0 ? (
            <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>No user feedback submitted yet.</p>
          ) : (
            feedbacks.map((f) => (
              <div key={f.id} className="ku-borderless-row" style={{ flexDirection: "column", alignItems: "stretch", gap: "6px" }}>
                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "8px" }}>
                  <div>
                    <strong>@{f.username}</strong> ({f.display_name}) ·{" "}
                    <span style={{ color: "#4b6bfb", fontWeight: 700 }}>{f.category.replace("_", " ")}</span>
                  </div>
                  <div style={{ display: "flex", gap: "6px" }}>
                    {["REVIEWED", "RESOLVED"].map((st) => (
                      <button
                        key={st}
                        type="button"
                        onClick={async () => {
                          await api.developerUpdateFeedback(f.id, { status: st });
                          notify(`Feedback marked ${st}`);
                          loadTab("feedbacks");
                        }}
                        className="ku-nav-pill ku-settings-nav-clean"
                        style={{ fontSize: "11px", padding: "3px 8px" }}
                      >
                        Mark {st}
                      </button>
                    ))}
                  </div>
                </div>
                <div style={{ fontSize: "13px" }}>{f.message}</div>
                <div style={{ fontSize: "11px", color: "var(--text-muted)" }}>
                  Status: <strong>{f.status}</strong> · {new Date(f.created_at).toLocaleString()}
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "admins" && (
        <div className="admin-two-col">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await api.developerCreateAdmin({
                  username: admUsername.trim(),
                  email: admEmail.trim(),
                  password: admPassword,
                  first_name: admFirst.trim(),
                  last_name: admLast.trim(),
                  role: admRole,
                });
                setAdmUsername("");
                setAdmEmail("");
                setAdmPassword("");
                setAdmFirst("");
                setAdmLast("");
                notify(`Created ${admRole} account.`);
                loadTab("admins");
              } catch (err) {
                notify(err.message || "Could not create admin account.");
              }
            }}
            className="ku-borderless-card"
            style={{ display: "flex", flexDirection: "column", gap: "8px" }}
          >
            <h2 style={{ margin: 0, fontSize: "16px", display: "flex", alignItems: "center", gap: "7px" }}>
              <UserPlus size={16} color="#4b6bfb" /> Create Admin / Knowledge Admin
            </h2>
            <input type="text" required value={admUsername} onChange={(e) => setAdmUsername(e.target.value)} placeholder="Username" className="msg-field-input" style={{ margin: 0 }} />
            <input type="email" required value={admEmail} onChange={(e) => setAdmEmail(e.target.value)} placeholder="Email" className="msg-field-input" style={{ margin: 0 }} />
            <input type="password" required minLength={8} value={admPassword} onChange={(e) => setAdmPassword(e.target.value)} placeholder="Password (8+ chars)" className="msg-field-input" style={{ margin: 0 }} />
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" }}>
              <input type="text" value={admFirst} onChange={(e) => setAdmFirst(e.target.value)} placeholder="First Name" className="msg-field-input" style={{ margin: 0 }} />
              <input type="text" value={admLast} onChange={(e) => setAdmLast(e.target.value)} placeholder="Last Name" className="msg-field-input" style={{ margin: 0 }} />
            </div>
            <select value={admRole} onChange={(e) => setAdmRole(e.target.value)} className="msg-field-input" style={{ margin: 0 }}>
              <option value="ADMIN">Administrator</option>
              <option value="KNOWLEDGE_ADMIN">Knowledge Base Admin</option>
              <option value="MODERATOR">Moderator</option>
            </select>
            <button type="submit" className="ku-btn-primary">Create Account</button>
          </form>

          <div className="ku-borderless-card">
            <h2 style={{ margin: "0 0 10px", fontSize: "16px" }}>Existing Admins &amp; KB Admins ({admins.length})</h2>
            {admins.map((a) => (
              <div key={a.id} className="ku-borderless-row" style={{ marginBottom: "8px" }}>
                <div>
                  <strong>{a.display_name} (@{a.username})</strong>
                  <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                    {a.role} · {a.is_active ? "Active" : "Suspended"}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await api.developerUpdateAdmin(a.id, { is_active: !a.is_active });
                    notify(a.is_active ? "Account suspended" : "Account reactivated");
                    loadTab("admins");
                  }}
                  className="ku-nav-pill ku-settings-nav-clean"
                  style={{ fontSize: "11.5px", padding: "4px 9px" }}
                >
                  {a.is_active ? "Suspend" : "Activate"}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "recycle" && (
        <div className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px" }}>
            <div>
              <h2 style={{ margin: 0, fontSize: "16px" }}>Recycle Container ({recycle.items?.length || 0} items)</h2>
              <p style={{ margin: "2px 0 0", fontSize: "12px", color: "var(--text-muted)" }}>
                Deleted chats, images, and videos are held here and automatically erased after 30 days (auto-purged now: {recycle.auto_purged_30d || 0}).
              </p>
            </div>
            <button type="button" onClick={() => loadTab("recycle")} className="msg-icon-btn"><RefreshCw size={15} /></button>
          </div>
          {(recycle.items || []).length === 0 ? (
            <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>Recycle Container is clean.</p>
          ) : (
            recycle.items.map((item) => (
              <div key={`${item.kind}-${item.id}`} className="ku-borderless-row">
                <div>
                  <strong>[{item.media_type}] {item.title}</strong>
                  <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                    Owner: @{item.owner} · Deleted {new Date(item.deleted_at).toLocaleString()}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await api.developerPurgeRecycle(item.kind, item.id);
                    notify("Permanently erased from Recycle Container");
                    loadTab("recycle");
                  }}
                  className="ku-logout-btn-clean"
                  style={{ padding: "5px 10px", fontSize: "12px" }}
                >
                  <Trash2 size={13} /> Erase Permanently
                </button>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "notify" && (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!notifTitle.trim() || !notifMsg.trim()) return;
            try {
              const res = await api.adminSendNotification({
                title: notifTitle.trim(),
                message: notifMsg.trim(),
                target: notifTarget,
                category: "SYSTEM_UPGRADE",
              });
              setNotifTitle("");
              setNotifMsg("");
              notify(`Notification sent to ${res.sent_count} user(s).`);
            } catch (err) {
              notify(err.message || "Could not send notification.");
            }
          }}
          className="ku-borderless-card"
          style={{ maxWidth: "560px", display: "flex", flexDirection: "column", gap: "10px" }}
        >
          <h2 style={{ margin: 0, fontSize: "16px" }}>Send Developer Notification to System Users</h2>
          <input type="text" required value={notifTitle} onChange={(e) => setNotifTitle(e.target.value)} placeholder="Notification Title" className="msg-field-input" style={{ margin: 0 }} />
          <select value={notifTarget} onChange={(e) => setNotifTarget(e.target.value)} className="msg-field-input" style={{ margin: 0 }}>
            <option value="all">All Registered Users</option>
            <option value="students">Students Only</option>
          </select>
          <textarea rows={4} required value={notifMsg} onChange={(e) => setNotifMsg(e.target.value)} placeholder="Write system update or maintenance message..." className="msg-field-input" style={{ margin: 0 }} />
          <button type="submit" className="ku-btn-primary">
            <Bell size={14} /> Broadcast Notification
          </button>
        </form>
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
