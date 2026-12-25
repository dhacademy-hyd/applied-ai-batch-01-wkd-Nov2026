# Enterprise Search Copilot · React workspace

Use Node.js 22.12+ and a running Copilot FastAPI server. From this folder in PowerShell:

```powershell
npm.cmd ci
npm.cmd run dev -- --port 5173 --strictPort
```

Open http://127.0.0.1:5173. Set `VITE_API_BASE_URL` before starting Vite or building for a different API. The backend must allow the browser's origin through `COPILOT_CORS_ORIGINS`.

```powershell
npm.cmd run build
```

The independent bundle reads questions, metadata and source records from `GET /api/workspace` and submits to `POST /api/query`. Run history lasts until the page is reloaded. All model credentials belong in the backend. The font files ship with the npm package.
