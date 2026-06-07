/**
 * Career Copilot — Web UI
 */
const API = "";
const STORAGE_KEY = "career_copilot_session";

const state = {
  get userId() {
    return getActiveProfileId();
  },
  sessionId: null,
  mockSessionId: null,
  resumeFile: null,
  jdFile: null,
  jdContext: null,
  chatting: false,
};

function sessionStorageKey() {
  return `${STORAGE_KEY}_${state.userId}`;
}

function loadSessionForUser() {
  state.sessionId = localStorage.getItem(sessionStorageKey()) || null;
  state.mockSessionId = null;
}

// ——— Utilities ———
function toast(message, type = "info") {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  document.getElementById("toasts").appendChild(el);
  setTimeout(() => el.remove(), 4500);
}

async function api(path, options = {}) {
  const res = await fetch(`${API}${path}`, options);
  const text = await res.text();
  let data;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }
  if (!res.ok) {
    let msg = data?.detail ?? data?.message ?? res.statusText;
    if (Array.isArray(msg)) msg = msg.map((m) => (typeof m === "object" ? m.msg || JSON.stringify(m) : m)).join(", ");
    else if (typeof msg === "object") msg = JSON.stringify(msg);
    throw new Error(String(msg || "Request failed"));
  }
  return data;
}

function setLoading(btn, loading) {
  if (!btn) return;
  btn.disabled = loading;
  if (loading) {
    btn.dataset.label = btn.textContent;
    btn.innerHTML = '<span class="loading-overlay"><span class="spinner"></span> Working…</span>';
  } else {
    btn.textContent = btn.dataset.label || btn.textContent;
  }
}

function renderTags(containerId, items) {
  const el = document.getElementById(containerId);
  if (!items?.length) {
    el.innerHTML = '<span class="tag empty">None yet</span>';
    return;
  }
  el.innerHTML = items.map((t) => `<span class="tag">${escapeHtml(t)}</span>`).join("");
}

function escapeHtml(s) {
  const d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML;
}

function badgeClass(status) {
  const map = {
    Applied: "badge-applied",
    "Interview Scheduled": "badge-interview",
    Rejected: "badge-rejected",
    "Offer Received": "badge-offer",
    Withdrawn: "badge-withdrawn",
  };
  return map[status] || "badge-applied";
}

// ——— Navigation ———
document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const panel = btn.dataset.panel;
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.toggle("active", b === btn));
    document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("active", p.dataset.panel === panel));
    document.getElementById("sidebar").classList.remove("open");
    if (panel === "tools" || panel === "chat") refreshJobContext();
    if (panel === "applications") {
      refreshJobContext();
      loadApplications();
    }
    if (panel === "profile") loadProfile();
    if (panel === "mock-interview") {
      refreshJobContext();
      loadMockSessions();
    }
  });
});

function resetChatView() {
  const container = document.getElementById("chatMessages");
  container.innerHTML = `
    <div class="chat-welcome" id="chatWelcome">
      <h3>Hi, ${escapeHtml(getActiveProfileName() || "there")}!</h3>
      <p>Upload your resume and a job description under <strong>Documents</strong> — chat uses both automatically.</p>
      <div id="chatDocStatus" class="chat-doc-status"></div>
      <div class="suggestions">
        <button type="button" class="suggestion" data-prompt="How well do I match this job? Give me a score and missing skills.">Match score</button>
        <button type="button" class="suggestion" data-prompt="What skills should I learn for this role?">Skill gaps</button>
        <button type="button" class="suggestion" data-prompt="Prepare me for a technical interview for this position.">Interview prep</button>
        <button type="button" class="suggestion" data-prompt="I want to become an AI Automation Engineer. Remember this goal.">Set career goal</button>
      </div>
    </div>`;
  document.querySelectorAll(".suggestion").forEach((el) => {
    el.addEventListener("click", () => {
      document.getElementById("chatInput").value = el.dataset.prompt;
      sendChat(el.dataset.prompt);
    });
  });
}

