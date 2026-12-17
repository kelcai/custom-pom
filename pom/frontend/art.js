// Album-cover background: a full-page layer on <body> showing the cover of the
// song playing on your Spotify. Python (a fragment that checks Spotify every few
// seconds) sends { image_url, enabled }.

function layer() {
  let el = document.getElementById("cp-art");
  if (!el) {
    el = document.createElement("div");
    el.id = "cp-art";
    el.className = "cp-art";
    el.innerHTML = '<div class="cp-art-blur"></div><div class="cp-art-cover"></div><div class="cp-art-tint"></div>';
    // Sit above the YouTube layer (if any) but behind the page.
    document.body.appendChild(el);
  }
  return el;
}

function preload(url) {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve(true);
    img.onerror = () => resolve(false);
    img.src = url;
  });
}

export default function (component) {
  show(component.data);
}

async function show(data) {
  const el = layer();
  const url = data && data.enabled ? data.image_url : null;
  const root = document.documentElement;
  if (!url) {
    root.classList.remove("cp-has-art");
    el.dataset.url = "";
    return;
  }
  if (el.dataset.url === url) {
    root.classList.add("cp-has-art");
    return;
  }
  el.dataset.url = url;
  if (!(await preload(url)) || el.dataset.url !== url) return;
  const css = `url("${url.replace(/"/g, "%22")}")`;
  el.querySelector(".cp-art-blur").style.backgroundImage = css;
  el.querySelector(".cp-art-cover").style.backgroundImage = css;
  root.classList.add("cp-has-art");
}
