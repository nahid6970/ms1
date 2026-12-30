# Recent Changes

## 2026-12-31 — Gemini support consolidation

- Gemini API client and Windows Credential Manager functions now live in `startup.py`. The standalone `gemini_support.py` and `gemini_credentials.py` modules were removed, keeping the optional feature self-contained in the startup module.

## 2026-12-31 — Worker cleanup and filtered visibility

- Bootstrap status dialog now clears completed worker references and guards cleanup against Qt object-lifetime errors. Detaching a running worker disconnects dialog callbacks and reparents it to the main window so it can finish safely.
- Entry filtering compares explicit hidden state, preserving correct visibility when a parent container is hidden.

