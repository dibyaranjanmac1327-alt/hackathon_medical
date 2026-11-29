const BUNDLE_STORAGE_KEY = "odisha_er_offline_bundle_v1";

const state = {
  lat: 20.2669,
  lon: 85.8436,
  locationLabel: "Bhubaneswar (Master Canteen / Central)",
  selectedCode: "road_accident",
  bundle: null,
};

function haversineKm(lat1, lon1, lat2, lon2) {
  const R = 6371.0088;
  const toRad = (deg) => (deg * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return R * (2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a)));
}

function updateNetworkBadge() {
  const pill = document.getElementById("offlineStatus");
  if (!pill) return;
  const hasCache = Boolean(localStorage.getItem(BUNDLE_STORAGE_KEY));
  if (navigator.onLine) {
    pill.textContent = hasCache ? "Local Ready (Cached)" : "Connected";
  } else {
    pill.textContent = hasCache ? "Offline Mode Ready" : "Offline (No Cache)";
  }
}

async function loadBundle() {
  try {
    const res = await fetch("/api/offline-bundle");
    if (res.ok) {
      const data = await res.json();
      localStorage.setItem(BUNDLE_STORAGE_KEY, JSON.stringify(data));
      state.bundle = data;
      updateNetworkBadge();
      return data;
    }
  } catch (_) {
    // Fall back to cached offline bundle in localStorage.
  }
  const cached = localStorage.getItem(BUNDLE_STORAGE_KEY);
  if (cached) {
    state.bundle = JSON.parse(cached);
  }
  updateNetworkBadge();
  return state.bundle;
}

function renderLocations(locations) {
  const select = document.getElementById("townSelect");
  select.innerHTML = "";
  locations.forEach((loc) => {
    const opt = document.createElement("option");
    opt.value = `${loc.lat},${loc.lon}`;
    opt.textContent = `${loc.name} (${loc.district})`;
    if (loc.name === state.locationLabel) {
      opt.selected = true;
    }
    select.appendChild(opt);
  });
}

function renderEmergencyButtons(rules) {
  const grid = document.getElementById("emergencyGrid");
  grid.innerHTML = "";
  rules.forEach((rule) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `er-chip ${state.selectedCode === rule.code ? "active" : ""}`;
    btn.innerHTML = `${rule.short_label}<span>${rule.required_capabilities.join(", ")}</span>`;
    btn.addEventListener("click", () => {
      state.selectedCode = rule.code;
      document.getElementById("symptomInput").value = "";
      renderEmergencyButtons(rules);
      runSearch();
    });
    grid.appendChild(btn);
  });
}

function offlineSearch(code, query) {
  const bundle = state.bundle;
  if (!bundle) return null;

  const text = (query || "").trim().toLowerCase();
  const chronicHints = ["diabetes checkup", "routine checkup", "chronic", "thyroid", "dental cleaning"];
  if (text && chronicHints.some((h) => text.includes(h))) {
    return {
      triage: {
        is_acute: false,
        message:
          "This offline tool is for immediate accidents, injuries, and acute attacks—not chronic or routine care. Call 108 / 112 if an emergency develops.",
        rule: null,
      },
      results: [],
    };
  }

  let matchedRule = null;
  if (code && !text) {
    matchedRule = bundle.rules.find((r) => r.code === code) || bundle.rules[0];
  } else if (text) {
    let bestHits = 0;
    bundle.rules.forEach((r) => {
      const hits = r.keywords.filter((kw) => text.includes(kw)).length;
      if (hits > bestHits) {
        bestHits = hits;
        matchedRule = r;
      }
    });
  } else {
    matchedRule = bundle.rules[0];
  }

  const required = matchedRule ? matchedRule.required_capabilities : ["er_24x7"];
  const preferred = matchedRule ? matchedRule.preferred_capabilities : [];

  const scored = bundle.hospitals.map((hospital) => {
    const dist = Math.round(haversineKm(state.lat, state.lon, hospital.lat, hospital.lon) * 100) / 100;
    const capSet = new Set(hospital.capabilities);
    const missing = required.filter((c) => !capSet.has(c));
    const matched = [...new Set([...required, ...preferred])].filter((c) => capSet.has(c));
    const isExact = missing.length === 0 && hospital.is_24x7;
    const prefBonus = Math.min(preferred.filter((c) => capSet.has(c)).length * 1.5, 6.0);
    const score = dist + missing.length * 35.0 + (hospital.is_24x7 ? 0 : 50.0) - prefBonus;
    return {
      hospital,
      distance_km: dist,
      matched_capabilities: matched,
      missing_required: missing,
      score,
      is_exact_match: isExact,
    };
  });

  scored.sort((a, b) => a.score - b.score || a.distance_km - b.distance_km);

  return {
    triage: {
      is_acute: true,
      message: matchedRule
        ? `Acute emergency matched: ${matchedRule.title}`
        : "Showing nearest 24/7 emergency hospitals.",
      rule: matchedRule,
    },
    results: scored.slice(0, 8),
  };
}

