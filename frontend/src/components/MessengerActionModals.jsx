import React, { useEffect, useState } from "react";
import { Eye, EyeOff, MessageSquare, ShieldBan, ShieldCheck, Trash2, UserPlus, X } from "lucide-react";
import { api } from "../api";
import { filterVisiblePeers } from "../utils/userPrivacy";
import { Avatar } from "./Avatar";

export function ChangePasswordModal({ open, onClose, onToast }) {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (newPassword !== confirmPassword) {
      setError("New passwords do not match.");
      return;
    }
    setSaving(true);
    try {
      await api.changePassword(currentPassword, newPassword, confirmPassword);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      onToast?.("Password changed successfully.");
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not change password.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="ku-modal-backdrop" onClick={onClose}>
      <form onSubmit={handleSubmit} className="ku-modal-box" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
          <h3 style={{ margin: 0, fontSize: "16px" }}>Change Password</h3>
          <button type="button" onClick={onClose} className="msg-icon-btn"><X size={18} /></button>
        </div>

        <label className="msg-field-label">Current Password</label>
        <input
          type="password"
          required
          value={currentPassword}
          onChange={(e) => setCurrentPassword(e.target.value)}
          className="msg-field-input"
        />

        <label className="msg-field-label">New Password</label>
        <input
          type="password"
          required
          minLength={8}
          value={newPassword}
          onChange={(e) => setNewPassword(e.target.value)}
          className="msg-field-input"
        />

        <label className="msg-field-label">Confirm New Password</label>
        <input
          type="password"
          required
          minLength={8}
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          className="msg-field-input"
        />

        {error && <p style={{ margin: "6px 0 0", fontSize: "12px", color: "var(--danger)" }}>{error}</p>}

        <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "14px" }}>
          <button type="button" onClick={onClose} className="ku-nav-pill">Cancel</button>
          <button type="submit" disabled={saving} className="ku-btn-primary" style={{ background: "var(--brand-blue)" }}>
            {saving ? "Saving..." : "Update Password"}
          </button>
        </div>
      </form>
    </div>
  );
}

export function ChangeUsernameModal({ open, currentUsername, onClose, onUpdated, onToast }) {
  const [newUsername, setNewUsername] = useState(currentUsername || "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (open) {
      setNewUsername(currentUsername || "");
      setError("");
    }
  }, [open, currentUsername]);

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    const trimmed = newUsername.trim();
    if (!trimmed) return;
    setError("");
    setSaving(true);
    try {
      const res = await api.changeUsername(trimmed);
      if (res?.profile) {
        onUpdated?.(res.profile);
      }
      onToast?.(`Username updated to @${trimmed}`);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not change username.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="ku-modal-backdrop" onClick={onClose}>
      <form onSubmit={handleSubmit} className="ku-modal-box" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
          <h3 style={{ margin: 0, fontSize: "16px" }}>Change Username</h3>
          <button type="button" onClick={onClose} className="msg-icon-btn"><X size={18} /></button>
        </div>

        <p style={{ margin: "0 0 10px", fontSize: "12.5px", color: "var(--text-muted)" }}>
          Current username: <strong>@{currentUsername}</strong>. Use 3 to 30 letters, numbers, dots, dashes, or underscores.
        </p>

        <input
          type="text"
          required
          minLength={3}
          maxLength={30}
          value={newUsername}
          onChange={(e) => setNewUsername(e.target.value)}
          placeholder="New username"
          className="msg-field-input"
        />

        {error && <p style={{ margin: "6px 0 0", fontSize: "12px", color: "var(--danger)" }}>{error}</p>}

        <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "14px" }}>
          <button type="button" onClick={onClose} className="ku-nav-pill">Cancel</button>
          <button type="submit" disabled={saving} className="ku-btn-primary" style={{ background: "var(--brand-blue)" }}>
            {saving ? "Saving..." : "Save Username"}
          </button>
        </div>
      </form>
    </div>
  );
}

