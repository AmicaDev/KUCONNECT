import React, { useEffect, useMemo, useRef, useState } from "react";
import { Award, CheckCircle2, Clock, Code2, MessageCircle, Share2, Sparkles, XCircle } from "lucide-react";
import { api } from "../api";
import ShareToMessengerModal from "../components/ShareToMessengerModal";

const CAMPUSES = ["All", "Ggaba", "Luwero", "Jinja", "Masaka", "Mutundwe", "Kampala University"];

export function QuizzesPage({ profile, initialQuiz = null, onClearInitialQuiz, onToast }) {
  const [campus, setCampus] = useState("All");
  const [institutionType, setInstitutionType] = useState("");
  const [dailyOnly, setDailyOnly] = useState(false);
  const [tabSwitches, setTabSwitches] = useState(0);
  const quizStartRef = useRef(0);
  const [catalog, setCatalog] = useState({ departments: [], courses: [], units: [] });
  const [selectedDeptId, setSelectedDeptId] = useState("");
  const [selectedCourseId, setSelectedCourseId] = useState("");
  const [selectedUnitId, setSelectedUnitId] = useState("");
  const [generatingDaily, setGeneratingDaily] = useState(false);
  const [quizNotice, setQuizNotice] = useState("");
  const [quizzes, setQuizzes] = useState([]);
  const [attempts, setAttempts] = useState([]);
  const [leaderboard, setLeaderboard] = useState([]);
  const [activeQuiz, setActiveQuiz] = useState(null);
  const [answers, setAnswers] = useState({});
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [sharePayload, setSharePayload] = useState(null);
  const [elaborations, setElaborations] = useState({});
  const [followUpInputs, setFollowUpInputs] = useState({});
  const [elaborateBusyId, setElaborateBusyId] = useState(null);
  const [weakTopics, setWeakTopics] = useState([]);
  const [remediateBusy, setRemediateBusy] = useState("");

  useEffect(() => {
    if (initialQuiz) {
      quizStartRef.current = Date.now();
      setTabSwitches(0);
      setActiveQuiz(initialQuiz);
      setResult(null);
      setAnswers({});
      setElaborations({});
      setFollowUpInputs({});
      setQuizNotice("Practice quiz generated from your AI explanation!");
      onClearInitialQuiz?.();
    }
  }, [initialQuiz]);

  const loadCatalog = async (inst = institutionType) => {
    try {
      const cat = await api.getQuizCatalog(inst);
      const depts = cat?.departments || [];
      const courses = cat?.courses || [];
      const units = cat?.units || [];
      setCatalog({ departments: depts, courses, units });
      if (depts.length > 0) {
        const matchedDept = depts.find((d) => profile?.department && d.name.toLowerCase().includes(profile.department.toLowerCase())) || depts[0];
        setSelectedDeptId(String(matchedDept.id));
        const deptCourses = courses.filter((c) => c.department === matchedDept.id);
        if (deptCourses.length > 0) {
          setSelectedCourseId(String(deptCourses[0].id));
          const courseUnits = units.filter((u) => u.course === deptCourses[0].id);
          if (courseUnits.length > 0) setSelectedUnitId(String(courseUnits[0].id));
        } else {
          setSelectedCourseId("");
          setSelectedUnitId("");
        }
      }
    } catch {
      // ignore
    }
  };

  const loadData = async (c = campus, onlyDaily = dailyOnly, inst = institutionType) => {
    try {
      const [qList, attList, lb, weak] = await Promise.all([
        api.getQuizzes(c === "All" ? "all" : c, { daily: onlyDaily, institution_type: inst }),
        api.getMyQuizAttempts(),
        api.getQuizLeaderboard(),
        api.getWeakTopics().catch(() => ({ weak_topics: [] })),
      ]);
      setQuizzes(Array.isArray(qList) ? qList : qList?.results || []);
      setAttempts(Array.isArray(attList) ? attList : attList?.results || []);
      setLeaderboard(Array.isArray(lb) ? lb : []);
      setWeakTopics(Array.isArray(weak?.weak_topics) ? weak.weak_topics : []);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadCatalog(institutionType);
  }, [institutionType]);

  useEffect(() => {
    loadData(campus, dailyOnly, institutionType);
  }, [campus, dailyOnly, institutionType]);

  useEffect(() => {
    if (!activeQuiz || result) return;
    const onVis = () => {
      if (document.hidden) setTabSwitches((n) => n + 1);
    };
    document.addEventListener("visibilitychange", onVis);
    return () => document.removeEventListener("visibilitychange", onVis);
  }, [activeQuiz, result]);

  const filteredCourses = useMemo(() => {
    if (!selectedDeptId) return catalog.courses;
    return catalog.courses.filter((c) => String(c.department) === String(selectedDeptId));
  }, [catalog.courses, selectedDeptId]);

  const filteredUnits = useMemo(() => {
    if (!selectedCourseId) return catalog.units.filter((u) => !selectedDeptId || String(u.department_id) === String(selectedDeptId));
    return catalog.units.filter((u) => String(u.course) === String(selectedCourseId));
  }, [catalog.units, selectedDeptId, selectedCourseId]);

  const handleGenerateDaily = async () => {
    setQuizNotice("");
    setGeneratingDaily(true);
    try {
      const campusArg = profile?.campus || (campus !== "All" ? campus : "Kampala University");
      if (selectedUnitId) {
        const res = await api.generateDailyQuiz({ course_unit_id: Number(selectedUnitId), campus: campusArg });
        if (res?.quiz) {
          quizStartRef.current = Date.now();
          setTabSwitches(0);
          setActiveQuiz(res.quiz);
          setResult(null);
          setAnswers({});
          setQuizNotice(res.created ? "Generated today's fresh 5-question AI quiz!" : "Loaded today's 5-question AI quiz.");
        }
      } else {
        const res = await api.generateDailyQuiz({
          department_id: selectedDeptId ? Number(selectedDeptId) : undefined,
          course_id: selectedCourseId ? Number(selectedCourseId) : undefined,
          campus: campusArg,
        });
        setQuizNotice(`Today's daily AI quizzes ready (${res?.created || 0} newly generated).`);
      }
      await loadData(campus, dailyOnly);
    } catch (err) {
      setQuizNotice(err.message || "Could not generate daily AI quiz right now.");
    } finally {
      setGeneratingDaily(false);
    }
  };

  const startQuiz = async (quizId) => {
    setLoading(true);
    setResult(null);
    setAnswers({});
    setTabSwitches(0);
    quizStartRef.current = Date.now();
    try {
      const detail = await api.getQuizDetail(quizId);
      setActiveQuiz(detail);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!activeQuiz) return;
    setLoading(true);
    const duration_seconds = quizStartRef.current ? Math.max(1, Math.round((Date.now() - quizStartRef.current) / 1000)) : 0;
    try {
      const res = await api.submitQuiz(activeQuiz.id, answers, profile?.campus || activeQuiz.campus, {
        tab_switches: tabSwitches,
        duration_seconds,
      });
      setResult(res);
      loadData(campus, dailyOnly, institutionType);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="ku-container">
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "12px", marginBottom: "20px" }}>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
            <h1 style={{ margin: 0, fontSize: "24px", fontWeight: 800 }}>
              Department &amp; AI Daily Quizzes
            </h1>
            {profile?.campus && (
              <span
                style={{
                  fontSize: "12px",
                  fontWeight: 700,
                  padding: "4px 10px",
                  borderRadius: "999px",
                  background: "rgba(16, 185, 129, 0.14)",
                  color: "#059669",
                }}
              >
                Representing: {profile.campus} Campus
              </span>
            )}
          </div>
          <p style={{ margin: "4px 0 0", fontSize: "13.5px", color: "var(--text-muted)" }}>
            Practice 5 daily AI questions for your department, course, and course unit across Kampala University campuses.
          </p>
        </div>

        <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", alignItems: "center" }}>
          <select
            value={institutionType}
            onChange={(e) => {
              setActiveQuiz(null);
              setResult(null);
              setInstitutionType(e.target.value);
            }}
            className="msg-field-input"
            style={{ margin: 0, width: "auto", padding: "7px 10px", fontSize: "12.5px" }}
          >
            <option value="">All Institutions</option>
            <option value="UNIVERSITY">University</option>
            <option value="SECONDARY">Secondary School</option>
          </select>
          <button
            type="button"
            onClick={() => setDailyOnly((v) => !v)}
            className={`ku-nav-pill ${dailyOnly ? "active" : ""}`}
            style={{ border: "1px solid var(--border-color)", display: "inline-flex", alignItems: "center", gap: "5px" }}
          >
            <Sparkles size={13} /> {dailyOnly ? "Showing Daily AI (5 Qs)" : "Daily AI Only"}
          </button>
          {CAMPUSES.map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => {
                setActiveQuiz(null);
                setResult(null);
                setCampus(c);
              }}
              className={`ku-nav-pill ${campus === c ? "active" : ""}`}
              style={{ border: "1px solid var(--border-color)" }}
            >
              {c}
            </button>
          ))}
        </div>
      </div>

      {!activeQuiz && weakTopics.length > 0 && (
        <div
          className="ku-card"
          style={{
            marginBottom: "18px",
            border: "1px solid rgba(245, 158, 11, 0.35)",
            background: "rgba(245, 158, 11, 0.06)",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "8px", marginBottom: "10px" }}>
            <strong style={{ fontSize: "14.5px" }}>Diagnostic Weak-Topic Remediation</strong>
            <span style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
              Based on your lowest-scoring quiz attempts
            </span>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))", gap: "10px" }}>
            {weakTopics.slice(0, 4).map((wt) => (
              <div
                key={`${wt.course_code}-${wt.topic_title}`}
                style={{
                  padding: "10px 12px",
                  borderRadius: "12px",
                  background: "var(--bg-surface)",
                  border: "1px solid var(--border-color)",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "space-between",
                  gap: "8px",
                }}
              >
                <div>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "6px" }}>
                    <span style={{ fontSize: "11px", fontWeight: 800, color: "#d97706" }}>{wt.course_code}</span>
                    <span style={{ fontSize: "11.5px", fontWeight: 800, color: wt.avg_percentage < 50 ? "#dc2626" : "#d97706" }}>
                      Avg {wt.avg_percentage}%
                    </span>
                  </div>
                  <div style={{ fontSize: "13px", fontWeight: 700, marginTop: "3px" }}>{wt.topic_title}</div>
                </div>
                <button
                  type="button"
                  disabled={remediateBusy === wt.topic_title}
                  onClick={async () => {
                    setRemediateBusy(wt.topic_title);
                    try {
                      const res = await api.quizMeFromTopic({
                        topic: `${wt.course_code}: ${wt.topic_title}`,
                        content: wt.revision_prompt,
                        num_questions: 5,
                      });
                      if (res?.quiz) {
                        quizStartRef.current = Date.now();
                        setTabSwitches(0);
                        setActiveQuiz(res.quiz);
                        setResult(null);
                        setAnswers({});
                        setQuizNotice(`Loaded targeted remediation drill for ${wt.course_code}!`);
                      }
                    } finally {
                      setRemediateBusy("");
                    }
                  }}
                  className="ku-nav-pill"
                  style={{ padding: "5px 10px", fontSize: "12px", justifyContent: "center", border: "1px solid var(--border-color)" }}
                >
                  <Sparkles size={12} /> {remediateBusy === wt.topic_title ? "Generating..." : "Practice Remediation Drill"}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {!activeQuiz && (
        <div
          className="ku-card"
          style={{
            marginBottom: "20px",
            background: "linear-gradient(135deg, rgba(75, 107, 251, 0.08), rgba(16, 185, 129, 0.06))",
            border: "1px solid rgba(75, 107, 251, 0.22)",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "10px", marginBottom: "10px" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <Sparkles size={18} color="#4b6bfb" />
              <strong style={{ fontSize: "15px" }}>Today&apos;s AI 5-Question Generator (By Department, Course &amp; Unit)</strong>
            </div>
            {quizNotice && <span style={{ fontSize: "12.5px", color: "#059669", fontWeight: 600 }}>{quizNotice}</span>}
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: "10px", alignItems: "end" }}>
            <div>
              <label style={{ display: "block", fontSize: "11.5px", fontWeight: 700, marginBottom: "4px", color: "var(--text-muted)" }}>
                Department
              </label>
              <select
                value={selectedDeptId}
                onChange={(e) => {
                  const nextDept = e.target.value;
                  setSelectedDeptId(nextDept);
                  const nextCourses = catalog.courses.filter((c) => String(c.department) === nextDept);
                  const firstCourseId = nextCourses[0] ? String(nextCourses[0].id) : "";
                  setSelectedCourseId(firstCourseId);
                  const nextUnits = catalog.units.filter((u) => String(u.course) === firstCourseId);
                  setSelectedUnitId(nextUnits[0] ? String(nextUnits[0].id) : "");
                }}
                className="msg-field-input"
              >
                <option value="">All Departments</option>
                {catalog.departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label style={{ display: "block", fontSize: "11.5px", fontWeight: 700, marginBottom: "4px", color: "var(--text-muted)" }}>
                Course
              </label>
              <select
                value={selectedCourseId}
                onChange={(e) => {
                  const nextCourse = e.target.value;
                  setSelectedCourseId(nextCourse);
                  const nextUnits = catalog.units.filter((u) => String(u.course) === nextCourse);
                  setSelectedUnitId(nextUnits[0] ? String(nextUnits[0].id) : "");
                }}
                className="msg-field-input"
              >
                <option value="">All Courses</option>
                {filteredCourses.map((c) => (
                  <option key={c.id} value={c.id}>{c.code} - {c.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label style={{ display: "block", fontSize: "11.5px", fontWeight: 700, marginBottom: "4px", color: "var(--text-muted)" }}>
                Course Unit
              </label>
              <select
                value={selectedUnitId}
                onChange={(e) => setSelectedUnitId(e.target.value)}
                className="msg-field-input"
              >
                <option value="">All Units in Course</option>
                {filteredUnits.map((u) => (
                  <option key={u.id} value={u.id}>{u.code} - {u.name}</option>
                ))}
              </select>
            </div>
            <button
              type="button"
              disabled={generatingDaily}
              onClick={handleGenerateDaily}
              className="ku-btn-primary"
              style={{ display: "inline-flex", alignItems: "center", justifyContent: "center", gap: "6px", height: "40px" }}
            >
              <Sparkles size={15} />
              {generatingDaily ? "Preparing 5 Qs..." : selectedUnitId ? "Start Daily 5 Qs" : "Generate Daily 5 Qs"}
            </button>
          </div>
        </div>
      )}

      {activeQuiz ? (
        <div className="ku-card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "10px", marginBottom: "18px" }}>
            <div>
              <span style={{ fontSize: "11.5px", fontWeight: 700, color: "var(--brand-emerald)" }}>
                {activeQuiz.course_code} · {activeQuiz.campus} Campus
              </span>
              <h2 style={{ margin: "4px 0 0", fontSize: "20px" }}>{activeQuiz.title}</h2>
            </div>
            <button
              type="button"
              onClick={() => {
                setActiveQuiz(null);
                setResult(null);
              }}
              className="ku-nav-pill"
              style={{ border: "1px solid var(--border-color)" }}
            >
              ← Back to Quizzes
            </button>
          </div>

          {result ? (
            <div>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "10px", padding: "16px", borderRadius: "14px", background: "rgba(16, 185, 129, 0.12)", marginBottom: "20px" }}>
                <h3 style={{ margin: 0, fontSize: "18px", color: "#059669" }}>
                  {result.results_pending
                    ? `Submitted (${result.total} questions) — Results Pending Instructor Release`
                    : `Score: ${result.score} / ${result.total} (${result.percentage}%)`}
                </h3>
                {!result.results_pending && (
                  <button
                    type="button"
                    onClick={() =>
                      setSharePayload({
                        message_type: "QUIZ_RESULT",
                        body: `Quiz Scorecard: ${activeQuiz.title} — ${result.score}/${result.total} (${result.percentage}%)`,
                        metadata: {
                          title: activeQuiz.title,
                          score: result.score,
                          total: result.total,
                          percentage: result.percentage,
                          campus: activeQuiz.campus,
                        },
                      })
                    }
                    className="ku-btn-primary"
                    style={{ padding: "7px 14px", fontSize: "12.5px", display: "inline-flex", alignItems: "center", gap: "6px" }}
                  >
                    <Share2 size={14} /> Share Score to Messenger
                  </button>
                )}
              </div>

              {result.ai_feedback && (
                <div
                  style={{
                    padding: "10px 14px",
                    borderRadius: "10px",
                    marginBottom: "14px",
                    background: result.passed ? "rgba(16, 185, 129, 0.1)" : "rgba(75, 107, 251, 0.1)",
                    border: `1px solid ${result.passed ? "rgba(16, 185, 129, 0.3)" : "rgba(75, 107, 251, 0.3)"}`,
                    fontSize: "13px",
                    fontWeight: 600,
                    display: "flex",
                    alignItems: "center",
                    gap: "8px",
                  }}
                >
                  <Sparkles size={16} color={result.passed ? "#10b981" : "#4b6bfb"} />
                  <span>{result.ai_feedback}</span>
                </div>
              )}

              <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
                {activeQuiz.questions.map((q, idx) => {
                  const item = result.breakdown.find((b) => b.question_id === q.id);
                  const failed = !item?.is_correct;
                  return (
                    <div
                      key={q.id}
                      style={{
                        padding: "14px",
                        borderRadius: "12px",
                        border: `1px solid ${failed ? "rgba(220, 38, 38, 0.35)" : "rgba(16, 185, 129, 0.35)"}`,
                        background: failed ? "rgba(220, 38, 38, 0.04)" : "transparent",
                      }}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 700, fontSize: "14px" }}>
                        {item?.is_correct ? <CheckCircle2 size={18} color="#10b981" /> : <XCircle size={18} color="#dc2626" />}
                        <span>Q{idx + 1}. {q.question_text}</span>
                      </div>
                      {failed && (
                        <p style={{ margin: "8px 0 4px", fontSize: "13px", color: "#dc2626" }}>
                          <strong>Your Answer:</strong> {item?.chosen_answer || "Not answered"}
                        </p>
                      )}
                      <p style={{ margin: "6px 0 4px", fontSize: "13px", color: "#059669" }}>
                        <strong>Correct Answer:</strong> {item?.correct_answer || q.options[item?.correct_index ?? 0]}
                      </p>
                      {item?.explanation && (
                        <div
                          style={{
                            marginTop: "6px",
                            padding: "8px 10px",
                            borderRadius: "8px",
                            background: "var(--bg-input)",
                            fontSize: "12.5px",
                            color: "var(--text-primary)",
                          }}
                        >
                          <strong>AI Explanation:</strong> {item.explanation}
                        </div>
                      )}

                      <div style={{ marginTop: "8px", display: "flex", flexWrap: "wrap", gap: "6px", alignItems: "center" }}>
                        <input
                          type="text"
                          value={followUpInputs[q.id] || ""}
                          onChange={(e) => setFollowUpInputs((prev) => ({ ...prev, [q.id]: e.target.value }))}
                          placeholder="Ask a follow-up question about this answer (optional)..."
                          className="msg-field-input"
                          style={{ margin: 0, flex: 1, minWidth: "200px", padding: "6px 10px", fontSize: "12px" }}
                        />
                        <button
                          type="button"
                          disabled={elaborateBusyId === q.id}
                          onClick={async () => {
                            setElaborateBusyId(q.id);
                            try {
                              const res = await api.explainQuizQuestion({
                                question_id: q.id,
                                question_text: q.question_text,
                                chosen_answer: item?.chosen_answer || "",
                                correct_answer: item?.correct_answer || q.options[item?.correct_index ?? 0] || "",
                                follow_up: followUpInputs[q.id] || "",
                              });
                              setElaborations((prev) => ({ ...prev, [q.id]: res?.explanation || "" }));
                            } catch (err) {
                              setElaborations((prev) => ({ ...prev, [q.id]: err.message || "Could not elaborate right now." }));
                            } finally {
                              setElaborateBusyId(null);
                            }
                          }}
                          className="ku-nav-pill"
                          style={{ padding: "6px 11px", fontSize: "12px", border: "1px solid var(--border-color)", display: "inline-flex", alignItems: "center", gap: "5px" }}
                        >
                          <MessageCircle size={13} />
                          {elaborateBusyId === q.id ? "Explaining..." : "Ask AI to Elaborate"}
                        </button>
                      </div>

                      {elaborations[q.id] && (
                        <div
                          style={{
                            marginTop: "8px",
                            padding: "10px 12px",
                            borderRadius: "10px",
                            background: "rgba(13, 148, 136, 0.08)",
                            border: "1px solid rgba(13, 148, 136, 0.3)",
                            fontSize: "12.5px",
                            whiteSpace: "pre-wrap",
                            lineHeight: 1.5,
                          }}
                        >
                          <strong style={{ color: "#0d9488" }}>AI Step-by-Step Elaboration:</strong>
                          <div style={{ marginTop: "4px" }}>{elaborations[q.id]}</div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
              {activeQuiz.questions.map((q, idx) => (
                <div key={q.id} style={{ padding: "14px", borderRadius: "12px", border: "1px solid var(--border-color)" }}>
                  <p style={{ margin: "0 0 10px", fontWeight: 700, fontSize: "14.5px" }}>
                    {idx + 1}. {q.question_text}
                  </p>
                  <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                    {q.options.map((opt, optIdx) => (
                      <label
                        key={optIdx}
                        style={{
                          display: "flex",
                          alignItems: "center",
                          gap: "10px",
                          padding: "9px 12px",
                          borderRadius: "10px",
                          background: answers[q.id] === optIdx ? "rgba(75, 107, 251, 0.12)" : "var(--bg-input)",
                          cursor: "pointer",
                          fontSize: "13.5px",
                        }}
                      >
                        <input
                          type="radio"
                          name={`q_${q.id}`}
                          checked={answers[q.id] === optIdx}
                          onChange={() => setAnswers((prev) => ({ ...prev, [q.id]: optIdx }))}
                        />
                        <span>{opt}</span>
                      </label>
                    ))}
                  </div>
                </div>
              ))}
              <button type="submit" disabled={loading} className="ku-btn-primary" style={{ alignSelf: "flex-start" }}>
                {loading ? "Grading..." : "Submit Quiz"}
              </button>
            </form>
          )}
        </div>
      ) : (
        <>
          <div className="ku-quiz-grid" style={{ marginBottom: "24px" }}>
            {quizzes.map((q) => (
              <div key={q.id} className="ku-card" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: "12px" }}>
                <div>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "11.5px", fontWeight: 700, color: "var(--brand-emerald)", gap: "6px" }}>
                    <span>{q.course_code} · {q.campus}</span>
                    {q.is_ai_generated ? (
                      <span style={{ padding: "2px 8px", borderRadius: "999px", background: "rgba(75, 107, 251, 0.14)", color: "#4b6bfb" }}>
                        AI DAILY · {q.quiz_date || "TODAY"}
                      </span>
                    ) : (
                      <span>{q.difficulty}</span>
                    )}
                  </div>
                  <h3 style={{ margin: "8px 0 6px", fontSize: "16.5px", display: "flex", alignItems: "center", gap: "8px" }}>
                    <Code2 size={18} color="#4b6bfb" />
                    {q.title}
                  </h3>
                  {(q.department || q.course_name) && (
                    <div style={{ fontSize: "11.5px", color: "var(--text-muted)", marginBottom: "4px" }}>
                      {q.department}{q.course_name ? ` · ${q.course_name}` : ""}{q.course_unit_name ? ` · ${q.course_unit_name}` : ""}
                    </div>
                  )}
                  <p style={{ margin: 0, fontSize: "13px", color: "var(--text-muted)" }}>{q.description}</p>
                </div>

                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingTop: "10px", borderTop: "1px solid var(--border-color)" }}>
                  <span style={{ fontSize: "12px", color: "var(--text-muted)", display: "flex", alignItems: "center", gap: "4px" }}>
                    <Clock size={13} /> {q.question_count} Qs · {q.time_limit_minutes} min
                  </span>
                  <button type="button" onClick={() => startQuiz(q.id)} className="ku-btn-primary" style={{ padding: "8px 14px", fontSize: "12.5px" }}>
                    Start Quiz
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: "16px" }}>
            <div className="ku-card">
              <h3 style={{ margin: "0 0 12px", fontSize: "15.5px", display: "flex", alignItems: "center", gap: "8px" }}>
                <Award size={18} color="#10b981" /> Campus Standings
              </h3>
              {leaderboard.length === 0 ? (
                <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>No attempts recorded yet.</p>
              ) : (
                <div className="ku-table-wrap">
                  <table className="ku-table">
                    <thead>
                      <tr>
                        <th>Campus</th>
                        <th>Attempts</th>
                        <th>Avg Score</th>
                      </tr>
                    </thead>
                    <tbody>
                      {leaderboard.map((row) => (
                        <tr key={row.campus}>
                          <td><strong>{row.campus}</strong></td>
                          <td>{row.attempts}</td>
                          <td>{Number(row.avg_score || 0).toFixed(1)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="ku-card">
              <h3 style={{ margin: "0 0 12px", fontSize: "15.5px" }}>Your Recent Attempts</h3>
              {attempts.length === 0 ? (
                <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>Solve a quiz above to see your history.</p>
              ) : (
                <div className="ku-table-wrap">
                  <table className="ku-table">
                    <thead>
                      <tr>
                        <th>Course</th>
                        <th>Score</th>
                        <th>Campus</th>
                      </tr>
                    </thead>
                    <tbody>
                      {attempts.slice(0, 6).map((a) => (
                        <tr key={a.id}>
                          <td>{a.course_code}</td>
                          <td><strong>{a.score}/{a.total}</strong></td>
                          <td>{a.campus}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </>
      )}

      <ShareToMessengerModal
        open={Boolean(sharePayload)}
        payload={sharePayload}
        onClose={() => setSharePayload(null)}
        onShared={(thread) => {
          onToast?.(`Shared quiz scorecard to ${thread.title || thread.recipient?.full_name || "Messenger"}`);
        }}
      />
    </div>
  );
}
