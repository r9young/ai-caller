// Test console: provisional answers while the call runs (same rows as the final report).
function showStatus(s) {
  $("liveStatus").innerHTML = ["availability", "applications", "foreign_applicants"]
    .map((k) => reportRow(k, s[k])).join("");
  $("statusTime").textContent = s.updated_at ? `updated ${s.updated_at.slice(11, 19)}` : "";
  $("statusPanel").hidden = false;
}

function clearStatus() {
  $("liveStatus").innerHTML = "";
  $("statusPanel").hidden = true;
}

// After a page reload during a call, show the latest status straight away.
fetch("/session/status").then((r) => r.json()).then((d) => d.provisional && showStatus(d.provisional));
