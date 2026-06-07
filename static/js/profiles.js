/**
 * Device-local profiles — each profile maps to an internal id (never shown to user).
 */
const PROFILES_KEY = "career_copilot_profiles";
const ACTIVE_PROFILE_KEY = "career_copilot_active_profile";
const LEGACY_USER_KEY = "career_copilot_user";

/** @type {{ id: string, name: string, createdAt: string }[]} */
let _profiles = [];
/** @type {string | null} */
let _activeId = null;
/** @type {(() => void) | null} */
let _onSwitch = null;

function generateProfileId() {
  if (typeof crypto !== "undefined" && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return `p_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

function loadProfilesFromStorage() {
  try {
    const raw = localStorage.getItem(PROFILES_KEY);
    _profiles = raw ? JSON.parse(raw) : [];
  } catch {
    _profiles = [];
  }
  _activeId = localStorage.getItem(ACTIVE_PROFILE_KEY);
}

function saveProfilesToStorage() {
  localStorage.setItem(PROFILES_KEY, JSON.stringify(_profiles));
  if (_activeId) {
    localStorage.setItem(ACTIVE_PROFILE_KEY, _activeId);
  }
}

function migrateLegacyUser() {
  if (_profiles.length > 0) return false;
  const legacyId = localStorage.getItem(LEGACY_USER_KEY);
  if (!legacyId) return false;
  const name = legacyId === "default" ? "My Profile" : "Saved Profile";
  _profiles.push({ id: legacyId, name, createdAt: new Date().toISOString() });
  _activeId = legacyId;
  saveProfilesToStorage();
  localStorage.removeItem(LEGACY_USER_KEY);
  return true;
}

function getProfiles() {
  return [..._profiles];
}

function getActiveProfile() {
  return _profiles.find((p) => p.id === _activeId) || null;
}

function getActiveProfileId() {
  return _activeId;
}

function getActiveProfileName() {
  return getActiveProfile()?.name || "";
}

async function registerProfileOnServer(profileId, displayName) {
  try {
    const form = new FormData();
    form.append("user_id", profileId);
    form.append("display_name", displayName);
    await fetch("/career-profile/display-name", { method: "POST", body: form });
  } catch {
    /* non-blocking */
  }
}

async function createProfile(name) {
  const trimmed = name.trim();
  if (!trimmed) throw new Error("Please enter your name.");
  const duplicate = _profiles.some((p) => p.name.toLowerCase() === trimmed.toLowerCase());
  if (duplicate) throw new Error("A profile with this name already exists on this device.");

  const profile = {
    id: generateProfileId(),
    name: trimmed,
    createdAt: new Date().toISOString(),
  };
  _profiles.push(profile);
  _activeId = profile.id;
  saveProfilesToStorage();
  await registerProfileOnServer(profile.id, profile.name);
  renderProfileSwitcher();
  return profile;
}

function switchProfile(profileId) {
  if (profileId === _activeId) return;
  if (!_profiles.some((p) => p.id === profileId)) return;
  _activeId = profileId;
  saveProfilesToStorage();
  renderProfileSwitcher();
  if (_onSwitch) _onSwitch();
}

function onProfileSwitch(callback) {
  _onSwitch = callback;
}

function renderProfileSwitcher() {
  const nameEl = document.getElementById("profileActiveName");
  const selectEl = document.getElementById("profileSelect");
  if (!nameEl || !selectEl) return;

  const active = getActiveProfile();
  nameEl.textContent = active?.name || "—";
  const avatarEl = document.getElementById("profileAvatar");
  if (avatarEl && active?.name) {
    avatarEl.textContent = active.name.charAt(0).toUpperCase();
  }

  selectEl.innerHTML = _profiles
    .map(
      (p) =>
        `<option value="${p.id}"${p.id === _activeId ? " selected" : ""}>${escapeProfileHtml(p.name)}</option>`
    )
    .join("");
}

function escapeProfileHtml(s) {
  const d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML;
}

function showProfileModal(mode = "welcome") {
  const modal = document.getElementById("profileModal");
  const title = document.getElementById("profileModalTitle");
  const subtitle = document.getElementById("profileModalSubtitle");
  const input = document.getElementById("profileNameInput");
  const submit = document.getElementById("profileModalSubmit");

  if (!modal) return;

  if (mode === "welcome") {
    title.textContent = "Welcome to Career Copilot";
    subtitle.textContent =
      "Enter your name to create your profile. Your memory, documents, and applications stay private to this profile on this device.";
    submit.textContent = "Get started";
  } else {
    title.textContent = "New profile";
    subtitle.textContent =
      "Add another profile on this device. Each profile has its own separate memory and documents.";
    submit.textContent = "Create profile";
  }

  input.value = "";
  modal.hidden = false;
  modal.dataset.mode = mode;
  document.body.classList.add("modal-open");
  setTimeout(() => input.focus(), 100);
}

function hideProfileModal() {
  const modal = document.getElementById("profileModal");
  if (modal) {
    modal.hidden = true;
    document.body.classList.remove("modal-open");
  }
}

function bindProfileModal() {
  const modal = document.getElementById("profileModal");
  const form = document.getElementById("profileModalForm");
  const input = document.getElementById("profileNameInput");

  if (!form) return;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const submit = document.getElementById("profileModalSubmit");
    const name = input.value.trim();
    if (!name) {
      input.focus();
      return;
    }
    submit.disabled = true;
    try {
      await createProfile(name);
      hideProfileModal();
      if (window.onProfileReady) window.onProfileReady(true);
    } catch (err) {
      if (typeof toast === "function") toast(err.message, "error");
      else alert(err.message);
    } finally {
      submit.disabled = false;
    }
  });
}

function bindProfileSwitcher() {
  const selectEl = document.getElementById("profileSelect");
  const newBtn = document.getElementById("newProfileBtn");

  selectEl?.addEventListener("change", () => {
    switchProfile(selectEl.value);
  });

  newBtn?.addEventListener("click", () => {
    showProfileModal("new");
  });
}

/**
 * Initialize profiles. Calls onReady when an active profile exists.
 * Shows welcome modal for first-time visitors.
 */
function initProfiles(onReady) {
  loadProfilesFromStorage();
  migrateLegacyUser();
  bindProfileModal();
  bindProfileSwitcher();

  if (_activeId && _profiles.some((p) => p.id === _activeId)) {
    renderProfileSwitcher();
    onReady(false);
    return;
  }

  if (_profiles.length > 0) {
    _activeId = _profiles[0].id;
    saveProfilesToStorage();
    renderProfileSwitcher();
    onReady(false);
    return;
  }

  window.onProfileReady = onReady;
  showProfileModal("welcome");
}
