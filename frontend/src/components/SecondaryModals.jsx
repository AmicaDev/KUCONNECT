import React, { useEffect, useState } from "react";
import { Check, Download, Search, Star, UserCheck, UserPlus, X } from "lucide-react";
import { api } from "../api";
import { downloadImageWithLogo } from "../utils/imageDownload";
import { filterVisiblePeers } from "../utils/userPrivacy";
import { Avatar } from "./Avatar";

export function NewChatModal({ open, currentUser, onClose, onStartChat }) {
  const [query, setQuery] = useState("");
  const [users, setUsers] = useState([]);
  const [selectedUser, setSelectedUser] = useState(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    api
      .getDirectory(query, "all")
      .then((rows) => setUsers(filterVisiblePeers(rows, currentUser)))
      .catch(() => setUsers([]));
  }, [open, query, currentUser]);

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!selectedUser || !message.trim()) return;
    setError("");
    try {
      await onStartChat(selectedUser.username, message.trim());
      setSelectedUser(null);
      setMessage("");
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start conversation.");
    }
  };

  return (
    <div className="ku-modal-backdrop">
      <div className="ku-modal-box">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
          <h3 style={{ margin: 0, fontSize: "16px" }}>New Conversation</h3>
          <button type="button" onClick={onClose} className="msg-icon-btn"><X size={18} /></button>
        </div>

        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search registered students by name or programme..."
          style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}
        />

        <div style={{ maxHeight: "190px", overflowY: "auto", marginTop: "10px" }}>
          {users.length === 0 ? (
            <p style={{ textAlign: "center", padding: "20px", fontSize: "12.5px", color: "var(--text-muted)" }}>
              No registered students found matching your search.
            </p>
          ) : (
            users.map((u) => (
              <button
                key={u.id}
                type="button"
                onClick={() => setSelectedUser(u)}
                style={{
                  width: "100%",
                  display: "flex",
                  alignItems: "center",
                  gap: "10px",
                  padding: "8px 10px",
                  borderRadius: "10px",
                  border: selectedUser?.id === u.id ? "1px solid var(--brand-blue)" : "1px solid transparent",
                  background: selectedUser?.id === u.id ? "rgba(75,107,251,0.08)" : "transparent",
                  textAlign: "left",
                }}
              >
                <Avatar name={u.display_name} url={u.avatar_url} color={u.avatar_color} size="sm" status={u.availability_status} showStatus />
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontWeight: 700, fontSize: "13px" }}>{u.display_name}</div>
                  <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                    @{u.username} {u.programme ? `· ${u.programme}` : ""} {u.email_masked ? `· ${u.email_masked}` : ""}
                  </div>
                </div>
              </button>
            ))
          )}
        </div>

        {selectedUser && (
          <form onSubmit={handleSubmit} style={{ marginTop: "12px", borderTop: "1px solid var(--border-color)", paddingTop: "12px" }}>
            <textarea
              required
              rows={2}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder={`Write a message to ${selectedUser.display_name}...`}
              style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}
            />
            {error && <p style={{ color: "var(--danger)", fontSize: "12px" }}>{error}</p>}
            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "10px" }}>
              <button type="button" onClick={onClose} className="ku-nav-pill">Cancel</button>
              <button type="submit" className="ku-btn-primary" style={{ background: "var(--brand-blue)" }}>Send Message</button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}

const GROUP_REASONS = ["Web Programming", "Hackathon", "Database Project", "Revision Circle", "Research","Class discussion"];

