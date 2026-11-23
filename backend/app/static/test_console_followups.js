// Test console: questions the AI could not answer -> add the answer to the booklet, or call back.
let followFolder = "";

let openQuestions = []; // for highlighting them in the transcript

async function loadFollowups(folder, target = "followups") {
  followFolder = folder;
  const res = await fetch(`/sessions/${encodeURIComponent(folder)}/followups`);
  const f = res.ok ? await res.json() : { open: [] };
  openQuestions = f.open;
  highlightTranscript();
  if (!f.open.length) return ($(target).innerHTML = "");
  const call = f.agency_phone
    ? ` <button onclick="callBack('${esc(f.agency_phone)}')">Call ${esc(f.agency_name || "agent")} back (${esc(f.agency_phone)})</button>` : "";
  $(target).innerHTML = `<div class="followups"><h3>Questions to answer (${f.open.length})${call}</h3>` +
    f.open.map((q) => `<div class="fq" id="fq${q.index}">
      <div><span class="when" onclick="seekCall('${esc(q.at || "")}')">${esc(q.at || "")}</span>${esc(q.question)}</div>
      <div><input id="ft${q.index}" placeholder="Topic, e.g. 年齢" size="12">
        <input id="fa${q.index}" placeholder="Answer for the booklet, e.g. 42歳です" size="30">
        <button onclick="resolveQ(${q.index}, 'booklet')">Add to booklet</button>
        <button onclick="resolveQ(${q.index}, 'called')">Called back — done</button></div></div>`).join("") + "</div>";
}

async function resolveQ(index, how) {
  const body = { how, topic: $(`ft${index}`).value.trim(), answer: $(`fa${index}`).value.trim() };
  const res = await fetch(`/sessions/${encodeURIComponent(followFolder)}/followups/${index}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) return addTurn("err", "follow-up", typeof data.detail === "string" ? data.detail : "Failed.");
  addTurn("sys", "follow-up", how === "booklet" ? `Added to the booklet: ${body.topic} → ${body.answer}` : "Marked as done.");
  loadFollowups(followFolder, $("pastCall").hidden ? "followups" : "pastFollowups");
  loadPastCalls();
}

async function callBack(number) {
  const res = await fetch("/calls/dial", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ number }),
  });
  addTurn(res.ok ? "sys" : "err", "call", res.ok ? `Zoom is calling ${number} (just you, no AI).` : "Could not dial.");
}

function seekCall(at) {
  const [m, s] = (at || "0:0").split(":").map(Number);
  const audio = $("pastAudio");
  const src = `/sessions/${encodeURIComponent(followFolder)}/audio`;
  if (!audio.src.endsWith(src)) audio.src = src;
  $("pastCall").hidden = false;
  const go = () => { audio.currentTime = Math.max(0, m * 60 + s - 2); audio.play(); };
  audio.readyState >= 1 ? go() : audio.addEventListener("loadedmetadata", go, { once: true });
}

const norm = (t) => (t || "").replace(/[\s「」、。，,．.？?！!…ー]|えー|あの|うん|えっと/g, "");

function sharesRun(question, line) {
  // True if the line contains any 6-character piece of the question (tolerates fillers
  // and the report's light rewording). Short questions (e.g. 何歳ですか) must appear whole.
  if (question.length < 3) return false;
  const size = Math.min(6, question.length);
  for (let i = 0; i + size <= question.length; i++) {
    if (line.includes(question.slice(i, i + size))) return true;
  }
  return false;
}

function highlightTranscript() {
  // Yellow lines = where the agent asked something the AI could not answer.
  document.querySelectorAll("#pastTranscript .tl").forEach((line) => {
    const text = norm(line.dataset.text);
    const hit = line.dataset.who === "agent" && openQuestions.some((q) =>
      (q.at && line.dataset.at === q.at) || sharesRun(norm(q.question), text));
    line.classList.toggle("hl", hit);
  });
}
