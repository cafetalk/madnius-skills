---
name: chrome-bookmark-atlas
description: "Turn years of Chrome bookmarks into an archive page (graph, star map, dead-link check, a diagnosis) and trim the bookmark bar to what is still used. Use for: 整理书签, 更新书签, 清理收藏夹, tidy my bookmarks, clean up Chrome bookmarks."
license: MIT
---

# chrome-bookmark-atlas

Works in any coding agent that can run commands (Claude Code, Codex, DeepSeek Harness, Cursor, ...). All commands below are run from this skill's directory; the scripts are in `scripts/`, the page template in `assets/`, the Chrome extension in `chrome-apply/`. The user's data never lives here: it is in `~/chrome-bookmark-atlas-data` unless `--data DIR` or `$BOOKMARK_ATLAS_DATA` says otherwise.

Before the first run, show the user `python3 scripts/sync.py --preflight`: it lists what will be read and written and touches nothing.

The scripts handle reading Chrome, probing URLs, building the page and writing back through the extension. You do the judgment: the taxonomy, the classification, the diagnosis, and walking the user through the round. `README.md` next to this file has the full command list and the data directory layout.

## Rules that are not negotiable

- Never write bookmarks by editing Chrome's `Bookmarks` file or through AppleScript. Only the `chrome-apply` extension writes. The user loads it and presses the button; you do not.
- Nothing is removed from Chrome until the user has seen the plan and said yes. State how many bookmarks leave Chrome.
- The data directory is private. Do not send its contents anywhere and do not push it unless the user asks; if they do, it goes to a private repository.
- After the extension runs, verify by reading the live `Bookmarks` file against `chrome-apply/plan.js` in the data directory, then run `scripts/sync.py` again.

## First round for a new user

1. Run `python3 scripts/sync.py --check`. Everything lands in one catch-all category. That is expected.
2. Run `python3 scripts/sync.py --build --ai-export` and read `ai-request.md` in the data directory. It is the whole library in a compact form, one bookmark per line, with intranet entries reduced to their folder and credential parameters removed. It also states the JSON you are to produce.
3. Design the taxonomy from what is actually there: at most 8 top-level categories with ids `A` to `H`, sub-categories `A1`, `A2`, and so on. Let the user's own folders and the shape of the data lead. Do not copy another person's taxonomy.
4. Write your answer as JSON files in the data directory (split it over several files if it is long) and run `python3 scripts/sync.py --build --ai-import FILE [FILE ...]`. It reports how many bookmarks are still without a category; keep going until that is 0.
5. Show the page. Offer a few versions of `title` and `tagline` and let the user pick.

The taxonomy ends up in `taxonomy.json`, plain data. From then on a new bookmark takes the category of its neighbours (same folder, then same site); correct the ones that land wrong with a patch: `{"cat": {"<url>": "<sub id>"}}` through `scripts/sync.py --patch`.

`taxonomy.json` may also carry `brand` (the fixed name on the page), `eras` (`[[label, 'YYYY-MM', 'YYYY-MM'], ...]`, bands on the star map) and `public_drop_cats` (top-level ids the public page leaves out).

A user who wants keyword rules, their own keep defaults, or host patterns to hide from the public page can write `my_rules.py` in the data directory by hand (`classify(r)`, `default_keep(u, e)`, `INTRA_SUFFIX`, `PUBLIC_DROP_HOSTS`). It is optional and it is code the tool will execute, so do not generate it unasked.

## Every round

1. `python3 scripts/sync.py --check`, then review the newly added entries' categories.
2. Rewrite `guide.json` from this round's numbers.
3. Let the user decide on the page, collect the decisions (the exported file, usually in Downloads), `scripts/sync.py --patch`.
4. `python3 scripts/chrome_apply.py --write -v`, show the tree and the count leaving Chrome, wait for a yes. It puts the extension, with this round's plan, in `chrome-apply/` inside the data directory.
5. The user opens the extension page and presses the button (first time: `chrome://extensions`, developer mode, load unpacked, pick `chrome-apply` in the data directory). Verify, then `scripts/sync.py`.

Things worth pointing out to the user each round: kept bookmarks they have not opened since the previous round, and newly dead links.

## guide.json

```json
{"date": "YYYY-MM-DD", "title": "...", "tagline": "...", "verdict": "...",
 "findings": [{"t": "...", "d": "..."}], "rules": [{"t": "...", "d": "..."}]}
```

Every number in it must come from the data of this round; recompute, do not carry over. `title` and `tagline` should sound like the owner, not like a statistic. Offer a few versions and let them pick before changing the page.

The diagnosis describes the whole library, work included, so the public page does not show it. If the user wants one there, write `guide.public.json` from the public subset only.

## Public page

`python3 scripts/sync.py --public` writes `public/index.html`. Before it goes anywhere, check what is in it: search the output for employer names, the user's own account names, internal hostnames, and credential-looking query parameters, and tell the user what you found.