function renderResults(payload) {
  const banner = document.getElementById("triageBanner");
  const container = document.getElementById("resultsContainer");
  banner.innerHTML = "";
  container.innerHTML = "";

  if (!payload) {
    banner.innerHTML = `<div class="warning-box">Offline hospital data not loaded yet. Connect once to cache Odisha hospitals.</div>`;
    return;
  }

  const { triage, results } = payload;

  if (!triage.is_acute) {
    banner.innerHTML = `<div class="warning-box"><strong>Non-acute query detected:</strong> ${triage.message}</div>`;
    return;
  }

  if (triage.rule) {
    const stepsHtml = triage.rule.first_aid_steps.map((s) => `<li>${s}</li>`).join("");
    banner.innerHTML = `
      <div class="first-aid-box">
        <h3>Immediate Steps: ${triage.rule.title}</h3>
        <ul>${stepsHtml}</ul>
      </div>
    `;
  } else {
    banner.innerHTML = `<div class="warning-box">${triage.message}</div>`;
  }

  results.forEach((item) => {
    const h = item.hospital;
    const badgeClass = item.is_exact_match ? "match-exact" : "match-fallback";
    const badgeText = item.is_exact_match
      ? "Matches Required Emergency Care"
      : `Nearest 24/7 ER Fallback (missing: ${item.missing_required.join(", ") || "none"})`;

    const capsHtml = item.matched_capabilities
      .map((c) => `<span class="cap-tag">${c.replaceAll("_", " ")}</span>`)
      .join("");

    const card = document.createElement("article");
    card.className = "hospital-card";
    card.innerHTML = `
      <div class="hospital-header">
        <h3 class="hospital-name">${h.name}</h3>
        <span class="distance-badge">${item.distance_km.toFixed(1)} km</span>
      </div>
      <span class="match-badge ${badgeClass}">${badgeText}</span>
      <p class="hospital-meta">${h.address}<br />District: ${h.district} • Phone: ${h.emergency_phone}</p>
      <div class="cap-row">${capsHtml}</div>
      <div class="action-row">
        <a class="action-link" href="tel:${h.emergency_phone}">Call ${h.emergency_phone}</a>
        <a class="action-link map" href="geo:${h.lat},${h.lon}?q=${h.lat},${h.lon}(${encodeURIComponent(h.name)})">Open Maps App</a>
      </div>
    `;
    container.appendChild(card);
  });
}

async function runSearch() {
  const query = document.getElementById("symptomInput").value.trim();
  const code = query ? "" : state.selectedCode;

  try {
    const params = new URLSearchParams({
      lat: String(state.lat),
      lon: String(state.lon),
      limit: "8",
    });
    if (code) params.set("code", code);
    if (query) params.set("q", query);

    const res = await fetch(`/api/hospitals/nearest?${params.toString()}`);
    if (res.ok) {
      const data = await res.json();
      renderResults(data);
      return;
    }
  } catch (_) {
    // Offline fallback computes Haversine + triage completely inside browser.
  }

  renderResults(offlineSearch(code, query));
}

function usePhoneGps() {
  const statusEl = document.getElementById("locStatus");
  if (!navigator.geolocation) {
    statusEl.textContent = "Device GPS unavailable; select an Odisha town above.";
    return;
  }
  statusEl.textContent = "Reading offline GPS satellite fix...";
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      state.lat = pos.coords.latitude;
      state.lon = pos.coords.longitude;
      state.locationLabel = "Phone GPS";
      statusEl.textContent = `GPS fix: ${state.lat.toFixed(4)}, ${state.lon.toFixed(4)} (±${Math.round(pos.coords.accuracy)} m)`;
      runSearch();
    },
    () => {
      statusEl.textContent = "GPS permission denied or indoors — using selected Odisha town.";
    },
    { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 }
  );
}

async function init() {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }
  window.addEventListener("online", updateNetworkBadge);
  window.addEventListener("offline", updateNetworkBadge);

  const bundle = await loadBundle();
  if (bundle) {
    renderLocations(bundle.locations);
    renderEmergencyButtons(bundle.rules);
  }

  document.getElementById("townSelect").addEventListener("change", (e) => {
    const [lat, lon] = e.target.value.split(",").map(Number);
    state.lat = lat;
    state.lon = lon;
    state.locationLabel = e.target.options[e.target.selectedIndex].textContent;
    document.getElementById("locStatus").textContent = `Using offline coordinates for ${state.locationLabel}`;
    runSearch();
  });

  document.getElementById("gpsBtn").addEventListener("click", usePhoneGps);
  document.getElementById("searchBtn").addEventListener("click", runSearch);
  document.getElementById("symptomInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") runSearch();
  });

  document.getElementById("locStatus").textContent = `Using offline coordinates for ${state.locationLabel}`;
  runSearch();
}

init();
