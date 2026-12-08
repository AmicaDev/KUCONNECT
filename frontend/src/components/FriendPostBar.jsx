import React, { useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Clock,
  Flame,
  ImagePlus,
  MessageCircle,
  Plus,
  Send,
  Trash2,
  X,
} from "lucide-react";
import { api } from "../api";
import { compressImageFile } from "../utils/mediaCompress";
import { Avatar } from "./Avatar";

const QUICK_EMOJIS = ["❤️", "🔥", "👏", "😂", "🎓", "👍"];

function formatPostBadge(postType) {
  if (postType === "SYSTEM_UPGRADE") return { label: "System Upgrade", bg: "#4b6bfb" };
  if (postType === "SYSTEM_UPDATE") return { label: "System Update", bg: "#0f766e" };
  if (postType === "QUIZ_ALERT") return { label: "Quiz Alert", bg: "#d97706" };
  return { label: "Friend Post", bg: "#10b981" };
}

function formatRemaining(minutes) {
  const m = Math.max(0, Number(minutes || 0));
  const hrs = Math.floor(m / 60);
  const mins = m % 60;
  return hrs > 0 ? `${hrs}h ${mins}m left` : `${mins}m left`;
}

export function FriendPostBar({
  posts = [],
  currentUser,
  fullView = false,
  onOpenFullFeed,
  onPostsUpdated,
  onToast,
}) {
  const [composeOpen, setComposeOpen] = useState(false);
  const [headline, setHeadline] = useState("");
  const [caption, setCaption] = useState("");
  const [photos, setPhotos] = useState([]);
  const [submitting, setSubmitting] = useState(false);

  const [activePost, setActivePost] = useState(null);
  const [slideIdx, setSlideIdx] = useState(0);
  const [replyText, setReplyText] = useState("");
  const [replySubmitting, setReplySubmitting] = useState(false);

  const handlePhotoFiles = async (fileList) => {
    const picked = Array.from(fileList || []);
    const remaining = Math.max(0, 5 - photos.length);
    const slice = picked.slice(0, remaining);
    const compressed = await Promise.all(slice.map((f) => compressImageFile(f, { maxDim: 1280, quality: 0.72 })));
    setPhotos((prev) => [...prev, ...compressed].slice(0, 5));
    if (picked.length > remaining) {
      onToast?.("Maximum 5 photos allowed per Friend Post.");
    }
  };

  const handlePublish = async (e) => {
    e.preventDefault();
    if (!headline.trim() && !caption.trim() && photos.length === 0) return;
    setSubmitting(true);
    try {
      await api.createFriendPost({ headline: headline.trim(), caption: caption.trim(), photos });
      setHeadline("");
      setCaption("");
      setPhotos([]);
      setComposeOpen(false);
      await onPostsUpdated?.();
      onToast?.("Friend Post shared (visible for 10 hours)");
    } catch (err) {
      onToast?.(err instanceof Error ? err.message : "Could not publish post.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleSendComment = async (emojiVal = "") => {
    if (!activePost) return;
    const cleanBody = replyText.trim();
    if (!cleanBody && !emojiVal) return;
    setReplySubmitting(true);
    try {
      const newComment = await api.commentFriendPost(activePost.id, { body: cleanBody, emoji: emojiVal });
      setReplyText("");
      setActivePost((prev) =>
        prev
          ? {
              ...prev,
              comments: [...(prev.comments || []), newComment],
              comment_count: (prev.comment_count || 0) + 1,
            }
          : null
      );
      await onPostsUpdated?.();
    } catch (err) {
      onToast?.(err instanceof Error ? err.message : "Could not post reply.");
    } finally {
      setReplySubmitting(false);
    }
  };

  const renderViewer = () => {
    if (!activePost) return null;
    const photoList = activePost.photos || [];
    const safeIdx = photoList.length > 0 ? slideIdx % photoList.length : 0;
    const badge = formatPostBadge(activePost.post_type);
    const canDelete = activePost.author_username === currentUser?.username || ["ADMIN", "SUPERADMIN", "MODERATOR"].includes(currentUser?.role);

    return (
      <div className="ku-modal-backdrop" onClick={() => setActivePost(null)}>
        <div className="ku-modal-box" style={{ maxWidth: "520px", maxHeight: "90vh", overflowY: "auto" }} onClick={(e) => e.stopPropagation()}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", marginBottom: "10px" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", minWidth: 0 }}>
              <Avatar name={activePost.author_name} url={activePost.author_avatar_url} color={activePost.author_avatar_color} size="sm" />
              <div style={{ minWidth: 0 }}>
                <div style={{ fontWeight: 700, fontSize: "13.5px" }}>{activePost.author_name}</div>
                <div style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "11px", color: "var(--text-muted)" }}>
                  <span style={{ padding: "1px 7px", borderRadius: "999px", background: badge.bg, color: "#fff", fontWeight: 700 }}>{badge.label}</span>
                  <span style={{ display: "inline-flex", alignItems: "center", gap: "3px" }}><Clock size={11} /> {formatRemaining(activePost.minutes_remaining)}</span>
                </div>
              </div>
            </div>
            <div style={{ display: "flex", gap: "4px" }}>
              {canDelete && (
                <button
                  type="button"
                  onClick={async () => {
                    await api.deleteFriendPost(activePost.id);
                    setActivePost(null);
                    await onPostsUpdated?.();
                    onToast?.("Friend Post deleted");
                  }}
                  className="msg-icon-btn"
                  style={{ color: "var(--danger)" }}
                  title="Delete post"
                >
                  <Trash2 size={15} />
                </button>
              )}
              <button type="button" onClick={() => setActivePost(null)} className="msg-icon-btn">
                <X size={18} />
              </button>
            </div>
          </div>

          <h4 style={{ margin: "0 0 6px", fontSize: "15px" }}>{activePost.headline}</h4>
          {activePost.caption && (
            <p style={{ margin: "0 0 12px", fontSize: "13.5px", whiteSpace: "pre-wrap", color: "var(--text-secondary)" }}>
              {activePost.caption}
            </p>
          )}

          {photoList.length > 0 && (
            <div style={{ position: "relative", borderRadius: "14px", overflow: "hidden", background: "#000", marginBottom: "12px" }}>
              <img
                src={photoList[safeIdx].url}
                alt={`${activePost.headline} ${safeIdx + 1}`}
                style={{ width: "100%", maxHeight: "320px", objectFit: "contain", display: "block" }}
              />
              {photoList.length > 1 && (
                <>
                  <button
                    type="button"
                    onClick={() => setSlideIdx((i) => (i - 1 + photoList.length) % photoList.length)}
                    className="msg-icon-btn"
                    style={{ position: "absolute", left: "8px", top: "50%", transform: "translateY(-50%)", background: "rgba(0,0,0,0.55)", color: "#fff" }}
                  >
                    <ChevronLeft size={18} />
                  </button>
                  <button
                    type="button"
                    onClick={() => setSlideIdx((i) => (i + 1) % photoList.length)}
                    className="msg-icon-btn"
                    style={{ position: "absolute", right: "8px", top: "50%", transform: "translateY(-50%)", background: "rgba(0,0,0,0.55)", color: "#fff" }}
                  >
                    <ChevronRight size={18} />
                  </button>
                  <span style={{ position: "absolute", bottom: "8px", right: "10px", padding: "2px 8px", borderRadius: "999px", background: "rgba(0,0,0,0.65)", color: "#fff", fontSize: "11px" }}>
                    {safeIdx + 1} / {photoList.length}
                  </span>
                </>
              )}
            </div>
          )}

          <div style={{ marginBottom: "10px" }}>
            <div style={{ fontSize: "11px", fontWeight: 800, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "6px" }}>
              Comments &amp; Reactions ({(activePost.comments || []).length})
            </div>
            <div style={{ maxHeight: "170px", overflowY: "auto", display: "grid", gap: "6px", marginBottom: "8px" }}>
              {(activePost.comments || []).length === 0 ? (
                <p style={{ margin: 0, fontSize: "12.5px", color: "var(--text-muted)" }}>No comments yet. Send an emoji or text reply below.</p>
              ) : (
                activePost.comments.map((c) => (
                  <div key={c.id} style={{ padding: "7px 10px", borderRadius: "10px", background: "var(--bg-input)", fontSize: "12.5px" }}>
                    <span style={{ fontWeight: 700 }}>{c.author_name}</span>{" "}
                    {c.emoji && <span style={{ fontSize: "15px" }}>{c.emoji}</span>}{" "}
                    {c.body && <span>{c.body}</span>}
                  </div>
                ))
              )}
            </div>

            <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginBottom: "8px" }}>
              {QUICK_EMOJIS.map((em) => (
                <button
                  key={em}
                  type="button"
                  disabled={replySubmitting}
                  onClick={() => handleSendComment(em)}
                  style={{ border: "none", borderRadius: "999px", padding: "4px 10px", background: "var(--bg-input)", fontSize: "15px" }}
                >
                  {em}
                </button>
              ))}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSendComment();
              }}
              style={{ display: "flex", gap: "6px" }}
            >
              <input
                className="msg-field-input"
                style={{ marginBottom: 0, flex: 1 }}
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
                placeholder="Write a comment or emoji reply..."
              />
              <button type="submit" disabled={replySubmitting || !replyText.trim()} className="ku-btn-primary" style={{ padding: "8px 14px" }}>
                <Send size={14} />
              </button>
            </form>
          </div>
        </div>
      </div>
    );
  };

  const renderComposer = () => {
    if (!composeOpen) return null;
    return (
      <div className="ku-modal-backdrop" onClick={() => setComposeOpen(false)}>
        <form className="ku-modal-box" style={{ maxWidth: "480px" }} onSubmit={handlePublish} onClick={(e) => e.stopPropagation()}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "10px" }}>
            <h3 style={{ margin: 0, fontSize: "16px" }}>New Friend Post (Lasts 10 Hours)</h3>
            <button type="button" onClick={() => setComposeOpen(false)} className="msg-icon-btn">
              <X size={18} />
            </button>
          </div>

          <label className="msg-field-label">Headline</label>
          <input
            className="msg-field-input"
            value={headline}
            onChange={(e) => setHeadline(e.target.value)}
            placeholder="Share a headline (e.g. Ggaba CS group study at 4pm)"
            maxLength={160}
          />

          <label className="msg-field-label">Details (Optional)</label>
          <textarea
            className="msg-field-input"
            rows={3}
            value={caption}
            onChange={(e) => setCaption(e.target.value)}
            placeholder="Write a status update..."
          />

          <div style={{ marginBottom: "12px" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "6px" }}>
              <span style={{ fontSize: "12px", fontWeight: 600 }}>Photos ({photos.length} / 5 max)</span>
              <label className="ku-nav-pill" style={{ cursor: photos.length >= 5 ? "not-allowed" : "pointer", opacity: photos.length >= 5 ? 0.5 : 1 }}>
                <ImagePlus size={14} /> Add Photos
                <input
                  type="file"
                  accept="image/*"
                  multiple
                  disabled={photos.length >= 5}
                  style={{ display: "none" }}
                  onChange={(e) => {
                    handlePhotoFiles(e.target.files);
                    e.target.value = "";
                  }}
                />
              </label>
            </div>
            {photos.length > 0 && (
              <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                {photos.map((ph, idx) => (
                  <div key={idx} style={{ position: "relative" }}>
                    <img
                      src={URL.createObjectURL(ph)}
                      alt={ph.name}
                      style={{ width: "64px", height: "64px", objectFit: "cover", borderRadius: "10px" }}
                    />
                    <button
                      type="button"
                      onClick={() => setPhotos((prev) => prev.filter((_, i) => i !== idx))}
                      style={{ position: "absolute", top: "-5px", right: "-5px", width: "20px", height: "20px", borderRadius: "50%", border: "none", background: "#dc2626", color: "#fff", fontSize: "11px" }}
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
            <button type="button" onClick={() => setComposeOpen(false)} className="ku-nav-pill">Cancel</button>
            <button type="submit" disabled={submitting} className="ku-btn-primary">
              {submitting ? "Sharing..." : "Publish (10h)"}
            </button>
          </div>
        </form>
      </div>
    );
  };

  if (fullView) {
    return (
      <div className="fp-feed-wrap">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "10px", marginBottom: "16px" }}>
          <div>
            <h2 style={{ margin: 0, fontSize: "20px" }}>Friend Post Headlines &amp; Campus Alerts</h2>
            <p style={{ margin: "2px 0 0", fontSize: "12.5px", color: "var(--text-muted)" }}>
              Friend statuses (up to 5 photos), System Updates, Upgrades, and Quiz Alerts remain visible for 10 hours.
            </p>
          </div>
          <button type="button" onClick={() => setComposeOpen(true)} className="ku-btn-primary">
            <Plus size={15} /> Share Friend Post
          </button>
        </div>

        {posts.length === 0 ? (
          <div className="ku-card" style={{ textAlign: "center", padding: "36px" }}>
            <Flame size={28} color="#10b981" style={{ marginBottom: "8px" }} />
            <p style={{ margin: "0 0 12px", fontSize: "14px", color: "var(--text-muted)" }}>
              No active Friend Posts or Quiz Alerts right now.
            </p>
            <button type="button" onClick={() => setComposeOpen(true)} className="ku-btn-primary">
              <Plus size={15} /> Post a 10h Status
            </button>
          </div>
        ) : (
          <div className="fp-grid">
            {posts.map((p) => {
              const badge = formatPostBadge(p.post_type);
              const cover = p.photos?.[0]?.url;
              return (
                <div
                  key={p.id}
                  className="fp-card"
                  onClick={() => {
                    setSlideIdx(0);
                    setActivePost(p);
                  }}
                >
                  {cover && <img src={cover} alt={p.headline} className="fp-card-cover" />}
                  <div style={{ padding: "12px" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "6px", marginBottom: "6px" }}>
                      <span style={{ padding: "2px 8px", borderRadius: "999px", background: badge.bg, color: "#fff", fontSize: "10.5px", fontWeight: 700 }}>
                        {badge.label}
                      </span>
                      <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>{formatRemaining(p.minutes_remaining)}</span>
                    </div>
                    <div style={{ fontWeight: 800, fontSize: "14px", marginBottom: "4px" }}>{p.headline}</div>
                    {p.caption && (
                      <p style={{ margin: "0 0 8px", fontSize: "12.5px", color: "var(--text-secondary)" }}>
                        {p.caption.slice(0, 120)}
                      </p>
                    )}
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "11.5px", color: "var(--text-muted)" }}>
                      <span>{p.author_name}</span>
                      <span style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}>
                        <MessageCircle size={12} /> {p.comment_count || 0} replies
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
        {renderComposer()}
        {renderViewer()}
      </div>
    );
  }

  // Compact headlines strip visible at top of Messenger on all devices
  return (
    <>
      <div className="fp-strip" aria-label="Friend Post Headlines">
        <button
          type="button"
          onClick={() => setComposeOpen(true)}
          className="fp-chip"
          style={{ borderColor: "var(--brand-emerald)", color: "var(--brand-emerald)" }}
        >
          <Plus size={14} /> Post Status
        </button>

        {posts.slice(0, 12).map((p) => {
          const badge = formatPostBadge(p.post_type);
          return (
            <button
              key={p.id}
              type="button"
              onClick={() => {
                setSlideIdx(0);
                setActivePost(p);
              }}
              className="fp-chip"
              title={`${p.author_name}: ${p.headline}`}
            >
              <span className="fp-chip-badge" style={{ background: badge.bg }}>{badge.label}</span>
              <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{p.headline}</span>
            </button>
          );
        })}

        {posts.length > 0 && onOpenFullFeed && (
          <button type="button" onClick={onOpenFullFeed} className="fp-chip">
            <Flame size={13} color="#10b981" /> View All ({posts.length})
          </button>
        )}
      </div>
      {renderComposer()}
      {renderViewer()}
    </>
  );
}
