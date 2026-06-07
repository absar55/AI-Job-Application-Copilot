/**
 * Beautiful HTML formatters for API responses
 */

function escapeHtml(s) {
  if (s == null) return "";
  const d = document.createElement("div");
  d.textContent = String(s);
  return d.innerHTML;
}

function chipList(items, className = "tag") {
  if (!items?.length) return '<span class="tag empty">None</span>';
  return items.map((t) => `<span class="${className}">${escapeHtml(t)}</span>`).join("");
}

function priorityBadge(p) {
  const map = { high: "priority-high", medium: "priority-med", low: "priority-low" };
  const cls = map[String(p).toLowerCase()] || "priority-med";
  return `<span class="priority-badge ${cls}">${escapeHtml(p)}</span>`;
}

function outputCard(title, icon, bodyHtml) {
  return `
    <div class="output-card">
      <div class="output-card-header">
        <span class="output-icon">${icon}</span>
        <h4>${escapeHtml(title)}</h4>
      </div>
      <div class="output-card-body">${bodyHtml}</div>
    </div>`;
}

function renderJobContextBanner(ctx) {
  if (!ctx?.has_jd) {
    return `<div class="jd-banner jd-banner-warn">
      <span>⚠️</span>
      <div><strong>No job description loaded.</strong> Upload a JD under Documents to auto-fill company & role.</div>
    </div>`;
  }
  return `<div class="jd-banner jd-banner-ok">
    <span>✓</span>
    <div>
      <strong>Active job:</strong>
      <span class="jd-role">${escapeHtml(ctx.role || "Role")}</span>
      <span class="jd-at">@</span>
      <span class="jd-company">${escapeHtml(ctx.company || "Company")}</span>
      ${ctx.location ? `<span class="jd-loc"> · ${escapeHtml(ctx.location)}</span>` : ""}
    </div>
  </div>`;
}

function renderMatchAnalysis(data) {
  const pct = Math.round(data.match_score || 0);
  const color = pct >= 75 ? "var(--success)" : pct >= 50 ? "var(--gold)" : "var(--danger)";
  return outputCard(
    "Match analysis",
    "◎",
    `
    <div class="match-hero">
      <div class="score-ring" style="--pct:${pct}; --ring-color:${color}"><span>${pct}%</span></div>
      <div class="match-hero-text">
        <p class="lead">${escapeHtml(data.summary || "Analysis complete.")}</p>
      </div>
    </div>
    <div class="output-grid">
      <div class="output-section">
        <h5>Matching skills</h5>
        <div class="tags">${chipList(data.matching_skills)}</div>
      </div>
      <div class="output-section">
        <h5>Missing skills</h5>
        <div class="tags">${chipList(data.missing_skills, "tag tag-warn")}</div>
      </div>
      <div class="output-section">
        <h5>Strengths</h5>
        <ul class="styled-list">${(data.strengths || []).map((s) => `<li>${escapeHtml(s)}</li>`).join("") || "<li>—</li>"}</ul>
      </div>
      <div class="output-section">
        <h5>Areas to improve</h5>
        <ul class="styled-list">${(data.weaknesses || []).map((s) => `<li>${escapeHtml(s)}</li>`).join("") || "<li>—</li>"}</ul>
      </div>
    </div>
    ${(data.recommendations || []).length ? `<div class="output-section full"><h5>Recommendations</h5><ul class="styled-list">${data.recommendations.map((r) => `<li>${escapeHtml(r)}</li>`).join("")}</ul></div>` : ""}
  `
  );
}

function renderSkillGapAnalysis(data) {
  const gapsHtml = (data.gaps || [])
    .map(
      (g) => `
    <div class="gap-item">
      <div class="gap-head">
        <strong>${escapeHtml(g.skill)}</strong>
        ${priorityBadge(g.priority)}
      </div>
      <p>${escapeHtml(g.reason || "")}</p>
      ${(g.resources || []).length ? `<div class="gap-resources">${g.resources.map((r) => `<span class="tag tag-sm">${escapeHtml(r)}</span>`).join("")}</div>` : ""}
    </div>`
    )
    .join("");

  return outputCard(
    `Skill gap · ${escapeHtml(data.target_role || "Target role")}`,
    "↗",
    `
    <p class="lead">${escapeHtml(data.summary || "")}</p>
    <div class="output-grid">
      <div class="output-section">
        <h5>Technologies to learn</h5>
        <div class="tags">${chipList(data.technologies_to_learn)}</div>
      </div>
      <div class="output-section">
        <h5>Certifications</h5>
        <div class="tags">${chipList(data.certifications)}</div>
      </div>
    </div>
    <div class="output-section full">
      <h5>Skill gaps</h5>
      <div class="gap-list">${gapsHtml || "<p class='meta'>No gaps identified.</p>"}</div>
    </div>
    <div class="output-section full">
      <h5>Learning roadmap</h5>
      <ol class="roadmap">${(data.learning_roadmap || []).map((step, i) => `<li><span class="step-num">${i + 1}</span>${escapeHtml(step)}</li>`).join("") || "<li>—</li>"}</ol>
    </div>
  `
  );
}

