// custom-pom timer: the small part that has to run in the browser.
// Python (streamlit_app.py) owns settings, tasks and the music link.
// This file keeps the countdown ticking, plays/pauses the embedded music and rings the bell.

const STORAGE_KEY = "custom-pom:v1";
const MODES = {
  focus: { label: "Pomodoro", color: "#ba4949", message: "Time to focus!" },
  short: { label: "Short Break", color: "#38858a", message: "Time for a break!" },
  long: { label: "Long Break", color: "#397097", message: "Time for a long break!" },
};

// One runtime per page. Streamlit calls the default export on every rerun, so all
// state lives here and survives reruns.
const S = (window.__customPom ||= {
  mode: "focus",
  remaining: 25 * 60,
  fresh: true, // remaining is still the full length of the current mode
  running: false,
  endAt: 0,
  completed: 0,
  musicWanted: false,
  settings: null,
  data: null,
  ui: null,
  tick: null,
  audioCtx: null,
});

// ---------------------------------------------------------------- helpers

const fmt = (sec) => {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
};

function lengthOf(mode) {
  const st = S.settings;
  const min = mode === "focus" ? st.focus_min : mode === "short" ? st.short_min : st.long_min;
  return Math.max(1, Math.round(min)) * 60;
}

function loadScriptOnce(src) {
  if (document.querySelector(`script[src="${src}"]`)) return;
  const tag = document.createElement("script");
  tag.src = src;
  tag.async = true;
  document.head.appendChild(tag);
}

// ---------------------------------------------------------------- bell (Web Audio, no file needed)

function audioCtx() {
  if (!S.audioCtx) {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return null;
    S.audioCtx = new Ctx();
  }
  if (S.audioCtx.state === "suspended") S.audioCtx.resume();
  return S.audioCtx;
}

function strike(ctx, at, volume) {
  const base = 880;
  const partials = [
    [1, 1.0, 2.8],
    [2.0, 0.45, 1.8],
    [2.76, 0.35, 1.4],
    [5.4, 0.18, 0.9],
    [8.93, 0.08, 0.6],
  ];
  const out = ctx.createGain();
  out.gain.value = volume;
  out.connect(ctx.destination);
  for (const [ratio, amp, decay] of partials) {
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = "sine";
    osc.frequency.value = base * ratio;
    g.gain.setValueAtTime(0.0001, at);
    g.gain.exponentialRampToValueAtTime(amp, at + 0.008);
    g.gain.exponentialRampToValueAtTime(0.0001, at + decay);
    osc.connect(g).connect(out);
    osc.start(at);
    osc.stop(at + decay + 0.05);
  }
}

function ringBell() {
  const ctx = audioCtx();
  if (!ctx) return;
  const vol = (S.settings?.bell_volume ?? 70) / 100;
  if (vol <= 0) return;
  const now = ctx.currentTime + 0.05;
  strike(ctx, now, vol * 0.5);
  strike(ctx, now + 0.9, vol * 0.5);
  strike(ctx, now + 1.8, vol * 0.5);
}

// ---------------------------------------------------------------- music players

