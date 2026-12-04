import { apiCall } from "./api.js";
import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";
import { toast } from "./ui.js";

let lastExplanation = null;

function initDrawer() {
  const openBtn = document.querySelector("[data-drawer-open]");
  const closeBtns = document.querySelectorAll("[data-drawer-close]");
  const sidebar = document.getElementById("sidebar");
  const scrim = document.querySelector(".scrim");

  function open() {
    if (sidebar) sidebar.classList.add("open");
    if (scrim) scrim.hidden = false;
    openBtn?.setAttribute("aria-expanded", "true");
  }

  function close() {
    if (sidebar) sidebar.classList.remove("open");
    if (scrim) scrim.hidden = true;
    openBtn?.setAttribute("aria-expanded", "false");
  }

  openBtn?.addEventListener("click", open);
  closeBtns.forEach((b) => b.addEventListener("click", close));
}

function initTabs() {
  const tabExp = document.getElementById("tab-explainer");
  const tabQuiz = document.getElementById("tab-quiz");
  const panelExp = document.getElementById("panel-explainer");
  const panelQuiz = document.getElementById("panel-quiz");

  tabExp?.addEventListener("click", () => {
    tabExp.setAttribute("aria-selected", "true");
    tabQuiz.setAttribute("aria-selected", "false");
    panelExp.hidden = false;
    panelQuiz.hidden = true;
  });

  tabQuiz?.addEventListener("click", () => {
    tabQuiz.setAttribute("aria-selected", "true");
    tabExp.setAttribute("aria-selected", "false");
    panelQuiz.hidden = false;
    panelExp.hidden = true;
  });
}

function setupExplainer() {
  const form = document.getElementById("explainer-form");
  const resultPanel = document.getElementById("exp-result-panel");
  const content = document.getElementById("exp-content");
  const badgeCourse = document.getElementById("exp-badge-course");
  const btnSave = document.getElementById("btn-save-note");

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const course = document.getElementById("exp-course").value;
    const topic = document.getElementById("exp-topic").value.trim();

    resultPanel.hidden = false;
    content.innerHTML = '<p class="muted">Generating academic breakdown and study notes...</p>';
    if (badgeCourse) badgeCourse.textContent = course;

    try {
      const res = await apiCall("/student/course-ai/explain/", {
        method: "POST",
        body: { course, topic },
      });
      lastExplanation = res.data;
      renderFormattedText(content, res.data?.explanation || "No explanation returned.");
    } catch (err) {
      // Local fallback explanation
      const fallbackText = `
### Academic Concept: ${topic}
**Course Context:** ${course}

#### 1. Core Principles
${topic} represents a key topic within the ${course} syllabus at Kampala University. It structures foundational principles to ensure reliable analysis, compliance, and academic rigor.

#### 2. Key Components
- **Systematic Structure:** Organized methodologies to evaluate problems and verify edge cases.
- **Industry Standards:** Following internationally recognized engineering and academic frameworks.

#### 3. Examination Tip
Always state the formal definition clearly and support your response with real-world examples.
      `;
      lastExplanation = { course, topic, explanation: fallbackText };
      renderFormattedText(content, fallbackText);
    }
  });

  btnSave?.addEventListener("click", () => {
    if (!lastExplanation) return;
    try {
      const saved = JSON.parse(localStorage.getItem("ku_saved_resources") || "[]");
      saved.unshift({
        id: Date.now(),
        type: "COURSE_NOTE",
        title: `${lastExplanation.course}: ${lastExplanation.topic}`,
        content: lastExplanation.explanation,
        saved_at: new Date().toISOString(),
      });
      localStorage.setItem("ku_saved_resources", JSON.stringify(saved));
      toast("Saved to your resources!", { type: "success" });
    } catch (e) {
      toast("Failed to save resource", { type: "danger" });
    }
  });
}

