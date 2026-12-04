import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "../../frontend");

const series = (n) => Array.from({ length: n }, (_, i) => ({ date: `2026-11-${String(i + 1).padStart(2, "0")}`, count: (i * 7) % 11 }));
const OVERVIEW = (days) => ({
  period: { days, start: "2026-10-01" },
  kpis: {
    conversations: 1234, conversations_today: 40, questions: 5120, questions_today: 160,
    answer_attempts: 4000, answered: 3000, unanswered: 700, resolution_rate: 0.75,
    helpful_rate: 0.9123, thumbs_up: 300, thumbs_down: 29, escalation_offers: 210,
    escalation_rate: 0.0525, avg_support_score: 0.71, avg_response_seconds: 2.4,
    active_users: 410, active_guests: 380, tickets_created: 55, open_tickets: 12,
    open_gaps: 23, provider_failures: 3
  },
  series: { conversations: series(days), questions: series(days), hourly_questions: Array.from({ length: 24 }, (_, i) => (i % 7) * 3) },
  breakdowns: {
    categories: [{ label: "fees", count: 400 }, { label: "admissions", count: 300 }],
    languages: [{ label: "en", count: 4000 }, { label: "sw", count: 1120 }],
    ai_vs_staff: { answered_by_ai: 3000, handed_to_staff: 55, unanswered: 700 },
    feedback_reasons: [{ label: "OUTDATED", count: 12 }, { label: "INCORRECT", count: 9 }]
  },
  definitions: {
    resolution_rate: "Share of question answers that came from verified records. Not confirmed by the person.",
    helpful_rate: "x", escalation_rate: "x", unanswered: "x", avg_support_score: "x", avg_response_seconds: "x"
  }
});

const DATA = {
  questions: {
    most_asked_answered: [{ topic: "How do I pay my tuition fees?", count: 800 }, { topic: "Application steps", count: 410 }],
    top_gaps: [{ question: "How much is hostel accommodation?", count: 312, category: "accommodation", status: "NEW", language: "en" }]
  },
  "knowledge-health": {
    by_status: { PUBLISHED: 184, VERIFIED: 3, PENDING_REVIEW: 12, DRAFT: 40, EXPIRED: 5, ARCHIVED: 2 },
    public_now: 184, due_for_review_30_days: 9, gaps: { new: 20, under_review: 3 },
    most_problematic_area: "accommodation", most_requested_missing: "How much is hostel accommodation?"
  },
  "ai-performance": {
    resolution_rate: 0.75, helpful_rate: 0.91, unanswered_rate: 0.175, escalation_rate: 0.05,
    negative_feedback: 29, avg_response_seconds: 2.4, avg_support_score: 0.71, source_mix: [],
    degraded_answers: 4, grounding_replacements: 2,
    providers: [{ provider: "openai", calls: 3000, failures: 3, failure_rate: 0.001, avg_latency_ms: 900, prompt_tokens: 120000, completion_tokens: 30000 }]
  },
  tickets: {
    by_status: { OPEN: 8 }, open: 12, open_unassigned: 5, open_urgent: 1, avg_open_age_hours: 31.5,
    open_by_department: [{ department: "Finance", count: 7 }, { department: "ICT Support", count: 5 }],
    created_in_period: 55
  },
  chats: {
    active_last_15_minutes: 4,
    recent: [{ category: "fees", language: "en", messages: 6, last_band: "high", signed_in: true, last_activity: "2026-11-10T09:30:00Z" }]
  }
};

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1:8799");
  const p = url.pathname;
  if (p === "/api/v1/auth/session/") {
    res.writeHead(200, { "Content-Type": "application/json" });
    return res.end(JSON.stringify({ success: true, data: { authenticated: true, user: { role: "ADMIN", display_name: "A" }, guest: false } }));
  }
  const match = p.match(/^\/api\/v1\/analytics\/([\w\-]+)\/$/);
  if (match) {
    const name = match[1];
    const days = parseInt(url.searchParams.get("days") || "30", 10);
    const data = name === "overview" ? OVERVIEW(days) : DATA[name];
    res.writeHead(200, { "Content-Type": "application/json" });
    return res.end(JSON.stringify({ success: true, data }));
  }
  // Serve static files
  let filePath = path.join(ROOT, p);
  if (!path.extname(filePath) && p !== "/") filePath += ".html";
  if (!fs.existsSync(filePath)) {
    res.writeHead(404);
    return res.end("Not Found");
  }
  const ext = path.extname(filePath);
  const mime = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml", ".json": "application/json" }[ext] || "text/plain";
  res.writeHead(200, { "Content-Type": mime });
  fs.createReadStream(filePath).pipe(res);
});

