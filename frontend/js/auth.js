import { ApiError, apiCall, apiRequest } from "./api.js";
import { registerServiceWorker } from "./pwa.js";
import { initTheme } from "./theme.js";
import { icon } from "./icons.js";
import { toast } from "./ui.js";

function setupPage() {
  initTheme(document.querySelector("[data-theme-toggle]"));
  document.querySelectorAll("[data-icon]").forEach((el) => el.prepend(icon(el.dataset.icon)));
  registerServiceWorker();
}

const query = () => new URLSearchParams(location.search);

// Only allow same-site relative redirects such as "/account".
function safeNext(fallback) {
  const next = query().get("next");
  return next && /^\/(?!\/)/.test(next) ? next : fallback;
}

function alertBox(form) {
  return form.closest("section").querySelector("[data-form-alert]");
}

function showAlert(form, message, { type = "error", link } = {}) {
  const box = alertBox(form);
  box.dataset.type = type;
  box.replaceChildren(document.createTextNode(message));
  if (link) {
    box.append(" ");
    const a = document.createElement("a");
    a.href = link.href;
    a.textContent = link.text;
    box.append(a);
  }
  box.hidden = false;
}

function clearErrors(form) {
  alertBox(form).hidden = true;
  form.querySelectorAll("[data-error-for]").forEach((el) => { el.textContent = ""; });
  form.querySelectorAll("[aria-invalid]").forEach((el) => {
    el.removeAttribute("aria-invalid");
    el.removeAttribute("aria-describedby");
  });
}

function applyErrors(form, error) {
  const general = [];
  let firstInvalid = null;
  for (const item of error.errors || []) {
    const slot = form.querySelector('[data-error-for="' + CSS.escape(item.field) + '"]');
    const input = slot && form.elements[item.field];
    if (slot && input) {
      slot.textContent = slot.textContent ? slot.textContent + " " + item.detail : item.detail;
      input.setAttribute("aria-invalid", "true");
      input.setAttribute("aria-describedby", slot.id);
      firstInvalid = firstInvalid || input;
    } else {
      general.push(item.detail);
    }
  }
  if (!firstInvalid) showAlert(form, general[0] || error.message);
  (firstInvalid || alertBox(form)).focus?.();
  return Boolean(firstInvalid);
}

function bindForm(form, handler) {
  const button = form.querySelector('button[type="submit"]');
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearErrors(form);
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    try {
      await handler(Object.fromEntries(new FormData(form)));
    } catch (error) {
      if (error instanceof ApiError) applyErrors(form, error);
      else showAlert(form, "Something went wrong. Please try again.");
    } finally {
      button.disabled = false;
      button.removeAttribute("aria-busy");
    }
  });
}

export function initLogin() {
  setupPage();
  const form = document.getElementById("login-form");
  const params = query();
  if (params.get("registered")) showAlert(form, "Account created. You can sign in now.", { type: "success" });
  if (params.get("reset")) showAlert(form, "Password updated. Sign in with your new password.", { type: "success" });
  if (params.get("verified")) showAlert(form, "Email verified. You can sign in now.", { type: "success" });
  bindForm(form, async (values) => {
    try {
      await apiRequest("/auth/login/", { method: "POST", body: values });
    } catch (error) {
      if (error instanceof ApiError && error.hasCode("email_not_verified")) {
        showAlert(form, error.errors[0].detail, { link: { href: "/verify-email", text: "Send a new verification link" } });
        return;
      }
      throw error;
    }
    location.assign(safeNext("/account"));
  });
}

export function initRegister() {
  setupPage();
  const form = document.getElementById("register-form");
  bindForm(form, async (values) => {
    const consent = form.querySelector("#consent");
    if (consent && !consent.checked) {
      showAlert(form, "You must agree to the Terms of Service and Privacy Policy under Uganda's Data Protection and Privacy Act, 2019 to create an account.");
      return;
    }
    const data = await apiRequest("/auth/register/", { method: "POST", body: values });
    location.assign(data.verification_required ? "/verify-email?sent=1" : "/login?registered=1");
  });
}

export function initForgot() {
  setupPage();
  const form = document.getElementById("forgot-form");
  bindForm(form, async (values) => {
    const result = await apiCall("/auth/password-reset/", { method: "POST", body: values });
    form.hidden = true;
    showAlert(form, result.message, { type: "success" });
  });
}

export function initReset() {
  setupPage();
  const form = document.getElementById("reset-form");
  const params = query();
  if (!params.get("uid") || !params.get("token")) {
    form.hidden = true;
    showAlert(form, "This reset link is incomplete.", { link: { href: "/forgot-password", text: "Request a new one" } });
    return;
  }
  bindForm(form, async (values) => {
    await apiRequest("/auth/password-reset/confirm/", {
      method: "POST",
      body: { ...values, uid: params.get("uid"), token: params.get("token") },
    });
    location.assign("/login?reset=1");
  });
}

export function initVerify() {
  setupPage();
  const form = document.getElementById("resend-form");
  const status = document.getElementById("verify-status");
  const token = query().get("token");
  const resend = () => { form.hidden = false; };
  if (token) {
    status.textContent = "Verifying your email…";
    apiRequest("/auth/verify-email/", { method: "POST", body: { token } })
      .then(() => location.assign("/login?verified=1"))
      .catch((error) => {
        status.textContent = error instanceof ApiError && error.errors[0] ? error.errors[0].detail : error.message;
        resend();
      });
  } else {
    status.textContent = query().get("sent")
      ? "Check your email for a verification link. It can take a few minutes to arrive."
      : "Enter your email and we will send a new verification link.";
    resend();
  }
  bindForm(form, async (values) => {
    const result = await apiCall("/auth/resend-verification/", { method: "POST", body: values });
    showAlert(form, result.message, { type: "success" });
  });
}

export async function initAccount() {
  setupPage();
  const status = document.getElementById("account-status");
  let session;
  try {
    session = await apiRequest("/auth/session/");
  } catch (error) {
    status.textContent = error.message;
    return;
  }
  if (!session.authenticated) {
    location.replace("/login?next=/account");
    return;
  }
  const user = session.user;
  document.getElementById("account-name").textContent = user.display_name;
  document.getElementById("account-email").textContent = user.email;
  document.getElementById("account-username").textContent = user.username;
  document.getElementById("account-role").textContent = user.role.replace("_", " ").toLowerCase();
  document.getElementById("account-verified").textContent = user.email_verified ? "Yes" : "No";
  status.hidden = true;
  document.getElementById("account-panel").hidden = false;

  document.getElementById("logout-button").addEventListener("click", async () => {
    try {
      await apiRequest("/auth/logout/", { method: "POST" });
      location.assign("/");
    } catch (error) {
      toast(error.message, { type: "error" });
    }
  });
  const form = document.getElementById("password-form");
  bindForm(form, async (values) => {
    await apiRequest("/auth/password-change/", { method: "POST", body: values });
    form.reset();
    toast("Password changed.", { type: "success" });
  });
}
