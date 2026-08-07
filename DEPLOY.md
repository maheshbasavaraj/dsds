# Free deployment guide — DSDS

DSDS is a single Python web app (FastAPI + static UI). No database.
That makes free hosting easy.

---

## Recommended: Render (free)

Easiest for this project. HTTPS + public URL.

### 1) Put the code on GitHub

On your PC (Git Bash / PowerShell):

```bash
cd "F:/AI Projects/dsds"
git init
git add .
git commit -m "DSDS web app — progressive data structure studio"
```

Create an empty repo on GitHub (no README), then:

```bash
git branch -M main
git remote add origin https://github.com/YOUR_USER/dsds.git
git push -u origin main
```

### 2) Create a free Web Service on Render

1. Go to https://render.com and sign up (GitHub login is fine).
2. **New → Web Service**.
3. Connect the `dsds` GitHub repo.
4. Settings:

| Field | Value |
|--------|--------|
| Runtime | Python 3 |
| Build command | `pip install -r requirements.txt && pip install -e .` |
| Start command | `uvicorn dsds.web.app:app --host 0.0.0.0 --port $PORT` |
| Instance type | **Free** |

5. Click **Create Web Service**.
6. Wait for the first deploy (a few minutes).
7. Open the URL Render gives you, e.g. `https://dsds-xxxx.onrender.com`

Health check (optional): path `/api/health`

### 3) Free-plan quirks (important)

- The free service **sleeps after ~15 minutes** with no traffic.
- First visit after sleep can take **30–60 seconds** (cold start). That is normal.
- Fine for students / demos. Not ideal for a busy always-on class unless you upgrade.

---

## Alternative: Railway (free trial / credits)

1. https://railway.app → login with GitHub  
2. **New Project → Deploy from GitHub** → pick `dsds`  
3. Add start command if needed:

```text
uvicorn dsds.web.app:app --host 0.0.0.0 --port $PORT
```

4. Generate a public domain in Settings → Networking  

Railway’s free tier changes over time (credits). Check their current pricing.

---

## Alternative: Fly.io (free allowance)

Needs [flyctl](https://fly.io/docs/hands-on/install-flyctl/).

```bash
cd "F:/AI Projects/dsds"
fly launch
# accept app name, choose region close to students
fly deploy
```

Dockerfile is already in the repo.

---

## Alternative: PythonAnywhere (free)

Good if you prefer a pure Python host without Docker.

1. Sign up at https://www.pythonanywhere.com (Beginner free).  
2. Upload the project or clone from GitHub in a Bash console.  
3. Create a virtualenv, install requirements.  
4. Configure a **Manual config** web app pointing at the FastAPI app via a uvicorn/asgi setup  

PythonAnywhere free tier is a bit more manual for FastAPI than Render. Prefer Render unless you already use PA.

---

## What you do NOT need

- No database  
- No Redis  
- No Node build step  
- No paid plan for a class demo  

---

## After deploy — share with students

Send them:

```text
https://YOUR-APP.onrender.com
```

They start at **Unit 1 · Arrays** and walk the track.

---

## Local check before you push

```bash
cd "F:/AI Projects/dsds"
pip install -r requirements.txt
pip install -e .
uvicorn dsds.web.app:app --reload --port 8000
```

Open http://127.0.0.1:8000 — if this works, Render will work with the same start command.

---

## If deploy fails

| Symptom | Fix |
|---------|-----|
| Module not found `dsds` | Build must run `pip install -e .` |
| Wrong port / connection refused | Start command must use `$PORT` (Render sets it) |
| 404 on static CSS/JS | Confirm `dsds/web/static/` is in the repo |
| App sleeps | Free tier cold start — wait and refresh |

---

## Optional: custom domain later

On Render: Settings → Custom Domain → add `dsds.yourschool.edu` and follow DNS instructions. Still free on the web service; DNS is at your registrar.
