# Usage Count Reload Fix

## Problem
When running Gemini CLI in interactive mode and using Gemini Live app simultaneously:

1. Open Gemini CLI → loads `model_usage_counts` into memory
2. Use Gemini Live CLI mode → spawns separate Python process → updates counts in file
3. Run `/mm` in interactive CLI → shows **stale counts** from memory
4. Close and reopen CLI → shows fresh counts ✅

The issue was that the interactive CLI session keeps `model_usage_counts` in memory and doesn't reload from the file when external processes update it.

## Solution
Modified the `/mm` and `/test` command handler to reload `model_usage_counts` from `model_prefs.json` before displaying the model picker.

### Code Change
**Location**: `gemini_cli.py` line ~8269

**Before**:
```python
if command in {"/mm", "/test"}:
    if not model_cache:
        refresh_model_cache()
```

**After**:
```python
if command in {"/mm", "/test"}:
    # Reload model_usage_counts from file to pick up external updates (e.g., from Gemini Live app)
    try:
        fresh_prefs = load_model_prefs()
        model_usage_counts.clear()
        model_usage_counts.update(fresh_prefs.get("model_usage_counts", {}))
    except Exception:
        pass  # If reload fails, continue with cached values
    if not model_cache:
        refresh_model_cache()
```

## Result
Now when you run `/mm` in an interactive CLI session, it will:
1. ✅ Reload usage counts from the file first
2. ✅ Show updated counts from Gemini Live app usage
3. ✅ No need to close and reopen the CLI

## Usage
1. Keep Gemini CLI open in interactive mode
2. Use Gemini Live app in CLI mode
3. Run `/mm` in the interactive CLI
4. See fresh usage counts! 🎉

## Notes
- The reload happens automatically every time you run `/mm` or `/test`
- If the file read fails for any reason, it continues with cached values
- This also applies to `/test` since both commands use `model_usage_counts`
