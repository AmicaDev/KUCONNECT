function getCookie(name) {
  const match = document.cookie.match(new RegExp(`(^|;\\s*)${name}=([^;]*)`));
  return match ? decodeURIComponent(match[2]) : "";
}

async function ensureCsrf() {
  let token = getCookie("csrftoken");
  if (!token) {
    await fetch("/api/v1/auth/csrf/", { credentials: "include" });
    token = getCookie("csrftoken");
  }
  return token;
}

const _inFlightGets = new Map();

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function fetchWithBackoff(url, fetchOpts, attempt = 0) {
  const resp = await fetch(url, fetchOpts);
  if (resp.status === 429 && attempt < 2) {
    const retryHeader = Number(resp.headers.get("Retry-After"));
    const body = await resp.clone().json().catch(() => ({}));
    const retrySec = Number(body?.data?.retry_after) || (Number.isFinite(retryHeader) && retryHeader > 0 ? retryHeader : 2 * (attempt + 1));
    const jitter = Math.floor(Math.random() * 450);
    await sleep(Math.min(10000, retrySec * 1000) + jitter);
    return fetchWithBackoff(url, fetchOpts, attempt + 1);
  }
  return resp;
}

async function request(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  if (method === "GET" && _inFlightGets.has(url)) {
    return _inFlightGets.get(url);
  }
  const run = async () => {
    const headers = {
      Accept: "application/json",
      ...(options.headers || {}),
    };
    if (method !== "GET" && method !== "HEAD") {
      headers["X-CSRFToken"] = await ensureCsrf();
      if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
        headers["Content-Type"] = "application/json";
      }
    }
    const resp = await fetchWithBackoff(url, {
      ...options,
      credentials: "include",
      headers,
    });
    const json = await resp.json().catch(() => ({}));
    if (!resp.ok || json.success === false) {
      const firstErrObj = Array.isArray(json.errors) ? json.errors[0] : null;
      const firstErr = firstErrObj?.detail || firstErrObj?.message || "";
      const msg =
        firstErr && (!json.message || json.message === "Unable to process your request")
          ? firstErr
          : json.message || firstErr || `Request failed (${resp.status})`;
      throw new Error(msg);
    }
    return json.data;
  };
  if (method === "GET") {
    const p = run().finally(() => _inFlightGets.delete(url));
    _inFlightGets.set(url, p);
    return p;
  }
  return run();
}

const asList = (data) => (Array.isArray(data) ? data : Array.isArray(data?.results) ? data.results : []);

export function sendOfflineBeacon() {
  try {
    const token = getCookie("csrftoken");
    fetch("/api/v1/auth/presence/", {
      method: "POST",
      credentials: "include",
      keepalive: true,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { "X-CSRFToken": token } : {}),
      },
      body: JSON.stringify({ offline: true }),
    }).catch(() => {});
  } catch {
    // ignore beacon errors on page unload
  }
}

