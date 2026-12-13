import React, { useEffect, useMemo, useRef, useState } from "react";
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
  Video,
  X,
} from "lucide-react";
import { api } from "../api";
import { compressImageFile } from "../utils/mediaCompress";
import { isHiddenInternalUser } from "../utils/userPrivacy";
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

function formatSec(sec) {
  const s = Math.max(0, Math.round(Number(sec || 0)));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${m}:${String(rem).padStart(2, "0")}`;
}

function buildVideoSlices(durationSec) {
  const dur = Math.min(180, Math.max(1, Number(durationSec || 0)));
  const count = Math.min(3, Math.max(1, Math.ceil(dur / 60)));
  const slices = [];
  for (let i = 0; i < count; i += 1) {
    slices.push({
      order: i + 1,
      start_seconds: i * 60,
      end_seconds: Math.min(dur, (i + 1) * 60),
    });
  }
  return slices;
}

function getVideoDuration(file) {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file);
    const v = document.createElement("video");
    v.preload = "metadata";
    v.onloadedmetadata = () => {
      const d = Number.isFinite(v.duration) ? v.duration : 0;
      URL.revokeObjectURL(url);
      resolve(d);
    };
    v.onerror = () => {
      URL.revokeObjectURL(url);
      resolve(0);
    };
    v.src = url;
  });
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
  const [videoFile, setVideoFile] = useState(null);
  const [videoDuration, setVideoDuration] = useState(0);
  const [videoError, setVideoError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [activePost, setActivePost] = useState(null);
  const [slideIdx, setSlideIdx] = useState(0);
  const [slideProgress, setSlideProgress] = useState(0);
  const [replyText, setReplyText] = useState("");
  const [replySubmitting, setReplySubmitting] = useState(false);
  const videoPlayerRef = useRef(null);

  const visiblePosts = useMemo(() => {
    const items = Array.isArray(posts) ? posts : [];
    if (isHiddenInternalUser(currentUser)) return items;
    return items.filter(
      (p) => p.post_type !== "USER_STATUS" || !isHiddenInternalUser({ role: p.author_role })
    );
  }, [posts, currentUser]);

  const mediaSlides = useMemo(() => {
    if (!activePost) return [];
    const list = [];
    (activePost.photos || []).forEach((ph) => {
      list.push({ kind: "photo", id: `p-${ph.id}`, url: ph.url });
    });
    const vSlides = activePost.video_slides || [];
    if (vSlides.length > 0) {
      vSlides.forEach((vs) => {
        list.push({
          kind: "video",
          id: `v-${vs.id}`,
          url: vs.url || activePost.video_url,
          order: vs.order,
          start_seconds: Number(vs.start_seconds || 0),
          end_seconds: Number(vs.end_seconds || 60),
        });
      });
    } else if (activePost.video_url) {
      list.push({
        kind: "video",
        id: "v-single",
        url: activePost.video_url,
        order: 1,
        start_seconds: 0,
        end_seconds: Number(activePost.video_duration_seconds || 60),
      });
    }
    return list;
  }, [activePost]);

  const activeSlide = mediaSlides.length > 0 ? mediaSlides[slideIdx % mediaSlides.length] : null;

  useEffect(() => {
    if (!activePost || !activeSlide || activeSlide.kind !== "video") {
      setSlideProgress(0);
      return;
    }
    const vid = videoPlayerRef.current;
    if (!vid) return;
    const seekAndPlay = () => {
      try {
        vid.currentTime = activeSlide.start_seconds || 0;
        vid.play().catch(() => {});
      } catch {
        // ignore seek before ready
      }
    };
    if (vid.readyState >= 1) {
      seekAndPlay();
    } else {
      vid.onloadedmetadata = seekAndPlay;
    }
    setSlideProgress(0);
  }, [activePost?.id, slideIdx, activeSlide?.id]);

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

  const handleVideoSelected = async (file) => {
    setVideoError("");
    if (!file) return;
    const dur = await getVideoDuration(file);
    if (dur > 180) {
      setVideoFile(null);
      setVideoDuration(0);
      setVideoError(
        `Selected video is ${formatSec(dur)}. Status videos must be 3 minutes (3:00) or shorter — videos over 1:00 auto-split into 1-minute slides.`
      );
      return;
    }
    setVideoFile(file);
    setVideoDuration(dur > 0 ? Math.round(dur * 10) / 10 : 60);
  };

  const handlePublish = async (e) => {
    e.preventDefault();
    if (!headline.trim() && !caption.trim() && photos.length === 0 && !videoFile) return;
    setSubmitting(true);
    try {
      await api.createFriendPost({
        headline: headline.trim(),
        caption: caption.trim(),
        photos,
        video: videoFile,
        videoDuration,
      });
      setHeadline("");
      setCaption("");
      setPhotos([]);
      setVideoFile(null);
      setVideoDuration(0);
      setVideoError("");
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
    const safeIdx = mediaSlides.length > 0 ? slideIdx % mediaSlides.length : 0;
    const badge = formatPostBadge(activePost.post_type);
    const canDelete =
      activePost.author_username === currentUser?.username ||
      ["ADMIN", "SUPERADMIN", "MODERATOR"].includes(currentUser?.role);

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

          {mediaSlides.length > 0 && (
            <div style={{ position: "relative", borderRadius: "14px", overflow: "hidden", background: "#000", marginBottom: "12px" }}>
              {/* Segmented Status Slide Progress Bars */}
              {mediaSlides.length > 1 && (
                <div style={{ position: "absolute", top: "8px", left: "8px", right: "8px", zIndex: 5, display: "flex", gap: "4px" }}>
                  {mediaSlides.map((s, idx) => {
                    const pct = idx < safeIdx ? 100 : idx === safeIdx ? (s.kind === "video" ? slideProgress : 100) : 0;
                    return (
                      <button
                        key={s.id}
                        type="button"
                        onClick={() => setSlideIdx(idx)}
                        style={{ flex: 1, height: "4px", borderRadius: "999px", border: "none", padding: 0, background: "rgba(255,255,255,0.28)", overflow: "hidden" }}
                        title={`Slide ${idx + 1}`}
                      >
                        <div style={{ width: `${pct}%`, height: "100%", background: "#10b981", transition: "width 0.15s linear" }} />
                      </button>
                    );
                  })}
                </div>
              )}

              {activeSlide?.kind === "video" ? (
                <video
                  ref={videoPlayerRef}
                  src={activeSlide.url}
                  controls
                  playsInline
                  style={{ width: "100%", maxHeight: "340px", display: "block", background: "#000" }}
                  onTimeUpdate={(e) => {
                    const v = e.currentTarget;
                    const start = activeSlide.start_seconds || 0;
                    const end = activeSlide.end_seconds || 60;
                    const span = Math.max(1, end - start);
                    const pct = Math.max(0, Math.min(100, ((v.currentTime - start) / span) * 100));
                    setSlideProgress(pct);
                    if (v.currentTime >= end - 0.12) {
                      if (safeIdx + 1 < mediaSlides.length) {
                        setSlideIdx(safeIdx + 1);
                      } else {
                        v.pause();
                      }
                    }
                  }}
                />
              ) : (
                <img
                  src={activeSlide?.url}
                  alt={`${activePost.headline} ${safeIdx + 1}`}
                  style={{ width: "100%", maxHeight: "340px", objectFit: "contain", display: "block" }}
                />
              )}

              {mediaSlides.length > 1 && (
                <>
                  <button
                    type="button"
                    onClick={() => setSlideIdx((i) => (i - 1 + mediaSlides.length) % mediaSlides.length)}
                    className="msg-icon-btn"
                    style={{ position: "absolute", left: "8px", top: "50%", transform: "translateY(-50%)", background: "rgba(0,0,0,0.55)", color: "#fff" }}
                  >
                    <ChevronLeft size={18} />
                  </button>
                  <button
                    type="button"
                    onClick={() => setSlideIdx((i) => (i + 1) % mediaSlides.length)}
                    className="msg-icon-btn"
                    style={{ position: "absolute", right: "8px", top: "50%", transform: "translateY(-50%)", background: "rgba(0,0,0,0.55)", color: "#fff" }}
                  >
                    <ChevronRight size={18} />
                  </button>
                  <span style={{ position: "absolute", top: "18px", right: "10px", padding: "2px 8px", borderRadius: "999px", background: "rgba(0,0,0,0.68)", color: "#fff", fontSize: "11px" }}>
                    Slide {safeIdx + 1} / {mediaSlides.length}
                    {activeSlide?.kind === "video" ? ` (${formatSec(activeSlide.start_seconds)}–${formatSec(activeSlide.end_seconds)})` : ""}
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
    const plannedSlices = videoFile ? buildVideoSlices(videoDuration) : [];
    return (
      <div className="ku-modal-backdrop" onClick={() => setComposeOpen(false)}>
        <form className="ku-modal-box" style={{ maxWidth: "490px" }} onSubmit={handlePublish} onClick={(e) => e.stopPropagation()}>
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
            rows={2}
            value={caption}
            onChange={(e) => setCaption(e.target.value)}
            placeholder="Write a status update..."
          />

          {/* Photos (up to 5) */}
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
                      style={{ width: "60px", height: "60px", objectFit: "cover", borderRadius: "10px" }}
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

          {/* Video Status (1 min per slide, max 3 mins -> auto-split into up to 3 slides) */}
          <div style={{ marginBottom: "14px", padding: "10px", borderRadius: "12px", background: "var(--bg-input)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
              <div>
                <div style={{ fontSize: "12px", fontWeight: 700 }}>Status Video (1 min/slide, up to 3 mins max)</div>
                <div style={{ fontSize: "11px", color: "var(--text-muted)" }}>
                  Videos over 1:00 automatically split into 1-minute slides (max 3:00).
                </div>
              </div>
              <label className="ku-nav-pill" style={{ cursor: "pointer" }}>
                <Video size={14} /> {videoFile ? "Change Video" : "Add Video"}
                <input
                  type="file"
                  accept="video/*"
                  style={{ display: "none" }}
                  onChange={(e) => {
                    handleVideoSelected(e.target.files?.[0]);
                    e.target.value = "";
                  }}
                />
              </label>
            </div>

            {videoError && (
              <p style={{ margin: "8px 0 0", fontSize: "12px", color: "var(--danger)", fontWeight: 600 }}>
                {videoError}
              </p>
            )}

            {videoFile && (
              <div style={{ marginTop: "8px" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "12px", fontWeight: 600 }}>
                  <span>{videoFile.name} ({formatSec(videoDuration)})</span>
                  <button
                    type="button"
                    onClick={() => { setVideoFile(null); setVideoDuration(0); }}
                    style={{ border: "none", background: "transparent", color: "var(--danger)", fontSize: "11.5px", fontWeight: 700 }}
                  >
                    Remove
                  </button>
                </div>
                <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginTop: "6px" }}>
                  {plannedSlices.map((sl) => (
                    <span
                      key={sl.order}
                      style={{ padding: "2px 8px", borderRadius: "999px", background: "rgba(16,185,129,0.16)", color: "#059669", fontSize: "11px", fontWeight: 700 }}
                    >
                      Slide {sl.order}: {formatSec(sl.start_seconds)} – {formatSec(sl.end_seconds)}
                    </span>
                  ))}
                </div>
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
              Friend statuses (up to 5 photos or 1–3 min video slides), System Updates, Upgrades, and Quiz Alerts remain visible for 10 hours.
            </p>
          </div>
          <button type="button" onClick={() => setComposeOpen(true)} className="ku-btn-primary">
            <Plus size={15} /> Share Friend Post
          </button>
        </div>

        {visiblePosts.length === 0 ? (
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
            {visiblePosts.map((p) => {
              const badge = formatPostBadge(p.post_type);
              const cover = p.photos?.[0]?.url;
              const videoSlidesCount = (p.video_slides || []).length;
              return (
                <div
                  key={p.id}
                  className="fp-card"
                  onClick={() => {
                    setSlideIdx(0);
                    setActivePost(p);
                  }}
                >
                  {cover ? (
                    <img src={cover} alt={p.headline} className="fp-card-cover" />
                  ) : p.video_url ? (
                    <div style={{ height: "140px", background: "#0f172a", color: "#fff", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: "6px" }}>
                      <Video size={26} color="#10b981" />
                      <span style={{ fontSize: "12px", fontWeight: 700 }}>
                        Status Video · {videoSlidesCount || 1} slide{videoSlidesCount === 1 ? "" : "s"}
                      </span>
                    </div>
                  ) : null}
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

        {visiblePosts.slice(0, 12).map((p) => {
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

        {visiblePosts.length > 0 && onOpenFullFeed && (
          <button type="button" onClick={onOpenFullFeed} className="fp-chip">
            <Flame size={13} color="#10b981" /> View All ({visiblePosts.length})
          </button>
        )}
      </div>
      {renderComposer()}
      {renderViewer()}
    </>
  );
}
