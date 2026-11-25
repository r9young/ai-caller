// Read one advertisement, check the details, then save it as the listing for the call.
let currentListingCode = "";
let draft = null;
let listingPending = false;
let listingRevision = 0;

const yenText = (value) => value == null ? "" : `¥${value.toLocaleString("en-US")}`;
const notice = (message) => { $("listingNotice").textContent = message; };

function listingGroup(title, pairs) {
  const present = pairs.filter(([, value]) => value != null && value !== "");
  if (!present.length) return;
  const section = document.createElement("section");
  const heading = document.createElement("h3");
  heading.textContent = title;
  section.append(heading);
  const dl = document.createElement("dl");
  for (const [label, value] of present) {
    const dt = document.createElement("dt");
    const dd = document.createElement("dd");
    dt.textContent = label;
    dd.textContent = value;
    dl.append(dt, dd);
  }
  section.append(dl);
  $("listingDetails").append(section);
}

function showListing(listing, missing = []) {
  draft = listing;
  $("listingCard").hidden = false;
  $("lName").value = listing.name;
  $("lRoom").value = listing.room;
  $("lPhone").value = listing.agency.phone;
  $("listingUrl").value = listing.url;
  $("listingSummary").textContent = [listing.name, listing.room && `${listing.room}号室`,
    listing.layout, listing.size_m2 && `${listing.size_m2}㎡`, yenText(listing.rent_yen),
    listing.agency.name, listing.code].filter(Boolean).join(" · ");
  $("listingMissing").textContent = missing.length ? `Please fill in: ${missing.join(", ")}` : "";
  const source = $("listingSource");
  source.hidden = !/^https:\/\/(?:www\.)?suumo\.jp\/chintai\//.test(listing.url);
  if (!source.hidden) source.href = listing.url;
  else source.removeAttribute("href");
  $("listingDetails").replaceChildren();
  listingGroup("Rent & initial costs", [["賃料", yenText(listing.rent_yen)],
    ["管理費・共益費", yenText(listing.management_fee_yen)], ...Object.entries(listing.costs || {})]);
  listingGroup("Room & building", [["間取り", listing.layout], ["専有面積", listing.size_m2 && `${listing.size_m2}㎡`],
    ["階建", listing.floor], ["建物種別", listing.building_type], ["築年数", listing.built],
    ...Object.entries(listing.unit_details || {})]);
  listingGroup("Location & access", [["所在地", listing.address], ["アクセス", listing.stations.join("\n")]]);
  listingGroup("Agency", [["店舗", listing.agency.name], ["電話", listing.agency.phone],
    ["営業時間", listing.agency.hours], ["店舗所在地", listing.agency.address], ["情報更新日", listing.updated_on]]);
  listingGroup("AI reading", (listing.page_notes || []).map(n => [`${n.topic} · ${n.source}`, n.quote]));
  listingGroup("Listing highlights & amenities", [["POINT", (listing.highlights || []).join("\n")],
    ["設備", (listing.amenities || []).join("、")]]);
  listingGroup("Lease & conditions", Object.entries(listing.terms || {}));
}

function useListing(listing) {
  currentListingCode = listing.code;
  $("phone").value = listing.agency.phone;
  $("propertyName").value = listing.name;
  $("room").value = listing.room;
  listingPending = false;
  syncCallButtons(state);
}

function beginSelection() {
  listingRevision++;
  draft = null;
  currentListingCode = "";
  listingPending = true;
  $("listingCard").hidden = true;
  $("propertyName").value = $("room").value = $("phone").value = "";
  syncCallButtons(state);
  return listingRevision;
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

async function loadSaved(selectCode = "", revision = listingRevision) {
  const listings = await api("GET", "/listings");
  if (revision !== listingRevision) return;
  $("savedListings").replaceChildren(new Option("Saved properties…", ""));
  for (const l of listings) {
    const label = [l.name, l.room && `${l.room}号室`, l.layout, yenText(l.rent_yen),
      l.agency.name, l.code].filter(Boolean).join(" · ");
    $("savedListings").add(new Option(label, l.code));
  }
  $("savedListings").value = selectCode;
}

$("readListing").onclick = async () => {
  const url = $("listingUrl").value.trim();
  if (!url) { notice("Paste a SUUMO listing link first."); return; }
  const revision = beginSelection();
  $("savedListings").value = "";
  notice("Reading the listing…");
  try {
    const { listing, missing, ai_status } = await api("POST", "/listings/read", { url });
    if (revision !== listingRevision) return;
    showListing(listing, missing);
    notice(ai_status === "unavailable" ? "Page details loaded. AI reading was unavailable. Review and save to use this listing."
      : "Review and save to use this listing.");
  } catch (e) {
    if (revision === listingRevision) {
      listingPending = false;
      syncCallButtons(state);
      notice(e.message);
    }
  }
};

$("saveListing").onclick = async () => {
  if (!draft) return;
  const revision = listingRevision;
  const listing = { ...draft, name: $("lName").value.trim(), room: $("lRoom").value.trim(),
    agency: { ...draft.agency, phone: $("lPhone").value.trim() } };
  $("saveListing").disabled = true;
  try {
    const saved = await api("POST", "/listings", listing);
    if (revision !== listingRevision) return;
    showListing(saved);
    useListing(saved);
    notice("Saved and selected for the call.");
    await loadSaved(saved.code, revision);
  } catch (e) {
    if (revision === listingRevision) notice(e.message);
  } finally {
    $("saveListing").disabled = false;
  }
};

$("savedListings").onchange = async () => {
  const code = $("savedListings").value;
  const revision = beginSelection();
  if (!code) {
    $("listingUrl").value = "";
    listingPending = false;
    syncCallButtons(state);
    notice("");
    return;
  }
  notice("Loading saved listing…");
  try {
    const listing = await api("GET", `/listings/${encodeURIComponent(code)}`);
    if (revision !== listingRevision) return;
    showListing(listing);
    useListing(listing);
    notice("Saved listing selected. Read its link again to refresh the page details.");
  } catch (e) {
    if (revision === listingRevision) { notice(e.message); listingPending = false; syncCallButtons(state); }
  }
};

for (const id of ["lName", "lRoom", "lPhone"]) {
  $(id).oninput = () => {
    listingPending = true;
    syncCallButtons(state);
    notice("Save your edits to use this listing.");
  };
}
loadSaved().catch(e => notice(e.message));