export const api = {
  // Auth & Profile
  getSession: () => request("/api/v1/auth/session/"),
  pingPresence: (offline = false) =>
    request("/api/v1/auth/presence/", { method: "POST", body: JSON.stringify({ offline }) }),
  login: (identifier, password) =>
    request("/api/v1/auth/login/", { method: "POST", body: JSON.stringify({ identifier, password }) }),
  register: (payload) =>
    request("/api/v1/auth/register/", { method: "POST", body: JSON.stringify(payload) }),
  verifyEmail: (token) =>
    request("/api/v1/auth/verify-email/", { method: "POST", body: JSON.stringify({ token }) }),
  resendVerification: (email) =>
    request("/api/v1/auth/resend-verification/", { method: "POST", body: JSON.stringify({ email }) }),
  requestPasswordReset: (email) =>
    request("/api/v1/auth/password-reset/", { method: "POST", body: JSON.stringify({ email }) }),
  googleConfig: () => request("/api/v1/auth/google/config/"),
  googleLogin: (credential) =>
    request("/api/v1/auth/google/", { method: "POST", body: JSON.stringify({ credential }) }),
  getProfile: () => request("/api/v1/auth/profile/"),
  updateProfile: (payload) =>
    request("/api/v1/auth/profile/", { method: "PATCH", body: JSON.stringify(payload) }),
  uploadAvatar: (file) => {
    const fd = new FormData();
    fd.append("avatar", file);
    return request("/api/v1/auth/avatar/", { method: "POST", body: fd });
  },
  uploadChatBackground: (file) => {
    const fd = new FormData();
    fd.append("chat_background", file);
    return request("/api/v1/auth/chat-background/", { method: "POST", body: fd });
  },
  removeChatBackground: () =>
    request("/api/v1/auth/chat-background/", { method: "DELETE" }),
  logout: () => request("/api/v1/auth/logout/", { method: "POST" }),
  deleteAccount: (confirm) =>
    request("/api/v1/auth/delete-account/", {
      method: "POST",
      body: JSON.stringify({ confirm }),
    }),
  getDirectory: (q = "", filter = "all", institution_type = "", extra = {}) => {
    const params = new URLSearchParams();
    params.set("q", q || "");
    params.set("filter", filter || "all");
    if (institution_type) params.set("institution_type", institution_type);
    if (extra.campus) params.set("campus", extra.campus);
    if (extra.course) params.set("course", extra.course);
    if (extra.department) params.set("department", extra.department);
    if (extra.year) params.set("year", String(extra.year));
    return request(`/api/v1/auth/directory/?${params.toString()}`);
  },
  getBlocked: () => request("/api/v1/auth/blocked/"),
  blockUser: (username) =>
    request("/api/v1/auth/block/", { method: "POST", body: JSON.stringify({ username }) }),
  unblockUser: (username) =>
    request("/api/v1/auth/unblock/", { method: "POST", body: JSON.stringify({ username }) }),
  changePassword: (current_password, new_password, new_password_confirm) =>
    request("/api/v1/auth/password-change/", {
      method: "POST",
      body: JSON.stringify({ current_password, new_password, new_password_confirm }),
    }),
  changeUsername: (new_username) =>
    request("/api/v1/auth/change-username/", {
      method: "POST",
      body: JSON.stringify({ new_username }),
    }),
  getContacts: () => request("/api/v1/auth/contacts/"),
  saveContact: (username, nickname = "") =>
    request("/api/v1/auth/contacts/save/", {
      method: "POST",
      body: JSON.stringify({ username, nickname }),
    }),
  hideContact: (username, is_hidden = true) =>
    request("/api/v1/auth/contacts/hide/", {
      method: "POST",
      body: JSON.stringify({ username, is_hidden }),
    }),
  removeContact: (username) =>
    request("/api/v1/auth/contacts/remove/", {
      method: "POST",
      body: JSON.stringify({ username }),
    }),
  getFriends: () => request("/api/v1/auth/friends/"),
  addFriend: (username) =>
    request("/api/v1/auth/friends/add/", {
      method: "POST",
      body: JSON.stringify({ username }),
    }),
  removeFriend: (username) =>
    request("/api/v1/auth/friends/remove/", {
      method: "POST",
      body: JSON.stringify({ username }),
    }),
  getPeopleYouMayKnow: (q = "") =>
    request(`/api/v1/auth/people-you-may-know/${q ? `?q=${encodeURIComponent(q)}` : ""}`),

  // Admin Users Management & Control Center APIs
  getAdminUsers: (q = "") =>
    request(`/api/v1/auth/users/${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  updateAdminUser: (id, payload) =>
    request(`/api/v1/auth/users/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteAdminUser: (id) =>
    request(`/api/v1/auth/users/${id}/`, { method: "DELETE" }),
  adminGetOverview: () => request("/api/v1/messages/admin/activity-overview/"),
  adminGetThreads: (type = "all", q = "") =>
    request(`/api/v1/messages/admin/threads/?type=${encodeURIComponent(type)}&q=${encodeURIComponent(q)}`),
  adminGetThreadDetail: (id) => request(`/api/v1/messages/admin/threads/${id}/`),
  adminManageGroup: (id, payload) =>
    request(`/api/v1/messages/admin/groups/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  adminDeleteGroup: (id) =>
    request(`/api/v1/messages/admin/groups/${id}/`, { method: "DELETE" }),
  adminGetAiSessions: (q = "") =>
    request(`/api/v1/chat/admin/sessions/${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  adminGetAiSessionDetail: (publicId) => request(`/api/v1/chat/admin/sessions/${publicId}/`),
  adminGetRecycleBin: () => request("/api/v1/messages/admin/recycle-bin/"),
  adminGetRecycleDetail: (kind, itemId) =>
    request(`/api/v1/messages/admin/recycle-bin/${encodeURIComponent(kind)}/${encodeURIComponent(itemId)}/`),
  adminRestoreRecycle: (kind, itemId) =>
    request(`/api/v1/messages/admin/recycle-bin/${encodeURIComponent(kind)}/${encodeURIComponent(itemId)}/restore/`, {
      method: "POST",
    }),
  adminPurgeRecycle: (kind, itemId) =>
    request(`/api/v1/messages/admin/recycle-bin/${encodeURIComponent(kind)}/${encodeURIComponent(itemId)}/purge/`, {
      method: "DELETE",
    }),

  // Departments & Admin Quizzes
  getDepartments: (institution_type = "") =>
    request(
      `/api/v1/quizzes/departments/${
        institution_type ? `?institution_type=${encodeURIComponent(institution_type)}` : ""
      }`
    ).then(asList),
  adminGetDepartments: () => request("/api/v1/quizzes/admin/departments/"),
  adminCreateDepartment: (payload) =>
    request("/api/v1/quizzes/admin/departments/", { method: "POST", body: JSON.stringify(payload) }),
  adminDeleteDepartment: (id) =>
    request(`/api/v1/quizzes/admin/departments/${id}/`, { method: "DELETE" }),
  adminGetQuizzes: () => request("/api/v1/quizzes/admin/quizzes/"),
  adminCreateQuiz: (payload) =>
    request("/api/v1/quizzes/admin/quizzes/", { method: "POST", body: JSON.stringify(payload) }),
  adminDeleteQuiz: (id) =>
    request(`/api/v1/quizzes/admin/quizzes/${id}/`, { method: "DELETE" }),
  adminGetCourses: () => request("/api/v1/quizzes/admin/courses/"),
  adminCreateCourse: (payload) =>
    request("/api/v1/quizzes/admin/courses/", { method: "POST", body: JSON.stringify(payload) }),
  adminDeleteCourse: (id) =>
    request(`/api/v1/quizzes/admin/courses/${id}/`, { method: "DELETE" }),
  adminGetCourseUnits: () => request("/api/v1/quizzes/admin/units/"),
  adminCreateCourseUnit: (payload) =>
    request("/api/v1/quizzes/admin/units/", { method: "POST", body: JSON.stringify(payload) }),
  adminDeleteCourseUnit: (id) =>
    request(`/api/v1/quizzes/admin/units/${id}/`, { method: "DELETE" }),
  adminGenerateDailyQuizzes: (payload = {}) =>
    request("/api/v1/quizzes/admin/generate-daily/", { method: "POST", body: JSON.stringify(payload) }),
  adminGetQuizActivity: (campus = "all") =>
    request(`/api/v1/quizzes/admin/activity/?campus=${encodeURIComponent(campus)}`),

  // AI Chatbot (requires login; old sessions preserved)
  getChatSessions: () => request("/api/v1/chat/sessions/").then(asList),
  getChatSessionMessages: (publicId) => request(`/api/v1/chat/sessions/${publicId}/messages/`),
  sendChatMessage: (message, sessionId = null) =>
    request("/api/v1/chat/message/", {
      method: "POST",
      body: JSON.stringify(sessionId ? { message, session_id: sessionId } : { message }),
    }),
  renameChatSession: (publicId, title) =>
    request(`/api/v1/chat/sessions/${publicId}/`, { method: "PATCH", body: JSON.stringify({ title }) }),
  deleteChatSession: (publicId) =>
    request(`/api/v1/chat/sessions/${publicId}/`, { method: "DELETE" }),
  sendChatFeedback: (message_id, rating) =>
    request("/api/v1/feedback/", { method: "POST", body: JSON.stringify({ message_id, rating }) }),
  simulateCgpa: (payload) =>
    request("/api/v1/chat/cgpa-simulate/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Smart Escalation & Support Ticketing Portal
  getSupportDepartments: () => request("/api/v1/support/departments/").then(asList),
  getSupportTickets: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.status) qs.set("status", params.status);
    if (params.department) qs.set("department", params.department);
    if (params.q) qs.set("q", params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request(`/api/v1/support/tickets/${suffix}`).then(asList);
  },
  getSupportTicketDetail: (publicId) => request(`/api/v1/support/tickets/${publicId}/`),
  createSupportTicket: (payload) =>
    request("/api/v1/support/tickets/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateSupportTicket: (publicId, payload) =>
    request(`/api/v1/support/tickets/${publicId}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  commentSupportTicket: (publicId, body, internal = false) =>
    request(`/api/v1/support/tickets/${publicId}/comments/`, {
      method: "POST",
      body: JSON.stringify({ body, internal }),
    }),
  flagTicketForFaq: (publicId, question = "") =>
    request(`/api/v1/support/tickets/${publicId}/flag-for-faq/`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }),

  // Departments, Courses, Course Units & AI Daily Quizzes
  getQuizCatalog: (institution_type = "") =>
    request(
      `/api/v1/quizzes/catalog/${
        institution_type ? `?institution_type=${encodeURIComponent(institution_type)}` : ""
      }`
    ),
  generateDailyQuiz: (payload = {}) =>
    request("/api/v1/quizzes/daily/generate/", { method: "POST", body: JSON.stringify(payload) }),
  getQuizzes: (campus = "all", extra = {}) => {
    const params = new URLSearchParams();
    params.set("campus", campus || "all");
    if (extra.department) params.set("department", extra.department);
    if (extra.course_id) params.set("course_id", extra.course_id);
    if (extra.course_unit_id) params.set("course_unit_id", extra.course_unit_id);
    if (extra.institution_type) params.set("institution_type", extra.institution_type);
    if (extra.daily) params.set("daily", "1");
    return request(`/api/v1/quizzes/?${params.toString()}`);
  },
  getQuizDetail: (id) => request(`/api/v1/quizzes/${id}/`),
  submitQuiz: (id, answers, campus, extra = {}) =>
    request(`/api/v1/quizzes/${id}/submit/`, {
      method: "POST",
      body: JSON.stringify({ answers, campus, ...extra }),
    }),
  getMyQuizAttempts: () => request("/api/v1/quizzes/my-attempts/"),
  getQuizLeaderboard: () => request("/api/v1/quizzes/leaderboard/"),
  quizMeFromTopic: (payload) =>
    request("/api/v1/quizzes/quiz-me/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  explainQuizQuestion: (payload) =>
    request("/api/v1/quizzes/explain-question/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getWeakTopics: () => request("/api/v1/quizzes/weak-topics/"),

  // Messenger Threads & Messages
  getThreads: () => request("/api/v1/messages/threads/"),
  startThread: (recipient_username, message, thread_type = "DIRECT") =>
    request("/api/v1/messages/start/", {
      method: "POST",
      body: JSON.stringify({ recipient_username, message, thread_type }),
    }),
  createGroup: (payload) =>
    request("/api/v1/messages/threads/create-group/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getGroupInvites: () => request("/api/v1/messages/group-invites/"),
  respondGroupInvite: (inviteId, action) =>
    request(`/api/v1/messages/group-invites/${inviteId}/respond/`, {
      method: "POST",
      body: JSON.stringify({ action }),
    }),
  getMessages: (threadId) => request(`/api/v1/messages/threads/${threadId}/`),
  sendMessage: (threadId, payload) => {
    if (payload.attachment) {
      const fd = new FormData();
      if (payload.body) fd.append("body", payload.body);
      if (payload.message_type) fd.append("message_type", payload.message_type);
      if (payload.reply_to_id) fd.append("reply_to_id", String(payload.reply_to_id));
      if (payload.metadata) fd.append("metadata", JSON.stringify(payload.metadata));
      fd.append("attachment", payload.attachment);
      return request(`/api/v1/messages/threads/${threadId}/send/`, { method: "POST", body: fd });
    }
    return request(`/api/v1/messages/threads/${threadId}/send/`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  deleteMessage: (messageId, scope = "me") =>
    request(`/api/v1/messages/messages/${messageId}/delete/`, {
      method: "POST",
      body: JSON.stringify({ scope }),
    }),
  toggleReaction: (messageId, emoji) =>
    request(`/api/v1/messages/messages/${messageId}/react/`, {
      method: "POST",
      body: JSON.stringify({ emoji }),
    }),
  togglePinMessage: (messageId) =>
    request(`/api/v1/messages/messages/${messageId}/pin/`, {
      method: "POST",
    }),
  contactUnmaskAction: (peer_username, action) =>
    request("/api/v1/messages/contacts/unmask/", {
      method: "POST",
      body: JSON.stringify({ peer_username, action }),
    }),
  getStudyDiscovery: () => request("/api/v1/messages/study-discovery/"),
  joinGroupThread: (threadId) =>
    request(`/api/v1/messages/threads/${threadId}/join/`, { method: "POST" }),
  getFriendPosts: () => request("/api/v1/messages/friend-posts/"),
  createFriendPost: ({ headline, caption, photos = [], video = null, videoDuration = 0 }) => {
    const fd = new FormData();
    if (headline) fd.append("headline", headline);
    if (caption) fd.append("caption", caption);
    photos.slice(0, 5).forEach((ph) => {
      if (ph) fd.append("photos", ph);
    });
    if (video) {
      fd.append("video", video);
      fd.append("video_duration_seconds", String(videoDuration || 0));
    }
    return request("/api/v1/messages/friend-posts/", { method: "POST", body: fd });
  },
  deleteFriendPost: (postId) =>
    request(`/api/v1/messages/friend-posts/${postId}/`, { method: "DELETE" }),
  commentFriendPost: (postId, { body = "", emoji = "" }) =>
    request(`/api/v1/messages/friend-posts/${postId}/comments/`, {
      method: "POST",
      body: JSON.stringify({ body, emoji }),
    }),
  markRead: (threadId) =>
    request(`/api/v1/messages/threads/${threadId}/mark-read/`, { method: "POST" }),
  updateThreadPrefs: (threadId, prefs) =>
    request(`/api/v1/messages/threads/${threadId}/preferences/`, {
      method: "POST",
      body: JSON.stringify(prefs),
    }),
  deleteThread: (threadId, permanent = false) =>
    request(`/api/v1/messages/threads/${threadId}/delete/${permanent ? "?permanent=true" : ""}`, {
      method: "DELETE",
    }),
  updateThreadSettings: (threadId, payload) =>
    request(`/api/v1/messages/threads/${threadId}/settings/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  toggleStar: (messageId) =>
    request(`/api/v1/messages/messages/${messageId}/star/`, { method: "POST" }),
  votePoll: (messageId, option_index) =>
    request(`/api/v1/messages/messages/${messageId}/vote/`, {
      method: "POST",
      body: JSON.stringify({ option_index }),
    }),
  getStarred: () => request("/api/v1/messages/starred/"),
  getResources: () => request("/api/v1/messages/resources/"),
  getMedia: () => request("/api/v1/messages/media/"),
  searchMessages: (q) => request(`/api/v1/messages/search/?q=${encodeURIComponent(q)}`),

  setTyping: (threadId, is_typing) =>
    request(`/api/v1/messages/threads/${threadId}/typing/`, {
      method: "POST",
      body: JSON.stringify({ is_typing }),
    }),
  getTyping: (threadId) => request(`/api/v1/messages/threads/${threadId}/typing/`),
  getAudioRooms: () => request("/api/v1/messages/audio-rooms/"),
  audioRoomAction: (threadId, action, announce = false) =>
    request(`/api/v1/messages/threads/${threadId}/audio-room/`, {
      method: "POST",
      body: JSON.stringify({ action, announce }),
    }),

  getNotifications: () => request("/api/v1/notifications/").then(asList),
  markNotificationRead: (id) =>
    request(`/api/v1/notifications/${id}/read/`, { method: "POST" }),
  deleteNotification: (id) =>
    request(`/api/v1/notifications/${id}/`, { method: "DELETE" }),
  submitSystemFeedback: (category, message) =>
    request("/api/v1/feedback-review/", {
      method: "POST",
      body: JSON.stringify({ category, message }),
    }),
  developerGetOverview: () => request("/api/v1/developer/overview/"),
  developerGetFeedbacks: () => request("/api/v1/developer/feedbacks/"),
  developerUpdateFeedback: (id, payload) =>
    request(`/api/v1/developer/feedbacks/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  developerGetAdmins: () => request("/api/v1/developer/admins/"),
  developerCreateAdmin: (payload) =>
    request("/api/v1/developer/admins/", { method: "POST", body: JSON.stringify(payload) }),
  developerUpdateAdmin: (id, payload) =>
    request(`/api/v1/developer/admins/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  developerClearCache: () => request("/api/v1/developer/clear-cache/", { method: "POST" }),
  developerUpdateMarquee: (payload) =>
    request("/api/v1/developer/marquee/", { method: "PATCH", body: JSON.stringify(payload) }),
  developerGetRecycle: () => request("/api/v1/developer/recycle-container/"),
  developerPurgeRecycle: (kind, itemId) =>
    request(`/api/v1/developer/recycle-container/${encodeURIComponent(kind)}/${encodeURIComponent(itemId)}/`, {
      method: "DELETE",
    }),
  getSystemAlerts: () => request("/api/v1/notifications/system-alerts/"),
  adminSendNotification: (payload) =>
    request("/api/v1/notifications/admin/send/", { method: "POST", body: JSON.stringify(payload) }),
  adminGetSentAlerts: () => request("/api/v1/notifications/admin/sent/"),

  // Site Appearance & Home Page 6-Image Slideshow + Super Admin Policy/Escalations
  getSiteAppearance: () => request("/api/v1/site-appearance/"),
  adminUpdateSiteAppearance: (payload) =>
    request("/api/v1/site-appearance/", { method: "PATCH", body: JSON.stringify(payload) }),
  adminAddHomeSlide: (payload) => {
    if (payload.image instanceof File) {
      const fd = new FormData();
      fd.append("image", payload.image);
      if (payload.title) fd.append("title", payload.title);
      if (payload.caption) fd.append("caption", payload.caption);
      if (payload.order) fd.append("order", String(payload.order));
      return request("/api/v1/site-appearance/slides/", { method: "POST", body: fd });
    }
    return request("/api/v1/site-appearance/slides/", { method: "POST", body: JSON.stringify(payload) });
  },
  adminDeleteHomeSlide: (id) =>
    request(`/api/v1/site-appearance/slides/${id}/`, { method: "DELETE" }),
  adminCreateUser: (payload) =>
    request("/api/v1/auth/users/create/", { method: "POST", body: JSON.stringify(payload) }),
  adminGetRetentionPolicy: () => request("/api/v1/admin/retention-policy/"),
  adminUpdateRetentionPolicy: (message_retention_days) =>
    request("/api/v1/admin/retention-policy/", {
      method: "PATCH",
      body: JSON.stringify({ message_retention_days }),
    }),
  adminGetEscalations: () => request("/api/v1/admin/escalations/"),
  adminResolveEscalation: (payload) =>
    request("/api/v1/admin/escalations/", { method: "PATCH", body: JSON.stringify(payload) }),

  // Knowledge Admin Workspace APIs
  knowledgeGetRagDocs: (archived = "") =>
    request(`/api/v1/knowledge/rag-documents/${archived !== "" ? `?archived=${archived}` : ""}`),
  knowledgeUploadRagDoc: (payload) => {
    if (payload.file instanceof File) {
      const fd = new FormData();
      fd.append("file", payload.file);
      if (payload.title) fd.append("title", payload.title);
      if (payload.extracted_text) fd.append("extracted_text", payload.extracted_text);
      if (payload.institution_type) fd.append("institution_type", payload.institution_type);
      if (payload.campus) fd.append("campus", payload.campus);
      if (payload.category_name) fd.append("category_name", payload.category_name);
      if (payload.effective_from) fd.append("effective_from", payload.effective_from);
      if (payload.valid_until) fd.append("valid_until", payload.valid_until);
      if (payload.approval_status) fd.append("approval_status", payload.approval_status);
      if (payload.department_scope) fd.append("department_scope", payload.department_scope);
      if (payload.notify_students !== undefined) fd.append("notify_students", payload.notify_students ? "true" : "false");
      return request("/api/v1/knowledge/rag-documents/", { method: "POST", body: fd });
    }
    return request("/api/v1/knowledge/rag-documents/", { method: "POST", body: JSON.stringify(payload) });
  },
  knowledgeReindexAllRagDocs: () =>
    request("/api/v1/knowledge/rag-documents/reindex-all/", { method: "POST" }),
  knowledgeUpdateRagDoc: (id, payload) =>
    request(`/api/v1/knowledge/rag-documents/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  knowledgeArchiveRagDoc: (id) =>
    request(`/api/v1/knowledge/rag-documents/${id}/`, { method: "DELETE" }),
  knowledgeRollbackRagDoc: (id, version = null) =>
    request(`/api/v1/knowledge/rag-documents/${id}/rollback/`, {
      method: "POST",
      body: JSON.stringify(version !== null ? { version } : {}),
    }),
  knowledgeGenerateQuizBank: (docId) =>
    request(`/api/v1/knowledge/rag-documents/${docId}/generate-quiz-bank/`, { method: "POST" }),
  knowledgeGetUnansweredClusters: () => request("/api/v1/knowledge/unanswered-clusters/"),
  knowledgePromoteUnansweredCluster: (payload) =>
    request("/api/v1/knowledge/unanswered-clusters/promote/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  knowledgeSandboxTest: (payload) =>
    request("/api/v1/knowledge/sandbox-test/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  knowledgeGetAnalytics: () => request("/api/v1/knowledge/analytics/"),
  knowledgeGetQuestionBank: () => request("/api/v1/quizzes/knowledge/review-bank/"),
  knowledgeReviewQuestionBank: (id, review_status) =>
    request(`/api/v1/quizzes/knowledge/review-bank/${id}/`, {
      method: "PATCH",
      body: JSON.stringify({ review_status }),
    }),
  knowledgeGetAiConfig: () => request("/api/v1/chatbot/knowledge/ai-config/"),
  knowledgeUpdateAiConfig: (payload) =>
    request("/api/v1/chatbot/knowledge/ai-config/", { method: "PATCH", body: JSON.stringify(payload) }),
  knowledgeGetTelemetry: () => request("/api/v1/chatbot/knowledge/telemetry/"),

  // Staff (Lecturers & Teachers) Workspace APIs
  staffGetCourses: (institution_type = "") =>
    request(
      `/api/v1/quizzes/staff/courses/${
        institution_type ? `?institution_type=${encodeURIComponent(institution_type)}` : ""
      }`
    ),
  staffCreateCourse: (payload) =>
    request("/api/v1/quizzes/staff/courses/", { method: "POST", body: JSON.stringify(payload) }),
  staffGetCourseRoster: (courseId) => request(`/api/v1/quizzes/staff/courses/${courseId}/roster/`),
  staffAddStudentToRoster: (courseId, username) =>
    request(`/api/v1/quizzes/staff/courses/${courseId}/roster/`, {
      method: "POST",
      body: JSON.stringify({ username }),
    }),
  staffRemoveStudentFromRoster: (courseId, username) =>
    request(`/api/v1/quizzes/staff/courses/${courseId}/roster/?username=${encodeURIComponent(username)}`, {
      method: "DELETE",
    }),
  staffGetCourseNotes: (courseId) => request(`/api/v1/quizzes/staff/courses/${courseId}/notes/`),
  staffUploadCourseNote: (courseId, payload) => {
    if (payload.file instanceof File) {
      const fd = new FormData();
      fd.append("file", payload.file);
      if (payload.title) fd.append("title", payload.title);
      if (payload.content) fd.append("content", payload.content);
      return request(`/api/v1/quizzes/staff/courses/${courseId}/notes/`, { method: "POST", body: fd });
    }
    return request(`/api/v1/quizzes/staff/courses/${courseId}/notes/`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  staffGetCourseStruggles: (courseId) => request(`/api/v1/quizzes/staff/courses/${courseId}/struggles/`),
  staffGetQuizzes: (institution_type = "") =>
    request(
      `/api/v1/quizzes/staff/quizzes/${
        institution_type ? `?institution_type=${encodeURIComponent(institution_type)}` : ""
      }`
    ),
  staffCreateQuiz: (payload) =>
    request("/api/v1/quizzes/staff/quizzes/", { method: "POST", body: JSON.stringify(payload) }),
  staffUpdateQuiz: (id, payload) =>
    request(`/api/v1/quizzes/staff/quizzes/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  staffCreateClassChannel: (payload) =>
    request("/api/v1/messages/staff/class-channels/", { method: "POST", body: JSON.stringify(payload) }),

  // Moderator & Student Flag / Report APIs
  flagAiResponse: (message_public_id, category = "HALLUCINATION", details = "") =>
    request("/api/v1/chatbot/flags/", {
      method: "POST",
      body: JSON.stringify({ message_public_id, category, details }),
    }),
  reportMessage: (messageId, reason = "INAPPROPRIATE", details = "") =>
    request(`/api/v1/messages/messages/${messageId}/report/`, {
      method: "POST",
      body: JSON.stringify({ reason, details }),
    }),
  modGetAiFlags: () => request("/api/v1/chatbot/moderation/flags/"),
  modUpdateAiFlag: (id, payload) =>
    request(`/api/v1/chatbot/moderation/flags/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  modGetProctoring: (status = "") =>
    request(`/api/v1/quizzes/moderation/proctoring/${status ? `?status=${encodeURIComponent(status)}` : ""}`),
  modUpdateProctoring: (id, payload) =>
    request(`/api/v1/quizzes/moderation/proctoring/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  modGetMessageReports: () => request("/api/v1/messages/moderation/reports/"),
  modUpdateMessageReport: (id, payload) =>
    request(`/api/v1/messages/moderation/reports/${id}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  modThreadAction: (threadId, action) =>
    request(`/api/v1/messages/moderation/threads/${threadId}/action/`, {
      method: "POST",
      body: JSON.stringify({ action }),
    }),
  modUserAction: (userId, action, hours = 24, reason = "") =>
    request(`/api/v1/auth/moderation/users/${userId}/action/`, {
      method: "POST",
      body: JSON.stringify({ action, hours, reason }),
    }),
  modGetAuditLogs: () => request("/api/v1/auth/moderation/audit-logs/"),
};