export function ContactsModal({
  open,
  initialMode = "add",
  contacts = [],
  currentUser,
  onClose,
  onContactsChanged,
  onStartDirectChat,
  onThreadsRefresh,
  onToast,
}) {
  const [mode, setMode] = useState(initialMode || "add");
  const [query, setQuery] = useState("");
  const [nickname, setNickname] = useState("");
  const [directory, setDirectory] = useState([]);
  const [blocked, setBlocked] = useState([]);
  const [busyUser, setBusyUser] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (open) {
      setMode(initialMode || "add");
      setError("");
    }
  }, [open, initialMode]);

  useEffect(() => {
    if (!open) return;
    api
      .getDirectory(query, "all")
      .then((rows) => setDirectory(filterVisiblePeers(rows, currentUser)))
      .catch(() => setDirectory([]));
    if (mode === "block") {
      api.getBlocked().then(setBlocked).catch(() => setBlocked([]));
    }
  }, [open, query, mode, currentUser]);

  if (!open) return null;

  const visibleContacts = filterVisiblePeers(contacts, currentUser);
  const savedActive = visibleContacts.filter((c) => !c.is_hidden);
  const hiddenList = visibleContacts.filter((c) => c.is_hidden);

  const handleSave = async (username) => {
    setBusyUser(username);
    setError("");
    try {
      await api.saveContact(username, nickname.trim());
      setNickname("");
      await onContactsChanged?.();
      onToast?.(`Saved @${username} to contacts`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save contact.");
    } finally {
      setBusyUser("");
    }
  };

  const handleRemove = async (username) => {
    setBusyUser(username);
    try {
      await api.removeContact(username);
      await onContactsChanged?.();
      onToast?.(`Removed @${username} from contacts`);
    } finally {
      setBusyUser("");
    }
  };

  const handleHide = async (username, hide) => {
    setBusyUser(username);
    try {
      await api.hideContact(username, hide);
      await onContactsChanged?.();
      onToast?.(hide ? `Hidden @${username}` : `Unhidden @${username}`);
    } finally {
      setBusyUser("");
    }
  };

  const handleBlock = async (username) => {
    setBusyUser(username);
    try {
      await api.blockUser(username);
      const nextBlocked = await api.getBlocked();
      setBlocked(nextBlocked);
      await onThreadsRefresh?.();
      onToast?.(`Blocked @${username}`);
    } finally {
      setBusyUser("");
    }
  };

  const handleUnblock = async (username) => {
    setBusyUser(username);
    try {
      await api.unblockUser(username);
      setBlocked((prev) => prev.filter((b) => b.username !== username));
      onToast?.(`Unblocked @${username}`);
    } finally {
      setBusyUser("");
    }
  };

  return (
    <div className="ku-modal-backdrop" onClick={onClose}>
      <div className="ku-modal-box" style={{ maxWidth: "520px", maxHeight: "88vh", display: "flex", flexDirection: "column" }} onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "10px" }}>
          <h3 style={{ margin: 0, fontSize: "16px" }}>Contacts &amp; Safety</h3>
          <button type="button" onClick={onClose} className="msg-icon-btn"><X size={18} /></button>
        </div>

        <div style={{ display: "flex", gap: "6px", marginBottom: "12px", flexWrap: "wrap" }}>
          <button
            type="button"
            onClick={() => setMode("add")}
            className={`ku-nav-pill ${mode === "add" ? "active" : ""}`}
            style={{ border: "1px solid var(--border-color)" }}
          >
            <UserPlus size={14} /> Add / Save Contact
          </button>
          <button
            type="button"
            onClick={() => setMode("hide")}
            className={`ku-nav-pill ${mode === "hide" ? "active" : ""}`}
            style={{ border: "1px solid var(--border-color)" }}
          >
            <EyeOff size={14} /> Hide Contact
          </button>
          <button
            type="button"
            onClick={() => setMode("block")}
            className={`ku-nav-pill ${mode === "block" ? "active" : ""}`}
            style={{ border: "1px solid var(--border-color)" }}
          >
            <ShieldBan size={14} /> Block
          </button>
        </div>

        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search registered students by name or username..."
          className="msg-field-input"
        />

        {mode === "add" && (
          <input
            type="text"
            value={nickname}
            onChange={(e) => setNickname(e.target.value)}
            placeholder="Optional nickname when saving contact"
            className="msg-field-input"
          />
        )}

        {error && <p style={{ margin: "0 0 8px", fontSize: "12px", color: "var(--danger)" }}>{error}</p>}

        <div style={{ overflowY: "auto", flex: 1, paddingRight: "2px" }}>
          {mode === "add" && (
            <>
              <div className="msg-modal-subhead">Saved Contacts ({savedActive.length})</div>
              {savedActive.length === 0 ? (
                <p className="msg-muted-note">No saved contacts yet.</p>
              ) : (
                savedActive.map((c) => (
                  <div key={c.id} className="msg-contact-row">
                    <div style={{ display: "flex", alignItems: "center", gap: "8px", minWidth: 0 }}>
                      <Avatar name={c.display_name} url={c.avatar_url} color={c.avatar_color} size="sm" status={c.availability_status} showStatus />
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontWeight: 700, fontSize: "13px" }}>{c.nickname || c.display_name}</div>
                        <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>@{c.username}</div>
                      </div>
                    </div>
                    <div style={{ display: "flex", gap: "6px" }}>
                      <button
                        type="button"
                        onClick={() => {
                          onStartDirectChat?.(c.username);
                          onClose();
                        }}
                        className="msg-icon-btn"
                        title="Chat"
                      >
                        <MessageSquare size={15} color="#4b6bfb" />
                      </button>
                      <button
                        type="button"
                        disabled={busyUser === c.username}
                        onClick={() => handleRemove(c.username)}
                        className="msg-icon-btn"
                        title="Remove contact"
                        style={{ color: "var(--danger)" }}
                      >
                        <Trash2 size={15} />
                      </button>
                    </div>
                  </div>
                ))
              )}

              <div className="msg-modal-subhead" style={{ marginTop: "12px" }}>Registered Students</div>
              {directory.length === 0 ? (
                <p className="msg-muted-note">No matching students found.</p>
              ) : (
                directory.map((u) => {
                  const isSaved = contacts.some((c) => c.username === u.username && !c.is_hidden);
                  return (
                    <div key={u.id} className="msg-contact-row">
                      <div style={{ display: "flex", alignItems: "center", gap: "8px", minWidth: 0 }}>
                        <Avatar name={u.display_name} url={u.avatar_url} color={u.avatar_color} size="sm" />
                        <div style={{ minWidth: 0 }}>
                          <div style={{ fontWeight: 700, fontSize: "13px" }}>{u.display_name}</div>
                          <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>@{u.username}</div>
                        </div>
                      </div>
                      <button
                        type="button"
                        disabled={busyUser === u.username || isSaved}
                        onClick={() => handleSave(u.username)}
                        className="ku-nav-pill"
                        style={{ border: "1px solid var(--border-color)", fontSize: "12px", padding: "5px 10px" }}
                      >
                        {isSaved ? "Saved" : "Save"}
                      </button>
                    </div>
                  );
                })
              )}
            </>
          )}

          {mode === "hide" && (
            <>
              <div className="msg-modal-subhead">Hidden Contacts ({hiddenList.length})</div>
              {hiddenList.length === 0 ? (
                <p className="msg-muted-note">No hidden contacts.</p>
              ) : (
                hiddenList.map((c) => (
                  <div key={c.id} className="msg-contact-row">
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "13px" }}>{c.display_name}</div>
                      <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>@{c.username}</div>
                    </div>
                    <button
                      type="button"
                      disabled={busyUser === c.username}
                      onClick={() => handleHide(c.username, false)}
                      className="ku-nav-pill"
                      style={{ border: "1px solid var(--border-color)", fontSize: "12px", padding: "5px 10px" }}
                    >
                      <Eye size={13} /> Unhide
                    </button>
                  </div>
                ))
              )}

              <div className="msg-modal-subhead" style={{ marginTop: "12px" }}>Hide a Contact</div>
              {directory.map((u) => {
                const isHidden = hiddenList.some((h) => h.username === u.username);
                if (isHidden) return null;
                return (
                  <div key={u.id} className="msg-contact-row">
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "13px" }}>{u.display_name}</div>
                      <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>@{u.username}</div>
                    </div>
                    <button
                      type="button"
                      disabled={busyUser === u.username}
                      onClick={() => handleHide(u.username, true)}
                      className="ku-nav-pill"
                      style={{ border: "1px solid var(--border-color)", fontSize: "12px", padding: "5px 10px" }}
                    >
                      <EyeOff size={13} /> Hide
                    </button>
                  </div>
                );
              })}
            </>
          )}

          {mode === "block" && (
            <>
              <div className="msg-modal-subhead">Blocked Accounts ({blocked.length})</div>
              {blocked.length === 0 ? (
                <p className="msg-muted-note">You have not blocked anyone.</p>
              ) : (
                blocked.map((b) => (
                  <div key={b.id} className="msg-contact-row">
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "13px" }}>{b.display_name}</div>
                      <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>@{b.username}</div>
                    </div>
                    <button
                      type="button"
                      disabled={busyUser === b.username}
                      onClick={() => handleUnblock(b.username)}
                      className="ku-nav-pill"
                      style={{ border: "1px solid var(--border-color)", fontSize: "12px", padding: "5px 10px" }}
                    >
                      <ShieldCheck size={13} /> Unblock
                    </button>
                  </div>
                ))
              )}

              <div className="msg-modal-subhead" style={{ marginTop: "12px" }}>Block a Student</div>
              {directory.map((u) => (
                <div key={u.id} className="msg-contact-row">
                  <div>
                    <div style={{ fontWeight: 700, fontSize: "13px" }}>{u.display_name}</div>
                    <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>@{u.username}</div>
                  </div>
                  <button
                    type="button"
                    disabled={busyUser === u.username}
                    onClick={() => handleBlock(u.username)}
                    className="ku-nav-pill"
                    style={{ border: "1px solid #fca5a5", color: "#dc2626", fontSize: "12px", padding: "5px 10px" }}
                  >
                    <ShieldBan size={13} /> Block
                  </button>
                </div>
              ))}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
