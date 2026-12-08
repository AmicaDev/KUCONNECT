import React, { useEffect, useRef, useState } from "react";
import {
  BarChart2,
  Calendar,
  Camera,
  Check,
  CheckCheck,
  ChevronUp,
  Copy,
  CornerUpLeft,
  Download,
  FileText,
  Flag,
  Image as ImageIcon,
  LogOut,
  Mic,
  MicOff,
  Paperclip,
  Plus,
  Search,
  Send,
  Settings,
  SlidersHorizontal,
  Smile,
  Square,
  Star,
  Trash2,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { api } from "../api";
import { speakText, startDictation, stopSpeaking } from "../utils/audio";
import { copyToClipboard, getChatTypographyStyle } from "../utils/chatAppearance";
import { downloadImageWithLogo } from "../utils/imageDownload";
import { compressImageFile, getSupportedAudioMime } from "../utils/mediaCompress";
import { Avatar } from "./Avatar";
import { CameraCaptureModal } from "./CameraCaptureModal";

const EMOJIS = ["👍", "❤️", "😂", "🎓", "📚", "🔥", "✅", "🙏", "💡", "👏"];

export function ChatWorkspace({
  thread,
  messages,
  currentUser,
  prefs,
  typingUsers,
  onSendMessage,
  onTyping,
  onToggleStar,
  onVotePoll,
  onDeleteMessage,
  onReplyPrivately,
  initialPrivateQuote = null,
  onClearPrivateQuote,
  onDeleteThread,
  onUpdateThreadPrefs,
  onOpenThreadSettings,
  onOpenGlobalSearch,
  onOpenSettings,
  onRequestLogout,
  onBlockUser,
  onBackToList,
  mobileHidden,
}) {
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [speakingMsgId, setSpeakingMsgId] = useState(null);
  const [isDictating, setIsDictating] = useState(false);
  const [dictationError, setDictationError] = useState("");
  const [showMoreMenu, setShowMoreMenu] = useState(false);
  const [showEmojiMenu, setShowEmojiMenu] = useState(false);
  const [showAudioPopover, setShowAudioPopover] = useState(false);
  const [showAccountMenu, setShowAccountMenu] = useState(false);
  const [showPollModal, setShowPollModal] = useState(false);
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [copiedMsgId, setCopiedMsgId] = useState(null);
  const [reportedMsgIds, setReportedMsgIds] = useState({});
  const lastTypingPingRef = useRef(0);
  const [lightboxUrl, setLightboxUrl] = useState(null);
  const [lightboxName, setLightboxName] = useState("kuconnect-image.png");
  const [cameraOpen, setCameraOpen] = useState(false);
  const [replyToMsg, setReplyToMsg] = useState(null);
  const [msgActionTarget, setMsgActionTarget] = useState(null);
  const [deleteConfirmMsg, setDeleteConfirmMsg] = useState(null);

  // Voice Note MediaRecorder state
  const [recordingAudio, setRecordingAudio] = useState(false);
  const [audioSeconds, setAudioSeconds] = useState(0);
  const audioRecorderRef = useRef(null);
  const audioStreamRef = useRef(null);
  const audioChunksRef = useRef([]);
  const audioTimerRef = useRef(null);
  const audioCancelRef = useRef(false);

  // Swipe / Long-press refs
  const touchStateRef = useRef({ x: 0, y: 0, msgId: null, timer: null });
  const [swipingMsg, setSwipingMsg] = useState({ id: null, dx: 0 });

  // Outside-click refs for popovers
  const audioPopoverRef = useRef(null);
  const accountMenuRef = useRef(null);
  const moreMenuRef = useRef(null);
  const emojiMenuRef = useRef(null);
  const msgActionRef = useRef(null);
  const composerInputRef = useRef(null);

  const openMsgActionAt = (msg, isMe, clientX, clientY) => {
    const vw = typeof window !== "undefined" ? window.innerWidth : 400;
    const vh = typeof window !== "undefined" ? window.innerHeight : 700;
    const width = 224;
    const estHeight = 195;
    const left = Math.max(10, Math.min((clientX || vw / 2) - width / 2, vw - width - 10));
    const top = Math.max(10, Math.min(clientY || vh / 2, vh - estHeight - 10));
    setMsgActionTarget({ msg, isMe, left, top });
  };

  useEffect(() => {
    const anyOpen = showMoreMenu || showAudioPopover || showAccountMenu || showEmojiMenu || Boolean(msgActionTarget);
    if (!anyOpen) return;
    const onOutside = (e) => {
      if (showAudioPopover && audioPopoverRef.current && !audioPopoverRef.current.contains(e.target)) {
        setShowAudioPopover(false);
      }
      if (showAccountMenu && accountMenuRef.current && !accountMenuRef.current.contains(e.target)) {
        setShowAccountMenu(false);
      }
      if (showMoreMenu && moreMenuRef.current && !moreMenuRef.current.contains(e.target)) {
        setShowMoreMenu(false);
      }
      if (showEmojiMenu && emojiMenuRef.current && !emojiMenuRef.current.contains(e.target)) {
        setShowEmojiMenu(false);
      }
      if (msgActionTarget && msgActionRef.current && !msgActionRef.current.contains(e.target)) {
        setMsgActionTarget(null);
      }
    };
    const onKey = (e) => {
      if (e.key === "Escape") {
        setShowAudioPopover(false);
        setShowAccountMenu(false);
        setShowMoreMenu(false);
        setShowEmojiMenu(false);
        setMsgActionTarget(null);
        setDeleteConfirmMsg(null);
      }
    };
    document.addEventListener("mousedown", onOutside);
    document.addEventListener("touchstart", onOutside, { passive: true });
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onOutside);
      document.removeEventListener("touchstart", onOutside);
      document.removeEventListener("keydown", onKey);
    };
  }, [showMoreMenu, showAudioPopover, showAccountMenu, showEmojiMenu, msgActionTarget]);

  const [pollQuestion, setPollQuestion] = useState("");
  const [pollOptions, setPollOptions] = useState(["", ""]);
  const [inviteTitle, setInviteTitle] = useState("");
  const [inviteDate, setInviteDate] = useState("");
  const [inviteLocation, setInviteLocation] = useState("");

  const dictationRef = useRef(null);
  const imageInputRef = useRef(null);
  const fileInputRef = useRef(null);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, thread?.id]);

  const cancelAudioRecording = () => {
    audioCancelRef.current = true;
    if (audioTimerRef.current) clearInterval(audioTimerRef.current);
    audioTimerRef.current = null;
    if (audioRecorderRef.current && audioRecorderRef.current.state !== "inactive") {
      try {
        audioRecorderRef.current.stop();
      } catch {
        // ignore stop errors
      }
    }
    if (audioStreamRef.current) {
      audioStreamRef.current.getTracks().forEach((t) => t.stop());
      audioStreamRef.current = null;
    }
    setRecordingAudio(false);
    setAudioSeconds(0);
  };

  useEffect(() => {
    setReplyToMsg(null);
    setMsgActionTarget(null);
    return () => {
      stopSpeaking();
      dictationRef.current?.stop();
      cancelAudioRecording();
    };
  }, [thread?.id]);

  useEffect(() => {
    if (initialPrivateQuote && thread?.id === initialPrivateQuote.threadId) {
      setTimeout(() => composerInputRef.current?.focus(), 60);
    }
  }, [initialPrivateQuote, thread?.id]);

  const handleSend = async (e) => {
    e?.preventDefault();
    if (!thread || !text.trim() || sending) return;
    setSending(true);
    try {
      const prefix = initialPrivateQuote
        ? `[Private reply from ${initialPrivateQuote.groupTitle || "Group"}: "${initialPrivateQuote.snippet}"]\n`
        : "";
      await onSendMessage({
        body: `${prefix}${text.trim()}`,
        message_type: "TEXT",
        ...(replyToMsg ? { reply_to_id: replyToMsg.id } : {}),
      });
      setText("");
      setReplyToMsg(null);
      if (initialPrivateQuote) onClearPrivateQuote?.();
      onTyping(false);
    } finally {
      setSending(false);
    }
  };

  const handleFileSelected = async (file, type) => {
    if (!file || !thread) return;
    setSending(true);
    try {
      const processed = type === "IMAGE" ? await compressImageFile(file, { maxDim: 1280, quality: 0.72 }) : file;
      await onSendMessage({
        body: text.trim() || "",
        message_type: type,
        attachment: processed,
        ...(replyToMsg ? { reply_to_id: replyToMsg.id } : {}),
      });
      setText("");
      setReplyToMsg(null);
    } finally {
      setSending(false);
    }
  };

  const handleStartAudioRecording = async () => {
    setDictationError("");
    if (recordingAudio) {
      audioCancelRef.current = false;
      if (audioTimerRef.current) clearInterval(audioTimerRef.current);
      audioTimerRef.current = null;
      if (audioRecorderRef.current && audioRecorderRef.current.state !== "inactive") {
        audioRecorderRef.current.stop();
      }
      setRecordingAudio(false);
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setDictationError("Audio recording is unavailable on this browser. Switching to Voice Dictation.");
      handleToggleDictation();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      audioStreamRef.current = stream;
      audioCancelRef.current = false;
      audioChunksRef.current = [];
      const mime = getSupportedAudioMime();
      const opts = { audioBitsPerSecond: 32000 };
      if (mime) opts.mimeType = mime;
      let rec;
      try {
        rec = new MediaRecorder(stream, opts);
      } catch {
        rec = new MediaRecorder(stream);
      }
      audioRecorderRef.current = rec;
      rec.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) audioChunksRef.current.push(ev.data);
      };
      rec.onstop = async () => {
        if (audioStreamRef.current) {
          audioStreamRef.current.getTracks().forEach((t) => t.stop());
          audioStreamRef.current = null;
        }
        const wasCancelled = audioCancelRef.current;
        setRecordingAudio(false);
        setAudioSeconds(0);
        if (wasCancelled) return;
        const usedMime = rec.mimeType || mime || "audio/webm";
        const ext = usedMime.includes("mp4") ? "m4a" : usedMime.includes("ogg") ? "ogg" : "webm";
        const blob = new Blob(audioChunksRef.current, { type: usedMime });
        if (blob.size > 0) {
          const file = new File([blob], `voice-${Date.now()}.${ext}`, { type: usedMime });
          await handleFileSelected(file, "AUDIO");
        }
      };
      rec.start(250);
      setRecordingAudio(true);
      setAudioSeconds(0);
      audioTimerRef.current = setInterval(() => {
        setAudioSeconds((s) => s + 1);
      }, 1000);
    } catch {
      setDictationError("Microphone permission denied. Please allow microphone access to send voice notes.");
    }
  };

  const handleToggleSpeak = (msg) => {
    if (speakingMsgId === msg.id) {
      stopSpeaking();
      setSpeakingMsgId(null);
      return;
    }
    const rate = thread?.tts_speed || prefs.tts_speed || 1.0;
    speakText(msg.body || msg.attachment_name || "Attachment message", {
      rate,
      voiceName: prefs.tts_voice,
      onStart: () => setSpeakingMsgId(msg.id),
      onEnd: () => setSpeakingMsgId(null),
    });
  };

  const handleToggleDictation = () => {
    setDictationError("");
    if (isDictating) {
      dictationRef.current?.stop();
      setIsDictating(false);
      return;
    }
    const ctrl = startDictation(
      prefs.dictation_lang || "en-US",
      (chunk, isFinal) => {
        if (isFinal) setText((prev) => (prev ? `${prev} ${chunk}` : chunk));
      },
      (err) => setDictationError(err),
      () => setIsDictating(false)
    );
    if (ctrl) {
      dictationRef.current = ctrl;
      setIsDictating(true);
    }
  };

  const handleCreatePoll = async (e) => {
    e.preventDefault();
    const validOpts = pollOptions.map((o) => o.trim()).filter(Boolean);
    if (!pollQuestion.trim() || validOpts.length < 2) return;
    await onSendMessage({
      body: `Poll: ${pollQuestion.trim()}`,
      message_type: "POLL",
      metadata: {
        question: pollQuestion.trim(),
        options: validOpts.map((label) => ({ label, voters: [] })),
      },
    });
    setPollQuestion("");
    setPollOptions(["", ""]);
    setShowPollModal(false);
  };

  const handleCreateInvite = async (e) => {
    e.preventDefault();
    if (!inviteTitle.trim()) return;
    await onSendMessage({
      body: `Study Session Invite: ${inviteTitle.trim()}`,
      message_type: "STUDY_INVITE",
      metadata: {
        title: inviteTitle.trim(),
        date: inviteDate,
        location: inviteLocation || "Main Library / Online",
      },
    });
    setInviteTitle("");
    setInviteDate("");
    setInviteLocation("");
    setShowInviteModal(false);
  };

  const chatTypography = getChatTypographyStyle(prefs);
  const isGroup = thread?.thread_type === "GROUP" || thread?.thread_type === "CAMPUS_CHANNEL";
  const threadTitle = thread
    ? isGroup
      ? thread.title || "Study Group"
      : thread.recipient?.display_name || "Conversation"
    : "";

  const handleCopyMessage = async (msg) => {
    const didCopy = await copyToClipboard(msg.body || msg.attachment_name || "");
    if (didCopy) {
      setCopiedMsgId(msg.id);
      setTimeout(() => setCopiedMsgId((prev) => (prev === msg.id ? null : prev)), 1800);
    }
  };

  return (
    <main className={`msg-chat-pane ku-chat-bg-host ${mobileHidden ? "mobile-hidden" : ""}`}>
      {currentUser?.chat_background_url && (
        <>
          <div
            className="ku-chat-bg-layer"
            style={{ backgroundImage: `url(${currentUser.chat_background_url})` }}
            aria-hidden="true"
          />
          <div className="ku-chat-bg-scrim" aria-hidden="true" />
        </>
      )}
      <header className="msg-chat-header">
        <div style={{ display: "flex", alignItems: "center", gap: "10px", minWidth: 0 }}>
          {onBackToList && (
            <button type="button" onClick={onBackToList} className="msg-icon-btn msg-back-btn" title="Back to threads">
              ←
            </button>
          )}
          {thread ? (
            <>
              <Avatar
                name={threadTitle}
                url={thread.recipient?.avatar_url}
                color={isGroup ? thread.avatar_color : thread.recipient?.avatar_color}
                size="md"
                status={thread.recipient?.availability_status}
                showStatus={!isGroup}
              />
              <div style={{ minWidth: 0 }}>
                <h2 style={{ margin: 0, fontSize: "15px", fontWeight: 700, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {threadTitle}
                </h2>
                <p style={{ margin: 0, fontSize: "11.5px", color: "var(--text-muted)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {typingUsers.length > 0 ? (
                    <span style={{ color: "var(--brand-blue)", fontWeight: 600 }}>
                      {typingUsers.join(", ")} {typingUsers.length === 1 ? "is" : "are"} typing...
                    </span>
                  ) : isGroup ? (
                    `${thread.participants_list?.length || 1} members${thread.reason ? ` · ${thread.reason}` : ""} · ${thread.is_muted ? "Muted" : "Active"}`
                  ) : (
                    <>
                      {thread.recipient?.programme || thread.recipient?.role || "Student"} ·{" "}
                      <span
                        style={{
                          color: thread.recipient?.availability_status === "ONLINE" ? "#10b981" : "var(--text-muted)",
                          fontWeight: 600,
                        }}
                      >
                        {thread.recipient?.availability_status === "ONLINE"
                          ? "Online"
                          : thread.recipient?.last_seen
                          ? `Offline · Last seen ${new Date(thread.recipient.last_seen).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`
                          : "Offline"}
                      </span>
                    </>
                  )}
                </p>
              </div>
            </>
          ) : (
            <span style={{ fontWeight: 700, fontSize: "14px" }}>KU Connect Student Messenger</span>
          )}
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "4px", position: "relative" }}>
          <button type="button" onClick={onOpenGlobalSearch} title="Global Search" className="msg-icon-btn">
            <Search size={17} />
          </button>

          {thread && (
            <>
              <div ref={audioPopoverRef} style={{ position: "relative" }}>
                <button
                  type="button"
                  onClick={() => setShowAudioPopover((v) => !v)}
                  title="Chat & Audio Preferences"
                  className="msg-icon-btn"
                >
                  <SlidersHorizontal size={17} />
                </button>
                {showAudioPopover && (
                  <div className="msg-popover" style={{ width: "240px", padding: "14px" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
                      <span style={{ fontSize: "11px", fontWeight: 800, textTransform: "uppercase", color: "var(--text-muted)" }}>
                        Thread Audio &amp; Alerts
                      </span>
                      <button type="button" onClick={() => setShowAudioPopover(false)} className="msg-icon-btn" style={{ width: "22px", height: "22px" }}>
                        <X size={13} />
                      </button>
                    </div>
                    <label style={{ display: "flex", justifyContent: "space-between", fontSize: "12.5px", padding: "6px 0" }}>
                      <span>Auto-read incoming</span>
                      <input
                        type="checkbox"
                        checked={thread.tts_auto_read ?? prefs.auto_read_tts}
                        onChange={(e) => onUpdateThreadPrefs({ tts_auto_read: e.target.checked })}
                      />
                    </label>
                    <label style={{ display: "flex", justifyContent: "space-between", fontSize: "12.5px", padding: "6px 0" }}>
                      <span>Mute notifications</span>
                      <input
                        type="checkbox"
                        checked={thread.is_muted}
                        onChange={(e) => onUpdateThreadPrefs({ is_muted: e.target.checked })}
                      />
                    </label>
                    <div style={{ marginTop: "8px" }}>
                      <span style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>TTS Speed</span>
                      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "4px", marginTop: "6px" }}>
                        {[0.75, 1.0, 1.25, 1.5].map((spd) => (
                          <button
                            key={spd}
                            type="button"
                            onClick={() => onUpdateThreadPrefs({ tts_speed: spd })}
                            style={{
                              padding: "5px 0",
                              borderRadius: "8px",
                              border: "none",
                              fontSize: "11px",
                              fontWeight: 700,
                              background: (thread.tts_speed || prefs.tts_speed) === spd ? "var(--brand-blue)" : "var(--bg-input)",
                              color: (thread.tts_speed || prefs.tts_speed) === spd ? "#fff" : "var(--text-primary)",
                            }}
                          >
                            {spd}x
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </div>

              <button type="button" onClick={onOpenThreadSettings} title="Group / Thread Settings" className="msg-icon-btn">
                <Settings size={17} />
              </button>

              <button
                type="button"
                onClick={() => onDeleteThread(thread)}
                title="Delete Conversation"
                className="msg-icon-btn"
                style={{ color: "var(--danger)" }}
              >
                <Trash2 size={17} />
              </button>
            </>
          )}

          <div ref={accountMenuRef} style={{ position: "relative" }}>
            <button
              type="button"
              onClick={() => setShowAccountMenu((v) => !v)}
              title="Account Menu"
              style={{ border: "none", background: "transparent", padding: "2px", borderRadius: "50%" }}
            >
              <Avatar
                name={currentUser?.display_name || currentUser?.username || "Student"}
                url={currentUser?.avatar_url}
                color={currentUser?.avatar_color}
                size="sm"
                status={currentUser?.availability_status || "ONLINE"}
                showStatus
              />
            </button>
            {showAccountMenu && (
              <>
                <div className="msg-profile-popover-backdrop" onClick={() => setShowAccountMenu(false)} aria-hidden="true" />
                <div className="msg-profile-popover" onClick={(e) => e.stopPropagation()}>
                  <div style={{ padding: "8px 10px 10px", borderBottom: "1px solid var(--border-color)", marginBottom: "4px" }}>
                    <div style={{ fontWeight: 700, fontSize: "13.5px" }}>{currentUser?.display_name}</div>
                    <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>@{currentUser?.username}</div>
                    <div style={{ display: "inline-flex", alignItems: "center", gap: "5px", marginTop: "4px", fontSize: "11.5px", fontWeight: 600, color: currentUser?.availability_status === "OFFLINE" ? "var(--text-muted)" : "#10b981" }}>
                      <span style={{ width: "7px", height: "7px", borderRadius: "50%", background: currentUser?.availability_status === "OFFLINE" ? "#94a3b8" : "#10b981" }} />
                      {currentUser?.availability_status === "OFFLINE" ? "Offline" : "Online"}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setShowAccountMenu(false);
                      onOpenSettings("profile");
                    }}
                    className="msg-popover-item"
                  >
                    <Settings size={14} /> Profile &amp; All Settings
                  </button>
                  {!isGroup && thread?.recipient?.username && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowAccountMenu(false);
                        onBlockUser(thread.recipient.username);
                      }}
                      className="msg-popover-item"
                      style={{ color: "#d97706" }}
                    >
                      Block {thread.recipient.display_name}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setShowAccountMenu(false);
                      onRequestLogout();
                    }}
                    className="msg-popover-item danger"
                  >
                    <LogOut size={14} /> Log Out
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      </header>

      {!thread ? (
        <div style={{ margin: "auto", textAlign: "center", padding: "32px", maxWidth: "420px" }}>
          <h3 style={{ margin: "0 0 8px", fontSize: "18px" }}>Welcome to KU Connect Messenger</h3>
          <p style={{ margin: 0, fontSize: "13.5px", color: "var(--text-muted)" }}>
            Select a conversation from the left or start a new chat with a registered student. Use{" "}
            <code>@ai</code> in any chat for grounded Kampala University guidance.
          </p>
        </div>
      ) : (
        <div className="msg-chat-messages" onScroll={() => msgActionTarget && setMsgActionTarget(null)}>
          {(thread.is_locked || thread.is_readonly_announcements) && (
            <div style={{ padding: "8px 12px", borderRadius: "10px", background: "rgba(245, 158, 11, 0.14)", color: "#b45309", fontSize: "12px", fontWeight: 700, textAlign: "center" }}>
              {thread.is_locked
                ? "This thread is currently locked by a Moderator."
                : "Official Class Announcements Channel (read-only for students)."}
            </div>
          )}
          {messages.length === 0 ? (
            <div style={{ textAlign: "center", padding: "40px", fontSize: "13.5px", color: "var(--text-muted)" }}>
              No messages in this thread yet. Say hello!
            </div>
          ) : (
            messages.map((m) => {
              const isMe = m.sender_username === currentUser?.username && !m.is_ai_response;
              const isSpeaking = speakingMsgId === m.id;
              const totalVotes = (m.metadata?.options || []).reduce((acc, o) => acc + (o.voters?.length || 0), 0);
              const dragOffset = swipingMsg.id === m.id ? swipingMsg.dx : 0;

              return (
                <div
                  key={m.id}
                  className={`msg-bubble-row ${isMe ? "me" : ""}`}
                  style={dragOffset ? { transform: `translateX(${dragOffset}px)` } : undefined}
                  onContextMenu={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    openMsgActionAt(m, isMe, e.clientX, e.clientY);
                  }}
                  onTouchStart={(e) => {
                    const touch = e.touches?.[0];
                    if (!touch) return;
                    if (touchStateRef.current.timer) clearTimeout(touchStateRef.current.timer);
                    const tx = touch.clientX;
                    const ty = touch.clientY;
                    const timer = setTimeout(() => {
                      openMsgActionAt(m, isMe, tx, ty);
                    }, 460);
                    touchStateRef.current = { x: tx, y: ty, msgId: m.id, timer };
                  }}
                  onTouchMove={(e) => {
                    const touch = e.touches?.[0];
                    if (!touch || touchStateRef.current.msgId !== m.id) return;
                    const dx = touch.clientX - touchStateRef.current.x;
                    const dy = touch.clientY - touchStateRef.current.y;
                    if (Math.abs(dx) > 10 || Math.abs(dy) > 10) {
                      if (touchStateRef.current.timer) clearTimeout(touchStateRef.current.timer);
                    }
                    if (Math.abs(dx) > Math.abs(dy) && Math.abs(dx) > 14) {
                      setSwipingMsg({ id: m.id, dx: Math.max(-72, Math.min(72, dx)) });
                    }
                  }}
                  onTouchEnd={() => {
                    if (touchStateRef.current.timer) clearTimeout(touchStateRef.current.timer);
                    const finalDx = swipingMsg.id === m.id ? swipingMsg.dx : 0;
                    setSwipingMsg({ id: null, dx: 0 });
                    touchStateRef.current = { x: 0, y: 0, msgId: null, timer: null };
                    if (finalDx > 52) {
                      setReplyToMsg(m);
                    } else if (finalDx < -52) {
                      setDeleteConfirmMsg({ msg: m, isMe });
                    }
                  }}
                >
                  {!isMe && (
                    <Avatar
                      name={m.is_ai_response ? "KU AI" : m.sender_name}
                      url={m.sender_avatar_url}
                      color={m.is_ai_response ? "#4b6bfb" : m.sender_avatar_color}
                      size="sm"
                    />
                  )}
                  <div className={`msg-bubble-col ${isMe ? "me" : ""}`}>
                    {!isMe && (
                      <span style={{ fontSize: "11px", fontWeight: 600, color: "var(--text-muted)", marginBottom: "3px" }}>
                        {m.is_ai_response ? "KU AI Assistant" : m.sender_name}
                      </span>
                    )}

                    <div style={{ display: "flex", alignItems: "center", gap: "6px", flexDirection: isMe ? "row-reverse" : "row" }}>
                      <div
                        className={`msg-bubble ${isMe ? "me" : "other"} ${prefs.density === "compact" ? "compact" : ""}`}
                        style={chatTypography}
                      >
                        {m.reply_to_preview && (
                          <div className="msg-reply-quote">
                            <div style={{ fontWeight: 700 }}>{m.reply_to_preview.sender_name || "Reply"}</div>
                            <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: "240px" }}>
                              {m.reply_to_preview.body}
                            </div>
                          </div>
                        )}

                        {m.deleted_for_everyone ? (
                          <div style={{ fontStyle: "italic", opacity: 0.72 }}>This message was deleted</div>
                        ) : (
                          <>
                            {m.message_type === "IMAGE" && m.attachment_url && (
                              <div style={{ marginBottom: "6px" }}>
                                {prefs.auto_download_media === "manual" ? (
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setLightboxUrl(m.attachment_url);
                                      setLightboxName(m.attachment_name || "kuconnect-image.png");
                                    }}
                                    style={{ background: "rgba(0,0,0,0.1)", border: "none", padding: "6px 10px", borderRadius: "8px", fontSize: "12px" }}
                                  >
                                    Load Image: {m.attachment_name}
                                  </button>
                                ) : (
                                  <div>
                                    <img
                                      src={m.attachment_url}
                                      alt={m.attachment_name || "Uploaded"}
                                      onClick={() => {
                                        setLightboxUrl(m.attachment_url);
                                        setLightboxName(m.attachment_name || "kuconnect-image.png");
                                      }}
                                      style={{ maxHeight: "240px", maxWidth: "100%", borderRadius: "10px", cursor: "pointer", display: "block" }}
                                    />
                                    <button
                                      type="button"
                                      onClick={() => downloadImageWithLogo(m.attachment_url, m.attachment_name || "kuconnect-image.png")}
                                      style={{
                                        marginTop: "6px",
                                        display: "inline-flex",
                                        alignItems: "center",
                                        gap: "5px",
                                        border: "none",
                                        borderRadius: "8px",
                                        padding: "4px 9px",
                                        fontSize: "11.5px",
                                        fontWeight: 600,
                                        background: "rgba(0,0,0,0.18)",
                                        color: "inherit",
                                      }}
                                    >
                                      <Download size={12} /> Download
                                    </button>
                                  </div>
                                )}
                              </div>
                            )}

                            {m.message_type === "AUDIO" && m.attachment_url && (
                              <div style={{ marginBottom: "6px" }}>
                                <audio controls preload="metadata" src={m.attachment_url} style={{ maxWidth: "240px", height: "36px" }} />
                              </div>
                            )}

                            {m.message_type === "VIDEO" && m.attachment_url && (
                              <div style={{ marginBottom: "6px" }}>
                                <video controls playsInline preload="metadata" src={m.attachment_url} style={{ maxWidth: "260px", maxHeight: "220px", borderRadius: "10px", display: "block" }} />
                              </div>
                            )}

                            {m.message_type === "FILE" && m.attachment_url && (
                              <a
                                href={m.attachment_url}
                                target="_blank"
                                rel="noreferrer"
                                style={{
                                  display: "flex",
                                  alignItems: "center",
                                  gap: "8px",
                                  padding: "8px 10px",
                                  borderRadius: "10px",
                                  background: "rgba(0,0,0,0.08)",
                                  fontSize: "12.5px",
                                  marginBottom: "6px",
                                }}
                              >
                                <FileText size={16} />
                                <span>{m.attachment_name || "Document"}</span>
                              </a>
                            )}

                            {m.message_type === "POLL" && m.metadata?.options && (
                              <div style={{ minWidth: "210px" }}>
                                <p style={{ margin: "0 0 8px", fontWeight: 700 }}>{m.metadata.question}</p>
                                {m.metadata.options.map((opt, idx) => {
                                  const votes = opt.voters?.length || 0;
                                  const pct = totalVotes > 0 ? Math.round((votes / totalVotes) * 100) : 0;
                                  const voted = currentUser ? opt.voters?.includes(currentUser.username) : false;
                                  return (
                                    <button
                                      key={idx}
                                      type="button"
                                      onClick={() => onVotePoll(m.id, idx)}
                                      style={{
                                        width: "100%",
                                        display: "flex",
                                        justifyContent: "space-between",
                                        padding: "7px 10px",
                                        marginBottom: "5px",
                                        borderRadius: "8px",
                                        border: voted ? "1px solid #10b981" : "1px solid rgba(148,163,184,0.35)",
                                        background: voted ? "rgba(16,185,129,0.2)" : "rgba(0,0,0,0.06)",
                                        fontSize: "12px",
                                        fontWeight: voted ? 700 : 500,
                                      }}
                                    >
                                      <span>{opt.label}</span>
                                      <span>{pct}% ({votes})</span>
                                    </button>
                                  );
                                })}
                              </div>
                            )}

                            {m.message_type === "STUDY_INVITE" && (
                              <div style={{ padding: "8px 10px", borderRadius: "10px", background: "rgba(0,0,0,0.08)", marginBottom: "6px", fontSize: "12.5px" }}>
                                <div style={{ display: "flex", alignItems: "center", gap: "6px", fontWeight: 700 }}>
                                  <Calendar size={14} /> {m.metadata?.title || "Study Session"}
                                </div>
                                {m.metadata?.date && <div>When: {m.metadata.date}</div>}
                                {m.metadata?.location && <div>Where: {m.metadata.location}</div>}
                              </div>
                            )}

                            {m.body && <div style={{ whiteSpace: "pre-wrap" }}>{m.body}</div>}
                          </>
                        )}
                      </div>

                      <button
                        type="button"
                        onClick={(e) => {
                          e.preventDefault();
                          e.stopPropagation();
                          const rect = e.currentTarget.getBoundingClientRect();
                          openMsgActionAt(m, isMe, rect.left + rect.width / 2, rect.bottom + 6);
                        }}
                        className="msg-hover-chevron"
                        title="Message options (Reply / Delete)"
                        aria-label="Message options"
                      >
                        <ChevronUp size={14} />
                      </button>
                    </div>

                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginTop: "4px", fontSize: "11px", color: "var(--text-muted)" }}>
                      <span>{new Date(m.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span>

                      <button
                        type="button"
                        onClick={() => handleToggleSpeak(m)}
                        style={{
                          display: "inline-flex",
                          alignItems: "center",
                          gap: "4px",
                          padding: "2px 8px",
                          borderRadius: "999px",
                          border: "none",
                          fontSize: "10.5px",
                          fontWeight: 700,
                          background: isSpeaking ? "var(--brand-blue)" : "var(--bg-input)",
                          color: isSpeaking ? "#fff" : "var(--text-secondary)",
                        }}
                      >
                        {isSpeaking ? (
                          <>
                            <VolumeX size={11} />
                            <span className="wave-bar" />
                            <span className="wave-bar" style={{ animationDelay: "0.2s" }} />
                            <span className="wave-bar" style={{ animationDelay: "0.4s" }} />
                            Stop
                          </>
                        ) : (
                          <>
                            <Volume2 size={11} /> Listen
                          </>
                        )}
                      </button>

                      {m.body && (
                        <button
                          type="button"
                          onClick={() => handleCopyMessage(m)}
                          className="ku-copy-btn"
                          title="Copy message"
                        >
                          {copiedMsgId === m.id ? <Check size={11} /> : <Copy size={11} />}
                          {copiedMsgId === m.id ? "Copied" : "Copy"}
                        </button>
                      )}

                      <button
                        type="button"
                        onClick={() => onToggleStar(m.id)}
                        style={{ background: "transparent", border: "none", padding: 0, color: m.is_starred ? "#f59e0b" : "var(--text-muted)" }}
                        title="Star message"
                      >
                        <Star size={13} fill={m.is_starred ? "currentColor" : "none"} />
                      </button>

                      {!isMe && (
                        <button
                          type="button"
                          disabled={reportedMsgIds[m.id]}
                          onClick={async () => {
                            await api.reportMessage(m.id, "INAPPROPRIATE", "Reported in Messenger").catch(() => {});
                            setReportedMsgIds((prev) => ({ ...prev, [m.id]: true }));
                          }}
                          style={{ background: "transparent", border: "none", padding: 0, color: reportedMsgIds[m.id] ? "#dc2626" : "var(--text-muted)", fontSize: "10.5px", display: "inline-flex", alignItems: "center", gap: "3px" }}
                          title="Report message to Moderators"
                        >
                          <Flag size={11} /> {reportedMsgIds[m.id] ? "Reported" : "Report"}
                        </button>
                      )}

                      {isMe && currentUser?.read_receipts_enabled && (
                        <span>{m.is_read ? <CheckCheck size={13} color="#4b6bfb" /> : <Check size={13} />}</span>
                      )}
                    </div>
                  </div>
                </div>
              );
            })
          )}
          {typingUsers.length > 0 && (
            <div className="msg-typing-bubble" role="status" aria-live="polite">
              <span className="msg-typing-dots" aria-hidden="true">
                <span />
                <span />
                <span />
              </span>
              <span>
                {typingUsers.join(", ")} {typingUsers.length === 1 ? "is" : "are"} typing...
              </span>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>
      )}

      {thread && (
        <div className="msg-composer">
          {initialPrivateQuote && (
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px", padding: "6px 10px", marginBottom: "8px", borderRadius: "10px", background: "rgba(16, 185, 129, 0.12)", borderLeft: "3px solid var(--brand-emerald)", fontSize: "12px" }}>
              <div style={{ minWidth: 0 }}>
                <span style={{ fontWeight: 700, color: "var(--brand-emerald)" }}>Private reply to {initialPrivateQuote.senderName} ({initialPrivateQuote.groupTitle}): </span>
                <span style={{ color: "var(--text-muted)" }}>{initialPrivateQuote.snippet}</span>
              </div>
              <button type="button" onClick={() => onClearPrivateQuote?.()} className="msg-icon-btn" style={{ width: "24px", height: "24px" }}>
                <X size={13} />
              </button>
            </div>
          )}
          {replyToMsg && (
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px", padding: "6px 10px", marginBottom: "8px", borderRadius: "10px", background: "var(--bg-input)", borderLeft: "3px solid var(--brand-blue)", fontSize: "12px" }}>
              <div style={{ minWidth: 0 }}>
                <span style={{ fontWeight: 700, color: "var(--brand-blue)" }}>Replying to {replyToMsg.sender_name}: </span>
                <span style={{ color: "var(--text-muted)" }}>{(replyToMsg.body || replyToMsg.attachment_name || replyToMsg.message_type).slice(0, 80)}</span>
              </div>
              <button type="button" onClick={() => setReplyToMsg(null)} className="msg-icon-btn" style={{ width: "24px", height: "24px" }}>
                <X size={13} />
              </button>
            </div>
          )}
          {recordingAudio && (
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px", padding: "7px 12px", marginBottom: "8px", borderRadius: "12px", background: "rgba(220, 38, 38, 0.14)", color: "#dc2626", fontSize: "12.5px", fontWeight: 700 }}>
              <span>Recording voice note... 0:{String(audioSeconds).padStart(2, "0")}</span>
              <div style={{ display: "flex", gap: "8px" }}>
                <button type="button" onClick={cancelAudioRecording} className="ku-nav-pill" style={{ padding: "4px 10px", fontSize: "12px" }}>Cancel</button>
                <button type="button" onClick={handleStartAudioRecording} className="ku-btn-primary" style={{ padding: "4px 12px", fontSize: "12px" }}>
                  <Send size={12} /> Send Voice Note
                </button>
              </div>
            </div>
          )}
          {dictationError && <p style={{ margin: "0 0 6px", fontSize: "12px", color: "var(--danger)" }}>{dictationError}</p>}
          <form onSubmit={handleSend} className="msg-composer-form" style={{ position: "relative" }}>
            <div ref={moreMenuRef} style={{ position: "relative" }}>
              <button
                type="button"
                onClick={() => setShowMoreMenu((v) => !v)}
                title="More Attachments"
                className="msg-icon-btn"
                style={{ border: "1px solid var(--border-color)", borderRadius: "50%" }}
              >
                <Plus size={16} />
              </button>
              {showMoreMenu && (
                <div className="msg-popover" style={{ left: 0, right: "auto", bottom: "46px", top: "auto", width: "215px" }}>
                  <button
                    type="button"
                    onClick={() => {
                      setShowMoreMenu(false);
                      fileInputRef.current?.click();
                    }}
                    className="msg-popover-item"
                  >
                    <Paperclip size={14} color="#4b6bfb" /> Attach File (.pdf, .py, .js)
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowMoreMenu(false);
                      handleToggleDictation();
                    }}
                    className="msg-popover-item"
                  >
                    {isDictating ? <MicOff size={14} color="#dc2626" /> : <Mic size={14} color="#10b981" />}
                    {isDictating ? "Stop Voice Dictation" : "Voice to Text Dictation"}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowMoreMenu(false);
                      setShowPollModal(true);
                    }}
                    className="msg-popover-item"
                  >
                    <BarChart2 size={14} color="#10b981" /> Create Poll
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowMoreMenu(false);
                      setShowInviteModal(true);
                    }}
                    className="msg-popover-item"
                  >
                    <Calendar size={14} color="#f59e0b" /> Study Session Invite
                  </button>
                </div>
              )}
            </div>

            <input
              ref={imageInputRef}
              type="file"
              accept="image/*"
              style={{ display: "none" }}
              onChange={(e) => {
                handleFileSelected(e.target.files?.[0], "IMAGE");
                e.target.value = "";
              }}
            />
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.doc,.docx,.txt,.py,.js,.ts,.zip,.csv"
              style={{ display: "none" }}
              onChange={(e) => {
                handleFileSelected(e.target.files?.[0], "FILE");
                e.target.value = "";
              }}
            />

            <button
              type="button"
              onClick={() => imageInputRef.current?.click()}
              title="Upload Image (Compressed)"
              className="msg-icon-btn"
            >
              <ImageIcon size={18} />
            </button>

            <button
              type="button"
              onClick={() => setCameraOpen(true)}
              title="Camera (Photo & Video Compressed)"
              className="msg-icon-btn"
            >
              <Camera size={18} />
            </button>

            <div ref={emojiMenuRef} className="msg-composer-input-pill" style={{ position: "relative" }}>
              <input
                ref={composerInputRef}
                type="text"
                value={text}
                onChange={(e) => {
                  const val = e.target.value;
                  setText(val);
                  if (val.length === 0) {
                    lastTypingPingRef.current = 0;
                    onTyping(false);
                  } else {
                    const now = Date.now();
                    if (now - lastTypingPingRef.current > 2400) {
                      lastTypingPingRef.current = now;
                      onTyping(true);
                    }
                  }
                }}
                onBlur={() => {
                  lastTypingPingRef.current = 0;
                  onTyping(false);
                }}
                placeholder="Write a message... (use @kuconnectai for AI project help)"
              />
              <button
                type="button"
                onClick={() => setShowEmojiMenu((v) => !v)}
                className="msg-icon-btn"
                style={{ width: "28px", height: "28px" }}
              >
                <Smile size={17} />
              </button>
              {showEmojiMenu && (
                <div className="msg-popover" style={{ bottom: "46px", top: "auto", right: 0, width: "auto", display: "flex", gap: "4px" }}>
                  {EMOJIS.map((em) => (
                    <button
                      key={em}
                      type="button"
                      onClick={() => {
                        setText((prev) => prev + em);
                        setShowEmojiMenu(false);
                      }}
                      style={{ background: "transparent", border: "none", fontSize: "16px", padding: "4px" }}
                    >
                      {em}
                    </button>
                  ))}
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={handleStartAudioRecording}
              title={recordingAudio ? "Stop & Send Voice Note" : "Record Voice Note"}
              className={`msg-mic-btn ${recordingAudio ? "active" : ""}`}
              style={recordingAudio ? { background: "#dc2626", color: "#fff" } : undefined}
            >
              {recordingAudio ? <Square size={14} /> : <Mic size={16} />}
            </button>

            <button type="submit" disabled={sending || !text.trim()} title="Send Message" className="msg-send-btn">
              <Send size={16} />
            </button>
          </form>
        </div>
      )}

      {msgActionTarget && (
        <div
          ref={msgActionRef}
          className="msg-action-popover"
          style={{ top: `${msgActionTarget.top}px`, left: `${msgActionTarget.left}px` }}
          onClick={(e) => e.stopPropagation()}
        >
          <button
            type="button"
            onClick={() => {
              setReplyToMsg(msgActionTarget.msg);
              setMsgActionTarget(null);
              setTimeout(() => composerInputRef.current?.focus(), 40);
            }}
            className="msg-popover-item"
          >
            <CornerUpLeft size={14} color="#4b6bfb" /> Reply in Chat
          </button>

          {thread?.thread_type === "GROUP" && !msgActionTarget.isMe && msgActionTarget.msg.sender_username && onReplyPrivately && (
            <button
              type="button"
              onClick={() => {
                const target = msgActionTarget.msg;
                setMsgActionTarget(null);
                onReplyPrivately(target.sender_username, {
                  senderName: target.sender_name || target.sender_username,
                  groupTitle: thread?.title || "Group Chat",
                  snippet: (target.body || target.attachment_name || target.message_type || "").slice(0, 90),
                });
              }}
              className="msg-popover-item"
            >
              <CornerUpLeft size={14} color="#10b981" /> Reply Privately (@{msgActionTarget.msg.sender_username})
            </button>
          )}

          <button
            type="button"
            onClick={async () => {
              const mid = msgActionTarget.msg.id;
              setMsgActionTarget(null);
              await onDeleteMessage?.(mid, "me");
            }}
            className="msg-popover-item danger"
          >
            <Trash2 size={14} /> Delete for Me Only
          </button>

          {msgActionTarget.isMe && !msgActionTarget.msg.deleted_for_everyone && (
            <button
              type="button"
              onClick={async () => {
                const mid = msgActionTarget.msg.id;
                setMsgActionTarget(null);
                await onDeleteMessage?.(mid, "everyone");
              }}
              className="msg-popover-item danger"
            >
              <Trash2 size={14} /> Delete for Everyone
            </button>
          )}
        </div>
      )}

      {deleteConfirmMsg && (
        <div className="ku-modal-backdrop" onClick={() => setDeleteConfirmMsg(null)}>
          <div className="ku-modal-box" style={{ maxWidth: "350px", background: "var(--bg-popover-solid, var(--bg-surface))" }} onClick={(e) => e.stopPropagation()}>
            <h4 style={{ margin: "0 0 8px" }}>Delete Message?</h4>
            <p style={{ margin: "0 0 14px", fontSize: "12.5px", color: "var(--text-muted)" }}>
              Choose how you want to remove this message.
            </p>
            <div style={{ display: "grid", gap: "8px" }}>
              <button
                type="button"
                onClick={async () => {
                  const mid = deleteConfirmMsg.msg.id;
                  setDeleteConfirmMsg(null);
                  await onDeleteMessage?.(mid, "me");
                }}
                className="msg-popover-item danger"
              >
                <Trash2 size={14} /> Delete for Me Only
              </button>
              {deleteConfirmMsg.isMe && !deleteConfirmMsg.msg.deleted_for_everyone && (
                <button
                  type="button"
                  onClick={async () => {
                    const mid = deleteConfirmMsg.msg.id;
                    setDeleteConfirmMsg(null);
                    await onDeleteMessage?.(mid, "everyone");
                  }}
                  className="msg-popover-item danger"
                >
                  <Trash2 size={14} /> Delete for Everyone
                </button>
              )}
              <button type="button" onClick={() => setDeleteConfirmMsg(null)} className="ku-nav-pill" style={{ justifyContent: "center" }}>
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}

      <CameraCaptureModal
        open={cameraOpen}
        onClose={() => setCameraOpen(false)}
        onCapture={async (file, kind) => {
          await handleFileSelected(file, kind);
        }}
      />

      {showPollModal && (
        <div className="ku-modal-backdrop">
          <form onSubmit={handleCreatePoll} className="ku-modal-box">
            <h3 style={{ margin: "0 0 12px" }}>Create Study Poll</h3>
            <input
              type="text"
              required
              value={pollQuestion}
              onChange={(e) => setPollQuestion(e.target.value)}
              placeholder="Ask a question..."
              style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", marginBottom: "10px", background: "var(--bg-input)" }}
            />
            {pollOptions.map((opt, idx) => (
              <input
                key={idx}
                type="text"
                required={idx < 2}
                value={opt}
                onChange={(e) => {
                  const next = [...pollOptions];
                  next[idx] = e.target.value;
                  setPollOptions(next);
                }}
                placeholder={`Option ${idx + 1}`}
                style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", marginBottom: "8px", background: "var(--bg-input)" }}
              />
            ))}
            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "10px" }}>
              <button type="button" onClick={() => setShowPollModal(false)} className="ku-nav-pill">Cancel</button>
              <button type="submit" className="ku-btn-primary" style={{ background: "var(--brand-blue)" }}>Send Poll</button>
            </div>
          </form>
        </div>
      )}

      {showInviteModal && (
        <div className="ku-modal-backdrop">
          <form onSubmit={handleCreateInvite} className="ku-modal-box">
            <h3 style={{ margin: "0 0 12px" }}>Study Session Invite</h3>
            <input
              type="text"
              required
              value={inviteTitle}
              onChange={(e) => setInviteTitle(e.target.value)}
              placeholder="Session topic"
              style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", marginBottom: "8px", background: "var(--bg-input)" }}
            />
            <input
              type="datetime-local"
              value={inviteDate}
              onChange={(e) => setInviteDate(e.target.value)}
              style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", marginBottom: "8px", background: "var(--bg-input)" }}
            />
            <input
              type="text"
              value={inviteLocation}
              onChange={(e) => setInviteLocation(e.target.value)}
              placeholder="Location or Audio Room"
              style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", marginBottom: "10px", background: "var(--bg-input)" }}
            />
            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
              <button type="button" onClick={() => setShowInviteModal(false)} className="ku-nav-pill">Cancel</button>
              <button type="submit" className="ku-btn-primary" style={{ background: "var(--brand-blue)" }}>Send Invite</button>
            </div>
          </form>
        </div>
      )}

      {lightboxUrl && (
        <div
          onClick={() => setLightboxUrl(null)}
          className="ku-modal-backdrop"
          style={{ background: "rgba(0,0,0,0.85)", flexDirection: "column", gap: "12px" }}
        >
          <img src={lightboxUrl} alt="Preview" style={{ maxHeight: "82vh", maxWidth: "90vw", borderRadius: "14px" }} />
          <div style={{ display: "flex", gap: "10px" }} onClick={(e) => e.stopPropagation()}>
            <button
              type="button"
              onClick={() => downloadImageWithLogo(lightboxUrl, lightboxName)}
              className="ku-btn-primary"
            >
              <Download size={15} /> Download Image
            </button>
            <button type="button" onClick={() => setLightboxUrl(null)} className="ku-nav-pill" style={{ background: "#fff", color: "#0f172a" }}>
              Close
            </button>
          </div>
        </div>
      )}
    </main>
  );
}
