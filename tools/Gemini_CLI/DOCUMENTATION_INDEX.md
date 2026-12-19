# Gemini CLI Documentation - Index

## 🎯 Quick Navigation

### Browser Automation
📖 **[BROWSER_AUTOMATION_GUIDE.md](BROWSER_AUTOMATION_GUIDE.md)** - Complete browser automation guide

### Usage Tracking & Refresh
📊 **[README_USAGE_REFRESH.md](README_USAGE_REFRESH.md)** - Quick reference for usage count refresh features
📊 **[USAGE_TRACKING_GUIDE.md](USAGE_TRACKING_GUIDE.md)** - Complete usage tracking guide

### Integration & Setup
🔗 **[INTEGRATIONS.md](INTEGRATIONS.md)** - How external apps connect to Gemini CLI
📝 **[README.md](README.md)** - Project overview and quick start

---

## 📊 Usage Tracking Documentation

### Quick Reference
**[README_USAGE_REFRESH.md](README_USAGE_REFRESH.md)** - **START HERE**
- TL;DR: Two ways to refresh counts
- Quick test instructions
- Common questions

### Complete Guides
**[USAGE_TRACKING_GUIDE.md](USAGE_TRACKING_GUIDE.md)** - Comprehensive guide
- How tracking works
- Where usage is tracked
- Common workflows
- Debugging and troubleshooting

### Technical Details
**[USAGE_RELOAD_FIX.md](USAGE_RELOAD_FIX.md)** - Auto-reload implementation
- Why it's needed
- How it works
- Code changes

**[REFRESH_KEY_FEATURE.md](REFRESH_KEY_FEATURE.md)** - Press 'R' to refresh
- Feature overview
- Implementation details
- Screen redraw flow

**[REFRESH_FIX_FINAL.md](REFRESH_FIX_FINAL.md)** - Technical deep dive
- Root cause analysis
- Why previous implementation failed
- How the fix works

---

## 🌐 Browser Automation Documentation

### Main Guide
**[BROWSER_AUTOMATION_GUIDE.md](BROWSER_AUTOMATION_GUIDE.md)** - **START HERE**
- Complete usage guide
- Tool reference
- Examples and workflows
- Best practices and troubleshooting

### Quick References
**[NO_PLAYWRIGHT_FIX.md](NO_PLAYWRIGHT_FIX.md)** - No dependencies needed
- How it works without Playwright
- What changed and why

**[ACCESSIBILITY_REF_SOLUTION.md](ACCESSIBILITY_REF_SOLUTION.md)** - Modern forms
- Why @refs are needed
- CSS vs @ref selectors

**[BROWSER_FORM_INSPECTION_SETUP.md](BROWSER_FORM_INSPECTION_SETUP.md)** - Setup guide
- Installation steps
- Two inspection approaches

**[IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md)** - What was built
- Technical overview
- Files modified
- Key features added

---

## 🔗 Integration Documentation

**[INTEGRATIONS.md](INTEGRATIONS.md)** - External app integrations
- How Gemini Live (CLI mode) connects
- How Pi AI agent connects via proxy
- Usage count tracking
- What breaks if you move folders

---

## 📝 Change History

**[recent.md](recent.md)** - Recent implementation details
- Latest changes
- Technical context
- Pending tasks

**[Recentfixes.md](Recentfixes.md)** - Bug fixes and improvements
- Terminal input/paste fixes
- Response output wrapping
- Recent updates

---

## 🎯 Find What You Need

### "How do I see updated usage counts?"
→ [README_USAGE_REFRESH.md](README_USAGE_REFRESH.md)

### "How does usage tracking work?"
→ [USAGE_TRACKING_GUIDE.md](USAGE_TRACKING_GUIDE.md)

### "Press 'R' doesn't work"
→ [REFRESH_KEY_FEATURE.md](REFRESH_KEY_FEATURE.md) → Troubleshooting section

### "How do I automate web forms?"
→ [BROWSER_AUTOMATION_GUIDE.md](BROWSER_AUTOMATION_GUIDE.md)

### "Do I need Playwright?"
→ [NO_PLAYWRIGHT_FIX.md](NO_PLAYWRIGHT_FIX.md)

### "My form has no name attributes"
→ [ACCESSIBILITY_REF_SOLUTION.md](ACCESSIBILITY_REF_SOLUTION.md)

### "How does Gemini Live connect to the CLI?"
→ [INTEGRATIONS.md](INTEGRATIONS.md)

### "What's new?"
→ [recent.md](recent.md) / [Recentfixes.md](Recentfixes.md)

---

## 🚀 Quick Start Guides

### Usage Count Refresh
```bash
# Method 1: Auto-reload (easiest)
python gemini_cli.py --password 182358
> /mm  # Automatically reloads from file

# Method 2: Press 'R' (real-time)
> /mm  # Keep picker open
# (Use Gemini Live in another window)
# Press 'R' in picker → Updates instantly!
```

### Browser Automation
```bash
# 1. Install agent-browser
npm install -g agent-browser

# 2. Use in CLI
python gemini_cli.py --password 182358
> agent-browser open --headed "https://example.com" fill form
```

---

## 📊 Documentation Status

### Usage Tracking
| Document | Status | Purpose |
|----------|--------|---------|
| README_USAGE_REFRESH.md | ✅ Complete | Quick reference |
| USAGE_TRACKING_GUIDE.md | ✅ Complete | Comprehensive guide |
| USAGE_RELOAD_FIX.md | ✅ Complete | Auto-reload details |
| REFRESH_KEY_FEATURE.md | ✅ Complete | 'R' key feature |
| REFRESH_FIX_FINAL.md | ✅ Complete | Technical deep dive |

### Browser Automation
| Document | Status | Purpose |
|----------|--------|---------|
| BROWSER_AUTOMATION_GUIDE.md | ✅ Complete | Main guide |
| ACCESSIBILITY_REF_SOLUTION.md | ✅ Complete | @ref selectors |
| NO_PLAYWRIGHT_FIX.md | ✅ Complete | Dependency-free |
| BROWSER_FORM_INSPECTION_SETUP.md | ✅ Complete | Setup guide |
| IMPLEMENTATION_SUMMARY.md | ✅ Complete | Technical overview |

### Integration
| Document | Status | Purpose |
|----------|--------|---------|
| INTEGRATIONS.md | ✅ Complete | External app connections |
| README.md | ✅ Updated | Project overview |

---

## 🎉 Everything is Up to Date!

All documentation is complete, current, and ready to use. Start with the quick reference guides and dive deeper as needed.

**Happy coding! 🚀**
