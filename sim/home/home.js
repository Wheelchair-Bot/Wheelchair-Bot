"use strict";

const $ = (selector) => document.querySelector(selector);
const menu = $("#menu");
const nav = $("#navigation");
function toggleMenu(open) {
  nav.classList.toggle("open", open);
  menu.setAttribute("aria-expanded", String(open));
}
menu.onclick = () => {
  const opening = !nav.classList.contains("open");
  toggleMenu(opening);
  if (opening) nav.querySelector("a").focus();
};
document.addEventListener("click", event => {
  if (!menu.contains(event.target)) toggleMenu(false);
});

const video = $("#replay-video");
const samples = $("#sample-audio");
const word = $("#word");
const bubble = $(".bubble");
const players = [video, samples, word];
const error = $("#message");
let selected;
let frame;
function silenceOthers(next) {
  for (const player of players) {
    if (player !== next) player.pause();
  }
}
async function play(player) {
  error.textContent = "";
  silenceOthers(player);
  try {
    await player.play();
  } catch (e) {
    if (e.name === "AbortError") return;
    error.textContent = "Playback unavailable. Try the download link or read the transcript.";
    setTimeout(() => { error.textContent = ""; }, 6000);
  }
}
for (const player of players) {
  player.addEventListener("play", () => silenceOthers(player));
}
document.addEventListener("keydown", event => {
  if (event.key === "Escape") {
    if (nav.classList.contains("open")) {
      toggleMenu(false);
      menu.focus();
    }
    silenceOthers();
  }
});
bubble.onclick = () => {
  word.currentTime = 0;
  play(word);
};
word.onplaying = () => bubble.classList.add("sounding");
word.onpause = () => bubble.classList.remove("sounding");

video.controls = false;
function playReplay() {
  video.controls = true;
  $(".start").hidden = true;
  $(".length").hidden = true;
  video.focus({ preventScroll: true });
  play(video);
}
$(".start").onclick = playReplay;
video.addEventListener("click", () => {
  if (!video.controls) playReplay();
});
video.addEventListener("play", () => {
  video.controls = true;
  $(".start").hidden = true;
  $(".length").hidden = true;
});
$("#watch").onclick = () => playReplay();

function renderProgress() {
  if (!selected || samples.paused) return;
  if (samples.duration) selected.style.setProperty("--at", samples.currentTime * 100 / samples.duration + "%");
  frame = requestAnimationFrame(renderProgress);
}
function updateButton() {
  if (!selected) return;
  cancelAnimationFrame(frame);
  const active = !samples.paused;
  selected.setAttribute("aria-pressed", String(active));
  selected.querySelector("use").setAttribute("href", active ? "#pause" : "#play");
  if (active) renderProgress();
  if (samples.ended) selected.style.removeProperty("--at");
}
samples.onplay = samples.onpause = samples.onended = updateButton;
for (const button of document.querySelectorAll("[data-preview]")) {
  const wave = button.querySelector(".wave");
  wave.append(wave.firstElementChild.cloneNode(true));
  button.addEventListener("click", () => {
    if (selected !== button) {
      samples.pause();
      updateButton();
      selected?.style.removeProperty("--at");
      selected = button;
      samples.src = "edge-bench/preview-" + button.dataset.preview + ".wav";
    }
    if (samples.paused) play(samples);
    else samples.pause();
  });
}
