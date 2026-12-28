# Prompt: Flock Check
---

## Goal
Rebuild a prototype web app that screens photos of caged layer hens (5 to 8 birds per cage) for visibly sick birds, for daily use by farm workers on phones in India. It flags birds for a person or vet to check. It never names a disease.

## What exists so far
- Approach: a pretrained Gemini vision model, with no model training.
- Prototype: FastAPI `app.py`, a single `index.html`, SQLite. It has camera capture, upload, bird boxes, feedback, a dashboard and CSV export. It has never been run.
- Weaknesses to fix: everything in two files, no tests, no timeouts or retries, no rate limit, `alert()` for errors, base64 thumbnails returned for up to 500 rows at once, dashboard totals computed in the browser.

## Signs to detect
Drooping wing, hunched posture, closed or swollen eyes, swollen face, discolored comb or wattle, twisted neck, ruffled feathers.

- Urgent: twisted neck, swollen face, bluish comb.
- "Can't tell": birds hidden by wires or other birds, or blurred. Never report these as healthy.
- One photo cannot show how long a posture lasts. Ask for a second photo a few minutes later for wing, posture and feather flags.
- Wing stretching, motion and cage feather wear are not illness.

## Stack
- Python 3.12, managed with **uv** only (`uv init`, `uv add`, `uv.lock`, `uv run`).
- FastAPI, `google-genai` (async), Pydantic Settings, Pillow.
- Plain HTML, CSS and JavaScript modules, with no frontend build step.
- SQLite locally; Turso (SQLite-compatible) when deployed. Check the current official Python client before choosing it.
- Check the current Gemini docs for the best Flash model. Keep the model ID in `GEMINI_MODEL`.

## Structure
```
app/
  main.py          # app setup
  config.py        # settings from env
  limits.py        # rate limit and daily scan cap
  routes/          # scans.py, dashboard.py
  services/        # gemini.py, images.py
  db/              # repository.py, schema.sql
  schemas.py
static/            # index.html, css/, js/
prompts/screen.txt
scripts/evaluate.py
tests/
Dockerfile  render.yaml  pyproject.toml  .env.example  README.md
```

## Efficiency
- Resize and compress on the phone (long side 2048 px) before upload. Test whether smaller still keeps eyes and combs readable.
- Keep image work off the event loop. Set a timeout and one retry with backoff on Gemini calls.
- Use structured JSON output and validate it, including box coordinates.
- Aggregate dashboard figures in SQL. Paginate history and serve thumbnails separately.
- Log latency and token use for every scan.

## UI and UX
- Premium, calm, mobile-first; large touch targets; readable in bright sheds.
- Three steps: enter cage number, take or upload photo, see result. Remember the last cage.
- Status shown with color, icon and words. Zoom into flagged birds.
- Clear loading, error, retake and offline states, with retry that keeps the photo.
- Dashboard: date filter, status totals, sign trends, cages needing attention, recent scans, CSV export.
- Offer English and Tamil.

## Security
- No login or access code: this is a proof of concept, so opening the link goes straight to the camera.
- API keys stay on the server. Invisible per-IP rate limit and a daily scan cap (`DAILY_SCAN_LIMIT`, default 200), upload size and type checks, escaped model text, CSV formula protection.

## Quality
- Tests with Gemini mocked. Run tests and start the app before saying it is done.
- `scripts/evaluate.py` runs a folder of vet-labeled images and reports recall and precision per sign and the "can't tell" rate. Targets: recall 90% or more, precision 60% or more, "can't tell" under 20%.

## Configuration
- Load all settings from a `.env` file locally with Pydantic Settings.
- Create `.env` and `.env.example` with `GEMINI_API_KEY`, `GEMINI_MODEL`, `DAILY_SCAN_LIMIT`, `TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN`. Leave the Turso values empty locally to use SQLite.
- Add `.env` to `.gitignore` and `.dockerignore`. On Render, enter the same values as environment variables.

## Free deployment
- Render free web service running the Dockerfile, plus a Turso free database.
- Env vars: `GEMINI_API_KEY`, `GEMINI_MODEL`, `DAILY_SCAN_LIMIT`, `TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN`.
- Write the README as exact click-by-click steps: GitHub, Turso, Render, share the link.
- Do not store anything important on Render's local disk.
