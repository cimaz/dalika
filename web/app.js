// Connects to the server and updates the panels.
import { bindControls } from "/web/controls.js";
import { languageCode, setLanguage, t, translatePage } from "/web/i18n.js";
import { bindPanel } from "/web/widgets.js";

const VIEWS = { gauges: "/panels/basic.html", controls: "/panels/controls.html" };
const SILENCE_LIMIT = 3000; // ms without data before the connection counts as lost
const RETRY = 1500;
const FAILED_NOTE = 3000; // ms that the note says a command was not accepted

const main = document.getElementById("panel");
const message = document.getElementById("message");
const note = document.getElementById("note");

let lastState = null;
let socket = null;
let failedUntil = 0;

// We keep keys rather than texts, so they can be translated when the language changes.
function write(element, key) {
  element.dataset.i18n = key;
  const text = key && t(key);
  if (element.textContent !== text) element.textContent = text;
}

function showMessage(key) {
  message.hidden = !key;
  if (key) write(message.firstElementChild, key);
}

function showNote(state) {
  const key = performance.now() < failedUntil ? "notAccepted"
    : state?.source === "mock" ? "mock" : state?.paused ? "paused" : "";
  write(note, key);
}

function send(command) {
  if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(command));
}

function connect(render, showResult) {
  const current = socket = new WebSocket(`ws://${location.host}/ws`);
  let silence;
  let finished = false;

  // When Wi-Fi drops, onclose can take minutes to fire, so we also time the silence.
  const lost = () => {
    if (finished) return;
    finished = true;
    clearTimeout(silence);
    current.close();
    showMessage("lost");
    setTimeout(() => connect(render, showResult), RETRY);
  };
  const heard = () => {
    clearTimeout(silence);
    silence = setTimeout(lost, SILENCE_LIMIT);
  };

  heard();
  current.onclose = lost;
  current.onmessage = event => {
    if (finished) return;
    heard();
    const data = JSON.parse(event.data);
    if (data.result) {
      showResult(data.result);
      if (!data.result.ok) failedUntil = performance.now() + FAILED_NOTE;
      showNote(lastState);
      return;
    }
    lastState = data;
    render(data);
    showMessage(data.connected ? "" : "waiting");
    showNote(data);
  };
}

function setUpLanguage(render) {
  const button = document.getElementById("language");
  const apply = () => {
    translatePage();
    // The button shows the language the page will switch to.
    button.lang = languageCode() === "el" ? "en" : "el";
    button.textContent = button.lang === "en" ? "English" : "Ελληνικά";
    if (lastState) render(lastState);
  };
  button.onclick = () => {
    setLanguage(button.lang);
    apply();
  };
  apply();
}

function setUpViews(sections) {
  const button = document.getElementById("view");
  let view = "gauges";
  try { if (localStorage.getItem("view") === "controls") view = "controls"; } catch { /* no storage */ }
  const show = () => {
    for (const [name, section] of Object.entries(sections)) section.hidden = name !== view;
    // Like the language button, this one names the view it switches to.
    write(button, view === "gauges" ? "controlsView" : "gaugesView");
  };
  button.onclick = () => {
    view = view === "gauges" ? "controls" : "gauges";
    try { localStorage.setItem("view", view); } catch { /* lasts until the page is closed */ }
    show();
  };
  show();
}

function setUpFullscreen() {
  const button = document.getElementById("fullscreen");
  if (!document.fullscreenEnabled) return;
  button.hidden = false;
  button.onclick = () => document.documentElement.requestFullscreen();
  document.onfullscreenchange = () => { button.hidden = Boolean(document.fullscreenElement); };
}

async function load(url) {
  for (;;) {
    try {
      const response = await fetch(url);
      if (response.ok) return await response.text();
    } catch { /* the server is not answering yet */ }
    await new Promise(resolve => setTimeout(resolve, RETRY));
  }
}

showMessage("connecting");
setUpFullscreen();

const sections = {};
for (const [name, url] of Object.entries(VIEWS)) {
  const section = document.createElement("section");
  section.innerHTML = await load(url);
  sections[name] = main.appendChild(section);
}
const renders = Object.values(sections).map(bindPanel);
const render = state => renders.forEach(each => each(state));
const showResult = bindControls(sections.controls, send);

setUpViews(sections);
setUpLanguage(render);
connect(render, showResult);
