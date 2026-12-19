# Browser Automation Documentation - Index

## 📖 Main Guide

**[BROWSER_AUTOMATION_GUIDE.md](BROWSER_AUTOMATION_GUIDE.md)** - **START HERE**
- Complete usage guide
- Tool reference
- Examples and workflows
- Best practices
- Troubleshooting

## 🚀 Quick References

**[NO_PLAYWRIGHT_FIX.md](NO_PLAYWRIGHT_FIX.md)** - No dependencies needed
- How it works without Playwright
- What changed and why
- Quick test instructions

**[ACCESSIBILITY_REF_SOLUTION.md](ACCESSIBILITY_REF_SOLUTION.md)** - Modern forms
- Why @refs are needed
- CSS vs @ref selectors
- Quick reference table

**[BROWSER_FORM_INSPECTION_SETUP.md](BROWSER_FORM_INSPECTION_SETUP.md)** - Setup guide
- Installation steps
- Two inspection approaches
- When to use each

**[IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md)** - What was built
- Technical overview
- Files modified
- Key features added

## 📚 Other Documentation

**[README.md](README.md)** - Project overview
- Quick start
- Feature highlights
- Links to detailed docs

**[INTEGRATIONS.md](INTEGRATIONS.md)** - External app integrations & move guide
- How Gemini Live (CLI mode) and Pi AI agent connect to `Gemini_CLI`
- Usage-count tracking in `model_prefs.json`
- What breaks and what to update if project folders are moved

**[recent.md](recent.md)** / **[Recentfixes.md](Recentfixes.md)** - Change history
- Recent updates
- Bug fixes
- New features

## 🎯 Quick Start

```bash
# 1. Install agent-browser
npm install -g agent-browser

# 2. Test it
agent-browser --version

# 3. Use it in Gemini CLI
agent-browser open --headed "https://example.com/form" fill using @profile.md
```

## ❓ Common Questions

### "Which document should I read?"

**Just getting started?** → [BROWSER_AUTOMATION_GUIDE.md](BROWSER_AUTOMATION_GUIDE.md)

**Form not filling correctly?** → [ACCESSIBILITY_REF_SOLUTION.md](ACCESSIBILITY_REF_SOLUTION.md)

**Setup issues?** → [BROWSER_FORM_INSPECTION_SETUP.md](BROWSER_FORM_INSPECTION_SETUP.md)

**Want technical details?** → [IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md)

### "Do I need Playwright?"

**No!** See [NO_PLAYWRIGHT_FIX.md](NO_PLAYWRIGHT_FIX.md)

### "My form has no name attributes. What do I do?"

Use `@ref` selectors! See [ACCESSIBILITY_REF_SOLUTION.md](ACCESSIBILITY_REF_SOLUTION.md)

### "How does this compare to T3-Code?"

Same capabilities - both use inspect-first, both support @refs, both handle Unicode. See [BROWSER_AUTOMATION_GUIDE.md](BROWSER_AUTOMATION_GUIDE.md) comparison section.

## 🔧 Tools Reference

| Tool | Purpose | When to Use |
|------|---------|-------------|
| `check_agent_browser()` | Check availability | Always first |
| `browser_open(url)` | Open browser | Start automation |
| `browser_inspect_form()` | Get HTML fields | Standard forms |
| `browser_snapshot()` | Get @refs | Modern forms |
| `browser_type(sel, text)` | Fill input | Any field |
| `browser_click(selector)` | Click element | Buttons, links |
| `browser_select(sel, val)` | Dropdown | Select fields |

## 📝 Documentation Status

| Document | Status | Last Updated |
|----------|--------|--------------|
| BROWSER_AUTOMATION_GUIDE.md | ✅ Complete | 2026-12-15 |
| ACCESSIBILITY_REF_SOLUTION.md | ✅ Complete | 2026-12-15 |
| NO_PLAYWRIGHT_FIX.md | ✅ Complete | 2026-12-15 |
| BROWSER_FORM_INSPECTION_SETUP.md | ✅ Complete | 2026-12-15 |
| IMPLEMENTATION_SUMMARY.md | ✅ Complete | 2026-12-15 |
| README.md | ✅ Updated | 2026-12-15 |

## 🎉 You're Ready!

All documentation is complete and up-to-date. Start with [BROWSER_AUTOMATION_GUIDE.md](BROWSER_AUTOMATION_GUIDE.md) and you'll have everything you need.

**Happy automating! 🚀**
