import React, { useEffect, useRef, useState } from "react";
import {
  Bookmark,
  Bot,
  Eraser,
  EyeOff,
  Flame,
  GraduationCap,
  Heart,
  Home,
  Image as ImageIcon,
  KeyRound,
  LogOut,
  MailWarning,
  MessageSquare,
  MoreVertical,
  Palette,
  ShieldBan,
  Sparkles,
  Star,
  Trophy,
  User,
  UserCheck,
  UserCog,
  UserPlus,
  Users,
} from "lucide-react";

export function MessengerTopNav({
  activeSection,
  onSelectSection,
  unreadTotal,
  unreadThreadsCount,
  pendingInvitesCount,
  markedCount,
  friendsCount = 0,
  favouritesCount = 0,
  friendPostsCount = 0,
  onOpenAskAi,
  onOpenSettings,
  onClearCache,
  onOpenChangePassword,
  onOpenChangeUsername,
  onOpenContactsModal,
  onSaveActiveContact,
  onNavigate,
  onRequestLogout,
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    if (!menuOpen) return;
    const onOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setMenuOpen(false);
      }
    };
    const onKey = (e) => {
      if (e.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("mousedown", onOutside);
    document.addEventListener("touchstart", onOutside, { passive: true });
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onOutside);
      document.removeEventListener("touchstart", onOutside);
      document.removeEventListener("keydown", onKey);
    };
  }, [menuOpen]);

  const tabs = [
    { id: "all", label: "All Chats", icon: <MessageSquare size={15} />, badge: unreadTotal },
    { id: "friend_posts", label: "Friend Post", icon: <Flame size={15} />, badge: friendPostsCount },
    { id: "friends", label: "Friends", icon: <UserCheck size={15} />, badge: friendsCount },
    { id: "favourites", label: "Favourites", icon: <Heart size={15} />, badge: favouritesCount },
    { id: "groups", label: "Group Chats", icon: <Users size={15} />, badge: pendingInvitesCount },
    { id: "classmates", label: "Classmates", icon: <GraduationCap size={15} />, badge: 0 },
    { id: "starred", label: "Starred / Pinned", icon: <Star size={15} />, badge: 0 },
    { id: "media", label: "Media & Image Library", icon: <ImageIcon size={15} />, badge: 0 },
    { id: "marked", label: "Marked", icon: <Bookmark size={15} />, badge: markedCount },
    { id: "unread", label: "Unread", icon: <MailWarning size={15} />, badge: unreadThreadsCount },
  ];

  const handleAction = (fn) => {
    setMenuOpen(false);
    fn();
  };

  return (
    <header className="msg-topnav">
      <nav className="msg-topnav-tabs" aria-label="Messenger Categories">
        {tabs.map((tab) => {
          const isActive = activeSection === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => onSelectSection(tab.id)}
              className={`msg-topnav-tab ${isActive ? "active" : ""}`}
            >
              {tab.icon}
              <span>{tab.label}</span>
              {tab.badge > 0 && (
                <span className="msg-topnav-badge">
                  {tab.badge > 99 ? "99+" : tab.badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="msg-topnav-actions">
        <button
          type="button"
          onClick={onOpenAskAi}
          className="msg-ask-ai-btn"
          title="Ask KUCONNECT AI"
        >
          <Sparkles size={15} />
          <span className="msg-ask-ai-label-full">Ask KUCONNECT AI</span>
          <span className="msg-ask-ai-label-short">Ask AI</span>
        </button>

        <div ref={menuRef} style={{ position: "relative" }}>
          <button
            type="button"
            onClick={() => setMenuOpen((v) => !v)}
            className="msg-icon-btn"
            title="Messenger Menu"
            aria-label="Messenger Menu"
          >
            <MoreVertical size={19} />
          </button>

          {menuOpen && (
            <div className="msg-popover msg-topnav-menu">
              <button
                type="button"
                onClick={() => handleAction(() => onOpenSettings("profile"))}
                className="msg-popover-item"
              >
                <User size={15} /> User Profile
              </button>
              <button
                type="button"
                onClick={() => handleAction(() => onOpenSettings("theme"))}
                className="msg-popover-item"
              >
                <Palette size={15} /> Theme &amp; Appearance
              </button>
              <button
                type="button"
                onClick={() => handleAction(onClearCache)}
                className="msg-popover-item"
              >
                <Eraser size={15} /> Clear Cache
              </button>

              <div className="msg-popover-divider" />

              <button
                type="button"
                onClick={() => handleAction(onOpenChangePassword)}
                className="msg-popover-item"
              >
                <KeyRound size={15} /> Change Password
              </button>
              <button
                type="button"
                onClick={() => handleAction(onOpenChangeUsername)}
                className="msg-popover-item"
              >
                <UserCog size={15} /> Change Username
              </button>

              <div className="msg-popover-divider" />

              <button
                type="button"
                onClick={() => handleAction(() => onOpenContactsModal("add"))}
                className="msg-popover-item"
              >
                <UserPlus size={15} /> Add Contact
              </button>
              <button
                type="button"
                onClick={() => handleAction(onSaveActiveContact)}
                className="msg-popover-item"
              >
                <UserCheck size={15} /> Save User to Contact
              </button>
              <button
                type="button"
                onClick={() => handleAction(() => onOpenContactsModal("hide"))}
                className="msg-popover-item"
              >
                <EyeOff size={15} /> Hide Contact
              </button>
              <button
                type="button"
                onClick={() => handleAction(() => onOpenContactsModal("block"))}
                className="msg-popover-item"
                style={{ color: "#d97706" }}
              >
                <ShieldBan size={15} /> Block
              </button>

              <div className="msg-popover-divider" />
              <div className="msg-popover-section-label">Others</div>

              <button
                type="button"
                onClick={() => handleAction(() => onNavigate("/"))}
                className="msg-popover-item"
              >
                <Home size={15} /> Home
              </button>
              <button
                type="button"
                onClick={() => handleAction(() => onNavigate("/chatbot"))}
                className="msg-popover-item"
              >
                <Bot size={15} /> Full AI Chatbot
              </button>
              <button
                type="button"
                onClick={() => handleAction(() => onNavigate("/quizzes"))}
                className="msg-popover-item"
              >
                <Trophy size={15} /> CS Quizzes
              </button>
              <button
                type="button"
                onClick={() => handleAction(() => onNavigate("/profile"))}
                className="msg-popover-item"
              >
                <User size={15} /> Profile Page
              </button>
              <button
                type="button"
                onClick={() => handleAction(onRequestLogout)}
                className="msg-popover-item danger"
              >
                <LogOut size={15} /> Log Out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
