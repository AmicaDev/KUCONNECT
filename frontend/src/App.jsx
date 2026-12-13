import React, { Suspense, lazy, useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bell,
  BookOpen,
  Bot,
  GraduationCap,
  Home,
  LogOut,
  Menu,
  MessageSquare,
  MessageSquarePlus,
  MoreVertical,
  ShieldAlert,
  Trophy,
  User,
  X,
} from "lucide-react";
import { api, sendOfflineBeacon } from "./api";
import { AppSideNav } from "./components/AppSideNav";
import { AskAiPopup } from "./components/AskAiPopup";
import { ChatWorkspace } from "./components/ChatWorkspace";
import { FriendPostBar } from "./components/FriendPostBar";
import {
  ChangePasswordModal,
  ChangeUsernameModal,
  ContactsModal,
} from "./components/MessengerActionModals";
import { MessengerTopNav } from "./components/MessengerTopNav";
import NotificationsModal from "./components/NotificationsModal";
import { OnboardingModal } from "./components/OnboardingModal";
import {
  GlobalSearchModal,
  NewChatModal,
  NewGroupModal,
  SectionPanel,
  ThreadSettingsModal,
} from "./components/SecondaryModals";
import { SettingsModal } from "./components/SettingsModal";
import { ThreadListPane } from "./components/ThreadListPane";
import UserFeedbackModal from "./components/UserFeedbackModal";
import { DEFAULT_PREFS } from "./constants";
import { AuthPage } from "./pages/AuthPage";
import { ChatbotPage } from "./pages/ChatbotPage";
import { HomePage } from "./pages/HomePage";
import { playChime, speakText } from "./utils/audio";
import { clearBootCache, readBootCache, writeBootCache } from "./utils/pageControls";

const AdminDashboard = lazy(() =>
  import("./pages/AdminDashboard").then((m) => ({ default: m.AdminDashboard }))
);
const DeveloperWorkspace = lazy(() =>
  import("./pages/DeveloperWorkspace").then((m) => ({ default: m.DeveloperWorkspace }))
);
const KnowledgeAdminWorkspace = lazy(() =>
  import("./pages/KnowledgeAdminWorkspace").then((m) => ({ default: m.KnowledgeAdminWorkspace }))
);
const ModeratorWorkspace = lazy(() =>
  import("./pages/ModeratorWorkspace").then((m) => ({ default: m.ModeratorWorkspace }))
);
const ProfilePage = lazy(() =>
  import("./pages/ProfilePage").then((m) => ({ default: m.ProfilePage }))
);
const QuizzesPage = lazy(() =>
  import("./pages/QuizzesPage").then((m) => ({ default: m.QuizzesPage }))
);
const StaffWorkspace = lazy(() =>
  import("./pages/StaffWorkspace").then((m) => ({ default: m.StaffWorkspace }))
);

function getDefaultHomeRoute(role) {
  if (role === "DEVELOPER") return "/developer";
  if (role === "KNOWLEDGE_ADMIN") return "/knowledge";
  if (role === "MODERATOR") return "/moderation";
  return "/chatbot";
}

