# custom-pom 🍅

A simple Pomodoro timer for studying, built in Python with [Streamlit](https://streamlit.io).

- **25 / 5 by default**, with a 15-minute long break every 4 pomodoros. All lengths are adjustable in **Setting**.
- **Fully automatic**: when a session ends, the next one starts on its own. It only stops if you press PAUSE.
  (Turn off "Auto start breaks" / "Auto start pomodoros" if you ever want it to wait.)
- **Layout**: your Spotify playlists on the left (click one to play it), the timer in the middle, and on the right
  a box to paste any Spotify / YouTube / .mp3 link with your task list under it.
- **Your own songs** under **🎵 Songs**: pick one from the repo's `static/music` folder or upload one.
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
- When a focus session ends, the **music pauses and the alarm plays** (the Minecraft level-up sound; more can be added: put the file in `static/alarms/`, then add it to `FILE_ALARMS` in `timer.js` and `ALARM_LABELS` in `pom/settings.py`). When the break ends, the music picks back up.
  (Turn off "Pause music during breaks" to keep music going through breaks.)
- **Setting** has the same sections as Pomofocus: Timer, Task (auto check, check to bottom), Sound
  (alarm sound with volume and repeat, ticking / white noise / brown noise focus sounds), Theme (your own
  colors, 12/24-hour, dark mode while running, a small always-on-top window) and Notification (reminder
  N minutes before the end, desktop notifications).
- **Album cover background**: while Spotify plays, the background becomes the album cover. For the in-page
  player this needs no sign-in; if you connect Spotify it also follows what's playing on your phone or computer.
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

## Study stats

Each finished focus session is logged with its length, start time and the task you were on (the
top task in your list). When the break starts, a pop-up asks you to rate the session 1–5 stars.
**⚙️ Setting → 📊 Stats** shows sessions, focus time, average length and rating, time of day,
minutes per day, and a per-task table.
To remove sessions you started by accident, tick them under **Recent sessions** and press
**🗑 Delete**; they drop out of every stat. With the GitHub token below, it's kept in
`data/sessions.json`; otherwise in your browser.

## Saved YouTube links

Every YouTube link you play from the link box is saved and listed under **🎵 Music** (newest first,
searchable, with Play and 🗑 delete). With a GitHub token in Secrets the list lives in
`data/youtube_history.json` in this repo, so it survives app restarts and other browsers:

```toml
[github]
token = "github_pat_..."   # fine-grained, only this repo, Contents: Read and write
```

Without a token the list is kept in your browser only.

## Adding your own songs

- **Keep them for good:** on github.com open this repo's `static/music` folder → **Add file → Upload files**,
  drop in your `.mp3`/`.m4a` files and commit. They show up under **Music → My songs** after the app redeploys.
- **Just for now:** **Music → My songs → Upload a song**. Uploads are lost when the app restarts or sleeps.

## Spotify playlists and album covers (optional)

1. In the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard), open your app → **Settings**.
2. Under **Redirect URIs** add your app's address exactly, with the trailing slash, e.g.
   `https://custom-pom.streamlit.app/` (use the address in your browser's bar when the app is open), and **Save**.
3. Copy the **Client ID** and the **Client secret** (View client secret).
4. On [share.streamlit.io](https://share.streamlit.io) open your app's **⋮ → Settings → Secrets**, paste this with
   your values, and **Save**:

   ```toml
   [spotify]
   client_id = "paste-client-id"
   client_secret = "paste-client-secret"
   redirect_uri = "https://custom-pom.streamlit.app/"
   ```

5. In custom-pom open **Setting → Spotify → Connect Spotify**, agree, and keep using the tab that opens.

The app only asks for read-only permissions: what's playing (`user-read-currently-playing`) and your playlist list (`playlist-read-private`, `playlist-read-collaborative`), checks every 5 seconds,
and remembers the sign-in in your browser. Never put the client secret in the code or commit it; it only
belongs in Streamlit's Secrets box (or a local `.streamlit/secrets.toml`, which is git-ignored).

## How it's built

| File | What it does |
| --- | --- |
| `streamlit_app.py` | The page: header, Music and Setting dialogs, and tasks |
| `pom/settings.py` | Default timer settings (25/5/15, auto-continue) and validation |
| `pom/music.py` | Works out whether a pasted link is YouTube, Spotify or an audio file |
| `pom/library.py` | Your own songs in `static/music/` and uploads |
| `pom/spotify.py` | Read-only Spotify sign-in and "what's playing now" for the album cover |
| `pom/component.py` | Registers the in-browser timer as a Streamlit component |
| `pom/frontend/art.js` / `art.css` | The album-cover background layer |
| `pom/frontend/timer.js` / `timer.css` | The countdown, alarm and focus sounds, small window, and play/pause of the embedded player |

Streamlit runs Python on a server, so a second-by-second countdown that can pause a YouTube video and ring a
bell has to run in the browser. That one piece is a small JavaScript file; everything else is Python.

## Tests

```bash
pip install pytest
pytest
```