const music = {
  key: null,
  kind: null,
  yt: null,
  ytReady: false,
  sp: null,
  spStarted: false,
  audio: null,

  set(src) {
    const key = src ? JSON.stringify(src) : null;
    if (key === this.key) return;
    this.clear();
    S.previewing = false;
    this.key = key;
    if (!src) return;
    this.kind = src.kind;
    if (src.kind === "youtube") this.makeYouTube(src);
    else if (src.kind === "spotify") this.makeSpotify(src);
    else if (src.kind === "audio") this.makeAudio(src);
  },

  clear() {
    try { this.yt?.destroy(); } catch (e) {}
    try { this.sp?.destroy(); } catch (e) {}
    if (this.audio) { this.audio.pause(); this.audio.src = ""; }
    this.yt = this.sp = this.audio = null;
    this.ytReady = this.spStarted = false;
    this.kind = this.key = null;
    const frame = visual().querySelector(".cp-visual-frame");
    frame.innerHTML = "";
    visual().classList.add("cp-hidden");
    if (S.ui) {
      S.ui.spotify.innerHTML = "";
      S.ui.spotify.classList.add("cp-hidden");
    }
  },

  makeYouTube(src) {
    const v = visual();
    v.classList.remove("cp-hidden");
    const holder = document.createElement("div");
    v.querySelector(".cp-visual-frame").appendChild(holder);
    const key = this.key;
    const vars = { autoplay: 0, controls: 1, rel: 0, playsinline: 1, modestbranding: 1 };
    if (src.start) vars.start = src.start;
    if (src.playlist_id) {
      vars.listType = "playlist";
      vars.list = src.playlist_id;
    } else {
      vars.loop = 1;
      vars.playlist = src.video_id; // needed for single-video looping
    }
    const build = () => {
      if (this.key !== key) return;
      this.yt = new YT.Player(holder, {
        width: "100%",
        height: "100%",
        videoId: src.video_id || undefined,
        playerVars: vars,
        events: {
          onReady: () => {
            this.ytReady = true;
            this.volume();
            if (src.playlist_id) this.yt.setLoop(true);
            if (S.musicWanted || S.previewing) this.play();
          },
          onError: (e) => {
            const why = { 2: "the link looks wrong", 5: "it can't play in a web page", 100: "it was removed or is private", 101: "its owner doesn't allow it to play on other sites", 150: "its owner doesn't allow it to play on other sites", 153: "YouTube refused the embed" }[e.data] || `error ${e.data}`;
            showNote(`That YouTube video can't play here: ${why}. Try a different video.`);
          },
        },
      });
    };
    if (window.YT && window.YT.Player) build();
    else {
      (window.__cpYtQueue ||= []).push(build);
      if (!window.onYouTubeIframeAPIReady) {
        window.onYouTubeIframeAPIReady = () => window.__cpYtQueue.splice(0).forEach((f) => f());
      }
      loadScriptOnce("https://www.youtube.com/iframe_api");
    }
  },

  makeSpotify(src) {
    const wrap = S.ui.spotify;
    wrap.classList.remove("cp-hidden");
    wrap.innerHTML = "";
    const holder = document.createElement("div");
    wrap.appendChild(holder);
    const key = this.key;
    const build = (api) => {
      if (this.key !== key) return;
      api.createController(holder, { uri: src.spotify_uri, width: "100%", height: 152 }, (controller) => {
        if (this.key !== key) { controller.destroy(); return; }
        this.sp = controller;
        if (S.musicWanted || S.previewing) this.play();
      });
    };
    if (window.__cpSpotifyApi) build(window.__cpSpotifyApi);
    else {
      (window.__cpSpQueue ||= []).push(build);
      window.onSpotifyIframeApiReady = (api) => {
        window.__cpSpotifyApi = api;
        window.__cpSpQueue.splice(0).forEach((f) => f(api));
      };
      loadScriptOnce("https://open.spotify.com/embed/iframe-api/v1");
    }
  },

  makeAudio(src) {
    this.audio = new Audio(src.url);
    this.audio.loop = true;
    this.audio.preload = "auto";
    this.volume();
    this.audio.addEventListener("error", () => showNote("That audio link couldn't be played. Check that it's a direct, public file link."));
  },

  volume() {
    const v = S.settings?.music_volume ?? 60;
    if (this.yt && this.ytReady) this.yt.setVolume(v);
    if (this.audio) this.audio.volume = v / 100;
    // The Spotify embed has no volume API; use its own controls.
  },

  play() {
    if (this.yt && this.ytReady) this.yt.playVideo();
    if (this.sp) {
      if (this.spStarted) this.sp.resume();
      else { this.sp.play(); this.spStarted = true; }
    }
    if (this.audio) this.audio.play().catch(() => showNote("Press START again to allow music to play."));
  },

  pause() {
    if (this.yt && this.ytReady) this.yt.pauseVideo();
    if (this.sp && this.spStarted) this.sp.pause();
    if (this.audio) this.audio.pause();
  },
};

// Music should play while the timer runs a focus session (and during breaks if the
// "pause music during breaks" setting is off).
function syncMusic() {
  const want = S.running && (S.mode === "focus" || !S.settings.pause_music_on_break);
  const wasPreviewing = S.previewing;
  S.previewing = false;
  if (want === S.musicWanted) {
    if (wasPreviewing && !want) music.pause();
    return;
  }
  S.musicWanted = want;
  if (want) music.play();
  else music.pause();
}

