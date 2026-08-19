# How to Run — Plivo IVR System

Step-by-step setup and testing instructions.

---

## Prerequisites

- Python 3.9+
- A Plivo account with Auth ID, Auth Token, and a voice-enabled phone number
- [ngrok](https://ngrok.com/download) (free account) — needed to expose your local server to Plivo's webhooks
- A phone you can answer, to receive the demo call

---

## 1. Clone the repo

```bash
git clone https://github.com/<your-username>/plivo-ivr-assignment.git
cd plivo-ivr-assignment
```

## 2. Create and activate a virtual environment

**Windows (PowerShell):**
```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

**Mac/Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

You should see `(venv)` prefixed in your terminal once active.

## 3. Install dependencies

```bash
pip install -r requirements.txt
```

## 4. Configure environment variables

Copy the example file and fill in your real values:

```bash
cp .env.example .env
```

Open `.env` and set:

| Variable | Description |
|---|---|
| `PLIVO_AUTH_ID` | Your Plivo Auth ID (from the Plivo console) |
| `PLIVO_AUTH_TOKEN` | Your Plivo Auth Token |
| `PLIVO_FROM_NUMBER` | The Plivo number placing the call, e.g. `+918035454161` |
| `TO_NUMBER` | Default number to call (can also be provided per-request) |
| `NGROK_BASE_URL` | Your ngrok public URL — set this **after** starting ngrok (step 6) |
| `OTP_CODE` | Your birthdate in DDMM format, e.g. `2706` |
| `ASSOCIATE_NUMBER` | The live-transfer placeholder number |
| `AUDIO_URL` | A public, direct `.mp3` URL to play at the audio-message menu option |

> ⚠️ Never commit `.env` — it's already excluded via `.gitignore`. Only `.env.example` (with placeholder values) is tracked in the repo.

## 5. Start the FastAPI server

```bash
uvicorn main:app --reload
```

The server runs on `http://127.0.0.1:8000` by default. Confirm it boots without errors before continuing.

## 6. Start ngrok, in a separate terminal

```bash
ngrok http 8000
```

Copy the forwarding HTTPS URL it prints, e.g.:
```
Forwarding    https://xxxx-xx-xx.ngrok-free.app -> http://localhost:8000
```

**Leave this terminal running** for the entire testing session — closing it breaks the tunnel.

## 7. Update `.env` with the real tunnel URL

```
NGROK_BASE_URL=https://xxxx-xx-xx.ngrok-free.app
```
(no trailing slash)

**Restart the FastAPI server** after saving — environment variables are only loaded at startup:
```bash
# Ctrl+C to stop, then:
uvicorn main:app --reload
```

## 8. Verify the tunnel is reachable

```bash
curl -I https://xxxx-xx-xx.ngrok-free.app/docs
```
Should return a `200 OK` — confirms Plivo will be able to reach your local server.

---

## Testing

### Option A — Frontend UI
Visit `http://127.0.0.1:8000/` in a browser, enter a phone number, click **Call Me**.

### Option B — Swagger / interactive API docs
Visit `http://127.0.0.1:8000/docs`, expand `POST /trigger-call`, click **Try it out**, enter a number, click **Execute**.

### What to expect on the call
1. Your phone rings — answer it
2. You'll hear a prompt for a 4-digit OTP
3. Enter an incorrect code first — you'll hear an error and be re-prompted
4. Enter the correct OTP (your birthdate, DDMM, as set in `OTP_CODE`)
5. Choose a language: press `1` for English or `2` for Spanish
6. Choose an action: press `1` to hear an audio message, or `2` to be connected to the associate number
7. Try an invalid digit at any menu — it will re-present the same menu rather than failing

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `AuthenticationError` / `401` from Plivo | Auth ID/Token incorrect or inactive — verify with `curl -u <id>:<token> https://api.plivo.com/v1/Account/<id>/` |
| Call doesn't ring | Check `PLIVO_FROM_NUMBER` and target number are valid E.164 format (`+<country code><number>`, no spaces/dashes) |
| Call rings but hangs up immediately | `NGROK_BASE_URL` is stale/unreachable — confirm ngrok is still running and `.env` + server were restarted after any URL change |
| "Digits" not received in routes | Confirm `python-multipart` is installed (`pip show python-multipart`) — required for FastAPI to parse form data from Plivo's webhooks |
| ngrok URL changes between sessions | Free-tier ngrok URLs are not persistent — update `.env` and restart the server each time you restart ngrok |
