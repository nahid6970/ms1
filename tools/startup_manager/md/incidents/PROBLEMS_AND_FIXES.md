# Problems and Fixes

## Bootstrap status worker lifecycle

**Problem:** A status worker reference could remain stale after completion, and Qt wrappers could become invalid during refresh or dialog cleanup. That could block subsequent status checks or raise during cleanup.

**Fix (2026-12-31, `5ad5a5bd3`):** Clear the active reference when that worker finishes; catch Qt runtime errors while checking/detaching; disconnect dialog callbacks and reparent a still-running worker to the main window.

## Filtered row visibility

**Problem:** `isVisible()` includes ancestor visibility, so it can disagree with the row's own desired filter state when a parent is hidden. That could cause filter reconciliation to skip a needed visibility update.

**Fix (2026-12-31, `5ad5a5bd3`):** Compare the row's explicit `isHidden()` state to the computed desired visibility before calling `setVisible()`.
