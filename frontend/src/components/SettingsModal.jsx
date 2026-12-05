import React, { useEffect, useState } from "react";
import {
  Bell,
  Camera,
  Headphones,
  LogOut,
  Monitor,
  Moon,
  Palette,
  ShieldAlert,
  Sun,
  Trash2,
  User,
  X,
} from "lucide-react";
import { api } from "../api";
import { Avatar } from "./Avatar";
import { FONT_SIZE_OPTIONS, FONT_STYLE_OPTIONS } from "../utils/chatAppearance";

export function SettingsModal({
  open,
  initialTab,
  profile,
  prefs,
  onClose,
  onUpdatePrefs,
  onUpdateProfile,
  onProfileRefreshed,
  onLogoutConfirmed,
  onAccountDeleted,
}) {
  const [tab, setTab] = useState(initialTab);
  const [voices, setVoices] = useState([]);
  const [mics, setMics] = useState([]);
  const [blocked, setBlocked] = useState([]);
  const [saving, setSaving] = useState(false);
  const [cacheNotice, setCacheNotice] = useState("");

  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [programme, setProgramme] = useState("");
  const [institutionType, setInstitutionType] = useState("UNIVERSITY");
  const [phone, setPhone] = useState("");
  const [bio, setBio] = useState("");
  const [yearOfStudy, setYearOfStudy] = useState("");
  const [newUsername, setNewUsername] = useState("");
  const [usernameStatus, setUsernameStatus] = useState("");
  const [currPwd, setCurrPwd] = useState("");
  const [nextPwd, setNextPwd] = useState("");
  const [confirmNextPwd, setConfirmNextPwd] = useState("");
  const [pwdStatus, setPwdStatus] = useState("");

  const [confirmLogoutOpen, setConfirmLogoutOpen] = useState(false);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [deleteText, setDeleteText] = useState("");
  const [deleteError, setDeleteError] = useState("");

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab, open]);

  useEffect(() => {
    if (profile) {
      setFirstName(profile.first_name || "");
      setLastName(profile.last_name || "");
      setProgramme(profile.programme || "");
      setInstitutionType(profile.institution_type || "UNIVERSITY");
      setPhone(profile.phone || "");
      setNewUsername(profile.username || "");
      setBio(profile.bio || "");
      setYearOfStudy(profile.year_of_study ? String(profile.year_of_study) : "");
    }
  }, [profile]);

  useEffect(() => {
    if (!open) return;
    if ("speechSynthesis" in window) {
      const load = () => setVoices(window.speechSynthesis.getVoices());
      load();
      window.speechSynthesis.onvoiceschanged = load;
    }
    if (navigator.mediaDevices?.enumerateDevices) {
      navigator.mediaDevices
        .enumerateDevices()
        .then((list) => setMics(list.filter((d) => d.kind === "audioinput")))
        .catch(() => {});
    }
    api.getBlocked().then(setBlocked).catch(() => {});
  }, [open]);

  if (!open) return null;

  const navItems = [
    { id: "profile", label: "Profile & Privacy", icon: <User size={15} /> },
    { id: "theme", label: "Theme & Appearance", icon: <Palette size={15} /> },
    { id: "audio", label: "Audio & Accessibility", icon: <Headphones size={15} /> },
    { id: "notifications", label: "Notifications & Storage", icon: <Bell size={15} /> },
    { id: "account", label: "Account Actions", icon: <ShieldAlert size={15} /> },
  ];

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await onUpdateProfile({
        first_name: firstName,
        last_name: lastName,
        programme,
        institution_type: institutionType,
        phone: phone.trim(),
        bio,
        year_of_study: yearOfStudy ? Number(yearOfStudy) : null,
      });
    } finally {
      setSaving(false);
    }
  };

  const handleAvatarUpload = async (file) => {
    if (!file) return;
    const updated = await api.uploadAvatar(file);
    onProfileRefreshed(updated);
  };

  const handleUnblock = async (username) => {
    await api.unblockUser(username);
    setBlocked((prev) => prev.filter((b) => b.username !== username));
  };

  const handleClearCache = () => {
    Object.keys(localStorage).forEach((k) => {
      if (k.startsWith("ku_chat_cache_")) localStorage.removeItem(k);
    });
    setCacheNotice("Local chat cache cleared without affecting your message history.");
    setTimeout(() => setCacheNotice(""), 3500);
  };

  const handleDeleteAccount = async () => {
    setDeleteError("");
    try {
      await api.deleteAccount(deleteText.trim());
      onAccountDeleted();
    } catch (err) {
      setDeleteError(err instanceof Error ? err.message : "Could not delete account.");
    }
  };

  const segBtnStyle = (active) => ({
    padding: "9px 12px",
    borderRadius: "10px",
    border: "none",
    background: active ? "rgba(75, 107, 251, 0.16)" : "var(--bg-input)",
    color: active ? "var(--brand-blue)" : "var(--text-primary)",
    fontSize: "12.5px",
    fontWeight: 600,
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    gap: "6px",
  });

  return (
    <div className="ku-modal-backdrop">
      <div className="ku-settings-modal">
        <aside className="ku-settings-nav">
          <h2 style={{ margin: "0 0 14px", fontSize: "18px", fontWeight: 800 }}>Settings</h2>
          {navItems.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setTab(item.id)}
              className={`ku-nav-pill ku-settings-nav-clean ${tab === item.id ? "active" : ""}`}
              style={{ width: "100%", justifyContent: "flex-start", marginBottom: "6px" }}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          ))}
        </aside>

        <div className="ku-settings-body">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "14px 22px", borderBottom: "1px solid var(--border-color)" }}>
            <h3 style={{ margin: 0, fontSize: "16px", fontWeight: 700 }}>
              {navItems.find((n) => n.id === tab)?.label}
            </h3>
            <button type="button" onClick={onClose} className="msg-icon-btn">
              <X size={18} />
            </button>
          </div>

          <div className="ku-settings-content">
            {tab === "theme" && (
              <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
                <div>
                  <div style={{ fontSize: "11.5px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "8px" }}>
                    Color Theme
                  </div>
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "8px" }}>
                    <button type="button" onClick={() => onUpdatePrefs({ theme: "light" })} style={segBtnStyle(prefs.theme === "light")}>
                      <Sun size={15} /> Light Mode
                    </button>
                    <button type="button" onClick={() => onUpdatePrefs({ theme: "dark" })} style={segBtnStyle(prefs.theme === "dark")}>
                      <Moon size={15} /> Dark Mode
                    </button>
                    <button type="button" onClick={() => onUpdatePrefs({ theme: "system" })} style={segBtnStyle(prefs.theme === "system")}>
                      <Monitor size={15} /> System Default
                    </button>
                  </div>
                </div>

                <div>
                  <div style={{ fontSize: "11.5px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "8px" }}>
                    Response Font Size
                  </div>
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "8px" }}>
                    {FONT_SIZE_OPTIONS.map((opt) => (
                      <button
                        key={opt.value}
                        type="button"
                        onClick={() => onUpdatePrefs({ font_size: opt.value })}
                        style={segBtnStyle(prefs.font_size === opt.value)}
                      >
                        {opt.label.split(" ")[0]}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <div style={{ fontSize: "11.5px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "8px" }}>
                    Response Font Style
                  </div>
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: "8px" }}>
                    {FONT_STYLE_OPTIONS.map((opt) => (
                      <button
                        key={opt.value}
                        type="button"
                        onClick={() => onUpdatePrefs({ font_style: opt.value })}
                        style={{ ...segBtnStyle((prefs.font_style || "sans") === opt.value), fontFamily: opt.family }}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <div style={{ fontSize: "11.5px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "8px" }}>
                    Chat Wallpaper / Background Image
                  </div>
                  <div style={{ padding: "12px", borderRadius: "12px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}>
                    {profile?.chat_background_url ? (
                      <div style={{ display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
                        <img
                          src={profile.chat_background_url}
                          alt="Chat background preview"
                          style={{ width: "76px", height: "52px", objectFit: "cover", borderRadius: "8px", border: "1px solid var(--border-color)" }}
                        />
                        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                          <label style={{ ...segBtnStyle(false), cursor: "pointer", padding: "7px 12px" }}>
                            Change Image
                            <input
                              type="file"
                              accept="image/*"
                              hidden
                              onChange={async (e) => {
                                const file = e.target.files?.[0];
                                if (!file) return;
                                const updated = await api.uploadChatBackground(file);
                                onProfileRefreshed?.(updated);
                                e.target.value = "";
                              }}
                            />
                          </label>
                          <button
                            type="button"
                            onClick={async () => {
                              const updated = await api.removeChatBackground();
                              onProfileRefreshed?.(updated);
                            }}
                            style={{ ...segBtnStyle(false), color: "var(--danger)", padding: "7px 12px" }}
                          >
                            Remove
                          </button>
                        </div>
                      </div>
                    ) : (
                      <label style={{ ...segBtnStyle(false), cursor: "pointer", display: "inline-flex" }}>
                        <Camera size={14} /> Upload Background Image
                        <input
                          type="file"
                          accept="image/*"
                          hidden
                          onChange={async (e) => {
                            const file = e.target.files?.[0];
                            if (!file) return;
                            const updated = await api.uploadChatBackground(file);
                            onProfileRefreshed?.(updated);
                            e.target.value = "";
                          }}
                        />
                      </label>
                    )}
                    <div style={{ fontSize: "11.5px", color: "var(--text-muted)", marginTop: "6px" }}>
                      Protected by a readability tint so messages, AI answers, and text boxes always stay crisp.
                    </div>
                  </div>
                </div>

                <div>
                  <div style={{ fontSize: "11.5px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "8px" }}>
                    Chat Density
                  </div>
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: "8px" }}>
                    {["comfortable", "compact"].map((d) => (
                      <button key={d} type="button" onClick={() => onUpdatePrefs({ density: d })} style={{ ...segBtnStyle(prefs.density === d), textTransform: "capitalize" }}>
                        {d}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {tab === "audio" && (
              <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
                <label style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "12px", borderRadius: "12px", border: "1px solid var(--border-color)" }}>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: "13.5px" }}>Auto-Read Incoming Text</div>
                    <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>Automatically read new classmate messages aloud via TTS.</div>
                  </div>
                  <input type="checkbox" checked={prefs.auto_read_tts} onChange={(e) => onUpdatePrefs({ auto_read_tts: e.target.checked })} />
                </label>

                <div>
                  <div style={{ fontSize: "11.5px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "6px" }}>
                    TTS Voice Profile
                  </div>
                  <select
                    value={prefs.tts_voice}
                    onChange={(e) => onUpdatePrefs({ tts_voice: e.target.value })}
                    style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}
                  >
                    <option value="">System Default Voice</option>
                    {voices.map((v) => (
                      <option key={v.name} value={v.name}>{v.name} ({v.lang})</option>
                    ))}
                  </select>
                </div>

                <div>
                  <div style={{ fontSize: "11.5px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "6px" }}>
                    Playback Speed
                  </div>
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "8px" }}>
                    {[0.75, 1.0, 1.25, 1.5].map((spd) => (
                      <button key={spd} type="button" onClick={() => onUpdatePrefs({ tts_speed: spd })} style={segBtnStyle(prefs.tts_speed === spd)}>
                        {spd}x
                      </button>
                    ))}
                  </div>
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                  <div>
                    <div style={{ fontSize: "11.5px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "6px" }}>
                      Dictation Language
                    </div>
                    <select
                      value={prefs.dictation_lang}
                      onChange={(e) => onUpdatePrefs({ dictation_lang: e.target.value })}
                      style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}
                    >
                      <option value="en-US">English (US)</option>
                      <option value="en-GB">English (UK)</option>
                      <option value="en-UG">English (Uganda)</option>
                      <option value="sw-KE">Kiswahili</option>
                    </select>
                  </div>
                  <div>
                    <div style={{ fontSize: "11.5px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "6px" }}>
                      Microphone Device
                    </div>
                    <select
                      value={prefs.mic_device_id}
                      onChange={(e) => onUpdatePrefs({ mic_device_id: e.target.value })}
                      style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}
                    >
                      <option value="">Default Microphone</option>
                      {mics.map((m, idx) => (
                        <option key={m.deviceId || idx} value={m.deviceId}>{m.label || `Mic ${idx + 1}`}</option>
                      ))}
                    </select>
                  </div>
                </div>
              </div>
            )}

            {tab === "profile" && (
              <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
                <form onSubmit={handleSaveProfile} style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: "14px" }}>
                    <Avatar
                      name={profile?.display_name || profile?.username || "Student"}
                      url={profile?.avatar_url}
                      color={profile?.avatar_color}
                      size="lg"
                      status={profile?.availability_status || "ONLINE"}
                      showStatus
                    />
                    <label style={{ display: "inline-flex", alignItems: "center", gap: "6px", padding: "8px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", fontSize: "12.5px", fontWeight: 600, cursor: "pointer" }}>
                      <Camera size={15} /> Change Photo
                      <input type="file" accept="image/*" style={{ display: "none" }} onChange={(e) => handleAvatarUpload(e.target.files?.[0])} />
                    </label>
                  </div>

                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                    <input type="text" value={firstName} onChange={(e) => setFirstName(e.target.value)} placeholder="First name" style={{ padding: "8px 10px", borderRadius: "10px", border: "none", background: "var(--bg-input)" }} />
                    <input type="text" value={lastName} onChange={(e) => setLastName(e.target.value)} placeholder="Last name" style={{ padding: "8px 10px", borderRadius: "10px", border: "none", background: "var(--bg-input)" }} />
                    <input type="text" value={programme} onChange={(e) => setProgramme(e.target.value)} placeholder="Major / Programme" style={{ padding: "8px 10px", borderRadius: "10px", border: "none", background: "var(--bg-input)" }} />
                    <select value={yearOfStudy} onChange={(e) => setYearOfStudy(e.target.value)} style={{ padding: "8px 10px", borderRadius: "10px", border: "none", background: "var(--bg-input)" }}>
                      <option value="">Year of Study</option>
                      {[1, 2, 3, 4, 5].map((y) => <option key={y} value={y}>Year {y}</option>)}
                    </select>
                    <select value={institutionType} onChange={(e) => setInstitutionType(e.target.value)} style={{ padding: "8px 10px", borderRadius: "10px", border: "none", background: "var(--bg-input)" }}>
                      <option value="UNIVERSITY">University</option>
                      <option value="SECONDARY">Secondary School</option>
                    </select>
                    <input type="text" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Contact (masked in groups)" style={{ padding: "8px 10px", borderRadius: "10px", border: "none", background: "var(--bg-input)" }} />
                  </div>

                  <textarea
                    rows={2}
                    value={bio}
                    onChange={(e) => setBio(e.target.value)}
                    placeholder="Bio..."
                    style={{ width: "100%", padding: "8px 10px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}
                  />

                  <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>
                    Presence: <strong style={{ color: profile?.availability_status === "ONLINE" ? "#10b981" : "var(--text-secondary)" }}>
                      {profile?.availability_status === "ONLINE" ? "Online" : "Offline"}
                    </strong> (managed automatically by system)
                  </div>

                  <button type="submit" disabled={saving} className="ku-btn-primary" style={{ background: "var(--brand-blue)", alignSelf: "flex-start" }}>
                    {saving ? "Saving..." : "Save Profile"}
                  </button>
                </form>

                <div style={{ borderTop: "1px solid var(--border-color)", paddingTop: "12px", display: "flex", flexDirection: "column", gap: "8px" }}>
                  <label style={{ display: "flex", justifyContent: "space-between", fontSize: "13px" }}>
                    <span>Read Receipts</span>
                    <input type="checkbox" checked={profile?.read_receipts_enabled ?? true} onChange={(e) => onUpdateProfile({ read_receipts_enabled: e.target.checked })} />
                  </label>
                  <label style={{ display: "flex", justifyContent: "space-between", fontSize: "13px" }}>
                    <span>Typing Indicators</span>
                    <input type="checkbox" checked={profile?.typing_indicators_enabled ?? true} onChange={(e) => onUpdateProfile({ typing_indicators_enabled: e.target.checked })} />
                  </label>
                </div>

                <div style={{ borderTop: "1px solid var(--border-color)", paddingTop: "12px" }}>
                  <div style={{ fontSize: "11.5px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "6px" }}>
                    Blocked Users ({blocked.length})
                  </div>
                  {blocked.length === 0 ? (
                    <p style={{ margin: 0, fontSize: "12px", color: "var(--text-muted)" }}>No blocked accounts.</p>
                  ) : (
                    blocked.map((b) => (
                      <div key={b.id} style={{ display: "flex", justifyContent: "space-between", padding: "6px 0", fontSize: "12.5px" }}>
                        <span>{b.display_name} (@{b.username})</span>
                        <button type="button" onClick={() => handleUnblock(b.username)} style={{ background: "transparent", border: "none", color: "var(--brand-blue)", fontWeight: 600 }}>
                          Unblock
                        </button>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}

            {tab === "notifications" && (
              <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
                <label style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "12px", borderRadius: "12px", border: "1px solid var(--border-color)" }}>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: "13.5px" }}>Desktop Alerts</div>
                    <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>Show browser notifications for @mentions and messages.</div>
                  </div>
                  <input
                    type="checkbox"
                    checked={prefs.desktop_alerts}
                    onChange={async (e) => {
                      if (e.target.checked && "Notification" in window && Notification.permission === "default") {
                        await Notification.requestPermission();
                      }
                      onUpdatePrefs({ desktop_alerts: e.target.checked });
                    }}
                  />
                </label>
                <label style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "12px", borderRadius: "12px", border: "1px solid var(--border-color)" }}>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: "13.5px" }}>Sound Alerts</div>
                    <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>Play a chime on incoming messages.</div>
                  </div>
                  <input type="checkbox" checked={prefs.sound_alerts} onChange={(e) => onUpdatePrefs({ sound_alerts: e.target.checked })} />
                </label>

                <div>
                  <div style={{ fontSize: "11.5px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "6px" }}>
                    Auto-Download Media
                  </div>
                  <select
                    value={prefs.auto_download_media}
                    onChange={(e) => onUpdatePrefs({ auto_download_media: e.target.value })}
                    style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}
                  >
                    <option value="always">Always auto-load images</option>
                    <option value="wifi">Wi-Fi only</option>
                    <option value="manual">Click to load (Save data)</option>
                  </select>
                </div>

                <div>
                  <button type="button" onClick={handleClearCache} style={segBtnStyle(false)}>
                    Clear Chat Cache
                  </button>
                  {cacheNotice && <p style={{ margin: "8px 0 0", fontSize: "12px", color: "#059669" }}>{cacheNotice}</p>}
                </div>
              </div>
            )}

            {tab === "account" && (
              <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
                <div className="ku-borderless-row" style={{ flexDirection: "column", alignItems: "stretch" }}>
                  <h4 style={{ margin: "0 0 6px", fontSize: "14px" }}>Change Username</h4>
                  <div style={{ display: "flex", gap: "8px" }}>
                    <input
                      type="text"
                      value={newUsername}
                      onChange={(e) => setNewUsername(e.target.value)}
                      placeholder="New username"
                      style={{ flex: 1, padding: "8px 10px", borderRadius: "10px", border: "none", background: "var(--bg-surface)" }}
                    />
                    <button
                      type="button"
                      onClick={async () => {
                        setUsernameStatus("");
                        try {
                          const updated = await api.changeUsername(newUsername.trim());
                          onProfileRefreshed?.(updated);
                          setUsernameStatus("Username updated.");
                        } catch (err) {
                          setUsernameStatus(err.message || "Update failed.");
                        }
                      }}
                      className="ku-btn-primary"
                      style={{ padding: "8px 14px", fontSize: "12.5px" }}
                    >
                      Save
                    </button>
                  </div>
                  {usernameStatus && <span style={{ fontSize: "12px", color: "var(--brand-blue)" }}>{usernameStatus}</span>}
                </div>

                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    setPwdStatus("");
                    try {
                      await api.changePassword(currPwd, nextPwd, confirmNextPwd);
                      setCurrPwd("");
                      setNextPwd("");
                      setConfirmNextPwd("");
                      setPwdStatus("Password updated.");
                    } catch (err) {
                      setPwdStatus(err.message || "Could not update password.");
                    }
                  }}
                  className="ku-borderless-row"
                  style={{ flexDirection: "column", alignItems: "stretch" }}
                >
                  <h4 style={{ margin: "0 0 6px", fontSize: "14px" }}>Change Password</h4>
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "8px" }}>
                    <input type="password" required value={currPwd} onChange={(e) => setCurrPwd(e.target.value)} placeholder="Current" style={{ padding: "8px 10px", borderRadius: "10px", border: "none", background: "var(--bg-surface)" }} />
                    <input type="password" required value={nextPwd} onChange={(e) => setNextPwd(e.target.value)} placeholder="New" style={{ padding: "8px 10px", borderRadius: "10px", border: "none", background: "var(--bg-surface)" }} />
                    <input type="password" required value={confirmNextPwd} onChange={(e) => setConfirmNextPwd(e.target.value)} placeholder="Confirm" style={{ padding: "8px 10px", borderRadius: "10px", border: "none", background: "var(--bg-surface)" }} />
                  </div>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <span style={{ fontSize: "12px", color: "var(--brand-blue)" }}>{pwdStatus}</span>
                    <button type="submit" className="ku-btn-primary" style={{ padding: "8px 14px", fontSize: "12.5px" }}>
                      Update Password
                    </button>
                  </div>
                </form>

                <div className="ku-borderless-row">
                  <div>
                    <h4 style={{ margin: "0 0 4px", fontSize: "14px" }}>Session Management</h4>
                    <p style={{ margin: 0, fontSize: "12px", color: "var(--text-muted)" }}>Asks for confirmation before ending your session.</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setConfirmLogoutOpen(true)}
                    className="ku-logout-btn-clean"
                  >
                    <LogOut size={14} /> Log Out
                  </button>
                </div>

                <div style={{ padding: "16px", borderRadius: "14px", border: "none", background: "var(--danger-bg)" }}>
                  <h4 style={{ margin: "0 0 6px", fontSize: "14px", color: "var(--danger)" }}>Danger Zone: Delete Account</h4>
                  <p style={{ margin: "0 0 12px", fontSize: "12.5px", color: "var(--danger)" }}>
                    Permanently erase your profile data, uploaded images, and chat history.
                  </p>
                  <button
                    type="button"
                    onClick={() => {
                      setDeleteText("");
                      setDeleteError("");
                      setConfirmDeleteOpen(true);
                    }}
                    style={{ display: "inline-flex", alignItems: "center", gap: "6px", padding: "9px 16px", borderRadius: "10px", border: "none", background: "#dc2626", color: "#fff", fontSize: "12.5px", fontWeight: 600 }}
                  >
                    <Trash2 size={14} /> Delete Account
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {confirmLogoutOpen && (
        <div className="ku-modal-backdrop">
          <div className="ku-modal-box" style={{ maxWidth: "380px" }}>
            <h4 style={{ margin: "0 0 8px", fontSize: "16px" }}>Log Out</h4>
            <p style={{ margin: "0 0 16px", fontSize: "13px", color: "var(--text-muted)" }}>
              Are you sure you want to log out? You will need to sign back in to access your study groups and messages.
            </p>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
              <button type="button" onClick={() => setConfirmLogoutOpen(false)} className="ku-nav-pill">Cancel</button>
              <button type="button" onClick={onLogoutConfirmed} className="ku-btn-primary" style={{ background: "var(--brand-blue)" }}>Log Out</button>
            </div>
          </div>
        </div>
      )}

      {confirmDeleteOpen && (
        <div className="ku-modal-backdrop">
          <div className="ku-modal-box" style={{ padding: 0, overflow: "hidden" }}>
            <div style={{ background: "#fee2e2", padding: "14px 20px" }}>
              <h4 style={{ margin: 0, fontSize: "16px", color: "#b91c1c" }}>Delete Account</h4>
            </div>
            <div style={{ padding: "20px" }}>
              <p style={{ margin: "0 0 14px", fontSize: "13px", color: "var(--text-secondary)" }}>
                This action is permanent and cannot be undone. All your messages, study groups, and shared files will be permanently deleted.
              </p>
              <label style={{ display: "block", fontSize: "12.5px", fontWeight: 700, marginBottom: "6px" }}>
                To confirm, type DELETE below
              </label>
              <input
                type="text"
                value={deleteText}
                onChange={(e) => setDeleteText(e.target.value)}
                placeholder="DELETE"
                style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}
              />
              {deleteError && <p style={{ color: "var(--danger)", fontSize: "12px", margin: "8px 0 0" }}>{deleteError}</p>}
              <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "16px" }}>
                <button type="button" onClick={() => setConfirmDeleteOpen(false)} style={{ padding: "8px 14px", borderRadius: "10px", border: "none", background: "#64748b", color: "#fff", fontSize: "12.5px", fontWeight: 600 }}>
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={deleteText.trim() !== "DELETE"}
                  onClick={handleDeleteAccount}
                  style={{ padding: "8px 14px", borderRadius: "10px", border: "none", background: "#991b1b", color: "#fff", fontSize: "12.5px", fontWeight: 600, opacity: deleteText.trim() === "DELETE" ? 1 : 0.45 }}
                >
                  Confirm Account Deletion
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
