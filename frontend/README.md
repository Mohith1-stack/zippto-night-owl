# Zippto Night Owl — Frontend Dashboard

React 19 + TypeScript analytics web application for Zippto Night Owl (`00:00–03:59 IST` operations).

## Development Commands

```bash
npm install
npm run dev      # Local dev server (http://localhost:5173, proxies /api -> http://127.0.0.1:8000)
npm run lint     # Run oxlint checks
npx tsc -b       # TypeScript typecheck
npm run build    # Production build to dist/
```

In production (Vercel), set `VITE_API_BASE_URL` to the deployed FastAPI origin.