export function App() {
  // Soft refresh / normal reload: boot instantly from cached auth state (no logo splash)
  // while the session is re-verified in the background. Hard reload clears the cache.
  const [bootCache] = useState(() => readBootCache());
  const [route, setRoute] = useState(() => window.location.pathname || "/");
  const [authChecked, setAuthChecked] = useState(() => Boolean(bootCache?.checked));
  const [authenticated, setAuthenticated] = useState(() => Boolean(bootCache?.authenticated));
  const [profile, setProfile] = useState(() => bootCache?.profile || null);
  const [prefs, setPrefs] = useState(() => ({
    ...DEFAULT_PREFS,
    ...(bootCache?.profile?.preferences || {}),
  }));

  useEffect(() => {
    if (!authChecked) return;
    writeBootCache({
      checked: true,
      authenticated: Boolean(authenticated),
      profile: authenticated ? profile : null,
    });
  }, [authChecked, authenticated, profile]);

  // Messenger state
  const [threads, setThreads] = useState([]);
  const [groupInvites, setGroupInvites] = useState([]);
  const [contacts, setContacts] = useState([]);
  const [friends, setFriends] = useState([]);
  const [friendPosts, setFriendPosts] = useState([]);
  const [systemAlerts, setSystemAlerts] = useState([]);
  const [activeThreadId, setActiveThreadId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [typingUsers, setTypingUsers] = useState([]);

  const [activeSection, setActiveSection] = useState("all");
  const [browsePanel, setBrowsePanel] = useState(false);
  const [dashNavOpen, setDashNavOpen] = useState(false);
  const [topMenuOpen, setTopMenuOpen] = useState(false);
  const [chatSessions, setChatSessions] = useState([]);
  const [activeChatSessionId, setActiveChatSessionId] = useState(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [mobileShowChat, setMobileShowChat] = useState(false);

  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsTab, setSettingsTab] = useState("theme");
  const [askAiOpen, setAskAiOpen] = useState(false);
  const [changePasswordOpen, setChangePasswordOpen] = useState(false);
  const [changeUsernameOpen, setChangeUsernameOpen] = useState(false);
  const [contactsModalMode, setContactsModalMode] = useState(null);
  const [toastMessage, setToastMessage] = useState("");
  const [newChatOpen, setNewChatOpen] = useState(false);
  const [newGroupOpen, setNewGroupOpen] = useState(false);
  const [threadSettingsOpen, setThreadSettingsOpen] = useState(false);
  const [globalSearchOpen, setGlobalSearchOpen] = useState(false);
  const [deleteThreadTarget, setDeleteThreadTarget] = useState(null);
  const [privateReplyQuote, setPrivateReplyQuote] = useState(null);
  const [pendingQuiz, setPendingQuiz] = useState(null);
  const [logoutModalOpen, setLogoutModalOpen] = useState(false);
  const [feedbackModalOpen, setFeedbackModalOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [siteMarquee, setSiteMarquee] = useState({ active: false, text: "" });

  useEffect(() => {
    api
      .getSiteAppearance()
      .then((res) => {
        if (res?.marquee_active && res?.marquee_text) {
          setSiteMarquee({ active: true, text: res.marquee_text });
        }
      })
      .catch(() => {});
  }, []);

  const lastMsgIdRef = useRef(null);
  const toastTimerRef = useRef(null);
  const topMenuRef = useRef(null);

  useEffect(() => {
    if (!topMenuOpen) return;
    const onOutside = (e) => {
      if (topMenuRef.current && !topMenuRef.current.contains(e.target)) {
        setTopMenuOpen(false);
      }
    };
    const onKey = (e) => {
      if (e.key === "Escape") setTopMenuOpen(false);
    };
    document.addEventListener("mousedown", onOutside);
    document.addEventListener("touchstart", onOutside, { passive: true });
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onOutside);
      document.removeEventListener("touchstart", onOutside);
      document.removeEventListener("keydown", onKey);
    };
  }, [topMenuOpen]);

  const showToast = useCallback((msg) => {
    setToastMessage(msg);
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => setToastMessage(""), 3200);
  }, []);

  const navigate = useCallback((path) => {
    if (window.location.pathname !== path) {
      window.history.pushState({}, "", path);
    }
    setRoute(path.split("?")[0]);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, []);

  useEffect(() => {
    const onPop = () => setRoute(window.location.pathname || "/");
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  // Theme application
  useEffect(() => {
    const root = document.documentElement;
    const apply = (dark) => {
      root.classList.toggle("dark", dark);
      root.setAttribute("data-theme", dark ? "dark" : "light");
    };
    if (prefs.theme === "dark") {
      apply(true);
    } else if (prefs.theme === "light") {
      apply(false);
    } else {
      const mq = window.matchMedia("(prefers-color-scheme: dark)");
      apply(mq.matches);
      const handler = (e) => apply(e.matches);
      mq.addEventListener("change", handler);
      return () => mq.removeEventListener("change", handler);
    }
  }, [prefs.theme]);

  const loadBootstrap = useCallback(async () => {
    const failOpen = setTimeout(() => setAuthChecked(true), 3500);
    try {
      const sess = await api.getSession();
      if (!sess.authenticated) {
        clearBootCache();
        setAuthenticated(false);
        setProfile(null);
        setAuthChecked(true);
        return null;
      }
      setAuthenticated(true);
      const prof = sess.profile || (await api.getProfile());
      setProfile(prof);
      setPrefs({ ...DEFAULT_PREFS, ...(prof.preferences || {}) });
      setAuthChecked(true);
      if (["ADMIN", "SUPERADMIN"].includes(prof?.role)) {
        return prof;
      }
      api
        .getThreads()
        .then((threadList) => {
          setThreads(threadList);
          if (threadList.length > 0 && !activeThreadId) {
            setActiveThreadId(threadList[0].id);
          }
        })
        .catch(() => {});
      api
        .getGroupInvites()
        .then(setGroupInvites)
        .catch(() => {});
      api
        .getContacts()
        .then(setContacts)
        .catch(() => {});
      api
        .getFriends()
        .then(setFriends)
        .catch(() => {});
      api
        .getFriendPosts()
        .then(setFriendPosts)
        .catch(() => {});
      api
        .getSystemAlerts()
        .then(setSystemAlerts)
        .catch(() => {});
      api
        .getChatSessions()
        .then((data) => setChatSessions(Array.isArray(data) ? data : data?.results || []))
        .catch(() => {});
      return prof;
    } catch {
      setAuthenticated(false);
      return null;
    } finally {
      clearTimeout(failOpen);
      setAuthChecked(true);
    }
  }, [activeThreadId]);

  useEffect(() => {
    loadBootstrap();
  }, [loadBootstrap]);

  // System-managed Online / Offline heartbeat
  useEffect(() => {
    if (!authenticated) return;
    const pingOnline = () => {
      if (document.visibilityState === "visible") {
        api.pingPresence(false).catch(() => {});
      }
    };
    const handleVisibility = () => {
      if (document.visibilityState === "visible") {
        api.pingPresence(false).catch(() => {});
      }
    };
    const handleOfflineNet = () => {
      api.pingPresence(true).catch(() => {});
    };

    pingOnline();
    const timer = setInterval(pingOnline, 30000);
    document.addEventListener("visibilitychange", handleVisibility);
    window.addEventListener("online", pingOnline);
    window.addEventListener("offline", handleOfflineNet);
    window.addEventListener("pagehide", sendOfflineBeacon);
    window.addEventListener("beforeunload", sendOfflineBeacon);

    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", handleVisibility);
      window.removeEventListener("online", pingOnline);
      window.removeEventListener("offline", handleOfflineNet);
      window.removeEventListener("pagehide", sendOfflineBeacon);
      window.removeEventListener("beforeunload", sendOfflineBeacon);
    };
  }, [authenticated]);

  const activeThread = threads.find((t) => t.id === activeThreadId) || null;

  const loadMessages = useCallback(
    async (threadId, markAsRead = false) => {
      try {
        const list = await api.getMessages(threadId);
        const prevLastId = lastMsgIdRef.current;
        const newest = list[list.length - 1];
        if (newest && prevLastId && newest.id > prevLastId && newest.sender_username !== profile?.username) {
          const thr = threads.find((t) => t.id === threadId);
          if (!thr?.is_muted) {
            if (prefs.sound_alerts) playChime();
            if (prefs.desktop_alerts && "Notification" in window && Notification.permission === "granted") {
              new Notification(newest.sender_name, { body: newest.body || "Sent an attachment" });
            }
          }
          const autoRead = thr?.tts_auto_read ?? prefs.auto_read_tts;
          if (autoRead && newest.body) {
            speakText(newest.body, { rate: thr?.tts_speed || prefs.tts_speed, voiceName: prefs.tts_voice });
          }
        }
        if (newest) lastMsgIdRef.current = newest.id;
        setMessages(list);
        if (markAsRead) {
          await api.markRead(threadId);
          setThreads((prev) => prev.map((t) => (t.id === threadId ? { ...t, unread_count: 0 } : t)));
        }
      } catch {
        // ignore transient poll error
      }
    },
    [profile?.username, prefs, threads]
  );

  useEffect(() => {
    if (!authenticated || !activeThreadId) return;
    lastMsgIdRef.current = null;
    loadMessages(activeThreadId, true);
  }, [authenticated, activeThreadId]);

  useEffect(() => {
    if (!authenticated || (route !== "/messages" && route !== "/messager")) return;
    const msgTimer = setInterval(() => {
      if (document.visibilityState !== "visible") return;
      api.getThreads().then(setThreads).catch(() => {});
      api.getGroupInvites().then(setGroupInvites).catch(() => {});
      if (activeThreadId) {
        loadMessages(activeThreadId, false);
      }
    }, 5000);
    const postTimer = setInterval(() => {
      if (document.visibilityState !== "visible") return;
      api.getFriendPosts().then(setFriendPosts).catch(() => {});
    }, 30000);
    return () => {
      clearInterval(msgTimer);
      clearInterval(postTimer);
    };
  }, [authenticated, activeThreadId, route, loadMessages]);

  useEffect(() => {
    if (!authenticated || !activeThreadId || (route !== "/messages" && route !== "/messager")) {
      setTypingUsers([]);
      return;
    }
    const fetchTyping = () => {
      if (document.visibilityState !== "visible") return;
      api.getTyping(activeThreadId).then((res) => setTypingUsers(res.typing || [])).catch(() => {});
    };
    fetchTyping();
    const typingTimer = setInterval(fetchTyping, 3000);
    return () => clearInterval(typingTimer);
  }, [authenticated, activeThreadId, route]);

  const handleUpdatePrefs = async (patch) => {
    const next = { ...prefs, ...patch };
    setPrefs(next);
    const updated = await api.updateProfile({ preferences: next });
    setProfile(updated);
  };

  const handleUpdateProfile = async (patch) => {
    const updated = await api.updateProfile(patch);
    setProfile(updated);
  };

  const handleSendMessage = async (payload) => {
    if (!activeThreadId) return;
    const res = await api.sendMessage(activeThreadId, payload);
    setMessages((prev) => {
      const next = [...prev, res.message];
      if (res.ai_reply) next.push(res.ai_reply);
      return next;
    });
    api.getThreads().then(setThreads).catch(() => {});
  };

  const handleDeleteMessage = async (messageId, scope = "me") => {
    try {
      const res = await api.deleteMessage(messageId, scope);
      if (scope === "everyone") {
        setMessages((prev) => prev.map((m) => (m.id === messageId ? res : m)));
        showToast("Message deleted for everyone");
      } else {
        setMessages((prev) => prev.filter((m) => m.id !== messageId));
        showToast("Message removed for you");
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not delete message");
    }
  };

  const handleReplyPrivately = async (username, quoteMeta = null) => {
    try {
      const res = await api.startThread(username, "", "DIRECT");
      const updated = await api.getThreads();
      setThreads(updated);
      setActiveThreadId(res.thread_id);
      setBrowsePanel(false);
      setActiveSection("all");
      setMobileShowChat(true);
      if (quoteMeta) {
        setPrivateReplyQuote({ ...quoteMeta, threadId: res.thread_id });
      }
      showToast(`Opened private inbox with @${username}`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not start private reply.");
    }
  };

  const handleConfirmDeleteThread = async () => {
    if (!deleteThreadTarget) return;
    await api.deleteThread(deleteThreadTarget.id);
    setThreads((prev) => prev.filter((t) => t.id !== deleteThreadTarget.id));
    if (activeThreadId === deleteThreadTarget.id) {
      setActiveThreadId(null);
      setMessages([]);
    }
    setDeleteThreadTarget(null);
  };

  const handleLogoutConfirmed = async () => {
    await api.logout();
    clearBootCache();
    setAuthenticated(false);
    setProfile(null);
    setThreads([]);
    setMessages([]);
    setActiveThreadId(null);
    setLogoutModalOpen(false);
    setSettingsOpen(false);
    navigate("/login");
  };

  const rawRoute = (route || "/").split("?")[0].replace(/\/+$/, "") || "/";
  const cleanRoute = rawRoute === "/index.html" ? "/" : rawRoute;

  // Public Home & Auth pages render immediately without waiting on session check
  if (cleanRoute === "/" || cleanRoute === "/home") {
    return <HomePage authenticated={authenticated} user={profile} onNavigate={navigate} />;
  }

  if (!authenticated && (cleanRoute === "/login" || cleanRoute === "/register" || cleanRoute === "/verify-email")) {
    return (
      <AuthPage
        initialTab={cleanRoute === "/register" ? "signup" : "login"}
        onNavigate={navigate}
        onAuthSuccess={async () => {
          const prof = await loadBootstrap();
          navigate(getDefaultHomeRoute(prof?.role));
        }}
      />
    );
  }

  if (!authChecked) {
    return (
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: "14px",
          height: "100vh",
          alignItems: "center",
          justifyContent: "center",
          background: "var(--bg-main)",
        }}
      >
        <img
          src="/images/ku-app-icon-192.png"
          alt="Kampala University"
          style={{
            width: "92px",
            height: "92px",
            borderRadius: "20px",
            objectFit: "cover",
            boxShadow: "0 10px 28px rgba(0, 0, 0, 0.35)",
          }}
        />
        <span style={{ fontSize: "14px", fontWeight: 600, color: "var(--text-muted)" }}>
          Loading KUCONNECT AI...
        </span>
      </div>
    );
  }

  if (cleanRoute === "/login" || cleanRoute === "/register" || cleanRoute === "/verify-email") {
    if (authenticated && cleanRoute !== "/verify-email") {
      navigate(getDefaultHomeRoute(profile?.role));
      return null;
    }
    return (
      <AuthPage
        initialTab={cleanRoute === "/register" ? "signup" : "login"}
        onNavigate={navigate}
        onAuthSuccess={async () => {
          const prof = await loadBootstrap();
          navigate(getDefaultHomeRoute(prof?.role));
        }}
      />
    );
  }

  // Protected Routes: Chatbot, Messenger, Quizzes, Profile, Role Studios, Admin
  if (!authenticated) {
    return (
      <AuthPage
        initialTab="login"
        onNavigate={navigate}
        onAuthSuccess={async () => {
          const prof = await loadBootstrap();
          navigate(cleanRoute && cleanRoute !== "/" ? cleanRoute : getDefaultHomeRoute(prof?.role));
        }}
      />
    );
  }

  const isAdmin = ["ADMIN", "SUPERADMIN"].includes(profile?.role);

  // Admin Control Center (strictly separate from regular user dashboard, read-only for chats)
  if (isAdmin) {
    return (
      <Suspense fallback={<div style={{ padding: "24px", textAlign: "center", color: "var(--text-muted)" }}>Loading workspace...</div>}>
        <AdminDashboard
          profile={profile}
          onNavigate={navigate}
          onProfileUpdated={setProfile}
          onLogoutConfirmed={handleLogoutConfirmed}
        />
      </Suspense>
    );
  }

  const dismissSystemAlert = async (alertId) => {
    setSystemAlerts((prev) => prev.filter((a) => a.id !== alertId));
    api.markNotificationRead(alertId).catch(() => {});
  };

  const handleAddFriendUser = async (username) => {
    await api.addFriend(username);
    const list = await api.getFriends().catch(() => []);
    setFriends(list);
    showToast(`Added @${username} to Friends`);
  };

  const needsOnboarding = Boolean(authenticated && profile && !profile.onboarding_completed);

  const refreshChatSessions = () => {
    api
      .getChatSessions()
      .then((data) => setChatSessions(Array.isArray(data) ? data : data?.results || []))
      .catch(() => {});
  };

  const handleDeleteChatSession = async (publicId) => {
    await api.deleteChatSession(publicId);
    setChatSessions((prev) => prev.filter((s) => s.public_id !== publicId));
    if (activeChatSessionId === publicId) {
      setActiveChatSessionId(null);
    }
  };

  const handleClearCache = () => {
    Object.keys(localStorage).forEach((k) => {
      if (k.startsWith("ku_chat_cache_")) localStorage.removeItem(k);
    });
    showToast("Chat cache cleared");
  };

  const refreshContacts = async () => {
    const list = await api.getContacts();
    setContacts(list);
  };

  const handleSaveContactUser = async (username) => {
    await api.saveContact(username);
    await refreshContacts();
    showToast(`Saved @${username} to contacts`);
  };

  const handleHideContactUser = async (username) => {
    await api.hideContact(username, true);
    await refreshContacts();
    showToast(`Hidden @${username}`);
  };

  const handleRespondGroupInvite = async (inviteId, action) => {
    const res = await api.respondGroupInvite(inviteId, action);
    setGroupInvites((prev) => prev.filter((inv) => inv.id !== inviteId));
    if (action === "accept" && res?.thread) {
      const updated = await api.getThreads();
      setThreads(updated);
      setActiveThreadId(res.thread.id);
      setActiveSection("groups");
      setBrowsePanel(false);
      setMobileShowChat(true);
      showToast(`Joined ${res.thread.title}`);
    } else {
      showToast("Group invitation declined");
    }
  };

  // Messenger Route
  if (cleanRoute === "/messages" || cleanRoute === "/messager") {
    const unreadTotal = threads.reduce((sum, t) => sum + (t.unread_count || 0), 0);
    const unreadThreadsCount = threads.filter((t) => !t.is_archived && (t.unread_count || 0) > 0).length;
    const markedCount = threads.filter((t) => !t.is_archived && t.is_marked).length;
    const favouritesCount = threads.filter((t) => !t.is_archived && (t.is_favourite || (t.message_count || 0) >= 2)).length;
    const hiddenUsernames = new Set(contacts.filter((c) => c.is_hidden).map((c) => c.username));
    const friendUsernames = new Set(friends.map((f) => f.username));

    const showCollectionView =
      activeSection === "friend_posts" ||
      activeSection === "media" ||
      ((activeSection === "starred" || activeSection === "classmates" || activeSection === "friends") &&
        (browsePanel || !activeThreadId));

    const refreshPosts = async () => {
      const latest = await api.getFriendPosts().catch(() => []);
      setFriendPosts(latest);
    };

    return (
      <div className="msg-shell">
        {siteMarquee.active && siteMarquee.text && (
          <div className="ku-marquee-bar" role="status" aria-live="polite">
            <span className="ku-marquee-track">{siteMarquee.text}</span>
          </div>
        )}

        {systemAlerts.length > 0 && (
          <div className="ku-system-alert-banner">
            <div style={{ display: "flex", alignItems: "center", gap: "8px", minWidth: 0 }}>
              <AlertTriangle size={15} />
              <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                <strong>[{systemAlerts[0].category.replace("_", " ")}]</strong> {systemAlerts[0].title}: {systemAlerts[0].message}
              </span>
            </div>
            <button type="button" onClick={() => dismissSystemAlert(systemAlerts[0].id)} className="msg-icon-btn" style={{ color: "#fff", width: "24px", height: "24px" }}>
              <X size={14} />
            </button>
          </div>
        )}
        <MessengerTopNav
          activeSection={activeSection}
          onSelectSection={(sec) => {
            setActiveSection(sec);
            setMobileShowChat(false);
            setBrowsePanel(["friend_posts", "media", "starred", "classmates", "friends"].includes(sec));
          }}
          unreadTotal={unreadTotal}
          unreadThreadsCount={unreadThreadsCount}
          pendingInvitesCount={groupInvites.length}
          markedCount={markedCount}
          friendsCount={friends.length}
          favouritesCount={favouritesCount}
          friendPostsCount={friendPosts.length}
          onOpenAskAi={() => setAskAiOpen(true)}
          onOpenSettings={(tab = "profile") => {
            setSettingsTab(tab);
            setSettingsOpen(true);
          }}
          onClearCache={handleClearCache}
          onOpenChangePassword={() => setChangePasswordOpen(true)}
          onOpenChangeUsername={() => setChangeUsernameOpen(true)}
          onOpenContactsModal={(mode) => setContactsModalMode(mode)}
          onSaveActiveContact={() => {
            if (
              activeThread &&
              activeThread.thread_type !== "GROUP" &&
              activeThread.thread_type !== "CAMPUS_CHANNEL" &&
              activeThread.recipient?.username
            ) {
              handleSaveContactUser(activeThread.recipient.username);
            } else {
              setContactsModalMode("add");
            }
          }}
          onNavigate={navigate}
          onRequestLogout={() => setLogoutModalOpen(true)}
        />

        {activeSection !== "friend_posts" && (
          <FriendPostBar
            posts={friendPosts}
            currentUser={profile}
            onOpenFullFeed={() => {
              setActiveSection("friend_posts");
              setMobileShowChat(false);
              setBrowsePanel(true);
            }}
            onPostsUpdated={refreshPosts}
            onToast={showToast}
          />
        )}

        <div className="msg-body">
          <ThreadListPane
            threads={threads}
            groupInvites={groupInvites}
            hiddenUsernames={hiddenUsernames}
            friendUsernames={friendUsernames}
            activeThreadId={activeThreadId}
            activeSection={activeSection}
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
            onSelectThread={(t) => {
              setActiveThreadId(t.id);
              setBrowsePanel(false);
              setMobileShowChat(true);
              if (activeSection === "media") {
                setActiveSection("all");
              }
            }}
            onRespondGroupInvite={handleRespondGroupInvite}
            onOpenNewChat={() => setNewChatOpen(true)}
            onOpenNewGroup={() => setNewGroupOpen(true)}
            onMuteThread={async (t) => {
              await api.updateThreadPrefs(t.id, { is_muted: !t.is_muted });
              setThreads((prev) => prev.map((x) => (x.id === t.id ? { ...x, is_muted: !t.is_muted } : x)));
            }}
            onPinThread={async (t) => {
              await api.updateThreadPrefs(t.id, { is_pinned: !t.is_pinned });
              api.getThreads().then(setThreads);
            }}
            onMarkThread={async (t) => {
              await api.updateThreadPrefs(t.id, { is_marked: !t.is_marked });
              setThreads((prev) => prev.map((x) => (x.id === t.id ? { ...x, is_marked: !t.is_marked } : x)));
            }}
            onFavouriteThread={async (t) => {
              await api.updateThreadPrefs(t.id, { is_favourite: !t.is_favourite });
              setThreads((prev) => prev.map((x) => (x.id === t.id ? { ...x, is_favourite: !t.is_favourite } : x)));
            }}
            onArchiveThread={async (t) => {
              await api.updateThreadPrefs(t.id, { is_archived: !t.is_archived });
              setThreads((prev) => prev.map((x) => (x.id === t.id ? { ...x, is_archived: !t.is_archived } : x)));
            }}
            onSaveContact={handleSaveContactUser}
            onHideContact={handleHideContactUser}
            onDeleteThread={(t) => setDeleteThreadTarget(t)}
            mobileHidden={mobileShowChat}
          />

          {activeSection === "friend_posts" ? (
            <FriendPostBar
              posts={friendPosts}
              currentUser={profile}
              fullView
              onPostsUpdated={refreshPosts}
              onToast={showToast}
            />
          ) : showCollectionView ? (
            <SectionPanel
              section={activeSection}
              currentUser={profile}
              onJumpToThread={(tid) => {
                setActiveThreadId(tid);
                setBrowsePanel(false);
                setActiveSection("all");
                setMobileShowChat(true);
              }}
              onStartDirectChat={(username) => {
                api.startThread(username, "Hi!").then((res) => {
                  api.getThreads().then(setThreads);
                  setActiveThreadId(res.thread_id);
                  setBrowsePanel(false);
                  setActiveSection("all");
                  setMobileShowChat(true);
                  setNewChatOpen(false);
                });
              }}
              onSaveContact={handleSaveContactUser}
              onAddFriend={handleAddFriendUser}
            />
          ) : (
            <ChatWorkspace
              thread={activeThread}
              messages={messages}
              currentUser={profile}
              prefs={prefs}
              typingUsers={typingUsers}
              onSendMessage={handleSendMessage}
              onTyping={(isTyping) => activeThreadId && api.setTyping(activeThreadId, isTyping).catch(() => {})}
              onToggleStar={async (mid) => {
                const res = await api.toggleStar(mid);
                setMessages((prev) => prev.map((m) => (m.id === mid ? { ...m, is_starred: res.is_starred } : m)));
              }}
              onToggleReaction={async (mid, emoji) => {
                try {
                  const res = await api.toggleReaction(mid, emoji);
                  setMessages((prev) => prev.map((m) => (m.id === mid ? { ...m, reactions: res.reactions } : m)));
                } catch (err) {
                  showToast(err instanceof Error ? err.message : "Could not react to message");
                }
              }}
              onTogglePinMessage={async (mid) => {
                try {
                  const res = await api.togglePinMessage(mid);
                  setMessages((prev) =>
                    prev.map((m) =>
                      m.id === mid ? { ...m, is_pinned: res.is_pinned } : res.is_pinned ? { ...m, is_pinned: false } : m
                    )
                  );
                  api.getThreads().then(setThreads).catch(() => {});
                  showToast(res.is_pinned ? "Message pinned" : "Message unpinned");
                } catch (err) {
                  showToast(err instanceof Error ? err.message : "Could not pin message");
                }
              }}
              onContactUnmask={async (peerUsername, action) => {
                try {
                  const res = await api.contactUnmaskAction(peerUsername, action);
                  const updated = await api.getThreads();
                  setThreads(updated);
                  showToast(res?.detail || "Contact privacy updated");
                } catch (err) {
                  showToast(err instanceof Error ? err.message : "Could not update contact privacy");
                }
              }}
              onVotePoll={async (mid, idx) => {
                const updated = await api.votePoll(mid, idx);
                setMessages((prev) => prev.map((m) => (m.id === mid ? updated : m)));
              }}
              onDeleteMessage={handleDeleteMessage}
              onReplyPrivately={handleReplyPrivately}
              initialPrivateQuote={privateReplyQuote?.threadId === activeThreadId ? privateReplyQuote : null}
              onClearPrivateQuote={() => setPrivateReplyQuote(null)}
              onDeleteThread={(t) => setDeleteThreadTarget(t)}
              onUpdateThreadPrefs={async (patch) => {
                if (!activeThreadId) return;
                await api.updateThreadPrefs(activeThreadId, patch);
                setThreads((prev) => prev.map((t) => (t.id === activeThreadId ? { ...t, ...patch } : t)));
              }}
              onOpenThreadSettings={() => setThreadSettingsOpen(true)}
              onOpenGlobalSearch={() => setGlobalSearchOpen(true)}
              onOpenSettings={(tab = "profile") => {
                setSettingsTab(tab);
                setSettingsOpen(true);
              }}
              onRequestLogout={() => setLogoutModalOpen(true)}
              onBlockUser={async (username) => {
                await api.blockUser(username);
                api.getThreads().then(setThreads);
                showToast(`Blocked @${username}`);
              }}
              onBackToList={() => setMobileShowChat(false)}
              mobileHidden={!mobileShowChat}
            />
          )}
        </div>

        <AskAiPopup
          open={askAiOpen}
          prefs={prefs}
          profile={profile}
          onClose={() => setAskAiOpen(false)}
          onOpenFullChatbot={() => {
            setAskAiOpen(false);
            navigate("/chatbot");
          }}
        />

        <ChangePasswordModal
          open={changePasswordOpen}
          onClose={() => setChangePasswordOpen(false)}
          onToast={showToast}
        />

        <ChangeUsernameModal
          open={changeUsernameOpen}
          currentUsername={profile?.username}
          onClose={() => setChangeUsernameOpen(false)}
          onUpdated={setProfile}
          onToast={showToast}
        />

        <ContactsModal
          open={Boolean(contactsModalMode)}
          initialMode={contactsModalMode || "add"}
          contacts={contacts}
          currentUser={profile}
          onClose={() => setContactsModalMode(null)}
          onContactsChanged={refreshContacts}
          onStartDirectChat={(username) => {
            api.startThread(username, "Hi!").then((res) => {
              api.getThreads().then(setThreads);
              setActiveThreadId(res.thread_id);
              setBrowsePanel(false);
              setActiveSection("all");
              setMobileShowChat(true);
            });
          }}
          onThreadsRefresh={() => api.getThreads().then(setThreads)}
          onToast={showToast}
        />

        <SettingsModal
          open={settingsOpen}
          initialTab={settingsTab}
          profile={profile}
          prefs={prefs}
          onClose={() => setSettingsOpen(false)}
          onUpdatePrefs={handleUpdatePrefs}
          onUpdateProfile={handleUpdateProfile}
          onProfileRefreshed={setProfile}
          onLogoutConfirmed={handleLogoutConfirmed}
          onAccountDeleted={() => {
            clearBootCache();
            setAuthenticated(false);
            setProfile(null);
            setSettingsOpen(false);
            navigate("/register");
          }}
        />

        <NewChatModal
          open={newChatOpen}
          currentUser={profile}
          onClose={() => setNewChatOpen(false)}
          onStartChat={async (username, msg) => {
            const res = await api.startThread(username, msg, activeSection === "classmates" ? "CLASSMATES" : "DIRECT");
            const updatedThreads = await api.getThreads();
            setThreads(updatedThreads);
            setActiveThreadId(res.thread_id);
            setBrowsePanel(false);
            setActiveSection("all");
            setMobileShowChat(true);
          }}
        />

        <NewGroupModal
          open={newGroupOpen}
          currentUser={profile}
          onClose={() => setNewGroupOpen(false)}
          onCreateGroup={async (payload) => {
            const created = await api.createGroup(payload);
            setThreads((prev) => [created, ...prev]);
            setActiveThreadId(created.id);
            setBrowsePanel(false);
            setActiveSection("groups");
            setMobileShowChat(true);
            showToast(payload.participants?.length ? "Group created & requests sent" : "Study group created");
          }}
        />

        <ThreadSettingsModal
          open={threadSettingsOpen}
          thread={activeThread}
          currentUser={profile}
          onClose={() => setThreadSettingsOpen(false)}
          onSaved={(updated) => setThreads((prev) => prev.map((t) => (t.id === updated.id ? updated : t)))}
        />

        <GlobalSearchModal
          open={globalSearchOpen}
          onClose={() => setGlobalSearchOpen(false)}
          onJumpToThread={(tid) => {
            setActiveThreadId(tid);
            setBrowsePanel(false);
            setActiveSection("all");
            setMobileShowChat(true);
          }}
        />

        {deleteThreadTarget && (
          <div className="ku-modal-backdrop">
            <div className="ku-modal-box" style={{ maxWidth: "380px" }}>
              <h4 style={{ margin: "0 0 8px" }}>Delete Conversation</h4>
              <p style={{ margin: "0 0 16px", fontSize: "13px", color: "var(--text-muted)" }}>
                Are you sure you want to delete this conversation? This will clear it from your chat list.
              </p>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
                <button type="button" onClick={() => setDeleteThreadTarget(null)} className="ku-nav-pill">Cancel</button>
                <button type="button" onClick={handleConfirmDeleteThread} className="ku-btn-primary" style={{ background: "#dc2626" }}>Delete Chat</button>
              </div>
            </div>
          </div>
        )}

        <UserFeedbackModal
        open={feedbackModalOpen}
        onClose={() => setFeedbackModalOpen(false)}
        onSubmitted={() => showToast("Feedback forwarded to the Developer")}
      />

      <NotificationsModal
        open={notificationsOpen}
        onClose={() => setNotificationsOpen(false)}
      />

      {logoutModalOpen && (
          <div className="ku-modal-backdrop">
            <div className="ku-modal-box" style={{ maxWidth: "380px" }}>
              <h4 style={{ margin: "0 0 8px" }}>Log Out</h4>
              <p style={{ margin: "0 0 16px", fontSize: "13px", color: "var(--text-muted)" }}>
                Do you wish to log out of KUCONNECT?
              </p>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
                <button type="button" onClick={() => setLogoutModalOpen(false)} className="ku-nav-pill">Cancel</button>
                <button type="button" onClick={handleLogoutConfirmed} className="ku-logout-btn-clean">Log Out</button>
              </div>
            </div>
          </div>
        )}

        {toastMessage && <div className="msg-toast">{toastMessage}</div>}

        <OnboardingModal
          open={needsOnboarding}
          profile={profile}
          onCompleted={(updated) => setProfile(updated)}
          onStartChat={(username) => {
            api.startThread(username, "Hi!").then((res) => {
              api.getThreads().then(setThreads);
              setActiveThreadId(res.thread_id);
              setBrowsePanel(false);
              setActiveSection("all");
              setMobileShowChat(true);
            });
          }}
        />
      </div>
    );
  }

  // Unified Closed-by-Default SideNav Drawer Dashboard (Chatbot, Quizzes, Profile, Admin)
  return (
    <div className="ku-dash-shell">
      {dashNavOpen && (
        <div
          className="ku-sidenav-backdrop"
          onClick={() => setDashNavOpen(false)}
          aria-hidden="true"
        />
      )}

      <AppSideNav
        onNavigate={(path) => {
          setDashNavOpen(false);
          navigate(path);
        }}
        profile={profile}
        navState={dashNavOpen ? "expanded" : "closed"}
        onClose={() => setDashNavOpen(false)}
        onOpenSettings={(tab = "theme") => {
          setDashNavOpen(false);
          setSettingsTab(tab);
          setSettingsOpen(true);
        }}
        onRequestLogout={() => {
          setDashNavOpen(false);
          setLogoutModalOpen(true);
        }}
        chatSessions={chatSessions}
        activeChatSessionId={activeChatSessionId}
        onSelectChatSession={(publicId) => {
          setDashNavOpen(false);
          setActiveChatSessionId(publicId);
          navigate("/chatbot");
        }}
        onNewChatSession={() => {
          setDashNavOpen(false);
          setActiveChatSessionId(null);
          navigate("/chatbot");
        }}
        onDeleteChatSession={handleDeleteChatSession}
      />

      <div className="ku-dash-main">
        {/* Clean Top Header: SideNav Menu Icon on left + 3 vertical dots menu on right */}
        <header className="ku-dash-topbar">
          <div>
            <button
              type="button"
              onClick={() => setDashNavOpen((v) => !v)}
              title="Open SideNav Menu"
              aria-label="Open SideNav Menu"
              className="msg-icon-btn"
            >
              <Menu size={20} />
            </button>
          </div>

          <div ref={topMenuRef} style={{ position: "relative" }}>
            <button
              type="button"
              onClick={() => setTopMenuOpen((v) => !v)}
              title="Navigation Menu"
              aria-label="Navigation Menu"
              className="msg-icon-btn"
            >
              <MoreVertical size={18} />
            </button>

            {topMenuOpen && (
              <div className="msg-popover" style={{ right: 0, top: "38px", width: "210px" }}>
                <button type="button" onClick={() => { setTopMenuOpen(false); navigate("/"); }} className="msg-popover-item">
                  <Home size={15} /> Home
                </button>
                {["STAFF", "LECTURER", "TEACHER"].includes(profile?.role) && (
                  <button type="button" onClick={() => { setTopMenuOpen(false); navigate("/studio"); }} className="msg-popover-item">
                    <GraduationCap size={15} /> Teaching Studio
                  </button>
                )}
                {profile?.role === "KNOWLEDGE_ADMIN" && (
                  <button type="button" onClick={() => { setTopMenuOpen(false); navigate("/knowledge"); }} className="msg-popover-item">
                    <BookOpen size={15} /> Knowledge Studio
                  </button>
                )}
                {profile?.role === "DEVELOPER" && (
                  <button type="button" onClick={() => { setTopMenuOpen(false); navigate("/developer"); }} className="msg-popover-item">
                    <Activity size={15} /> Developer Console
                  </button>
                )}
                {profile?.role === "MODERATOR" && (
                  <button type="button" onClick={() => { setTopMenuOpen(false); navigate("/moderation"); }} className="msg-popover-item">
                    <ShieldAlert size={15} /> Moderation Desk
                  </button>
                )}
                <button type="button" onClick={() => { setTopMenuOpen(false); navigate("/chatbot"); }} className="msg-popover-item">
                  <Bot size={15} /> AI Chatbot
                </button>
                <button type="button" onClick={() => { setTopMenuOpen(false); navigate("/messages"); }} className="msg-popover-item">
                  <MessageSquare size={15} /> Messenger
                </button>
                <button type="button" onClick={() => { setTopMenuOpen(false); navigate("/quizzes"); }} className="msg-popover-item">
                  <Trophy size={15} /> CS Quizzes
                </button>
                <button type="button" onClick={() => { setTopMenuOpen(false); setNotificationsOpen(true); }} className="msg-popover-item">
                  <Bell size={15} /> Notifications
                </button>
                <button type="button" onClick={() => { setTopMenuOpen(false); setFeedbackModalOpen(true); }} className="msg-popover-item">
                  <MessageSquarePlus size={15} /> Review &amp; Feedback
                </button>
                <button type="button" onClick={() => { setTopMenuOpen(false); navigate("/profile"); }} className="msg-popover-item">
                  <User size={15} /> Profile &amp; Settings
                </button>
                <button type="button" onClick={() => { setTopMenuOpen(false); setLogoutModalOpen(true); }} className="msg-popover-item danger">
                  <LogOut size={15} /> Log Out
                </button>
              </div>
            )}
          </div>
        </header>

        {siteMarquee.active && siteMarquee.text && (
          <div className="ku-marquee-bar" role="status" aria-live="polite">
            <span className="ku-marquee-track">{siteMarquee.text}</span>
          </div>
        )}

        {systemAlerts.length > 0 && (
          <div className="ku-system-alert-banner">
            <div style={{ display: "flex", alignItems: "center", gap: "8px", minWidth: 0 }}>
              <AlertTriangle size={15} />
              <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                <strong>[{systemAlerts[0].category.replace("_", " ")}]</strong> {systemAlerts[0].title}: {systemAlerts[0].message}
              </span>
            </div>
            <button type="button" onClick={() => dismissSystemAlert(systemAlerts[0].id)} className="msg-icon-btn" style={{ color: "#fff", width: "24px", height: "24px" }}>
              <X size={14} />
            </button>
          </div>
        )}

        <Suspense fallback={<div style={{ padding: "24px", textAlign: "center", color: "var(--text-muted)" }}>Loading workspace...</div>}>
          {cleanRoute === "/developer" && profile?.role === "DEVELOPER" ? (
            <DeveloperWorkspace profile={profile} onNavigate={navigate} onLogoutConfirmed={handleLogoutConfirmed} />
          ) : cleanRoute === "/studio" && ["STAFF", "LECTURER", "TEACHER"].includes(profile?.role) ? (
            <StaffWorkspace profile={profile} onNavigate={navigate} />
          ) : cleanRoute === "/knowledge" && profile?.role === "KNOWLEDGE_ADMIN" ? (
            <KnowledgeAdminWorkspace profile={profile} onNavigate={navigate} />
          ) : cleanRoute === "/moderation" && profile?.role === "MODERATOR" ? (
            <ModeratorWorkspace profile={profile} onNavigate={navigate} />
          ) : cleanRoute === "/quizzes" ? (
            <QuizzesPage
              profile={profile}
              initialQuiz={pendingQuiz}
              onClearInitialQuiz={() => setPendingQuiz(null)}
              onToast={showToast}
            />
          ) : cleanRoute === "/profile" ? (
            <ProfilePage
              profile={profile}
              prefs={prefs}
              onProfileUpdated={setProfile}
              onUpdatePrefs={handleUpdatePrefs}
              onLogoutConfirmed={handleLogoutConfirmed}
              onAccountDeleted={() => {
                clearBootCache();
                setAuthenticated(false);
                setProfile(null);
                navigate("/register");
              }}
            />
          ) : (
            <ChatbotPage
              activeSessionId={activeChatSessionId}
              prefs={prefs}
              profile={profile}
              onToast={showToast}
              onOpenGeneratedQuiz={(quiz) => {
                setPendingQuiz(quiz);
                navigate("/quizzes");
              }}
              onSessionCreated={(publicId) => {
                setActiveChatSessionId(publicId);
                refreshChatSessions();
              }}
            />
          )}
        </Suspense>
      </div>

      <SettingsModal
        open={settingsOpen}
        initialTab={settingsTab}
        profile={profile}
        prefs={prefs}
        onClose={() => setSettingsOpen(false)}
        onUpdatePrefs={handleUpdatePrefs}
        onUpdateProfile={handleUpdateProfile}
        onProfileRefreshed={setProfile}
        onLogoutConfirmed={handleLogoutConfirmed}
        onAccountDeleted={() => {
          clearBootCache();
          setAuthenticated(false);
          setProfile(null);
          setSettingsOpen(false);
          navigate("/register");
        }}
      />

      <UserFeedbackModal
        open={feedbackModalOpen}
        onClose={() => setFeedbackModalOpen(false)}
        onSubmitted={() => showToast("Feedback forwarded to the Developer")}
      />

      <NotificationsModal
        open={notificationsOpen}
        onClose={() => setNotificationsOpen(false)}
      />

      {logoutModalOpen && (
        <div className="ku-modal-backdrop">
          <div className="ku-modal-box" style={{ maxWidth: "380px" }}>
            <h4 style={{ margin: "0 0 8px" }}>Log Out</h4>
            <p style={{ margin: "0 0 16px", fontSize: "13px", color: "var(--text-muted)" }}>
              Do you wish to log out of KUCONNECT?
            </p>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
              <button type="button" onClick={() => setLogoutModalOpen(false)} className="ku-nav-pill">Cancel</button>
              <button type="button" onClick={handleLogoutConfirmed} className="ku-logout-btn-clean">Log Out</button>
            </div>
          </div>
        </div>
      )}

      <OnboardingModal
        open={needsOnboarding}
        profile={profile}
        onCompleted={(updated) => setProfile(updated)}
        onStartChat={(username) => {
          api.startThread(username, "Hi!").then((res) => {
            api.getThreads().then(setThreads);
            setActiveThreadId(res.thread_id);
            setBrowsePanel(false);
            setActiveSection("all");
            setMobileShowChat(true);
            navigate("/messages");
          });
        }}
      />
    </div>
  );
}

export default App;