export function NewGroupModal({ open, currentUser, onClose, onCreateGroup }) {
  const [title, setTitle] = useState("");
  const [reason, setReason] = useState("Web Programming");
  const [description, setDescription] = useState("");
  const [memberQuery, setMemberQuery] = useState("");
  const [campusFilter, setCampusFilter] = useState("");
  const [courseFilter, setCourseFilter] = useState("");
  const [deptFilter, setDeptFilter] = useState("");
  const [yearFilter, setYearFilter] = useState("");
  const [users, setUsers] = useState([]);
  const [selected, setSelected] = useState([]);

  useEffect(() => {
    if (!open) return;
    api
      .getDirectory(memberQuery, "all", "", {
        campus: campusFilter,
        course: courseFilter,
        department: deptFilter,
        year: yearFilter,
      })
      .then((rows) => setUsers(filterVisiblePeers(rows, currentUser)))
      .catch(() => setUsers([]));
  }, [open, memberQuery, campusFilter, courseFilter, deptFilter, yearFilter, currentUser]);

  if (!open) return null;

  const toggleUser = (username) => {
    setSelected((prev) => (prev.includes(username) ? prev.filter((u) => u !== username) : [...prev, username]));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!title.trim()) return;
    await onCreateGroup({
      title: title.trim(),
      reason: reason.trim(),
      description: description.trim(),
      thread_type: "GROUP",
      participants: selected,
    });
    setTitle("");
    setReason("Web Programming");
    setDescription("");
    setMemberQuery("");
    setSelected([]);
    onClose();
  };

  return (
    <div className="ku-modal-backdrop" onClick={onClose}>
      <form onSubmit={handleSubmit} className="ku-modal-box" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
          <h3 style={{ margin: 0, fontSize: "16px" }}>Create Group Chat</h3>
          <button type="button" onClick={onClose} className="msg-icon-btn"><X size={18} /></button>
        </div>

        <input
          type="text"
          required
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Group name (e.g., Web Programming Squad)"
          style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", marginBottom: "8px", background: "var(--bg-input)" }}
        />

        <div style={{ fontSize: "11.5px", fontWeight: 700, color: "var(--text-muted)", marginBottom: "5px" }}>
          Group Purpose / Reason
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "5px", marginBottom: "8px" }}>
          {GROUP_REASONS.map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => setReason(r)}
              className={`ku-nav-pill ${reason === r ? "active" : ""}`}
              style={{ border: "1px solid var(--border-color)", fontSize: "11.5px", padding: "4px 9px" }}
            >
              {r}
            </button>
          ))}
        </div>
        <input
          type="text"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          placeholder="Reason (e.g., Web Programming, Hackathon, Assignment...)"
          style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", marginBottom: "8px", background: "var(--bg-input)" }}
        />

        <input
          type="text"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Description (optional)"
          style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", marginBottom: "8px", background: "var(--bg-input)" }}
        />

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "6px" }}>
          <span style={{ fontSize: "12px", fontWeight: 700 }}>
            Mark Members to Invite ({selected.length} marked)
          </span>
          {selected.length > 0 && (
            <button
              type="button"
              onClick={() => setSelected([])}
              style={{ border: "none", background: "transparent", color: "var(--danger)", fontSize: "11.5px", fontWeight: 700 }}
            >
              Clear all
            </button>
          )}
        </div>

        {selected.length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: "5px", marginBottom: "8px" }}>
            {selected.map((uname) => (
              <span
                key={uname}
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: "5px",
                  padding: "3px 8px",
                  borderRadius: "999px",
                  background: "rgba(16, 185, 129, 0.16)",
                  color: "#059669",
                  fontSize: "11.5px",
                  fontWeight: 700,
                }}
              >
                @{uname}
                <button
                  type="button"
                  onClick={() => toggleUser(uname)}
                  style={{ border: "none", background: "transparent", padding: 0, color: "inherit", fontWeight: 800 }}
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        )}

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "6px", marginBottom: "8px" }}>
          <select value={campusFilter} onChange={(e) => setCampusFilter(e.target.value)} className="msg-field-input" style={{ margin: 0, padding: "6px 8px", fontSize: "12px" }}>
            <option value="">All Campuses</option>
            <option value="Ggaba">Ggaba</option>
            <option value="Luwero">Luwero</option>
            <option value="Jinja">Jinja</option>
            <option value="Masaka">Masaka</option>
            <option value="Mutundwe">Mutundwe</option>
          </select>
          <select value={yearFilter} onChange={(e) => setYearFilter(e.target.value)} className="msg-field-input" style={{ margin: 0, padding: "6px 8px", fontSize: "12px" }}>
            <option value="">All Years</option>
            <option value="1">Year 1</option>
            <option value="2">Year 2</option>
            <option value="3">Year 3</option>
            <option value="4">Year 4</option>
          </select>
          <input
            type="text"
            value={deptFilter}
            onChange={(e) => setDeptFilter(e.target.value)}
            placeholder="Filter department..."
            className="msg-field-input"
            style={{ margin: 0, padding: "6px 8px", fontSize: "12px" }}
          />
          <input
            type="text"
            value={courseFilter}
            onChange={(e) => setCourseFilter(e.target.value)}
            placeholder="Filter course..."
            className="msg-field-input"
            style={{ margin: 0, padding: "6px 8px", fontSize: "12px" }}
          />
        </div>

        <div className="msg-search-input-wrap" style={{ marginBottom: "8px" }}>
          <Search size={14} color="#64748b" />
          <input
            type="text"
            value={memberQuery}
            onChange={(e) => setMemberQuery(e.target.value)}
            placeholder="Search all registered students or lecturers..."
          />
        </div>

        <div style={{ maxHeight: "155px", overflowY: "auto", border: "1px solid var(--border-color)", borderRadius: "10px", padding: "6px", marginBottom: "10px" }}>
          {users.length === 0 ? (
            <p style={{ textAlign: "center", fontSize: "12px", color: "var(--text-muted)" }}>No matching registered users found.</p>
          ) : (
            users.map((u) => {
              const isMarked = selected.includes(u.username);
              return (
                <label
                  key={u.id}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: "8px",
                    padding: "6px 8px",
                    borderRadius: "8px",
                    marginBottom: "2px",
                    fontSize: "12.5px",
                    cursor: "pointer",
                    background: isMarked ? "rgba(16, 185, 129, 0.12)" : "transparent",
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: "8px", minWidth: 0 }}>
                    <input type="checkbox" checked={isMarked} onChange={() => toggleUser(u.username)} />
                    <Avatar name={u.display_name || u.username} url={u.avatar_url} color={u.avatar_color} size="sm" />
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontWeight: 600, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{u.display_name}</div>
                      <div style={{ fontSize: "11px", color: "var(--text-muted)" }}>@{u.username}</div>
                    </div>
                  </div>
                  {isMarked && <Check size={14} color="#10b981" />}
                </label>
              );
            })
          )}
        </div>

        <p style={{ margin: "0 0 10px", fontSize: "11.5px", color: "var(--text-muted)" }}>
          Marked members receive a group request to accept. Type <code>@kuconnectai</code> inside the group to ask AI.
        </p>

        <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
          <button type="button" onClick={onClose} className="ku-nav-pill">Cancel</button>
          <button type="submit" className="ku-btn-primary" style={{ background: "var(--brand-blue)" }}>
            {selected.length > 0 ? `Create Group (${selected.length} marked)` : "Create Group"}
          </button>
        </div>
      </form>
    </div>
  );
}

