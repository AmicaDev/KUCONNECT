import React, { useEffect, useState } from "react";
import { Check, MessageSquare, Sparkles, UserPlus } from "lucide-react";
import { api } from "../api";
import { Avatar } from "./Avatar";

const UNIVERSITIES = [
  "Kampala University",
  "Makerere University",
  "Kyambogo University",
  "Mbarara University of Science and Technology (MUST)",
  "Others",
];

const KU_CAMPUSES = [
  { value: "Ggaba", label: "Ggaba Main Campus" },
  { value: "Luwero", label: "Luwero Campus" },
  { value: "Jinja", label: "Jinja Campus" },
  { value: "Masaka", label: "Masaka Campus" },
  { value: "Mutundwe", label: "Mutundwe Campus" },
];

export function OnboardingModal({ open, profile, onCompleted, onStartChat }) {
  const [step, setStep] = useState(1);
  const [bio, setBio] = useState("");
  const [universityChoice, setUniversityChoice] = useState("Kampala University");
  const [institutionType, setInstitutionType] = useState("UNIVERSITY");
  const [customUniversity, setCustomUniversity] = useState("");
  const [campus, setCampus] = useState("Ggaba");
  const [departmentChoice, setDepartmentChoice] = useState("Computer Science and Information Technology");
  const [customDepartment, setCustomDepartment] = useState("");
  const [faculty, setFaculty] = useState("");
  const [yearOfStudy, setYearOfStudy] = useState("1");
  const [departments, setDepartments] = useState([]);
  const [people, setPeople] = useState([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    api
      .getDepartments()
      .then((d) => setDepartments(Array.isArray(d) ? d : d?.results || []))
      .catch(() => setDepartments([]));
    if (profile) {
      setBio(profile.bio || "");
      if (profile.university && UNIVERSITIES.includes(profile.university)) {
        setUniversityChoice(profile.university);
      } else if (profile.university) {
        setUniversityChoice("Others");
        setCustomUniversity(profile.university);
      }
      if (profile.department) setDepartmentChoice(profile.department);
      if (profile.institution_type) setInstitutionType(profile.institution_type);
      if (profile.campus) setCampus(profile.campus);
      if (profile.faculty) setFaculty(profile.faculty);
      if (profile.year_of_study) setYearOfStudy(String(profile.year_of_study));
    }
  }, [open, profile]);

  if (!open) return null;

  const finalUniversity = universityChoice === "Others" ? customUniversity.trim() || "Other University" : universityChoice;
  const finalDepartment = departmentChoice === "Others" ? customDepartment.trim() : departmentChoice;

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await api.updateProfile({
        bio: bio.trim(),
        institution_type: institutionType,
        university: finalUniversity,
        campus: universityChoice === "Kampala University" ? campus || "Ggaba" : "",
        department: finalDepartment,
        programme: finalDepartment,
        faculty: faculty.trim(),
        year_of_study: yearOfStudy ? Number(yearOfStudy) : null,
        onboarding_completed: true,
      });
      onCompleted(updated);
      const suggested = await api.getPeopleYouMayKnow().catch(() => []);
      setPeople(Array.isArray(suggested) ? suggested : suggested?.results || []);
      setStep(2);
    } finally {
      setSaving(false);
    }
  };

  const handleAddFriend = async (username) => {
    await api.addFriend(username);
    setPeople((prev) => prev.map((p) => (p.username === username ? { ...p, is_friend: true } : p)));
  };

  return (
    <div className="ku-modal-backdrop">
      <div className="ku-modal-box ku-onboarding-modal">
        {step === 1 ? (
          <form onSubmit={handleSaveProfile}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
              <Sparkles size={18} color="#4b6bfb" />
              <h3 style={{ margin: 0, fontSize: "17px", fontWeight: 800 }}>Complete Your Academic Profile</h3>
            </div>
            <p style={{ margin: "0 0 14px", fontSize: "13px", color: "var(--text-muted)" }}>
              Tell us about your university, course, and bio so we can match you with classmates and friends.
            </p>

            <label className="msg-field-label">Institution Level (University or Secondary)</label>
            <select
              value={institutionType}
              onChange={(e) => {
                const next = e.target.value;
                setInstitutionType(next);
                api.getDepartments(next).then((d) => setDepartments(Array.isArray(d) ? d : d?.results || [])).catch(() => {});
              }}
              className="msg-field-input"
            >
              <option value="UNIVERSITY">University</option>
              <option value="SECONDARY">Secondary School</option>
            </select>

            <label className="msg-field-label">University</label>
            <select
              value={universityChoice}
              onChange={(e) => setUniversityChoice(e.target.value)}
              className="msg-field-input"
            >
              {UNIVERSITIES.map((u) => (
                <option key={u} value={u}>{u}</option>
              ))}
            </select>

            {universityChoice === "Others" && (
              <input
                type="text"
                required
                value={customUniversity}
                onChange={(e) => setCustomUniversity(e.target.value)}
                placeholder="Enter your university name"
                className="msg-field-input"
              />
            )}

            {universityChoice === "Kampala University" && (
              <>
                <label className="msg-field-label">Campus You Represent</label>
                <select
                  value={campus}
                  onChange={(e) => setCampus(e.target.value)}
                  className="msg-field-input"
                >
                  {KU_CAMPUSES.map((c) => (
                    <option key={c.value} value={c.value}>{c.label}</option>
                  ))}
                </select>
              </>
            )}

            <label className="msg-field-label">Course / Department</label>
            <select
              value={departmentChoice}
              onChange={(e) => setDepartmentChoice(e.target.value)}
              className="msg-field-input"
            >
              <option value="Computer Science and Information Technology">
                Computer Science and Information Technology
              </option>
              {(Array.isArray(departments) ? departments : [])
                .filter((d) => d?.name && d.name !== "Computer Science and Information Technology")
                .map((d) => (
                  <option key={d.id || d.name} value={d.name}>{d.name}</option>
                ))}
              <option value="Others">Others</option>
            </select>

            {departmentChoice === "Others" && (
              <input
                type="text"
                required
                value={customDepartment}
                onChange={(e) => setCustomDepartment(e.target.value)}
                placeholder="Enter your course or department"
                className="msg-field-input"
              />
            )}

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" }}>
              <div>
                <label className="msg-field-label">Faculty (optional)</label>
                <input
                  type="text"
                  value={faculty}
                  onChange={(e) => setFaculty(e.target.value)}
                  placeholder="e.g., Science & Technology"
                  className="msg-field-input"
                />
              </div>
              <div>
                <label className="msg-field-label">Year of Study</label>
                <select value={yearOfStudy} onChange={(e) => setYearOfStudy(e.target.value)} className="msg-field-input">
                  {[1, 2, 3, 4, 5].map((y) => (
                    <option key={y} value={y}>Year {y}</option>
                  ))}
                </select>
              </div>
            </div>

            <label className="msg-field-label">Short Bio</label>
            <textarea
              rows={2}
              value={bio}
              onChange={(e) => setBio(e.target.value)}
              placeholder="e.g., CS student interested in Python, Web Programming & Hackathons..."
              className="msg-field-input"
            />

            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "6px" }}>
              <button type="submit" disabled={saving} className="ku-btn-primary">
                {saving ? "Saving..." : "Save & Find People You Know"}
              </button>
            </div>
          </form>
        ) : (
          <div>
            <h3 style={{ margin: "0 0 6px", fontSize: "17px", fontWeight: 800 }}>People You May Know</h3>
            <p style={{ margin: "0 0 12px", fontSize: "13px", color: "var(--text-muted)" }}>
              Select classmates or friends at {finalUniversity} to add as Friends and start chatting.
            </p>
            <div style={{ maxHeight: "280px", overflowY: "auto", marginBottom: "14px" }}>
              {people.length === 0 ? (
                <p style={{ fontSize: "13px", color: "var(--text-muted)", textAlign: "center", padding: "16px" }}>
                  No other registered students yet. You can add friends anytime in Messenger.
                </p>
              ) : (
                people.map((p) => (
                  <div key={p.id} className="msg-contact-row">
                    <div style={{ display: "flex", alignItems: "center", gap: "8px", minWidth: 0 }}>
                      <Avatar name={p.display_name} url={p.avatar_url} color={p.avatar_color} size="sm" status={p.availability_status} showStatus />
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontWeight: 700, fontSize: "13px" }}>{p.display_name}</div>
                        <div style={{ fontSize: "11.5px", color: "var(--text-muted)" }}>
                          {p.university || "Student"} {p.department ? `· ${p.department}` : ""}
                        </div>
                      </div>
                    </div>
                    <div style={{ display: "flex", gap: "6px", flexShrink: 0 }}>
                      <button
                        type="button"
                        disabled={p.is_friend}
                        onClick={() => handleAddFriend(p.username)}
                        className="ku-nav-pill"
                        style={{ border: "1px solid var(--border-color)", fontSize: "12px", padding: "5px 10px" }}
                      >
                        {p.is_friend ? <><Check size={13} /> Friend</> : <><UserPlus size={13} /> Add Friend</>}
                      </button>
                      <button
                        type="button"
                        onClick={() => onStartChat(p.username)}
                        className="ku-btn-primary"
                        style={{ padding: "5px 10px", fontSize: "12px" }}
                      >
                        <MessageSquare size={13} /> Chat
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
            <div style={{ display: "flex", justifyContent: "flex-end" }}>
              <button type="button" onClick={() => onCompleted(profile)} className="ku-btn-primary">
                Done
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
