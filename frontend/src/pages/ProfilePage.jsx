import React, { useEffect, useState } from "react";
import {
  Bell,
  Camera,
  Headphones,
  LogOut,
  Monitor,
  Moon,
  Palette,
  Save,
  ShieldAlert,
  Sun,
  Trash2,
  User,
} from "lucide-react";
import { api } from "../api";
import { Avatar } from "../components/Avatar";
import { FONT_SIZE_OPTIONS, FONT_STYLE_OPTIONS } from "../utils/chatAppearance";

export function ProfilePage({
  profile,
  prefs,
  onProfileUpdated,
  onUpdatePrefs,
  onLogoutConfirmed,
  onAccountDeleted,
}) {
  const [section, setSection] = useState("profile");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [programme, setProgramme] = useState("");
  const [institutionType, setInstitutionType] = useState("UNIVERSITY");
  const [phone, setPhone] = useState("");
  const [campus, setCampus] = useState("Ggaba");
  const [yearOfStudy, setYearOfStudy] = useState("");
  const [bio, setBio] = useState("");
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");

  const [newUsername, setNewUsername] = useState("");
  const [usernameMsg, setUsernameMsg] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmNewPassword, setConfirmNewPassword] = useState("");
  const [passwordMsg, setPasswordMsg] = useState("");
  const [passwordErr, setPasswordErr] = useState("");

  const [voices, setVoices] = useState([]);
  const [blocked, setBlocked] = useState([]);
  const [cacheNotice, setCacheNotice] = useState("");
  const [confirmLogoutOpen, setConfirmLogoutOpen] = useState(false);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [deleteText, setDeleteText] = useState("");
  const [deleteError, setDeleteError] = useState("");

  useEffect(() => {
    if (profile) {
      setFirstName(profile.first_name || "");
      setLastName(profile.last_name || "");
      setProgramme(profile.programme || "");
      setInstitutionType(profile.institution_type || "UNIVERSITY");
      setPhone(profile.phone || "");
      setNewUsername(profile.username || "");
      setCampus(profile.campus || "Ggaba");
      setYearOfStudy(profile.year_of_study ? String(profile.year_of_study) : "");
      setBio(profile.bio || "");
    }
  }, [profile]);

  useEffect(() => {
    if ("speechSynthesis" in window) {
      const load = () => setVoices(window.speechSynthesis.getVoices());
      load();
      window.speechSynthesis.onvoiceschanged = load;
    }
    api.getBlocked().then(setBlocked).catch(() => {});
  }, []);

  const handleAvatarChange = async (file) => {
    if (!file) return;
    const updated = await api.uploadAvatar(file);
    onProfileUpdated(updated);
    setNotice("Profile picture updated!");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setNotice("");
    try {
      const updated = await api.updateProfile({
        first_name: firstName,
        last_name: lastName,
        programme,
        institution_type: institutionType,
        phone: phone.trim(),
        campus,
        year_of_study: yearOfStudy ? Number(yearOfStudy) : null,
        bio,
      });
      onProfileUpdated(updated);
      setNotice("Profile saved successfully.");
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteAccount = async () => {
    setDeleteError("");
    try {
      await api.deleteAccount(deleteText.trim());
      onAccountDeleted();
    } catch (err) {
      setDeleteError(err.message || "Could not delete account.");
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

  const tabs = [
    { id: "profile", label: "Profile & Privacy", icon: <User size={15} /> },
    { id: "theme", label: "Theme & Appearance", icon: <Palette size={15} /> },
    { id: "audio", label: "Audio & Accessibility", icon: <Headphones size={15} /> },
    { id: "notifications", label: "Notifications & Storage", icon: <Bell size={15} /> },
    { id: "account", label: "Account Actions", icon: <ShieldAlert size={15} /> },
  ];

  return (
    <div className="ku-container" style={{ maxWidth: "880px" }}>
      <h1 style={{ margin: "0 0 16px", fontSize: "22px", fontWeight: 800 }}>
        Profile &amp; All Settings
      </h1>

      {/* Section Tabs */}
      <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginBottom: "18px" }}>
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setSection(t.id)}
            className={`ku-nav-pill ku-settings-nav-clean ${section === t.id ? "active" : ""}`}
          >
            {t.icon}
            <span>{t.label}</span>
          </button>
        ))}
      </div>

      <div className="ku-borderless-card">
        {section === "profile" && (
          <>
            <div style={{ display: "flex", alignItems: "center", gap: "18px", flexWrap: "wrap", marginBottom: "22px" }}>
              <Avatar
                name={profile?.display_name || profile?.username || "Student"}
                url={profile?.avatar_url}
                color={profile?.avatar_color}
                size="lg"
                status={profile?.availability_status || "ONLINE"}
                showStatus
              />
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                  <span style={{ fontWeight: 700, fontSize: "16px" }}>{profile?.display_name}</span>
                  <span
                    style={{
                      padding: "2px 8px",
                      borderRadius: "999px",
                      fontSize: "11px",
                      fontWeight: 700,
                      background: profile?.availability_status === "OFFLINE" ? "rgba(148,163,184,0.18)" : "rgba(16,185,129,0.15)",
                      color: profile?.availability_status === "OFFLINE" ? "var(--text-muted)" : "#059669",
                    }}
                  >
                    {profile?.availability_status === "OFFLINE" ? "Offline" : "Online"}
                  </span>
                </div>
                <div style={{ fontSize: "13px", color: "var(--text-muted)", marginBottom: "8px" }}>
                  {profile?.email} · {profile?.role}
                </div>
                <label
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "6px",
                    padding: "7px 12px",
                    borderRadius: "10px",
                    border: "1px solid var(--border-color)",
                    fontSize: "12.5px",
                    fontWeight: 600,
                    cursor: "pointer",
                  }}
                >
                  <Camera size={15} /> Upload Profile Picture
                  <input
                    type="file"
                    accept="image/*"
                    style={{ display: "none" }}
                    onChange={(e) => handleAvatarChange(e.target.files?.[0])}
                  />
                </label>
              </div>
            </div>

            <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: "12px" }}>
                <div className="auth-field" style={{ margin: 0 }}>
                  <label style={{ color: "var(--text-secondary)" }}>First Name</label>
                  <div className="auth-input-wrap" style={{ background: "var(--bg-input)", borderColor: "var(--border-color)" }}>
                    <input type="text" value={firstName} onChange={(e) => setFirstName(e.target.value)} style={{ color: "var(--text-primary)" }} />
                  </div>
                </div>
                <div className="auth-field" style={{ margin: 0 }}>
                  <label style={{ color: "var(--text-secondary)" }}>Last Name</label>
                  <div className="auth-input-wrap" style={{ background: "var(--bg-input)", borderColor: "var(--border-color)" }}>
                    <input type="text" value={lastName} onChange={(e) => setLastName(e.target.value)} style={{ color: "var(--text-primary)" }} />
                  </div>
                </div>
                <div className="auth-field" style={{ margin: 0 }}>
                  <label style={{ color: "var(--text-secondary)" }}>Programme / Department</label>
                  <div className="auth-input-wrap" style={{ background: "var(--bg-input)", borderColor: "var(--border-color)" }}>
                    <input type="text" value={programme} onChange={(e) => setProgramme(e.target.value)} placeholder="e.g., BSc Computer Science" style={{ color: "var(--text-primary)" }} />
                  </div>
                </div>
                <div className="auth-field" style={{ margin: 0 }}>
                  <label style={{ color: "var(--text-secondary)" }}>Institution Level</label>
                  <div className="auth-input-wrap" style={{ background: "var(--bg-input)", border: "none" }}>
                    <select value={institutionType} onChange={(e) => setInstitutionType(e.target.value)} style={{ width: "100%", border: "none", background: "transparent", padding: "11px 0", outline: "none" }}>
                      <option value="UNIVERSITY">University</option>
                      <option value="SECONDARY">Secondary School</option>
                    </select>
                  </div>
                </div>
                <div className="auth-field" style={{ margin: 0 }}>
                  <label style={{ color: "var(--text-secondary)" }}>Phone Contact (Masked in Group Chats)</label>
                  <div className="auth-input-wrap" style={{ background: "var(--bg-input)", border: "none" }}>
                    <input type="text" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+256 7XX XXX XXX" style={{ color: "var(--text-primary)" }} />
                  </div>
                </div>
                <div className="auth-field" style={{ margin: 0 }}>
                  <label style={{ color: "var(--text-secondary)" }}>Campus</label>
                  <div className="auth-input-wrap" style={{ background: "var(--bg-input)", border: "none" }}>
                    <select value={campus} onChange={(e) => setCampus(e.target.value)} style={{ width: "100%", border: "none", background: "transparent", padding: "11px 0", outline: "none" }}>
                      {["Ggaba", "Luwero", "Jinja", "Masaka", "Mutundwe", "Other University"].map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                  </div>
                </div>
              </div>

              <div className="auth-field" style={{ margin: 0 }}>
                <label style={{ color: "var(--text-secondary)" }}>Bio</label>
                <textarea
                  rows={3}
                  value={bio}
                  onChange={(e) => setBio(e.target.value)}
                  placeholder="Write a short bio..."
                  style={{ width: "100%", padding: "10px 12px", borderRadius: "11px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}
                />
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: "12px" }}>
                <select value={yearOfStudy} onChange={(e) => setYearOfStudy(e.target.value)} style={{ padding: "10px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}>
                  <option value="">Select Year</option>
                  {[1, 2, 3, 4, 5].map((y) => <option key={y} value={y}>Year {y}</option>)}
                </select>
              </div>

              {notice && <p style={{ margin: 0, fontSize: "13px", color: "#059669", fontWeight: 600 }}>{notice}</p>}

              <button type="submit" disabled={saving} className="ku-btn-primary" style={{ alignSelf: "flex-start" }}>
                <Save size={16} /> {saving ? "Saving..." : "Save Profile"}
              </button>
            </form>

            <div style={{ marginTop: "20px", paddingTop: "14px", borderTop: "1px solid var(--border-color)", display: "flex", flexDirection: "column", gap: "10px" }}>
              <label style={{ display: "flex", justifyContent: "space-between", fontSize: "13.5px" }}>
                <span>Read Receipts</span>
                <input
                  type="checkbox"
                  checked={profile?.read_receipts_enabled ?? true}
                  onChange={async (e) => onProfileUpdated(await api.updateProfile({ read_receipts_enabled: e.target.checked }))}
                />
              </label>
              <label style={{ display: "flex", justifyContent: "space-between", fontSize: "13.5px" }}>
                <span>Typing Indicators</span>
                <input
                  type="checkbox"
                  checked={profile?.typing_indicators_enabled ?? true}
                  onChange={async (e) => onProfileUpdated(await api.updateProfile({ typing_indicators_enabled: e.target.checked }))}
                />
              </label>
              <div style={{ marginTop: "6px" }}>
                <strong style={{ fontSize: "12.5px" }}>Blocked Users ({blocked.length})</strong>
                {blocked.map((b) => (
                  <div key={b.id} style={{ display: "flex", justifyContent: "space-between", padding: "6px 0", fontSize: "12.5px" }}>
                    <span>{b.display_name} (@{b.username})</span>
                    <button
                      type="button"
                      onClick={async () => {
                        await api.unblockUser(b.username);
                        setBlocked((prev) => prev.filter((x) => x.username !== b.username));
                      }}
                      style={{ background: "transparent", border: "none", color: "var(--brand-blue)", fontWeight: 600 }}
                    >
                      Unblock
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </>
        )}

        {section === "theme" && (
          <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
            <div>
              <div style={{ fontSize: "12px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "8px" }}>Color Theme</div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(130px, 1fr))", gap: "8px" }}>
                <button type="button" onClick={() => onUpdatePrefs({ theme: "light" })} style={segBtnStyle(prefs.theme === "light")}><Sun size={15} /> Light Mode</button>
                <button type="button" onClick={() => onUpdatePrefs({ theme: "dark" })} style={segBtnStyle(prefs.theme === "dark")}><Moon size={15} /> Dark Mode</button>
                <button type="button" onClick={() => onUpdatePrefs({ theme: "system" })} style={segBtnStyle(prefs.theme === "system")}><Monitor size={15} /> System Default</button>
              </div>
            </div>

            <div>
              <div style={{ fontSize: "12px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "8px" }}>Response Font Size</div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "8px" }}>
                {FONT_SIZE_OPTIONS.map((opt) => (
                  <button key={opt.value} type="button" onClick={() => onUpdatePrefs({ font_size: opt.value })} style={segBtnStyle(prefs.font_size === opt.value)}>
                    {opt.label.split(" ")[0]}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div style={{ fontSize: "12px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "8px" }}>Response Font Style</div>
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
              <div style={{ fontSize: "12px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "8px" }}>Chat Wallpaper / Background Image</div>
              <div style={{ padding: "12px", borderRadius: "12px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}>
                {profile?.chat_background_url ? (
                  <div style={{ display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
                    <img
                      src={profile.chat_background_url}
                      alt="Chat background"
                      style={{ width: "80px", height: "54px", objectFit: "cover", borderRadius: "8px", border: "1px solid var(--border-color)" }}
                    />
                    <label style={{ ...segBtnStyle(false), cursor: "pointer", padding: "7px 12px" }}>
                      Change Image
                      <input
                        type="file"
                        accept="image/*"
                        hidden
                        onChange={async (e) => {
                          const file = e.target.files?.[0];
                          if (!file) return;
                          onProfileUpdated(await api.uploadChatBackground(file));
                          e.target.value = "";
                        }}
                      />
                    </label>
                    <button
                      type="button"
                      onClick={async () => onProfileUpdated(await api.removeChatBackground())}
                      style={{ ...segBtnStyle(false), color: "var(--danger)", padding: "7px 12px" }}
                    >
                      Remove
                    </button>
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
                        onProfileUpdated(await api.uploadChatBackground(file));
                        e.target.value = "";
                      }}
                    />
                  </label>
                )}
                <div style={{ fontSize: "11.5px", color: "var(--text-muted)", marginTop: "6px" }}>
                  Auto-dimmed behind a soft scrim so all replies and input controls stay crystal clear.
                </div>
              </div>
            </div>

            <div>
              <div style={{ fontSize: "12px", fontWeight: 700, textTransform: "uppercase", color: "var(--text-muted)", marginBottom: "8px" }}>Chat Density</div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: "8px" }}>
                {["comfortable", "compact"].map((d) => (
                  <button key={d} type="button" onClick={() => onUpdatePrefs({ density: d })} style={{ ...segBtnStyle(prefs.density === d), textTransform: "capitalize" }}>{d}</button>
                ))}
              </div>
            </div>
          </div>
        )}

        {section === "audio" && (
          <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
            <label style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span>Auto-Read Incoming Text (TTS)</span>
              <input type="checkbox" checked={prefs.auto_read_tts} onChange={(e) => onUpdatePrefs({ auto_read_tts: e.target.checked })} />
            </label>
            <select value={prefs.tts_voice} onChange={(e) => onUpdatePrefs({ tts_voice: e.target.value })} style={{ padding: "10px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}>
              <option value="">System Default Voice</option>
              {voices.map((v) => <option key={v.name} value={v.name}>{v.name} ({v.lang})</option>)}
            </select>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "8px" }}>
              {[0.75, 1.0, 1.25, 1.5].map((spd) => (
                <button key={spd} type="button" onClick={() => onUpdatePrefs({ tts_speed: spd })} style={segBtnStyle(prefs.tts_speed === spd)}>{spd}x</button>
              ))}
            </div>
            <select value={prefs.dictation_lang} onChange={(e) => onUpdatePrefs({ dictation_lang: e.target.value })} style={{ padding: "10px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}>
              <option value="en-US">English (US)</option>
              <option value="en-GB">English (UK)</option>
              <option value="en-UG">English (Uganda)</option>
              <option value="sw-KE">Kiswahili</option>
            </select>
          </div>
        )}

        {section === "notifications" && (
          <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
            <label style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Desktop Alerts</span>
              <input type="checkbox" checked={prefs.desktop_alerts} onChange={(e) => onUpdatePrefs({ desktop_alerts: e.target.checked })} />
            </label>
            <label style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Sound Alerts</span>
              <input type="checkbox" checked={prefs.sound_alerts} onChange={(e) => onUpdatePrefs({ sound_alerts: e.target.checked })} />
            </label>
            <select value={prefs.auto_download_media} onChange={(e) => onUpdatePrefs({ auto_download_media: e.target.value })} style={{ padding: "10px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }}>
              <option value="always">Always auto-load images</option>
              <option value="wifi">Wi-Fi only</option>
              <option value="manual">Click to load (Save data)</option>
            </select>
            <button
              type="button"
              onClick={() => {
                Object.keys(localStorage).forEach((k) => { if (k.startsWith("ku_chat_cache_")) localStorage.removeItem(k); });
                setCacheNotice("Chat cache cleared.");
              }}
              style={segBtnStyle(false)}
            >
              Clear Chat Cache
            </button>
            {cacheNotice && <p style={{ color: "#059669", fontSize: "12.5px" }}>{cacheNotice}</p>}
          </div>
        )}

        {section === "account" && (
          <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
            <div className="ku-borderless-row" style={{ flexDirection: "column", alignItems: "stretch" }}>
              <h4 style={{ margin: "0 0 6px" }}>Change Username</h4>
              <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                <input
                  type="text"
                  value={newUsername}
                  onChange={(e) => setNewUsername(e.target.value)}
                  placeholder="New username (3-30 chars)"
                  className="msg-field-input"
                  style={{ flex: 1, margin: 0, border: "none", background: "var(--bg-surface)" }}
                />
                <button
                  type="button"
                  onClick={async () => {
                    setUsernameMsg("");
                    try {
                      const updated = await api.changeUsername(newUsername.trim());
                      onProfileUpdated(updated);
                      setUsernameMsg("Username updated.");
                    } catch (err) {
                      setUsernameMsg(err.message || "Could not update username.");
                    }
                  }}
                  className="ku-btn-primary"
                >
                  Update Username
                </button>
              </div>
              {usernameMsg && <span style={{ fontSize: "12px", color: "var(--brand-blue)" }}>{usernameMsg}</span>}
            </div>

            <form
              onSubmit={async (e) => {
                e.preventDefault();
                setPasswordErr("");
                setPasswordMsg("");
                try {
                  await api.changePassword(currentPassword, newPassword, confirmNewPassword);
                  setCurrentPassword("");
                  setNewPassword("");
                  setConfirmNewPassword("");
                  setPasswordMsg("Password updated securely.");
                } catch (err) {
                  setPasswordErr(err.message || "Could not change password.");
                }
              }}
              className="ku-borderless-row"
              style={{ flexDirection: "column", alignItems: "stretch" }}
            >
              <h4 style={{ margin: "0 0 6px" }}>Change Password</h4>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: "8px" }}>
                <input type="password" required value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} placeholder="Current password" className="msg-field-input" style={{ margin: 0, border: "none", background: "var(--bg-surface)" }} />
                <input type="password" required value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="New password" className="msg-field-input" style={{ margin: 0, border: "none", background: "var(--bg-surface)" }} />
                <input type="password" required value={confirmNewPassword} onChange={(e) => setConfirmNewPassword(e.target.value)} placeholder="Confirm new password" className="msg-field-input" style={{ margin: 0, border: "none", background: "var(--bg-surface)" }} />
              </div>
              {passwordErr && <span style={{ fontSize: "12px", color: "var(--danger)" }}>{passwordErr}</span>}
              {passwordMsg && <span style={{ fontSize: "12px", color: "#059669" }}>{passwordMsg}</span>}
              <button type="submit" className="ku-btn-primary" style={{ alignSelf: "flex-start" }}>
                Update Password
              </button>
            </form>

            <div className="ku-borderless-row">
              <div>
                <h4 style={{ margin: "0 0 2px" }}>Log Out</h4>
                <span style={{ fontSize: "12px", color: "var(--text-muted)" }}>You will be asked to confirm before signing out.</span>
              </div>
              <button type="button" onClick={() => setConfirmLogoutOpen(true)} className="ku-logout-btn-clean">
                <LogOut size={15} /> Log Out
              </button>
            </div>
            <div style={{ padding: "16px", borderRadius: "12px", border: "none", background: "var(--danger-bg)" }}>
              <h4 style={{ margin: "0 0 6px", color: "var(--danger)" }}>Delete Account (Danger Zone)</h4>
              <p style={{ margin: "0 0 12px", fontSize: "12.5px", color: "var(--danger)" }}>
                Permanently erase your profile, uploaded photos, and messages.
              </p>
              <button type="button" onClick={() => setConfirmDeleteOpen(true)} className="ku-btn-primary" style={{ background: "#dc2626" }}>
                <Trash2 size={15} /> Delete Account
              </button>
            </div>
          </div>
        )}
      </div>

      {confirmLogoutOpen && (
        <div className="ku-modal-backdrop">
          <div className="ku-modal-box" style={{ maxWidth: "380px" }}>
            <h4 style={{ margin: "0 0 8px" }}>Log Out</h4>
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
              <h4 style={{ margin: 0, color: "#b91c1c" }}>Delete Account</h4>
            </div>
            <div style={{ padding: "20px" }}>
              <p style={{ margin: "0 0 12px", fontSize: "13px" }}>
                This action is permanent and cannot be undone. Type <strong>DELETE</strong> to confirm.
              </p>
              <input type="text" value={deleteText} onChange={(e) => setDeleteText(e.target.value)} placeholder="DELETE" style={{ width: "100%", padding: "9px 12px", borderRadius: "10px", border: "1px solid var(--border-color)", background: "var(--bg-input)" }} />
              {deleteError && <p style={{ color: "var(--danger)", fontSize: "12px", marginTop: "8px" }}>{deleteError}</p>}
              <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "14px" }}>
                <button type="button" onClick={() => setConfirmDeleteOpen(false)} className="ku-nav-pill">Cancel</button>
                <button type="button" disabled={deleteText.trim() !== "DELETE"} onClick={handleDeleteAccount} className="ku-btn-primary" style={{ background: "#991b1b" }}>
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
