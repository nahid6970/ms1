# Documentation Structure Overview

## 📁 Final Organization

```
5018_cell/
├── README.md                           ← Main project overview
├── AI_API.md                          ← AI endpoints reference (kept in root)
│
└── md/                                ← Documentation folder
    ├── README.md                      ← Documentation index
    │
    ├── core/                          ⭐ CURRENT ARCHITECTURE TRUTH
    │   ├── AI_CONTEXT.md              ← SINGLE file for AI agents (upload this)
    │   ├── ARCHITECTURE.md            ← System design & data flow
    │   ├── FEATURES.md                ← Feature catalog with file mapping
    │   └── UI_UX.md                   ← UI patterns & design
    │
    ├── changelog/                     📅 HISTORICAL DEVELOPMENT
    │   ├── RECENT.md                  ← Last 5 sessions (session continuity)
    │   └── DEV.md                     ← Complete development log
    │
    ├── incidents/                     🔧 PROBLEM RESOLUTION HISTORY
    │   ├── PROBLEMS_AND_FIXES.md      ← Bug fixes with root causes
    │   ├── EDIT_MODE_SCROLL_ANCHOR.md ← Scroll anchor issue details
    │   └── SCROLL_ANCHOR_ISSUE.md     ← Scroll issue investigation
    │
    └── [43 feature spec files]        📖 DETAILED FEATURE DOCS
        ├── MARKDOWN_SPECIAL.md
        ├── CELL_FEATURES.md
        ├── KEYBOARD_SHORTCUTS.md
        ├── AI_CELL_INSTRUCTIONS.md
        ├── CONVEX_IMAGE_UPLOADS.md
        ├── TABLE_ADVANCED.md
        └── ... (see md/README.md for complete list)
```

---

## 🎯 Quick Navigation

### For AI Agents (Web-Based)
**Upload this ONE file:**
📄 **[md/core/AI_CONTEXT.md](md/core/AI_CONTEXT.md)**

Contains complete project understanding:
- Tech stack
- Project structure
- Feature→File mapping
- Diagnostic commands
- Entry points
- 'Where Is?' lookup
- Critical invariants
- Common gotchas

### For Developers (New to Project)
1. **[README.md](README.md)** - Project overview
2. **[md/core/AI_CONTEXT.md](md/core/AI_CONTEXT.md)** - Complete system reference
3. **[md/changelog/RECENT.md](md/changelog/RECENT.md)** - Current work status
4. Feature-specific docs in `md/` as needed

### For Debugging
1. **[md/incidents/PROBLEMS_AND_FIXES.md](md/incidents/PROBLEMS_AND_FIXES.md)** - Past issues & fixes
2. **[md/core/AI_CONTEXT.md](md/core/AI_CONTEXT.md)** - Diagnostic commands
3. **[md/core/ARCHITECTURE.md](md/core/ARCHITECTURE.md)** - System design

---

## 📋 What Changed from Original Structure

### Files Moved
✅ Root `dev.md` → `md/changelog/DEV.md`  
✅ Root `recent.md` → Removed (duplicate)  
✅ `md/RECENT.md` → `md/changelog/RECENT.md`  
✅ `md/PROBLEMS_AND_FIXES.md` → `md/incidents/PROBLEMS_AND_FIXES.md`  
✅ Root `EDIT_MODE_SCROLL_ANCHOR.md` → `md/incidents/`  
✅ Root `SCROLL_ANCHOR_ISSUE.md` → `md/incidents/`

### Files Created
✨ **md/core/AI_CONTEXT.md** - Single comprehensive AI reference  
✨ **md/core/ARCHITECTURE.md** - System design & patterns  
✨ **md/core/FEATURES.md** - Feature catalog  
✨ **md/core/UI_UX.md** - UI patterns  
✨ **README.md** - Main project overview  
✨ **md/README.md** - Documentation index (updated)

### Files Untouched
✅ All 43 feature spec files in `md/` remain in place  
✅ `AI_API.md` kept in root (referenced by AI_CONTEXT.md)  
✅ All code files unchanged

---

## 🌟 Key Benefits

### Separation of Concerns
- **core/** - What the system IS now (current truth)
- **changelog/** - How it GOT here (development history)
- **incidents/** - What went WRONG (lessons learned)
- **md/** - DETAILED specs (feature documentation)

### AI-Friendly
- Web AI agents: Upload **ONE** file (AI_CONTEXT.md)
- Local AI: Navigate by category (core/changelog/incidents)
- No context switching needed

### Maintainable
- Core docs stay current
- History preserves context
- Incidents capture lessons
- Feature specs provide details

### Quick Discovery
- Feature→File mapping eliminates searching
- Diagnostic commands ready to run
- 'Where Is?' lookup answers common questions
- Entry points clearly documented

---

## 📖 Documentation Philosophy

### Current Truth (md/core/)
**These files describe the system AS IT IS NOW.**
- Update when architecture changes
- Keep synchronized with code
- Single source of truth

### History (md/changelog/)
**These files describe HOW WE GOT HERE.**
- Append new sessions (never delete)
- Preserve development context
- Track decisions and rationale

### Incidents (md/incidents/)
**These files describe WHAT WENT WRONG.**
- Document bugs with root causes
- Explain fixes and lessons
- Prevent repeated mistakes

### Feature Specs (md/)
**These files describe features IN DETAIL.**
- Syntax examples
- Implementation details
- Usage patterns
- Test cases

---

## 🚀 Usage Examples

### Scenario 1: New Developer Onboarding
1. Read **README.md** (5 min)
2. Read **md/core/AI_CONTEXT.md** (15 min)
3. Skim **md/changelog/RECENT.md** (5 min)
4. Ready to contribute! (25 min total)

### Scenario 2: Web AI Agent Assistance
1. Upload **md/core/AI_CONTEXT.md** to ChatGPT/Claude
2. Ask questions about any feature
3. AI has complete context from one file
4. No follow-up document requests needed

### Scenario 3: Debugging Issue
1. Check **md/incidents/PROBLEMS_AND_FIXES.md** - Has this happened before?
2. Use diagnostic commands from **md/core/AI_CONTEXT.md**
3. Review **md/core/ARCHITECTURE.md** - Understand system design
4. Fix issue and document in PROBLEMS_AND_FIXES.md

### Scenario 4: Adding Feature
1. Check **md/core/FEATURES.md** - Where to implement?
2. Review **md/core/ARCHITECTURE.md** - Follow patterns
3. Implement feature
4. Update **md/core/AI_CONTEXT.md** - Add to Feature→File mapping
5. Document in **md/changelog/RECENT.md**

---

## ✅ Verification Checklist

After reorganization:
- [x] Root directory clean (only essential files)
- [x] md/core/ has 4 files (AI_CONTEXT, ARCHITECTURE, FEATURES, UI_UX)
- [x] md/changelog/ has 2 files (RECENT, DEV)
- [x] md/incidents/ has 3 files (PROBLEMS_AND_FIXES, 2 scroll issues)
- [x] md/ has 43 feature spec files (untouched)
- [x] All documentation cross-references updated
- [x] AI_CONTEXT.md is comprehensive (can stand alone)
- [x] README.md explains structure clearly
- [x] No duplicate files

---

**All existing documentation preserved. No information lost. Structure optimized for AI agents and human developers.**