function resetPanelState() {
  resetChatView();
  state.resumeFile = null;
  state.jdFile = null;
  state.mockSessionId = null;
  document.getElementById("resumeFileName").textContent = "";
  document.getElementById("jdFileName").textContent = "";
  document.getElementById("uploadResume").disabled = true;
  document.getElementById("uploadJd").disabled = true;
  ["resumeResult", "jdResult", "matchResult", "skillGapResult", "coverLetterResult", "interviewResult", "mockEvalResult"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) {
      el.hidden = true;
      el.innerHTML = "";
    }
  });
  const mockCard = document.getElementById("mockActiveCard");
  if (mockCard) mockCard.hidden = true;
  document.getElementById("profileContent").innerHTML =
    '<p class="meta">Upload documents, then sync or open this tab.</p>';
  document.getElementById("appList").innerHTML = "";
  document.getElementById("appStatsRow").innerHTML = "";
  document.getElementById("mockSessionList").innerHTML =
    '<p class="meta">Start a session or switch profile to see history.</p>';
}

function onProfileChanged(isNew) {
  loadSessionForUser();
  resetPanelState();
  if (!isNew) {
    toast(`Switched to ${getActiveProfileName()}`, "info");
  } else {
    toast(`Welcome, ${getActiveProfileName()}!`, "success");
  }
  refreshJobContext();
  const active = document.querySelector(".panel.active")?.dataset?.panel;
  if (active === "applications") loadApplications();
  if (active === "profile") loadProfile();
  if (active === "mock-interview") loadMockSessions();
}

onProfileSwitch(() => onProfileChanged(false));

document.getElementById("menuToggle").addEventListener("click", () => {
  document.getElementById("sidebar").classList.toggle("open");
});

// ——— Health ———
async function checkHealth() {
  const pill = document.getElementById("apiStatus");
  try {
    const h = await api("/health");
    const ok = h.api_key_set === "true" || h.api_key_set === true;
    pill.className = `status-pill ${ok ? "ok" : "warn"}`;
    pill.innerHTML = `<span class="status-dot"></span>${ok ? "API connected" : "Set GOOGLE_API_KEY in .env"}`;
  } catch {
    pill.className = "status-pill warn";
    pill.innerHTML = '<span class="status-dot"></span>Server unreachable';
  }
}

// ——— Chat ———
async function refreshJobContext() {
  try {
    state.jdContext = await api(`/documents/context?user_id=${state.userId}`);
    const banner = renderJobContextBanner(state.jdContext);
    const toolsBanner = document.getElementById("jdContextBanner");
    if (toolsBanner) toolsBanner.innerHTML = banner;
    const chatStatus = document.getElementById("chatDocStatus");
    if (chatStatus) {
      if (state.jdContext.has_resume && state.jdContext.has_jd) {
        chatStatus.innerHTML = `<div class="jd-banner jd-banner-ok"><span>✓</span><div><strong>Chat context loaded:</strong> your resume and job description are available in this conversation.</div></div>`;
      } else if (state.jdContext.has_resume || state.jdContext.has_jd) {
        const missing = !state.jdContext.has_resume ? "resume" : "job description";
        chatStatus.innerHTML = `<div class="jd-banner jd-banner-warn"><span>!</span><div>Partial context — upload your <strong>${missing}</strong> in Documents for full answers.</div></div>`;
      } else {
        chatStatus.innerHTML = `<div class="jd-banner jd-banner-warn"><span>!</span><div>No documents in chat yet. Upload resume + JD under <strong>Documents</strong>.</div></div>`;
      }
    }
  } catch {
    /* ignore */
  }
}