function renderCoverLetter(data) {
  const paragraphs = (data.body_paragraphs || []).map((p) => `<p>${escapeHtml(p)}</p>`).join("");
  const keywords = (data.ats_keywords || []).length
    ? `<div class="output-section"><h5>ATS keywords used</h5><div class="tags">${chipList(data.ats_keywords, "tag tag-gold")}</div></div>`
    : "";

  return outputCard(
    `Cover letter · ${escapeHtml(data.role)} @ ${escapeHtml(data.company)}`,
    "✉",
    `
    <div class="letter-meta">
      <span>${escapeHtml(data.salutation || "")}</span>
    </div>
    <div class="letter-body">${paragraphs || `<p>${escapeHtml(data.full_text || "")}</p>`}</div>
    <div class="letter-close">${escapeHtml(data.closing || "")}</div>
    ${keywords}
    <button type="button" class="btn btn-ghost btn-sm copy-letter-btn">Copy full letter</button>
  `
  );
}

function renderInterviewPrep(data) {
  const technical = data.technical_questions || [];
  const jdTech = technical.filter((q) => String(q.category).toLowerCase().includes("jd"));
  const resumeTech = technical.filter((q) => String(q.category).toLowerCase().includes("resume"));
  const otherTech = technical.filter(
    (q) => !String(q.category).toLowerCase().includes("jd") && !String(q.category).toLowerCase().includes("resume")
  );

  function questionBlock(title, questions, icon) {
    if (!questions?.length) return "";
    const items = questions
      .map(
        (q) => `
      <details class="question-card">
        <summary>
          <span class="q-icon">${icon}</span>
          <span class="q-text">${escapeHtml(q.question)}</span>
          <span class="q-diff">${escapeHtml(q.difficulty || "")}</span>
        </summary>
        <div class="q-answer">
          <p><strong>Suggested approach:</strong> ${escapeHtml(q.suggested_answer || "—")}</p>
          ${(q.tips || []).length ? `<ul class="styled-list">${q.tips.map((t) => `<li>${escapeHtml(t)}</li>`).join("")}</ul>` : ""}
        </div>
      </details>`
      )
      .join("");
    return `<div class="output-section full"><h5>${title}</h5>${items}</div>`;
  }

  return outputCard(
    `Interview prep · ${escapeHtml(data.role)} @ ${escapeHtml(data.company)}`,
    "🎯",
    `
    <p class="lead">${escapeHtml(data.preparation_notes || "Review these questions and practice out loud.")}</p>
    ${(data.weak_areas || []).length ? `<div class="output-section"><h5>Focus areas</h5><div class="tags">${chipList(data.weak_areas, "tag tag-warn")}</div></div>` : ""}
    ${(data.learning_resources || []).length ? `<div class="output-section"><h5>Resources</h5><ul class="styled-list">${data.learning_resources.map((r) => `<li>${escapeHtml(r)}</li>`).join("")}</ul></div>` : ""}
    ${questionBlock("JD-focused technical (80–90%)", jdTech.length ? jdTech : otherTech, "⌘")}
    ${questionBlock("Resume deep-dive (10–20%)", resumeTech, "📎")}
    ${questionBlock("Behavioral (always included)", data.behavioral_questions, "◆")}
    ${questionBlock("Company questions", data.company_questions, "◇")}
  `
  );
}

function renderMockEvaluation(ev) {
  if (!ev) return "";
  const scores = [
    ["Overall", ev.overall_score],
    ["Technical", ev.technical_accuracy],
    ["Communication", ev.communication],
    ["Completeness", ev.completeness],
    ["Relevance", ev.relevance],
  ];
  return outputCard(
    `Score: ${Math.round(ev.overall_score || 0)}%`,
    "✓",
    `
    <p class="lead">${escapeHtml(ev.summary || "")}</p>
    <div class="eval-scores">
      ${scores.map(([label, val]) => `<div class="eval-score-item"><span>${Math.round(val || 0)}</span>${escapeHtml(label)}</div>`).join("")}
    </div>
    <div class="output-grid">
      <div class="output-section"><h5>Strengths</h5><ul class="styled-list">${(ev.strengths || []).map((s) => `<li>${escapeHtml(s)}</li>`).join("") || "<li>—</li>"}</ul></div>
      <div class="output-section"><h5>Improve</h5><ul class="styled-list">${(ev.improvements || []).map((s) => `<li>${escapeHtml(s)}</li>`).join("") || "<li>—</li>"}</ul></div>
    </div>
    ${(ev.follow_up_questions || []).length ? `<div class="output-section full"><h5>Follow-up probes</h5><ul class="styled-list">${ev.follow_up_questions.map((q) => `<li>${escapeHtml(q)}</li>`).join("")}</ul></div>` : ""}
  `
  );
}

