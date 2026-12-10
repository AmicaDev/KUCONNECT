import React from "react";
import {
  BookOpen,
  GraduationCap,
  LogOut,
  MessageSquare,
  Plus,
  Settings,
  ShieldAlert,
  Trash2,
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

      {/* Bottom Profile, All Settings & Log Out (clean borderless) */}
      <div className="msg-sidenav-group" style={{ paddingTop: "10px", flexShrink: 0 }}>
        <button
          type="button"
          onClick={() => onOpenSettings("theme")}
          title="All Settings"
          className="ku-settings-nav-clean"
        >
          <Settings size={18} />
          <span className="msg-rail-label">All Settings</span>
        </button>

        <button
          type="button"
          onClick={() => onNavigate("/profile")}
          title={profile?.display_name || "Profile"}
          className="ku-settings-nav-clean"
        >
          <Avatar
            name={profile?.display_name || profile?.username || "Student"}
            url={profile?.avatar_url}
            color={profile?.avatar_color}
            size="sm"
            status={profile?.availability_status || "ONLINE"}
            showStatus
          />
          <span className="msg-rail-label" style={{ textAlign: "left" }}>
            {profile?.display_name || profile?.username}
          </span>
        </button>

        <button
          type="button"
          onClick={onRequestLogout}
          title="Log Out"
          className="ku-logout-btn-clean"
          style={{ width: "100%", justifyContent: "flex-start" }}
        >
          <LogOut size={18} />
          <span className="msg-rail-label">Log Out</span>
        </button>
      </div>
    </aside>
  );
}
