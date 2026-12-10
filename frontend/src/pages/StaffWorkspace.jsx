import React, { useEffect, useState } from "react";
import {
  BarChart2,
  BookOpen,
  Bot,
  FileText,
  Flag,
  GraduationCap,
  Headphones,
  LogOut,
  Megaphone,
  MessageSquare,
  Plus,
  Trash2,
  User,
  Users,
} from "lucide-react";
import { api } from "../api";

export function StaffWorkspace({ profile, onNavigate, onLogoutConfirmed }) {
  const [tab, setTab] = useState("courses");
  const [institutionFilter, setInstitutionFilter] = useState(profile?.institution_type || "");
  const [courses, setCourses] = useState([]);
  const [selectedCourseId, setSelectedCourseId] = useState("");
  const [roster, setRoster] = useState([]);
  const [notes, setNotes] = useState([]);
  const [struggles, setStruggles] = useState([]);
  const [quizzes, setQuizzes] = useState([]);
  const [tickets, setTickets] = useState([]);
  const [activeTicket, setActiveTicket] = useState(null);
  const [ticketReply, setTicketReply] = useState("");
  const [toast, setToast] = useState("");
  const [logoutConfirm, setLogoutConfirm] = useState(false);

  // Course creation
  const [courseCode, setCourseCode] = useState("");
  const [courseName, setCourseName] = useState("");
  const [courseInst, setCourseInst] = useState(profile?.institution_type || "UNIVERSITY");

  // Lecture notes
  const [noteTitle, setNoteTitle] = useState("");
  const [noteContent, setNoteContent] = useState("");
  const [noteFile, setNoteFile] = useState(null);

  // Roster enrollment
  const [enrollUsername, setEnrollUsername] = useState("");

  // Quiz builder
  const [quizTitle, setQuizTitle] = useState("");
  const [quizQuestion, setQuizQuestion] = useState("");
  const [quizOpts, setQuizOpts] = useState(["", "", "", ""]);
  const [quizCorrect, setQuizCorrect] = useState(0);
  const [quizScheduledAt, setQuizScheduledAt] = useState("");
  const [quizReleased, setQuizReleased] = useState(true);

  // Class channel creation
  const [channelTitle, setChannelTitle] = useState("");
  const [channelReadonly, setChannelReadonly] = useState(true);

  const notify = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3200);
  };

  const loadCourses = async (inst = institutionFilter) => {
    try {
      const list = (await api.staffGetCourses(inst)) || [];
      setCourses(list);
      if (list.length > 0 && !list.some((c) => String(c.id) === String(selectedCourseId))) {
        setSelectedCourseId(String(list[0].id));
      }
      setQuizzes((await api.staffGetQuizzes(inst)) || []);
    } catch (err) {
      notify(err.message || "Could not load assigned courses.");
    }
  };

  useEffect(() => {
    loadCourses(institutionFilter);
  }, [institutionFilter]);

  useEffect(() => {
    if (!selectedCourseId) return;
    api.staffGetCourseRoster(selectedCourseId).then((r) => setRoster(r || [])).catch(() => setRoster([]));
    api.staffGetCourseNotes(selectedCourseId).then((n) => setNotes(n || [])).catch(() => setNotes([]));
    api.staffGetCourseStruggles(selectedCourseId).then((s) => setStruggles(s?.anonymized_topics || [])).catch(() => setStruggles([]));
  }, [selectedCourseId]);

  useEffect(() => {
    if (tab === "tickets") {
      api.getSupportTickets().then(setTickets).catch(() => setTickets([]));
    }
  }, [tab]);

  const navTabs = [
    { id: "courses", label: "Assigned Courses & Notes", icon: <BookOpen size={15} /> },
    { id: "struggles", label: "Topic Struggles", icon: <BarChart2 size={15} /> },
    { id: "quizzes", label: "Quizzes & Grades", icon: <GraduationCap size={15} /> },
    { id: "channels", label: "Class Channels & Roster", icon: <Megaphone size={15} /> },
    { id: "tickets", label: "Escalation Desk", icon: <Headphones size={15} /> },
  ];

  return (
    <div className="ku-container" style={{ maxWidth: "1120px" }}>
      <div className="ku-borderless-card" style={{ marginBottom: "18px", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px" }}>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
            <GraduationCap size={20} color="#10b981" />
            <h1 style={{ margin: 0, fontSize: "20px", fontWeight: 800 }}>Lecturer &amp; Teacher Studio</h1>
            <select
              value={institutionFilter}
              onChange={(e) => setInstitutionFilter(e.target.value)}
              className="msg-field-input"
              style={{ margin: 0, width: "auto", padding: "5px 10px", fontSize: "12px" }}
            >
              <option value="">All Levels (University &amp; Secondary)</option>
              <option value="UNIVERSITY">University Only</option>
              <option value="SECONDARY">Secondary School Only</option>
            </select>
          </div>
          <p style={{ margin: "4px 0 0", fontSize: "13px", color: "var(--text-muted)" }}>
            Manage your assigned courses, lecture notes, anonymized student struggles, course quizzes, and class channels.
          </p>
        </div>

        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <button type="button" onClick={() => onNavigate("/chatbot")} className="ku-btn-primary" style={{ padding: "8px 14px", fontSize: "12.5px" }}>
            <Bot size={15} /> Open AI Chatbot
          </button>
          <button type="button" onClick={() => onNavigate("/messages")} className="ku-btn-primary" style={{ background: "var(--brand-blue)", padding: "8px 14px", fontSize: "12.5px" }}>
            <MessageSquare size={15} /> Open Messenger
          </button>
          <button type="button" onClick={() => onNavigate("/profile")} className="ku-nav-pill ku-settings-nav-clean">
            <User size={15} /> Profile
          </button>
          <button type="button" onClick={() => setLogoutConfirm(true)} className="ku-logout-btn-clean">
            <LogOut size={15} /> Log Out
          </button>
        </div>
      </div>

      <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", marginBottom: "18px", alignItems: "center" }}>
        {navTabs.map((t) => (
          <button key={t.id} type="button" onClick={() => setTab(t.id)} className={`ku-nav-pill ku-settings-nav-clean ${tab === t.id ? "active" : ""}`}>
            {t.icon} {t.label}
          </button>
        ))}
        {courses.length > 0 && (
          <select
            value={selectedCourseId}
            onChange={(e) => setSelectedCourseId(e.target.value)}
            className="msg-field-input"
            style={{ margin: 0, width: "auto", marginLeft: "auto" }}
          >
            {courses.map((c) => (
              <option key={c.id} value={c.id}>{c.code} - {c.name} ({c.institution_type})</option>
            ))}
          </select>
        )}
      </div>

      {tab === "courses" && (
        <div className="admin-two-col">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!courseCode.trim() || !courseName.trim()) return;
              const created = await api.staffCreateCourse({
                code: courseCode.trim(),
                name: courseName.trim(),
                institution_type: courseInst,
              });
              setCourseCode("");
              setCourseName("");
              notify(`Course ${created.code} created & assigned`);
              await loadCourses(institutionFilter);
              setSelectedCourseId(String(created.id));
            }}
            className="ku-borderless-card"
            style={{ display: "flex", flexDirection: "column", gap: "10px" }}
          >
            <h2 style={{ margin: 0, fontSize: "16px" }}>Create / Assign Course</h2>
            <select value={courseInst} onChange={(e) => setCourseInst(e.target.value)} className="msg-field-input">
              <option value="UNIVERSITY">University Course</option>
              <option value="SECONDARY">Secondary School Subject</option>
            </select>
            <div style={{ display: "grid", gridTemplateColumns: "110px 1fr", gap: "8px" }}>
              <input type="text" required value={courseCode} onChange={(e) => setCourseCode(e.target.value)} placeholder="Code (CS301)" className="msg-field-input" />
              <input type="text" required value={courseName} onChange={(e) => setCourseName(e.target.value)} placeholder="Course or Subject Name" className="msg-field-input" />
            </div>
            <button type="submit" className="ku-btn-primary">
              <Plus size={14} /> Add My Course
            </button>
          </form>

          <div className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
            <h2 style={{ margin: 0, fontSize: "16px" }}>Upload Course-Specific Lecture Notes</h2>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!selectedCourseId || (!noteTitle.trim() && !noteFile)) return;
                await api.staffUploadCourseNote(selectedCourseId, {
                  title: noteTitle.trim(),
                  content: noteContent.trim(),
                  file: noteFile,
                });
                setNoteTitle("");
                setNoteContent("");
                setNoteFile(null);
                notify("Lecture notes uploaded for students & AI grounding");
                setNotes((await api.staffGetCourseNotes(selectedCourseId)) || []);
              }}
              style={{ display: "flex", flexDirection: "column", gap: "8px" }}
            >
              <input type="text" required value={noteTitle} onChange={(e) => setNoteTitle(e.target.value)} placeholder="Lecture Week / Note Title" className="msg-field-input" />
              <textarea rows={3} value={noteContent} onChange={(e) => setNoteContent(e.target.value)} placeholder="Key lecture summary or notes text..." className="msg-field-input" />
              <input type="file" onChange={(e) => setNoteFile(e.target.files?.[0] || null)} className="msg-field-input" />
              <button type="submit" disabled={!selectedCourseId} className="ku-btn-primary">
                <FileText size={14} /> Publish Course Notes
              </button>
            </form>
            {notes.map((n) => (
              <div key={n.id} className="ku-borderless-row">
                <div>
                  <strong style={{ fontSize: "13px" }}>{n.title}</strong>
                  <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>{n.chunk_count} chunks</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "struggles" && (
        <div className="ku-borderless-card">
          <h2 style={{ margin: "0 0 10px", fontSize: "16px" }}>Anonymized Student Topic Struggles</h2>
          <p style={{ margin: "0 0 14px", fontSize: "12.5px", color: "var(--text-muted)" }}>
            Aggregated miss rates across assigned course quizzes without exposing individual student identities.
          </p>
          {struggles.length === 0 ? (
            <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>No quiz struggle data recorded for this course yet.</p>
          ) : (
            struggles.map((s) => (
              <div key={s.question_id} className="ku-borderless-row" style={{ marginBottom: "8px" }}>
                <div>
                  <div style={{ fontWeight: 700, fontSize: "13px" }}>{s.quiz_title}</div>
                  <div style={{ fontSize: "12.5px", color: "var(--text-secondary)" }}>{s.question_text}</div>
                </div>
                <span style={{ fontWeight: 800, color: s.miss_rate_pct >= 50 ? "var(--danger)" : "#059669", flexShrink: 0 }}>
                  {s.miss_rate_pct}% missed ({s.missed}/{s.attempts})
                </span>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "quizzes" && (
        <div className="admin-two-col">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!selectedCourseId || !quizTitle.trim() || !quizQuestion.trim()) return;
              await api.staffCreateQuiz({
                course_id: Number(selectedCourseId),
                title: quizTitle.trim(),
                scheduled_at: quizScheduledAt ? new Date(quizScheduledAt).toISOString() : null,
                results_released: quizReleased,
                questions: [
                  {
                    question_text: quizQuestion.trim(),
                    options: quizOpts.filter(Boolean),
                    correct_index: quizCorrect,
                  },
                ],
              });
              setQuizTitle("");
              setQuizQuestion("");
              setQuizOpts(["", "", "", ""]);
              notify("Course quiz scheduled & created");
              loadCourses(institutionFilter);
            }}
            className="ku-borderless-card"
            style={{ display: "flex", flexDirection: "column", gap: "10px" }}
          >
            <h2 style={{ margin: 0, fontSize: "16px" }}>Create &amp; Schedule Course Quiz</h2>
            <input type="text" required value={quizTitle} onChange={(e) => setQuizTitle(e.target.value)} placeholder="Quiz title" className="msg-field-input" />
            <label style={{ fontSize: "12px", fontWeight: 700 }}>
              Schedule Date &amp; Time (Optional)
              <input type="datetime-local" value={quizScheduledAt} onChange={(e) => setQuizScheduledAt(e.target.value)} className="msg-field-input" />
            </label>
            <label className="ku-borderless-row">
              <span style={{ fontSize: "13px", fontWeight: 600 }}>Release Results Immediately on Submit</span>
              <input type="checkbox" checked={quizReleased} onChange={(e) => setQuizReleased(e.target.checked)} />
            </label>
            <input type="text" required value={quizQuestion} onChange={(e) => setQuizQuestion(e.target.value)} placeholder="Question text" className="msg-field-input" />
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "6px" }}>
              {quizOpts.map((opt, idx) => (
                <input
                  key={idx}
                  type="text"
                  required={idx < 2}
                  value={opt}
                  onChange={(e) => setQuizOpts((prev) => prev.map((x, i) => (i === idx ? e.target.value : x)))}
                  placeholder={`Option ${idx + 1}`}
                  className="msg-field-input"
                />
              ))}
            </div>
            <select value={quizCorrect} onChange={(e) => setQuizCorrect(Number(e.target.value))} className="msg-field-input">
              {[0, 1, 2, 3].map((i) => <option key={i} value={i}>Correct Option {i + 1}</option>)}
            </select>
            <button type="submit" disabled={!selectedCourseId} className="ku-btn-primary">
              Publish Course Quiz
            </button>
          </form>

          <div className="ku-borderless-card">
            <h2 style={{ margin: "0 0 12px", fontSize: "16px" }}>Course Quizzes &amp; Result Controls ({quizzes.length})</h2>
            {quizzes.map((qz) => (
              <div key={qz.id} className="ku-borderless-row" style={{ marginBottom: "8px", flexWrap: "wrap" }}>
                <div>
                  <strong style={{ fontSize: "13px" }}>{qz.course_code}: {qz.title}</strong>
                  <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                    {qz.question_count} Qs · Results: {qz.results_released ? "Released" : "Held Pending Grade"}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await api.staffUpdateQuiz(qz.id, { results_released: !qz.results_released });
                    notify(!qz.results_released ? "Results released to students" : "Results held for grading");
                    loadCourses(institutionFilter);
                  }}
                  className="ku-nav-pill ku-settings-nav-clean"
                  style={{ fontSize: "12px" }}
                >
                  {qz.results_released ? "Hold Results" : "Release Results"}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "channels" && (
        <div className="admin-two-col">
          <div className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
            <h2 style={{ margin: 0, fontSize: "16px" }}>Create Official Class Channel / Q&amp;A</h2>
            <input type="text" value={channelTitle} onChange={(e) => setChannelTitle(e.target.value)} placeholder="Channel title (e.g., CS301 Announcements)" className="msg-field-input" />
            <label className="ku-borderless-row">
              <span style={{ fontSize: "13px", fontWeight: 600 }}>Read-Only Announcements Mode</span>
              <input type="checkbox" checked={channelReadonly} onChange={(e) => setChannelReadonly(e.target.checked)} />
            </label>
            <button
              type="button"
              onClick={async () => {
                if (!channelTitle.trim()) return;
                const res = await api.staffCreateClassChannel({
                  title: channelTitle.trim(),
                  course_id: selectedCourseId ? Number(selectedCourseId) : undefined,
                  is_readonly_announcements: channelReadonly,
                  institution_type: institutionFilter || "UNIVERSITY",
                });
                setChannelTitle("");
                notify(`Class channel created (${res.enrolled_added} enrolled students added)`);
              }}
              className="ku-btn-primary"
            >
              <Megaphone size={14} /> Launch Channel
            </button>
          </div>

          <div className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
            <h2 style={{ margin: 0, fontSize: "16px" }}>
              <Users size={16} /> Assigned Course Roster ({roster.length})
            </h2>
            <div style={{ display: "flex", gap: "8px" }}>
              <input type="text" value={enrollUsername} onChange={(e) => setEnrollUsername(e.target.value)} placeholder="Student @username to enroll" className="msg-field-input" style={{ flex: 1, margin: 0 }} />
              <button
                type="button"
                disabled={!selectedCourseId}
                onClick={async () => {
                  if (!enrollUsername.trim()) return;
                  await api.staffAddStudentToRoster(selectedCourseId, enrollUsername.trim());
                  setEnrollUsername("");
                  notify("Student enrolled in assigned course");
                  setRoster((await api.staffGetCourseRoster(selectedCourseId)) || []);
                }}
                className="ku-btn-primary"
              >
                Enroll
              </button>
            </div>
            {roster.map((st) => (
              <div key={st.id} className="ku-borderless-row">
                <div>
                  <strong style={{ fontSize: "13px" }}>{st.display_name} (@{st.username})</strong>
                  <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>{st.institution_type} {st.campus ? `· ${st.campus}` : ""}</div>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await api.staffRemoveStudentFromRoster(selectedCourseId, st.username);
                    setRoster((await api.staffGetCourseRoster(selectedCourseId)) || []);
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

      {tab === "tickets" && (
        <div className="admin-two-col">
          <div className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
            <h2 style={{ margin: 0, fontSize: "16px" }}>Escalated Student Tickets ({tickets.length})</h2>
            {tickets.length === 0 ? (
              <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>No escalated support tickets right now.</p>
            ) : (
              tickets.map((t) => (
                <button
                  key={t.public_id}
                  type="button"
                  onClick={async () => {
                    const detail = await api.getSupportTicketDetail(t.public_id).catch(() => null);
                    if (detail) setActiveTicket(detail);
                  }}
                  className="ku-borderless-row"
                  style={{
                    width: "100%",
                    textAlign: "left",
                    cursor: "pointer",
                    border: activeTicket?.public_id === t.public_id ? "1px solid var(--brand-blue)" : undefined,
                  }}
                >
                  <div>
                    <strong style={{ fontSize: "13px" }}>{t.number}: {t.subject}</strong>
                    <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                      {t.requester_name} · {t.department_name || t.department?.name || "Support"} · <strong>{t.status}</strong>
                    </div>
                  </div>
                </button>
              ))
            )}
          </div>

          <div className="ku-borderless-card" style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
            <h2 style={{ margin: 0, fontSize: "16px" }}>Ticket Workspace</h2>
            {!activeTicket ? (
              <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>
                Select an escalated ticket to inspect the student&apos;s AI chat transcript, reply directly, or flag recurring issues for FAQ creation.
              </p>
            ) : (
              <>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px" }}>
                  <div>
                    <strong>{activeTicket.number}: {activeTicket.subject}</strong>
                    <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                      From {activeTicket.requester_name} ({activeTicket.requester_email}) · Status: <strong>{activeTicket.status}</strong>
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                    <button
                      type="button"
                      onClick={async () => {
                        const updated = await api.updateSupportTicket(activeTicket.public_id, { status: "RESOLVED" });
                        setActiveTicket(updated);
                        api.getSupportTickets().then(setTickets).catch(() => {});
                        notify("Ticket marked Resolved");
                      }}
                      className="ku-btn-primary"
                      style={{ padding: "5px 10px", fontSize: "11.5px" }}
                    >
                      Mark Resolved
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await api.flagTicketForFaq(activeTicket.public_id, activeTicket.subject);
                        notify("Flagged for Knowledge Base FAQ creation");
                      }}
                      className="ku-nav-pill ku-settings-nav-clean"
                      style={{ padding: "5px 10px", fontSize: "11.5px", color: "#d97706" }}
                    >
                      <Flag size={12} /> Flag for FAQ
                    </button>
                  </div>
                </div>

                <div style={{ padding: "10px", borderRadius: "10px", background: "var(--bg-surface-alt)", fontSize: "13px" }}>
                  {activeTicket.description}
                </div>

                {activeTicket.conversation_excerpt && (
                  <div style={{ padding: "10px", borderRadius: "10px", background: "rgba(13,148,136,0.08)", border: "1px solid rgba(13,148,136,0.28)", fontSize: "12px", whiteSpace: "pre-wrap" }}>
                    <strong style={{ color: "#0d9488" }}>Attached AI Chat Transcript:</strong>
                    <div style={{ marginTop: "4px" }}>{activeTicket.conversation_excerpt}</div>
                  </div>
                )}

                <div style={{ maxHeight: "200px", overflowY: "auto", display: "flex", flexDirection: "column", gap: "6px" }}>
                  {(activeTicket.events || []).filter((ev) => ev.body).map((ev) => (
                    <div key={ev.id} style={{ padding: "7px 10px", borderRadius: "9px", border: "1px solid var(--border-color)", fontSize: "12px" }}>
                      <strong>{ev.actor_name || ev.kind}</strong>: {ev.body}
                    </div>
                  ))}
                </div>

                <div style={{ display: "flex", gap: "8px" }}>
                  <input
                    type="text"
                    value={ticketReply}
                    onChange={(e) => setTicketReply(e.target.value)}
                    placeholder="Reply directly to student..."
                    className="msg-field-input"
                    style={{ margin: 0, flex: 1 }}
                  />
                  <button
                    type="button"
                    disabled={!ticketReply.trim()}
                    onClick={async () => {
                      const updated = await api.commentSupportTicket(activeTicket.public_id, ticketReply.trim(), false);
                      setActiveTicket(updated);
                      setTicketReply("");
                      notify("Reply sent to student");
                    }}
                    className="ku-btn-primary"
                  >
                    Send Reply
                  </button>
                </div>
              </>
            )}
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
