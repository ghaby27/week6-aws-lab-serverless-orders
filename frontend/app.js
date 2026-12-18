// Onward Logistics web app: customers place and follow orders, riders
// complete deliveries with a photo. No framework and no build step.
//
// Sign-in talks to Cognito directly; every API call carries the Cognito ID
// token. Tokens are kept in sessionStorage, so they end with the tab.
// Page text that comes from users is always set with textContent, never as HTML.
"use strict";

const CFG = window.ONWARD || {};
const $ = (sel) => document.querySelector(sel);
const store = sessionStorage;

// ---------------------------------------------------------------------------
// Cognito
// ---------------------------------------------------------------------------
async function cognito(action, body) {
  const res = await fetch(`https://cognito-idp.${CFG.region}.amazonaws.com/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-amz-json-1.1",
      "X-Amz-Target": `AWSCognitoIdentityProviderService.${action}`,
    },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.message || data.__type || res.statusText);
  return data;
}

function claims(idToken) {
  const part = idToken.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
  return JSON.parse(decodeURIComponent(escape(atob(part))));
}

function saveSession(result) {
  store.setItem("idToken", result.IdToken);
  if (result.RefreshToken) store.setItem("refreshToken", result.RefreshToken);
}

async function idToken() {
  const token = store.getItem("idToken");
  if (!token) return null;
  if (claims(token).exp * 1000 > Date.now() + 60_000) return token;
  const refresh = store.getItem("refreshToken");
  if (!refresh) return null;
  try {
    const { AuthenticationResult } = await cognito("InitiateAuth", {
      AuthFlow: "REFRESH_TOKEN_AUTH",
      ClientId: CFG.clientId,
      AuthParameters: { REFRESH_TOKEN: refresh },
    });
    saveSession(AuthenticationResult);
    return AuthenticationResult.IdToken;
  } catch {
    return null;
  }
}

let pending = {}; // email and Cognito session between steps of sign-in or sign-up

async function signIn(email, password) {
  const out = await cognito("InitiateAuth", {
    AuthFlow: "USER_PASSWORD_AUTH",
    ClientId: CFG.clientId,
    AuthParameters: { USERNAME: email, PASSWORD: password },
  });
  if (out.ChallengeName === "NEW_PASSWORD_REQUIRED") {
    pending = { email, session: out.Session };
    return showForm("new-password");
  }
  saveSession(out.AuthenticationResult);
  start();
}

// ---------------------------------------------------------------------------
// API
// ---------------------------------------------------------------------------
async function api(method, path, body) {
  const token = await idToken();
  if (!token) { signOut("Please sign in again."); throw new Error("Signed out"); }
  const res = await fetch(CFG.apiUrl.replace(/\/$/, "") + path, {
    method,
    headers: { Authorization: token, ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.message || `Request failed (${res.status})`);
  return data;
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------
function notify(text, isError = false) {
  const el = $("#notice");
  el.textContent = text;
  el.className = isError ? "error" : "ok";
  el.hidden = !text;
}

function showOnly(viewId) {
  for (const id of ["auth-view", "customer-view", "rider-view"]) $("#" + id).hidden = id !== viewId;
}

function showForm(formId) {
  showOnly("auth-view");
  for (const id of ["sign-in", "sign-up", "confirm", "new-password"]) $("#" + id).hidden = id !== formId;
  document.querySelectorAll(".tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === formId));
}

function when(iso) {
  return iso ? new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "";
}

function cell(row, text, className) {
  const td = row.insertCell();
  td.textContent = text;
  if (className) td.className = className;
  return td;
}

let timer;

async function start() {
  clearInterval(timer);
  const token = await idToken();
  if (!token) return showForm("sign-in");
  const c = claims(token);
  const groups = c["cognito:groups"] || [];
  $("#who").hidden = false;
  $("#who-email").textContent = c.email;
  notify("");
  if (groups.includes("riders")) {
    $("#who-role").textContent = "Rider";
    showOnly("rider-view");
    loadDeliveries();
    timer = setInterval(loadDeliveries, 30_000);
  } else if (groups.includes("customers")) {
    $("#who-role").textContent = "Customer";
    showOnly("customer-view");
    loadOrders();
    timer = setInterval(loadOrders, 15_000);
  } else {
    signOut("This account has no role yet. Try signing in again in a minute.");
  }
}

function signOut(message = "") {
  clearInterval(timer);
  store.clear();
  $("#who").hidden = true;
  showForm("sign-in");
  notify(message);
}

async function loadOrders() {
  try {
    const { orders } = await api("GET", "/orders");
    const tbody = $("#orders");
    tbody.replaceChildren();
    for (const o of orders) {
      const row = tbody.insertRow();
      cell(row, when(o.createdAt));
      cell(row, o.description);
      cell(row, o.address);
      const status = cell(row, o.status === "DELIVERED" ? `Delivered ${when(o.deliveredAt)}` : "On its way", "status");
      status.classList.add(o.status.toLowerCase());
    }
    $("#no-orders").hidden = orders.length > 0;
  } catch (e) { notify(e.message, true); }
}

async function loadDeliveries() {
  try {
    const { deliveries } = await api("GET", "/deliveries");
    const list = $("#deliveries");
    list.replaceChildren();
    for (const d of deliveries) {
      const card = $("#delivery-card").content.firstElementChild.cloneNode(true);
      card.querySelector(".parcel").textContent = d.description;
      card.querySelector(".address").textContent = d.address;
      card.querySelector(".placed").textContent = `Order ${d.orderId.slice(0, 8)} · placed ${when(d.createdAt)}`;
      card.addEventListener("submit", (ev) => completeDelivery(ev, d.orderId));
      list.append(card);
    }
    $("#no-deliveries").hidden = deliveries.length > 0;
  } catch (e) { notify(e.message, true); }
}

async function completeDelivery(ev, orderId) {
  ev.preventDefault();
  const form = ev.currentTarget;
  const file = form.photo.files[0];
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    // 1. A signed form, valid for 5 minutes, for this delivery's photo.
    button.textContent = "Uploading photo…";
    const { photoKey, upload } = await api("POST", `/deliveries/${orderId}/photo-url`, { contentType: file.type });
    // 2. The photo goes straight from this browser to S3.
    const fd = new FormData();
    for (const [k, v] of Object.entries(upload.fields)) fd.append(k, v);
    fd.append("file", file);
    const s3 = await fetch(upload.url, { method: "POST", body: fd });
    if (!s3.ok) throw new Error("The photo upload was refused. Is it an image under 10 MB?");
    // 3. Close the delivery; this is what tells the customer.
    button.textContent = "Saving…";
    await api("POST", `/deliveries/${orderId}/complete`, { photoKey });
    notify("Delivered. The customer is being told.");
    loadDeliveries();
  } catch (e) {
    notify(e.message, true);
    button.disabled = false;
    button.textContent = "Mark delivered";
  }
}

// ---------------------------------------------------------------------------
// Wiring
// ---------------------------------------------------------------------------
function onSubmit(id, handler) {
  $("#" + id).addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const form = ev.currentTarget;
    const button = form.querySelector("button[type=submit]");
    button.disabled = true;
    try { await handler(form); } catch (e) { notify(e.message, true); } finally { button.disabled = false; }
  });
}

onSubmit("sign-in", (f) => signIn(f.email.value.trim(), f.password.value));

onSubmit("sign-up", async (f) => {
  const email = f.email.value.trim();
  await cognito("SignUp", {
    ClientId: CFG.clientId, Username: email, Password: f.password.value,
    UserAttributes: [{ Name: "email", Value: email }],
  });
  pending = { email, password: f.password.value };
  $("#confirm-email").textContent = email;
  notify("");
  showForm("confirm");
});

onSubmit("confirm", async (f) => {
  await cognito("ConfirmSignUp", { ClientId: CFG.clientId, Username: pending.email, ConfirmationCode: f.code.value.trim() });
  await signIn(pending.email, pending.password);
  pending = {};
});

onSubmit("new-password", async (f) => {
  const out = await cognito("RespondToAuthChallenge", {
    ClientId: CFG.clientId, ChallengeName: "NEW_PASSWORD_REQUIRED", Session: pending.session,
    ChallengeResponses: { USERNAME: pending.email, NEW_PASSWORD: f.password.value },
  });
  pending = {};
  saveSession(out.AuthenticationResult);
  start();
});

onSubmit("order-form", async (f) => {
  await api("POST", "/orders", { description: f.description.value.trim(), address: f.address.value.trim() });
  f.reset();
  notify("Order placed. A rider has been told.");
  loadOrders();
});

document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => { notify(""); showForm(b.dataset.tab); }));
$("#sign-out").addEventListener("click", () => signOut());
$("#refresh-orders").addEventListener("click", loadOrders);
$("#refresh-deliveries").addEventListener("click", loadDeliveries);

if (!CFG.apiUrl || !CFG.clientId) notify("This site is missing its settings (config.js).", true);
else start();