server.listen(8799, "127.0.0.1", async () => {
  const chromePath = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
  const chrome = spawn(chromePath, [
    "--headless=new",
    "--remote-debugging-port=9222",
    "--disable-gpu",
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--user-data-dir=" + path.join(ROOT, "../scratch/chrome-profile"),
    "http://127.0.0.1:8799/admin/dashboard"
  ]);
  chrome.stdout.on("data", (d) => console.log("chrome stdout:", d.toString()));
  chrome.stderr.on("data", (d) => console.log("chrome stderr:", d.toString()));

  await new Promise(r => setTimeout(r, 1500));

  try {
    const listRes = await fetch("http://127.0.0.1:9222/json");
    const targets = await listRes.json();
    const pageTarget = targets.find(t => t.type === "page" && t.url.includes("8799"));
    if (!pageTarget) {
      console.error("Page target not found:", targets);
      process.exit(1);
    }
    const ws = new WebSocket(pageTarget.webSocketDebuggerUrl);
    let msgId = 1;
    const send = (method, params = {}) => new Promise((resolve, reject) => {
      const id = msgId++;
      const handler = (evt) => {
        const data = JSON.parse(evt.data);
        if (data.id === id) {
          ws.removeEventListener("message", handler);
          if (data.error) reject(data.error);
          else resolve(data.result);
        }
      };
      ws.addEventListener("message", handler);
      ws.send(JSON.stringify({ id, method, params }));
    });

    await new Promise((r) => ws.addEventListener("open", r));
    await send("Page.enable");
    await send("Runtime.enable");

    // Wait 2 seconds for rendering
    await new Promise(r => setTimeout(r, 2000));

    for (const pageUrl of [
      "/admin/dashboard",
      "/admin/knowledge",
      "/admin/gaps",
      "/admin/tickets",
      "/admin/feedback",
      "/admin/ai-settings",
      "/admin/users",
      "/admin/moderation",
      "/notifications",
      "/my-ku",
      "/programmes",
      "/calendar",
      "/directory",
      "/profile",
      "/settings",
      "/messages",
      "/groups",
      "/home",
      "/discover",
      "/course-ai",
      "/saved",
      "/study-rooms",
      "/projects"
    ]) {
      console.log(`\n--- Testing ${pageUrl} ---`);
      await send("Page.navigate", { url: `http://127.0.0.1:8799${pageUrl}` });
      await new Promise(r => setTimeout(r, 1200));

      for (const w of [320, 375, 820, 1440]) {
        await send("Emulation.setDeviceMetricsOverride", {
          width: w, height: 900, deviceScaleFactor: 1, mobile: w < 800
        });
        await new Promise(r => setTimeout(r, 200));

        const evalRes = await send("Runtime.evaluate", {
          expression: "document.documentElement.scrollWidth - document.documentElement.clientWidth",
          returnByValue: true
        });

        const over = evalRes.result.value;
        if (over > 0) {
          console.error(`FAIL: ${pageUrl} at ${w}px overflows by ${over}px!`);
        } else {
          console.log(`PASS: ${pageUrl} at ${w}px: overflow = 0`);
        }
      }
    }

    ws.close();
  } catch (err) {
    console.error("Error:", err);
  } finally {
    chrome.kill();
    server.close();
    process.exit(0);
  }
});