function renderResumeUpload(data) {
  if (!data) return "";
  return outputCard(
    "Resume parsed",
    "📄",
    `
    <div class="output-grid">
      <div class="output-section"><h5>Skills</h5><div class="tags">${chipList(data.skills)}</div></div>
      <div class="output-section"><h5>Experience</h5><p class="meta">${(data.experience || []).length} roles extracted</p></div>
      <div class="output-section"><h5>Education</h5><p class="meta">${(data.education || []).length} entries</p></div>
      <div class="output-section"><h5>Certifications</h5><div class="tags">${chipList(data.certifications)}</div></div>
    </div>
    ${data.summary ? `<p class="lead">${escapeHtml(data.summary)}</p>` : ""}
  `
  );
}

function renderJdUpload(data) {
  if (!data) return "";
  return outputCard(
    `${escapeHtml(data.title || "Job")} @ ${escapeHtml(data.company || "Company")}`,
    "📋",
    `
    <div class="output-grid">
      <div class="output-section"><h5>Required skills</h5><div class="tags">${chipList(data.required_skills, "tag tag-warn")}</div></div>
      <div class="output-section"><h5>Preferred skills</h5><div class="tags">${chipList(data.preferred_skills)}</div></div>
    </div>
    <div class="output-section full"><h5>Responsibilities</h5><ul class="styled-list">${(data.responsibilities || []).slice(0, 8).map((r) => `<li>${escapeHtml(r)}</li>`).join("") || "<li>—</li>"}</ul></div>
  `
  );
}

function formatChatText(text) {
  if (!text) return "";
  return `<div class="chat-content">${formatChatBlocks(text)}</div>`;
}