function appendMessage(role, content, tools = []) {
  const welcome = document.getElementById("chatWelcome");
  if (welcome) welcome.remove();

  const div = document.createElement("div");
  div.className = `msg ${role}`;
  if (role === "assistant") {
    div.innerHTML = formatChatText(content);
  } else {
    div.textContent = content;
  }
  if (tools?.length) {
    const chips = document.createElement("div");
    chips.className = "tools";
    chips.innerHTML = tools.map((t) => `<span class="tool-chip">${escapeHtml(t)}</span>`).join("");
    div.appendChild(chips);
  }
  document.getElementById("chatMessages").appendChild(div);
  div.scrollIntoView({ behavior: "smooth", block: "end" });
}

function showTypingIndicator() {
  const el = document.createElement("div");
  el.className = "msg assistant typing";
  el.id = "chatTyping";
  el.textContent = "Thinking…";
  document.getElementById("chatMessages").appendChild(el);
  el.scrollIntoView({ behavior: "smooth", block: "end" });
}

function hideTypingIndicator() {
  document.getElementById("chatTyping")?.remove();
}

async function sendChat(message) {
  if (!message.trim() || state.chatting) return;
  state.chatting = true;
  const btn = document.getElementById("sendChat");
  setLoading(btn, true);
  appendMessage("user", message.trim());
  showTypingIndicator();

  try {
    const res = await api("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: message.trim(),
        user_id: state.userId,
        session_id: state.sessionId,
      }),
    });
    state.sessionId = res.session_id;
    localStorage.setItem(sessionStorageKey(), state.sessionId);
    hideTypingIndicator();
    appendMessage("assistant", res.reply, res.tools_used);
  } catch (e) {
    hideTypingIndicator();
    appendMessage("assistant", `Error: ${e.message}`);
    toast(e.message, "error");
  } finally {
    state.chatting = false;
    setLoading(btn, false);
  }
}

document.getElementById("sendChat").addEventListener("click", () => {
  const input = document.getElementById("chatInput");
  sendChat(input.value);
  input.value = "";
});

document.getElementById("chatInput").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    document.getElementById("sendChat").click();
  }
});

document.querySelectorAll(".suggestion").forEach((el) => {
  el.addEventListener("click", () => {
    document.getElementById("chatInput").value = el.dataset.prompt;
    sendChat(el.dataset.prompt);
  });
});

// ——— File dropzones ———
function setupDropzone(dropId, inputId, nameId, fileKey, btnId) {
  const drop = document.getElementById(dropId);
  const input = document.getElementById(inputId);
  const nameEl = document.getElementById(nameId);
  const btn = document.getElementById(btnId);

  drop.addEventListener("click", () => input.click());
  drop.addEventListener("keydown", (e) => e.key === "Enter" && input.click());

  ["dragenter", "dragover"].forEach((ev) => {
    drop.addEventListener(ev, (e) => {
      e.preventDefault();
      drop.classList.add("dragover");
    });
  });
  ["dragleave", "drop"].forEach((ev) => {
    drop.addEventListener(ev, (e) => {
      e.preventDefault();
      drop.classList.remove("dragover");
    });
  });

  drop.addEventListener("drop", (e) => {
    const file = e.dataTransfer.files[0];
    if (file) selectFile(file);
  });

  input.addEventListener("change", () => {
    if (input.files[0]) selectFile(input.files[0]);
  });

  function selectFile(file) {
    state[fileKey] = file;
    nameEl.textContent = file.name;
    btn.disabled = false;
  }
}

setupDropzone("resumeDrop", "resumeInput", "resumeFileName", "resumeFile", "uploadResume");
setupDropzone("jdDrop", "jdInput", "jdFileName", "jdFile", "uploadJd");

async function uploadFile(endpoint, file, resultId, renderFn) {
  const form = new FormData();
  form.append("file", file);
  form.append("user_id", state.userId);
  const res = await api(endpoint, { method: "POST", body: form });
  const box = document.getElementById(resultId);
  box.hidden = false;
  box.className = "output-wrap";
  const data = res.structured_data;
  if (data && renderFn) {
    box.innerHTML = renderFn(data);
    const skills = data.skills || data.required_skills || [];
    if (skills.length) toast(`Extracted ${skills.length} skills`, "success");
  } else {
    box.innerHTML = outputCard("Upload", "✓", `<p class="lead">${escapeHtml(res.message)}</p>`);
  }
  await refreshJobContext();
  return res;
}

