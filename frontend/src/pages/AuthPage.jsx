import React, { useEffect, useRef, useState } from "react";
import { Activity, ArrowRight, Bot, CheckCircle2, Eye, EyeOff, Lock, Mail, User } from "lucide-react";
import { api } from "../api";

const KU_CAMPUSES = [
  { value: "Ggaba", label: "Ggaba Main Campus" },
  { value: "Luwero", label: "Luwero Campus" },
  { value: "Jinja", label: "Jinja Campus" },
  { value: "Masaka", label: "Masaka Campus" },
  { value: "Mutundwe", label: "Mutundwe Campus" },
];

export function AuthPage({ initialTab = "login", onAuthSuccess, onNavigate }) {
  const [tab, setTab] = useState(initialTab);
  const [googleCfg, setGoogleCfg] = useState({ enabled: false, client_id: "" });
  const [showPassword, setShowPassword] = useState(false);

  // Login fields
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(true);

  // Sign up multi-step fields
  const [signupStep, setSignupStep] = useState(1);
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [regType, setRegType] = useState("");
  const [institutionType, setInstitutionType] = useState("UNIVERSITY");
  const [educationLevel, setEducationLevel] = useState("Undergraduate (Bachelor's)");
  const [universityChoice, setUniversityChoice] = useState("Kampala University");
  const [customUniversity, setCustomUniversity] = useState("");
  const [campusChoice, setCampusChoice] = useState("Ggaba");
  const [deptChoice, setDeptChoice] = useState("Computer Science and Information Technology");
  const [customDept, setCustomDept] = useState("");
  const [yearOfStudy, setYearOfStudy] = useState("1");
  const [departmentsList, setDepartmentsList] = useState([]);

  // Forgot password & email verification states
  const [forgotMode, setForgotMode] = useState(false);
  const [forgotEmail, setForgotEmail] = useState("");
  const [verifyTokenInput, setVerifyTokenInput] = useState("");
  const [pendingVerifyEmail, setPendingVerifyEmail] = useState("");
  const [devVerifyPath, setDevVerifyPath] = useState("");
  const [verifyingLink, setVerifyingLink] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const verifiedOnceRef = useRef(false);

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

  useEffect(() => {
    return () => {
      setPassword("");
      setConfirmPassword("");
    };
  }, []);

  useEffect(() => {
    api.googleConfig().then(setGoogleCfg).catch(() => {});
    api
      .getDepartments()
      .then((d) => setDepartmentsList(Array.isArray(d) ? d : d?.results || []))
      .catch(() => setDepartmentsList([]));

    // Handle full-screen Google OAuth 2.0 redirect (#id_token=...)
    if (window.location.hash && window.location.hash.includes("id_token=")) {
      const hashParams = new URLSearchParams(window.location.hash.slice(1));
      const idToken = hashParams.get("id_token");
      const returnedState = hashParams.get("state");
      const expectedState = sessionStorage.getItem("ku_google_state");
      sessionStorage.removeItem("ku_google_state");
      sessionStorage.removeItem("ku_google_nonce");
      window.history.replaceState({}, "", window.location.pathname + window.location.search);
      if (idToken && (!expectedState || expectedState === returnedState) && !verifiedOnceRef.current) {
        verifiedOnceRef.current = true;
        setLoading(true);
        api
          .googleLogin(idToken)
          .then(() => onAuthSuccess())
          .catch((err) => setError(err.message || "Google sign-in failed."))
          .finally(() => setLoading(false));
      }
    }

    // Handle /verify-email?token=...
    const params = new URLSearchParams(window.location.search);
    const token = params.get("token");
    if (window.location.pathname === "/verify-email" && token && !verifiedOnceRef.current) {
      verifiedOnceRef.current = true;
      setVerifyingLink(true);
      setLoading(true);
      api
        .verifyEmail(token)
        .then(() => onAuthSuccess())
        .catch((err) => {
          setError(err.message || "Verification link invalid or expired.");
          setVerifyingLink(false);
        })
        .finally(() => setLoading(false));
    }
  }, [onAuthSuccess]);

  const handleGoogleClick = () => {
    setError("");
    if (!googleCfg.enabled || !googleCfg.client_id) {
      setError(
        "Google Sign-In requires GOOGLE_CLIENT_ID in .env. Please sign in with your email and password or configure GOOGLE_CLIENT_ID."
      );
      return;
    }
    const randomHex = () => {
      const arr = new Uint8Array(16);
      window.crypto.getRandomValues(arr);
      return Array.from(arr, (b) => b.toString(16).padStart(2, "0")).join("");
    };
    const nonce = randomHex();
    const state = randomHex();
    sessionStorage.setItem("ku_google_nonce", nonce);
    sessionStorage.setItem("ku_google_state", state);

    const redirectUri = `${window.location.origin}/login`;
    const authUrl = new URL("https://accounts.google.com/o/oauth2/v2/auth");
    authUrl.searchParams.set("client_id", googleCfg.client_id);
    authUrl.searchParams.set("redirect_uri", redirectUri);
    authUrl.searchParams.set("response_type", "id_token");
    authUrl.searchParams.set("scope", "openid email profile");
    authUrl.searchParams.set("prompt", "select_account");
    authUrl.searchParams.set("nonce", nonce);
    authUrl.searchParams.set("state", state);
    setLoading(true);
    window.location.href = authUrl.toString();
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    setLoading(true);
    try {
      await api.login(identifier.trim(), password);
      setPassword("");
      await onAuthSuccess();
    } catch (err) {
      setError(err.message || "Invalid credentials.");
    } finally {
      setLoading(false);
    }
  };

  const submitRegistration = async ({ skipped = false, roleOverride = "" } = {}) => {
    setError("");
    setNotice("");
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      setSignupStep(1);
      return;
    }
    const chosenRole = roleOverride || regType || "STUDENT";
    setLoading(true);
    try {
      const cleanEmail = email.trim().toLowerCase();
      const baseUser = cleanEmail.split("@")[0].replace(/[^A-Za-z0-9._-]/g, "").slice(0, 24) || "student";
      const username = `${baseUser}${Math.floor(100 + Math.random() * 900)}`;
      const finalUni = universityChoice === "Others" ? customUniversity.trim() || "Other University" : universityChoice;
      const finalDept = deptChoice === "Others" ? customDept.trim() : deptChoice;

      const payload = {
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        username,
        email: cleanEmail,
        password,
        password_confirm: confirmPassword,
        registration_type: chosenRole,
        skipped_onboarding: skipped,
      };
      if (!skipped) {
        payload.institution_type = institutionType;
        payload.education_level = chosenRole === "STUDENT" ? educationLevel : "";
        payload.university = finalUni;
        if (universityChoice === "Kampala University") {
          payload.campus = campusChoice || "Ggaba";
        }
        payload.department = finalDept;
        payload.programme = finalDept;
        if (chosenRole === "STUDENT" && yearOfStudy) {
          payload.year_of_study = Number(yearOfStudy);
        }
      }

      const res = await api.register(payload);

      if (res.verification_required) {
        setPassword("");
        setConfirmPassword("");
        setPendingVerifyEmail(cleanEmail);
        setDevVerifyPath(res.dev_verify_path || "");
        setNotice(
          `We sent a confirmation link to ${cleanEmail}. Confirm your email below to verify your account and enter your dashboard.`
        );
      } else {
        await api.login(cleanEmail, password);
        setPassword("");
        setConfirmPassword("");
        await onAuthSuccess();
      }
    } catch (err) {
      setError(err.message || "Registration failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleSignUp = async (e) => {
    e.preventDefault();
    if (signupStep === 1) {
      setError("");
      if (!firstName.trim() || !lastName.trim() || !email.trim()) {
        setError("Fill in First Name, Last Name, and Email.");
        return;
      }
      if (password.length < 8) {
        setError("Password must be at least 8 characters.");
        return;
      }
      if (password !== confirmPassword) {
        setError("Passwords do not match.");
        return;
      }
      setSignupStep(2);
      return;
    }
    if (signupStep === 2) {
      if (!regType) {
        setError("Please select your role first.");
        return;
      }
      await submitRegistration({ skipped: true, roleOverride: regType });
      return;
    }
    await submitRegistration({ skipped: false, roleOverride: regType || "STUDENT" });
  };

  const handleVerifyLinkClick = async () => {
    if (!devVerifyPath) return;
    const tokenParam = new URLSearchParams(devVerifyPath.split("?")[1] || "").get("token");
    if (!tokenParam) return;
    setLoading(true);
    setError("");
    try {
      await api.verifyEmail(tokenParam);
      setPendingVerifyEmail("");
      setDevVerifyPath("");
      await onAuthSuccess();
    } catch (err) {
      setError(err.message || "Verification failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyTokenSubmit = async (e) => {
    e.preventDefault();
    const raw = verifyTokenInput.trim();
    if (!raw) {
      setError("Paste the verification token or link from your email.");
      return;
    }
    let token = raw;
    if (raw.includes("token=")) {
      const qs = raw.includes("?") ? raw.split("?")[1] : raw;
      token = new URLSearchParams(qs).get("token") || raw;
    }
    setLoading(true);
    setError("");
    try {
      await api.verifyEmail(token.trim());
      setPendingVerifyEmail("");
      setDevVerifyPath("");
      setVerifyTokenInput("");
      await onAuthSuccess();
    } catch (err) {
      setError(err.message || "Verification failed. Check your token and try again.");
    } finally {
      setLoading(false);
    }
  };

  const handleResendVerification = async () => {
    if (!pendingVerifyEmail) return;
    setLoading(true);
    setError("");
    try {
      await api.resendVerification(pendingVerifyEmail);
      setNotice(`A fresh confirmation email has been sent to ${pendingVerifyEmail}.`);
    } catch (err) {
      setError(err.message || "Could not resend verification email.");
    } finally {
      setLoading(false);
    }
  };

  const handleForgotSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    setLoading(true);
    try {
      await api.requestPasswordReset(forgotEmail.trim());
      setNotice("If an account exists for that email, password reset instructions have been sent.");
    } catch (err) {
      setError(err.message || "Could not send reset email.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-split-shell">
        {/* Left Dark Glass Panel (Duplicating login-page.png) */}
        <div className="auth-left-panel">
          <div>
            <button
              type="button"
              onClick={() => onNavigate("/")}
              className="auth-left-brand"
              style={{ background: "transparent", border: "none", padding: 0 }}
            >
              <Activity size={24} color="#60a5fa" />
              <span>KUCONNECT AI</span>
              <span className="auth-left-badge">AI</span>
            </button>
            <div style={{ fontSize: "10px", letterSpacing: "0.08em", color: "#94a3b8", marginTop: "4px" }}>
              AI CHAT &amp; MESSENGER
            </div>
          </div>

          <div>
            <h1 className="auth-left-headline">
              Connect with
              <br />
              classmates and AI.
            </h1>
            <div className="auth-robot-circle">
              <Bot size={44} color="#ffffff" />
            </div>
          </div>

          <p style={{ margin: 0, fontSize: "14px", color: "#cbd5e1", lineHeight: 1.55 }}>
            The unified campus app to study, collaborate, and practice coding.
          </p>
        </div>

        {/* Right Crisp White Card */}
        <div className="auth-card">
          <div className="auth-tabs">
            <button
              type="button"
              onClick={() => {
                setTab("login");
                setForgotMode(false);
                setError("");
                setNotice("");
              }}
              className={`auth-tab ${tab === "login" ? "active" : ""}`}
            >
              Login
            </button>
            <button
              type="button"
              onClick={() => {
                setTab("signup");
                setForgotMode(false);
                setError("");
                setNotice("");
              }}
              className={`auth-tab ${tab === "signup" ? "active" : ""}`}
            >
              Sign Up
            </button>
          </div>

          {verifyingLink ? (
            <div style={{ textAlign: "center", padding: "32px 12px" }}>
              <CheckCircle2 size={40} color="#059669" style={{ marginBottom: "10px" }} />
              <h3 style={{ margin: "0 0 8px", fontSize: "18px" }}>Confirming Your Email...</h3>
              <p style={{ margin: 0, fontSize: "13px", color: "#64748b" }}>
                Activating your KUCONNECT account and opening your dashboard.
              </p>
            </div>
          ) : pendingVerifyEmail ? (
            <div>
              <div style={{ textAlign: "center", marginBottom: "14px" }}>
                <CheckCircle2 size={38} color="#059669" style={{ marginBottom: "6px" }} />
                <h3 style={{ margin: "0 0 6px", fontSize: "18px" }}>Confirm Your Email Address</h3>
                <p style={{ margin: 0, fontSize: "13px", color: "#475569" }}>
                  Account created for <strong>{pendingVerifyEmail}</strong>. Confirm your email to verify and access your dashboard.
                </p>
              </div>

              {notice && (
                <div style={{ background: "#ecfdf5", border: "1px solid #a7f3d0", borderRadius: "10px", padding: "10px 12px", marginBottom: "12px", color: "#065f46", fontSize: "12.5px" }}>
                  {notice}
                </div>
              )}

              {devVerifyPath && (
                <button
                  type="button"
                  disabled={loading}
                  onClick={handleVerifyLinkClick}
                  className="auth-submit-btn"
                  style={{ marginBottom: "12px" }}
                >
                  {loading ? "Confirming..." : "Confirm Email & Open Dashboard"} <ArrowRight size={16} />
                </button>
              )}

              <form onSubmit={handleVerifyTokenSubmit}>
                <div className="auth-field">
                  <label>Verification Token or Link from Email</label>
                  <div className="auth-input-wrap">
                    <Mail size={15} color="#64748b" />
                    <input
                      type="text"
                      value={verifyTokenInput}
                      onChange={(e) => setVerifyTokenInput(e.target.value)}
                      placeholder="Paste verification link or token..."
                    />
                  </div>
                </div>
                {error && <p style={{ color: "#dc2626", fontSize: "12.5px", margin: "6px 0" }}>{error}</p>}
                <button
                  type="submit"
                  disabled={loading}
                  className="ku-nav-pill"
                  style={{ width: "100%", justifyContent: "center", border: "1px solid #0f766e", color: "#0f766e", fontWeight: 700, padding: "10px" }}
                >
                  {loading ? "Verifying..." : "Confirm Email"}
                </button>
              </form>

              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: "14px", fontSize: "12.5px" }}>
                <button
                  type="button"
                  disabled={loading}
                  onClick={handleResendVerification}
                  style={{ background: "transparent", border: "none", color: "#0f766e", fontWeight: 600 }}
                >
                  Resend Verification Email
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setPendingVerifyEmail("");
                    setDevVerifyPath("");
                    setVerifyTokenInput("");
                    setSignupStep(1);
                    setTab("login");
                    setError("");
                    setNotice("");
                  }}
                  style={{ background: "transparent", border: "none", color: "#475569", fontWeight: 600 }}
                >
                  Back to Login
                </button>
              </div>
            </div>
          ) : forgotMode ? (
            <form onSubmit={handleForgotSubmit}>
              <h3 style={{ margin: "0 0 8px", fontSize: "17px" }}>Reset Password</h3>
              <p style={{ margin: "0 0 16px", fontSize: "13px", color: "#64748b" }}>
                Enter your registered student email address and we will send a reset link.
              </p>
              <div className="auth-field">
                <label>Student Email Address</label>
                <div className="auth-input-wrap">
                  <Mail size={16} color="#64748b" />
                  <input
                    type="email"
                    required
                    value={forgotEmail}
                    onChange={(e) => setForgotEmail(e.target.value)}
                    placeholder="e.g., student@ku.ac.ug"
                  />
                </div>
              </div>
              {error && <p style={{ color: "#dc2626", fontSize: "12.5px" }}>{error}</p>}
              {notice && <p style={{ color: "#059669", fontSize: "12.5px" }}>{notice}</p>}
              <button type="submit" disabled={loading} className="auth-submit-btn">
                Send Reset Link
              </button>
              <button
                type="button"
                onClick={() => setForgotMode(false)}
                style={{
                  marginTop: "12px",
                  width: "100%",
                  background: "transparent",
                  border: "none",
                  fontSize: "13px",
                  color: "#4b6bfb",
                  fontWeight: 600,
                }}
              >
                Back to Login
              </button>
            </form>
          ) : (
            <>
              <button type="button" onClick={handleGoogleClick} className="auth-google-btn">
                <svg width="18" height="18" viewBox="0 0 48 48">
                  <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
                  <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
                  <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
                  <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
                </svg>
                Continue with Google
              </button>

              <div className="auth-divider">Or connect with email</div>

              {tab === "login" ? (
                <form onSubmit={handleLogin}>
                  <div className="auth-field">
                    <label>Student Email Address</label>
                    <div className="auth-input-wrap">
                      <Mail size={16} color="#64748b" />
                      <input
                        type="text"
                        required
                        value={identifier}
                        onChange={(e) => setIdentifier(e.target.value)}
                        placeholder="e.g., student@ku.ac.ug"
                      />
                    </div>
                  </div>

                  <div className="auth-field">
                    <label>Password</label>
                    <div className="auth-input-wrap">
                      <Lock size={16} color="#64748b" />
                      <input
                        type={showPassword ? "text" : "password"}
                        required
                        autoComplete="current-password"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder="Enter your password"
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword((v) => !v)}
                        style={{ background: "transparent", border: "none", display: "flex", padding: 0 }}
                        aria-label="Toggle password visibility"
                      >
                        {showPassword ? <EyeOff size={16} color="#64748b" /> : <Eye size={16} color="#64748b" />}
                      </button>
                    </div>
                  </div>

                  <div className="auth-row-between">
                    <label style={{ display: "flex", alignItems: "center", gap: "6px", cursor: "pointer" }}>
                      <input
                        type="checkbox"
                        checked={rememberMe}
                        onChange={(e) => setRememberMe(e.target.checked)}
                      />
                      Remember me
                    </label>
                    <button
                      type="button"
                      onClick={() => setForgotMode(true)}
                      style={{ background: "transparent", border: "none", color: "#0f766e", fontWeight: 600 }}
                    >
                      Forgot password?
                    </button>
                  </div>

                  {error && <p style={{ color: "#dc2626", fontSize: "12.5px", margin: "6px 0" }}>{error}</p>}
                  {notice && <p style={{ color: "#059669", fontSize: "12.5px", margin: "6px 0" }}>{notice}</p>}

                  <button type="submit" disabled={loading} className="auth-submit-btn">
                    {loading ? "Signing in..." : "Log In"} <ArrowRight size={16} />
                  </button>

                  <p style={{ textAlign: "center", fontSize: "13px", marginTop: "16px", color: "#475569" }}>
                    Don&apos;t have an account?{" "}
                    <button
                      type="button"
                      onClick={() => {
                        setTab("signup");
                        setError("");
                      }}
                      style={{ background: "transparent", border: "none", fontWeight: 700, color: "#0f766e" }}
                    >
                      Sign Up
                    </button>
                  </p>
                </form>
              ) : (
                <form onSubmit={handleSignUp}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "10px", fontSize: "11.5px", fontWeight: 700, color: "#0f766e" }}>
                    <span>Step {signupStep} of 3</span>
                    <span>
                      {signupStep === 1 ? "Account Details" : signupStep === 2 ? "Role Selection" : "Education & University"}
                    </span>
                  </div>

                  {signupStep === 1 && (
                    <>
                      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                        <div className="auth-field">
                          <label>First Name</label>
                          <div className="auth-input-wrap">
                            <User size={15} color="#64748b" />
                            <input
                              type="text"
                              required
                              value={firstName}
                              onChange={(e) => setFirstName(e.target.value)}
                              placeholder="First name"
                            />
                          </div>
                        </div>
                        <div className="auth-field">
                          <label>Last Name</label>
                          <div className="auth-input-wrap">
                            <User size={15} color="#64748b" />
                            <input
                              type="text"
                              required
                              value={lastName}
                              onChange={(e) => setLastName(e.target.value)}
                              placeholder="Last name"
                            />
                          </div>
                        </div>
                      </div>

                      <div className="auth-field">
                        <label>Username (Email Address)</label>
                        <div className="auth-input-wrap">
                          <Mail size={16} color="#64748b" />
                          <input
                            type="email"
                            required
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                            placeholder="e.g., student@ku.ac.ug"
                          />
                        </div>
                      </div>

                      <div className="auth-field">
                        <label>Create Password</label>
                        <div className="auth-input-wrap">
                          <Lock size={16} color="#64748b" />
                          <input
                            type={showPassword ? "text" : "password"}
                            required
                            autoComplete="new-password"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            placeholder="At least 8 characters"
                          />
                        </div>
                      </div>

                      <div className="auth-field">
                        <label>Confirm Password</label>
                        <div className="auth-input-wrap">
                          <Lock size={16} color="#64748b" />
                          <input
                            type={showPassword ? "text" : "password"}
                            required
                            autoComplete="new-password"
                            value={confirmPassword}
                            onChange={(e) => setConfirmPassword(e.target.value)}
                            placeholder="Repeat your password"
                          />
                        </div>
                      </div>
                    </>
                  )}

                  {signupStep === 2 && (
                    <div style={{ marginBottom: "14px" }}>
                      <label style={{ display: "block", fontSize: "13px", fontWeight: 700, marginBottom: "8px" }}>
                        Select how you are registering
                      </label>
                      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" }}>
                        {[
                          { id: "STUDENT", label: "Student" },
                          { id: "TEACHER", label: "Teacher" },
                          { id: "LECTURER", label: "Lecturer" },
                          { id: "OTHERS", label: "Others" },
                        ].map((opt) => (
                          <button
                            key={opt.id}
                            type="button"
                            onClick={() => setRegType(opt.id)}
                            style={{
                              padding: "12px",
                              borderRadius: "10px",
                              border: regType === opt.id ? "2px solid #0f766e" : "1px solid #cbd5e1",
                              background: regType === opt.id ? "rgba(16,185,129,0.1)" : "#f8fafc",
                              fontWeight: 700,
                              fontSize: "13px",
                              color: regType === opt.id ? "#065f46" : "#334155",
                            }}
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  {signupStep === 3 && (
                    <div style={{ marginBottom: "10px" }}>
                      {(regType === "TEACHER" || regType === "LECTURER" || regType === "STUDENT") && (
                        <div className="auth-field">
                          <label>Institution Level (University or Secondary)</label>
                          <select
                            value={institutionType}
                            onChange={(e) => setInstitutionType(e.target.value)}
                            className="msg-field-input"
                            style={{ background: "#f8fafc", color: "#0f172a" }}
                          >
                            <option value="UNIVERSITY">University</option>
                            <option value="SECONDARY">Secondary School</option>
                          </select>
                        </div>
                      )}

                      {regType === "STUDENT" && (
                        <div className="auth-field">
                          <label>Education Level</label>
                          <select
                            value={educationLevel}
                            onChange={(e) => setEducationLevel(e.target.value)}
                            className="msg-field-input"
                            style={{ background: "#f8fafc", color: "#0f172a" }}
                          >
                            <option value="Undergraduate (Bachelor's)">Undergraduate (Bachelor&apos;s)</option>
                            <option value="Diploma">Diploma</option>
                            <option value="Postgraduate / Master's">Postgraduate / Master&apos;s</option>
                            <option value="Certificate">Certificate</option>
                            <option value="Others">Others</option>
                          </select>
                        </div>
                      )}

                      <div className="auth-field">
                        <label>Select University</label>
                        <select
                          value={universityChoice}
                          onChange={(e) => setUniversityChoice(e.target.value)}
                          className="msg-field-input"
                          style={{ background: "#f8fafc", color: "#0f172a" }}
                        >
                          <option value="Kampala University">Kampala University</option>
                          <option value="Makerere University">Makerere University</option>
                          <option value="Kyambogo University">Kyambogo University</option>
                          <option value="Mbarara University of Science and Technology (MUST)">
                            Mbarara University of Science and Technology (MUST)
                          </option>
                          <option value="Others">Others</option>
                        </select>
                      </div>

                      {universityChoice === "Others" && (
                        <input
                          type="text"
                          required
                          value={customUniversity}
                          onChange={(e) => setCustomUniversity(e.target.value)}
                          placeholder="Enter university name"
                          className="msg-field-input"
                          style={{ background: "#f8fafc", color: "#0f172a" }}
                        />
                      )}

                      {universityChoice === "Kampala University" && (
                        <div className="auth-field">
                          <label>Campus You Represent (Kampala University)</label>
                          <select
                            value={campusChoice}
                            onChange={(e) => setCampusChoice(e.target.value)}
                            className="msg-field-input"
                            style={{ background: "#f8fafc", color: "#0f172a" }}
                          >
                            {KU_CAMPUSES.map((c) => (
                              <option key={c.value} value={c.value}>{c.label}</option>
                            ))}
                          </select>
                        </div>
                      )}

                      <div className="auth-field">
                        <label>Department / Course</label>
                        <select
                          value={deptChoice}
                          onChange={(e) => setDeptChoice(e.target.value)}
                          className="msg-field-input"
                          style={{ background: "#f8fafc", color: "#0f172a" }}
                        >
                          <option value="Computer Science and Information Technology">
                            Computer Science and Information Technology
                          </option>
                          {(Array.isArray(departmentsList) ? departmentsList : [])
                            .filter((d) => d?.name && d.name !== "Computer Science and Information Technology")
                            .map((d) => (
                              <option key={d.id || d.name} value={d.name}>{d.name}</option>
                            ))}
                          <option value="Others">Others</option>
                        </select>
                      </div>

                      {deptChoice === "Others" && (
                        <input
                          type="text"
                          required
                          value={customDept}
                          onChange={(e) => setCustomDept(e.target.value)}
                          placeholder="Enter your department or course"
                          className="msg-field-input"
                          style={{ background: "#f8fafc", color: "#0f172a" }}
                        />
                      )}

                      {regType === "STUDENT" && (
                        <div className="auth-field">
                          <label>Year of Study</label>
                          <select
                            value={yearOfStudy}
                            onChange={(e) => setYearOfStudy(e.target.value)}
                            className="msg-field-input"
                            style={{ background: "#f8fafc", color: "#0f172a" }}
                          >
                            {[1, 2, 3, 4, 5].map((y) => (
                              <option key={y} value={y}>Year {y}</option>
                            ))}
                          </select>
                        </div>
                      )}
                    </div>
                  )}

                  {error && <p style={{ color: "#dc2626", fontSize: "12.5px", margin: "6px 0" }}>{error}</p>}

                  {signupStep === 1 && (
                    <button type="submit" className="auth-submit-btn">
                      Next <ArrowRight size={16} />
                    </button>
                  )}

                  {signupStep === 2 && (
                    <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                      {regType && (
                        <button
                          type="submit"
                          disabled={loading}
                          className="auth-submit-btn"
                          style={{ marginTop: 0 }}
                        >
                          {loading ? "Creating account..." : "Create Account"} <ArrowRight size={16} />
                        </button>
                      )}
                      <div style={{ display: "grid", gridTemplateColumns: regType === "STUDENT" ? "1fr 1fr 1fr" : "1fr 1fr", gap: "8px" }}>
                        <button
                          type="button"
                          onClick={() => {
                            setError("");
                            setSignupStep(1);
                          }}
                          className="ku-nav-pill"
                          style={{ border: "1px solid #cbd5e1", justifyContent: "center", color: "#334155" }}
                        >
                          Back
                        </button>
                        <button
                          type="button"
                          disabled={loading}
                          onClick={() => submitRegistration({ skipped: true, roleOverride: regType || "STUDENT" })}
                          className="ku-nav-pill"
                          style={{ border: "1px solid #cbd5e1", justifyContent: "center", color: "#0f766e" }}
                        >
                          Skip
                        </button>
                        {regType === "STUDENT" && (
                          <button
                            type="button"
                            onClick={() => {
                              setError("");
                              setSignupStep(3);
                            }}
                            className="ku-nav-pill"
                            style={{ border: "1px solid #0f766e", justifyContent: "center", color: "#0f766e", fontWeight: 700 }}
                          >
                            University (Next)
                          </button>
                        )}
                      </div>
                    </div>
                  )}

                  {signupStep === 3 && (
                    <div style={{ display: "flex", gap: "8px" }}>
                      <button
                        type="button"
                        onClick={() => setSignupStep(2)}
                        className="ku-nav-pill"
                        style={{ border: "1px solid #cbd5e1", color: "#334155" }}
                      >
                        Back
                      </button>
                      <button type="submit" disabled={loading} className="auth-submit-btn" style={{ flex: 1 }}>
                        {loading ? "Creating account..." : "Create Account"} <ArrowRight size={16} />
                      </button>
                    </div>
                  )}

                  <p style={{ textAlign: "center", fontSize: "13px", marginTop: "14px", color: "#475569" }}>
                    Already have an account?{" "}
                    <button
                      type="button"
                      onClick={() => {
                        setTab("login");
                        setSignupStep(1);
                        setError("");
                      }}
                      style={{ background: "transparent", border: "none", fontWeight: 700, color: "#0f766e" }}
                    >
                      Login
                    </button>
                  </p>
                </form>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
