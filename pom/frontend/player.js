// Controls inside the "current song" box (top right): a scrub bar and
// shuffle / previous / play-pause / next / repeat-this-song. The music itself lives in
// the timer component (window.__customPom.music); this only drives it.
// Python sends { has_music, kind, playlist, context, uris }.

const HTML = `
<div class="cpp">
  <div class="cpp-seek">
    <span class="cpp-pos">0:00</span>
    <input type="range" class="cpp-range" min="0" max="0" step="1" value="0" aria-label="Song position" />
    <span class="cpp-dur">0:00</span>
  </div>
  <div class="cpp-btns">
    <button type="button" class="cpp-btn cpp-shuffle" title="Shuffle" aria-label="Shuffle">🔀</button>
    <button type="button" class="cpp-btn cpp-prev" title="Previous song" aria-label="Previous song">⏮</button>
    <button type="button" class="cpp-btn cpp-play cpp-big" title="Play / pause" aria-label="Play or pause">▶</button>
    <button type="button" class="cpp-btn cpp-next" title="Next song" aria-label="Next song">⏭</button>
    <button type="button" class="cpp-btn cpp-repeat" title="Repeat this song" aria-label="Repeat this song">🔁</button>
  </div>
  <div class="cpp-note"></div>
</div>`;

function clock(sec) {
  sec = Math.max(0, Math.floor(sec || 0));
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = String(sec % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

const P = (window.__cpPlayer ||= { root: null, data: {}, scrubbing: false, noteTimer: null });

function m() {
  return window.__customPom?.music || null;
}

function note(text) {
  const el = P.root?.querySelector(".cpp-note");
  if (!el) return;
  el.textContent = text;
  el.classList.add("cpp-show");
  clearTimeout(P.noteTimer);
  P.noteTimer = setTimeout(() => el.classList.remove("cpp-show"), 6000);
}

function update() {
  const r = P.root;
  if (!r || !r.isConnected) return;
  const mu = m();
  const d = P.data || {};
  r.classList.toggle("cpp-off", !d.has_music);
  if (!mu) return;
  const dur = mu.duration();
  const range = r.querySelector(".cpp-range");
  range.max = String(Math.floor(dur));
  r.querySelector(".cpp-dur").textContent = clock(dur);
  r.querySelector(".cpp-seek").classList.toggle("cpp-disabled", !(dur > 0));
  if (!P.scrubbing) {
    const pos = mu.position();
    range.value = String(Math.floor(pos));
    r.querySelector(".cpp-pos").textContent = clock(pos);
  }
  range.style.setProperty("--cpp-fill", dur > 0 ? `${(100 * +range.value) / dur}%` : "0%");
  r.querySelector(".cpp-play").textContent = mu.isPlaying() ? "❚❚" : "▶";
  const playlist = !!d.playlist || mu.isPlaylist();
  r.querySelector(".cpp-shuffle").classList.toggle("cpp-on", !!mu.shuffle);
  r.querySelector(".cpp-shuffle").classList.toggle("cpp-dim", !playlist);
  r.querySelector(".cpp-repeat").classList.toggle("cpp-on", !!mu.repeatOne);
  r.querySelector(".cpp-prev").classList.toggle("cpp-dim", !playlist && !(dur > 0));
  r.querySelector(".cpp-next").classList.toggle("cpp-dim", !mu.isPlaylist());
}

function wire(r) {
  const range = r.querySelector(".cpp-range");
  range.oninput = () => {
    P.scrubbing = true;
    r.querySelector(".cpp-pos").textContent = clock(+range.value);
    range.style.setProperty("--cpp-fill", `${(100 * +range.value) / (+range.max || 1)}%`);
  };
  range.onchange = () => {
    m()?.seek(+range.value);
    P.scrubbing = false;
  };
  r.querySelector(".cpp-play").onclick = () => {
    m()?.togglePlay();
    setTimeout(update, 300);
  };
  r.querySelector(".cpp-prev").onclick = () => {
    const mu = m();
    if (!mu) return;
    if (mu.isPlaylist()) mu.prev();
    else mu.seek(0);
  };
  r.querySelector(".cpp-next").onclick = () => {
    const mu = m();
    if (mu?.isPlaylist()) mu.next();
    else note("Next works for playlists.");
  };
  r.querySelector(".cpp-shuffle").onclick = () => {
    const mu = m();
    if (!mu) return;
    const on = !mu.shuffle;
    if (!mu.setShuffle(on)) {
      note("Spotify only shares the song list of your own playlists, so shuffle works on those. For others, use 🔀 inside the Spotify player.");
      return;
    }
    note(on ? "Shuffle on" : "Shuffle off");
    update();
  };
  r.querySelector(".cpp-repeat").onclick = () => {
    const mu = m();
    if (!mu) return;
    mu.setRepeatOne(!mu.repeatOne);
    note(mu.repeatOne ? "Repeating this song" : "Repeat off: plays through, then starts the list again");
    update();
  };
}

export default function ({ parentElement, data }) {
  let r = parentElement.querySelector(".cpp");
  if (!r) {
    // Append (don't replace innerHTML: Streamlit puts this component's <style> in here too).
    const holder = document.createElement("div");
    holder.innerHTML = HTML;
    r = holder.firstElementChild;
    parentElement.appendChild(r);
    wire(r);
  }
  P.root = r;
  P.data = data || {};
  // Tell the music engine which songs this Spotify playlist has (for shuffle).
  const tell = () => {
    const mu = m();
    if (!mu) return setTimeout(tell, 300);
    mu.setTracks(P.data.context || null, P.data.uris || null);
    update();
  };
  tell();
  if (!P.interval) P.interval = setInterval(update, 500);
}
