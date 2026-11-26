// Test console: show the report for the call that just ended.
const LABELS = { availability: "Still available?", applications: "Applications?",
  foreign_applicants: "Foreign applicants?" };
const GOOD = ["available", "none", "accepted"], BAD = ["unavailable", "exists", "not_accepted"];

function reportRow(key, a) {
  const cls = GOOD.includes(a.value) ? "ok" : BAD.includes(a.value) ? "no" : "unk";
  return `<div class="rrow"><div>${LABELS[key]}</div>` +
    `<div class="rval ${cls}">${esc(a.value)} <span class="rquote">(${esc(a.confidence)})</span></div>` +
    `<div>${a.quote ? `「${esc(a.quote)}」` : ""}<div class="rquote">${esc(a.note)}</div></div></div>`;
}

function showReport(r, folder) {
  // Older reports may lack newer sections; fill in empty ones.
  r = { agent_questions: [], agent_messages: [], follow_up_reasons: [], summary: "", ...r };
  r.viewing = { agent_offered: false, proposed_times: [], ...(r.viewing || {}) };
  const questions = r.agent_questions.map((q) =>
    `<li>${q.at ? `[${esc(q.at)}] ` : ""}${esc(q.question)}${q.needs_follow_up ? " <b>→ follow up</b>" : ""}</li>`).join("");
  const viewing = r.viewing.agent_offered
    ? `<p>Viewing offered${r.viewing.proposed_times.length ? ": " + esc(r.viewing.proposed_times.join(", ")) : ""}</p>` : "";
  $("report").innerHTML =
    Object.keys(LABELS).map((k) => reportRow(k, r[k])).join("") +
    `<p>${esc(r.summary)}</p>` + viewing +
    (questions ? `<div>The agent asked:</div><ul class="rlist">${questions}</ul>` : "") +
    (r.agent_messages.length ? `<div>Messages from the agent:</div><ul class="rlist">${r.agent_messages
      .map((m) => `<li>${esc(m.what)}: <b>${esc(m.value)}</b></li>`).join("")}</ul>` : "") +
    (r.follow_up_required ? `<div>Follow up:</div><ul class="rlist">${r.follow_up_reasons.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "") +
    `<p class="rquote">sessions/${esc(folder)}/report.json</p>`;
  $("reportPanel").hidden = false;
  if (folder) loadFollowups(folder);
}
