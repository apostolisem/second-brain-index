# Mobile snapshot format (version 1)

Second Brain Hub and ChatShelf each write a read-only snapshot of what they
show into one cloud-synced folder. The iPhone app reads that folder, keeps a
copy on the phone, and never writes to it. Neither desktop app reads the other's
snapshot; they keep using `folders.json` for that.

This file is the contract between the three apps. ChatShelf's copy of the rules
is this file; its README points here.

## Where

One folder, set in each app:

| App | Setting | Default |
|---|---|---|
| Second Brain Hub | `MOBILE_SNAPSHOT_DIR` in `.env` | unset: no snapshot is written |
| ChatShelf | Settings ▸ Phone (stored in `UserDefaults` as `mobileSnapshotDir`) | unset: no snapshot is written |

The intended folder is in iCloud Drive, for example
`~/Library/Mobile Documents/com~apple~CloudDocs/sb_mobile/`. The
iPhone app asks for that folder once (Files folder picker) and keeps access to it.

Files in the folder:

| File | Written by |
|---|---|
| `sbh.json` | Second Brain Hub, after every completed scan (where it writes `Topics_export.json`) and after any change to bookmarks, tags, pins or own locations |
| `chatshelf.json` | ChatShelf, when it rewrites `folders.json` (a moment after folders or chats change) |

## Rules for both writers

- UTF-8 JSON, keys sorted, dates in ISO 8601 UTC (`2026-12-14T22:30:00Z`).
- Written atomically (temporary file + rename), and **only when the content
  changed**, so iCloud is not re-uploading an identical file on every refresh.
  `generatedAt` therefore records when the content last changed, not the last
  check.
