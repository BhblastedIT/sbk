# Changelog

All notable changes to SBK are listed here. After you pull a new version, rebuild
and reinstall the SecondBrain app so you are running the new code. Your own data
and settings are kept.

## 0.2.0 — 2026-11-28

Navigation and Settings overhaul of the SecondBrain app.

- New **Data** section that groups the six data-engine pages (Overview, Sources,
  Pipeline, Run, Rules, Cost and API key) into tabs, so the sidebar is shorter.
  The pages themselves are unchanged.
- A single **Settings** window with six tabs (General, with a Language picker,
  Alerts, Tasks, Inspiration, Permissions, Advanced). Open it with the system
  Settings shortcut or from the button at the bottom of the sidebar.
- **Tools** is now **Mac status**, monitoring only (memory, disk, automations);
  the preferences that used to live there moved into Settings.
- Keyboard shortcuts are now bound to the section, not to its position, so
  reordering the sidebar no longer moves them.

### How to update your copy
1. `git pull` this repository.
2. Rebuild and reinstall the SecondBrain app (see the app build notes under
   `tools/secondbrain/app`).
3. Restart the app. It picks up the new navigation and Settings on next launch.

## 0.1.0 — 2026-11-25

First open-source release.
