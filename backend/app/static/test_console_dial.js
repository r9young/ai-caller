// Test console: "Call via Zoom" = Zoom dials AND the AI starts (it opens when they answer).
$("dial").onclick = async () => {
  const number = $("phone").value.trim();
  if (!number) return addTurn("err", "call", "Enter a phone number first.");
  const property = currentListingCode
    ? { listing_code: currentListingCode }
    : { property_name: $("propertyName").value.trim(), room: $("room").value.trim() };
  $("dial").disabled = true;
  try {
    const res = await fetch("/test/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...property, dial_number: number }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Could not call.");
    addTurn("sys", "call", `Zoom is dialing ${number}. The AI will speak when they answer.`);
  } catch (e) {
    addTurn("err", "call", e.message);
  } finally {
    setTimeout(() => ($("dial").disabled = false), 3000);
  }
};
