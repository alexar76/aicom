const params = new URLSearchParams(location.search);
const requested = params.get("lang") || navigator.language;
const ru = requested.toLowerCase().startsWith("ru");
const lang = ru ? "ru" : "en";
const languageButton = document.querySelector("#lang");
if (ru) {
  document.documentElement.lang = "ru";
  document.title = "ARGUS · Личный ИИ-диспетчер";
  document.querySelectorAll("[data-ru]").forEach(el => { el.textContent = el.dataset.ru; });
  languageButton.textContent = "EN";
  languageButton.setAttribute("aria-label", "English");
  document.querySelector("#ecosystem").href += "ru/";
  document.querySelector("#portrait").alt = "Оптический модуль ARGUS в графитовом корпусе. Диафрагму окружает кольцо датчиков.";
}
languageButton.addEventListener("click", () => {
  const url = new URL(location.href);
  url.searchParams.set("lang", ru ? "en" : "ru");
  location.assign(url.href);
});
document.querySelector("[data-chat]").href = "https://magic-ai-factory.com/argus/chat/?lang=" + lang;
document.querySelector("#install").href = "https://magic-ai-factory.com/argus/?lang=" + lang + "#install";
const angles = [
  ["dispatch", "ARGUS optic with its mechanical iris and sensor ring", "Оптический модуль ARGUS с диафрагмой и кольцом датчиков"],
  ["tickets", "Close-up of the coated lens and overlapping iris blades", "Объектив с просветлением и лепестки диафрагмы крупным планом"],
  ["clockout", "Cooling fins and rear intake of the shield housing", "Радиатор и задняя решётка графитового корпуса"],
];
let frame = 0;
const portrait = document.querySelector("#portrait");
const film = document.querySelector("#on-shift");
const watch = document.querySelector("#watch");
const orbit = document.querySelector("#orbit");
const statusLine = document.querySelector("#viewer-status");
let viewer;
let viewRevision = 0;
function showStill() {
  viewRevision++;
  if (viewer) { viewer.pause(); viewer.hidden = true; }
  orbit.setAttribute("aria-pressed", "false");
  statusLine.textContent = "";
  film.pause();
  film.hidden = true;
  portrait.hidden = false;
  watch.setAttribute("aria-pressed", "false");
  watch.textContent = ru ? "Оживить диафрагму ▷" : "Run aperture ▷";
}
watch.addEventListener("click", async () => {
  if (!film.hidden) { showStill(); return; }
  showStill();
  film.hidden = false;
  portrait.hidden = true;
  try {
    await film.play();
    if (film.hidden) return;
    watch.setAttribute("aria-pressed", "true");
    watch.textContent = ru ? "Стоп □" : "Stop □";
  } catch { showStill(); }
});
document.querySelector("#rotate").addEventListener("click", () => {
  showStill();
  frame = (frame + 1) % angles.length;
  portrait.src = "/" + angles[frame][0] + ".webp";
  portrait.alt = angles[frame][ru ? 2 : 1];
  document.querySelector("#frame").textContent = String(frame + 1).padStart(2, "0");
});

orbit.addEventListener("click", async () => {
  const close = orbit.getAttribute("aria-pressed") === "true";
  showStill();
  if (close) return;
  const revision = viewRevision;
  orbit.setAttribute("aria-pressed", "true");
  statusLine.textContent = ru ? "Загрузка модели…" : "Loading model…";
  try {
    await import("/vendor/model-viewer-4.1.0.min.js");
    if (revision !== viewRevision) return;
    if (!viewer) {
      viewer = document.createElement("model-viewer");
      viewer.setAttribute("alt", ru ? "Трёхмерная модель оптического модуля ARGUS" : "ARGUS interactive optical module");
      viewer.setAttribute("camera-controls", "");
      viewer.setAttribute("touch-action", "pan-y");
      viewer.setAttribute("camera-orbit", "20deg 76deg 115%");
      viewer.setAttribute("shadow-intensity", ".65");
      viewer.setAttribute("environment-image", "neutral");
      viewer.setAttribute("poster", "/dispatch.webp");
      viewer.addEventListener("load", () => { statusLine.textContent = ""; });
      viewer.addEventListener("error", () => {
        if (viewer.hidden) return;
        showStill();
        statusLine.textContent = ru ? "3D недоступно. Можно посмотреть анимацию." : "3D is unavailable. Try the aperture film.";
      });
      film.after(viewer);
      viewer.src = "/argus.glb";
    }
    viewer.hidden = false;
    portrait.hidden = true;
    if (viewer.loaded) statusLine.textContent = "";
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) viewer.play();
  } catch {
    if (revision !== viewRevision) return;
    showStill();
    statusLine.textContent = ru ? "3D недоступно. Можно посмотреть анимацию." : "3D is unavailable. Try the aperture film.";
  }
});
