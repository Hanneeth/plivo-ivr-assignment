# Plivo IVR System — InspireWorks Demo

A demo Interactive Voice Response (IVR) system built with **FastAPI** and the **Plivo Voice API**, developed as a technical assignment for the Forward Deployed Engineer (FDE) role.

The system places an outbound call, authenticates the caller via a 4-digit OTP, and routes them through a two-level IVR menu — language selection, followed by either an audio playback or a live transfer to an associate.

---

## Overview

| Step | What happens |
|---|---|
| 1 | An outbound call is triggered from the Plivo number to a target phone number |
| 2 | On answer, the caller is prompted to enter a 4-digit OTP (the caller's birthdate in DDMM format, hardcoded) |
| 3 | Wrong OTP entries are re-prompted indefinitely; only a correct OTP proceeds |
| 4 | **Level 1 — Language selection:** Press 1 for English, Press 2 for Spanish |
| 5 | **Level 2 — Action selection:** Press 1 to hear an audio message, Press 2 to connect to a live associate |
| 6 | Invalid input at any stage re-presents the current menu instead of failing silently |

---

## Architecture

The system is built as a set of **stateless webhook routes**. Plivo's servers call these routes over HTTP each time something happens on the live call (answered, digit pressed, timeout) — the routes respond with **Plivo XML** instructing Plivo what to do next.

```
Trigger → Plivo dials the number
              ↓
        POST /answer            → prompts for OTP
              ↓
        POST /verify-otp        → checks OTP, retries on mismatch via <Redirect>
              ↓
        POST /language-menu     → English / Spanish selection
              ↓
        POST /action-menu       → <Play> audio OR <Dial> to associate
```

No database is used. State that needs to persist across steps (e.g. the caller's language choice) is passed forward through the `action` URL's query string rather than server-side storage.

### Routes

| Route | Method | Purpose |
|---|---|---|
| `/trigger-call` | POST | Initiates the outbound call via the Plivo REST API |
| `/answer` | POST | Prompts the caller for their 4-digit OTP |
| `/verify-otp` | POST | Validates the OTP; retries on failure, proceeds to the language menu on success |
| `/language-menu` | POST | Presents the English / Spanish choice |
| `/action-menu` | POST | Presents the play-audio / connect-to-associate choice |
| `/` | GET | Serves the frontend UI |

---

## Frontend

A minimal web UI is included for triggering calls without needing the API docs — enter a phone number and click **Call Me**.

**Screenshot:**

![Frontend Screenshot](./screenshots/frontend.png)

> 📌 **To add this screenshot:** take a screenshot of the running frontend (visit `http://127.0.0.1:8000/` after starting the server), save it as `frontend.png`, and place it inside a `screenshots/` folder at the root of this repo. The image link above will then render automatically on GitHub.

---

## How to Run

Full setup and run instructions — including environment variables, ngrok setup, and testing steps — are in **[HOW_TO_RUN.md](./HOW_TO_RUN.md)**.

**Quick start**, once set up:
```bash
uvicorn main:app --reload
```
Then visit **`http://127.0.0.1:8000/docs`** for the interactive Swagger UI to trigger calls and inspect every endpoint directly — or `http://127.0.0.1:8000/` for the simple frontend form.

---

## Tech Stack

- **FastAPI** — webhook server
- **Plivo Python SDK** — outbound call API + XML generation (`plivo.xml`)
- **ngrok** — public tunnel for local webhook testing
- **Vanilla HTML/CSS/JS** — frontend, no framework or build step

---

## Requirements Checklist

- [x] Outbound call triggered via Plivo API
- [x] OTP authentication with DTMF input, retry-on-failure
- [x] Level 1 IVR — language selection
- [x] Level 2 IVR — audio playback / live transfer
- [x] Invalid input handled gracefully at every stage (re-presents the current menu)
- [x] Simple frontend to trigger calls
- [x] No database — state passed via URL query parameters

---

## Notes

- OTP is hardcoded as the developer's birthdate in DDMM format — no database or dynamic generation, per assignment spec.
- The associate/live-transfer number is a placeholder as provided in the assignment.
- See `.env.example` for all required environment variables (values are placeholders — real credentials are not committed to this repo).
