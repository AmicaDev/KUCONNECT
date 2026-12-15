import React, { useEffect, useRef, useState } from "react";
import { Bot, Calculator, Check, Copy, FileCheck2, Flag, Headphones, Send, Share2, Sparkles, ThumbsDown, ThumbsUp } from "lucide-react";
import { api } from "../api";
import CgpaSimulatorModal from "../components/CgpaSimulatorModal";
import ShareToMessengerModal from "../components/ShareToMessengerModal";
import TalkToStaffModal from "../components/TalkToStaffModal";
import { copyToClipboard, getChatTypographyStyle } from "../utils/chatAppearance";
import { openPrintableActionChecklist } from "../utils/checklistPdf";

const STARTER_SUGGESTIONS = [
  "What are the tuition fees for undergraduate degrees at Kampala University?",
  "What are the bank accounts for Ggaba, Jinja, Masaka, Mutundwe, and Luwero campuses?",
  "What are the admission requirements for a Bachelor's degree?",
  "Write a simple Python function to check if a number is even or odd",
];

export function ChatbotPage({
  activeSessionId,
  onSessionCreated,
  onOpenGeneratedQuiz,
  onToast,
  prefs,
  profile,
}) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [copiedId, setCopiedId] = useState(null);
  const [flaggedIds, setFlaggedIds] = useState({});
  const [quizBusyId, setQuizBusyId] = useState(null);
  const [sharePayload, setSharePayload] = useState(null);
  const [cgpaOpen, setCgpaOpen] = useState(false);
  const [staffOpen, setStaffOpen] = useState(false);
  const [staffSubject, setStaffSubject] = useState("");
  const endRef = useRef(null);
  const textareaRef = useRef(null);
  const chatTypography = getChatTypographyStyle(prefs);

  const handleCopy = async (msg) => {
    const ok = await copyToClipboard(msg.content || "");
    if (ok) {
      const key = msg.id || msg.public_id;
      setCopiedId(key);
      setTimeout(() => setCopiedId((prev) => (prev === key ? null : prev)), 1800);
    }
  };

  useEffect(() => {
    if (!activeSessionId) {
      setMessages([]);
      setError("");
      return;
    }
    setError("");
    api
      .getChatSessionMessages(activeSessionId)
      .then((data) => {
        const list = Array.isArray(data) ? data : data?.results || [];
        setMessages(list);
      })
      .catch((err) => setError(err.message || "Could not load conversation."));
  }, [activeSessionId]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length]);

  const adjustTextareaHeight = () => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 220)}px`;
  };

  const handleSend = async (e, overrideText = null) => {
    e?.preventDefault();
    const raw = typeof overrideText === "string" ? overrideText : input;
    if (!raw.trim() || sending) return;
    const text = raw.trim();
    if (typeof overrideText !== "string") {
      setInput("");
      if (textareaRef.current) {
        textareaRef.current.style.height = "24px";
      }
    }
    setError("");
    setSending(true);
    try {
      const res = await api.sendChatMessage(text, activeSessionId);
      if (res.session?.public_id && !activeSessionId) {
        onSessionCreated?.(res.session.public_id);
      }
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
    } catch (err) {
      setError(err.message || "Failed to get AI response.");
    } finally {
      setSending(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleFeedback = async (msgPublicId, rating) => {
    try {
      await api.sendChatFeedback(msgPublicId, rating);
    } catch {
      // ignore duplicate
    }
  };

  return (
    <div className="ku-chat-bg-host" style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: 0, overflow: "hidden" }}>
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
      <div className="msg-chat-messages" style={{ maxWidth: "880px", width: "100%", margin: "0 auto" }}>
        {messages.length === 0 ? (
          <div style={{ margin: "auto", textAlign: "center", maxWidth: "560px", padding: "24px" }}>
            <div
              style={{
                width: "56px",
                height: "56px",
                borderRadius: "16px",
                background: "rgba(16, 185, 129, 0.14)",
                color: "#10b981",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                margin: "0 auto 14px",
              }}
            >
              <Bot size={28} />
            </div>
            <h2 style={{ margin: "0 0 8px", fontSize: "20px" }}>KuEnquiry AI Tutor</h2>
            <p style={{ margin: "0 0 18px", fontSize: "13.5px", color: "var(--text-muted)" }}>
              Ask any Kampala University enquiry (tuition, admissions, bank accounts across campuses)
              or solve fundamental problems in Python, JavaScript, Java, VB.NET, and Databases.
            </p>
            <div className="ku-suggestions-wrap" style={{ justifyContent: "center" }}>
              {STARTER_SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  type="button"
                  disabled={sending}
                  onClick={() => handleSend(null, s)}
                  className="ku-suggestion-chip"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((m) => {
            const isUser = m.sender === "USER";
            const msgKey = m.id || m.public_id;
            const isCopied = copiedId === msgKey;
            return (
              <div key={msgKey} className={`msg-bubble-row ${isUser ? "me" : ""}`}>
                <div className={`msg-bubble-col ${isUser ? "me" : ""}`}>
                  <div className={`msg-bubble ${isUser ? "me" : "other"}`} style={chatTypography}>
                    <div style={{ whiteSpace: "pre-wrap", ...chatTypography }}>{m.content}</div>
                    {!isUser && Array.isArray(m.sources) && m.sources.length > 0 && !/^\s*(?:\*\*)?Source:/im.test(m.content || "") && (() => {
                      const uniqueSources = [];
                      const seenSrc = new Set();
                      for (const src of m.sources) {
                        const label = src.title || src.source_name || "Kampala University Document";
                        if (seenSrc.has(label)) continue;
                        seenSrc.add(label);
                        uniqueSources.push(label);
                      }
                      return (
                        <div
                          style={{
                            marginTop: "10px",
                            paddingTop: "8px",
                            borderTop: "1px solid var(--border-color)",
                            fontSize: "11.5px",
                            color: "var(--text-muted)",
                          }}
                        >
                          <strong>Source:</strong> {uniqueSources.join(" · ")}
                        </div>
                      );
                    })()}
                  </div>
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: "8px",
                      marginTop: "4px",
                      fontSize: "11px",
                      color: "var(--text-muted)",
                      justifyContent: isUser ? "flex-end" : "flex-start",
                    }}
                  >
                    <button
                      type="button"
                      onClick={() => handleCopy(m)}
                      className="ku-copy-btn"
                      title="Copy text"
                    >
                      {isCopied ? <Check size={11} /> : <Copy size={11} />}
                      {isCopied ? "Copied" : "Copy"}
                    </button>
                    {!isUser && (
                      <>
                        <span>{m.provider ? `AI: ${m.provider}` : "Verified"}</span>
                        <button
                          type="button"
                          onClick={() => handleFeedback(m.public_id, "UP")}
                          className="msg-icon-btn"
                          style={{ width: "24px", height: "24px" }}
                          title="Helpful"
                        >
                          <ThumbsUp size={12} />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleFeedback(m.public_id, "DOWN")}
                          className="msg-icon-btn"
                          style={{ width: "24px", height: "24px" }}
                          title="Not helpful"
                        >
                          <ThumbsDown size={12} />
                        </button>
                        <button
                          type="button"
                          disabled={quizBusyId === (m.id || m.public_id)}
                          onClick={async () => {
                            const key = m.id || m.public_id;
                            setQuizBusyId(key);
                            try {
                              const topicLine = (m.content || "").split("\n")[0].replace(/[#*`]/g, "").trim().slice(0, 90) || "Kampala University Study Topic";
                              const res = await api.quizMeFromTopic({
                                topic: topicLine,
                                content: m.content || "",
                                num_questions: 5,
                              });
                              if (res?.quiz && onOpenGeneratedQuiz) {
                                onOpenGeneratedQuiz(res.quiz);
                              }
                            } catch (err) {
                              setError(err.message || "Could not generate practice quiz.");
                            } finally {
                              setQuizBusyId(null);
                            }
                          }}
                          className="ku-copy-btn"
                          title="Generate a 5-question practice quiz on this explanation"
                        >
                          <Sparkles size={11} />
                          {quizBusyId === (m.id || m.public_id) ? "Generating..." : "Quiz Me"}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            const title = (m.content || "").split("\n")[0].replace(/[#*`]/g, "").trim().slice(0, 100) || "KuEnquiry Action Checklist";
                            const opened = openPrintableActionChecklist(m.content || "", { title, profile });
                            if (!opened) setError("Please allow pop-ups to open the printable PDF checklist.");
                          }}
                          className="ku-copy-btn"
                          title="Export as offline-ready printable PDF action checklist"
                        >
                          <FileCheck2 size={11} />
                          Checklist PDF
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            const title = (m.content || "").split("\n")[0].replace(/[#*`]/g, "").trim().slice(0, 100) || "KuEnquiry AI Answer";
                            setSharePayload({
                              message_type: "AI_CARD",
                              body: title,
                              metadata: {
                                title,
                                summary: (m.content || "").slice(0, 700),
                              },
                            });
                          }}
                          className="ku-copy-btn"
                          title="Share this AI answer to Messenger"
                        >
                          <Share2 size={11} />
                          Share
                        </button>
                        {m.escalation_offered && (
                          <button
                            type="button"
                            onClick={() => {
                              setStaffSubject((m.topic || "AI Escalation Enquiry").slice(0, 120));
                              setStaffOpen(true);
                            }}
                            className="ku-copy-btn"
                            style={{ color: "#4b6bfb", borderColor: "rgba(75,107,251,0.4)" }}
                            title="Open a tracked support ticket with full chat transcript attached"
                          >
                            <Headphones size={11} />
                            Talk to Staff
                          </button>
                        )}
                        <button
                          type="button"
                          disabled={!m.public_id || flaggedIds[m.public_id]}
                          onClick={async () => {
                            if (!m.public_id) return;
                            await api.flagAiResponse(m.public_id, "HALLUCINATION", "Flagged by user from AI Chatbot").catch(() => {});
                            setFlaggedIds((prev) => ({ ...prev, [m.public_id]: true }));
                          }}
                          className="ku-copy-btn"
                          title="Flag AI response for Moderator review"
                        >
                          <Flag size={11} />
                          {flaggedIds[m.public_id] ? "Flagged" : "Flag"}
                        </button>
                      </>
                    )}
                  </div>
                  {!isUser && Array.isArray(m.suggestions) && m.suggestions.length > 0 && (
                    <div style={{ marginTop: "6px" }}>
                      <div style={{ fontSize: "11px", fontWeight: 600, color: "var(--text-muted)", marginBottom: "4px" }}>
                        More help options:
                      </div>
                      <div className="ku-suggestions-wrap" style={{ marginTop: 0 }}>
                        {m.suggestions.map((opt) => (
                          <button
                            key={opt}
                            type="button"
                            disabled={sending}
                            onClick={() => handleSend(null, opt)}
                            className="ku-suggestion-chip"
                          >
                            {opt}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}
        <div ref={endRef} />
      </div>

      {/* Auto-Expanding Downward Textarea Composer */}
      <div className="msg-composer">
        <div style={{ maxWidth: "880px", margin: "0 auto" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "6px", flexWrap: "wrap" }}>
            <button
              type="button"
              onClick={() => setCgpaOpen(true)}
              className="ku-copy-btn"
              style={{ padding: "4px 10px", fontSize: "11.5px", color: "#0d9488", borderColor: "rgba(13,148,136,0.4)" }}
              title="Simulate semester GPA, retakes, and Honours classification"
            >
              <Calculator size={13} /> CGPA &amp; Retake Simulator
            </button>
            <button
              type="button"
              onClick={() => {
                setStaffSubject("");
                setStaffOpen(true);
              }}
              className="ku-copy-btn"
              style={{ padding: "4px 10px", fontSize: "11.5px", color: "#4b6bfb", borderColor: "rgba(75,107,251,0.4)" }}
              title="Escalate to Finance, Registry, or ICT with full chat transcript"
            >
              <Headphones size={13} /> Talk to Staff / My Tickets
            </button>
          </div>
          {error && <p style={{ margin: "0 0 6px", fontSize: "12px", color: "var(--danger)" }}>{error}</p>}
          <form onSubmit={handleSend} className="msg-composer-form" style={{ alignItems: "flex-end" }}>
            <div className="ku-chat-textarea-wrap">
              <textarea
                ref={textareaRef}
                rows={1}
                value={input}
                onChange={(e) => {
                  setInput(e.target.value);
                  adjustTextareaHeight();
                }}
                onKeyDown={handleKeyDown}
                placeholder="Ask KuEnquiry AI... (Shift+Enter for new line)"
                className="ku-chat-textarea"
              />
            </div>
            <button type="submit" disabled={sending || !input.trim()} className="msg-send-btn" title="Send">
              <Send size={16} />
            </button>
          </form>
        </div>
      </div>

      <CgpaSimulatorModal open={cgpaOpen} onClose={() => setCgpaOpen(false)} />

      <TalkToStaffModal
        open={staffOpen}
        onClose={() => setStaffOpen(false)}
        sessionId={activeSessionId}
        defaultSubject={staffSubject}
        onCreated={(t) => onToast?.(`Support Ticket ${t.number} sent to ${t.department}`)}
      />

      <ShareToMessengerModal
        open={Boolean(sharePayload)}
        payload={sharePayload}
        onClose={() => setSharePayload(null)}
        onShared={(thread) => {
          onToast?.(`Shared AI answer to ${thread.title || thread.recipient?.full_name || "Messenger"}`);
        }}
      />
    </div>
  );
}