function formatChatBlocks(text) {
  const lines = String(text).split("\n");
  let html = "";
  let inList = false;

  const closeList = () => {
    if (inList) {
      html += "</ul>";
      inList = false;
    }
  };

  const inline = (raw) => {
    let s = escapeHtml(raw);
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/__([^_]+)__/g, "<strong>$1</strong>");
    s = s.replace(/(?<![•\w])\*([^*\n]+)\*(?!\*)/g, "<em>$1</em>");
    return s;
  };

  for (const line of lines) {
    const trimmed = line.trim();

    if (!trimmed) {
      closeList();
      continue;
    }

    const heading = trimmed.match(/^(#{1,3})\s+(.+)$/);
    if (heading) {
      closeList();
      const tag = heading[1].length <= 2 ? "h4" : "h5";
      html += `<${tag} class="chat-h">${inline(heading[2])}</${tag}>`;
      continue;
    }

    if (/^[A-Z][A-Z0-9\s/&-]{2,}:$/.test(trimmed)) {
      closeList();
      html += `<p class="chat-section-label">${inline(trimmed)}</p>`;
      continue;
    }

    const bullet = trimmed.match(/^([•\-\*]|\d+\.)\s+(.+)$/);
    if (bullet) {
      if (!inList) {
        html += '<ul class="chat-list">';
        inList = true;
      }
      html += `<li>${inline(bullet[2])}</li>`;
      continue;
    }

    closeList();
    html += `<p class="chat-p">${inline(trimmed)}</p>`;
  }

  closeList();
  return html || `<p class="chat-p">${inline(text)}</p>`;
}

function renderCareerProfile(p) {
  const synced = p.last_updated
    ? new Date(p.last_updated).toLocaleString()
    : "—";
  return `
    <div class="profile-hero output-card" style="margin-bottom:1.25rem">
      <div class="output-card-body">
        <div class="profile-identity">
          <h3>${escapeHtml(p.full_name || "Your profile")}</h3>
          <p class="meta">${escapeHtml(p.latest_role || "")}${p.years_of_experience != null ? ` · ${p.years_of_experience} yrs exp` : ""}</p>
          <p class="meta">${[p.email, p.phone].filter(Boolean).map(escapeHtml).join(" · ") || ""}</p>
          ${p.education_summary ? `<p class="meta">${escapeHtml(p.education_summary)}</p>` : ""}
        </div>
        <p class="lead">${escapeHtml(p.resume_summary || "Upload your CV under Documents to auto-fill this profile.")}</p>
        <p class="meta" style="margin-top:0.75rem">Last synced from CV/JD: ${escapeHtml(synced)}</p>
      </div>
    </div>
    <div class="cards">
      <div class="card"><h3>Skills</h3><div class="tags" id="profileSkillsLive">${chipList(p.skills)}</div></div>
      <div class="card"><h3>Technologies</h3><div class="tags" id="profileTechLive">${chipList(p.technologies)}</div></div>
      <div class="card"><h3>Certifications</h3><div class="tags">${chipList(p.certifications)}</div></div>
      <div class="card"><h3>Career goals</h3><div class="tags">${chipList(p.career_goals)}</div></div>
      <div class="card"><h3>Preferred roles</h3><div class="tags">${chipList(p.preferred_roles)}</div></div>
      <div class="card"><h3>Locations</h3><div class="tags">${chipList(p.preferred_locations)}</div></div>
      ${
        p.target_role && p.target_company
          ? `<div class="card" style="grid-column:1/-1"><h3>Active target (from JD)</h3><p><strong>${escapeHtml(p.target_role)}</strong> @ ${escapeHtml(p.target_company)}</p></div>`
          : ""
      }
    </div>`;
}

function renderAppStats(stats) {
  const items = [
    ["Total", stats.total, ""],
    ["Applied", stats.applied, "badge-applied"],
    ["Interviews", stats.interview_scheduled, "badge-interview"],
    ["Offers", stats.offer_received, "badge-offer"],
    ["Rejected", stats.rejected, "badge-rejected"],
    ["Upcoming", stats.upcoming_interviews, "badge-interview"],
  ];
  return `<div class="stats-row">${items
    .map(
      ([label, val, cls]) =>
        `<div class="stat-box"><span class="stat-val ${cls}">${val}</span><span class="stat-label">${label}</span></div>`
    )
    .join("")}</div>`;
}

function renderApplicationsList(apps, upcoming) {
  let html = "";
  if (upcoming?.length) {
    html += `<div class="output-section full" style="margin-bottom:1rem"><h5>Upcoming interviews</h5>`;
    html += upcoming
      .map(
        (a) => `
      <div class="app-item app-item-highlight">
        <div><h4>${escapeHtml(a.role)} @ ${escapeHtml(a.company)}</h4>
        <div class="meta">Interview: ${escapeHtml(a.interview_date || "TBD")}</div></div>
        <span class="badge badge-interview">${escapeHtml(a.status)}</span>
      </div>`
      )
      .join("");
    html += `</div>`;
  }
  if (!apps?.length) {
    return (
      html +
      '<p class="meta" style="text-align:center;padding:2rem">No applications yet. Use <strong>Track uploaded job</strong> after uploading a JD.</p>'
    );
  }
  html += apps
    .map((a) => {
      const score =
        a.match_score != null
          ? `<span class="match-pill">${Math.round(a.match_score)}% match</span>`
          : "";
      const source = a.source === "job_upload" ? '<span class="tag tag-sm">From JD</span>' : "";
      return `
      <div class="app-item" data-app-id="${escapeHtml(a.id)}">
        <div class="app-item-main">
          <h4>${escapeHtml(a.role)} @ ${escapeHtml(a.company)}</h4>
          <div class="meta">Applied: ${escapeHtml(a.applied_date || "—")} ${score} ${source}</div>
          <div class="meta">${escapeHtml(a.notes || "")}</div>
        </div>
        <div class="app-item-actions">
          <select class="app-status-select" data-id="${escapeHtml(a.id)}" aria-label="Status">
            ${["Applied", "Interview Scheduled", "Rejected", "Offer Received", "Withdrawn"]
              .map(
                (s) =>
                  `<option value="${s}" ${s === a.status ? "selected" : ""}>${s}</option>`
              )
              .join("")}
          </select>
          <button type="button" class="btn btn-ghost btn-sm app-delete-btn" data-id="${escapeHtml(a.id)}">Remove</button>
        </div>
      </div>`;
    })
    .join("");
  return html;
}

function bindCopyLetter(container, data) {
  const btn = container.querySelector(".copy-letter-btn");
  if (!btn) return;
  btn.addEventListener("click", () => {
    const text = data.full_text || [data.salutation, ...(data.body_paragraphs || []), data.closing].filter(Boolean).join("\n\n");
    navigator.clipboard.writeText(text);
    btn.textContent = "Copied!";
    setTimeout(() => { btn.textContent = "Copy full letter"; }, 2000);
  });
}
