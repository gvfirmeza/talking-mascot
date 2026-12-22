// Everything on screen is a function of the time in seconds, so any frame can be
// rendered on its own. HyperFrames seeks the timeline; the timeline calls draw(t).
const hooks = [];

// For custom visuals: call onFrame((t, el) => { ... }) from a script tag inside the HTML.
// t counts from the moment the visual appears; build.py fills in which visual it is.
function onFrameOf(id, fn) {
  const el = document.getElementById(id);
  hooks.push({ el, fn, start: Number(el.dataset.start), length: Number(el.dataset.duration) });
}

// How loud the voice is at a moment of the video, 0 to 1.
let voiceLevel = () => 0;

// A damped spring going from 0 to 1, overshooting when bounce < 1.
function spring(t, speed, bounce) {
  if (t <= 0) return 0;
  const w = speed * Math.sqrt(1 - bounce * bounce);
  return 1 - Math.exp(-bounce * speed * t) * (Math.cos(w * t) + ((bounce * speed) / w) * Math.sin(w * t));
}
const easeOut = (x) => 1 - Math.pow(1 - Math.min(1, Math.max(0, x)), 3);

const ENTER = {
  pop: (p) => ({ o: p, tf: `scale(${0.7 + 0.3 * p})` }),
  up: (p) => ({ o: p, tf: `translateY(${(1 - p) * 70}px)` }),
  left: (p) => ({ o: p, tf: `translateX(${(1 - p) * -90}px)` }),
  right: (p) => ({ o: p, tf: `translateX(${(1 - p) * 90}px)` }),
  fade: (p) => ({ o: p, tf: "" }),
};

function startStage(data) {
  const $ = (sel) => Array.from(document.querySelectorAll(sel));
  const { fps, duration, loudness, beats, pose } = data;
  const poses = {}; // pose -> its images, from a shut mouth to an open one; most have a single image
  for (const el of $("#mascot img")) (poses[el.dataset.pose] ||= []).push(el);
  const mascot = document.getElementById("mascot");
  const pages = $(".page").map((el) => ({
    el,
    start: Number(el.dataset.from),
    end: Number(el.dataset.to),
    text: el.querySelector("p"),
    words: Array.from(el.querySelectorAll(".word")).map((w) => ({ el: w, start: Number(w.dataset.s), end: Number(w.dataset.e) })),
  }));
  const cues = $("[data-at]").map((el) => ({ el, at: Number(el.dataset.at), enter: ENTER[el.dataset.in] || ENTER.up }));
  const inners = $(".visual > .inner").map((el) => ({ el, start: Number(el.parentElement.dataset.start), zoom: Number(el.dataset.zoom || 0), length: Number(el.parentElement.dataset.duration) }));

  const loud = (i) => loudness[Math.min(loudness.length - 1, Math.max(0, i))] || 0;
  voiceLevel = (t) => loud(Math.round(t * fps));

  function drawMascot(t) {
    let i = 0;
    while (i + 1 < beats.length && beats[i + 1].start <= t + 1e-6) i++;
    const beat = beats[i];
    const changed = i === 0 || beats[i - 1].pose !== beat.pose;
    const since = t - beat.start;
    const pop = changed && i > 0 ? spring(since, 21, 0.42) : 1;
    const scale = 0.84 + 0.16 * pop;
    const turn = (i % 2 ? 6 : -6) * (1 - pop);

    // talking poses follow the voice; reaction poses hold still and only breathe
    const f = Math.round(t * fps);
    const vol = pose[beat.pose].talk ? (loud(f - 1) + 2 * loud(f) + loud(f + 1)) / 4 : 0;
    const breath = Math.sin(t * Math.PI * 0.9) * 0.012;
    const sx = scale * (1 - vol * 0.018 - breath * 0.4);
    const sy = scale * (1 + vol * 0.045 + breath);
    mascot.style.transform = `translateY(${-vol * 16}px) rotate(${turn}deg) scale(${sx}, ${sy})`;

    // the mouth opens a frame ahead of the sound, which is how speech looks in sync
    const open = Math.min(1, 1.05 * (loud(f) + 2 * loud(f + 1) + loud(f + 2)) / 4) ** 0.8;
    for (const id in poses) {
      const level = Math.round(open * (poses[id].length - 1));
      poses[id].forEach((el, i) => { el.style.opacity = id === beat.pose && i === level ? 1 : 0; });
    }
  }

  // shrink a sentence until it fits the card; measured once the font is there
  function fit(page) {
    if (page.fitted) return;
    const room = page.el.clientHeight - 36;
    let size = 60;
    do page.text.style.fontSize = `${(size -= 2)}px`;
    while (size > 30 && (page.text.offsetHeight > room || page.text.scrollWidth > page.text.clientWidth));
    page.fitted = document.fonts.status === "loaded";
  }

  function drawCaptions(t) {
    for (const page of pages) {
      const on = t >= page.start - 1e-6 && t < page.end - 1e-6;
      page.el.style.opacity = on ? 1 : 0;
      if (!on) continue;
      fit(page);
      for (const w of page.words) {
        const active = t >= w.start && t < w.end;
        w.el.style.opacity = t >= w.start ? 1 : 0.42;
        w.el.style.color = active ? "var(--accent-ink)" : "";
        w.el.style.transform = active ? `translateY(${-5 * spring(t - w.start, 40, 0.5)}px)` : "";
      }
    }
  }

  function draw(t) {
    drawMascot(t);
    drawCaptions(t);
    for (const c of cues) {
      const p = c.enter === ENTER.pop ? spring(t - c.at, 20, 0.55) : easeOut((t - c.at) / 0.35);
      const { o, tf } = c.enter(p);
      c.el.style.opacity = t < c.at ? 0 : Math.min(1, o * 1.6);
      c.el.style.transform = tf;
    }
    for (const v of inners) {
      const local = t - v.start;
      const settle = v.start > 0 ? 0.035 * (1 - easeOut(local / 0.3)) : 0;
      v.el.style.transform = `scale(${1 + settle + v.zoom * Math.min(1, Math.max(0, local / v.length))})`;
    }
    for (const h of hooks) {
      const local = t - h.start;
      if (local >= -0.05 && local <= h.length + 0.05) h.fn(Math.max(0, local), h.el);
    }
  }

  // GSAP writes to `t` on every seek, even when callbacks are muted
  const clock = { now: 0, get t() { return this.now; }, set t(v) { draw((this.now = v)); } };
  const tl = gsap.timeline({ paused: true });
  tl.to(clock, { t: duration, duration, ease: "none" }, 0);
  window.__timelines = window.__timelines || {};
  window.__timelines["main"] = tl;
  draw(0);
}
