import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  ArrowLeft,
  BarChart2,
  Calendar,
  Camera,
  Check,
  CheckCheck,
  Copy,
  CornerUpLeft,
  Download,
  FileText,
  Flag,
  Image as ImageIcon,
  Lock,
  LogOut,
  Mic,
  MicOff,
  MoreVertical,
  Paperclip,
  Phone,
  Pin,
  Plus,
  Search,
  Send,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Smile,
  Sparkles,
  Square,
  Star,
  Trash2,
  Trophy,
  Unlock,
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
const QUICK_REACTIONS = ["👍", "✅", "❓", "🔥", "❤️"];

export function ChatWorkspace({
  thread,
  messages,
  currentUser,
  prefs,
  typingUsers,
  onSendMessage,
  onTyping,
  onToggleStar,
  onToggleReaction,
  onTogglePinMessage,
  onContactUnmask,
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
  const [profileView, setProfileView] = useState(null); // null | "peer" | "me"
  const [unmaskBusy, setUnmaskBusy] = useState(false);
  const [showPollModal, setShowPollModal] = useState(false);
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [copiedMsgId, setCopiedMsgId] = useState(null);
  const [reportedMsgIds, setReportedMsgIds] = useState({});
  const lastTypingPingRef = useRef(0);
  const [lightboxUrl, setLightboxUrl] = useState(null);
  const [lightboxName, setLightboxName] = useState("kuconnect-image.png");
  const [cameraOpen, setCameraOpen] = useState(false);
  const [replyToMsg, setReplyToMsg] = useState(null);
  const [msgActionId, setMsgActionId] = useState(null);
  const [emojiPickerMsgId, setEmojiPickerMsgId] = useState(null);
  const [flashedMsgId, setFlashedMsgId] = useState(null);
  const [voiceSpeeds, setVoiceSpeeds] = useState({});
  const audioElsRef = useRef({});
  const [deleteConfirmMsg, setDeleteConfirmMsg] = useState(null);

  // Voice Note MediaRecorder state
  const [recordingAudio, setRecordingAudio] = useState(false);
  const [audioSeconds, setAudioSeconds] = useState(0);
  const audioRecorderRef = useRef(null);
  const audioStreamRef = useRef(null);
  const audioChunksRef = useRef([]);
  const audioTimerRef = useRef(null);
  const audioCancelRef = useRef(false);

  // Swipe / Long-press / Double-tap refs
  const touchStateRef = useRef({ x: 0, y: 0, msgId: null, timer: null, ignored: false, lockedH: false });
  const lastTapRef = useRef({ msgId: null, time: 0 });
  const [swipingMsg, setSwipingMsg] = useState({ id: null, dx: 0 });

  // Outside-click refs for popovers
  const audioPopoverRef = useRef(null);
  const moreMenuRef = useRef(null);
  const emojiMenuRef = useRef(null);
  const msgActionRef = useRef(null);
  const emojiBarRef = useRef(null);
  const composerInputRef = useRef(null);

  const openMsgActionFor = (msgId, withEmojiBar = false) => {
    setMsgActionId((prev) => (prev === msgId ? null : msgId));
    if (withEmojiBar) {
      setEmojiPickerMsgId((prev) => (prev === msgId ? null : msgId));
    }
  };

  const jumpToMessage = (targetId) => {
    if (!targetId) return;
    const el = document.getElementById(`msg-${targetId}`);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
      setFlashedMsgId(targetId);
      setTimeout(() => setFlashedMsgId((prev) => (prev === targetId ? null : prev)), 1250);
    }
  };

  const cycleVoiceSpeed = (msgId) => {
    const order = [1.0, 1.5, 2.0];
    const current = voiceSpeeds[msgId] || 1.0;
    const next = order[(order.indexOf(current) + 1) % order.length];
    setVoiceSpeeds((prev) => ({ ...prev, [msgId]: next }));
    const el = audioElsRef.current[msgId];
    if (el) el.playbackRate = next;
  };

  useEffect(() => {
    const anyOpen = showMoreMenu || showAudioPopover || showEmojiMenu || Boolean(msgActionId) || Boolean(emojiPickerMsgId);
    if (!anyOpen) return;
    const onOutside = (e) => {
      if (showAudioPopover && audioPopoverRef.current && !audioPopoverRef.current.contains(e.target)) {
        setShowAudioPopover(false);
      }
      if (showMoreMenu && moreMenuRef.current && !moreMenuRef.current.contains(e.target)) {
        setShowMoreMenu(false);
      }
      if (showEmojiMenu && emojiMenuRef.current && !emojiMenuRef.current.contains(e.target)) {
        setShowEmojiMenu(false);
      }
      if (msgActionId && msgActionRef.current && !msgActionRef.current.contains(e.target)) {
        setMsgActionId(null);
      }
      if (emojiPickerMsgId && emojiBarRef.current && !emojiBarRef.current.contains(e.target)) {
        setEmojiPickerMsgId(null);
      }
    };
    const onKey = (e) => {
      if (e.key === "Escape") {
        setShowAudioPopover(false);
        setShowMoreMenu(false);
        setShowEmojiMenu(false);
        setMsgActionId(null);
        setEmojiPickerMsgId(null);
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
  }, [showMoreMenu, showAudioPopover, showEmojiMenu, msgActionId, emojiPickerMsgId]);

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
    setMsgActionId(null);
    setEmojiPickerMsgId(null);
    setProfileView(null);
    if (thread?.id) {
      try {
        const savedDraft = localStorage.getItem(`ku_draft_${thread.id}`) || "";
        setText(savedDraft);
      } catch {
        setText("");
      }
    } else {
      setText("");
    }
    return () => {
      stopSpeaking();
      dictationRef.current?.stop();
      cancelAudioRecording();
    };
  }, [thread?.id]);

  useEffect(() => {
    if (!thread?.id) return;
    try {
      if (text) {
        localStorage.setItem(`ku_draft_${thread.id}`, text);
      } else {
        localStorage.removeItem(`ku_draft_${thread.id}`);
      }
    } catch {
      // ignore storage quota errors
    }
  }, [text, thread?.id]);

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
      const payload = {
        body: text.trim(),
        message_type: "TEXT",
        ...(replyToMsg ? { reply_to_id: replyToMsg.id } : {}),
      };
      if (initialPrivateQuote) {
        payload.metadata = {
          private_reply_quote: {
            sender_name: initialPrivateQuote.senderName,
            group_title: initialPrivateQuote.groupTitle || "Group Chat",
            body: initialPrivateQuote.snippet,
          },
        };
      }
      await onSendMessage(payload);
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
            <button
              type="button"
              onClick={() => !isGroup && setProfileView((v) => (v === "peer" ? null : "peer"))}
              title={isGroup ? threadTitle : `About ${threadTitle}`}
              style={{
                display: "flex",
                alignItems: "center",
                gap: "10px",
                minWidth: 0,
                border: "none",
                background: "transparent",
                padding: 0,
                textAlign: "left",
                color: "inherit",
                cursor: isGroup ? "default" : "pointer",
              }}
            >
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
            </button>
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
                    <div style={{ marginTop: "4px", marginBottom: "6px" }}>
                      <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>
                        Smart Mute (Lectures / Exams)
                      </span>
                      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "4px", marginTop: "4px" }}>
                        {[
                          { label: "1h", hours: 1 },
                          { label: "8h", hours: 8 },
                          { label: "24h", hours: 24 },
                          { label: "Off", hours: 0 },
                        ].map((opt) => (
                          <button
                            key={opt.label}
                            type="button"
                            onClick={() => onUpdateThreadPrefs({ mute_hours: opt.hours })}
                            style={{
                              padding: "4px 0",
                              borderRadius: "7px",
                              border: "none",
                              fontSize: "11px",
                              fontWeight: 700,
                              background: "var(--bg-input)",
                              color: "var(--text-primary)",
                              cursor: "pointer",
                            }}
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    </div>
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

          <button
            type="button"
            onClick={() => setProfileView((v) => (v === "me" ? null : "me"))}
            title="About Me & Account"
            style={{ border: "none", background: "transparent", padding: "2px", borderRadius: "50%", cursor: "pointer" }}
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
        </div>
      </header>

      {profileView ? (
        (() => {
          const isMeView = profileView === "me" || !thread?.recipient;
          const person = isMeView ? currentUser : thread.recipient;
          const personName = person?.display_name || person?.full_name || person?.username || "Student";
          const unmaskStatus = person?.unmask_status || "NONE";
          const peerUnmaskReq = person?.peer_unmask_request || "NONE";
          const handleUnmask = async (action) => {
            if (!person?.username || !onContactUnmask || unmaskBusy) return;
            setUnmaskBusy(true);
            try {
              await onContactUnmask(person.username, action);
            } finally {
              setUnmaskBusy(false);
            }
          };
          return (
            <div className="msg-contact-drawer">
              <div style={{ display: "flex", alignItems: "center", gap: "10px", padding: "14px 16px", borderBottom: "1px solid var(--border-color)" }}>
                <button
                  type="button"
                  onClick={() => setProfileView(null)}
                  className="msg-icon-btn"
                  title="Back to chat"
                >
                  <ArrowLeft size={18} />
                </button>
                <h3 style={{ margin: 0, fontSize: "15.5px", fontWeight: 800 }}>
                  {isMeView ? "About Me" : `About ${personName}`}
                </h3>
              </div>

              <div style={{ padding: "22px 20px", maxWidth: "560px", width: "100%", margin: "0 auto", display: "flex", flexDirection: "column", gap: "16px" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "14px" }}>
                  <Avatar
                    name={personName}
                    url={person?.avatar_url}
                    color={person?.avatar_color}
                    size="lg"
                    status={person?.availability_status}
                    showStatus
                  />
                  <div>
                    <div style={{ fontSize: "18px", fontWeight: 800 }}>{personName}</div>
                    <div style={{ fontSize: "13px", color: "var(--text-muted)" }}>@{person?.username}</div>
                    <div style={{ marginTop: "4px", fontSize: "12px", fontWeight: 700, color: person?.availability_status === "ONLINE" ? "#10b981" : "var(--text-muted)" }}>
                      {person?.availability_status === "ONLINE" ? "Online" : "Offline"}
                    </div>
                  </div>
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "10px" }}>
                  {[
                    { label: "University / Institution", value: person?.university || "Kampala University" },
                    { label: "Campus", value: person?.campus || "Not set" },
                    { label: "Department / Faculty", value: person?.department || "Not set" },
                    { label: "Course / Programme", value: person?.programme || "Not set" },
                    { label: "Year of Study", value: person?.year_of_study ? `Year ${person.year_of_study}` : "Not set" },
                    { label: "Role", value: person?.role || "STUDENT" },
                  ].map((item) => (
                    <div
                      key={item.label}
                      style={{
                        padding: "10px 12px",
                        borderRadius: "12px",
                        background: "var(--bg-surface-alt)",
                        border: "1px solid var(--border-color)",
                      }}
                    >
                      <div style={{ fontSize: "11px", fontWeight: 700, color: "var(--text-muted)", textTransform: "uppercase" }}>
                        {item.label}
                      </div>
                      <div style={{ fontSize: "13.5px", fontWeight: 600, marginTop: "3px" }}>{item.value}</div>
                    </div>
                  ))}
                </div>

                {person?.bio && (
                  <div style={{ padding: "12px 14px", borderRadius: "12px", background: "var(--bg-surface-alt)", border: "1px solid var(--border-color)" }}>
                    <div style={{ fontSize: "11px", fontWeight: 700, color: "var(--text-muted)", textTransform: "uppercase", marginBottom: "4px" }}>
                      Bio
                    </div>
                    <div style={{ fontSize: "13.5px", lineHeight: 1.5 }}>{person.bio}</div>
                  </div>
                )}

                <div style={{ padding: "14px", borderRadius: "14px", background: "var(--bg-surface-alt)", border: "1px solid var(--border-color)" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: "7px", fontSize: "12px", fontWeight: 800, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "8px" }}>
                    <Phone size={14} /> Contact Privacy
                  </div>

                  {isMeView ? (
                    <div style={{ fontSize: "13.5px" }}>
                      <div>
                        <strong>Your Contact:</strong> {currentUser?.phone_number || "Not added yet"}
                      </div>
                      <p style={{ margin: "6px 0 0", fontSize: "12px", color: "var(--text-muted)" }}>
                        Your phone number is masked in group chats and direct chats unless you explicitly unmask it for a specific friend.
                      </p>
                    </div>
                  ) : (
                    <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "8px" }}>
                        <div>
                          <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>{personName}&apos;s Contact</div>
                          <div style={{ fontSize: "14.5px", fontWeight: 800, display: "flex", alignItems: "center", gap: "6px", marginTop: "2px" }}>
                            {unmaskStatus === "APPROVED" && person?.unmasked_phone ? (
                              <>
                                <ShieldCheck size={15} color="#10b981" /> {person.unmasked_phone}
                              </>
                            ) : (
                              <>
                                <Lock size={14} color="var(--text-muted)" /> {person?.contact_masked || "Masked"}
                              </>
                            )}
                          </div>
                        </div>

                        {unmaskStatus === "NONE" && (
                          <button
                            type="button"
                            disabled={unmaskBusy}
                            onClick={() => handleUnmask("request")}
                            className="ku-btn-primary"
                            style={{ padding: "7px 13px", fontSize: "12px" }}
                          >
                            <Unlock size={13} /> Request Unmask
                          </button>
                        )}
                        {unmaskStatus === "REQUESTED" && (
                          <span style={{ fontSize: "12px", fontWeight: 700, color: "#d97706" }}>
                            Request Sent · Waiting for approval
                          </span>
                        )}
                      </div>

                      <div style={{ borderTop: "1px solid var(--border-color)", paddingTop: "10px" }}>
                        <div style={{ fontSize: "12px", color: "var(--text-muted)", marginBottom: "6px" }}>
                          Your contact visibility to {personName} (strictly this chat only):
                        </div>
                        {peerUnmaskReq === "REQUESTED" ? (
                          <div style={{ display: "flex", flexWrap: "wrap", gap: "8px", alignItems: "center" }}>
                            <span style={{ fontSize: "12.5px", fontWeight: 700, color: "var(--brand-blue)" }}>
                              {personName} requested to see your contact.
                            </span>
                            <button
                              type="button"
                              disabled={unmaskBusy}
                              onClick={() => handleUnmask("approve")}
                              className="ku-btn-primary"
                              style={{ padding: "6px 12px", fontSize: "12px", background: "#10b981" }}
                            >
                              Approve &amp; Unmask
                            </button>
                            <button
                              type="button"
                              disabled={unmaskBusy}
                              onClick={() => handleUnmask("revoke")}
                              className="ku-nav-pill"
                              style={{ padding: "6px 12px", fontSize: "12px" }}
                            >
                              Decline
                            </button>
                          </div>
                        ) : peerUnmaskReq === "APPROVED" ? (
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px" }}>
                            <span style={{ fontSize: "12.5px", fontWeight: 700, color: "#10b981" }}>
                              Unmasked for {personName} only
                            </span>
                            <button
                              type="button"
                              disabled={unmaskBusy}
                              onClick={() => handleUnmask("revoke")}
                              className="ku-nav-pill"
                              style={{ padding: "6px 12px", fontSize: "12px" }}
                            >
                              <Lock size={12} /> Re-mask Contact
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            disabled={unmaskBusy}
                            onClick={() => handleUnmask("approve")}
                            className="ku-nav-pill"
                            style={{ padding: "6px 12px", fontSize: "12px" }}
                          >
                            <Unlock size={12} /> Unmask My Contact for This Chat
                          </button>
                        )}
                      </div>
                    </div>
                  )}
                </div>

                <div style={{ display: "flex", flexWrap: "wrap", gap: "10px" }}>
                  {isMeView ? (
                    <>
                      <button
                        type="button"
                        onClick={() => {
                          setProfileView(null);
                          onOpenSettings("profile");
                        }}
                        className="ku-btn-primary"
                        style={{ padding: "9px 16px", fontSize: "13px" }}
                      >
                        <Settings size={14} /> Profile &amp; All Settings
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setProfileView(null);
                          onRequestLogout();
                        }}
                        className="ku-nav-pill"
                        style={{ padding: "9px 16px", fontSize: "13px", color: "var(--danger)" }}
                      >
                        <LogOut size={14} /> Log Out
                      </button>
                    </>
                  ) : (
                    person?.username && (
                      <button
                        type="button"
                        onClick={() => {
                          setProfileView(null);
                          onBlockUser(person.username);
                        }}
                        className="ku-nav-pill"
                        style={{ padding: "9px 16px", fontSize: "13px", color: "#d97706" }}
                      >
                        Block {personName}
                      </button>
                    )
                  )}
                </div>
              </div>
            </div>
          );
        })()
      ) : !thread ? (
        <div style={{ margin: "auto", textAlign: "center", padding: "32px", maxWidth: "420px" }}>
          <h3 style={{ margin: "0 0 8px", fontSize: "18px" }}>Welcome to KU Connect Messenger</h3>
          <p style={{ margin: 0, fontSize: "13.5px", color: "var(--text-muted)" }}>
            Select a conversation from the left or start a new chat with a registered student. Use{" "}
            <code>@kuconnect</code> in any chat for grounded Kampala University guidance.
          </p>
        </div>
      ) : (
        <>
          {thread.pinned_message && (
            <div
              className="msg-pinned-banner"
              onClick={() => jumpToMessage(thread.pinned_message.id)}
              title="Jump to pinned message"
            >
              <div style={{ display: "flex", alignItems: "center", gap: "8px", minWidth: 0 }}>
                <Pin size={14} color="var(--brand-blue)" style={{ flexShrink: 0 }} />
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontSize: "11px", fontWeight: 800, color: "var(--brand-blue)" }}>
                    Pinned · {thread.pinned_message.sender_name}
                  </div>
                  <div style={{ fontSize: "12.5px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {thread.pinned_message.body}
                  </div>
                </div>
              </div>
              <span style={{ fontSize: "11px", fontWeight: 700, color: "var(--text-muted)", flexShrink: 0 }}>Jump</span>
            </div>
          )}

          <div
            className="msg-chat-messages"
            onScroll={() => {
              if (msgActionId) setMsgActionId(null);
              if (emojiPickerMsgId) setEmojiPickerMsgId(null);
            }}
          >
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
              messages.map((m, msgIdx) => {
                const isMe = m.sender_username === currentUser?.username && !m.is_ai_response;
                const isSpeaking = speakingMsgId === m.id;
                const totalVotes = (m.metadata?.options || []).reduce((acc, o) => acc + (o.voters?.length || 0), 0);
                const dragOffset = swipingMsg.id === m.id ? swipingMsg.dx : 0;
                const isMenuOpen = msgActionId === m.id;
                const isEmojiBarOpen = emojiPickerMsgId === m.id;
                const openUpward = msgIdx >= messages.length - 2;
                const voiceRate = voiceSpeeds[m.id] || 1.0;

                return (
                  <div
                    key={m.id}
                    id={`msg-${m.id}`}
                    className={`msg-bubble-row ${isMe ? "me" : ""} ${flashedMsgId === m.id ? "msg-quote-flash" : ""}`}
                    style={dragOffset ? { transform: `translateX(${dragOffset}px)` } : undefined}
                    onContextMenu={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      openMsgActionFor(m.id, true);
                    }}
                    onTouchStart={(e) => {
                      const touch = e.touches?.[0];
                      if (!touch) return;
                      if (touch.clientX < 24) {
                        touchStateRef.current = { x: 0, y: 0, msgId: null, timer: null, ignored: true, lockedH: false };
                        return;
                      }
                      if (touchStateRef.current.timer) clearTimeout(touchStateRef.current.timer);
                      const timer = setTimeout(() => {
                        navigator.vibrate?.(15);
                        setEmojiPickerMsgId(m.id);
                        setMsgActionId(m.id);
                      }, 350);
                      touchStateRef.current = { x: touch.clientX, y: touch.clientY, msgId: m.id, timer, ignored: false, lockedH: false };
                    }}
                    onTouchMove={(e) => {
                      const touch = e.touches?.[0];
                      if (!touch || touchStateRef.current.ignored || touchStateRef.current.msgId !== m.id) return;
                      const dx = touch.clientX - touchStateRef.current.x;
                      const dy = touch.clientY - touchStateRef.current.y;
                      if (Math.abs(dx) > 10 || Math.abs(dy) > 10) {
                        if (touchStateRef.current.timer) clearTimeout(touchStateRef.current.timer);
                      }
                      if (touchStateRef.current.lockedH || (Math.abs(dx) > Math.abs(dy) * 1.5 && Math.abs(dx) > 12)) {
                        touchStateRef.current.lockedH = true;
                        setSwipingMsg({ id: m.id, dx: Math.max(-90, Math.min(72, dx)) });
                      }
                    }}
                    onTouchEnd={(e) => {
                      if (touchStateRef.current.timer) clearTimeout(touchStateRef.current.timer);
                      const wasLockedH = touchStateRef.current.lockedH;
                      const finalDx = swipingMsg.id === m.id ? swipingMsg.dx : 0;
                      setSwipingMsg({ id: null, dx: 0 });
                      touchStateRef.current = { x: 0, y: 0, msgId: null, timer: null, ignored: false, lockedH: false };
                      if (finalDx >= 48) {
                        e.preventDefault();
                        e.stopPropagation();
                        navigator.vibrate?.(15);
                        setReplyToMsg(m);
                        setTimeout(() => composerInputRef.current?.focus(), 40);
                      } else if (finalDx <= -75) {
                        e.preventDefault();
                        e.stopPropagation();
                        navigator.vibrate?.(20);
                        setDeleteConfirmMsg({ msg: m, isMe });
                      } else if (!wasLockedH) {
                        const now = Date.now();
                        if (lastTapRef.current.msgId === m.id && now - lastTapRef.current.time < 280) {
                          lastTapRef.current = { msgId: null, time: 0 };
                          onToggleReaction?.(m.id, "👍");
                        } else {
                          lastTapRef.current = { msgId: m.id, time: now };
                        }
                      }
                    }}
                  >
                    {!isMe && (
                      <button
                        type="button"
                        onClick={() => !isGroup && !m.is_ai_response && setProfileView("peer")}
                        style={{ border: "none", background: "transparent", padding: 0, cursor: !isGroup && !m.is_ai_response ? "pointer" : "default" }}
                      >
                        <Avatar
                          name={m.is_ai_response ? "KU AI" : m.sender_name}
                          url={m.sender_avatar_url}
                          color={m.is_ai_response ? "#0d9488" : m.sender_avatar_color}
                          size="sm"
                        />
                      </button>
                    )}
                    <div className={`msg-bubble-col ${isMe ? "me" : ""}`}>
                      {!isMe && (
                        <span style={{ fontSize: "11px", fontWeight: 700, color: m.is_ai_response ? "#0d9488" : "var(--text-muted)", marginBottom: "3px" }}>
                          {m.is_ai_response ? "@kuconnect AI Co-Pilot" : m.sender_name}
                        </span>
                      )}

                      <div className="msg-bubble-anchor" style={{ flexDirection: isMe ? "row-reverse" : "row" }}>
                        {isEmojiBarOpen && (
                          <div
                            ref={emojiBarRef}
                            className={`msg-emoji-bar ${isMe ? "me" : "other"}`}
                            onMouseDown={(e) => e.stopPropagation()}
                            onClick={(e) => e.stopPropagation()}
                          >
                            {QUICK_REACTIONS.map((em) => (
                              <button
                                key={em}
                                type="button"
                                className="msg-emoji-btn"
                                onClick={() => {
                                  onToggleReaction?.(m.id, em);
                                  setEmojiPickerMsgId(null);
                                  setMsgActionId(null);
                                }}
                              >
                                {em}
                              </button>
                            ))}
                          </div>
                        )}

                        <div
                          tabIndex={0}
                          className={`msg-bubble ${isMe ? "me" : "other"} ${m.is_ai_response ? "ai-teal" : ""} ${prefs.density === "compact" ? "compact" : ""}`}
                          style={chatTypography}
                          onKeyDown={(e) => {
                            if (e.key === "Delete" || e.key === "Backspace") {
                              e.preventDefault();
                              setDeleteConfirmMsg({ msg: m, isMe });
                            }
                          }}
                          onDoubleClick={() => {
                            if (window.getSelection && window.getSelection().toString()) return;
                            setReplyToMsg(m);
                            setTimeout(() => composerInputRef.current?.focus(), 40);
                          }}
                        >
                          {m.is_pinned && (
                            <div style={{ display: "inline-flex", alignItems: "center", gap: "4px", fontSize: "10.5px", fontWeight: 800, marginBottom: "5px", opacity: 0.85 }}>
                              <Pin size={11} /> Pinned
                            </div>
                          )}

                          {m.metadata?.private_reply_quote && (
                            <div className="msg-reply-quote">
                              <div style={{ fontWeight: 700 }}>
                                {m.metadata.private_reply_quote.sender_name} · {m.metadata.private_reply_quote.group_title}
                              </div>
                              <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: "240px" }}>
                                {m.metadata.private_reply_quote.body}
                              </div>
                            </div>
                          )}
                          {m.reply_to_preview && (
                            <div
                              className="msg-reply-quote"
                              onClick={(e) => {
                                e.stopPropagation();
                                jumpToMessage(m.reply_to_id || m.reply_to_preview.id);
                              }}
                              title="Jump to original message"
                            >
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
                              {m.message_type === "AI_CARD" && (
                                <div className="msg-shared-card">
                                  <div style={{ display: "flex", alignItems: "center", gap: "5px", fontSize: "11px", fontWeight: 800, color: isMe ? "#fff" : "#0d9488", marginBottom: "4px" }}>
                                    <Sparkles size={13} /> KU Connect Verified AI Answer
                                  </div>
                                  {m.metadata?.title && <div style={{ fontWeight: 800, fontSize: "13px", marginBottom: "3px" }}>{m.metadata.title}</div>}
                                  {m.metadata?.summary && <div style={{ fontSize: "12.5px", lineHeight: 1.45, whiteSpace: "pre-wrap" }}>{m.metadata.summary}</div>}
                                </div>
                              )}

                              {m.message_type === "QUIZ_RESULT" && (
                                <div className="msg-shared-card">
                                  <div style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "11px", fontWeight: 800, color: isMe ? "#fff" : "#0d9488", marginBottom: "4px" }}>
                                    <Trophy size={13} /> Quiz Scorecard
                                  </div>
                                  <div style={{ fontWeight: 800, fontSize: "13.5px" }}>{m.metadata?.title || "KU Practice Quiz"}</div>
                                  <div style={{ fontSize: "12.5px", marginTop: "3px", fontWeight: 700 }}>
                                    Score: {m.metadata?.score ?? 0}/{m.metadata?.total ?? 0} ({m.metadata?.percentage ?? 0}%)
                                  </div>
                                </div>
                              )}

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
                                <div className="msg-voice-row" style={{ marginBottom: "6px" }}>
                                  <audio
                                    ref={(el) => {
                                      if (el) {
                                        audioElsRef.current[m.id] = el;
                                        el.playbackRate = voiceRate;
                                      }
                                    }}
                                    controls
                                    preload="metadata"
                                    src={m.attachment_url}
                                    style={{ maxWidth: "220px", height: "36px" }}
                                  />
                                  <button
                                    type="button"
                                    className="msg-voice-speed-btn"
                                    onClick={() => cycleVoiceSpeed(m.id)}
                                    title="Toggle voice note speed (1.0x / 1.5x / 2.0x)"
                                  >
                                    {voiceRate.toFixed(1)}x
                                  </button>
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

                              {m.body && m.message_type !== "AI_CARD" && m.message_type !== "QUIZ_RESULT" && (
                                <div style={{ whiteSpace: "pre-wrap" }}>{m.body}</div>
                              )}
                            </>
                          )}
                        </div>

                        {/* Desktop/Laptop Hover Action Pill (replaces old ^ chevron) */}
                        <div className={`msg-hover-pill ${isMenuOpen || isEmojiBarOpen ? "open" : ""}`}>
                          <button
                            type="button"
                            className="msg-hover-pill-btn"
                            title="React 👍"
                            onClick={() => onToggleReaction?.(m.id, "👍")}
                          >
                            👍
                          </button>
                          <button
                            type="button"
                            className="msg-hover-pill-btn"
                            title="React ✅"
                            onClick={() => onToggleReaction?.(m.id, "✅")}
                          >
                            ✅
                          </button>
                          <button
                            type="button"
                            className="msg-hover-pill-btn"
                            title="Reply"
                            onClick={() => {
                              setReplyToMsg(m);
                              setTimeout(() => composerInputRef.current?.focus(), 40);
                            }}
                          >
                            <CornerUpLeft size={13} />
                          </button>
                          <button
                            type="button"
                            className="msg-hover-pill-btn"
                            title="More reactions"
                            onClick={(e) => {
                              e.stopPropagation();
                              setEmojiPickerMsgId((prev) => (prev === m.id ? null : m.id));
                            }}
                          >
                            <Smile size={13} />
                          </button>
                          <button
                            type="button"
                            className="msg-hover-pill-btn"
                            title="More actions"
                            onClick={(e) => {
                              e.stopPropagation();
                              openMsgActionFor(m.id, false);
                            }}
                          >
                            <MoreVertical size={13} />
                          </button>
                        </div>

                        {isMenuOpen && (
                          <div
                            ref={msgActionRef}
                            className="msg-popover"
                            style={{
                              ...(openUpward ? { bottom: "calc(100% + 4px)", top: "auto" } : { top: "calc(100% + 4px)" }),
                              ...(isMe ? { right: 0, left: "auto" } : { left: 0, right: "auto" }),
                              width: "215px",
                              zIndex: 60,
                            }}
                            onMouseDown={(e) => e.stopPropagation()}
                            onClick={(e) => e.stopPropagation()}
                          >
                            <button
                              type="button"
                              onClick={() => {
                                setReplyToMsg(m);
                                setMsgActionId(null);
                                setEmojiPickerMsgId(null);
                                setTimeout(() => composerInputRef.current?.focus(), 40);
                              }}
                              className="msg-popover-item"
                            >
                              <CornerUpLeft size={14} color="#4b6bfb" /> Reply in Chat
                            </button>

                            {thread?.thread_type === "GROUP" && !isMe && m.sender_username && onReplyPrivately && (
                              <button
                                type="button"
                                onClick={() => {
                                  setMsgActionId(null);
                                  setEmojiPickerMsgId(null);
                                  onReplyPrivately(m.sender_username, {
                                    senderName: m.sender_name || m.sender_username,
                                    groupTitle: thread?.title || "Group Chat",
                                    snippet: (m.body || m.attachment_name || m.message_type || "").slice(0, 90),
                                  });
                                }}
                                className="msg-popover-item"
                              >
                                <CornerUpLeft size={14} color="#10b981" /> Reply Privately (@{m.sender_username})
                              </button>
                            )}

                            {onTogglePinMessage && !m.deleted_for_everyone && (
                              <button
                                type="button"
                                onClick={async () => {
                                  setMsgActionId(null);
                                  setEmojiPickerMsgId(null);
                                  await onTogglePinMessage(m.id);
                                }}
                                className="msg-popover-item"
                              >
                                <Pin size={14} color="#0d9488" /> {m.is_pinned ? "Unpin Message" : "Pin Message"}
                              </button>
                            )}

                            {m.body && (
                              <button
                                type="button"
                                onClick={() => {
                                  handleCopyMessage(m);
                                  setMsgActionId(null);
                                  setEmojiPickerMsgId(null);
                                }}
                                className="msg-popover-item"
                              >
                                <Copy size={14} /> Copy Text
                              </button>
                            )}

                            <button
                              type="button"
                              onMouseDown={(e) => {
                                e.preventDefault();
                                e.stopPropagation();
                              }}
                              onClick={(e) => {
                                e.preventDefault();
                                e.stopPropagation();
                                setMsgActionId(null);
                                setEmojiPickerMsgId(null);
                                setDeleteConfirmMsg({ msg: m, isMe });
                              }}
                              className="msg-popover-item danger"
                            >
                              <Trash2 size={14} /> Delete Message...
                            </button>
                          </div>
                        )}
                      </div>

                      {Array.isArray(m.reactions) && m.reactions.length > 0 && (
                        <div className="msg-reactions-row">
                          {m.reactions.map((r) => (
                            <button
                              key={r.emoji}
                              type="button"
                              onClick={() => onToggleReaction?.(m.id, r.emoji)}
                              className={`msg-reaction-chip ${r.reacted_by_me ? "reacted" : ""}`}
                            >
                              <span>{r.emoji}</span>
                              <span>{r.count}</span>
                            </button>
                          ))}
                        </div>
                      )}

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
                          <span title={m.is_read ? "Read" : m.is_delivered ? "Delivered" : "Sent"}>
                            {m.is_read ? (
                              <CheckCheck size={13} color="#4b6bfb" />
                            ) : m.is_delivered ? (
                              <CheckCheck size={13} />
                            ) : (
                              <Check size={13} />
                            )}
                          </span>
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
        </>
      )}

      {thread && !profileView && (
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
                placeholder="Write a message... (use @kuconnect for AI help)"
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

      {deleteConfirmMsg &&
        createPortal(
          <div className="ku-modal-backdrop" onClick={() => setDeleteConfirmMsg(null)}>
            <div
              className="ku-modal-box"
              style={{ maxWidth: "350px", background: "var(--bg-popover-solid, var(--bg-surface))" }}
              onClick={(e) => e.stopPropagation()}
            >
              <h4 style={{ margin: "0 0 8px" }}>Delete Message?</h4>
              <p style={{ margin: "0 0 14px", fontSize: "12.5px", color: "var(--text-muted)" }}>
                Choose how you want to remove this message.
              </p>
              <div style={{ display: "grid", gap: "8px" }}>
                <button
                  type="button"
                  onClick={async (e) => {
                    e.preventDefault();
                    e.stopPropagation();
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
                    onClick={async (e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      const mid = deleteConfirmMsg.msg.id;
                      setDeleteConfirmMsg(null);
                      await onDeleteMessage?.(mid, "everyone");
                    }}
                    className="msg-popover-item danger"
                  >
                    <Trash2 size={14} /> Delete for Everyone
                  </button>
                )}
                <button
                  type="button"
                  onClick={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    setDeleteConfirmMsg(null);
                  }}
                  className="ku-nav-pill"
                  style={{ justifyContent: "center" }}
                >
                  Cancel
                </button>
              </div>
            </div>
          </div>,
          document.body
        )}

      <CameraCaptureModal
        open={cameraOpen}
        onClose={() => setCameraOpen(false)}
        onCapture={async (file, kind) => {
          await handleFileSelected(file, kind);
        }}
      />

      {showPollModal &&
        createPortal(
          <div className="ku-modal-backdrop" onClick={() => setShowPollModal(false)}>
            <form onSubmit={handleCreatePoll} className="ku-modal-box" onClick={(e) => e.stopPropagation()}>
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
          </div>,
          document.body
        )}

      {showInviteModal &&
        createPortal(
          <div className="ku-modal-backdrop" onClick={() => setShowInviteModal(false)}>
            <form onSubmit={handleCreateInvite} className="ku-modal-box" onClick={(e) => e.stopPropagation()}>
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
          </div>,
          document.body
        )}

      {lightboxUrl &&
        createPortal(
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
          </div>,
          document.body
        )}
    </main>
  );
}
