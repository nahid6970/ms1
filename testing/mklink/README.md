# Cyberpunk Symlink Manager 🔗

A desktop GUI utility built with **Python + PyQt6** for managing Windows symbolic links, directory junctions, selective file links, and copy-mode entries.

## ✨ Features

- **Multi-Destination Links (1 Source → N Targets)**:
  - Map a single source file or folder to multiple link locations inside one item using `"fakes": [...]` in `links.json` (single-destination `"fake": "..."` stays fully supported).
  - Visual tree-connector card layout in the Add/Edit dialog: full-width source on top, indented destination rows underneath connected by a painted trunk and arrows, and a **`+ Add Link`** button to add more destinations.
  - **Drag-to-Reorder Destinations**: Each destination row has a painted 6-dot grip handle on the left so you can drag destinations to rearrange their order (saved directly to `links.json`).
  - Main list displays multi-destination entries with a `(N links)` badge and `├─` / `└─` branch prefixes.
- **Open Location Picker (`Source / Target / Both`)**:
  - Clicking the folder icon opens a themed dialog showing a preview of the **Source** and **Target(s)** paths (plus an item dropdown for multi-item entries).
  - Choose whether to open **Source**, **Target** / **Targets (N)**, or **Both**.
- **Issues Always Shown First**:
  - Entries are automatically sorted by health severity so problems always appear at the top: **Critical Error** → **Issue Detected** → **Partial/Missing** → **Working / Copied**.
  - Status bar shows the total entry count and how many entries currently have issues.
- **Selective File Linking**: Pick individual files from a folder tree to symlink or copy.
- **Copy Mode & Sync Back**: Optional non-symlink copy mode with out-of-sync detection and one-click sync back to target.
- **Live Operation Status Dialog**: Progress bar and per-item log for create/fix/sync operations.
- **Full CRUD & Real-time Search**: Add, edit, delete, fix/recreate links, and filter entries instantly.

## 🛠️ Prerequisites

- **Python 3.x**
- **PyQt6**:
  ```bash
  pip install PyQt6
  ```
- **Administrator Privileges** (on Windows, required for creating file symlinks; directory junctions use `/J`).

## 🚀 How to Use

1. **Install Dependencies**:
   ```bash
   pip install PyQt6
   ```
2. **Run the App**:
   ```bash
   python mklink.py
   ```
3. **One Source → Multiple Links**:
   - Click **Edit** (or **Add Link**).
   - Set your source path on the top row.
   - Click **`+ Add Link`** to add additional destination rows under the same source.
   - Use the **6-dot grip handle** on the left of any destination row to drag and reorder them.
   - Click **Save Changes**.
4. **Open Folders**:
   - Click the purple **folder** icon on any entry and choose **Source**, **Target**, or **Both**.

## 📄 `links.json` Format

Single destination (legacy, still supported):
```json
{
    "type": "file",
    "target": "C:\\path\\to\\source.json",
    "fake": "C:\\path\\to\\link.json"
}
```

Multiple destinations from one source:
```json
{
    "type": "file",
    "target": "C:\\@delta\\ms1\\asset\\Prompting\\AGENT.md",
    "fakes": [
        "C:\\Users\\nahid\\.codex\\AGENTS.md",
        "C:\\Users\\nahid\\.kiro\\steering\\KIRO.md",
        "C:\\Users\\nahid\\.gemini\\GEMINI.md"
    ]
}
```

## 📁 Project Structure

- `mklink.py` — Core PyQt6 application.
- `links.json` — Persisted link database.
- `icon.svg` — Application icon.
- `README.md` — Project documentation.

## ⚠️ Important Notes

- **Junctions vs Symlinks**: Folders use Junctions (`/J`) on Windows for compatibility without Developer Mode.
- **Data Safety**: Deleting an entry from the manager **only** removes it from `links.json`; it does not delete your files or links on disk.

## 📝 License

Distributed under the MIT License.
