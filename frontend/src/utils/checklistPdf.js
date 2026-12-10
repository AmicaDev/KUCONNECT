/**
 * Converts a multi-step AI response into an offline-ready printable PDF Action Checklist
 * using the browser's native print-to-PDF engine with Kampala University branding.
 */
export function openPrintableActionChecklist(content, { title = "Kampala University Action Checklist", profile = null } = {}) {
  const rawLines = String(content || "")
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);

  const steps = [];
  for (const line of rawLines) {
    const cleaned = line.replace(/^(\d+[.)]|[-*•])\s*/, "").replace(/\*\*/g, "").trim();
    if (cleaned.length >= 6) {
      steps.push(cleaned);
    }
  }
  const checklistItems = steps.length > 0 ? steps : [String(content || "").slice(0, 500)];

  const escapeHtml = (s) =>
    String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const studentLine = profile
    ? [profile.display_name || profile.username, profile.campus ? `${profile.campus} Campus` : "", profile.programme || profile.department || ""]
        .filter(Boolean)
        .join(" · ")
    : "Kampala University Student";

  const itemsHtml = checklistItems
    .map(
      (step, i) => `
      <li class="step-row">
        <span class="checkbox-box" aria-hidden="true"></span>
        <div class="step-text"><strong>Step ${i + 1}:</strong> ${escapeHtml(step)}</div>
      </li>`
    )
    .join("");

  const html = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>${escapeHtml(title)}</title>
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      color: #0f172a;
      background: #ffffff;
      margin: 0;
      padding: 28px;
      line-height: 1.5;
    }
    .sheet {
      max-width: 760px;
      margin: 0 auto;
    }
    .header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      border-bottom: 2px solid #059669;
      padding-bottom: 14px;
      margin-bottom: 18px;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .brand img {
      width: 52px;
      height: 52px;
      border-radius: 10px;
      object-fit: cover;
    }
    h1 {
      margin: 0;
      font-size: 19px;
      color: #0f172a;
    }
    .meta {
      font-size: 12px;
      color: #475569;
      margin-top: 2px;
    }
    .print-btn {
      padding: 8px 16px;
      border: none;
      border-radius: 999px;
      background: #059669;
      color: #ffffff;
      font-weight: 700;
      font-size: 13px;
      cursor: pointer;
    }
    .checklist {
      list-style: none;
      padding: 0;
      margin: 0;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .step-row {
      display: flex;
      align-items: flex-start;
      gap: 12px;
      padding: 10px 12px;
      border: 1px solid #cbd5e1;
      border-radius: 10px;
      page-break-inside: avoid;
    }
    .checkbox-box {
      width: 18px;
      height: 18px;
      border: 2px solid #059669;
      border-radius: 4px;
      flex-shrink: 0;
      margin-top: 2px;
    }
    .step-text {
      font-size: 13.5px;
    }
    .footer {
      margin-top: 22px;
      padding-top: 12px;
      border-top: 1px dashed #cbd5e1;
      font-size: 11.5px;
      color: #475569;
    }
    @media print {
      .print-btn { display: none !important; }
      body { padding: 12px; }
    }
  </style>
</head>
<body>
  <div class="sheet">
    <div class="header">
      <div class="brand">
        <img src="${window.location.origin}/images/ku-app-icon-192.png" alt="Kampala University" />
        <div>
          <h1>${escapeHtml(title)}</h1>
          <div class="meta">${escapeHtml(studentLine)} · Generated ${new Date().toLocaleDateString()}</div>
        </div>
      </div>
      <button class="print-btn" onclick="window.print()">Save / Print PDF</button>
    </div>
    <ul class="checklist">${itemsHtml}</ul>
    <div class="footer">
      <strong>KU Connect Official Note:</strong> Always verify office room numbers, fee deadlines, and exam circulars at the Kampala University Academic Registrar / Bursar office or <a href="https://www.ku.ac.ug">www.ku.ac.ug</a>.
    </div>
  </div>
</body>
</html>`;

  const win = window.open("", "_blank", "width=860,height=720");
  if (!win) return false;
  win.document.open();
  win.document.write(html);
  win.document.close();
  return true;
}
