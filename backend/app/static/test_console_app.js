// Test console: talks to the backend (WebSocket events in, button commands out).
let state = "offline";

function onMessage(msg) {
  if (msg.type === "state") {
    if (msg.state === "connecting") { addTurn("sys", "system", "Connecting to OpenAI Live…"); clearStatus(); }
    if (msg.state === "running") addTurn("sys", "system", "Connected. The AI will open the call.");
    if (msg.state === "idle" && (state === "running" || state === "connecting")) {
      addTurn("sys", "system", "Stopped.");
    }
    state = msg.state;
    showState(msg);
    showOperator(msg);
  } else if (msg.type === "transcript") addTranscript(msg.speaker, msg.text);
  else if (msg.type === "level") showLevels(msg);
  else if (msg.type === "info") addTurn("sys", "info", msg.message);
  else if (msg.type === "error") addTurn("err", "error", msg.message);
  else if (msg.type === "report") { showReport(msg.report, msg.folder); loadPastCalls(); }
  else if (msg.type === "mode") showMode(msg);
  else if (msg.type === "status") showStatus(msg.status);
}

function connect() {
  const ws = new WebSocket(`ws://${location.host}/test/ws`);
  ws.onmessage = (e) => onMessage(JSON.parse(e.data));
  ws.onclose = () => {
    state = "offline";
    showState({ state });
    setTimeout(connect, 1500);
  };
}

async function post(path, body) {
  const res = await fetch(path, {
    method: "POST",
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    const detail = (await res.json()).detail;
    addTurn("err", "error", typeof detail === "string" ? detail : "Please enter a property name.");
  }
}

$("start").onclick = () =>
  post(
    "/test/start",
    currentListingCode
      ? { listing_code: currentListingCode }
      : { property_name: $("propertyName").value.trim(), room: $("room").value.trim() },
  );
$("stop").onclick = () => post("/test/stop");
connect();
