import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bell,
  BookOpen,
  Bot,
  Building2,
  Camera,
  DatabaseBackup,
  Eye,
  Home,
  Image as ImageIcon,
  KeyRound,
  LogOut,
  Menu,
  MessageSquare,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  Send,
  Shield,
  Sparkles,
  Trash2,
  User,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { api } from "../api";

const ALL_ROLES = [
  "STUDENT",
  "TEACHER",
  "LECTURER",
  "OTHER",
  "STAFF",
  "MODERATOR",
  "KNOWLEDGE_ADMIN",
  "DEVELOPER",
  "ADMIN",
  "SUPERADMIN",
  "GUEST",
];

const CAMPUSES = ["Kampala University", "Ggaba", "Luwero", "Jinja", "Masaka", "Mutundwe"];

export function AdminDashboard({ profile, onNavigate, onProfileUpdated, onLogoutConfirmed }) {
  const [tab, setTab] = useState("overview");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [logoutOpen, setLogoutOpen] = useState(false);
  const [toast, setToast] = useState("");

  // Overview
  const [overview, setOverview] = useState(null);

  // Users & Create User
  const [users, setUsers] = useState([]);
  const [userQuery, setUserQuery] = useState("");
  const [newUsername, setNewUsername] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newFirst, setNewFirst] = useState("");
  const [newLast, setNewLast] = useState("");
  const [newRole, setNewRole] = useState("STUDENT");
  const [newInstType, setNewInstType] = useState("UNIVERSITY");
  const [creatingUser, setCreatingUser] = useState(false);

  // User Details, Suspend & Delete Modals
  const [selectedUserDetail, setSelectedUserDetail] = useState(null);
  const [suspendTarget, setSuspendTarget] = useState(null);
  const [suspendReason, setSuspendReason] = useState("");
  const [suspendResumePeriod, setSuspendResumePeriod] = useState("");
  const [suspendingUser, setSuspendingUser] = useState(false);
  const [deleteUserTarget, setDeleteUserTarget] = useState(null);
  const [deletingUser, setDeletingUser] = useState(false);

  // Admin Profile Settings (No Email Edit)
  const [adminFirst, setAdminFirst] = useState(profile?.first_name || "");
  const [adminLast, setAdminLast] = useState(profile?.last_name || "");
  const [adminBio, setAdminBio] = useState(profile?.bio || "");
  const [adminUsernameInput, setAdminUsernameInput] = useState(profile?.username || "");
  const [adminCurPwd, setAdminCurPwd] = useState("");
  const [adminNewPwd, setAdminNewPwd] = useState("");
  const [adminConfirmPwd, setAdminConfirmPwd] = useState("");
  const [savingAdminProfile, setSavingAdminProfile] = useState(false);
  const [uploadingAdminAvatar, setUploadingAdminAvatar] = useState(false);

  // Site Appearance (6-Image Home Slideshow) & Retention Policy
  const [siteAppearance, setSiteAppearance] = useState({
    hero_slideshow_enabled: false,
    hero_slide_interval_ms: 5000,
    message_retention_days: 365,
    slides: [],
  });
  const [slideTitle, setSlideTitle] = useState("");
  const [slideCaption, setSlideCaption] = useState("");
  const [slideUrl, setSlideUrl] = useState("");
  const [slideFile, setSlideFile] = useState(null);
  const [retentionDays, setRetentionDays] = useState(365);

  // Moderator Escalations
  const [escalations, setEscalations] = useState({
    ai_flags: [],
    proctoring: [],
    message_reports: [],
  });

  // Departments, Courses, Units & Quizzes
  const [departments, setDepartments] = useState([]);
  const [deptName, setDeptName] = useState("");
  const [deptUni, setDeptUni] = useState("Kampala University");
  const [deptFaculty, setDeptFaculty] = useState("");
  const [deptDesc, setDeptDesc] = useState("");

  const [courses, setCourses] = useState([]);
  const [units, setUnits] = useState([]);
  const [courseDeptId, setCourseDeptId] = useState("");
  const [courseCode, setCourseCode] = useState("");
  const [courseName, setCourseName] = useState("");
  const [unitCourseId, setUnitCourseId] = useState("");
  const [unitCode, setUnitCode] = useState("");
  const [unitName, setUnitName] = useState("");
  const [unitYear, setUnitYear] = useState("1");
  const [unitSem, setUnitSem] = useState("1");
  const [generatingDaily, setGeneratingDaily] = useState(false);

  const [quizActivity, setQuizActivity] = useState(null);
  const [activityCampus, setActivityCampus] = useState("all");

  const [quizzes, setQuizzes] = useState([]);
  const [quizTitle, setQuizTitle] = useState("");
  const [quizCode, setQuizCode] = useState("");
  const [quizDept, setQuizDept] = useState("Computer Science and Information Technology");
  const [quizCampus, setQuizCampus] = useState("Ggaba");
  const [quizDiff, setQuizDiff] = useState("INTERMEDIATE");
  const [quizDesc, setQuizDesc] = useState("");
  const [quizTime, setQuizTime] = useState(15);
  const [questions, setQuestions] = useState([
    { question_text: "", options: ["", "", "", ""], correct_index: 0, explanation: "" },
  ]);

  // Notifications & Alerts
  const [notifCategory, setNotifCategory] = useState("SYSTEM_UPGRADE");
  const [notifTarget, setNotifTarget] = useState("all");
  const [notifDept, setNotifDept] = useState("");
  const [notifUsername, setNotifUsername] = useState("");
  const [notifTitle, setNotifTitle] = useState("");
  const [notifMessage, setNotifMessage] = useState("");
  const [sentAlerts, setSentAlerts] = useState([]);

  // Groups
  const [groups, setGroups] = useState([]);

  // Read-only AI Sessions & Messenger Threads
  const [aiSessions, setAiSessions] = useState([]);
  const [aiQuery, setAiQuery] = useState("");
  const [aiPreview, setAiPreview] = useState(null);

  const [msgThreads, setMsgThreads] = useState([]);
  const [msgQuery, setMsgQuery] = useState("");
  const [msgPreview, setMsgPreview] = useState(null);

  // Recycle Bin
  const [recycleItems, setRecycleItems] = useState([]);
  const [recyclePreview, setRecyclePreview] = useState(null);

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3200);
  };

  const loadTabData = async (currentTab = tab) => {
    try {
      if (currentTab === "overview" || currentTab === "activities") {
        setOverview(await api.adminGetOverview());
      } else if (currentTab === "users") {
        const res = await api.getAdminUsers(userQuery);
        setUsers(Array.isArray(res) ? res : res?.results || []);
      } else if (currentTab === "academic") {
        const [dList, cList, uList, qList] = await Promise.all([
          api.adminGetDepartments(),
          api.adminGetCourses(),
          api.adminGetCourseUnits(),
          api.adminGetQuizzes(),
        ]);
        const dArr = dList || [];
        const cArr = cList || [];
        setDepartments(dArr);
        setCourses(cArr);
        setUnits(uList || []);
        setQuizzes(qList || []);
        if (!courseDeptId && dArr.length > 0) setCourseDeptId(String(dArr[0].id));
        if (!unitCourseId && cArr.length > 0) setUnitCourseId(String(cArr[0].id));
      } else if (currentTab === "quiz_activity") {
        setQuizActivity(await api.adminGetQuizActivity(activityCampus));
      } else if (currentTab === "notifications") {
        setSentAlerts((await api.adminGetSentAlerts()) || []);
      } else if (currentTab === "groups") {
        setGroups((await api.adminGetThreads("GROUP", "")) || []);
      } else if (currentTab === "ai_readonly") {
        const res = await api.adminGetAiSessions(aiQuery);
        setAiSessions(Array.isArray(res) ? res : res?.results || []);
      } else if (currentTab === "msg_readonly") {
        setMsgThreads((await api.adminGetThreads("all", msgQuery)) || []);
      } else if (currentTab === "recycle") {
        setRecycleItems((await api.adminGetRecycleBin()) || []);
      } else if (currentTab === "site_config") {
        const sa = await api.getSiteAppearance();
        if (sa) {
          setSiteAppearance(sa);
          setRetentionDays(sa.message_retention_days || 365);
        }
      } else if (currentTab === "escalations") {
        const esc = await api.adminGetEscalations();
        setEscalations(esc || { ai_flags: [], proctoring: [], message_reports: [] });
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not load admin data.");
    }
  };

  useEffect(() => {
    loadTabData(tab);
  }, [tab]);

  useEffect(() => {
    setAdminFirst(profile?.first_name || "");
    setAdminLast(profile?.last_name || "");
    setAdminBio(profile?.bio || "");
    setAdminUsernameInput(profile?.username || "");
  }, [profile]);

  const handleCreateDept = async (e) => {
    e.preventDefault();
    if (!deptName.trim()) return;
    await api.adminCreateDepartment({
      name: deptName.trim(),
      university: deptUni.trim() || "Kampala University",
      faculty: deptFaculty.trim(),
      description: deptDesc.trim(),
    });
    setDeptName("");
    setDeptFaculty("");
    setDeptDesc("");
    showToast("Department created");
    loadTabData("academic");
  };

  const handleCreateQuiz = async (e) => {
    e.preventDefault();
    const cleanedQuestions = questions
      .filter((q) => q.question_text.trim() && q.options.filter((o) => o.trim()).length >= 2)
      .map((q) => ({
        question_text: q.question_text.trim(),
        options: q.options.map((o) => o.trim()).filter(Boolean),
        correct_index: q.correct_index,
        explanation: q.explanation.trim(),
      }));
    if (!quizTitle.trim() || !quizCode.trim() || cleanedQuestions.length === 0) {
      showToast("Provide title, course code, and at least 1 valid question.");
      return;
    }
    await api.adminCreateQuiz({
      title: quizTitle.trim(),
      course_code: quizCode.trim().toUpperCase(),
      department: quizDept,
      campus: quizCampus,
      difficulty: quizDiff,
      description: quizDesc.trim(),
      time_limit_minutes: Number(quizTime) || 15,
      questions: cleanedQuestions,
    });
    setQuizTitle("");
    setQuizCode("");
    setQuizDesc("");
    setQuestions([{ question_text: "", options: ["", "", "", ""], correct_index: 0, explanation: "" }]);
    showToast("Quiz created");
    loadTabData("academic");
  };

  const handleSendAlert = async (e) => {
    e.preventDefault();
    if (!notifTitle.trim() || !notifMessage.trim()) return;
    const res = await api.adminSendNotification({
      title: notifTitle.trim(),
      message: notifMessage.trim(),
      category: notifCategory,
      target: notifTarget,
      department: notifDept.trim(),
      username: notifUsername.trim(),
    });
    setNotifTitle("");
    setNotifMessage("");
    showToast(`Alert sent to ${res?.sent_count ?? 0} user(s)`);
    loadTabData("notifications");
  };

  const applyPreset = (type) => {
    if (type === "upgrade") {
      setNotifCategory("SYSTEM_UPGRADE");
      setNotifTarget("all");
      setNotifTitle("Scheduled System Upgrade Notice");
      setNotifMessage(
        "KUCONNECT AI & Messenger will undergo a system upgrade to improve speed and reliability. Please save ongoing work."
      );
    } else {
      setNotifCategory("SYSTEM_BACKUP");
      setNotifTarget("all");
      setNotifTitle("System Backup Window Alert");
      setNotifMessage(
        "Scheduled KUCONNECT database and chat backup is running. Temporary slowness may occur briefly — no user data will be lost."
      );
    }
  };

  const navItems = [
    { id: "overview", label: "Overview", icon: <Shield size={16} /> },
    { id: "activities", label: "Recent Activities", icon: <Activity size={16} /> },
    { id: "users", label: "Manage Users", icon: <Users size={16} /> },
    { id: "academic", label: "Departments & Quizzes", icon: <BookOpen size={16} /> },
    { id: "quiz_activity", label: "Quiz Activity Monitor", icon: <Sparkles size={16} /> },
    { id: "notifications", label: "Notifications & Alerts", icon: <Bell size={16} /> },
    { id: "groups", label: "Manage Groups", icon: <Users size={16} /> },
    { id: "ai_readonly", label: "KUCONNECT AI (Read-Only)", icon: <Bot size={16} /> },
    { id: "msg_readonly", label: "Messenger (Read-Only)", icon: <MessageSquare size={16} /> },
    { id: "recycle", label: "Recycle Bin", icon: <Trash2 size={16} /> },
    { id: "site_config", label: "Home Slides & Retention", icon: <ImageIcon size={16} /> },
    { id: "escalations", label: "Moderator Escalations", icon: <AlertTriangle size={16} /> },
    { id: "admin_profile", label: "Admin Profile & Settings", icon: <User size={16} /> },
  ];

  return (
    <div className="admin-shell">
      {sidebarOpen && (
        <div className="ku-sidenav-backdrop" onClick={() => setSidebarOpen(false)} aria-hidden="true" />
      )}

      <aside className={`admin-sidebar ${sidebarOpen ? "open" : ""}`}>
        <div>
          <div className="admin-brand">
            <Shield size={20} color="#4b6bfb" />
            <div>
              <div style={{ fontWeight: 800, fontSize: "14px" }}>KUCONNECT Admin</div>
              <div style={{ fontSize: "11px", color: "var(--text-muted)" }}>Control Center ({profile?.role})</div>
            </div>
          </div>

          <nav className="admin-nav">
            {navItems.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setTab(item.id);
                  setSidebarOpen(false);
                }}
                className={`admin-nav-btn ${tab === item.id ? "active" : ""}`}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            ))}
          </nav>
        </div>

        <div style={{ paddingTop: "12px" }}>
          <div style={{ fontSize: "12px", fontWeight: 700, marginBottom: "2px" }}>{profile?.display_name}</div>
          <div style={{ fontSize: "11px", color: "var(--text-muted)", marginBottom: "10px" }}>@{profile?.username}</div>
          <button
            type="button"
            onClick={() => setLogoutOpen(true)}
            className="ku-logout-btn-clean"
            style={{ width: "100%", justifyContent: "flex-start" }}
          >
            <LogOut size={16} />
            <span>Log Out</span>
          </button>
        </div>
      </aside>

      <div className="admin-main">
        <header className="admin-topbar">
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <button type="button" onClick={() => setSidebarOpen((v) => !v)} className="msg-icon-btn admin-menu-btn">
              <Menu size={20} />
            </button>
            <h1 style={{ margin: 0, fontSize: "17px", fontWeight: 800 }}>
              {navItems.find((n) => n.id === tab)?.label}
            </h1>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <button
              type="button"
              onClick={() => (onNavigate ? onNavigate("/") : window.location.assign("/"))}
              className="ku-nav-pill"
              style={{ border: "1px solid var(--border-color)" }}
              title="Open Public Home Page"
            >
              <Home size={14} /> Home Page
            </button>
            <button type="button" onClick={() => loadTabData(tab)} className="ku-nav-pill" style={{ border: "1px solid var(--border-color)" }}>
              <RefreshCw size={14} /> Refresh
            </button>
          </div>
        </header>

        <div className="admin-content">
          {tab === "overview" && overview && (
            <>
              <div className="admin-stat-grid">
                {[
                  { label: "Total Users", val: overview.stats.total_users },
                  { label: "Online Now", val: overview.stats.online_users },
                  { label: "Study Groups", val: overview.stats.total_groups },
                  { label: "Messenger Threads", val: overview.stats.active_threads },
                  { label: "AI Chat Sessions", val: overview.stats.active_ai_sessions },
                  { label: "Active Quizzes", val: overview.stats.total_quizzes },
                  { label: "Departments", val: overview.stats.total_departments },
                  { label: "Recycle Bin Items", val: overview.stats.recycle_bin_count },
                ].map((card) => (
                  <div key={card.label} className="ku-card" style={{ padding: "16px" }}>
                    <div style={{ fontSize: "12px", color: "var(--text-muted)", fontWeight: 600 }}>{card.label}</div>
                    <div style={{ fontSize: "26px", fontWeight: 800, marginTop: "4px" }}>{card.val}</div>
                  </div>
                ))}
              </div>

              <div className="ku-card">
                <h3 style={{ margin: "0 0 12px", fontSize: "15px" }}>Currently Online Users ({overview.online_users_list.length})</h3>
                {overview.online_users_list.length === 0 ? (
                  <p style={{ color: "var(--text-muted)", fontSize: "13px" }}>No users currently active.</p>
                ) : (
                  overview.online_users_list.map((u) => (
                    <div key={u.id} className="msg-contact-row">
                      <div>
                        <div style={{ fontWeight: 700, fontSize: "13px" }}>
                          <span style={{ display: "inline-block", width: "8px", height: "8px", borderRadius: "50%", background: "#10b981", marginRight: "6px" }} />
                          {u.display_name} <span style={{ color: "var(--text-muted)", fontWeight: 500 }}>({u.role})</span>
                        </div>
                        <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                          @{u.username} {u.university ? `· ${u.university}` : ""} {u.department ? `· ${u.department}` : ""}
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </>
          )}

          {tab === "activities" && overview && (
            <div className="ku-card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "14px" }}>
                <div>
                  <h2 style={{ margin: 0, fontSize: "16px" }}>Recent User &amp; System Activities</h2>
                  <p style={{ margin: "4px 0 0", fontSize: "12.5px", color: "var(--text-muted)" }}>
                    Audit trail of logins, role updates, suspensions, deletions, and system events.
                  </p>
                </div>
                <span style={{ fontSize: "12px", color: "var(--text-muted)", fontWeight: 600 }}>
                  {(overview.recent_activities || []).length} events
                </span>
              </div>
              {(overview.recent_activities || []).length === 0 ? (
                <p style={{ color: "var(--text-muted)", fontSize: "13px" }}>No recent activities recorded.</p>
              ) : (
                <div style={{ display: "grid", gap: "6px" }}>
                  {overview.recent_activities.map((a) => (
                    <div key={a.id} className="msg-contact-row">
                      <div>
                        <div style={{ fontWeight: 700, fontSize: "13px" }}>{a.action}</div>
                        <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                          By {a.actor_name} (@{a.actor_username}) · {new Date(a.created_at).toLocaleString()}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {tab === "users" && (
            <div style={{ display: "grid", gap: "14px" }}>
              <form
                className="ku-borderless-card"
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!newUsername.trim() || !newEmail.trim() || !newPassword) {
                    showToast("Username, email, and password are required.");
                    return;
                  }
                  setCreatingUser(true);
                  try {
                    await api.adminCreateUser({
                      username: newUsername.trim(),
                      email: newEmail.trim(),
                      password: newPassword,
                      first_name: newFirst.trim(),
                      last_name: newLast.trim(),
                      role: newRole,
                      institution_type: newInstType,
                    });
                    setNewUsername("");
                    setNewEmail("");
                    setNewPassword("");
                    setNewFirst("");
                    setNewLast("");
                    showToast("User account created");
                    loadTabData("users");
                  } catch (err) {
                    showToast(err instanceof Error ? err.message : "Could not create user.");
                  } finally {
                    setCreatingUser(false);
                  }
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "12px" }}>
                  <UserPlus size={16} color="#4b6bfb" />
                  <h2 style={{ margin: 0, fontSize: "15px" }}>Create New Account</h2>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: "10px" }}>
                  <input
                    className="ku-auth-input"
                    value={newFirst}
                    onChange={(e) => setNewFirst(e.target.value)}
                    placeholder="First name"
                  />
                  <input
                    className="ku-auth-input"
                    value={newLast}
                    onChange={(e) => setNewLast(e.target.value)}
                    placeholder="Last name"
                  />
                  <input
                    className="ku-auth-input"
                    value={newUsername}
                    onChange={(e) => setNewUsername(e.target.value)}
                    placeholder="Username *"
                    required
                  />
                  <input
                    type="email"
                    className="ku-auth-input"
                    value={newEmail}
                    onChange={(e) => setNewEmail(e.target.value)}
                    placeholder="Email address *"
                    required
                  />
                  <input
                    type="password"
                    className="ku-auth-input"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Password *"
                    required
                  />
                  <select className="ku-auth-input" value={newRole} onChange={(e) => setNewRole(e.target.value)}>
                    {ALL_ROLES.map((r) => (
                      <option key={r} value={r}>{r}</option>
                    ))}
                  </select>
                  <select className="ku-auth-input" value={newInstType} onChange={(e) => setNewInstType(e.target.value)}>
                    <option value="UNIVERSITY">University</option>
                    <option value="SECONDARY">Secondary School</option>
                  </select>
                </div>
                <div style={{ marginTop: "10px" }}>
                  <button type="submit" disabled={creatingUser} className="ku-btn-primary">
                    <Plus size={14} /> {creatingUser ? "Creating..." : "Create Account"}
                  </button>
                </div>
              </form>

              <div className="ku-card">
                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "10px", marginBottom: "14px" }}>
                  <h2 style={{ margin: 0, fontSize: "16px" }}>Manage Registered Users</h2>
                  <div className="msg-search-input-wrap" style={{ width: "280px" }}>
                    <Search size={15} color="#64748b" />
                    <input
                      type="text"
                      value={userQuery}
                      onChange={(e) => {
                        setUserQuery(e.target.value);
                        api.getAdminUsers(e.target.value).then((d) => setUsers(Array.isArray(d) ? d : d?.results || []));
                      }}
                      placeholder="Search name, email, university..."
                    />
                  </div>
                </div>

              <div className="ku-table-wrap">
                <table className="ku-table">
                  <thead>
                    <tr>
                      <th>User</th>
                      <th>Campus / Dept / Year</th>
                      <th>Friends &amp; Groups</th>
                      <th>Presence</th>
                      <th>Role</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((u) => {
                      const roleOptions = ALL_ROLES.includes(u.role) ? ALL_ROLES : [u.role, ...ALL_ROLES];
                      return (
                        <tr key={u.id}>
                          <td>
                            <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                              {u.avatar_url ? (
                                <img
                                  src={u.avatar_url}
                                  alt={u.display_name}
                                  style={{ width: "36px", height: "36px", borderRadius: "50%", objectFit: "cover", flexShrink: 0 }}
                                />
                              ) : (
                                <div
                                  style={{
                                    width: "36px",
                                    height: "36px",
                                    borderRadius: "50%",
                                    background: u.avatar_color || "#4b6bfb",
                                    color: "#fff",
                                    display: "flex",
                                    alignItems: "center",
                                    justifyContent: "center",
                                    fontWeight: 700,
                                    fontSize: "13px",
                                    flexShrink: 0,
                                  }}
                                >
                                  {(u.display_name || u.username || "U").slice(0, 2).toUpperCase()}
                                </div>
                              )}
                              <div>
                                <div style={{ fontWeight: 700 }}>{u.display_name}</div>
                                <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>@{u.username} · {u.email}</div>
                              </div>
                            </div>
                          </td>
                          <td>
                            <div style={{ fontSize: "12.5px", fontWeight: 600 }}>
                              {u.campus || u.university || "—"}
                            </div>
                            <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                              {u.programme || u.department || "—"}{u.year_of_study ? ` · Yr ${u.year_of_study}` : ""}
                            </div>
                          </td>
                          <td>
                            <div style={{ fontSize: "12px", fontWeight: 600 }}>{u.friends_count ?? 0} friends</div>
                            <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>{(u.groups || []).length} groups</div>
                          </td>
                          <td>
                            <span style={{ fontSize: "12px", fontWeight: 700, color: u.is_online ? "#10b981" : "var(--text-muted)" }}>
                              {u.is_online ? "Online" : "Offline"}
                            </span>
                          </td>
                          <td>
                            <select
                              value={u.role}
                              onChange={async (e) => {
                                try {
                                  const updated = await api.updateAdminUser(u.id, { role: e.target.value });
                                  setUsers((prev) => prev.map((x) => (x.id === u.id ? updated : x)));
                                  showToast(`Role updated to ${updated.role}`);
                                } catch (err) {
                                  showToast(err.message);
                                }
                              }}
                              style={{ padding: "5px 8px", borderRadius: "8px", border: "1px solid var(--border-color)", background: "var(--bg-input)", color: "var(--text-main)" }}
                            >
                              {roleOptions.map((r) => (
                                <option key={r} value={r}>{r}</option>
                              ))}
                            </select>
                          </td>
                          <td>
                            <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
                              <button
                                type="button"
                                onClick={() => setSelectedUserDetail(u)}
                                className="ku-nav-pill"
                                style={{ padding: "5px 9px", fontSize: "11.5px", border: "1px solid var(--border-color)" }}
                                title="View full user details"
                              >
                                <Eye size={13} /> Details
                              </button>
                              <button
                                type="button"
                                onClick={async () => {
                                  if (u.is_active) {
                                    setSuspendTarget(u);
                                    setSuspendReason("");
                                    setSuspendResumePeriod("");
                                  } else {
                                    try {
                                      const updated = await api.updateAdminUser(u.id, { is_active: true });
                                      setUsers((prev) => prev.map((x) => (x.id === u.id ? updated : x)));
                                      showToast(`Reactivated @${u.username}`);
                                    } catch (err) {
                                      showToast(err.message);
                                    }
                                  }
                                }}
                                style={{
                                  padding: "5px 10px",
                                  borderRadius: "8px",
                                  border: "none",
                                  fontSize: "11.5px",
                                  fontWeight: 700,
                                  cursor: "pointer",
                                  background: u.is_active ? "rgba(16,185,129,0.15)" : "rgba(220,38,38,0.15)",
                                  color: u.is_active ? "#059669" : "#dc2626",
                                }}
                              >
                                {u.is_active ? "Active" : "Suspended"}
                              </button>
                              <button
                                type="button"
                                onClick={() => setDeleteUserTarget(u)}
                                className="msg-icon-btn"
                                style={{ color: "#dc2626", width: "30px", height: "30px" }}
                                title="Delete user account"
                              >
                                <Trash2 size={14} />
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              </div>
            </div>
          )}

          {tab === "academic" && (
            <div className="admin-two-col">
              <div className="ku-card">
                <h2 style={{ margin: "0 0 12px", fontSize: "16px", display: "flex", alignItems: "center", gap: "8px" }}>
                  <Building2 size={17} color="#4b6bfb" /> Create Department
                </h2>
                <form onSubmit={handleCreateDept}>
                  <input
                    type="text"
                    required
                    value={deptName}
                    onChange={(e) => setDeptName(e.target.value)}
                    placeholder="Department name (e.g., Computer Science and Information Technology)"
                    className="msg-field-input"
                  />
                  <input
                    type="text"
                    value={deptUni}
                    onChange={(e) => setDeptUni(e.target.value)}
                    placeholder="University (e.g., Kampala University)"
                    className="msg-field-input"
                  />
                  <input
                    type="text"
                    value={deptFaculty}
                    onChange={(e) => setDeptFaculty(e.target.value)}
                    placeholder="Faculty / School (optional)"
                    className="msg-field-input"
                  />
                  <textarea
                    rows={2}
                    value={deptDesc}
                    onChange={(e) => setDeptDesc(e.target.value)}
                    placeholder="Short description..."
                    className="msg-field-input"
                  />
                  <button type="submit" className="ku-btn-primary">
                    <Plus size={15} /> Create Department
                  </button>
                </form>

                <h3 style={{ margin: "20px 0 10px", fontSize: "14px" }}>Existing Departments ({departments.length})</h3>
                {departments.map((d) => (
                  <div key={d.id} className="msg-contact-row">
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "13px" }}>{d.name}</div>
                      <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>{d.university} {d.faculty ? `· ${d.faculty}` : ""}</div>
                    </div>
                    <button
                      type="button"
                      onClick={async () => {
                        await api.adminDeleteDepartment(d.id);
                        loadTabData("academic");
                      }}
                      className="msg-icon-btn"
                      style={{ color: "var(--danger)" }}
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                ))}

                <h3 style={{ margin: "22px 0 10px", fontSize: "14px" }}>Courses &amp; Course Units (AI Daily Targets)</h3>
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (!courseDeptId || !courseCode.trim() || !courseName.trim()) return;
                    await api.adminCreateCourse({
                      department_id: Number(courseDeptId),
                      code: courseCode.trim(),
                      name: courseName.trim(),
                    });
                    setCourseCode("");
                    setCourseName("");
                    showToast("Course created");
                    loadTabData("academic");
                  }}
                  style={{ marginBottom: "12px" }}
                >
                  <select value={courseDeptId} onChange={(e) => setCourseDeptId(e.target.value)} className="msg-field-input">
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>{d.name}</option>
                    ))}
                  </select>
                  <div style={{ display: "grid", gridTemplateColumns: "110px 1fr", gap: "8px" }}>
                    <input type="text" required value={courseCode} onChange={(e) => setCourseCode(e.target.value)} placeholder="Code (BCS)" className="msg-field-input" />
                    <input type="text" required value={courseName} onChange={(e) => setCourseName(e.target.value)} placeholder="Course name (BSc Computer Science)" className="msg-field-input" />
                  </div>
                  <button type="submit" className="ku-btn-primary">
                    <Plus size={14} /> Add Course
                  </button>
                </form>

                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (!unitCourseId || !unitCode.trim() || !unitName.trim()) return;
                    await api.adminCreateCourseUnit({
                      course_id: Number(unitCourseId),
                      code: unitCode.trim(),
                      name: unitName.trim(),
                      year_of_study: Number(unitYear),
                      semester: Number(unitSem),
                    });
                    setUnitCode("");
                    setUnitName("");
                    showToast("Course unit created");
                    loadTabData("academic");
                  }}
                  style={{ marginBottom: "14px" }}
                >
                  <select value={unitCourseId} onChange={(e) => setUnitCourseId(e.target.value)} className="msg-field-input">
                    {courses.map((c) => (
                      <option key={c.id} value={c.id}>{c.code} - {c.name}</option>
                    ))}
                  </select>
                  <div style={{ display: "grid", gridTemplateColumns: "100px 1fr 70px 70px", gap: "6px" }}>
                    <input type="text" required value={unitCode} onChange={(e) => setUnitCode(e.target.value)} placeholder="Unit code" className="msg-field-input" />
                    <input type="text" required value={unitName} onChange={(e) => setUnitName(e.target.value)} placeholder="Course unit name" className="msg-field-input" />
                    <input type="number" min="1" max="5" value={unitYear} onChange={(e) => setUnitYear(e.target.value)} title="Year" className="msg-field-input" />
                    <input type="number" min="1" max="3" value={unitSem} onChange={(e) => setUnitSem(e.target.value)} title="Semester" className="msg-field-input" />
                  </div>
                  <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                    <button type="submit" className="ku-btn-primary">
                      <Plus size={14} /> Add Course Unit
                    </button>
                    <button
                      type="button"
                      disabled={generatingDaily}
                      onClick={async () => {
                        setGeneratingDaily(true);
                        try {
                          const res = await api.adminGenerateDailyQuizzes({});
                          showToast(`Daily AI 5-question quizzes: ${res.created} created, ${res.existing} ready`);
                          loadTabData("academic");
                        } finally {
                          setGeneratingDaily(false);
                        }
                      }}
                      className="ku-nav-pill"
                      style={{ border: "1px solid var(--border-color)" }}
                    >
                      <Sparkles size={14} color="#4b6bfb" /> {generatingDaily ? "Generating..." : "Generate Daily 5 AI Qs (All Units)"}
                    </button>
                  </div>
                </form>

                {units.map((u) => (
                  <div key={u.id} className="msg-contact-row">
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "12.5px" }}>{u.code} · {u.name}</div>
                      <div style={{ fontSize: "11px", color: "var(--text-muted)" }}>{u.department_name} · {u.course_code}</div>
                    </div>
                    <button
                      type="button"
                      onClick={async () => {
                        await api.adminDeleteCourseUnit(u.id);
                        loadTabData("academic");
                      }}
                      className="msg-icon-btn"
                      style={{ color: "var(--danger)" }}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))}
              </div>

              <div className="ku-card">
                <h2 style={{ margin: "0 0 12px", fontSize: "16px", display: "flex", alignItems: "center", gap: "8px" }}>
                  <BookOpen size={17} color="#10b981" /> Create Quiz
                </h2>
                <form onSubmit={handleCreateQuiz}>
                  <input
                    type="text"
                    required
                    value={quizTitle}
                    onChange={(e) => setQuizTitle(e.target.value)}
                    placeholder="Quiz title (e.g., Web Programming Midterm)"
                    className="msg-field-input"
                  />
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" }}>
                    <input
                      type="text"
                      required
                      value={quizCode}
                      onChange={(e) => setQuizCode(e.target.value)}
                      placeholder="Course code (e.g., CSC2104)"
                      className="msg-field-input"
                    />
                    <select value={quizCampus} onChange={(e) => setQuizCampus(e.target.value)} className="msg-field-input">
                      {CAMPUSES.map((c) => <option key={c} value={c}>{c}</option>)}
                    </select>
                  </div>
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "8px" }}>
                    <select value={quizDept} onChange={(e) => setQuizDept(e.target.value)} className="msg-field-input">
                      <option value="Computer Science and Information Technology">CS &amp; IT</option>
                      {departments.map((d) => <option key={d.id} value={d.name}>{d.name}</option>)}
                    </select>
                    <select value={quizDiff} onChange={(e) => setQuizDiff(e.target.value)} className="msg-field-input">
                      <option value="BEGINNER">Beginner</option>
                      <option value="INTERMEDIATE">Intermediate</option>
                      <option value="ADVANCED">Advanced</option>
                    </select>
                    <input
                      type="number"
                      min={5}
                      max={180}
                      value={quizTime}
                      onChange={(e) => setQuizTime(e.target.value)}
                      className="msg-field-input"
                    />
                  </div>
                  <input
                    type="text"
                    value={quizDesc}
                    onChange={(e) => setQuizDesc(e.target.value)}
                    placeholder="Quiz instructions / description"
                    className="msg-field-input"
                  />

                  <div style={{ fontWeight: 700, fontSize: "13px", marginBottom: "8px" }}>Questions ({questions.length})</div>
                  {questions.map((q, qIdx) => (
                    <div key={qIdx} style={{ padding: "10px", borderRadius: "10px", border: "1px solid var(--border-color)", marginBottom: "10px" }}>
                      <input
                        type="text"
                        required
                        value={q.question_text}
                        onChange={(e) => {
                          const next = [...questions];
                          next[qIdx].question_text = e.target.value;
                          setQuestions(next);
                        }}
                        placeholder={`Question ${qIdx + 1}`}
                        className="msg-field-input"
                      />
                      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "6px" }}>
                        {q.options.map((opt, oIdx) => (
                          <input
                            key={oIdx}
                            type="text"
                            required={oIdx < 2}
                            value={opt}
                            onChange={(e) => {
                              const next = [...questions];
                              next[qIdx].options[oIdx] = e.target.value;
                              setQuestions(next);
                            }}
                            placeholder={`Option ${oIdx + 1}`}
                            className="msg-field-input"
                            style={{ marginBottom: "4px" }}
                          />
                        ))}
                      </div>
                      <div style={{ display: "flex", gap: "8px", alignItems: "center", marginTop: "4px" }}>
                        <span style={{ fontSize: "12px" }}>Correct Option:</span>
                        <select
                          value={q.correct_index}
                          onChange={(e) => {
                            const next = [...questions];
                            next[qIdx].correct_index = Number(e.target.value);
                            setQuestions(next);
                          }}
                          style={{ padding: "4px 8px", borderRadius: "8px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}
                        >
                          {[0, 1, 2, 3].map((i) => <option key={i} value={i}>Option {i + 1}</option>)}
                        </select>
                      </div>
                    </div>
                  ))}

                  <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                    <button
                      type="button"
                      onClick={() =>
                        setQuestions((prev) => [
                          ...prev,
                          { question_text: "", options: ["", "", "", ""], correct_index: 0, explanation: "" },
                        ])
                      }
                      className="ku-nav-pill"
                      style={{ border: "1px solid var(--border-color)" }}
                    >
                      + Add Question
                    </button>
                    <button type="submit" className="ku-btn-primary">
                      Publish Quiz
                    </button>
                  </div>
                </form>

                <h3 style={{ margin: "20px 0 10px", fontSize: "14px" }}>Existing Quizzes ({quizzes.length})</h3>
                {quizzes.map((qz) => (
                  <div key={qz.id} className="msg-contact-row">
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "13px" }}>{qz.course_code}: {qz.title}</div>
                      <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                        {qz.department} · {qz.campus} · {qz.question_count} questions
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={async () => {
                        await api.adminDeleteQuiz(qz.id);
                        loadTabData("academic");
                      }}
                      className="msg-icon-btn"
                      style={{ color: "var(--danger)" }}
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {tab === "quiz_activity" && (
            <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
              <div className="ku-card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "10px" }}>
                <div>
                  <h2 style={{ margin: 0, fontSize: "17px" }}>Student Quiz Activity &amp; AI Daily Generation</h2>
                  <p style={{ margin: "4px 0 0", fontSize: "12.5px", color: "var(--text-muted)" }}>
                    Monitor attempts across Kampala University campuses and trigger daily 5-question generation for all course units.
                  </p>
                </div>
                <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
                  <select
                    value={activityCampus}
                    onChange={async (e) => {
                      const next = e.target.value;
                      setActivityCampus(next);
                      setQuizActivity(await api.adminGetQuizActivity(next));
                    }}
                    className="msg-field-input"
                    style={{ margin: 0, width: "auto" }}
                  >
                    <option value="all">All Campuses</option>
                    {CAMPUSES.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                  <button
                    type="button"
                    disabled={generatingDaily}
                    onClick={async () => {
                      setGeneratingDaily(true);
                      try {
                        const res = await api.adminGenerateDailyQuizzes({});
                        showToast(`Daily AI quizzes ready: ${res.created} newly generated`);
                        setQuizActivity(await api.adminGetQuizActivity(activityCampus));
                      } finally {
                        setGeneratingDaily(false);
                      }
                    }}
                    className="ku-btn-primary"
                  >
                    <Sparkles size={14} /> {generatingDaily ? "Generating..." : "Generate Today's 5 AI Qs"}
                  </button>
                </div>
              </div>

              {quizActivity && (
                <>
                  <div className="admin-kpi-grid">
                    {[
                      { label: "Total Attempts", val: quizActivity.summary?.total_attempts ?? 0 },
                      { label: "Average Score", val: `${quizActivity.summary?.avg_percentage ?? 0}%` },
                      { label: "Pass Rate (>=60%)", val: `${quizActivity.summary?.pass_rate ?? 0}%` },
                      { label: "Today's AI 5-Q Quizzes", val: quizActivity.summary?.ai_daily_quizzes_today ?? 0 },
                      { label: "Active Course Units", val: quizActivity.summary?.units_count ?? 0 },
                    ].map((k) => (
                      <div key={k.label} className="ku-card">
                        <div style={{ fontSize: "11.5px", fontWeight: 700, color: "var(--text-muted)" }}>{k.label}</div>
                        <div style={{ fontSize: "24px", fontWeight: 800, marginTop: "6px" }}>{k.val}</div>
                      </div>
                    ))}
                  </div>

                  <div className="admin-two-col">
                    <div className="ku-card">
                      <h3 style={{ margin: "0 0 10px", fontSize: "15px" }}>Campus Standings Breakdown</h3>
                      {(quizActivity.campus_breakdown || []).length === 0 ? (
                        <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>No attempts recorded yet.</p>
                      ) : (
                        quizActivity.campus_breakdown.map((row) => (
                          <div key={row.campus} className="msg-contact-row">
                            <span style={{ fontWeight: 700 }}>{row.campus}</span>
                            <span style={{ fontSize: "12.5px", color: "var(--text-muted)" }}>
                              {row.attempts} attempts · Avg {Math.round(row.avg_score || 0)} · Top {row.top_score}
                            </span>
                          </div>
                        ))
                      )}
                    </div>

                    <div className="ku-card">
                      <h3 style={{ margin: "0 0 10px", fontSize: "15px" }}>Quiz Participation</h3>
                      {(quizActivity.quiz_breakdown || []).length === 0 ? (
                        <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>No quiz participation yet.</p>
                      ) : (
                        quizActivity.quiz_breakdown.map((q) => (
                          <div key={q.quiz__id} className="msg-contact-row">
                            <div>
                              <div style={{ fontWeight: 700, fontSize: "13px" }}>
                                {q.quiz__course_code}: {q.quiz__title}
                              </div>
                              <div style={{ fontSize: "11px", color: "var(--text-muted)" }}>
                                {q.quiz__department} {q.quiz__is_ai_generated ? "· AI Daily" : ""}
                              </div>
                            </div>
                            <span style={{ fontSize: "12px", fontWeight: 700 }}>
                              {q.attempts} runs (avg {Math.round(q.avg_score || 0)})
                            </span>
                          </div>
                        ))
                      )}
                    </div>
                  </div>

                  <div className="ku-card" style={{ overflowX: "auto" }}>
                    <h3 style={{ margin: "0 0 10px", fontSize: "15px" }}>Recent Student Quiz Attempts</h3>
                    <table className="admin-table">
                      <thead>
                        <tr>
                          <th>Student</th>
                          <th>Campus</th>
                          <th>Department</th>
                          <th>Quiz</th>
                          <th>Score</th>
                          <th>Completed</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(quizActivity.recent_attempts || []).map((att) => (
                          <tr key={att.id}>
                            <td>{att.display_name || att.username} (@{att.username})</td>
                            <td>{att.campus}</td>
                            <td>{att.department || "—"}</td>
                            <td>{att.course_code}: {att.quiz_title}</td>
                            <td><strong>{att.score}/{att.total}</strong> ({att.percentage}%)</td>
                            <td>{new Date(att.completed_at).toLocaleString()}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
            </div>
          )}

          {tab === "notifications" && (
            <div className="admin-two-col">
              <div className="ku-card">
                <h2 style={{ margin: "0 0 12px", fontSize: "16px" }}>Send Notifications &amp; System Alerts</h2>
                <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", marginBottom: "12px" }}>
                  <button type="button" onClick={() => applyPreset("upgrade")} className="ku-nav-pill" style={{ border: "1px solid var(--border-color)" }}>
                    <Sparkles size={14} color="#4b6bfb" /> Preset: System Upgrade Alert
                  </button>
                  <button type="button" onClick={() => applyPreset("backup")} className="ku-nav-pill" style={{ border: "1px solid var(--border-color)" }}>
                    <DatabaseBackup size={14} color="#d97706" /> Preset: System Backup Alert
                  </button>
                </div>

                <form onSubmit={handleSendAlert}>
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" }}>
                    <select value={notifCategory} onChange={(e) => setNotifCategory(e.target.value)} className="msg-field-input">
                      <option value="SYSTEM_UPGRADE">System Upgrade / Update</option>
                      <option value="SYSTEM_BACKUP">System Backup</option>
                      <option value="ANNOUNCEMENT">University Announcement</option>
                      <option value="ACADEMIC">Academic Notice</option>
                      <option value="SYSTEM">General System Notification</option>
                    </select>
                    <select value={notifTarget} onChange={(e) => setNotifTarget(e.target.value)} className="msg-field-input">
                      <option value="all">All Users</option>
                      <option value="students">Students Only</option>
                      <option value="department">Specific Department</option>
                      <option value="user">Single User (@username)</option>
                    </select>
                  </div>
                  {notifTarget === "department" && (
                    <input
                      type="text"
                      value={notifDept}
                      onChange={(e) => setNotifDept(e.target.value)}
                      placeholder="Department name (e.g., Computer Science and Information Technology)"
                      className="msg-field-input"
                    />
                  )}
                  {notifTarget === "user" && (
                    <input
                      type="text"
                      value={notifUsername}
                      onChange={(e) => setNotifUsername(e.target.value)}
                      placeholder="Target username"
                      className="msg-field-input"
                    />
                  )}
                  <input
                    type="text"
                    required
                    value={notifTitle}
                    onChange={(e) => setNotifTitle(e.target.value)}
                    placeholder="Alert title..."
                    className="msg-field-input"
                  />
                  <textarea
                    rows={4}
                    required
                    value={notifMessage}
                    onChange={(e) => setNotifMessage(e.target.value)}
                    placeholder="Write notification, upgrade, or backup details..."
                    className="msg-field-input"
                  />
                  <button type="submit" className="ku-btn-primary">
                    <Send size={15} /> Broadcast Alert
                  </button>
                </form>
              </div>

              <div className="ku-card">
                <h3 style={{ margin: "0 0 12px", fontSize: "15px" }}>Recent Broadcast Alerts</h3>
                {sentAlerts.length === 0 ? (
                  <p style={{ color: "var(--text-muted)", fontSize: "13px" }}>No broadcast alerts sent yet.</p>
                ) : (
                  sentAlerts.map((al) => (
                    <div key={al.id} className="msg-contact-row">
                      <div>
                        <div style={{ fontWeight: 700, fontSize: "13px" }}>
                          {al.priority === "URGENT" ? "[URGENT] " : ""}{al.title}
                        </div>
                        <div style={{ fontSize: "12px", color: "var(--text-secondary)", marginTop: "2px" }}>{al.body}</div>
                        <div style={{ fontSize: "11px", color: "var(--text-muted)", marginTop: "2px" }}>
                          {new Date(al.published_at).toLocaleString()}
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {tab === "groups" && (
            <div className="ku-card">
              <h2 style={{ margin: "0 0 14px", fontSize: "16px" }}>Manage Study Groups ({groups.length})</h2>
              {groups.length === 0 ? (
                <p style={{ color: "var(--text-muted)", fontSize: "13px" }}>No active study groups.</p>
              ) : (
                groups.map((g) => (
                  <div key={g.id} className="msg-contact-row">
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "14px" }}>
                        {g.title} {g.reason && <span style={{ color: "var(--brand-blue)", fontSize: "12px" }}>({g.reason})</span>}
                      </div>
                      <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                        {g.participants_list?.length || 0} members · {g.pending_invites?.length || 0} pending requests · {g.message_count} messages
                      </div>
                    </div>
                    <div style={{ display: "flex", gap: "6px" }}>
                      <button
                        type="button"
                        onClick={async () => {
                          setMsgPreview(await api.adminGetThreadDetail(g.id));
                          setTab("msg_readonly");
                        }}
                        className="ku-nav-pill"
                        style={{ border: "1px solid var(--border-color)", fontSize: "12px" }}
                      >
                        <Eye size={13} /> Inspect (Read-Only)
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          await api.adminDeleteGroup(g.id);
                          showToast("Group moved to Recycle Bin");
                          loadTabData("groups");
                        }}
                        className="msg-icon-btn"
                        style={{ color: "var(--danger)" }}
                        title="Move to Recycle Bin"
                      >
                        <Trash2 size={15} />
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {tab === "ai_readonly" && (
            <div className="admin-two-col">
              <div className="ku-card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "10px" }}>
                  <h2 style={{ margin: 0, fontSize: "15px" }}>KUCONNECT AI Chats <span className="admin-ro-badge">Read-Only</span></h2>
                  <input
                    type="text"
                    value={aiQuery}
                    onChange={(e) => {
                      setAiQuery(e.target.value);
                      api.adminGetAiSessions(e.target.value).then((d) => setAiSessions(Array.isArray(d) ? d : d?.results || []));
                    }}
                    placeholder="Filter..."
                    style={{ padding: "6px 10px", borderRadius: "8px", border: "1px solid var(--border-color)", background: "var(--bg-input)", width: "160px" }}
                  />
                </div>
                <div style={{ maxHeight: "480px", overflowY: "auto" }}>
                  {aiSessions.map((s) => (
                    <button
                      key={s.public_id}
                      type="button"
                      onClick={async () => setAiPreview(await api.adminGetAiSessionDetail(s.public_id))}
                      className="msg-contact-row"
                      style={{ width: "100%", textAlign: "left", background: "transparent", borderLeft: "none", borderRight: "none", borderTop: "none" }}
                    >
                      <div>
                        <div style={{ fontWeight: 700, fontSize: "13px" }}>{s.title || "Untitled AI Chat"}</div>
                        <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                          {s.owner_name} (@{s.owner_username}) · {s.message_count} messages
                        </div>
                      </div>
                      <Eye size={14} color="#64748b" />
                    </button>
                  ))}
                </div>
              </div>

              <div className="ku-card">
                <h3 style={{ margin: "0 0 12px", fontSize: "15px" }}>
                  {aiPreview ? `Transcript: ${aiPreview.session?.title || "AI Chat"}` : "Select an AI session to view (Read-Only)"}
                </h3>
                <div style={{ maxHeight: "480px", overflowY: "auto" }}>
                  {aiPreview?.messages?.map((m) => (
                    <div key={m.public_id} style={{ padding: "10px", borderRadius: "10px", background: m.sender === "USER" ? "rgba(75,107,251,0.08)" : "var(--bg-input)", marginBottom: "8px" }}>
                      <div style={{ fontSize: "11px", fontWeight: 700, color: "var(--text-muted)", marginBottom: "4px" }}>
                        {m.sender} · {new Date(m.created_at).toLocaleString()}
                      </div>
                      <div style={{ fontSize: "13px", whiteSpace: "pre-wrap" }}>{m.content}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {tab === "msg_readonly" && (
            <div className="admin-two-col">
              <div className="ku-card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "10px" }}>
                  <h2 style={{ margin: 0, fontSize: "15px" }}>Messenger Chats <span className="admin-ro-badge">Read-Only</span></h2>
                  <input
                    type="text"
                    value={msgQuery}
                    onChange={(e) => {
                      setMsgQuery(e.target.value);
                      api.adminGetThreads("all", e.target.value).then(setMsgThreads);
                    }}
                    placeholder="Search chats..."
                    style={{ padding: "6px 10px", borderRadius: "8px", border: "1px solid var(--border-color)", background: "var(--bg-input)", width: "160px" }}
                  />
                </div>
                <div style={{ maxHeight: "480px", overflowY: "auto" }}>
                  {msgThreads.map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={async () => setMsgPreview(await api.adminGetThreadDetail(t.id))}
                      className="msg-contact-row"
                      style={{ width: "100%", textAlign: "left", background: "transparent", borderLeft: "none", borderRight: "none", borderTop: "none" }}
                    >
                      <div>
                        <div style={{ fontWeight: 700, fontSize: "13px" }}>
                          {t.title || t.recipient?.display_name || `Thread #${t.id}`} ({t.thread_type})
                        </div>
                        <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                          {t.participants_list?.map((p) => p.username).join(", ")} · {t.message_count} messages
                        </div>
                      </div>
                      <Eye size={14} color="#64748b" />
                    </button>
                  ))}
                </div>
              </div>

              <div className="ku-card">
                <h3 style={{ margin: "0 0 12px", fontSize: "15px" }}>
                  {msgPreview ? `Transcript: ${msgPreview.thread?.title || "Chat"}` : "Select a Messenger chat to view (Read-Only)"}
                </h3>
                <div style={{ maxHeight: "480px", overflowY: "auto" }}>
                  {msgPreview?.messages?.map((m) => (
                    <div key={m.id} style={{ padding: "10px", borderRadius: "10px", background: m.is_ai_response ? "rgba(16,185,129,0.08)" : "var(--bg-input)", marginBottom: "8px" }}>
                      <div style={{ fontSize: "11px", fontWeight: 700, color: "var(--text-muted)", marginBottom: "4px" }}>
                        {m.is_ai_response ? "@kuconnectai" : m.sender_name} (@{m.sender_username}) · {new Date(m.created_at).toLocaleString()}
                      </div>
                      <div style={{ fontSize: "13px", whiteSpace: "pre-wrap" }}>{m.body || m.attachment_name}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {tab === "recycle" && (
            <div className="admin-two-col">
              <div className="ku-card">
                <h2 style={{ margin: "0 0 12px", fontSize: "16px" }}>Admin Recycle Bin ({recycleItems.length})</h2>
                <p style={{ margin: "0 0 12px", fontSize: "12.5px", color: "var(--text-muted)" }}>
                  User-cleared Messenger chats and KUCONNECT AI sessions are stored here temporarily until restored or purged.
                </p>
                {recycleItems.length === 0 ? (
                  <p style={{ color: "var(--text-muted)", fontSize: "13px" }}>Recycle Bin is empty.</p>
                ) : (
                  recycleItems.map((it) => (
                    <div key={`${it.kind}-${it.item_id}`} className="msg-contact-row">
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontWeight: 700, fontSize: "13px" }}>
                          [{it.kind === "ai_chat" ? "AI Chat" : "Messenger"}] {it.title}
                        </div>
                        <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                          Cleared by {it.cleared_by} · {it.message_count} messages
                        </div>
                      </div>
                      <div style={{ display: "flex", gap: "4px", flexShrink: 0 }}>
                        <button
                          type="button"
                          onClick={async () => setRecyclePreview(await api.adminGetRecycleDetail(it.kind, it.item_id))}
                          className="msg-icon-btn"
                          title="Read-only preview"
                        >
                          <Eye size={15} />
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            await api.adminRestoreRecycle(it.kind, it.item_id);
                            setRecyclePreview(null);
                            showToast("Restored from Recycle Bin");
                            loadTabData("recycle");
                          }}
                          className="msg-icon-btn"
                          title="Restore"
                          style={{ color: "#10b981" }}
                        >
                          <RotateCcw size={15} />
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            await api.adminPurgeRecycle(it.kind, it.item_id);
                            setRecyclePreview(null);
                            showToast("Permanently purged");
                            loadTabData("recycle");
                          }}
                          className="msg-icon-btn"
                          title="Purge permanently"
                          style={{ color: "var(--danger)" }}
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>

              <div className="ku-card">
                <h3 style={{ margin: "0 0 12px", fontSize: "15px" }}>
                  {recyclePreview ? `Archived Preview: ${recyclePreview.title}` : "Select a cleared chat to inspect"}
                </h3>
                <div style={{ maxHeight: "480px", overflowY: "auto" }}>
                  {recyclePreview?.messages?.map((m, idx) => (
                    <div key={m.id || m.public_id || idx} style={{ padding: "10px", borderRadius: "10px", background: "var(--bg-input)", marginBottom: "8px" }}>
                      <div style={{ fontSize: "11px", fontWeight: 700, color: "var(--text-muted)", marginBottom: "4px" }}>
                        {m.sender_name || m.sender} · {new Date(m.created_at).toLocaleString()}
                      </div>
                      <div style={{ fontSize: "13px", whiteSpace: "pre-wrap" }}>{m.body || m.content || m.attachment_name}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {tab === "site_config" && (
            <div className="admin-two-col">
              <div className="ku-borderless-card">
                <h2 style={{ margin: "0 0 8px", fontSize: "16px" }}>Home Page Background &amp; 6-Image Slideshow</h2>
                <p style={{ margin: "0 0 14px", fontSize: "12.5px", color: "var(--text-muted)" }}>
                  Upload up to 6 background slides and switch the public Home Page hero between a static view and an animated 6-image slideshow.
                </p>

                <div className="ku-borderless-row" style={{ marginBottom: "14px" }}>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: "13.5px" }}>Enable Home Page Slideshow</div>
                    <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                      Active slides: {(siteAppearance.slides || []).length} / 6
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    checked={Boolean(siteAppearance.hero_slideshow_enabled)}
                    onChange={async (e) => {
                      const next = e.target.checked;
                      const updated = await api.adminUpdateSiteAppearance({ hero_slideshow_enabled: next });
                      setSiteAppearance(updated);
                      showToast(next ? "Home slideshow enabled" : "Home slideshow paused");
                    }}
                  />
                </div>

                <div style={{ marginBottom: "16px" }}>
                  <label className="ku-form-label">Slide Interval Speed</label>
                  <select
                    className="ku-auth-input"
                    value={siteAppearance.hero_slide_interval_ms || 5000}
                    onChange={async (e) => {
                      const ms = Number(e.target.value);
                      const updated = await api.adminUpdateSiteAppearance({ hero_slide_interval_ms: ms });
                      setSiteAppearance(updated);
                      showToast("Slide interval updated");
                    }}
                  >
                    <option value={3000}>Fast (3 seconds)</option>
                    <option value={5000}>Standard (5 seconds)</option>
                    <option value={7500}>Slow (7.5 seconds)</option>
                    <option value={10000}>Relaxed (10 seconds)</option>
                  </select>
                </div>

                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (!slideFile && !slideUrl.trim()) {
                      showToast("Select an image file or paste an image URL.");
                      return;
                    }
                    try {
                      const updated = await api.adminAddHomeSlide({
                        image: slideFile || undefined,
                        image_url: slideUrl.trim() || undefined,
                        title: slideTitle.trim(),
                        caption: slideCaption.trim(),
                      });
                      setSiteAppearance(updated);
                      setSlideTitle("");
                      setSlideCaption("");
                      setSlideUrl("");
                      setSlideFile(null);
                      showToast("Home slide added");
                    } catch (err) {
                      showToast(err instanceof Error ? err.message : "Could not add slide.");
                    }
                  }}
                >
                  <h3 style={{ margin: "0 0 10px", fontSize: "14px" }}>Add Slide Image ({(siteAppearance.slides || []).length}/6)</h3>
                  <div style={{ display: "grid", gap: "8px" }}>
                    <input
                      type="file"
                      accept="image/*"
                      disabled={(siteAppearance.slides || []).length >= 6}
                      onChange={(e) => setSlideFile(e.target.files?.[0] || null)}
                    />
                    <input
                      className="ku-auth-input"
                      value={slideUrl}
                      onChange={(e) => setSlideUrl(e.target.value)}
                      placeholder="Or paste image URL (https://...)"
                      disabled={(siteAppearance.slides || []).length >= 6}
                    />
                    <input
                      className="ku-auth-input"
                      value={slideTitle}
                      onChange={(e) => setSlideTitle(e.target.value)}
                      placeholder="Slide title (optional)"
                      disabled={(siteAppearance.slides || []).length >= 6}
                    />
                    <input
                      className="ku-auth-input"
                      value={slideCaption}
                      onChange={(e) => setSlideCaption(e.target.value)}
                      placeholder="Short caption (optional)"
                      disabled={(siteAppearance.slides || []).length >= 6}
                    />
                    <button
                      type="submit"
                      className="ku-btn-primary"
                      disabled={(siteAppearance.slides || []).length >= 6}
                    >
                      <Plus size={14} /> Add Slide
                    </button>
                  </div>
                </form>

                <div style={{ marginTop: "16px", display: "grid", gap: "8px" }}>
                  {(siteAppearance.slides || []).map((s, idx) => (
                    <div key={s.id} className="ku-borderless-row">
                      <div style={{ display: "flex", alignItems: "center", gap: "10px", minWidth: 0 }}>
                        <img
                          src={s.url}
                          alt={s.title || `Slide ${idx + 1}`}
                          style={{ width: "56px", height: "38px", objectFit: "cover", borderRadius: "8px", flexShrink: 0 }}
                        />
                        <div style={{ minWidth: 0 }}>
                          <div style={{ fontWeight: 700, fontSize: "13px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                            {s.title || `Campus Slide ${idx + 1}`}
                          </div>
                          {s.caption && (
                            <div style={{ fontSize: "11.5px", color: "var(--text-muted)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                              {s.caption}
                            </div>
                          )}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={async () => {
                          const updated = await api.adminDeleteHomeSlide(s.id);
                          setSiteAppearance(updated);
                          showToast("Slide removed");
                        }}
                        className="ku-logout-btn-clean"
                        title="Remove slide"
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  ))}
                </div>
              </div>

              <div className="ku-borderless-card" style={{ alignSelf: "start" }}>
                <h2 style={{ margin: "0 0 8px", fontSize: "16px" }}>Message Retention Policy</h2>
                <p style={{ margin: "0 0 14px", fontSize: "12.5px", color: "var(--text-muted)" }}>
                  Configure how many days Messenger threads and archived records are retained before scheduled purge (7 to 3650 days).
                </p>
                <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
                  <input
                    type="number"
                    min={7}
                    max={3650}
                    className="ku-auth-input"
                    value={retentionDays}
                    onChange={(e) => setRetentionDays(e.target.value)}
                    style={{ maxWidth: "150px" }}
                  />
                  <button
                    type="button"
                    className="ku-btn-primary"
                    onClick={async () => {
                      const res = await api.adminUpdateRetentionPolicy(Number(retentionDays));
                      setRetentionDays(res.message_retention_days);
                      showToast(`Retention policy set to ${res.message_retention_days} days`);
                    }}
                  >
                    Save Policy
                  </button>
                </div>
              </div>
            </div>
          )}

          {tab === "escalations" && (
            <div className="ku-borderless-card">
              <h2 style={{ margin: "0 0 12px", fontSize: "16px" }}>Moderator Escalations Queue</h2>
              {[
                { label: "Flagged AI Responses", kind: "ai_flag", items: escalations.ai_flags || [] },
                { label: "Quiz Proctoring Alerts", kind: "proctoring", items: escalations.proctoring || [] },
                { label: "Reported Messages", kind: "message_report", items: escalations.message_reports || [] },
              ].map((sec) => (
                <div key={sec.kind} style={{ marginBottom: "18px" }}>
                  <h3 style={{ margin: "0 0 8px", fontSize: "14px", color: "var(--text-muted)" }}>
                    {sec.label} ({sec.items.length})
                  </h3>
                  {sec.items.length === 0 ? (
                    <p style={{ fontSize: "12.5px", color: "var(--text-muted)", margin: 0 }}>
                      No pending escalations in this category.
                    </p>
                  ) : (
                    <div style={{ display: "grid", gap: "8px" }}>
                      {sec.items.map((it) => (
                        <div key={`${sec.kind}-${it.id}`} className="ku-borderless-row">
                          <div style={{ minWidth: 0, flex: 1 }}>
                            <div style={{ fontWeight: 700, fontSize: "13px" }}>
                              {it.category} · @{it.reporter}
                            </div>
                            <div style={{ fontSize: "12.5px", color: "var(--text-main)", marginTop: "2px" }}>
                              {it.summary}
                            </div>
                            {it.moderator_notes && (
                              <div style={{ fontSize: "11.5px", color: "var(--text-muted)", marginTop: "2px" }}>
                                Moderator note: {it.moderator_notes}
                              </div>
                            )}
                          </div>
                          <div style={{ display: "flex", gap: "6px", flexShrink: 0 }}>
                            <button
                              type="button"
                              className="ku-btn-primary"
                              style={{ padding: "6px 10px", fontSize: "12px" }}
                              onClick={async () => {
                                await api.adminResolveEscalation({ kind: sec.kind, id: it.id, resolution: "CONFIRMED" });
                                showToast("Escalation confirmed");
                                loadTabData("escalations");
                              }}
                            >
                              Confirm Violation
                            </button>
                            <button
                              type="button"
                              className="ku-nav-pill"
                              style={{ padding: "6px 10px", fontSize: "12px" }}
                              onClick={async () => {
                                await api.adminResolveEscalation({ kind: sec.kind, id: it.id, resolution: "DISMISSED" });
                                showToast("Escalation dismissed");
                                loadTabData("escalations");
                              }}
                            >
                              Dismiss
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
          {tab === "admin_profile" && (
            <div style={{ display: "grid", gap: "16px", maxWidth: "780px" }}>
              {/* Profile Picture & Identity */}
              <div className="ku-borderless-card">
                <h2 style={{ margin: "0 0 14px", fontSize: "16px", display: "flex", alignItems: "center", gap: "8px" }}>
                  <Camera size={17} color="#4b6bfb" /> Admin Profile Picture &amp; Bio
                </h2>
                <div style={{ display: "flex", alignItems: "center", gap: "16px", marginBottom: "16px", flexWrap: "wrap" }}>
                  {profile?.avatar_url ? (
                    <img
                      src={profile.avatar_url}
                      alt={profile.display_name}
                      style={{ width: "74px", height: "74px", borderRadius: "50%", objectFit: "cover" }}
                    />
                  ) : (
                    <div
                      style={{
                        width: "74px",
                        height: "74px",
                        borderRadius: "50%",
                        background: profile?.avatar_color || "#4b6bfb",
                        color: "#fff",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        fontSize: "24px",
                        fontWeight: 800,
                      }}
                    >
                      {(profile?.display_name || profile?.username || "A").slice(0, 2).toUpperCase()}
                    </div>
                  )}
                  <div>
                    <label
                      className="ku-btn-primary"
                      style={{ display: "inline-flex", alignItems: "center", gap: "6px", cursor: "pointer" }}
                    >
                      <Camera size={14} /> {uploadingAdminAvatar ? "Uploading..." : "Change Profile Picture"}
                      <input
                        type="file"
                        accept="image/*"
                        style={{ display: "none" }}
                        disabled={uploadingAdminAvatar}
                        onChange={async (e) => {
                          const file = e.target.files?.[0];
                          if (!file) return;
                          setUploadingAdminAvatar(true);
                          try {
                            const updated = await api.uploadAvatar(file);
                            onProfileUpdated?.(updated);
                            showToast("Profile picture updated");
                          } catch (err) {
                            showToast(err instanceof Error ? err.message : "Could not upload picture");
                          } finally {
                            setUploadingAdminAvatar(false);
                            e.target.value = "";
                          }
                        }}
                      />
                    </label>
                    <div style={{ fontSize: "12px", color: "var(--text-muted)", marginTop: "6px" }}>
                      Role: <strong>{profile?.role}</strong>
                    </div>
                  </div>
                </div>

                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    setSavingAdminProfile(true);
                    try {
                      const updated = await api.updateProfile({
                        first_name: adminFirst.trim(),
                        last_name: adminLast.trim(),
                        bio: adminBio.trim(),
                      });
                      onProfileUpdated?.(updated);
                      showToast("Admin profile updated");
                    } catch (err) {
                      showToast(err instanceof Error ? err.message : "Could not update profile");
                    } finally {
                      setSavingAdminProfile(false);
                    }
                  }}
                  style={{ display: "grid", gap: "10px" }}
                >
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                    <div>
                      <label style={{ fontSize: "12px", fontWeight: 600, display: "block", marginBottom: "4px" }}>First Name</label>
                      <input
                        className="ku-auth-input"
                        value={adminFirst}
                        onChange={(e) => setAdminFirst(e.target.value)}
                        placeholder="First name"
                      />
                    </div>
                    <div>
                      <label style={{ fontSize: "12px", fontWeight: 600, display: "block", marginBottom: "4px" }}>Last Name</label>
                      <input
                        className="ku-auth-input"
                        value={adminLast}
                        onChange={(e) => setAdminLast(e.target.value)}
                        placeholder="Last name"
                      />
                    </div>
                  </div>
                  <div>
                    <label style={{ fontSize: "12px", fontWeight: 600, display: "block", marginBottom: "4px" }}>
                      Email Address (Locked)
                    </label>
                    <input
                      className="ku-auth-input"
                      value={profile?.email || ""}
                      disabled
                      readOnly
                      style={{ opacity: 0.65, cursor: "not-allowed" }}
                    />
                    <div style={{ fontSize: "11px", color: "var(--text-muted)", marginTop: "3px" }}>
                      Admin email address cannot be modified from profile settings.
                    </div>
                  </div>
                  <div>
                    <label style={{ fontSize: "12px", fontWeight: 600, display: "block", marginBottom: "4px" }}>Bio</label>
                    <textarea
                      rows={3}
                      className="ku-auth-input"
                      value={adminBio}
                      onChange={(e) => setAdminBio(e.target.value)}
                      placeholder="Write a short bio..."
                    />
                  </div>
                  <div>
                    <button type="submit" disabled={savingAdminProfile} className="ku-btn-primary">
                      {savingAdminProfile ? "Saving..." : "Save Profile & Bio"}
                    </button>
                  </div>
                </form>
              </div>

              {/* Change Username */}
              <div className="ku-borderless-card">
                <h2 style={{ margin: "0 0 10px", fontSize: "16px", display: "flex", alignItems: "center", gap: "8px" }}>
                  <User size={17} color="#4b6bfb" /> Change Username
                </h2>
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (!adminUsernameInput.trim()) return;
                    try {
                      const res = await api.changeUsername(adminUsernameInput.trim());
                      const refreshed = await api.getProfile();
                      onProfileUpdated?.(refreshed);
                      showToast(`Username changed to @${res?.username || adminUsernameInput.trim()}`);
                    } catch (err) {
                      showToast(err instanceof Error ? err.message : "Could not change username");
                    }
                  }}
                  style={{ display: "flex", gap: "10px", alignItems: "center", flexWrap: "wrap" }}
                >
                  <input
                    className="ku-auth-input"
                    value={adminUsernameInput}
                    onChange={(e) => setAdminUsernameInput(e.target.value)}
                    placeholder="New username"
                    style={{ maxWidth: "300px" }}
                    required
                  />
                  <button type="submit" className="ku-btn-primary">
                    Update Username
                  </button>
                </form>
              </div>

              {/* Change Password */}
              <div className="ku-borderless-card">
                <h2 style={{ margin: "0 0 10px", fontSize: "16px", display: "flex", alignItems: "center", gap: "8px" }}>
                  <KeyRound size={17} color="#4b6bfb" /> Change Password
                </h2>
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (!adminCurPwd || !adminNewPwd || adminNewPwd !== adminConfirmPwd) {
                      showToast("New password and confirmation must match.");
                      return;
                    }
                    try {
                      await api.changePassword(adminCurPwd, adminNewPwd, adminConfirmPwd);
                      setAdminCurPwd("");
                      setAdminNewPwd("");
                      setAdminConfirmPwd("");
                      showToast("Password changed successfully");
                    } catch (err) {
                      showToast(err instanceof Error ? err.message : "Could not change password");
                    }
                  }}
                  style={{ display: "grid", gap: "10px", maxWidth: "420px" }}
                >
                  <input
                    type="password"
                    className="ku-auth-input"
                    value={adminCurPwd}
                    onChange={(e) => setAdminCurPwd(e.target.value)}
                    placeholder="Current password"
                    required
                  />
                  <input
                    type="password"
                    className="ku-auth-input"
                    value={adminNewPwd}
                    onChange={(e) => setAdminNewPwd(e.target.value)}
                    placeholder="New password"
                    required
                  />
                  <input
                    type="password"
                    className="ku-auth-input"
                    value={adminConfirmPwd}
                    onChange={(e) => setAdminConfirmPwd(e.target.value)}
                    placeholder="Confirm new password"
                    required
                  />
                  <div>
                    <button type="submit" className="ku-btn-primary">
                      Update Password
                    </button>
                  </div>
                </form>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Full User Details Modal */}
      {selectedUserDetail && (
        <div className="ku-modal-backdrop" onClick={() => setSelectedUserDetail(null)}>
          <div className="ku-modal-box" style={{ maxWidth: "560px", maxHeight: "88vh", overflowY: "auto" }} onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "14px" }}>
              <h3 style={{ margin: 0, fontSize: "16px" }}>User Account Details</h3>
              <button type="button" onClick={() => setSelectedUserDetail(null)} className="msg-icon-btn">
                <X size={18} />
              </button>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "14px", marginBottom: "16px" }}>
              {selectedUserDetail.avatar_url ? (
                <img
                  src={selectedUserDetail.avatar_url}
                  alt={selectedUserDetail.display_name}
                  style={{ width: "68px", height: "68px", borderRadius: "50%", objectFit: "cover" }}
                />
              ) : (
                <div
                  style={{
                    width: "68px",
                    height: "68px",
                    borderRadius: "50%",
                    background: selectedUserDetail.avatar_color || "#4b6bfb",
                    color: "#fff",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: "22px",
                    fontWeight: 800,
                  }}
                >
                  {(selectedUserDetail.display_name || selectedUserDetail.username || "U").slice(0, 2).toUpperCase()}
                </div>
              )}
              <div>
                <div style={{ fontWeight: 800, fontSize: "16px" }}>{selectedUserDetail.display_name}</div>
                <div style={{ fontSize: "12.5px", color: "var(--text-muted)" }}>
                  @{selectedUserDetail.username} · {selectedUserDetail.email}
                </div>
                <div style={{ display: "flex", gap: "6px", marginTop: "6px", flexWrap: "wrap" }}>
                  <span style={{ padding: "3px 8px", borderRadius: "6px", fontSize: "11px", fontWeight: 700, background: "rgba(75,107,251,0.15)", color: "#4b6bfb" }}>
                    {selectedUserDetail.role}
                  </span>
                  <span
                    style={{
                      padding: "3px 8px",
                      borderRadius: "6px",
                      fontSize: "11px",
                      fontWeight: 700,
                      background: selectedUserDetail.is_active ? "rgba(16,185,129,0.15)" : "rgba(220,38,38,0.15)",
                      color: selectedUserDetail.is_active ? "#059669" : "#dc2626",
                    }}
                  >
                    {selectedUserDetail.is_active ? "Active" : "Suspended"}
                  </span>
                </div>
              </div>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px", fontSize: "13px", marginBottom: "14px" }}>
              <div className="ku-borderless-row" style={{ flexDirection: "column", alignItems: "flex-start" }}>
                <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>University</span>
                <strong>{selectedUserDetail.university || "—"}</strong>
              </div>
              <div className="ku-borderless-row" style={{ flexDirection: "column", alignItems: "flex-start" }}>
                <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>Campus</span>
                <strong>{selectedUserDetail.campus || "—"}</strong>
              </div>
              <div className="ku-borderless-row" style={{ flexDirection: "column", alignItems: "flex-start" }}>
                <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>Programme / Course</span>
                <strong>{selectedUserDetail.programme || "—"}</strong>
              </div>
              <div className="ku-borderless-row" style={{ flexDirection: "column", alignItems: "flex-start" }}>
                <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>Department</span>
                <strong>{selectedUserDetail.department || "—"}</strong>
              </div>
              <div className="ku-borderless-row" style={{ flexDirection: "column", alignItems: "flex-start" }}>
                <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>Study Year / Semester</span>
                <strong>
                  {selectedUserDetail.year_of_study ? `Year ${selectedUserDetail.year_of_study}` : "—"}
                  {selectedUserDetail.semester ? ` · Sem ${selectedUserDetail.semester}` : ""}
                </strong>
              </div>
              <div className="ku-borderless-row" style={{ flexDirection: "column", alignItems: "flex-start" }}>
                <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>Number of Friends</span>
                <strong>{selectedUserDetail.friends_count ?? 0}</strong>
              </div>
            </div>

            {selectedUserDetail.bio && (
              <div style={{ marginBottom: "14px", fontSize: "13px" }}>
                <div style={{ fontSize: "11px", color: "var(--text-muted)", marginBottom: "3px" }}>Bio</div>
                <div>{selectedUserDetail.bio}</div>
              </div>
            )}

            <div style={{ marginBottom: "16px" }}>
              <div style={{ fontSize: "12px", fontWeight: 700, marginBottom: "6px" }}>
                Groups Joined ({(selectedUserDetail.groups || []).length})
              </div>
              {(selectedUserDetail.groups || []).length === 0 ? (
                <div style={{ fontSize: "12.5px", color: "var(--text-muted)" }}>Not a member of any groups.</div>
              ) : (
                <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
                  {selectedUserDetail.groups.map((g) => (
                    <span
                      key={g.id}
                      style={{
                        padding: "4px 10px",
                        borderRadius: "999px",
                        fontSize: "12px",
                        background: "var(--bg-hover)",
                        color: "var(--text-main)",
                      }}
                    >
                      {g.title}
                    </span>
                  ))}
                </div>
              )}
            </div>

            <div style={{ display: "flex", justifyContent: "flex-end" }}>
              <button type="button" onClick={() => setSelectedUserDetail(null)} className="ku-btn-primary">
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Suspend User Modal (with Reason & Resume Period Notification) */}
      {suspendTarget && (
        <div className="ku-modal-backdrop" onClick={() => setSuspendTarget(null)}>
          <div className="ku-modal-box" style={{ maxWidth: "440px" }} onClick={(e) => e.stopPropagation()}>
            <h4 style={{ margin: "0 0 6px" }}>Suspend @{suspendTarget.username}</h4>
            <p style={{ margin: "0 0 12px", fontSize: "12.5px", color: "var(--text-muted)" }}>
              A suspension notice will be sent to {suspendTarget.display_name} explaining why the account is suspended and when it will resume.
            </p>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!suspendReason.trim()) {
                  showToast("Please enter the reason for suspension.");
                  return;
                }
                setSuspendingUser(true);
                try {
                  const updated = await api.updateAdminUser(suspendTarget.id, {
                    is_active: false,
                    suspend_reason: suspendReason.trim(),
                    resume_period: suspendResumePeriod.trim() || "Until further notice",
                  });
                  setUsers((prev) => prev.map((x) => (x.id === suspendTarget.id ? updated : x)));
                  setSuspendTarget(null);
                  showToast(`Suspended @${suspendTarget.username} and sent notification`);
                } catch (err) {
                  showToast(err instanceof Error ? err.message : "Could not suspend user");
                } finally {
                  setSuspendingUser(false);
                }
              }}
              style={{ display: "grid", gap: "10px" }}
            >
              <div>
                <label style={{ fontSize: "12px", fontWeight: 600, display: "block", marginBottom: "4px" }}>
                  Reason for Suspension *
                </label>
                <textarea
                  rows={3}
                  required
                  className="ku-auth-input"
                  value={suspendReason}
                  onChange={(e) => setSuspendReason(e.target.value)}
                  placeholder="e.g., Violation of Kampala University community conduct guidelines"
                />
              </div>
              <div>
                <label style={{ fontSize: "12px", fontWeight: 600, display: "block", marginBottom: "4px" }}>
                  Period to Resume
                </label>
                <input
                  type="text"
                  className="ku-auth-input"
                  value={suspendResumePeriod}
                  onChange={(e) => setSuspendResumePeriod(e.target.value)}
                  placeholder="e.g., 7 days, 14 days, or Until 2026-12-31"
                />
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "6px" }}>
                <button type="button" onClick={() => setSuspendTarget(null)} className="ku-nav-pill">Cancel</button>
                <button
                  type="submit"
                  disabled={suspendingUser}
                  style={{
                    padding: "8px 14px",
                    borderRadius: "8px",
                    border: "none",
                    background: "#dc2626",
                    color: "#fff",
                    fontWeight: 700,
                    cursor: "pointer",
                  }}
                >
                  {suspendingUser ? "Suspending..." : "Suspend & Notify"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete User Confirmation Modal */}
      {deleteUserTarget && (
        <div className="ku-modal-backdrop" onClick={() => setDeleteUserTarget(null)}>
          <div className="ku-modal-box" style={{ maxWidth: "400px" }} onClick={(e) => e.stopPropagation()}>
            <h4 style={{ margin: "0 0 8px", color: "#dc2626" }}>Delete Account Permanently</h4>
            <p style={{ margin: "0 0 16px", fontSize: "13px", color: "var(--text-muted)" }}>
              Are you sure you want to permanently delete <strong>{deleteUserTarget.display_name}</strong> (@{deleteUserTarget.username})? This action cannot be undone.
            </p>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
              <button type="button" onClick={() => setDeleteUserTarget(null)} className="ku-nav-pill">Cancel</button>
              <button
                type="button"
                disabled={deletingUser}
                onClick={async () => {
                  setDeletingUser(true);
                  try {
                    await api.deleteAdminUser(deleteUserTarget.id);
                    setUsers((prev) => prev.filter((x) => x.id !== deleteUserTarget.id));
                    setDeleteUserTarget(null);
                    showToast(`Deleted @${deleteUserTarget.username}`);
                  } catch (err) {
                    showToast(err instanceof Error ? err.message : "Could not delete user");
                  } finally {
                    setDeletingUser(false);
                  }
                }}
                style={{
                  padding: "8px 14px",
                  borderRadius: "8px",
                  border: "none",
                  background: "#dc2626",
                  color: "#fff",
                  fontWeight: 700,
                  cursor: "pointer",
                }}
              >
                {deletingUser ? "Deleting..." : "Delete Account"}
              </button>
            </div>
          </div>
        </div>
      )}

      {logoutOpen && (
        <div className="ku-modal-backdrop">
          <div className="ku-modal-box" style={{ maxWidth: "380px" }}>
            <h4 style={{ margin: "0 0 8px" }}>Log Out</h4>
            <p style={{ margin: "0 0 16px", fontSize: "13px", color: "var(--text-muted)" }}>
              Do you wish to log out of KUCONNECT?
            </p>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
              <button type="button" onClick={() => setLogoutOpen(false)} className="ku-nav-pill">Cancel</button>
              <button type="button" onClick={onLogoutConfirmed} className="ku-logout-btn-clean">Log Out</button>
            </div>
          </div>
        </div>
      )}

      {toast && <div className="msg-toast">{toast}</div>}
    </div>
  );
}
