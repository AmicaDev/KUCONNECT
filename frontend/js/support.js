// "Contact KU support": a ticket form in a native dialog. Used from the chat.
import { ApiError, apiRequest } from "./api.js";

let departments = null;
const make = (tag, className, text) => { const n = document.createElement(tag); if (className) n.className = className; if (text !== undefined) n.textContent = text; return n; };

function field(id, label, control, hint) {
  const wrap = make("div", "field");
  const l = make("label", "", label); l.htmlFor = id;
  control.id = id; control.name = id;
  const err = make("span", "error-text"); err.id = id + "-err"; err.dataset.errorFor = id;
  wrap.append(l, control);
  if (hint) wrap.append(make("span", "hint", hint));
  wrap.append(err);
  return wrap;
}

export async function openTicketDialog({ sessionId = null, subject = "", guest = false } = {}) {
  if (!departments) {
    try { departments = await apiRequest("/support/departments/"); } catch (error) { departments = []; }
  }
  const dialog = make("dialog", "modal");
  dialog.setAttribute("aria-labelledby", "ticket-title");
  const title = make("h2", "", "Contact KU support"); title.id = "ticket-title";
  const form = make("form"); form.noValidate = true;
  const alert = make("p", "error-text"); alert.setAttribute("role", "alert");

  const dept = make("select", "select");
  dept.append(new Option("Not sure: let KU choose", ""));
  departments.forEach((d) => dept.append(new Option(d.name, d.slug)));
  const subj = make("input", "input"); subj.maxLength = 150; subj.value = subject.slice(0, 150);
  const desc = make("textarea", "textarea"); desc.maxLength = 4000; desc.rows = 5;
  desc.placeholder = "Describe what you need. Do not include passwords.";
  form.append(field("department", "Who should handle this?", dept), field("subject", "Subject", subj), field("description", "What do you need help with?", desc));
  if (guest) {
    const name = make("input", "input"); name.autocomplete = "name";
    const email = make("input", "input"); email.type = "email"; email.autocomplete = "email"; email.inputMode = "email";
    form.append(field("requester_name", "Your name", name), field("requester_email", "Your email", email, "We reply to this address."));
  }
  const number = make("input", "input"); number.autocomplete = "off";
  form.append(field("student_number", "Student number (optional)", number));
  let include = null;
  if (sessionId) {
    const label = make("label", "toggle");
    include = make("input"); include.type = "checkbox"; include.checked = true; include.name = "include_conversation";
    label.append(include, make("span", "track"), make("span", "", "Include this chat so staff do not need to ask again"));
    form.append(label);
  }
  const actions = make("div", "modal-actions");
  const cancel = make("button", "btn btn-ghost", "Cancel"); cancel.type = "button";
  const submit = make("button", "btn btn-primary", "Send request"); submit.type = "submit";
  actions.append(cancel, submit);
  form.append(alert, actions);
  dialog.append(title, form);
  document.body.append(dialog);
  const close = () => { dialog.close(); dialog.remove(); };
  cancel.addEventListener("click", close);
  dialog.addEventListener("cancel", (e) => { e.preventDefault(); close(); });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    form.querySelectorAll("[data-error-for]").forEach((n) => { n.textContent = ""; });
    form.querySelectorAll("[aria-invalid]").forEach((n) => n.removeAttribute("aria-invalid"));
    alert.textContent = "";
    submit.disabled = true;
    const body = Object.fromEntries(new FormData(form));
    delete body.include_conversation;
    Object.keys(body).forEach((k) => { if (body[k] === "") delete body[k]; });
    if (sessionId) { body.session_id = sessionId; body.include_conversation = include.checked; }
    try {
      const result = await apiRequest("/support/tickets/", { method: "POST", body });
      form.replaceChildren();
      title.textContent = "Request sent";
      const done = make("p", "", `Your request number is ${result.number}. It was sent to ${result.department}. We emailed a confirmation, so please keep the number.`);
      const ok = make("button", "btn btn-primary", "Close"); ok.type = "button"; ok.addEventListener("click", close);
      form.append(done, ok); ok.focus();
    } catch (error) {
      if (!(error instanceof ApiError)) throw error;
      let focus = null;
      for (const item of error.errors || []) {
        const slot = form.querySelector(`[data-error-for="${CSS.escape(item.field)}"]`);
        if (slot) { slot.textContent = item.detail; const input = form.elements[item.field]; input?.setAttribute("aria-invalid", "true"); focus = focus || input; }
        else alert.textContent = item.detail;
      }
      if (!error.errors.length) alert.textContent = error.status === 429 ? "You have sent several requests recently. Please wait before sending another." : error.message;
      (focus || alert).focus?.();
    } finally { submit.disabled = false; }
  });
  dialog.showModal();
  subj.focus();
}
