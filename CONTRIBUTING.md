# Contributing to EVREN-Sentinel

Contributions from the Turkish AI and EVREN Platform community are very welcome!

## Development Setup
1. Copy `.env.example` to `.env` (leave `DEMO_MODE=true` for offline development with zero CR cost).
2. Install the SDK in editable mode:
   ```bash
   pip install -e packages/evren-sdk
   pip install -r backend/requirements.txt
   ```
3. Run offline tests before opening a pull request:
   ```bash
   pytest packages/evren-sdk/tests -v
   pytest backend/tests -v
   pytest scripts/dataset_tools/tests -v
   ```
4. Frontend checks (on Windows PowerShell use `npm.cmd` / `npx.cmd`):
   ```bash
   cd frontend
   npm install
   npx tsc --noEmit
   npm run build
   ```

## Guidelines
- Never commit `.env`, API keys, `.db` files, or large dataset `.zip` archives.
- Keep unit and CI tests 100% offline (`DEMO_MODE=true` or `httpx.MockTransport`) so CI spends 0 CR.
- Follow the standard Turkish class taxonomy in `evren_sdk.taxonomy` when adding new computer vision missions.