// ---------------------------------------------------------------- the visual (YouTube) layer

function visual() {
  let v = document.getElementById("cp-visual");
  if (!v) {
    v = document.createElement("div");
    v.id = "cp-visual";
    v.className = "cp-visual cp-hidden";
    v.innerHTML = '<div class="cp-visual-frame"></div><div class="cp-visual-tint"></div>';
    document.body.appendChild(v);
  }
  return v;
}

function applyVisualMode() {
  const bg = !!S.settings.video_background;
  const v = visual();
  v.classList.toggle("cp-bg", bg);
  v.classList.toggle("cp-mini", !bg);
  const showingBg = bg && music.kind === "youtube";
  document.documentElement.classList.toggle("cp-has-bg", showingBg);
}

// ---------------------------------------------------------------- timer

function setMode(mode) {
  S.mode = mode;
  S.remaining = lengthOf(mode);
  S.fresh = true;
  S.running = false;
}

function start() {
  audioCtx(); // unlock audio on the user's click
  S.running = true;
  S.fresh = false;
  S.endAt = Date.now() + S.remaining * 1000;
  syncMusic("start");
  render();
}

function pause() {
  S.running = false;
  syncMusic("pause");
  render();
}

function finish({ skipped = false } = {}) {
  if (!skipped) ringBell();
  let next;
  let auto;
  if (S.mode === "focus") {
    S.completed += 1;
    next = S.completed % S.settings.long_interval === 0 ? "long" : "short";
    auto = S.settings.auto_breaks;
  } else {
    next = "focus";
    auto = S.settings.auto_focus;
  }
  setMode(next);
  if (auto) {
    S.running = true;
    S.fresh = false;
    S.endAt = Date.now() + S.remaining * 1000;
  }
  syncMusic(skipped ? "skip" : "finished");
  render();
}

function tick() {
  if (!S.running) return;
  const left = Math.max(0, Math.ceil((S.endAt - Date.now()) / 1000));
  if (left !== S.remaining) {
    S.remaining = left;
    render();
  }
  if (left <= 0) finish();
}

// ---------------------------------------------------------------- UI

const ROOT_HTML = `
<div class="cp-root">
  <section class="cp-card">
    <div class="cp-tabs">
      <button type="button" class="cp-tab" data-mode="focus">Pomodoro</button>
      <button type="button" class="cp-tab" data-mode="short">Short Break</button>
      <button type="button" class="cp-tab" data-mode="long">Long Break</button>
    </div>
    <div class="cp-time">25:00</div>
    <div class="cp-controls">
      <button type="button" class="cp-start">START</button>
      <button type="button" class="cp-skip cp-hidden" title="Skip to the next session" aria-label="Skip">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M6 18l8.5-6L6 6v12zm10-12v12h2V6h-2z"/></svg>
      </button>
    </div>
  </section>
  <div class="cp-status">
    <div class="cp-round">#1</div>
    <div class="cp-message">Time to focus!</div>
  </div>
  <div class="cp-np cp-hidden">
    <span class="cp-np-icon">♪</span>
    <span class="cp-np-label"></span>
    <button type="button" class="cp-np-btn">▶ Preview</button>
  </div>
  <div class="cp-note cp-hidden"></div>
  <div class="cp-spotify cp-hidden"></div>
</div>`;

let noteTimer = null;
function showNote(text) {
  if (!S.ui) return;
  S.ui.note.textContent = text;
  S.ui.note.classList.remove("cp-hidden");
  clearTimeout(noteTimer);
  noteTimer = setTimeout(() => S.ui.note.classList.add("cp-hidden"), 6000);
}

