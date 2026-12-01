# Staging deployment — AIML-24

This deployment is **experimental** and is not a general-purpose online fact-verdict service.
It uses one FastAPI web process to serve both the built React UI and the existing `/api` routes.
No API tokens, model checkpoints, PIB captures or user data are committed or baked into the image.

## Architecture

- Multi-stage Docker image: Node 22 builds React; Python 3.12 runs `uvicorn`.
- React calls relative `/api` by default, so same-origin routing needs no public backend URL.
- `GET /api/health` is the **process liveness** endpoint; it does **not** assert E5,
  fastText, NLI or evidence readiness.
- The app still fails closed: no admitted PIB records yields `corpus_not_ready`, and
  missing models return their existing unavailable statuses rather than invented relations.
- The training branch PR #27 is deliberately **not** part of this staging branch.

## Launch on Railway

1. Connect the Railway app to ChatGPT (or sign in to Railway yourself), create a new project
   from GitHub repository `AVINASHGK16/AI-Multilanguage-Fact-Checker-Project-`.
2. Select the **`feature/deployment-staging`** branch until its PR and image have been validated;
   don't configure automatic production deploys from the unmerged NLI-training branch.
3. Choose the repository root as build context. Railway uses the root `Dockerfile` and
   `railway.json`. Start command uses the injected `PORT`.
4. Deploy once with **no model or PIB paths** to verify the React UI, `/api/health` and safe
   `corpus_not_ready` response. This is a staging-preview health check, **not fact-checking**.
5. To enable actual evidence comparison, provision private persistent storage and transfer your
   *approved* model artifacts and retained PIB captures **by a secure method outside Git**.
   Configure environment variables pointing to the files **inside the running container**, not
   `C:\\` Windows paths:
   - `AIML24_M3_E2_CORPUS` — an admitted, reviewed PIB manifest
   - `AIML24_M3_E2_CAPTURE_ROOT` — retained capture root
   - `AIML24_E5_MODEL` — SHA-256-pinned E5 model directory
   - `AIML24_M5_PROJECT` — external, locally verified M5 adapter project
   - `AIML24_M5_CHECKPOINT` — verified mDeBERTa checkpoint directory
   - `AIML24_FASTTEXT_MODEL` — optional fastText `.ftz` model
6. Confirm persistent storage paths, privacy restrictions and adequate RAM/CPU/disk for CPU
   inference **before** enabling a shared URL. Low-memory hosting can produce OOM crashes.
7. Run the real multilingual smoke on the target environment and capture returned status,
   source IDs and model availability. Never report a successful verification merely because
   `/api/health` returns 200.

## Configuration and limitations

Do **not** set `VITE_API_BASE_URL` for same-origin Docker builds: the default `/api` is correct.
For a split-domain frontend/backend deployment, CORS and HTTPS URLs need an explicit security
review, and the frontend must be rebuilt with the correct Vite build-time API URL.

Do not include personal datasets, raw source captures or licensed model weights in your public
Git repository or Docker layers. Ensure the rights for hosting third-party model files and
source captures are documented. Keep the three pending multilingual PIB sources excluded.
Training datasets, frozen fixtures and CUDA training are **not** deployment prerequisites.

**Public-access warning:** The current API has no authentication, rate limiting, per-user
quotas or resource isolation. Its experimental NLI endpoint can be compute-expensive.
Do not advertise the Railway URL publicly or deploy for uncontrolled traffic until those
controls and abuse monitoring are implemented. Use restricted staging access where possible.

## Manual test checklist

```powershell
# After Railway reports the app is reachable, substitute the actual https URL:
$base = "https://<your-staging-host>"
Invoke-RestMethod "$base/api/health"
Invoke-RestMethod -Method POST -Uri "$base/api/v1/claims/process" -ContentType "application/json" -Body '{"statement":"NMMSS provides ₹12,000."}'
```

The no-model staging response must explicitly be `corpus_not_ready`. After secure mounting,
inspect the real E5+NLI outputs and verify the Hindi topic mismatch still yields zero NLI
invocations. A successful Docker build or liveness check does **not** prove model readiness.

## Rollback

Keep the current `main` branch unchanged while reviewing the staging PR. On an unhealthy
deployment, roll Railway back to the previous working deployment or disconnect the public
domain. Do not merge PR #27 to solve deployment failures.
