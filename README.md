# custom-pom 🍅

A simple Pomodoro timer for studying, built in Python with [Streamlit](https://streamlit.io).

- **25 / 5 by default**, with a 15-minute long break every 4 pomodoros. All lengths are adjustable in **Setting**.
- **Fully automatic**: when a session ends, the next one starts on its own. It only stops if you press PAUSE.
  (Turn off "Auto start breaks" / "Auto start pomodoros" if you ever want it to wait.)
- **Your own music** under **Music**: paste a link, pick one of your own songs, or upload one.
  - **YouTube** video or playlist: plays during focus, and its video fills the page behind the timer
    (lofi-style visuals). Turn "YouTube video as page background" off to show it as a small corner player.
  - **Spotify** track, album or playlist: plays in a small Spotify player under the timer.
    You get full songs if you're logged in to Spotify in the same browser, otherwise 30-second previews.
  - Any direct **audio file** link (`.mp3`, `.ogg`, `.wav`, `.m4a`).
  - **My songs**: audio files you put in this repo's `static/music/` folder, or upload in the app.
- A **♪ Now playing** bar under the timer shows the song title with play/pause, a **scrub bar** to jump anywhere
  in the song, and ⏮ ⏭ for YouTube playlists.
- Songs **loop** when they end; a **YouTube playlist** link plays through the whole playlist and starts over.
- The **👁 button in the bottom-left corner** (or the **H** key) hides the timer and buttons so only the video
  shows, with a small countdown next to the button. Press it again to bring everything back.
- When a focus session ends, the **music pauses and a bell rings**. When the break ends, the music picks back up.
  (Turn off "Pause music during breaks" to keep music going through breaks.)
- **Setting** has the same sections as Pomofocus: Timer, Task (auto check, check to bottom), Sound
  (5 alarm sounds with volume and repeat, ticking / white noise / brown noise focus sounds), Theme (your own
  colors, 12/24-hour, dark mode while running, a small always-on-top window) and Notification (reminder
  N minutes before the end, desktop notifications).
- Simple task list; the first unfinished task is shown under the timer.
- Settings, music link and tasks are remembered in your browser.

## Run it locally

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Put it online (Streamlit Community Cloud, free)

1. Go to <https://share.streamlit.io> and sign in with GitHub.
   Because this repo is private, allow Streamlit to access private repos when it asks.
2. Click **Create app** → **Deploy a public app from GitHub**.
3. Repository: `kelcai/custom-pom`, branch: `main`, main file: `streamlit_app.py`.
   Pick an app URL such as `custom-pom` (→ `https://custom-pom.streamlit.app`).
4. Click **Deploy**. Every push to `main` redeploys automatically.

The app goes to sleep after a while with no visitors; opening it wakes it in a few seconds.

## Adding your own songs

- **Keep them for good:** on github.com open this repo's `static/music` folder → **Add file → Upload files**,
  drop in your `.mp3`/`.m4a` files and commit. They show up under **Music → My songs** after the app redeploys.
- **Just for now:** **Music → My songs → Upload a song**. Uploads are lost when the app restarts or sleeps.

## How it's built

| File | What it does |
| --- | --- |
| `streamlit_app.py` | The page: header, Music and Setting dialogs, and tasks |
| `pom/settings.py` | Default timer settings (25/5/15, auto-continue) and validation |
| `pom/music.py` | Works out whether a pasted link is YouTube, Spotify or an audio file |
| `pom/library.py` | Your own songs in `static/music/` and uploads |
| `pom/component.py` | Registers the in-browser timer as a Streamlit component |
| `pom/frontend/timer.js` / `timer.css` | The countdown, alarm and focus sounds, small window, and play/pause of the embedded player |

Streamlit runs Python on a server, so a second-by-second countdown that can pause a YouTube video and ring a
bell has to run in the browser. That one piece is a small JavaScript file; everything else is Python.

## Tests

```bash
pip install pytest
pytest
```
