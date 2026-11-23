// Test console: operator controls. "Jump in" = you talk to the agent, the AI listens.
// While jumped in, hold "Ask AI" (or the Option key) to ask the AI privately.
let takenOver = false, asking = false;

function showOperator(msg) {
  const ready = msg.state === "running" && msg.operator;
  $("operatorPanel").hidden = !ready;
  if (ready) {
    const talk = msg.operator.can_talk;
    $("takeover").disabled = !talk;
    $("operatorStatus").textContent = `listening on: ${msg.operator.headset}` +
      (talk ? ` · your mic: ${msg.operator.mic}` : " · connect headphones to jump in (no echo)");
  }
  if (msg.state !== "running") showMode({ takeover: false, asking: false });
}

function showMode(m) {
  takenOver = m.takeover; asking = m.asking;
  $("takeover").textContent = takenOver ? "Hand back to AI" : "Jump in";
  $("takeover").classList.toggle("active", takenOver);
  $("ask").disabled = !takenOver;
  $("ask").classList.toggle("active", asking);
}

async function control(path, on) {
  const res = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ on }),
  });
  const data = await res.json();
  if (!res.ok) return addTurn("err", "operator", data.detail || "Failed.");
  showMode(data);
}

$("takeover").onclick = () => control("/test/takeover", !takenOver);

const askStart = () => { if (takenOver && !asking) control("/test/ask", true); };
const askEnd = () => { if (asking) control("/test/ask", false); };
$("ask").onmousedown = askStart;
$("ask").onmouseup = askEnd;
$("ask").onmouseleave = askEnd;
document.addEventListener("keydown", (e) => { if (e.key === "Alt" && !e.repeat) askStart(); });
document.addEventListener("keyup", (e) => { if (e.key === "Alt") askEnd(); });
