// Test console: SUUMO link -> read -> check/edit -> save & use; or pick a saved property.
let currentListingCode = ""; // set when a saved listing is in use (Start sends it)
let draft = null; // the listing being checked before saving

const yenText = (v) => (v == null ? "" : v >= 10000 ? `${v / 10000}万円` : `${v}円`);

function showListing(listing, missing = []) {
  draft = listing;
  $("listingCard").hidden = false;
  $("lName").value = listing.name;
  $("lRoom").value = listing.room;
  $("lPhone").value = listing.agency.phone;
  const facts = [listing.floor, listing.layout, listing.size_m2 && `${listing.size_m2}㎡`,
    yenText(listing.rent_yen), listing.address, listing.agency.name].filter(Boolean);
  $("listingSummary").innerHTML = esc(facts.join(" · ")) +
    (missing.length ? `<br><span class="warn">Please fill in: ${esc(missing.join(", "))}</span>` : "");
}

function useListing(listing) {
  currentListingCode = listing.code;
  $("phone").value = listing.agency.phone; // the agency's number, ready to dial
  $("propertyName").value = listing.name;
  $("room").value = listing.room;
}

async function api(method, path, body) {
  const res = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : res.statusText);
  return data;
}

async function loadSaved(selectCode = "") {
  const listings = await api("GET", "/listings");
  $("savedListings").innerHTML = `<option value="">Saved properties…</option>` +
    listings.map((l) => `<option value="${esc(l.code)}">${esc(`${l.name} ${l.room}号室 (${l.layout})`)}</option>`).join("");
  $("savedListings").value = selectCode;
}

$("readListing").onclick = async () => {
  $("readListing").disabled = true;
  try {
    const { listing, missing } = await api("POST", "/listings/read", { url: $("listingUrl").value.trim() });
    showListing(listing, missing);
  } catch (e) {
    addTurn("err", "listing", e.message);
  } finally {
    $("readListing").disabled = false;
  }
};

$("saveListing").onclick = async () => {
  if (!draft) return;
  draft.name = $("lName").value.trim();
  draft.room = $("lRoom").value.trim();
  draft.agency.phone = $("lPhone").value.trim();
  try {
    const saved = await api("POST", "/listings", draft);
    useListing(saved);
    await loadSaved(saved.code);
    addTurn("sys", "listing", `Saved and selected: ${saved.name} ${saved.room}号室`);
  } catch (e) {
    addTurn("err", "listing", e.message);
  }
};

$("savedListings").onchange = async () => {
  const code = $("savedListings").value;
  if (!code) { currentListingCode = ""; $("listingCard").hidden = true; return; }
  const listing = await api("GET", `/listings/${encodeURIComponent(code)}`);
  showListing(listing);
  useListing(listing);
};

loadSaved().catch(() => {});
