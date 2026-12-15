import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  ArrowUp,
  Atom,
  Award,
  BookOpen,
  Bot,
  CheckCircle2,
  MapPin,
  MessageSquare,
  Trophy,
} from "lucide-react";
import { api } from "../api";

export function HomePage({ authenticated, user, onNavigate }) {
  const [appearance, setAppearance] = useState({
    hero_slideshow_enabled: false,
    hero_slide_interval_ms: 5000,
    slides: [],
  });
  const [slideIdx, setSlideIdx] = useState(0);
  const [activeNav, setActiveNav] = useState("features");

  useEffect(() => {
    api
      .getSiteAppearance()
      .then((data) => {
        if (data) setAppearance(data);
      })
      .catch(() => {});
  }, []);

  const slides = Array.isArray(appearance?.slides) ? appearance.slides.slice(0, 6) : [];
  useEffect(() => {
    if (!appearance?.hero_slideshow_enabled || slides.length <= 1) return;
    const ms = Math.max(2000, Number(appearance.hero_slide_interval_ms || 5000));
    const timer = setInterval(() => {
      setSlideIdx((prev) => (prev + 1) % slides.length);
    }, ms);
    return () => clearInterval(timer);
  }, [appearance?.hero_slideshow_enabled, appearance?.hero_slide_interval_ms, slides.length]);

  const activeSlide =
    slides.length > 0
      ? appearance.hero_slideshow_enabled
        ? slides[slideIdx % slides.length]
        : slides[0]
      : null;
  const heroBg = activeSlide?.url || "/images/hackathon.jpg";
  const slideLayers = slides.length > 0 ? (appearance.hero_slideshow_enabled ? slides : [slides[0]]) : [{ id: "default", url: "/images/hackathon.jpg" }];
  const activeLayerIdx = appearance.hero_slideshow_enabled && slides.length > 0 ? slideIdx % slides.length : 0;

  return (
    <div id="top" className="home-page">
      {/* Hero Section */}
      <section className="home-hero-wrap" data-active-bg={heroBg}>
        {/* Layered slideshow: gentle shadow cross-fade between slides */}
        <div className="home-hero-slides" aria-hidden="true">
          {slideLayers.map((s, idx) => (
            <div
              key={s.id || idx}
              className={`home-hero-slide ${idx === activeLayerIdx ? "active" : ""}`}
              style={{ backgroundImage: `url("${s.url}")` }}
            />
          ))}
          <div className="home-hero-slide-shade" />
        </div>
        {/* Top Borderless Navbar */}
        <header className="home-navbar">
          <a href="#top" className="home-brand">
            <img src="/images/ku-official-logo.png" alt="Kampala University (Original)" />
            <div>
              <div className="home-brand-title">KuEnquiry AI</div>
              <div className="home-brand-sub">AI CHAT &amp; MESSENGER</div>
            </div>
          </a>

          <nav className="home-nav-links">
            <a
              href="#features"
              onClick={() => setActiveNav("features")}
              className={activeNav === "features" ? "active" : ""}
            >
              Features
            </a>
            <a
              href="#ai-tutor"
              onClick={() => setActiveNav("ai-tutor")}
              className={activeNav === "ai-tutor" ? "active" : ""}
            >
              AI Tutor
            </a>
            <a
              href="#campus-groups"
              onClick={() => setActiveNav("campus-groups")}
              className={activeNav === "campus-groups" ? "active" : ""}
            >
              Campus Groups
            </a>
            <a
              href="#quizzes"
              onClick={() => setActiveNav("quizzes")}
              className={activeNav === "quizzes" ? "active" : ""}
            >
              CS Quizzes
            </a>
          </nav>

          <div className="home-nav-actions">
            {authenticated ? (
              <>
                <button type="button" onClick={() => onNavigate("/chatbot")} className="home-login-link">
                  AI Chat
                </button>
                <button type="button" onClick={() => onNavigate("/messages")} className="home-nav-pill-btn">
                  Open Messenger
                </button>
              </>
            ) : (
              <>
                <button type="button" onClick={() => onNavigate("/login")} className="home-login-link">
                  Log In
                </button>
                <button type="button" onClick={() => onNavigate("/register")} className="home-nav-pill-btn">
                  Get Started
                </button>
              </>
            )}
          </div>
        </header>

        {/* Center Hero Headline */}
        <div className="home-hero-center">
          <h1 className="home-hero-title">
            Welcome to the
            <br />
            KuEnquiry <span className="home-hero-title-accent">AI Hub</span>
          </h1>
          <p className="home-hero-subtitle">
            For all students with any enquiry at Any University, featuring quizzes in different
            campuses, particularly Kampala University, Luwero, Jinja, Ggaba, Masaka, and Mutundwe.
          </p>
          <div className="home-hero-cta">
            {authenticated ? (
              <>
                <button type="button" onClick={() => onNavigate("/chatbot")} className="home-cta-link emerald">
                  <span>Launch AI Tutor</span>
                  <ArrowRight size={17} className="home-cta-arrow" />
                </button>
                <button type="button" onClick={() => onNavigate("/messages")} className="home-cta-link">
                  <MessageSquare size={17} />
                  <span>Open Messenger</span>
                </button>
                <button type="button" onClick={() => onNavigate("/quizzes")} className="home-cta-link">
                  <Award size={17} />
                  <span>CS Quizzes</span>
                </button>
              </>
            ) : (
              <>
                <button type="button" onClick={() => onNavigate("/register")} className="home-cta-link emerald">
                  <span>Get Started</span>
                  <ArrowRight size={17} className="home-cta-arrow" />
                </button>
                <button type="button" onClick={() => onNavigate("/login")} className="home-cta-link">
                  <span>Sign In</span>
                </button>
              </>
            )}
          </div>
        </div>

        {/* Bottom 3 Feature Cards + Overview Tagline */}
        <div>
          <div id="features" className="home-cards-grid">
            <div className="home-glass-card">
              <div className="home-glass-card-head">
                <MapPin size={20} color="#10b981" />
                <span>Connect, Ask, and Challenge</span>
              </div>
              <p>
                Supports all student enquiries at Any University, hosting live peer Q&amp;As,
                institutional directories, and support threads.
              </p>
            </div>

            <div className="home-glass-card">
              <div className="home-glass-card-head">
                <CheckCircle2 size={20} color="#10b981" />
                <span>Dynamic Campus Quizzes</span>
              </div>
              <p>
                Test your knowledge with competitive and course-specific quizzes across different
                campuses, including Kampala University, Luwero, Jinja, Ggaba, Masaka, and Mutundwe.
              </p>
            </div>

            <div className="home-glass-card">
              <div className="home-glass-card-head">
                <Atom size={20} color="#10b981" />
                <span>Innovations &amp; Events</span>
              </div>
              <p>
                Join academic tournaments, science hackathons, and collaborative projects.
              </p>
            </div>
          </div>

          <p className="home-hero-tagline">
            KuEnquiry AI: For all students with any enquiry at Any University, featuring quizzes in
            different campuses, particularly Kampala University, Luwero, Jinja, Ggaba, Masaka, and
            Mutundwe.
          </p>
          {slides.length > 1 && appearance.hero_slideshow_enabled && (
            <div className="home-slide-dots" aria-label="Home background slideshow controls">
              {slides.map((s, idx) => (
                <button
                  key={s.id || idx}
                  type="button"
                  onClick={() => setSlideIdx(idx)}
                  className={`home-slide-dot ${slideIdx % slides.length === idx ? "active" : ""}`}
                  title={s.title || `Slide ${idx + 1}`}
                />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Scrollable Section: AI Tutor */}
      <section id="ai-tutor" className="home-section">
        <h2 className="home-section-title">Grounded AI Tutor &amp; Preserved Conversations</h2>
        <p className="home-section-sub">
          Powered by live Google Gemini AI grounded strictly in verified Kampala University records.
          Every past conversation is saved so you can revisit tuition breakdowns, bank accounts, and
          admission guidance anytime.
        </p>
        <div className="home-cards-grid">
          <div className="home-glass-card">
            <div className="home-glass-card-head">
              <Bot size={20} color="#10b981" />
              <span>Verified University Knowledge</span>
            </div>
            <p>
              Ask about Computer Science tuition, Nursing intakes, DFCU/Equity accounts, or hostel
              fees and receive cited official answers.
            </p>
          </div>
          <div className="home-glass-card">
            <div className="home-glass-card-head">
              <MessageSquare size={20} color="#10b981" />
              <span>Peer Messenger &amp; Voice</span>
            </div>
            <p>
              Collaborate with classmates in real time, share notes and equations, and use live TTS
              audio reading and voice dictation.
            </p>
          </div>
          <div className="home-glass-card">
            <div className="home-glass-card-head">
              <BookOpen size={20} color="#10b981" />
              <span>Sign In Required</span>
            </div>
            <p>
              Your conversations, study groups, and quiz attempts stay private and linked to your
              verified student account.
            </p>
          </div>
        </div>
      </section>

      {/* Scrollable Section: Campus Groups */}
      <section id="campus-groups" className="home-section-alt">
        <div className="home-section">
          <h2 className="home-section-title">Connected Campuses &amp; Study Circles</h2>
          <p className="home-section-sub">
            Collaborate across all Kampala University campuses and partner universities.
          </p>
          <div className="home-campus-grid">
            {[
              { name: "Ggaba Main Campus", desc: "Lake View Campus · Kawuku Ggaba Bypass" },
              { name: "Luwero Campus", desc: "Regional Academic & Study Centre" },
              { name: "Jinja Campus", desc: "Jinja-Iganga Highway near Mailo Mbiiri" },
              { name: "Masaka Campus", desc: "New Kkumbu-Kyotera-Mutukula Road" },
              { name: "Mutundwe Campus", desc: "School of Nursing & Graduate School" },
              { name: "Any University", desc: "Open peer Q&As & Computer Science challenges" },
            ].map((c) => (
              <div key={c.name} className="home-campus-pill">
                <h4>{c.name}</h4>
                <p>{c.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Scrollable Section: Computer Science Department Quizzes */}
      <section id="quizzes" className="home-section">
        <h2 className="home-section-title">Computer Science Department Quizzes</h2>
        <p className="home-section-sub">
          Sharpen your problem-solving skills in Data Structures &amp; Algorithms, Python &amp; Web
          Engineering, PostgreSQL Databases, Networks, and Operating Systems.
        </p>
        <div style={{ display: "flex", gap: "12px", flexWrap: "wrap" }}>
          <button
            type="button"
            onClick={() => onNavigate(authenticated ? "/quizzes" : "/login")}
            className="ku-btn-primary"
          >
            <Trophy size={16} />
            {authenticated ? "Solve CS Quizzes Now" : "Sign In to Start Quizzes"}
          </button>
          <a href="#top" className="ku-btn-glass">
            <ArrowUp size={16} />
            Back to Top
          </a>
        </div>
      </section>

      {/* Footer */}
      <footer className="home-footer">
        <p style={{ margin: "0 0 8px", color: "#e2e8f0", fontWeight: 600 }}>
          KuEnquiry AI: For all students with any enquiry at Any University, featuring quizzes in
          different campuses, particularly Kampala University, Luwero, Jinja, Ggaba, Masaka, and
          Mutundwe.
        </p>
        <p style={{ margin: 0 }}>
          {user ? `Signed in as ${user.display_name || user.username}` : "Register and confirm your email to unlock AI Tutor, Messenger, and Quizzes."}
        </p>
      </footer>
    </div>
  );
}