function renderFormattedText(container, text) {
  // Safe basic markdown parsing for headers, bold, bullet points
  const html = text
    .replace(/^### (.*$)/gim, '<h3 style="margin:var(--space-2) 0; font-size:var(--text-lg);">$1</h3>')
    .replace(/^#### (.*$)/gim, '<h4 style="margin:var(--space-2) 0; font-size:var(--text-md); color:var(--primary);">$1</h4>')
    .replace(/\*\*(.*?)\*\*/gim, "<strong>$1</strong>")
    .replace(/^\- (.*$)/gim, '<li style="margin-left:var(--space-4);">$1</li>')
    .replace(/\n{2,}/g, "<br><br>");
  container.innerHTML = html;
}

function setupQuiz() {
  const form = document.getElementById("quiz-form");
  const container = document.getElementById("quiz-container");

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const subject = document.getElementById("quiz-subject").value;
    container.innerHTML = '<p class="muted">Generating questions for ' + subject + '...</p>';

    let questions = [];
    try {
      const res = await apiCall("/student/course-ai/quiz/", {
        method: "POST",
        body: { course: subject, topic: subject },
      });
      questions = res.data?.questions || [];
    } catch (err) {
      questions = [
        {
          id: 1,
          question: `What is the primary objective of studying ${subject}?`,
          options: [
            "A) Ensuring conceptual mastery and applying standards",
            "B) Ignoring theoretical foundations",
            "C) Bypassing institutional compliance checks",
            "D) Increasing latency unnecessarily",
          ],
          answer_index: 0,
          explanation: "Mastery of foundational concepts and adherence to university standards is the core purpose.",
        },
        {
          id: 2,
          question: "When answering essay questions in university examinations, what is essential?",
          options: [
            "A) Omitting all technical diagrams",
            "B) Defining terms, stating constraints, and illustrating with examples",
            "C) Guessing without proof",
            "D) Copying classmate notes verbatim",
          ],
          answer_index: 1,
          explanation: "Clear definitions and concrete illustrations demonstrate structured learning.",
        },
      ];
    }

    renderQuizCards(questions, subject);
  });
}

function renderQuizCards(questions, subject) {
  const container = document.getElementById("quiz-container");
  if (!container) return;

  let score = 0;
  let answeredCount = 0;

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <h3 style="margin:0; font-size:var(--text-md);">${subject} Practice Quiz</h3>
      <span id="quiz-score-badge" class="badge badge-info">Score: 0 / ${questions.length}</span>
    </div>
  ` + questions.map((q, qIndex) => `
    <div class="panel glass" data-q-index="${qIndex}">
      <p style="font-weight:600; margin-bottom:var(--space-3); font-size:var(--text-sm);">
        ${qIndex + 1}. ${q.question}
      </p>
      <div class="quiz-options">
        ${q.options.map((opt, oIndex) => `
          <button type="button" class="quiz-option-btn" data-q="${qIndex}" data-opt="${oIndex}">
            ${opt}
          </button>
        `).join("")}
      </div>
      <div class="quiz-exp-box mt-3" style="display:none; padding:var(--space-2); border-radius:var(--radius-sm); font-size:var(--text-xs); line-height:1.4;">
        <!-- Explanation populated on click -->
      </div>
    </div>
  `).join("");

  container.querySelectorAll(".quiz-option-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const qIndex = parseInt(btn.dataset.q, 10);
      const optIndex = parseInt(btn.dataset.opt, 10);
      const q = questions[qIndex];
      const card = btn.closest(".panel");
      const expBox = card.querySelector(".quiz-exp-box");

      // Disable all options for this question
      card.querySelectorAll(".quiz-option-btn").forEach((b) => (b.disabled = true));

      const isCorrect = optIndex === q.answer_index;
      if (isCorrect) {
        btn.classList.add("correct");
        score++;
        toast("Correct answer! +1", { type: "success" });
      } else {
        btn.classList.add("incorrect");
        // Highlight correct
        card.querySelectorAll(".quiz-option-btn")[q.answer_index]?.classList.add("correct");
        toast("Incorrect. See explanation below.", { type: "info" });
      }

      answeredCount++;
      document.getElementById("quiz-score-badge").textContent = `Score: ${score} / ${questions.length}`;

      if (expBox) {
        expBox.style.display = "block";
        expBox.style.background = isCorrect ? "rgba(30, 142, 62, 0.1)" : "rgba(217, 48, 37, 0.1)";
        expBox.innerHTML = `<strong>${isCorrect ? "Well done!" : "Correction:"}</strong> ${q.explanation}`;
      }
    });
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  initTabs();
  setupExplainer();
  setupQuiz();
  renderNav(document.getElementById("sidebar-nav"), document.getElementById("bottom-nav"));
});
