// Test console: everything that draws on the page (no networking here).
const $ = (id) => document.getElementById(id);
const esc = (text) => {
  const div = document.createElement("div");
  div.textContent = text ?? "";
  return div.innerHTML;
};
let lastTurn = null; // the transcript line currently being extended

function syncCallButtons(sessionState) {
  $("start").disabled = $("dial").disabled = sessionState !== "idle" || listingPending;
}

function showState(msg) {
  const state = msg.state;
  $("status").textContent = state;
  $("status").className = "badge " + state;
  syncCallButtons(state);
  $("stop").disabled = !(state === "running" || state === "connecting");
  $("propertyName").disabled = $("room").disabled = state !== "idle";
  if (state === "running") {
    const delegate = msg.delegate_model
      ? ` · delegate ${esc(msg.delegate_model)}${msg.web_search ? " + web search" : ""}` : "";
    $("details").innerHTML =
      `<b>${esc(msg.property)}</b><br>${esc(msg.model)} · voice ${esc(msg.voice)}${delegate}` +
      `<br>${esc(msg.input_device)} → ${esc(msg.output_device)} · ${esc(msg.echo_mode)}`;
  } else if (state !== "connecting") {
    $("details").textContent = "";
    showLevels({ mic: 0, ai: 0, mic_muted: false });
  }
  if (state !== "running") lastTurn = null;
}

function addTurn(kind, label, text) {
  const box = $("transcript");
  box.querySelector(".empty")?.remove();
  const row = document.createElement("div");
  row.className = "turn " + kind;
  row.innerHTML = `<div class="who"></div><div class="text"></div>`;
  row.querySelector(".who").textContent = label;
  row.querySelector(".text").textContent = text;
  box.appendChild(row);
  box.scrollTop = box.scrollHeight;
  if (kind === "sys" || kind === "err") lastTurn = null;
  return row;
}

function addTranscript(speaker, text) {
  // Deltas from the same speaker extend the current line; a new speaker starts a new line.
  if (lastTurn && lastTurn.dataset.speaker === speaker) {
    lastTurn.querySelector(".text").textContent += text;
    $("transcript").scrollTop = $("transcript").scrollHeight;
  } else {
    const label = { ai: "AI", ai_private: "AI→you", agent: "Agent", operator: "You" }[speaker] || speaker;
    lastTurn = addTurn(speaker === "ai_private" ? "ai" : speaker, label, text);
    lastTurn.dataset.speaker = speaker;
  }
}

function showLevels(msg) {
  const pct = (v) => Math.min(100, Math.sqrt(v) * 250) + "%"; // sqrt so quiet speech shows
  $("micFill").style.width = pct(msg.mic);
  $("aiFill").style.width = pct(msg.ai);
  $("micMuted").style.visibility = msg.mic_muted ? "visible" : "hidden";
}
