# Askora

Askora is a small chatbot with a React frontend and a FastAPI backend. Its backend currently uses Gemini with the project owner's API key; visitors do not need to create provider accounts or enter keys.

There is no database: chat history exists only in React memory and disappears when the page is refreshed. The backend does not keep a request counter. Gemini enforces the limits for the selected API project; when Gemini returns a quota or rate-limit response, the UI shows a notification.

## Requirements

- Python 3.11 or later
- Node.js 20 or later
- A Gemini API key

The Gemini free tier is subject to model/account quotas and provider terms. Do not enable paid billing if you want requests rejected rather than billed after free quota is exhausted. A public app can use your key and consume your quota.

## Configure locally

From the `AIProject` folder, create `.env` from the example only if it does not already exist:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

If you already have `.env` and added your Gemini key earlier, keep it. Do not overwrite it. Check that it contains:

```dotenv
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
FRONTEND_ORIGINS=http://localhost:5174,http://127.0.0.1:5174
```

Get a key from [Google AI Studio](https://aistudio.google.com/app/apikey). The default `gemini-3.5-flash-lite` model is designed for low-latency responses. Keep the key in the backend environment only; never add it to frontend files or commit `.env`.

## Run locally

Create a Python virtual environment and install backend requirements:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Open two terminals in `AIProject`.

Terminal 1, start FastAPI:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

Terminal 2, start React:

```powershell
Set-Location .\frontend
npm.cmd install
npm.cmd run dev
```

Open <http://127.0.0.1:5174>. Vite forwards API requests to FastAPI on port 8000. The backend health check is <http://127.0.0.1:8000/> and API docs are at <http://127.0.0.1:8000/docs>.

## Deploy to Vercel

Deploy the frontend and FastAPI backend as **two Vercel projects from the same Git repository**. Push `AIProject` to GitHub first.

### Backend project

1. Import the repository into Vercel and set **Root Directory** to `AIProject`.
2. Vercel detects FastAPI from `main.py` and the root `requirements.txt`.
3. In the backend project's Environment Variables, add `GEMINI_API_KEY` and optionally `GEMINI_MODEL`.
4. Add `FRONTEND_ORIGINS` after the frontend has been deployed. Set it to the exact frontend origin, for example `https://your-chatbot.vercel.app` (no trailing slash), then redeploy the backend.
5. Copy the backend deployment URL.

### Frontend project

1. Import the same repository as another Vercel project.
2. Set **Root Directory** to `AIProject/frontend`.
3. Add the environment variable `VITE_API_URL` with the backend deployment URL, for example `https://your-api.vercel.app` (no trailing slash).
4. Deploy or redeploy the frontend.

The API key belongs only in the **backend** project's environment variables. `VITE_API_URL` is public and should contain only the backend URL, never a key.

## Important limitations

- Vercel's serverless instances do not share reliable in-memory counters. This app intentionally has no custom user/global quota counters; Gemini's own quota/rate limit is the limit.
- A provider `429` means the provider rejected the request because of quota or rate limits. The frontend displays the returned message; it cannot itself prevent provider charges.
- A temporary Gemini `503` is retried once with a short delay. If Gemini remains unavailable, the app returns a provider-unavailable message; retry later.
- Gemini requests allow up to 45 seconds for a response. Connection timeouts and model-response timeouts are reported separately in the backend log.
- This project has no user authentication, per-user limit, persisted chat, or billing meter. Add those before building a larger public service.
- The backend sends the current prompt and recent in-memory conversation history to Gemini. Do not send sensitive information.
"# ai-chatbot" 
