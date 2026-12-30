# UI and UX

## Main window

The header contains filter/count pills for ALL, ACTIVE, RUNNING, INACTIVE, ADMIN, and ALERTS, plus the Boot Tasks status button. The action area provides debounced search, Import and Tools menus, Generate PS1, New Entry, and sorting by order, name, or date.

Entry cards show status and configuration badges (including LIVE, ADMIN, GUARD, LOG, CUSTOM, duplicate, missing, and external-source indicators where applicable). Actions include Run/Stop, Edit, and a context menu for restart, elevation, file location, logs, safe defaults, external-source disabling, and deletion.

## Dialogs

The item editor configures launch fields and execution options, previews the generated invocation, and supports Gemini-assisted review. Other dialogs manage logon tasks, imported source entries, Gemini settings, and combined output logs.

## Interaction details

Search is debounced and filters the existing entry widgets. Filter reconciliation checks each widget's explicit hidden state so parent visibility does not erase the selected result state. Boot-task status checks run asynchronously. Running status updates entry cards in place and refreshes periodically while the window is visible and not minimized.