document.getElementById("uploadResume").addEventListener("click", async function () {
  if (!state.resumeFile) return;
  setLoading(this, true);
  try {
    await uploadFile("/resume/upload", state.resumeFile, "resumeResult", renderResumeUpload);
    toast("Resume analyzed — career profile updated", "success");
    if (document.getElementById("panel-profile").classList.contains("active")) loadProfile();
  } catch (e) {
    toast(e.message, "error");
  } finally {
    setLoading(this, false);
  }
});

document.getElementById("uploadJd").addEventListener("click", async function () {
  if (!state.jdFile) return;
  setLoading(this, true);
  try {
    await uploadFile("/job/upload", state.jdFile, "jdResult", renderJdUpload);
    toast("Job description analyzed — profile updated", "success");
    if (document.getElementById("panel-profile").classList.contains("active")) loadProfile();
  } catch (e) {
    toast(e.message, "error");
  } finally {
    setLoading(this, false);
  }
});

// ——— Tools ———
document.getElementById("runMatch").addEventListener("click", async function () {
  setLoading(this, true);
  const out = document.getElementById("matchResult");
  try {
    await refreshJobContext();
    if (!state.jdContext?.has_jd) throw new Error("Upload a job description first (Documents tab).");
    if (!state.jdContext?.has_resume) throw new Error("Upload your resume first (Documents tab).");
    const data = await api("/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ analysis_type: "match", user_id: state.userId }),
    });
    out.innerHTML = renderMatchAnalysis(data);
    toast("Match analysis complete", "success");
  } catch (e) {
    out.innerHTML = outputCard("Error", "!", `<p class="lead">${escapeHtml(e.message)}</p>`);
    toast(e.message, "error");
  } finally {
    setLoading(this, false);
  }
});

document.getElementById("runSkillGap").addEventListener("click", async function () {
  setLoading(this, true);
  const out = document.getElementById("skillGapResult");
  try {
    if (!state.jdContext?.has_jd) {
      await refreshJobContext();
    }
    if (!state.jdContext?.has_jd) {
      throw new Error("Upload a job description first (Documents tab).");
    }
    const data = await api("/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        analysis_type: "skill_gap",
        user_id: state.userId,
        target_role: state.jdContext.role || "",
      }),
    });
    out.innerHTML = renderSkillGapAnalysis(data);
    toast("Skill gap analysis complete", "success");
  } catch (e) {
    out.innerHTML = outputCard("Error", "!", `<p class="lead">${escapeHtml(e.message)}</p>`);
    toast(e.message, "error");
  } finally {
    setLoading(this, false);
  }
});

document.getElementById("runCoverLetter").addEventListener("click", async function () {
  setLoading(this, true);
  const box = document.getElementById("coverLetterResult");
  try {
    if (!state.jdContext?.has_jd) await refreshJobContext();
    if (!state.jdContext?.has_jd) throw new Error("Upload a job description first (Documents tab).");
    const form = new FormData();
    form.append("user_id", state.userId);
    form.append("instructions", document.getElementById("clInstructions").value);
    const data = await api("/cover-letter", { method: "POST", body: form });
    box.innerHTML = renderCoverLetter(data);
    bindCopyLetter(box, data);
    toast("Cover letter generated", "success");
  } catch (e) {
    box.innerHTML = outputCard("Error", "!", `<p class="lead">${escapeHtml(e.message)}</p>`);
    toast(e.message, "error");
  } finally {
    setLoading(this, false);
  }
});