export function ThreadSettingsModal({ open, thread, currentUser, onClose, onSaved }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [addUsername, setAddUsername] = useState("");

  useEffect(() => {
    if (thread) {
      setTitle(thread.title || "");
      setDescription(thread.description || "");
    }
  }, [thread]);

  if (!open || !thread) return null;

  const handleSave = async (e) => {
    e.preventDefault();
    const updated = await api.updateThreadSettings(thread.id, {
      title,
      description,
      add_username: addUsername.trim() || undefined,
    });
    setAddUsername("");
    onSaved(updated);
    onClose();
  };

  const handleRemoveMember = async (username) => {
    const updated = await api.updateThreadSettings(thread.id, { remove_username: username });
    onSaved(updated);
  };

  return (
    <div className="ku-modal-backdrop">
      <form onSubmit={handleSave} className="ku-modal-box">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
          <h3 style={{ margin: 0, fontSize: "16px" }}>Group / Thread Settings</h3>
          <button type="button" onClick={onClose} className="msg-icon-btn"><X size={18} /></button>
        </div>

        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Thread name"
          style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", marginBottom: "8px", background: "var(--bg-input)" }}
        />
        <input
          type="text"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Description"
          style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", marginBottom: "8px", background: "var(--bg-input)" }}
        />
        <input
          type="text"
          value={addUsername}
          onChange={(e) => setAddUsername(e.target.value)}
          placeholder="Invite member by username (requires acceptance)"
          style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", marginBottom: "10px", background: "var(--bg-input)" }}
        />

        {thread.pending_invites?.length > 0 && (
          <div style={{ marginBottom: "10px", padding: "8px", borderRadius: "10px", background: "var(--bg-input)", fontSize: "12px" }}>
            <div style={{ fontWeight: 700, marginBottom: "4px" }}>Pending Invitations</div>
            {thread.pending_invites.map((inv) => (
              <div key={inv.id} style={{ color: "var(--text-muted)" }}>
                {inv.display_name} (@{inv.username}) — Pending acceptance
              </div>
            ))}
          </div>
        )}

        <div style={{ maxHeight: "130px", overflowY: "auto", marginBottom: "12px" }}>
          {filterVisiblePeers(thread.participants_list, currentUser).map((p) => (
            <div key={p.username} style={{ display: "flex", justifyContent: "space-between", padding: "6px 8px", fontSize: "12.5px", borderBottom: "1px solid var(--border-color)" }}>
              <span>{p.display_name} (@{p.username}){p.email_masked ? ` · ${p.email_masked}` : ""}</span>
              {p.id !== thread.created_by && (
                <button type="button" onClick={() => handleRemoveMember(p.username)} style={{ background: "transparent", border: "none", color: "var(--danger)" }}>
                  Remove
                </button>
              )}
            </div>
          ))}
        </div>

        <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
          <button type="button" onClick={onClose} className="ku-nav-pill">Cancel</button>
          <button type="submit" className="ku-btn-primary" style={{ background: "var(--brand-blue)" }}>Save Changes</button>
        </div>
      </form>
    </div>
  );
}

