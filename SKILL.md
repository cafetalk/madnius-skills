---
name: bookmark-atlas
description: Organize someone's Chrome bookmarks into an archive page and trim the bookmark bar to what they still use. Use when the user says things like "整理我的书签", "更新书签", "tidy my bookmarks".
---

# bookmark-atlas, the part an agent does

The scripts handle reading Chrome, probing URLs, building the page and writing back through the extension. You do the judgment: the taxonomy, the classification, the diagnosis, and walking the user through the round. Read `README.md` for the commands and the data directory layout.

## Rules that are not negotiable

- Never write bookmarks by editing Chrome's `Bookmarks` file or through AppleScript. Only the `chrome-apply` extension writes. The user loads it and presses the button; you do not.
- Nothing is removed from Chrome until the user has seen the plan and said yes. State how many bookmarks leave Chrome.
- The data directory is private. Do not send its contents anywhere and do not push it unless the user asks; if they do, it goes to a private repository.
- After the extension runs, verify by reading the live `Bookmarks` file against `chrome-apply/plan.js`, then run `sync.py` again.

## First round for a new user

1. Run `python3 sync.py --check`. Without `my_rules.py` everything lands in one catch-all category. That is expected.
2. Read `library.json` and design a taxonomy from what is actually there: at most 8 top-level categories with ids `A` to `H`, sub-categories `A1`, `A2`, and so on. Let the user's own folders and the shape of the data lead. Do not copy another person's taxonomy.
3. Write `my_rules.py` in the data directory. It may define any of:
   - `BRAND`: the fixed name on the page.
   - `CATS`: `{'A': ('name', {'A1': 'sub name', ...}), ...}`.
   - `classify(r)`: returns a sub-category id for `r = {path, name, url, added}`; `path` is the original folder with roots written as `BAR`, `OTHER`, `MOBILE`.
   - `TAG`: one line per top-level category. `ERAS`: `[[label, 'YYYY-MM', 'YYYY-MM'], ...]` bands on the star map.
   - `default_keep(u, e)`: first guess at what stays in Chrome.
   - `INTRA_SUFFIX`: extra host suffixes that mean intranet.
   - `PUBLIC_DROP_CATS`, `PUBLIC_DROP_HOSTS`: what the public page leaves out.
4. Rules will not get everything right. Fix individual entries with a patch file: `{"cat": {"<url>": "<sub id>"}}` through `sync.py --patch`. Patched entries are marked manual and rules no longer touch them.
5. Write `guide.json` (see below), run `sync.py --build`, show the page.

## Every round

1. `python3 sync.py --check`, then review the newly added entries' categories.
2. Rewrite `guide.json` from this round's numbers.
3. Let the user decide on the page, collect the decisions (the exported file, usually in Downloads), `sync.py --patch`.
4. `python3 chrome_apply.py --write -v`, show the tree and the count leaving Chrome, wait for a yes.
5. The user opens the extension page and presses the button. Verify, then `sync.py`.

Things worth pointing out to the user each round: kept bookmarks they have not opened since the previous round, and newly dead links.

## guide.json

```json
{"date": "YYYY-MM-DD", "title": "...", "tagline": "...", "verdict": "...",
 "findings": [{"t": "...", "d": "..."}], "rules": [{"t": "...", "d": "..."}]}
```

Every number in it must come from the data of this round; recompute, do not carry over. `title` and `tagline` should sound like the owner, not like a statistic. Offer a few versions and let them pick before changing the page.

The diagnosis describes the whole library, work included, so the public page does not show it. If the user wants one there, write `guide.public.json` from the public subset only.

## Public page

`python3 sync.py --public` writes `public/index.html`. Before it goes anywhere, check what is in it: search the output for employer names, the user's own account names, internal hostnames, and credential-looking query parameters, and tell the user what you found.
