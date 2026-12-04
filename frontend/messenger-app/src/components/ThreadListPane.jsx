import React, { useState } from "react";
import {
  Archive,
  BellOff,
  Bookmark,
  Check,
  Edit,
  EyeOff,
  Heart,
  MoreHorizontal,
  Pin,
  Search,
  Trash2,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { Avatar } from "./Avatar";

function formatTime(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const now = new Date();
  if (d.toDateString() === now.toDateString()) {
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
  return d.toLocaleDateString([], { month: "short", day: "numeric" });
}

export function ThreadListPane({
  threads,
  groupInvites = [],
  hiddenUsernames = new Set(),
  friendUsernames = new Set(),
  activeThreadId,
  activeSection,
  searchQuery,
  onSearchChange,
  onSelectThread,
  onRespondGroupInvite,
  onOpenNewChat,
  onOpenNewGroup,
  onMuteThread,
  onPinThread,
  onMarkThread,
  onFavouriteThread,
  onArchiveThread,
  onSaveContact,
  onHideContact,
  onDeleteThread,
  mobileHidden,
}) {
  const [menuThreadId, setMenuThreadId] = useState(null);
  const [showArchived, setShowArchived] = useState(false);

  const sectionTitle = {
    all: "All Chats",
    friends: "Friends",
    favourites: "Favourites (Frequent Chats)",
    groups: "Group Chats",
    classmates: "Classmates",
    starred: "Starred / Pinned",
    media: "Media & Image Library",
    marked: "Marked",
    unread: "Unread",
  };

  let filtered = threads.filter((t) => {
    const isGroup = t.thread_type === "GROUP" || t.thread_type === "CAMPUS_CHANNEL";
    const otherUsername = !isGroup ? t.recipient?.username : "";

    if (!showArchived && t.is_archived) return false;
    if (showArchived && !t.is_archived) return false;

    if (!searchQuery.trim() && otherUsername && hiddenUsernames.has(otherUsername)) {
      return false;
    }

    if (activeSection === "friends" && (!otherUsername || !friendUsernames.has(otherUsername))) return false;
    if (activeSection === "favourites" && !t.is_favourite && (t.message_count || 0) < 2) return false;
    if (activeSection === "groups" && t.thread_type !== "GROUP") return false;
    if (activeSection === "classmates" && t.thread_type !== "CLASSMATES" && t.thread_type !== "DIRECT") return false;
    if (activeSection === "starred" && !t.is_pinned) return false;
    if (activeSection === "marked" && !t.is_marked) return false;
    if (activeSection === "unread" && (t.unread_count || 0) === 0) return false;

    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const name = (
        isGroup ? `${t.title || ""} ${t.reason || ""}` : t.recipient?.display_name || ""
      ).toLowerCase();
      const preview = (t.last_message?.body || "").toLowerCase();
      return name.includes(q) || preview.includes(q);
    }
    return true;
  });

  if (activeSection === "favourites") {
    filtered = [...filtered].sort((a, b) => {
      if (a.is_favourite !== b.is_favourite) return a.is_favourite ? -1 : 1;
      return (b.message_count || 0) - (a.message_count || 0);
    });
  }

  const showInvites =
    groupInvites.length > 0 &&
    !showArchived &&
    (activeSection === "all" || activeSection === "groups");

  return (
    <section className={`msg-list-pane ${mobileHidden ? "mobile-hidden" : ""}`}>
      <div className="msg-list-header">
        <h1 className="msg-list-title">{sectionTitle[activeSection] || "All Chats"}</h1>
        <div style={{ display: "flex", alignItems: "center", gap: "4px" }}>
          <button type="button" onClick={onOpenNewGroup} title="New Study Group" className="msg-icon-btn">
            <Users size={16} />
          </button>
          <button type="button" onClick={onOpenNewChat} title="New Message" className="msg-icon-btn">
            <Edit size={16} />
          </button>
        </div>
      </div>

      <div className="msg-search-box">
        <div className="msg-search-input-wrap">
          <Search size={15} color="#64748b" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search previous & recent chats"
          />
        </div>
      </div>

      {showInvites && (
        <div className="msg-invite-section">
          <div className="msg-invite-heading">
            Group Chat Requests ({groupInvites.length})
          </div>
          {groupInvites.map((inv) => (
            <div key={inv.id} className="msg-invite-card">
              <div style={{ minWidth: 0 }}>
                <div style={{ fontWeight: 700, fontSize: "13px" }}>
                  {inv.thread_title}
                  {inv.thread_reason && (
                    <span style={{ marginLeft: "6px", fontSize: "11px", color: "var(--brand-blue)" }}>
                      · {inv.thread_reason}
                    </span>
                  )}
                </div>
                <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                  Invited by {inv.inviter_name} · {inv.member_count} member{inv.member_count === 1 ? "" : "s"}
                </div>
              </div>
              <div className="msg-invite-actions">
                <button
                  type="button"
                  onClick={() => onRespondGroupInvite(inv.id, "accept")}
                  className="msg-invite-accept"
                >
                  <Check size={13} /> Accept
                </button>
                <button
                  type="button"
                  onClick={() => onRespondGroupInvite(inv.id, "decline")}
                  className="msg-invite-decline"
                >
                  <X size={13} /> Decline
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0 16px 8px", fontSize: "12px", color: "var(--text-muted)" }}>
        <span style={{ fontWeight: 700 }}>
          {showArchived
            ? `Archived Chats (${filtered.length})`
            : `Previous & Recent Chats (${filtered.length})`}
        </span>
        <button
          type="button"
          onClick={() => setShowArchived((v) => !v)}
          style={{
            background: "transparent",
            border: "none",
            color: "var(--brand-blue)",
            fontWeight: 600,
            display: "inline-flex",
            alignItems: "center",
            gap: "4px",
          }}
        >
          <Archive size={12} />
          {showArchived ? "Back to Inbox" : "Archived"}
        </button>
      </div>

      <div className="msg-threads-scroll">
        {filtered.length === 0 ? (
          <div style={{ textAlign: "center", padding: "36px 16px" }}>
            <p style={{ margin: "0 0 6px", fontSize: "14px", fontWeight: 700 }}>
              {activeSection === "unread"
                ? "No unread chats"
                : activeSection === "marked"
                ? "No marked chats"
                : "No conversations yet"}
            </p>
            <p style={{ margin: "0 0 16px", fontSize: "12px", color: "var(--text-muted)" }}>
              Start a chat with a registered student or create a study group.
            </p>
            <button type="button" onClick={onOpenNewChat} className="ku-btn-primary" style={{ background: "var(--brand-blue)" }}>
              Start Conversation
            </button>
          </div>
        ) : (
          filtered.map((t) => {
            const isGroup = t.thread_type === "GROUP" || t.thread_type === "CAMPUS_CHANNEL";
            const displayName = isGroup ? t.title || "Study Group" : t.recipient?.display_name || "Student";
            const isActive = t.id === activeThreadId;

            return (
              <div
                key={t.id}
                className={`msg-thread-row ${isActive ? "active" : ""}`}
                onClick={() => {
                  setMenuThreadId(null);
                  onSelectThread(t);
                }}
              >
                <Avatar
                  name={displayName}
                  url={t.recipient?.avatar_url}
                  color={isGroup ? t.avatar_color : t.recipient?.avatar_color}
                  size="md"
                  status={t.recipient?.availability_status}
                  showStatus={!isGroup}
                />

                <div className="msg-thread-meta">
                  <div className="msg-thread-top">
                    <span className="msg-thread-name">
                      {t.is_pinned && <Pin size={11} color="#4b6bfb" style={{ marginRight: "4px", verticalAlign: "middle" }} />}
                      {t.is_favourite && <Heart size={11} color="#e11d48" style={{ marginRight: "4px", verticalAlign: "middle" }} />}
                      {t.is_marked && <Bookmark size={11} color="#f59e0b" style={{ marginRight: "4px", verticalAlign: "middle" }} />}
                      {displayName}
                      {t.is_muted && <BellOff size={11} color="#94a3b8" style={{ marginLeft: "4px", verticalAlign: "middle" }} />}
                    </span>
                    <span className="msg-thread-time">
                      {formatTime(t.last_message?.created_at || t.last_message_at)}
                    </span>
                  </div>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "6px" }}>
                    <p className="msg-thread-preview">
                      {t.last_message ? t.last_message.body : "No messages yet — tap to start chatting"}
                    </p>
                    {t.unread_count > 0 && (
                      <span
                        style={{
                          minWidth: "18px",
                          height: "18px",
                          padding: "0 5px",
                          borderRadius: "999px",
                          background: "var(--brand-blue)",
                          color: "#fff",
                          fontSize: "10px",
                          fontWeight: 700,
                          display: "inline-flex",
                          alignItems: "center",
                          justifyContent: "center",
                        }}
                      >
                        {t.unread_count}
                      </span>
                    )}
                  </div>
                </div>

                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    setMenuThreadId((prev) => (prev === t.id ? null : t.id));
                  }}
                  title="Thread actions"
                  className="msg-icon-btn"
                  style={{ width: "28px", height: "28px" }}
                >
                  <MoreHorizontal size={15} />
                </button>

                {menuThreadId === t.id && (
                  <div onClick={(e) => e.stopPropagation()} className="msg-popover">
                    <button
                      type="button"
                      onClick={() => {
                        setMenuThreadId(null);
                        onMuteThread(t);
                      }}
                      className="msg-popover-item"
                    >
                      <BellOff size={14} />
                      {t.is_muted ? "Unmute" : "Mute"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setMenuThreadId(null);
                        onPinThread(t);
                      }}
                      className="msg-popover-item"
                    >
                      <Pin size={14} />
                      {t.is_pinned ? "Unpin" : "Pin"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setMenuThreadId(null);
                        onMarkThread?.(t);
                      }}
                      className="msg-popover-item"
                    >
                      <Bookmark size={14} />
                      {t.is_marked ? "Unmark" : "Mark"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setMenuThreadId(null);
                        onFavouriteThread?.(t);
                      }}
                      className="msg-popover-item"
                    >
                      <Heart size={14} />
                      {t.is_favourite ? "Unfavourite" : "Favourite"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setMenuThreadId(null);
                        onArchiveThread(t);
                      }}
                      className="msg-popover-item"
                    >
                      <Archive size={14} />
                      {t.is_archived ? "Unarchive" : "Archive"}
                    </button>
                    {!isGroup && t.recipient?.username && (
                      <>
                        <button
                          type="button"
                          onClick={() => {
                            setMenuThreadId(null);
                            onSaveContact?.(t.recipient.username);
                          }}
                          className="msg-popover-item"
                        >
                          <UserCheck size={14} /> Save to Contacts
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setMenuThreadId(null);
                            onHideContact?.(t.recipient.username);
                          }}
                          className="msg-popover-item"
                        >
                          <EyeOff size={14} /> Hide Contact
                        </button>
                      </>
                    )}
                    <div style={{ borderTop: "1px solid var(--border-color)", margin: "4px 0" }} />
                    <button
                      type="button"
                      onClick={() => {
                        setMenuThreadId(null);
                        onDeleteThread(t);
                      }}
                      className="msg-popover-item danger"
                    >
                      <Trash2 size={14} />
                      Delete chat
                    </button>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}