export function GlobalSearchModal({ open, onClose, onJumpToThread }) {
  const [q, setQ] = useState("");
  const [results, setResults] = useState([]);

  useEffect(() => {
    if (!open || q.trim().length < 2) {
      setResults([]);
      return;
    }
    const timer = setTimeout(() => {
      api.searchMessages(q.trim()).then(setResults).catch(() => setResults([]));
    }, 250);
    return () => clearTimeout(timer);
  }, [open, q]);

  if (!open) return null;

  return (
    <div className="ku-modal-backdrop" style={{ alignItems: "flex-start", paddingTop: "64px" }}>
      <div className="ku-modal-box">
        <div style={{ display: "flex", alignItems: "center", gap: "8px", borderBottom: "1px solid var(--border-color)", paddingBottom: "10px" }}>
          <Search size={16} color="#64748b" />
          <input
            type="text"
            autoFocus
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search messages, student names, files..."
            style={{ flex: 1, border: "none", background: "transparent", outline: "none", fontSize: "14px" }}
          />
          <button type="button" onClick={onClose} className="msg-icon-btn"><X size={16} /></button>
        </div>
        <div style={{ maxHeight: "280px", overflowY: "auto", marginTop: "10px" }}>
          {results.length === 0 ? (
            <p style={{ textAlign: "center", padding: "24px", fontSize: "12.5px", color: "var(--text-muted)" }}>
              {q.trim().length < 2 ? "Type at least 2 characters to search." : "No matching messages found."}
            </p>
          ) : (
            results.map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => {
                  onJumpToThread(m.thread);
                  onClose();
                }}
                style={{ width: "100%", textAlign: "left", padding: "10px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "transparent", marginBottom: "6px" }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: "12px", fontWeight: 700 }}>
                  <span>{m.sender_name}</span>
                  <span style={{ color: "var(--text-muted)" }}>{new Date(m.created_at).toLocaleDateString()}</span>
                </div>
                <p style={{ margin: "4px 0 0", fontSize: "12.5px", color: "var(--text-secondary)" }}>{m.body || m.attachment_name}</p>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
}

export function SectionPanel({ section, currentUser, onJumpToThread, onStartDirectChat, onSaveContact, onAddFriend }) {
  const [items, setItems] = useState([]);
  const [classmates, setClassmates] = useState([]);
  const [friends, setFriends] = useState([]);
  const [people, setPeople] = useState([]);
  const [discovery, setDiscovery] = useState({ matched_peers: [], matched_groups: [] });
  const [joiningId, setJoiningId] = useState(null);

  useEffect(() => {
    if (section === "media") api.getMedia().then(setItems).catch(() => {});
    if (section === "starred") api.getStarred().then(setItems).catch(() => {});
    if (section === "classmates") {
      api.getDirectory("", "classmates").then((rows) => setClassmates(filterVisiblePeers(rows, currentUser))).catch(() => {});
      api
        .getStudyDiscovery()
        .then((d) =>
          setDiscovery({
            matched_peers: filterVisiblePeers(d?.matched_peers, currentUser),
            matched_groups: d?.matched_groups || [],
          })
        )
        .catch(() => {});
    }
    if (section === "friends") {
      api.getFriends().then((rows) => setFriends(filterVisiblePeers(rows, currentUser))).catch(() => {});
      api.getPeopleYouMayKnow().then((rows) => setPeople(filterVisiblePeers(rows, currentUser))).catch(() => {});
      api
        .getStudyDiscovery()
        .then((d) =>
          setDiscovery({
            matched_peers: filterVisiblePeers(d?.matched_peers, currentUser),
            matched_groups: d?.matched_groups || [],
          })
        )
        .catch(() => {});
    }
  }, [section, currentUser]);

  if (section === "starred" || section === "media") {
    return (
      <div className="ku-container" style={{ overflowY: "auto", flex: 1 }}>
        <h2 style={{ margin: "0 0 16px" }}>
          {section === "media" ? "Media & Image Library" : "Starred / Pinned Messages"}
        </h2>
        {items.length === 0 ? (
          <p style={{ color: "var(--text-muted)", fontSize: "14px" }}>Nothing saved here yet.</p>
        ) : section === "media" ? (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))", gap: "12px" }}>
            {items.map((m) => (
              <div key={m.id} className="ku-card" style={{ padding: 0, overflow: "hidden" }}>
                <a href={m.attachment_url} target="_blank" rel="noreferrer" style={{ display: "block" }}>
                  <img src={m.attachment_url} alt={m.attachment_name} style={{ width: "100%", height: "140px", objectFit: "cover", display: "block" }} />
                </a>
                <div style={{ padding: "8px", display: "flex", alignItems: "center", justifyContent: "space-between", gap: "6px" }}>
                  <span style={{ fontSize: "11.5px", color: "var(--text-muted)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {m.sender_name}
                  </span>
                  <button
                    type="button"
                    onClick={() => downloadImageWithLogo(m.attachment_url, m.attachment_name || "kuconnect-media.png")}
                    className="msg-icon-btn"
                    title="Download with KU logo"
                    style={{ width: "26px", height: "26px", flexShrink: 0 }}
                  >
                    <Download size={13} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : (
          items.map((m) => (
            <div key={m.id} onClick={() => onJumpToThread(m.thread)} className="ku-card" style={{ marginBottom: "10px", cursor: "pointer" }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: "12px", fontWeight: 700 }}>
                <span><Star size={13} color="#f59e0b" /> {m.sender_name}</span>
                <span style={{ color: "var(--text-muted)" }}>{new Date(m.created_at).toLocaleString()}</span>
              </div>
              <p style={{ margin: "6px 0 0", fontSize: "13.5px" }}>{m.body || m.attachment_name}</p>
            </div>
          ))
        )}
      </div>
    );
  }

  if (section === "friends") {
    return (
      <div className="ku-container" style={{ overflowY: "auto", flex: 1 }}>
        <h2 style={{ margin: "0 0 12px" }}>Friends ({friends.length})</h2>
        {friends.length === 0 ? (
          <p style={{ color: "var(--text-muted)", fontSize: "13.5px", marginBottom: "20px" }}>
            No friends added yet. Add students you know below to start chatting.
          </p>
        ) : (
          <div className="ku-quiz-grid" style={{ marginBottom: "24px" }}>
            {friends.map((f) => (
              <div key={f.id} className="ku-card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                  <Avatar name={f.display_name} url={f.avatar_url} color={f.avatar_color} size="md" status={f.availability_status} showStatus />
                  <div>
                    <div style={{ fontWeight: 700, fontSize: "14px" }}>{f.display_name}</div>
                    <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                      {f.university || "Student"} {f.department ? `· ${f.department}` : ""} {f.email_masked ? `· ${f.email_masked}` : ""}
                    </div>
                  </div>
                </div>
                <button type="button" onClick={() => onStartDirectChat(f.username)} className="msg-icon-btn" title="Start Chat">
                  <UserPlus size={16} color="#4b6bfb" />
                </button>
              </div>
            ))}
          </div>
        )}

        <h3 style={{ margin: "0 0 12px", fontSize: "16px" }}>People You May Know</h3>
        <div className="ku-quiz-grid">
          {people
            .filter((p) => !p.is_friend)
            .map((p) => (
              <div key={p.id} className="ku-card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                  <Avatar name={p.display_name} url={p.avatar_url} color={p.avatar_color} size="md" status={p.availability_status} showStatus />
                  <div>
                    <div style={{ fontWeight: 700, fontSize: "14px" }}>{p.display_name}</div>
                    <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                      {p.university || "Student"} {p.department ? `· ${p.department}` : ""} {p.email_masked ? `· ${p.email_masked}` : ""}
                    </div>
                  </div>
                </div>
                <div style={{ display: "flex", gap: "6px" }}>
                  <button
                    type="button"
                    onClick={async () => {
                      await onAddFriend?.(p.username);
                      setFriends((prev) => [...prev, { ...p, is_friend: true }]);
                      setPeople((prev) => prev.map((x) => (x.username === p.username ? { ...x, is_friend: true } : x)));
                    }}
                    className="ku-nav-pill"
                    style={{ border: "1px solid var(--border-color)", fontSize: "12px", padding: "5px 9px" }}
                  >
                    <Check size={13} /> Add Friend
                  </button>
                  <button type="button" onClick={() => onStartDirectChat(p.username)} className="msg-icon-btn" title="Message">
                    <UserPlus size={16} color="#4b6bfb" />
                  </button>
                </div>
              </div>
            ))}
        </div>
      </div>
    );
  }

  if (section === "classmates") {
    return (
      <div className="ku-container" style={{ overflowY: "auto", flex: 1 }}>
        <h2 style={{ margin: "0 0 6px" }}>Classmates &amp; Study Discovery</h2>
        <p style={{ margin: "0 0 16px", fontSize: "13px", color: "var(--text-muted)" }}>
          Verified course study groups and students matched to your programme, department, and campus.
        </p>

        {discovery.matched_groups?.length > 0 && (
          <div style={{ marginBottom: "22px" }}>
            <h3 style={{ margin: "0 0 10px", fontSize: "15.5px" }}>Recommended Course Study Groups</h3>
            <div className="ku-quiz-grid">
              {discovery.matched_groups.map((g) => (
                <div key={g.id} className="ku-card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "10px" }}>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontWeight: 700, fontSize: "14px" }}>{g.title}</div>
                    <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                      {g.course_code ? `${g.course_code} · ` : ""}{g.member_count} members{g.reason ? ` · ${g.reason}` : ""}
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={joiningId === g.id}
                    onClick={async () => {
                      setJoiningId(g.id);
                      try {
                        const res = await api.joinGroupThread(g.id);
                        setDiscovery((prev) => ({
                          ...prev,
                          matched_groups: prev.matched_groups.filter((x) => x.id !== g.id),
                        }));
                        if (res?.thread_id) onJumpToThread?.(res.thread_id);
                      } finally {
                        setJoiningId(null);
                      }
                    }}
                    className="ku-btn-primary"
                    style={{ padding: "6px 12px", fontSize: "12px", flexShrink: 0 }}
                  >
                    {joiningId === g.id ? "Joining..." : "Join Group"}
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        <h3 style={{ margin: "0 0 10px", fontSize: "15.5px" }}>Course-Matched Study Partners</h3>
        {(discovery.matched_peers?.length > 0 ? discovery.matched_peers : classmates).length === 0 ? (
          <p style={{ color: "var(--text-muted)" }}>No registered classmates found yet.</p>
        ) : (
          <div className="ku-quiz-grid">
            {(discovery.matched_peers?.length > 0 ? discovery.matched_peers : classmates).map((c) => (
              <div key={c.id} className="ku-card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                  <Avatar name={c.display_name} url={c.avatar_url} color={c.avatar_color} size="md" status={c.availability_status} showStatus />
                  <div>
                    <div style={{ fontWeight: 700, fontSize: "14px" }}>{c.display_name}</div>
                    <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                      {c.programme || c.department || `@${c.username}`}
                    </div>
                    {Array.isArray(c.match_reasons) && c.match_reasons.length > 0 && (
                      <div style={{ display: "flex", gap: "4px", flexWrap: "wrap", marginTop: "4px" }}>
                        {c.match_reasons.map((r) => (
                          <span
                            key={r}
                            style={{
                              fontSize: "10px",
                              fontWeight: 700,
                              padding: "1px 6px",
                              borderRadius: "999px",
                              background: "rgba(13, 148, 136, 0.14)",
                              color: "#0d9488",
                            }}
                          >
                            {r}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
                <div style={{ display: "flex", gap: "4px" }}>
                  {onSaveContact && (
                    <button type="button" onClick={() => onSaveContact(c.username)} className="msg-icon-btn" title="Save to Contacts">
                      <UserCheck size={16} color="#10b981" />
                    </button>
                  )}
                  <button type="button" onClick={() => onStartDirectChat(c.username)} className="msg-icon-btn" title="Message">
                    <UserPlus size={16} color="#4b6bfb" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  return null;
}
