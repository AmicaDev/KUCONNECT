import React, { useEffect, useState } from "react";
import {
  Archive,
  BarChart3,
  BookOpen,
  Bot,
  CheckCircle2,
  Database,
  FileUp,
  LogOut,
  MessageSquare,
  Plus,
  RefreshCw,
  Sliders,
  Sparkles,
  Trash2,
  User,
  XCircle,
} from "lucide-react";
import { api } from "../api";

export function KnowledgeAdminWorkspace({ profile, onNavigate, onLogoutConfirmed }) {
  const [tab, setTab] = useState("docs");
  const [docs, setDocs] = useState([]);
  const [qBank, setQBank] = useState([]);
  const [aiCfg, setAiCfg] = useState(null);
  const [telemetry, setTelemetry] = useState(null);
  const [toast, setToast] = useState("");
  const [logoutConfirm, setLogoutConfirm] = useState(false);

  // Upload RAG doc form
  const [docTitle, setDocTitle] = useState("");
  const [docInst, setDocInst] = useState("UNIVERSITY");
  const [docText, setDocText] = useState("");
  const [docFile, setDocFile] = useState(null);
  const [uploading, setUploading] = useState(false);

  // Group @AI auto-reply rule form
  const [ruleKeyword, setRuleKeyword] = useState("");
  const [ruleReply, setRuleReply] = useState("");

  const notify = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3200);
  };

  const loadTab = async (t = tab) => {
    try {
      if (t === "docs") {
        setDocs((await api.knowledgeGetRagDocs()) || []);
      } else if (t === "bank") {
        setQBank((await api.knowledgeGetQuestionBank()) || []);
      } else if (t === "ai_rules") {
        setAiCfg(await api.knowledgeGetAiConfig());
      } else if (t === "telemetry") {
        setTelemetry(await api.knowledgeGetTelemetry());
      }
    } catch (err) {
      notify(err.message || "Could not load Knowledge Admin data.");
    }
  };

  useEffect(() => {
    loadTab(tab);
  }, [tab]);

  const handleUploadDoc = async (e) => {
    e.preventDefault();
    if (!docTitle.trim() && !docFile) return;
    setUploading(true);
    try {
      await api.knowledgeUploadRagDoc({
        title: docTitle.trim(),
        institution_type: docInst,
        extracted_text: docText.trim(),
        file: docFile,
      });
      setDocTitle("");
      setDocText("");
      setDocFile(null);
      notify("RAG document uploaded and indexed.");
      loadTab("docs");
    } catch (err) {
      notify(err.message || "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const navTabs = [
    { id: "docs", label: "RAG Documents", icon: <FileUp size={15} /> },
    { id: "bank", label: "AI Question Banks", icon: <BookOpen size={15} /> },
    { id: "ai_rules", label: "Citations & @AI Rules", icon: <Sliders size={15} /> },
    { id: "telemetry", label: "Tokens & Query Gaps", icon: <BarChart3 size={15} /> },
  ];

  return (
    <div className="ku-container" style={{ maxWidth: "1120px" }}>
      <div className="ku-borderless-card" style={{ marginBottom: "18px", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px" }}>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <Database size={20} color="#4b6bfb" />
            <h1 style={{ margin: 0, fontSize: "20px", fontWeight: 800 }}>Knowledge Admin Studio</h1>
          </div>
          <p style={{ margin: "4px 0 0", fontSize: "13px", color: "var(--text-muted)" }}>
            Index RAG documents, curate AI question banks, tune citations &amp; @AI group rules, and monitor token usage.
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

      {tab === "docs" && (
        <div className="admin-two-col">
          <form onSubmit={handleUploadDoc} className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
            <h2 style={{ margin: 0, fontSize: "16px" }}>Upload &amp; Index RAG Document</h2>
            <input type="text" required value={docTitle} onChange={(e) => setDocTitle(e.target.value)} placeholder="Document title (e.g., KU Tuition Circular 2026)" className="msg-field-input" />
            <select value={docInst} onChange={(e) => setDocInst(e.target.value)} className="msg-field-input">
              <option value="UNIVERSITY">University Knowledge</option>
              <option value="SECONDARY">Secondary School Knowledge</option>
            </select>
            <textarea rows={5} value={docText} onChange={(e) => setDocText(e.target.value)} placeholder="Paste full text or upload a .txt/.md/.csv file below..." className="msg-field-input" />
            <input type="file" onChange={(e) => setDocFile(e.target.files?.[0] || null)} className="msg-field-input" />
            <button type="submit" disabled={uploading} className="ku-btn-primary">
              <FileUp size={15} /> {uploading ? "Indexing..." : "Upload & Index Document"}
            </button>
          </form>

          <div className="ku-borderless-card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
              <h2 style={{ margin: 0, fontSize: "16px" }}>Indexed Documents ({docs.length})</h2>
              <button type="button" onClick={() => loadTab("docs")} className="msg-icon-btn"><RefreshCw size={15} /></button>
            </div>
            {docs.length === 0 ? (
              <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>No RAG documents uploaded yet.</p>
            ) : (
              docs.map((d) => (
                <div key={d.id} className="ku-borderless-row" style={{ marginBottom: "10px", flexDirection: "column", alignItems: "stretch" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                    <div>
                      <strong>{d.title}</strong>
                      <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                        {d.institution_type} · {d.status} · {d.chunk_count} chunks {d.is_archived ? "· ARCHIVED" : ""}
                      </div>
                    </div>
                    <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                      <button
                        type="button"
                        onClick={async () => {
                          const res = await api.knowledgeGenerateQuizBank(d.id);
                          notify(`Generated "${res.title}" (${res.question_count} Qs) for review`);
                        }}
                        className="ku-nav-pill ku-settings-nav-clean"
                        style={{ fontSize: "11.5px", padding: "5px 9px" }}
                      >
                        <Sparkles size={13} color="#4b6bfb" /> Gen 5-Q Bank
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          await api.knowledgeUpdateRagDoc(d.id, { action: "reindex" });
                          notify("Re-indexed document");
                          loadTab("docs");
                        }}
                        className="ku-nav-pill ku-settings-nav-clean"
                        style={{ fontSize: "11.5px", padding: "5px 9px" }}
                      >
                        Re-index
                      </button>
                      {!d.is_archived && (
                        <button
                          type="button"
                          onClick={async () => {
                            await api.knowledgeArchiveRagDoc(d.id);
                            notify("Document archived");
                            loadTab("docs");
                          }}
                          className="ku-nav-pill ku-settings-nav-clean"
                          style={{ fontSize: "11.5px", padding: "5px 9px", color: "var(--danger)" }}
                        >
                          <Archive size={12} /> Archive
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {tab === "bank" && (
        <div className="ku-borderless-card">
          <h2 style={{ margin: "0 0 12px", fontSize: "16px" }}>AI-Generated Question Banks ({qBank.length})</h2>
          {qBank.length === 0 ? (
            <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>No AI question banks yet. Generate one from any RAG document.</p>
          ) : (
            qBank.map((qz) => (
              <div key={qz.id} className="ku-borderless-row" style={{ marginBottom: "10px", flexWrap: "wrap" }}>
                <div>
                  <strong>{qz.course_code}: {qz.title}</strong>
                  <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                    {qz.question_count} questions · Status: <strong>{qz.review_status}</strong>
                  </div>
                </div>
                <div style={{ display: "flex", gap: "8px" }}>
                  <button
                    type="button"
                    onClick={async () => {
                      await api.knowledgeReviewQuestionBank(qz.id, "APPROVED");
                      notify("Question bank approved & published");
                      loadTab("bank");
                    }}
                    className="ku-btn-primary"
                    style={{ padding: "7px 12px", fontSize: "12px" }}
                  >
                    <CheckCircle2 size={14} /> Approve
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await api.knowledgeReviewQuestionBank(qz.id, "REJECTED");
                      notify("Question bank rejected");
                      loadTab("bank");
                    }}
                    className="ku-logout-btn-clean"
                    style={{ padding: "7px 12px", fontSize: "12px" }}
                  >
                    <XCircle size={14} /> Reject
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "ai_rules" && aiCfg && (
        <div className="admin-two-col">
          <div className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
            <h2 style={{ margin: 0, fontSize: "16px" }}>Citation &amp; Accuracy Tuning</h2>
            <label style={{ fontSize: "12.5px", fontWeight: 700 }}>
              Citation Strictness
              <select
                value={aiCfg.citation_strictness || "BALANCED"}
                onChange={(e) => setAiCfg({ ...aiCfg, citation_strictness: e.target.value })}
                className="msg-field-input"
              >
                <option value="STRICT">Strict (Verified Sources Required)</option>
                <option value="BALANCED">Balanced (KB + RAG + CS Tutor)</option>
                <option value="FLEXIBLE">Flexible (Broad Academic Assistance)</option>
              </select>
            </label>
            <label style={{ fontSize: "12.5px", fontWeight: 700 }}>
              High / Medium / Low Support Thresholds
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "8px", marginTop: "6px" }}>
                <input type="number" step="0.05" value={aiCfg.threshold_high} onChange={(e) => setAiCfg({ ...aiCfg, threshold_high: Number(e.target.value) })} className="msg-field-input" />
                <input type="number" step="0.05" value={aiCfg.threshold_medium} onChange={(e) => setAiCfg({ ...aiCfg, threshold_medium: Number(e.target.value) })} className="msg-field-input" />
                <input type="number" step="0.05" value={aiCfg.threshold_low} onChange={(e) => setAiCfg({ ...aiCfg, threshold_low: Number(e.target.value) })} className="msg-field-input" />
              </div>
            </label>
            <label className="ku-borderless-row">
              <span style={{ fontWeight: 700, fontSize: "13px" }}>Enable @kuconnectai Bot in Group Chats</span>
              <input type="checkbox" checked={Boolean(aiCfg.group_ai_enabled)} onChange={(e) => setAiCfg({ ...aiCfg, group_ai_enabled: e.target.checked })} />
            </label>
            <button
              type="button"
              onClick={async () => {
                const updated = await api.knowledgeUpdateAiConfig(aiCfg);
                setAiCfg(updated);
                notify("AI citations & group bot settings saved.");
              }}
              className="ku-btn-primary"
            >
              Save AI Behavior Settings
            </button>
          </div>

          <div className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
            <h2 style={{ margin: 0, fontSize: "16px" }}>@AI Group Auto-Reply Rules</h2>
            <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
              <input type="text" value={ruleKeyword} onChange={(e) => setRuleKeyword(e.target.value)} placeholder="Trigger keyword (e.g., deadline, exam timetable)" className="msg-field-input" style={{ margin: 0 }} />
              <input type="text" value={ruleReply} onChange={(e) => setRuleReply(e.target.value)} placeholder="Auto-reply message inside group chat" className="msg-field-input" style={{ margin: 0 }} />
              <button
                type="button"
                onClick={async () => {
                  if (!ruleKeyword.trim() || !ruleReply.trim()) return;
                  const nextRules = [...(aiCfg.group_ai_auto_reply_rules || []), { keyword: ruleKeyword.trim(), reply: ruleReply.trim(), enabled: true }];
                  const updated = await api.knowledgeUpdateAiConfig({ group_ai_auto_reply_rules: nextRules });
                  setAiCfg(updated);
                  setRuleKeyword("");
                  setRuleReply("");
                  notify("Auto-reply rule added.");
                }}
                className="ku-btn-primary"
              >
                <Plus size={14} /> Add Auto-Reply Rule
              </button>
            </div>
            {(aiCfg.group_ai_auto_reply_rules || []).map((r, i) => (
              <div key={i} className="ku-borderless-row">
                <div>
                  <strong style={{ fontSize: "13px" }}>When contains &ldquo;{r.keyword}&rdquo;</strong>
                  <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>{r.reply}</div>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    const nextRules = (aiCfg.group_ai_auto_reply_rules || []).filter((_, idx) => idx !== i);
                    const updated = await api.knowledgeUpdateAiConfig({ group_ai_auto_reply_rules: nextRules });
                    setAiCfg(updated);
                  }}
                  className="msg-icon-btn"
                  style={{ color: "var(--danger)" }}
                >
                  <Trash2 size={14} />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "telemetry" && telemetry && (
        <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          <div className="admin-stat-grid">
            {[
              { label: "Total AI Tokens", val: telemetry.tokens?.total_tokens ?? 0 },
              { label: "Prompt Tokens", val: telemetry.tokens?.prompt_tokens ?? 0 },
              { label: "Completion Tokens", val: telemetry.tokens?.completion_tokens ?? 0 },
              { label: "Processed RAG Docs", val: telemetry.rag_sync?.processed ?? 0 },
              { label: "Archived Docs", val: telemetry.rag_sync?.archived ?? 0 },
            ].map((k) => (
              <div key={k.label} className="ku-borderless-card">
                <div style={{ fontSize: "11.5px", fontWeight: 700, color: "var(--text-muted)" }}>{k.label}</div>
                <div style={{ fontSize: "24px", fontWeight: 800, marginTop: "4px" }}>{k.val}</div>
              </div>
            ))}
          </div>

          <div className="ku-borderless-card">
            <h2 style={{ margin: "0 0 12px", fontSize: "16px" }}>Unanswered Query Logs ({telemetry.unanswered_queries?.length || 0})</h2>
            {(telemetry.unanswered_queries || []).map((g) => (
              <div key={g.id} className="ku-borderless-row" style={{ marginBottom: "8px" }}>
                <span>{g.question}</span>
                <span style={{ fontSize: "12px", color: "var(--text-muted)" }}>{g.occurrences}x · {g.status}</span>
              </div>
            ))}
          </div>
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
