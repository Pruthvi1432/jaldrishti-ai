let token = localStorage.getItem("jd_admin_token") || null;

function esc(v) {
  return String(v ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

async function api(path, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (opts.body && !(opts.body instanceof FormData)) headers["Content-Type"] = "application/json";
  const res = await fetch(path, { ...opts, headers });
  if (res.status === 401 || res.status === 403) {
    logout();
    throw new Error("Session expired or unauthorized.");
  }
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "API error");
  return data;
}

function logout() {
  token = null;
  localStorage.removeItem("jd_admin_token");
  document.getElementById("login-view").classList.remove("hidden");
  document.getElementById("dash-view").classList.add("hidden");
  document.getElementById("logout-btn").classList.add("hidden");
  document.getElementById("admin-badge").textContent = "Not Signed In";
}

document.getElementById("logout-btn").addEventListener("click", logout);

document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  document.getElementById("login-err").textContent = "";
  try {
    const res = await fetch("/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email_or_mobile: document.getElementById("login-ident").value,
        password: document.getElementById("login-pass").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Login failed");
    if (!["admin", "hydrogeologist"].includes(data.user.role)) {
      throw new Error("Admin or Hydrogeologist role required.");
    }
    token = data.access_token;
    localStorage.setItem("jd_admin_token", token);
    enterDashboard(data.user.full_name);
  } catch (err) {
    document.getElementById("login-err").textContent = err.message;
  }
});

function enterDashboard(name) {
  document.getElementById("login-view").classList.add("hidden");
  document.getElementById("dash-view").classList.remove("hidden");
  document.getElementById("logout-btn").classList.remove("hidden");
  document.getElementById("admin-badge").textContent = name || "Admin";
  loadOverview();
}

document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    const sec = btn.getAttribute("data-sec");
    document.getElementById(`sec-${sec}`).classList.add("active");
    if (sec === "overview") loadOverview();
    if (sec === "assessments") loadAssessments();
    if (sec === "customers") loadCustomers();
    if (sec === "datasets") loadDatasets();
    if (sec === "observations") loadObservations();
    if (sec === "surveys") loadSurveys();
    if (sec === "payments") loadPayments();
  });
});

async function loadOverview() {
  const s = await api("/api/v1/admin/stats");
  document.getElementById("kpi-grid").innerHTML = [
    ["Customers", s.total_customers],
    ["Properties", s.total_properties],
    ["Assessments", s.total_assessments],
    ["PDF Reports", s.total_reports],
    ["Real Observations", s.total_observations],
    ["Survey Bookings", s.total_survey_bookings],
    ["Verified Revenue", `₹${s.verified_revenue_inr}`],
  ]
    .map(([k, v]) => `<div class="kpi"><span>${esc(k)}</span><strong>${esc(v)}</strong></div>`)
    .join("");

  const missingHtml = (s.gis_audit.missing_datasets || [])
    .map((m) => `<li><b>${esc(m.name)}</b> — Expected: <code>${esc(m.expected_path)}</code> (Source: ${esc(m.source)})</li>`)
    .join("");
  document.getElementById("gis-audit-box").innerHTML = `
    <p><b>Available Official Layers:</b> ${s.gis_audit.available_count} / ${s.gis_audit.total_required}</p>
    <ul>${missingHtml || "<li>All required official datasets are loaded.</li>"}</ul>
  `;
}

