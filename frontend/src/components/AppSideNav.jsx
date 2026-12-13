import React, { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  ChevronUp,
  GraduationCap,
  LogOut,
  MessageSquare,
  Plus,
  Settings,
  ShieldAlert,
  Trash2,
  User,
  X,
} from "lucide-react";
import { Avatar } from "./Avatar";

export function AppSideNav({
  onNavigate,
  profile,
  navState, // "expanded" | "closed"
  onClose,
  onOpenSettings,
  onRequestLogout,
  chatSessions = [],
  activeChatSessionId,
  onSelectChatSession,
  onNewChatSession,
  onDeleteChatSession,
}) {
  const isClosed = navState === "closed";
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const accountMenuRef = useRef(null);

  useEffect(() => {
    if (isClosed && accountMenuOpen) {
      setAccountMenuOpen(false);
    }
  }, [isClosed, accountMenuOpen]);

  useEffect(() => {
    if (!accountMenuOpen) return;
    const handleOutside = (e) => {
      if (accountMenuRef.current && !accountMenuRef.current.contains(e.target)) {
        setAccountMenuOpen(false);
      }
    };
    const handleKey = (e) => {
      if (e.key === "Escape") setAccountMenuOpen(false);
    };
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("touchstart", handleOutside, { passive: true });
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("touchstart", handleOutside);
      document.removeEventListener("keydown", handleKey);
    };
  }, [accountMenuOpen]);

  const role = profile?.role;
  const roleWorkspace = ["STAFF", "LECTURER", "TEACHER"].includes(role)
    ? { path: "/studio", label: "Teaching Studio", icon: <GraduationCap size={16} /> }
    : role === "KNOWLEDGE_ADMIN"
    ? { path: "/knowledge", label: "Knowledge Studio", icon: <BookOpen size={16} /> }
    : role === "MODERATOR"
    ? { path: "/moderation", label: "Moderation Desk", icon: <ShieldAlert size={16} /> }
    : null;

  return (
    <aside className={`ku-dash-sidenav ${isClosed ? "closed" : ""}`} aria-hidden={isClosed}>
      {/* Top Brand + Close Button */}
      <div style={{ display: "flex", flexDirection: "column", minHeight: 0, flex: 1 }}>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: "8px",
            marginBottom: "14px",
            flexShrink: 0,
          }}
        >
          <button
            type="button"
            onClick={() => onNavigate("/")}
            title="KUCONNECT AI Home"
            style={{
              display: "flex",
              alignItems: "center",
              gap: "8px",
              border: "none",
              background: "transparent",
              padding: 0,
              fontWeight: 800,
              fontSize: "14px",
            }}
          >
            <img src="/images/ku-app-icon-192.png" alt="Kampala University" style={{ width: "34px", height: "34px", borderRadius: "8px", objectFit: "cover" }} />
            <span>KU CONNECT AI</span>
          </button>

          <button
            type="button"
            onClick={onClose}
            title="Close SideNav"
            aria-label="Close SideNav"
            className="msg-icon-btn"
          >
            <X size={17} />
          </button>
        </div>

        {/* New AI Enquiry Button */}
        <button
          type="button"
          onClick={onNewChatSession}
          title="New AI Enquiry"
          className="ku-btn-primary"
          style={{
            width: "100%",
            height: "38px",
            padding: "0 12px",
            marginBottom: roleWorkspace ? "8px" : "14px",
            flexShrink: 0,
            fontSize: "13px",
          }}
        >
          <Plus size={16} />
          <span>New AI Enquiry</span>
        </button>

        {roleWorkspace && (
          <button
            type="button"
            onClick={() => onNavigate(roleWorkspace.path)}
            title={roleWorkspace.label}
            className="ku-borderless-row"
            style={{
              width: "100%",
              marginBottom: "14px",
              flexShrink: 0,
              justifyContent: "flex-start",
              gap: "8px",
              fontSize: "13px",
              fontWeight: 700,
              color: "#4b6bfb",
            }}
          >
            {roleWorkspace.icon}
            <span>{roleWorkspace.label}</span>
          </button>
        )}

        {/* Recent Conversations */}
        <div style={{ display: "flex", flexDirection: "column", minHeight: 0, flex: 1 }}>
          <div
            style={{
              fontSize: "11px",
              fontWeight: 700,
              textTransform: "uppercase",
              letterSpacing: "0.04em",
              color: "var(--text-muted)",
              padding: "0 4px 8px",
              flexShrink: 0,
            }}
          >
            Recent Conversations
          </div>
          <div style={{ flex: 1, overflowY: "auto", paddingRight: "2px" }}>
            {chatSessions.length === 0 ? (
              <p style={{ fontSize: "12px", color: "var(--text-muted)", padding: "4px" }}>
                No saved conversations yet.
              </p>
            ) : (
              chatSessions.map((s) => (
                <div
                  key={s.public_id}
                  onClick={() => onSelectChatSession(s.public_id)}
                  className={`ku-session-item ${activeChatSessionId === s.public_id ? "active" : ""}`}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: "6px",
                    cursor: "pointer",
                    padding: "8px 10px",
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: "8px", minWidth: 0, flex: 1 }}>
                    <MessageSquare size={14} style={{ flexShrink: 0, color: "var(--text-muted)" }} />
                    <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", fontSize: "12.5px" }}>
                      {s.title || "Untitled Enquiry"}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteChatSession(s.public_id);
                    }}
                    title="Delete conversation"
                    className="msg-icon-btn"
                    style={{ width: "24px", height: "24px", flexShrink: 0 }}
                  >
                    <Trash2 size={12} />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Consolidated Bottom Profile & All Settings Menu */}
      <div
        ref={accountMenuRef}
        className="ku-sidenav-account-wrap"
        style={{ paddingTop: "10px", flexShrink: 0 }}
      >
        {accountMenuOpen && (
          <div className="ku-sidenav-account-menu" role="menu" aria-label="Profile & All Settings">
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setAccountMenuOpen(false);
                onNavigate("/profile");
              }}
              className="ku-sidenav-account-item"
            >
              <User size={15} />
              <span>My Profile</span>
            </button>

            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setAccountMenuOpen(false);
                onOpenSettings("theme");
              }}
              className="ku-sidenav-account-item"
            >
              <Settings size={15} />
              <span>Account &amp; App Settings</span>
            </button>

            <div className="ku-sidenav-account-divider" />

            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setAccountMenuOpen(false);
                onRequestLogout();
              }}
              className="ku-sidenav-account-item danger"
            >
              <LogOut size={15} />
              <span>Log Out</span>
            </button>
          </div>
        )}

        <button
          type="button"
          onClick={() => setAccountMenuOpen((v) => !v)}
          aria-expanded={accountMenuOpen}
          aria-haspopup="menu"
          title="Profile & All Settings"
          className={`ku-sidenav-account-trigger ${accountMenuOpen ? "open" : ""}`}
        >
          <Avatar
            name={profile?.display_name || profile?.username || "Student"}
            url={profile?.avatar_url}
            color={profile?.avatar_color}
            size="sm"
            status={profile?.availability_status || "ONLINE"}
            showStatus
          />
          <div style={{ minWidth: 0, flex: 1, textAlign: "left" }}>
            <div style={{ fontSize: "13px", fontWeight: 700, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              Profile &amp; All Settings
            </div>
            <div style={{ fontSize: "11px", color: "var(--text-muted)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {profile?.display_name || profile?.username || "Account"}
            </div>
          </div>
          <ChevronUp
            size={16}
            style={{
              flexShrink: 0,
              color: "var(--text-muted)",
              transform: accountMenuOpen ? "rotate(180deg)" : "rotate(0deg)",
              transition: "transform 0.16s ease",
            }}
          />
        </button>
      </div>
    </aside>
  );
}
