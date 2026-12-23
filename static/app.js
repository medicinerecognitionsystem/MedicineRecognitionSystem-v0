import { medicinesIn, spokenSentences } from "./label.js";
import { Speaker } from "./speaker.js";

const NOTHING_FOUND = "No medicine found. Move closer";
const UNREADABLE = "Couldn't read the photo. Try again";
const MESSAGES = { 406: UNREADABLE, 415: "Use a JPEG or PNG photo", 422: NOTHING_FOUND, 500: UNREADABLE };
// The first scan loads the OCR model, which is slow.
const TIMEOUT_MILLIS = 120_000;
const MESSAGE_MILLIS = 4_000;

const byId = (id) => document.getElementById(id);
const file = byId("file");
const photo = byId("photo");
const frame = document.querySelector(".frame");
const prompt = document.querySelector(".prompt");
const message = byId("message");
const result = byId("result");

const speaker = new Speaker(showSpeaking);
let messageTimer;

/** A failure with a message for the person scanning. */
class ScanError extends Error {}

// --- States: ready, scanning, done ------------------------------------------

function setState(state) {
  document.body.dataset.state = state;
  file.disabled = state !== "ready";
  result.hidden = state !== "done";
}

const isScanning = () => document.body.dataset.state === "scanning";

function showReady() {
  speaker.stop();
  showPhoto(null);
  setState("ready");
}

async function scan(picked) {
  if (isScanning()) return;
  speaker.stop();
  showMessage("");
  if (!picked.type.startsWith("image/")) return showMessage(MESSAGES[415]);

  showPhoto(picked);
  setState("scanning");
  try {
    const medicines = await identify(picked);
    showMedicines(medicines);
    setState("done");
    // The sheet is still sliding in, and scrolling to it would shift the page.
    result.focus({ preventScroll: true });
    speaker.speak(spokenSentences(medicines));
  } catch (error) {
    if (!(error instanceof ScanError)) throw error;
    showMessage(error.message);
  } finally {
    if (isScanning()) showReady();
  }
}

async function identify(picked) {
  const body = new FormData();
  body.append("photo", picked);
  // Only the Django backend has this token.
  const token = document.querySelector("[name=csrfmiddlewaretoken]")?.value;

  let response, answer;
  try {
    response = await fetch("/api/upload", {
      method: "POST",
      headers: token ? { "X-CSRFToken": token } : {},
      body,
      signal: AbortSignal.timeout(TIMEOUT_MILLIS),
    });
    answer = await response.json().catch((error) => {
      if (error instanceof SyntaxError) return {};
      throw error;
    });
  } catch (error) {
    throw new ScanError(
      error.name === "TimeoutError" ? "The server took too long" : "Can't reach the server",
    );
  }

  if (!response.ok) {
    throw new ScanError(
      MESSAGES[response.status] ?? (answer.error || `Something went wrong (${response.status})`),
    );
  }
  const medicines = medicinesIn(answer);
  if (!medicines.length) throw new ScanError(NOTHING_FOUND);
  return medicines;
}

// --- Showing things ---------------------------------------------------------

function showPhoto(picked) {
  if (photo.src) URL.revokeObjectURL(photo.src);
  if (picked) photo.src = URL.createObjectURL(picked);
  else photo.removeAttribute("src");
  photo.hidden = !picked;
  prompt.hidden = Boolean(picked);
  if (!picked) frame.style.removeProperty("--ratio");
}

// The brackets fit the photo, within reason.
photo.addEventListener("load", () => {
  const ratio = photo.naturalWidth / photo.naturalHeight;
  frame.style.setProperty("--ratio", Math.min(2, Math.max(0.6, ratio)));
});

function showMessage(text) {
  clearTimeout(messageTimer);
  message.textContent = text;
  message.hidden = !text;
  if (text) messageTimer = setTimeout(showMessage, MESSAGE_MILLIS, "");
}

function showMedicines(medicines) {
  // Label text goes in as text, never as markup.
  const cards = medicines.map((medicine, index) => {
    const card = byId("medicine").content.cloneNode(true);
    const fill = (selector, text) => {
      card.querySelector(selector).textContent = text;
    };
    fill("h2", medicine.name);
    fill(".purpose", medicine.purpose);
    fill(".warning h3 span", medicine.warningTitle);
    fill(".warning p", medicine.warning);
    card.querySelector(".warning").hidden = !medicine.warning;
    card.querySelector(".no-details").hidden = Boolean(medicine.purpose || medicine.warning);

    // One button, beside the first name, for all of them.
    const button = card.querySelector(".speech");
    if (index > 0 || !Speaker.isSupported) button.remove();
    button.addEventListener("click", () => {
      if (speaker.isSpeaking) speaker.stop();
      else speaker.speak(spokenSentences(medicines));
    });
    return card;
  });
  byId("medicines").replaceChildren(...cards);
  showSpeaking(false);
}

function showSpeaking(isSpeaking) {
  const button = document.querySelector(".speech");
  if (!button) return;
  button.querySelector("use").setAttribute("href", isSpeaking ? "#volume-on" : "#volume-off");
  button.setAttribute("aria-label", isSpeaking ? "Stop reading aloud" : "Read aloud");
}

// --- Choosing a photo -------------------------------------------------------

byId("choose").addEventListener("click", () => file.click());
byId("again").addEventListener("click", showReady);

file.addEventListener("change", () => {
  const [picked] = file.files;
  if (picked) scan(picked);
  // So that choosing the same file again counts as a change.
  file.value = "";
});

// The whole page takes a drop, so a near miss does not open the file instead.
let dragDepth = 0;
const setDragging = (depth) => {
  dragDepth = depth;
  document.body.classList.toggle("dragging", depth > 0);
};
addEventListener("dragenter", () => setDragging(dragDepth + 1));
addEventListener("dragleave", () => setDragging(dragDepth - 1));
addEventListener("dragover", (event) => event.preventDefault());
addEventListener("drop", (event) => {
  event.preventDefault();
  setDragging(0);
  const { files } = event.dataTransfer;
  if (files.length === 1) scan(files[0]);
  else if (files.length > 1) showMessage("One photo at a time");
});