async function downloadAuthorizedPdf(reportId, reportNumber) {
  const res = await fetch(`/api/v1/reports/${encodeURIComponent(reportId)}/download`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) return alert("Failed to download PDF");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${reportNumber || "assessment"}.pdf`;
  a.click();
  URL.revokeObjectURL(url);
}

async function loadAssessments() {
  const data = await api("/api/v1/admin/assessments");
  const rows = (data.items || [])
    .map(
      (r) => `<tr>
      <td>${esc(r.created_at.slice(0, 10))}</td>
      <td>${esc(r.customer_name)}</td>
      <td>${esc(r.property_name)} (${esc(r.village_name)})</td>
      <td>${esc(r.potential_class)}</td>
      <td>${esc(r.confidence_level)}</td>
      <td>${esc(r.package_tier)}</td>
      <td>${r.report_id ? `<button class="btn btn-primary" onclick="downloadAuthorizedPdf('${esc(r.report_id)}','${esc(r.report_number)}')">PDF</button>` : "-"}</td>
    </tr>`
    )
    .join("");
  document.getElementById("tbl-assessments").innerHTML =
    `<tr><th>Date</th><th>Customer</th><th>Property</th><th>Potential</th><th>Confidence</th><th>Tier</th><th>Report</th></tr>${rows}`;
}

async function loadCustomers() {
  const data = await api("/api/v1/admin/customers");
  const rows = (data.items || [])
    .map((c) => `<tr><td>${esc(c.full_name)}</td><td>${esc(c.mobile_number)}</td><td>${esc(c.email)}</td><td>${esc(c.village)}, ${esc(c.taluka)}</td><td>${esc(c.role)}</td></tr>`)
    .join("");
  document.getElementById("tbl-customers").innerHTML = `<tr><th>Name</th><th>Mobile</th><th>Email</th><th>Location</th><th>Role</th></tr>${rows}`;
}

async function loadDatasets() {
  const data = await api("/api/v1/admin/datasets");
  const rows = (data.registered_datasets || [])
    .map((d) => `<tr><td>${esc(d.dataset_name)}</td><td>${esc(d.layer_type)}</td><td>${esc(d.source_agency)}</td><td><code>${esc(d.file_path)}</code></td><td>${d.is_verified ? "Yes" : "No"}</td></tr>`)
    .join("");
  document.getElementById("tbl-datasets").innerHTML = `<tr><th>Name</th><th>Layer</th><th>Agency</th><th>Path</th><th>Verified</th></tr>${rows}`;
}

document.getElementById("ds-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  await api("/api/v1/admin/datasets", {
    method: "POST",
    body: JSON.stringify({
      dataset_name: document.getElementById("ds-name").value,
      layer_type: document.getElementById("ds-type").value,
      source_agency: document.getElementById("ds-agency").value,
      file_path: document.getElementById("ds-path").value,
      is_verified: true,
    }),
  });
  e.target.reset();
  loadDatasets();
});

async function loadObservations() {
  const data = await api("/api/v1/admin/observations");
  const rows = (data.items || [])
    .map((o) => `<tr><td>${esc(o.source_agency)}</td><td>${esc(o.village_name)}</td><td>${o.latitude}, ${o.longitude}</td><td>${esc(o.pre_monsoon_wl_mbgl ?? "-")}</td><td>${esc(o.yield_lpm ?? "-")}</td></tr>`)
    .join("");
  document.getElementById("tbl-obs").innerHTML = `<tr><th>Agency</th><th>Village</th><th>Coords</th><th>Pre-WL (m)</th><th>Yield (LPM)</th></tr>${rows}`;
}

document.getElementById("obs-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  await api("/api/v1/admin/observations", {
    method: "POST",
    body: JSON.stringify({
      source_agency: document.getElementById("obs-agency").value,
      village_name: document.getElementById("obs-village").value,
      latitude: parseFloat(document.getElementById("obs-lat").value),
      longitude: parseFloat(document.getElementById("obs-lon").value),
      pre_monsoon_wl_mbgl: document.getElementById("obs-pre").value ? parseFloat(document.getElementById("obs-pre").value) : null,
      yield_lpm: document.getElementById("obs-yield").value ? parseFloat(document.getElementById("obs-yield").value) : null,
      productive_label: parseInt(document.getElementById("obs-prod").value, 10),
      verified_by_geologist: true,
    }),
  });
  e.target.reset();
  loadObservations();
});

async function updateSurveyStatus(id, status) {
  const geologist = prompt("Assigned Hydrogeologist Name:", "Dr. Kulkarni (GSDA Empaneled)") || "";
  await api(`/api/v1/admin/surveys/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify({ booking_status: status, assigned_geologist: geologist }),
  });
  loadSurveys();
}

async function loadSurveys() {
  const data = await api("/api/v1/admin/surveys");
  const rows = (data.items || [])
    .map(
      (s) => `<tr>
      <td>${esc(s.customer_name)} (${esc(s.mobile_number)})</td>
      <td>${esc(s.property_name)} - ${esc(s.village_name)}</td>
      <td>${esc(s.survey_type)}</td>
      <td>${esc(s.preferred_date)}</td>
      <td>${esc(s.booking_status)}</td>
      <td>${esc(s.assigned_geologist || "-")}</td>
      <td><button class="btn btn-primary" onclick="updateSurveyStatus('${esc(s.id)}','Scheduled')">Schedule</button></td>
    </tr>`
    )
    .join("");
  document.getElementById("tbl-surveys").innerHTML =
    `<tr><th>Customer</th><th>Property</th><th>Type</th><th>Date</th><th>Status</th><th>Geologist</th><th>Action</th></tr>${rows}`;
}

async function loadPayments() {
  const data = await api("/api/v1/admin/payments");
  const rows = (data.items || [])
    .map((p) => `<tr><td>${esc(p.created_at.slice(0, 10))}</td><td>${esc(p.customer_name)}</td><td>${esc(p.package_code)}</td><td>₹${esc(p.amount_inr)}</td><td>${esc(p.gateway_order_id)}</td><td>${esc(p.status)}</td></tr>`)
    .join("");
  document.getElementById("tbl-payments").innerHTML = `<tr><th>Date</th><th>Customer</th><th>Package</th><th>Amount</th><th>Order ID</th><th>Status</th></tr>${rows}`;
}

if (token) enterDashboard("Admin");