document.getElementById("runInterview").addEventListener("click", async function () {
  setLoading(this, true);
  const box = document.getElementById("interviewResult");
  try {
    if (!state.jdContext?.has_jd) await refreshJobContext();
    if (!state.jdContext?.has_jd) throw new Error("Upload a job description first (Documents tab).");
    const form = new FormData();
    form.append("user_id", state.userId);
    form.append("context", document.getElementById("intContext").value);
    const data = await api("/interview", { method: "POST", body: form });
    box.innerHTML = renderInterviewPrep(data);
    toast("Interview prep ready", "success");
  } catch (e) {
    box.innerHTML = outputCard("Error", "!", `<p class="lead">${escapeHtml(e.message)}</p>`);
    toast(e.message, "error");
  } finally {
    setLoading(this, false);
  }
});

// ——— Applications ———
async function loadApplications() {
  const list = document.getElementById("appList");
  const statsEl = document.getElementById("appStatsRow");
  try {
    const [apps, stats, upcoming] = await Promise.all([
      api(`/applications?user_id=${state.userId}`),
      api(`/applications/stats?user_id=${state.userId}`),
      api(`/applications/upcoming?user_id=${state.userId}`),
    ]);
    if (statsEl) statsEl.innerHTML = renderAppStats(stats);
    list.innerHTML = renderApplicationsList(apps, upcoming);
    bindApplicationActions(list);
  } catch (e) {
    list.innerHTML = `<p class="meta">${escapeHtml(e.message)}</p>`;
  }
}

function bindApplicationActions(container) {
  container.querySelectorAll(".app-status-select").forEach((sel) => {
    sel.addEventListener("change", async () => {
      try {
        const form = new FormData();
        form.append("user_id", state.userId);
        form.append("status", sel.value);
        await api(`/applications/${sel.dataset.id}`, { method: "PATCH", body: form });
        toast("Status updated", "success");
        loadApplications();
      } catch (e) {
        toast(e.message, "error");
      }
    });
  });
  container.querySelectorAll(".app-delete-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm("Remove this application?")) return;
      try {
        await api(`/applications/${btn.dataset.id}?user_id=${state.userId}`, { method: "DELETE" });
        toast("Application removed", "success");
        loadApplications();
      } catch (e) {
        toast(e.message, "error");
      }
    });
  });
}

document.getElementById("addFromJob").addEventListener("click", async function () {
  setLoading(this, true);
  try {
    await refreshJobContext();
    if (!state.jdContext?.has_jd) throw new Error("Upload a job description first (Documents tab).");
    const form = new FormData();
    form.append("user_id", state.userId);
    if (document.getElementById("appIncludeMatch").checked) {
      form.append("include_match_score", "true");
    }
    await api("/applications/from-job", { method: "POST", body: form });
    toast("Application tracked from your job description", "success");
    loadApplications();
  } catch (e) {
    toast(e.message, "error");
  } finally {
    setLoading(this, false);
  }
});

document.getElementById("addApplication").addEventListener("click", async function () {
  setLoading(this, true);
  try {
    const form = new FormData();
    form.append("user_id", state.userId);
    form.append("status", document.getElementById("appStatus").value);
    form.append("notes", document.getElementById("appNotes").value);
    const intDate = document.getElementById("appInterviewDate").value;
    if (intDate) form.append("interview_date", intDate);
    await api("/applications", { method: "POST", body: form });
    document.getElementById("appNotes").value = "";
    toast("Application added", "success");
    loadApplications();
  } catch (e) {
    toast(e.message, "error");
  } finally {
    setLoading(this, false);
  }
});

// ——— Profile ———
async function loadProfile() {
  const el = document.getElementById("profileContent");
  try {
    const p = await api(`/career-profile?user_id=${state.userId}`);
    el.innerHTML = renderCareerProfile(p);
  } catch (e) {
    el.innerHTML = outputCard("Error", "!", `<p class="lead">${escapeHtml(e.message)}</p>`);
    toast(e.message, "error");
  }
}

