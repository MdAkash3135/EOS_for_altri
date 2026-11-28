# client_frontend

Next.js 15 + TypeScript + Tailwind + shadcn/ui. See the root README for running the stack.

```bash
npm install
npm run dev -- -p 3100   # expects the API on http://<host>:8100 (override with NEXT_PUBLIC_API_URL)
npm run typecheck && npm run lint
npm run e2e              # Playwright, against a running stack (E2E_BASE_URL)
```

Layout: `src/lib/api` (typed client and endpoints), `src/lib/queries.ts` (TanStack Query keys, queries and mutations), `src/lib/realtime.tsx` (team WebSocket → cache updates), `src/components/{scorecard,issues,todos,rocks,meeting}` (sections shared by the Team and Meeting pages).