function buildUI(parent) {
  let root = parent.querySelector(".cp-root");
  if (!root) {
    const holder = document.createElement("div");
    holder.innerHTML = ROOT_HTML;
    root = holder.firstElementChild;
    parent.appendChild(root);
  }
  const ui = {
    root,
    tabs: [...root.querySelectorAll(".cp-tab")],
    time: root.querySelector(".cp-time"),
    start: root.querySelector(".cp-start"),
    skip: root.querySelector(".cp-skip"),
    round: root.querySelector(".cp-round"),
    message: root.querySelector(".cp-message"),
    note: root.querySelector(".cp-note"),
    np: root.querySelector(".cp-np"),
    npLabel: root.querySelector(".cp-np-label"),
    npBtn: root.querySelector(".cp-np-btn"),
    spotify: root.querySelector(".cp-spotify"),
  };
  ui.start.onclick = () => {
    ui.start.classList.add("cp-pressed");
    setTimeout(() => ui.start.classList.remove("cp-pressed"), 120);
    S.running ? pause() : start();
  };
  ui.skip.onclick = () => finish({ skipped: true });
  ui.npBtn.onclick = () => {
    // Try the music without starting the timer.
    audioCtx();
    if (S.previewing) {
      S.previewing = false;
      music.pause();
    } else {
      S.previewing = true;
      music.play();
    }
    render();
  };
  ui.tabs.forEach((tab) => {
    tab.onclick = () => {
      if (tab.dataset.mode === S.mode && !S.running) return;
      setMode(tab.dataset.mode);
      syncMusic("switch");
      render();
    };
  });
  // If Streamlit rebuilt the element, re-attach the existing Spotify player holder.
  if (S.ui && S.ui.spotify !== ui.spotify && S.ui.spotify.firstChild) {
    ui.spotify.replaceWith(S.ui.spotify);
    ui.spotify = S.ui.spotify;
  }
  S.ui = ui;
}

function render() {
  const ui = S.ui;
  if (!ui) return;
  const m = MODES[S.mode];
  ui.tabs.forEach((t) => t.classList.toggle("cp-active", t.dataset.mode === S.mode));
  ui.time.textContent = fmt(S.remaining);
  ui.start.textContent = S.running ? "PAUSE" : "START";
  ui.skip.classList.toggle("cp-hidden", !S.running);
  ui.round.textContent = `#${S.mode === "focus" ? S.completed + 1 : S.completed}`;
  const task = S.data?.current_task;
  ui.message.textContent = S.mode === "focus" && task ? task : m.message;
  const src = S.data?.music;
  ui.np.classList.toggle("cp-hidden", !src);
  if (src) {
    ui.npLabel.textContent = src.label;
    ui.npBtn.classList.toggle("cp-hidden", S.running);
    ui.npBtn.textContent = S.previewing ? "❚❚ Stop preview" : "▶ Preview";
  }
  document.documentElement.style.setProperty("--cp-bg", m.color);
  document.title = `${fmt(S.remaining)} - ${S.mode === "focus" ? "Time to focus!" : "Time for a break!"}`;
}

// ---------------------------------------------------------------- settings from Python

function applySettings(next) {
  const prev = S.settings;
  S.settings = next;
  // A session that hasn't started yet picks up new lengths right away.
  if (!prev || (S.fresh && !S.running && lengthOf(S.mode) !== S.remaining)) {
    S.remaining = lengthOf(S.mode);
  }
  if (prev && prev.music_volume !== next.music_volume) music.volume();
  if (prev && prev.pause_music_on_break !== next.pause_music_on_break) syncMusic("settings");
}

function persist(prefs) {
  try {
    const text = JSON.stringify(prefs);
    if (localStorage.getItem(STORAGE_KEY) !== text) localStorage.setItem(STORAGE_KEY, text);
  } catch (e) {}
}

function readSaved() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}") || {};
  } catch (e) {
    return {};
  }
}

// ---------------------------------------------------------------- entry point

export default function (component) {
  const { data, setStateValue, parentElement } = component;
  if (!data) return;

  S.data = data;

  if (!data.hydrated) {
    // Hand Python whatever this browser saved last time (settings, music link, tasks).
    setStateValue("saved", readSaved());
  } else {
    persist(data.prefs);
  }

  applySettings(data.settings);
  buildUI(parentElement);
  music.set(data.music);
  applyVisualMode();
  render();

  if (data.test_bell && data.test_bell !== S.lastBell) {
    S.lastBell = data.test_bell;
    ringBell();
  }

  S.music = music; // handy for debugging in the browser console
  if (!S.tick) S.tick = setInterval(tick, 250);
}
