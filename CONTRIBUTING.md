# Contributing to Reo

Thanks for wanting to improve **Reo**!

## Development Setup (Windows)

1. Clone the repository and create a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Install UI dependencies (Node 20+):
   ```powershell
   cd ui
   npm ci
   cd ..
   ```

## Running Tests

- **Python test suite:**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest -q
  ```
- **UI tests & production build:**
  ```powershell
  cd ui
  npm test
  npm run build
  ```

## Contribution Guidelines

- **Preserve safety gates:** Never bypass `T2`/`T3` approval checks or weaken safety/integration tests.
- **Keep secrets out of git & logs:** Use `.env` (gitignored) or OS credential storage; never commit API keys or personal files.
- **Keep changes focused:** Include tests for new tools, routing behavior, or UI components.
- **Before opening a PR:** Run both `pytest -q` and `cd ui && npm test && npm run build`.
