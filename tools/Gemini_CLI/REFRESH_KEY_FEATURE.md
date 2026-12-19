# Model Picker Refresh Feature (Press 'R')

## Feature
Press `R` while in the `/mm` model picker to reload usage counts from the file in real-time, without closing and reopening the picker.

## Why This Is Needed
When running Gemini CLI interactively and using Gemini Live app simultaneously:
- Gemini Live CLI mode updates usage counts in the file
- The interactive CLI's model picker shows stale data
- **Solution**: Press `R` to refresh instantly!

## Usage
1. Open Gemini CLI interactively
2. Run `/mm` to open the model picker
3. While the picker is open, use Gemini Live app in CLI mode
4. Press `R` in the model picker
5. See updated usage counts immediately! 🎉

## Implementation Details

### Modified Functions

**`pick_model_interactive()` (line ~5732)**:
- Added optional parameter: `model_usage_counts_ref: Optional[Dict[str, int]] = None`
- When provided, enables 'R' key refresh functionality
- On 'R' press:
  1. Reloads `model_prefs.json` from disk
  2. Updates the passed dictionary reference
  3. Rebuilds the model list with fresh usage data
  4. Continues showing the picker with updated counts

**Call site in `/mm` handler (line ~8333)**:
- Passes `model_usage_counts_ref=model_usage_counts` to enable refresh
- Footer message updates to: "Press R to refresh usage."

### Key Design Decisions

1. **In-place refresh**: The `on_key` handler modifies the `items` list directly, which `interactive_select` continues to use in its loop
2. **Dictionary reference**: Passing the actual dict (not a copy) allows updates to persist to the outer scope
3. **Graceful fallback**: If `model_usage_counts_ref` is None, the feature is disabled (backward compatible)
4. **No confirmation needed**: Refresh happens instantly when 'R' is pressed

## Code Flow

```python
# In pick_model_interactive:
def handle_refresh_key(key: str, items: List[Dict[str, Any]], index: int) -> Optional[str]:
    if key.lower() == 'r' and model_usage_counts_ref is not None:
        try:
            # 1. Load fresh prefs from file
            fresh_prefs = load_model_prefs()
            
            # 2. Update the reference dict (affects outer scope)
            model_usage_counts_ref.clear()
            model_usage_counts_ref.update(fresh_prefs.get("model_usage_counts", {}))
            
            # 3. Rebuild decorated models with fresh data
            items.clear()
            items.extend(rebuild_models())  # Reapplies usage counts to display
        except Exception:
            pass  # Silently continue if reload fails
    return None

# Pass to interactive_select
chosen = interactive_select(
    ...,
    on_key=handle_refresh_key if model_usage_counts_ref else None,
)
```

## Testing

### Test Scenario
```bash
# Terminal 1: Interactive CLI
$ python gemini_cli.py --password 182358
> /mm
# Note the usage count for gemini-3.5-flash-lite

# Terminal 2 or Gemini Live App: Run a query
# (This updates the file)

# Back in Terminal 1: Still in /mm picker
# Press 'R'
# → Usage count should update immediately!
```

### Expected Behavior
- ✅ Pressing 'R' reloads counts from file
- ✅ Display updates instantly without leaving picker
- ✅ Can press 'R' multiple times
- ✅ Other keys (Up/Down/Enter/Esc) still work normally
- ✅ If file read fails, picker continues normally

## Benefits
- 🚀 **Instant feedback**: See usage updates without restarting
- 🔄 **Multiple refreshes**: Press 'R' as many times as needed
- 🎯 **Accurate tracking**: Always see current usage data
- ⚡ **No interruption**: Continue browsing models while refreshing

## Related Features
- **Auto-reload on /mm open**: Usage counts reload when you first run `/mm` or `/test`
- **File-based sync**: All processes share usage data through `model_prefs.json`
- **Thread-safe**: Atomic writes prevent corruption

## Notes
- The 'R' key is case-insensitive (both 'r' and 'R' work)
- Refresh only affects usage counts, not model list or cooldowns
- If running multiple CLI sessions, each can refresh independently
