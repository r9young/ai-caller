// Test console: operator controls during a call.
// Pause AI / private instruction: always. Jump in / Ask AI (hold or ⌥ Option): need headphones.
let takenOver = false, asking = false, paused = false;

function showOperator(msg) {
  const running = msg.state === "running";
  $("operatorPanel").hidden = !running;
  if (!running) return showMode({ takeover: false, asking: false, paused: false });
  const op = msg.operator, talk = !!(op && op.can_talk);
  $("takeover").disabled = !talk;
  $("operatorStatus").textContent = !op ? "jump in: not set up (start via zoom-bridge backend)"
    : talk ? `listening on: ${op.headset} · your mic: ${op.mic}`
    : `listening on: ${op.headset} · connect headphones to jump in (no echo)`;
}

function showMode(m) {
  takenOver = m.takeover; asking = m.asking; paused = !!m.paused;
  $("takeover").textContent = takenOver ? "Hand back to AI" : "Jump in";
  $("takeover").classList.toggle("active", takenOver);
  $("ask").disabled = !takenOver;
  $("ask").classList.toggle("active", asking);
  $("pause").textContent = paused ? "Resume AI" : "Pause AI";
  $("pause").classList.toggle("active", paused);
  $("pause").disabled = takenOver;
}

async function control(path, body, update = true) {
  const res = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) return addTurn("err", "operator", data.detail || "Failed.");
  if (update) showMode(data);
}

$("takeover").onclick = () => control("/test/takeover", { on: !takenOver });
$("pause").onclick = () => control("/test/pause", { on: !paused });
const sendInstruction = () => {
  const text = $("instruction").value.trim();
  if (!text) return;
  control("/test/instruction", { text }, false);
  $("instruction").value = "";
};
$("sendInstruction").onclick = sendInstruction;
$("instruction").onkeydown = (e) => { if (e.key === "Enter") sendInstruction(); };

let askHeld = false;
let askRequest = Promise.resolve();
function holdAsk(on) {
  if (on === askHeld || (on && !takenOver)) return;
  askHeld = on;
  // Send the release even if the press is still awaiting its response.
  askRequest = askRequest.then(() => control("/test/ask", { on }))
    .catch((error) => addTurn("err", "operator", error.message));
}
const askStart = () => holdAsk(true);
const askEnd = () => holdAsk(false);
$("ask").onmousedown = askStart;
$("ask").onmouseup = askEnd;
$("ask").onmouseleave = askEnd;
document.addEventListener("keydown", (e) => { if (e.key === "Alt" && !e.repeat) askStart(); });
document.addEventListener("keyup", (e) => { if (e.key === "Alt") askEnd(); });
window.addEventListener("blur", askEnd);
