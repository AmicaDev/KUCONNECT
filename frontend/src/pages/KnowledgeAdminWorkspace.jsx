import React, { useEffect, useState } from "react";
import {
  Archive,
  BarChart3,
  BookOpen,
  Bot,
  CheckCircle2,
  Database,
  FileUp,
  FlaskConical,
  History,
  Layers,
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
  const [clusters, setClusters] = useState([]);
  const [promoteAnswers, setPromoteAnswers] = useState({});
  const [analytics, setAnalytics] = useState(null);
  const [sandboxDocId, setSandboxDocId] = useState("");
  const [sandboxDraftText, setSandboxDraftText] = useState("");
  const [sandboxQuestion, setSandboxQuestion] = useState("");
  const [sandboxResult, setSandboxResult] = useState(null);
  const [sandboxBusy, setSandboxBusy] = useState(false);
  const [toast, setToast] = useState("");
  const [logoutConfirm, setLogoutConfirm] = useState(false);

  // Upload RAG doc form
  const [docTitle, setDocTitle] = useState("");
  const [docInst, setDocInst] = useState("UNIVERSITY");
  const [docCampus, setDocCampus] = useState("ALL");
  const [docCategory, setDocCategory] = useState("Policy");
  const [docApproval, setDocApproval] = useState("APPROVED");
  const [docEffective, setDocEffective] = useState("");
  const [docValidUntil, setDocValidUntil] = useState("");
  const [docDeptScope, setDocDeptScope] = useState("");
  const [docNotifyStudents, setDocNotifyStudents] = useState(true);
  const [docText, setDocText] = useState("");
  const [docFile, setDocFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [reindexingAll, setReindexingAll] = useState(false);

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
      } else if (t === "clusters") {
        const res = await api.knowledgeGetUnansweredClusters();
        setClusters(res?.clusters || []);
      } else if (t === "sandbox") {
        setDocs((await api.knowledgeGetRagDocs()) || []);
      } else if (t === "analytics") {
        setAnalytics(await api.knowledgeGetAnalytics());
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
      const uploaded = await api.knowledgeUploadRagDoc({
        title: docTitle.trim(),
        institution_type: docInst,
        campus: docCampus,
        category_name: docCategory,
        approval_status: docApproval,
        effective_from: docEffective || undefined,
        valid_until: docValidUntil || undefined,
        department_scope: docDeptScope.trim(),
        notify_students: docNotifyStudents,
        extracted_text: docText.trim(),
        file: docFile,
      });
      setDocTitle("");
      setDocText("");
      setDocEffective("");
      setDocValidUntil("");
      setDocDeptScope("");
      setDocFile(null);
      if (uploaded?.status === "FAILED") {
        notify(`Uploaded with error: ${uploaded.error_message || "No extractable text found in PDF."}`);
      } else {
        notify(
          `Digested & indexed (${uploaded?.page_count || 1} page(s), ${uploaded?.chunk_count || 1} chunk(s)).`
        );
      }
      loadTab("docs");
    } catch (err) {
      notify(err.message || "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const navTabs = [
    { id: "docs", label: "RAG Docs & Versions", icon: <FileUp size={15} /> },
    { id: "clusters", label: "Query Clusters & FAQ", icon: <Layers size={15} /> },
    { id: "sandbox", label: "Bot Sandbox", icon: <FlaskConical size={15} /> },
    { id: "analytics", label: "Deflection Analytics", icon: <BarChart3 size={15} /> },
    { id: "bank", label: "AI Question Banks", icon: <BookOpen size={15} /> },
    { id: "ai_rules", label: "Citations & @AI Rules", icon: <Sliders size={15} /> },
    { id: "telemetry", label: "Tokens & Logs", icon: <Database size={15} /> },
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
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" }}>
              <select value={docInst} onChange={(e) => setDocInst(e.target.value)} className="msg-field-input" style={{ margin: 0 }}>
                <option value="UNIVERSITY">University Knowledge</option>
                <option value="SECONDARY">Secondary School Knowledge</option>
              </select>
              <select value={docCampus} onChange={(e) => setDocCampus(e.target.value)} className="msg-field-input" style={{ margin: 0 }}>
                <option value="ALL">All Campuses (ALL)</option>
                <option value="Ggaba">Ggaba Main Campus</option>
                <option value="Luwero">Luwero Campus</option>
                <option value="Jinja">Jinja Campus</option>
                <option value="Masaka">Masaka Campus</option>
                <option value="Mutundwe">Mutundwe Campus</option>
              </select>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" }}>
              <select value={docCategory} onChange={(e) => setDocCategory(e.target.value)} className="msg-field-input" style={{ margin: 0 }}>
                <option value="Policy">Policy / Handbook</option>
                <option value="Fees">Tuition &amp; Fee Structure</option>
                <option value="Timetable">Academic / Exam Timetable</option>
                <option value="Circular">Senate / Admin Circular</option>
                <option value="Lecture Notes">Lecture Notes</option>
                <option value="General">General Knowledge</option>
              </select>
              <select value={docApproval} onChange={(e) => setDocApproval(e.target.value)} className="msg-field-input" style={{ margin: 0 }}>
                <option value="APPROVED">Approved &amp; Live</option>
                <option value="PENDING_APPROVAL">Pending Approval</option>
                <option value="DRAFT">Draft (Sandbox Only)</option>
              </select>
            </div>
            <input
              type="text"
              value={docDeptScope}
              onChange={(e) => setDocDeptScope(e.target.value)}
              placeholder="Dept scope (e.g. Finance, Registry, CS)"
              className="msg-field-input"
              style={{ margin: 0 }}
            />
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" }}>
              <label style={{ fontSize: "11px", fontWeight: 700, color: "var(--text-muted)" }}>
                Effective From
                <input type="date" value={docEffective} onChange={(e) => setDocEffective(e.target.value)} className="msg-field-input" style={{ margin: "3px 0 0" }} />
              </label>
              <label style={{ fontSize: "11px", fontWeight: 700, color: "var(--text-muted)" }}>
                Valid Until (Auto-Archives)
                <input type="date" value={docValidUntil} onChange={(e) => setDocValidUntil(e.target.value)} className="msg-field-input" style={{ margin: "3px 0 0" }} />
              </label>
            </div>
            <textarea rows={4} value={docText} onChange={(e) => setDocText(e.target.value)} placeholder="Optional plain text, or upload a .pdf / .txt / .md / .csv file below (PDF tables & prose are auto-extracted)..." className="msg-field-input" />
            <input
              type="file"
              accept=".pdf,.txt,.md,.csv"
              onChange={(e) => {
                const picked = e.target.files?.[0] || null;
                setDocFile(picked);
                if (picked && !docTitle.trim()) {
                  setDocTitle(picked.name.replace(/\.[^.]+$/, ""));
                }
              }}
              className="msg-field-input"
            />
            <label style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "12px", fontWeight: 600 }}>
              <input type="checkbox" checked={docNotifyStudents} onChange={(e) => setDocNotifyStudents(e.target.checked)} />
              Notify students when activated in AI
            </label>
            <button type="submit" disabled={uploading} className="ku-btn-primary">
              <FileUp size={15} /> {uploading ? "Indexing..." : "Upload & Index Document"}
            </button>
          </form>

          <div className="ku-borderless-card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", marginBottom: "12px", flexWrap: "wrap" }}>
              <h2 style={{ margin: 0, fontSize: "16px" }}>Indexed Documents ({docs.length})</h2>
              <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                <button
                  type="button"
                  disabled={reindexingAll}
                  onClick={async () => {
                    setReindexingAll(true);
                    try {
                      const res = await api.knowledgeReindexAllRagDocs();
                      notify(`Re-digested ${res.total}: ${res.ready} ready, ${res.failed} failed`);
                      loadTab("docs");
                    } catch (err) {
                      notify(err.message || "Re-digest failed.");
                    } finally {
                      setReindexingAll(false);
                    }
                  }}
                  className="ku-nav-pill ku-settings-nav-clean"
                  style={{ fontSize: "11.5px", padding: "5px 10px" }}
                >
                  <RefreshCw size={13} /> {reindexingAll ? "Digesting..." : "Re-digest All PDFs"}
                </button>
                <button type="button" onClick={() => loadTab("docs")} className="msg-icon-btn"><RefreshCw size={15} /></button>
              </div>
            </div>
            {docs.length === 0 ? (
              <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>No RAG documents uploaded yet.</p>
            ) : (
              docs.map((d) => {
                const isFailed = d.status === "FAILED";
                const isReady = d.status === "READY" || d.status === "PROCESSED";
                return (
                <div key={d.id} className="ku-borderless-row" style={{ marginBottom: "10px", flexDirection: "column", alignItems: "stretch" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                    <div>
                      <strong>{d.title}</strong>{" "}
                      <span style={{ fontSize: "11px", fontWeight: 700, color: "#0d9488" }}>v{d.version || 1}</span>{" "}
                      <span
                        style={{
                          fontSize: "10.5px",
                          fontWeight: 700,
                          padding: "2px 7px",
                          borderRadius: "999px",
                          background: isFailed ? "rgba(220,38,38,0.14)" : isReady ? "rgba(16,185,129,0.14)" : "rgba(100,116,139,0.14)",
                          color: isFailed ? "#dc2626" : isReady ? "#059669" : "var(--text-muted)",
                        }}
                      >
                        {d.status}
                      </span>
                      <div style={{ fontSize: "11.5px", color: "var(--text-muted)", marginTop: "2px" }}>
                        {d.campus || "ALL"} · {d.category_name || d.institution_type} · {d.approval_status} ·{" "}
                        {d.page_count ? `${d.page_count} pg · ` : ""}{d.chunks_indexed ?? d.chunk_count} chunks indexed
                        {d.valid_until ? ` · Valid until ${d.valid_until}` : ""}
                        {d.is_expired ? " · EXPIRED" : ""}
                        {d.is_archived ? " · ARCHIVED" : ""}
                      </div>
                      {isFailed && d.error_message && (
                        <div
                          style={{
                            fontSize: "11.5px",
                            color: "#dc2626",
                            background: "rgba(220,38,38,0.08)",
                            padding: "6px 9px",
                            borderRadius: "8px",
                            marginTop: "6px",
                            fontWeight: 600,
                          }}
                        >
                          PDF Extraction Warning: {d.error_message}
                        </div>
                      )}
                    </div>
                    <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                      {d.approval_status !== "APPROVED" && !d.is_expired && (
                        <button
                          type="button"
                          onClick={async () => {
                            await api.knowledgeUpdateRagDoc(d.id, { action: "approve", notify_students: true });
                            notify("Document approved, activated in AI & students notified");
                            loadTab("docs");
                          }}
                          className="ku-nav-pill ku-settings-nav-clean"
                          style={{ fontSize: "11.5px", padding: "5px 9px", color: "#059669" }}
                        >
                          <CheckCircle2 size={13} /> Approve
                        </button>
                      )}
                      {Array.isArray(d.revision_history) && d.revision_history.length > 0 && (
                        <button
                          type="button"
                          onClick={async () => {
                            await api.knowledgeRollbackRagDoc(d.id);
                            notify("Rolled back to previous version");
                            loadTab("docs");
                          }}
                          className="ku-nav-pill ku-settings-nav-clean"
                          style={{ fontSize: "11.5px", padding: "5px 9px" }}
                        >
                          <History size={12} /> Rollback
                        </button>
                      )}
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
                );
              })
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
              <span style={{ fontWeight: 700, fontSize: "13px" }}>Enable @kuenquiryai Bot in Group Chats</span>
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

      {tab === "clusters" && (
        <div className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <h2 style={{ margin: 0, fontSize: "16px" }}>Unanswered Query Clusters &amp; One-Click FAQ Promotion ({clusters.length})</h2>
            <button type="button" onClick={() => loadTab("clusters")} className="msg-icon-btn"><RefreshCw size={15} /></button>
          </div>
          {clusters.length === 0 ? (
            <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>No open unanswered query clusters right now.</p>
          ) : (
            clusters.map((c) => (
              <div key={c.id} className="ku-borderless-row" style={{ flexDirection: "column", alignItems: "stretch", gap: "8px" }}>
                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "8px" }}>
                  <strong>{c.question}</strong>
                  <span style={{ fontSize: "11.5px", fontWeight: 800, color: "#d97706" }}>
                    Asked {c.occurrences}x · Avg Confidence {c.avg_confidence}
                  </span>
                </div>
                <textarea
                  rows={2}
                  value={promoteAnswers[c.id] || ""}
                  onChange={(e) => setPromoteAnswers((prev) => ({ ...prev, [c.id]: e.target.value }))}
                  placeholder="Write the official Kampala University answer to publish..."
                  className="msg-field-input"
                  style={{ margin: 0 }}
                />
                <div style={{ display: "flex", justifyContent: "flex-end" }}>
                  <button
                    type="button"
                    disabled={!(promoteAnswers[c.id] || "").trim()}
                    onClick={async () => {
                      await api.knowledgePromoteUnansweredCluster({
                        gap_id: c.id,
                        question: c.question,
                        answer: (promoteAnswers[c.id] || "").trim(),
                        notify_students: true,
                      });
                      notify("Promoted to live Knowledge Base FAQ & notified students!");
                      loadTab("clusters");
                    }}
                    className="ku-btn-primary"
                    style={{ padding: "6px 12px", fontSize: "12px" }}
                  >
                    <CheckCircle2 size={13} /> Promote to Live FAQ
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "sandbox" && (
        <div className="admin-two-col">
          <div className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
            <h2 style={{ margin: 0, fontSize: "16px" }}>Bot Answer Sandbox (Test Before Publish)</h2>
            <select value={sandboxDocId} onChange={(e) => setSandboxDocId(e.target.value)} className="msg-field-input" style={{ margin: 0 }}>
              <option value="">-- Optional: Select a Draft or Live RAG Document --</option>
              {docs.map((d) => (
                <option key={d.id} value={d.id}>{d.title} ({d.approval_status || d.status} · v{d.version || 1})</option>
              ))}
            </select>
            <textarea
              rows={4}
              value={sandboxDraftText}
              onChange={(e) => setSandboxDraftText(e.target.value)}
              placeholder="Or paste draft policy text here to test before uploading..."
              className="msg-field-input"
              style={{ margin: 0 }}
            />
            <input
              type="text"
              value={sandboxQuestion}
              onChange={(e) => setSandboxQuestion(e.target.value)}
              placeholder="Sample student question (e.g., What is the late registration deadline?)"
              className="msg-field-input"
              style={{ margin: 0 }}
            />
            <button
              type="button"
              disabled={sandboxBusy || !sandboxQuestion.trim()}
              onClick={async () => {
                setSandboxBusy(true);
                try {
                  const res = await api.knowledgeSandboxTest({
                    question: sandboxQuestion.trim(),
                    document_id: sandboxDocId ? Number(sandboxDocId) : undefined,
                    draft_text: sandboxDraftText.trim(),
                  });
                  setSandboxResult(res);
                } catch (err) {
                  notify(err.message || "Sandbox test failed.");
                } finally {
                  setSandboxBusy(false);
                }
              }}
              className="ku-btn-primary"
            >
              <FlaskConical size={14} /> {sandboxBusy ? "Testing..." : "Run Sandbox Preview"}
            </button>
          </div>

          <div className="ku-borderless-card">
            <h2 style={{ margin: "0 0 10px", fontSize: "16px" }}>Sandbox Preview Output</h2>
            {!sandboxResult ? (
              <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>
                Run a sample question against any draft policy to preview how KuEnquiry AI will respond.
              </p>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: "10px", fontSize: "13px" }}>
                <div style={{ fontWeight: 700, color: "#0d9488" }}>
                  Source: {sandboxResult.document_title} · Confidence: {Math.round((sandboxResult.match_confidence || 0) * 100)}%
                </div>
                <div style={{ padding: "12px", borderRadius: "12px", background: "rgba(13,148,136,0.08)", border: "1px solid rgba(13,148,136,0.3)", whiteSpace: "pre-wrap" }}>
                  {sandboxResult.preview_answer}
                </div>
                <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                  <strong>Matched Excerpt:</strong> {sandboxResult.matched_excerpt}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "analytics" && analytics && (
        <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          <div className="admin-stat-grid">
            {[
              { label: "Tier-1 Deflection Rate", val: `${analytics.deflection_rate_pct}%` },
              { label: "Total AI Enquiries", val: analytics.total_ai_queries },
              { label: "Deflected Without Escalation", val: analytics.deflected_queries },
              { label: "Avg Ticket Resolution (hrs)", val: analytics.avg_ticket_resolution_hours },
            ].map((k) => (
              <div key={k.label} className="ku-borderless-card">
                <div style={{ fontSize: "11.5px", fontWeight: 700, color: "var(--text-muted)" }}>{k.label}</div>
                <div style={{ fontSize: "24px", fontWeight: 800, marginTop: "4px", color: "#0d9488" }}>{k.val}</div>
              </div>
            ))}
          </div>

          <div className="admin-two-col">
            <div className="ku-borderless-card">
              <h3 style={{ margin: "0 0 10px", fontSize: "15px" }}>Peak Enquiry Hours &amp; Campus Activity</h3>
              {(analytics.peak_hours || []).map((h) => (
                <div key={h.hour} className="ku-borderless-row" style={{ marginBottom: "6px" }}>
                  <span>{h.hour}</span>
                  <strong>{h.queries} queries</strong>
                </div>
              ))}
              <h4 style={{ margin: "14px 0 8px", fontSize: "13.5px" }}>By Campus</h4>
              {(analytics.campus_breakdown || []).map((c) => (
                <div key={c.campus} className="ku-borderless-row" style={{ marginBottom: "6px" }}>
                  <span>{c.campus}</span>
                  <strong>{c.queries}</strong>
                </div>
              ))}
            </div>

            <div className="ku-borderless-card">
              <h3 style={{ margin: "0 0 10px", fontSize: "15px" }}>Expiring / Renewal Alert Docs ({analytics.expiring_docs?.length || 0})</h3>
              {(analytics.expiring_docs || []).length === 0 ? (
                <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>All dated policy documents are current.</p>
              ) : (
                analytics.expiring_docs.map((d) => (
                  <div key={d.id} className="ku-borderless-row" style={{ marginBottom: "6px" }}>
                    <span>{d.title}</span>
                    <span style={{ fontSize: "12px", fontWeight: 700, color: d.is_expired ? "#dc2626" : "#d97706" }}>
                      {d.is_expired ? "EXPIRED" : "Expires"} {d.valid_until}
                    </span>
                  </div>
                ))
              )}

              <h4 style={{ margin: "14px 0 8px", fontSize: "13.5px" }}>Most-Attempted Quizzes</h4>
              {(analytics.top_quizzes || []).map((q) => (
                <div key={q.quiz_id} className="ku-borderless-row" style={{ marginBottom: "6px" }}>
                  <span>{q.course_code}: {q.title}</span>
                  <strong>{q.attempts} attempts</strong>
                </div>
              ))}
            </div>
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
            <p style={{ margin: "0 0 16px", fontSize: "13px", color: "var(--text-muted)" }}>Do you wish to log out of KuEnquiry?</p>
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
