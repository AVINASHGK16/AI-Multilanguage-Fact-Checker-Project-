# UI-1: Multilingual experiment workbench

The local React/Vite interface calls the local FastAPI workbench only. It displays actual API
results and makes no fact-check claim. Candidate B exposes an explicit Kannada/Hindi selector;
the selector is sent as the backend `language` field rather than assuming Kannada.

The UI shows `supported`, `unsupported_reason`, language configuration, transformation history,
scripts, scores, uncertainty, latency, and raw/processed text. It retains the textarea value while
requests run. A request counter and `AbortController` prevent an older response from overwriting a
newer submission. Non-JSON and unexpected HTTP failures are converted to visible error messages.

## Running locally

```powershell
uv run uvicorn aiml24.workbench.api:app --reload
cd frontend
npm ci
npm run dev
```

In development the browser uses relative `/api` requests and Vite proxies them to
`http://127.0.0.1:8000` by default. Set `VITE_DEV_API_PROXY_TARGET` to change that local proxy
target. `VITE_API_BASE_URL` accepts either a legacy origin-only value (for example
`http://localhost:8000`, to which `/api` is appended) or an explicit API prefix (for example
`https://api.example.com/api`); it never appends a second `/api` to an existing prefix.
Production hosting must route the default relative `/api` path itself and is never silently sent
to localhost. The default backend
CORS origin is `http://localhost:5173`; set `AIML24_FRONTEND_ORIGIN` for direct cross-origin use.
Set `AIML24_FASTTEXT_MODEL` for an already provisioned model path. Neither the UI nor the API
downloads a model.

## CI and testing

GitHub Actions uses pinned Node 22 and runs `npm ci`, TypeScript checking, frontend Node/tsx
regression tests, and a production build after the existing Python checks. Actual-model fastText
tests remain opt-in and do not run in normal CI.

## npm audit record

Initial floating `latest` versions produced five high findings, all in build/dev tooling:

| Package / path | Advisory or issue | Action |
| --- | --- | --- |
| `vite` → `tinyglobby` → `fdir` → `picomatch` | GHSA-fc5q-39xc-vjpf ReDoS | Removed by pinning Vite 6.2.7. |
| `@vitejs/plugin-react` → `vite` | inherited Vite finding | Removed by pinning compatible plugin/Vite versions. |
| `fdir`, `tinyglobby`, `picomatch` | transitive Vite globbing chain | Removed by the Vite patch. |

The initial audit labelled all five high due to the direct Vite/plugin package graph; none were
runtime React dependencies. A temporary Vitest addition introduced further test-only advisories, so
it was removed in favor of Node's built-in test runner through `tsx`. The Vite advisory database
gives conflicting remediation guidance: 6.4.6 reintroduced the `picomatch` chain while 6.2.7
leaves one direct Vite dev-server advisory. The project pins 6.2.7 because it leaves the smaller
one-finding set. This is dev/build tooling, not shipped React runtime code; keep the development
server local and revisit when a compatible patch is available. The final `npm audit` on 2026-11-18
reports one high-severity direct `vite@6.2.7` finding, with affected range `<=6.4.3` and path
`vite` (direct dev dependency). It aggregates Vite dev-server/launch-editor advisories including
GHSA-p9ff-h696-f583 (arbitrary file read) and GHSA-587h-7wmj-h5pm (Windows path handling). The
audit proposes `vite@6.4.6`, but that version reintroduced the earlier four-item picomatch chain
in this environment. No production React dependency is affected; it remains an unresolved local
development-server risk, not a clean full-audit result. `npm audit --omit=dev` returned zero
findings, and that production-dependency check runs in CI.
