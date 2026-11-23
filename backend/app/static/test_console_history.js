// Test console: past calls. Click one to see its report, transcript, and play the recording.
const SHORT = { available: "空き", unavailable: "満室", none: "申込なし", exists: "申込あり",
  accepted: "外国籍OK", not_accepted: "外国籍NG", conditional: "条件付", unknown: "?", not_asked: "-" };

function resultText(r) {
  return ["availability", "applications", "foreign_applicants"]
    .map((k) => (r[k] ? SHORT[r[k]] || r[k] : "")).filter(Boolean).join(" · ");
}

async function loadPastCalls() {
  const calls = await (await fetch("/sessions")).json();
  $("pastCalls").innerHTML = calls.length ? calls.map((c) =>
    `<div class="call-row" data-id="${esc(c.id)}">` +
    `<div>${esc(c.started_at.slice(5, 16).replace("T", " "))}</div><div>${esc(c.property)}</div>` +
    `<div>${c.has_report ? esc(resultText(c.results)) : "<i>no report</i>"}</div>` +
    `<div>${c.open_questions ? `<span class="badge-open">${c.open_questions} open</span>` : ""}</div></div>`)
    .join("") : "No saved calls yet.";
  document.querySelectorAll(".call-row").forEach((row) => (row.onclick = () => openCall(row.dataset.id)));
}

async function openCall(id) {
  const base = `/sessions/${encodeURIComponent(id)}`;
  $("pastAudio").src = `${base}/audio`; // recording + transcript first: never blocked by the report
  $("pastCall").hidden = false;
  $("reportPanel").hidden = true;
  const turns = await (await fetch(`${base}/transcript`)).json();
  const label = { ai: "AI", ai_private: "AI→you", agent: "Agent", operator: "You", system: "·" };
  const mmss = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  $("pastTranscript").innerHTML = turns.map((t) =>
    `<div class="tl" data-at="${mmss(t.start_s)}" data-who="${esc(t.speaker)}" data-text="${esc(t.text)}">` +
    `[${mmss(t.start_s)}] ${esc(label[t.speaker] || t.speaker)}: ${esc(t.text)}</div>`).join("");
  loadFollowups(id, "pastFollowups"); // highlighted box right above the recording
  try {
    const report = await fetch(`${base}/report`);
    if (report.ok) showReport(await report.json(), null); // box is shown above the recording
  } catch (e) {
    addTurn("err", "report", `Could not show this call's report: ${e.message}`);
  }
  $("pastCall").scrollIntoView({ behavior: "smooth" });
}

loadPastCalls().catch(() => ($("pastCalls").textContent = "Could not load past calls."));