document.getElementById("syncProfile").addEventListener("click", async function () {
  setLoading(this, true);
  try {
    const form = new FormData();
    form.append("user_id", state.userId);
    await api("/career-profile/sync", { method: "POST", body: form });
    toast("Profile synced from CV and job description", "success");
    await loadProfile();
    await refreshJobContext();
  } catch (e) {
    toast(e.message, "error");
  } finally {
    setLoading(this, false);
  }
});

// ——— Mock Interview ———
async function loadMockSessions() {
  const el = document.getElementById("mockSessionList");
  const banner = document.getElementById("mockJdBanner");
  if (banner) banner.innerHTML = renderJobContextBanner(state.jdContext);
  try {
    const sessions = await api(`/interview/sessions?user_id=${state.userId}`);
    if (!sessions.length) {
      el.innerHTML = '<p class="meta">No past sessions for this profile.</p>';
      return;
    }
    el.innerHTML = sessions
      .map(
        (s) => `
      <div class="mock-session-item">
        <strong>${escapeHtml(s.role)}</strong> @ ${escapeHtml(s.company || "—")}
        · ${escapeHtml(s.status)} · Q ${Number(s.current_index) + 1}
        <span class="meta"> · ${escapeHtml((s.created_at || "").slice(0, 10))}</span>
      </div>`
      )
      .join("");
  } catch (e) {
    el.innerHTML = `<p class="meta">${escapeHtml(e.message)}</p>`;
  }
}

function showMockQuestion(session) {
  document.getElementById("mockActiveCard").hidden = false;
  document.getElementById("mockEvalResult").hidden = true;
  document.getElementById("mockAnswer").value = "";
  const q = session.current_question;
  document.getElementById("mockProgress").textContent = `Question ${session.current_index + 1} of ${session.total_questions}`;
  document.getElementById("mockQuestionCategory").textContent = q?.category || "interview";
  document.getElementById("mockQuestionText").textContent = q?.question || "—";
}

document.getElementById("startMockInterview").addEventListener("click", async function () {
  setLoading(this, true);
  try {
    if (!state.jdContext?.has_jd) await refreshJobContext();
    if (!state.jdContext?.has_jd) throw new Error("Upload a job description first (Documents tab).");
    const form = new FormData();
    form.append("user_id", state.userId);
    form.append("context", document.getElementById("mockContext").value);
    const session = await api("/interview/session/start", { method: "POST", body: form });
    state.mockSessionId = session.id;
    showMockQuestion(session);
    toast("Mock interview started", "success");
    loadMockSessions();
  } catch (e) {
    toast(e.message, "error");
  } finally {
    setLoading(this, false);
  }
});

document.getElementById("submitMockAnswer").addEventListener("click", async function () {
  const answer = document.getElementById("mockAnswer").value.trim();
  if (!answer || !state.mockSessionId) {
    toast("Enter your answer first", "error");
    return;
  }
  setLoading(this, true);
  const evalBox = document.getElementById("mockEvalResult");
  try {
    const form = new FormData();
    form.append("user_id", state.userId);
    form.append("answer", answer);
    const res = await api(`/interview/session/${state.mockSessionId}/answer`, {
      method: "POST",
      body: form,
    });
    evalBox.hidden = false;
    evalBox.innerHTML = renderMockEvaluation(res.evaluation);
    if (res.status === "completed") {
      toast("Interview complete — great practice!", "success");
      document.getElementById("mockQuestionText").textContent = "Session complete. Review your evaluations above.";
      state.mockSessionId = null;
    } else if (res.next_question) {
      setTimeout(() => {
        showMockQuestion({
          current_index: res.progress,
          total_questions: res.total_questions,
          current_question: res.next_question,
        });
        evalBox.hidden = true;
      }, 2500);
    }
    loadMockSessions();
  } catch (e) {
    toast(e.message, "error");
  } finally {
    setLoading(this, false);
  }
});

// Init — wait for profile (welcome modal on first visit)
initProfiles((isNew) => {
  loadSessionForUser();
  onProfileChanged(isNew);
  checkHealth();
  setInterval(checkHealth, 60000);
});