- Every file starts with `format` (this document's version, `1`), `app`, `appVersion`
  (`""` when the build doesn't know it) and `generatedAt`. A reader that meets a higher `format` shows the data it
  understands and says the Mac app is newer.
- New optional keys may be added without changing `format`. Removing or
  changing the meaning of a key bumps it.
- No message text, transcripts, file contents, cookies, account emails or
  passwords. Titles, names and links only.
- Paths are shown, never opened, on the phone. They are written relative to
  their root, with the root's folder name first (`Home / 01 - Projects / P - Alpha`),
  the way Second Brain Hub displays them, so the home folder and user name are
  not in the file.

## `sbh.json`

```json
{
  "format": 1,
  "app": "SecondBrainHub",
  "appVersion": "1.0.8",
  "generatedAt": "2026-12-14T22:30:00Z",
  "hubs": [
    {"key": null, "name": "Second Brain"},
    {"key": "__hub__::P - Alpha", "name": "P - Alpha"}
  ],
  "topics": [
    {
      "name": "P - Alpha",
      "hub": null,
      "section": "Projects",
      "sectionUnknown": false,
      "inconsistent": false,
      "states": ["Projects"],
      "pinnedRank": 1,
      "standalone": false,
      "tags": ["client", "2026"],
      "locations": [
        {"source": "Filesystem", "section": "Projects", "path": "Home / 01 - Projects / P - Alpha"},
        {"source": "Obsidian", "section": "Projects", "path": "Vault / 01 - Projects / P - Alpha",
         "url": "obsidian://open?vault=Obsidian&file=01%20-%20Projects%2FP%20-%20Alpha%2FP%20-%20Alpha.md"},
        {"source": "OneNote", "section": "Projects", "path": "01 - Projects/P - Alpha",
         "url": "https://www.onenote.com/notebooks/..."}
      ],
      "ownLocations": [
        {"label": "Brief", "kind": "url", "target": "https://example.com/brief"},
        {"label": "", "kind": "file", "target": "Shared / Alpha"}
      ],
      "bookmarks": [
        {"name": "Spec", "title": "Alpha spec", "url": "https://example.com/spec", "type": "web"}
      ],
      "chatshelfFolders": [
        {"id": "6F1C…", "name": "P - Alpha", "exact": true}
      ]
    }
  ]
}
```

| Key | Meaning |
|---|---|
| `hubs[].key` | `null` for the main hub, the sub-hub's project key otherwise. `topics[].hub` refers to it. |
| `section` | `Projects`, `Areas`, `Resources`, `Archive` or `Others` (the topic's `display_state`). |
| `sectionUnknown` | Shown in Projects only as a default (list entry with no section or prefix). |
| `inconsistent` / `states` | Found in more than one PARA state, and which. |
| `pinnedRank` | Lower first, from 1; `null` when not pinned. |
| `standalone` | A links-only topic kept in the database. |
| `locations[]` | Discovered locations, one per place. `source` is `Filesystem` (Others-section folders included), `Obsidian`, `OneNote`, `Outlook` or `PLM`. `url` is present when the phone can open it: for Obsidian a link that opens the folder's note in its vault, the same note a click on the Mac opens (Obsidian has no link to a folder; a folder without notes opens the vault), the direct link (or else the source's base URL) for OneNote, Outlook and PLM. Filesystem locations have no `url`. |
| `ownLocations[]` | Locations you added. `kind` is `url`, `file` or `chatshelf`. A `file` target is shortened to its parent folder's name and its own (`Shared / Alpha`). |
| `bookmarks[]` | The topic's bookmarks, minus those used as a location's direct link (as the desktop's Bookmarks list shows them). |
| `chatshelfFolders[]` | ChatShelf folders shown under the topic. `id` matches `chatshelf.json` `folders[].id`; `exact` is false for a near-miss name. |

### Scope

The snapshot is for personal data only. Every source the hub is configured
with goes in, so a hub that should reach the phone must not be set up with
employer folders, lists or links.

## `chatshelf.json`

```json
{
  "format": 1,
  "app": "ChatShelf",
  "appVersion": "…",
  "generatedAt": "2026-12-14T22:30:00Z",
  "folders": [
    {"id": "6F1C…", "name": "P - Alpha", "pinned": true, "chats": 12,
     "lastActivity": "2026-12-12T09:00:00Z"}
  ],
  "chats": [
    {"key": "chatgpt:abc123", "source": "chatgpt", "title": "Alpha pricing",
     "updated": "2026-12-12T09:00:00Z", "folder": "6F1C…",
     "url": "https://chatgpt.com/c/abc123", "archived": false},
    {"key": "claudeCode:9d2e…", "source": "claudeCode", "title": "Fix the build",
     "updated": "2026-12-10T17:20:00Z", "folder": null, "url": null,
     "project": "alpha-repo"}
  ]
}
```

| Key | Meaning |
|---|---|
| `folders[]` | Every folder, the same set and ids as `folders.json`: pinned folders first in the desktop's pin order, then A–Z. `lastActivity` is `null` for a folder whose chats have no date. |
| `chats[].key` | `<source>:<id>`, as ChatShelf keys it. |
| `chats[].source` | `claudeCode`, `codex`, `claudeWeb`, `claudeArtifact`, `chatgpt`, `perplexity` or `gemini`. |
| `chats[].updated` | Last activity, `null` when unknown. |
| `chats[].folder` | The folder id it is filed in, or `null`. |
| `chats[].url` | Its web address, opened in the matching iPhone app or Safari. `null` for Claude Code and Codex sessions that only exist in files on the Mac (Claude Code threads on claude.ai have one); the phone marks those "On your Mac". |
| `chats[].project` | Claude Code / Codex sessions on the Mac only: the session's working-folder name. Left out otherwise. |
| `chats[].archived` | `true` when archived on the site (ChatGPT); left out otherwise. |

All chats are included, filed or not, newest first, so the phone can search every title.
Gemini account emails are not written.

## What the phone does with it

- Reads both files when it opens and when iCloud says they changed, and keeps
  the last good copy, so it works offline and when the Mac is off.
- Shows each file's `generatedAt` as "Updated 22:30 from your Mac".
- Opens `url`s; shows paths as text with a Copy button.
- Missing file: the matching screens say which Mac app to turn the snapshot on in.
