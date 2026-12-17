# custom-pom 🍅

A simple Pomodoro timer for studying, built in Python with [Streamlit](https://streamlit.io).

- **25 / 5 by default**, with a 15-minute long break every 4 pomodoros. All lengths are adjustable in **Setting**.
- **Fully automatic**: when a session ends, the next one starts on its own. It only stops if you press PAUSE.
  (Turn off "Auto start breaks" / "Auto start pomodoros" if you ever want it to wait.)
- **Your own music**: paste a link under **Music**.
  - **YouTube** video or playlist: plays during focus, and its video fills the page behind the timer
    (lofi-style visuals). Turn "YouTube video as page background" off to show it as a small corner player.
  - **Spotify** track, album or playlist: plays in a small Spotify player under the timer.
    You get full songs if you're logged in to Spotify in the same browser, otherwise 30-second previews.
  - Any direct **audio file** link (`.mp3`, `.ogg`, `.wav`, `.m4a`).
- When a focus session ends, the **music pauses and a bell rings**. When the break ends, the music picks back up.
  (Turn off "Pause music during breaks" to keep music going through breaks.)
- **Optional Spotify app control**: connect your Spotify account and the timer also pauses/resumes whatever is
  playing in your Spotify app on your phone or computer. Needs Spotify Premium (see below).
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

## Optional: let the timer pause your Spotify app

The Spotify player that plays inside the page needs no setup. This section is only for controlling the
Spotify app you already have open (phone, desktop or web player). Spotify only allows this for **Premium** accounts.

1. Go to the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) and **Create app**.
   - App name/description: anything (e.g. `custom-pom`).
   - Redirect URI: your app's URL exactly, with the trailing slash, e.g. `https://custom-pom.streamlit.app/`
     (add `http://127.0.0.1:8501/` too if you want it to work locally).
   - API: tick **Web API**.
2. Open the app's **Settings** and copy the **Client ID** and **Client secret**.
3. In Streamlit Community Cloud open your app → **⋮ → Settings → Secrets** and paste:

   ```toml
   [spotify]
   client_id = "your-client-id"
   client_secret = "your-client-secret"
   redirect_uri = "https://custom-pom.streamlit.app/"
   ```

   For local runs, put the same thing in `.streamlit/secrets.toml` (it's git-ignored) with
   `redirect_uri = "http://127.0.0.1:8501/"`.
4. In custom-pom open **Setting → Connect Spotify** and sign in.
5. Start a song in your Spotify app once so it has an active device. From then on it pauses when a focus
   session ends and resumes when the next one starts.

Your Spotify sign-in is remembered in your browser so you don't have to reconnect each visit.

## How it's built

| File | What it does |
| --- | --- |
| `streamlit_app.py` | The page: header, Music and Setting dialogs, tasks, Spotify sign-in, and reacting to timer events |
| `pom/settings.py` | Default timer settings (25/5/15, auto-continue) and validation |
| `pom/music.py` | Works out whether a pasted link is YouTube, Spotify or an audio file |
| `pom/spotify.py` | Spotify sign-in and pause/resume of your Spotify app |
| `pom/component.py` | Registers the in-browser timer as a Streamlit component |
| `pom/frontend/timer.js` / `timer.css` | The countdown itself, the bell, and play/pause of the embedded player |

Streamlit runs Python on a server, so a second-by-second countdown that can pause a YouTube video and ring a
bell has to run in the browser. That one piece is a small JavaScript file; everything else is Python.

## Tests

```bash
pip install pytest
pytest
```
