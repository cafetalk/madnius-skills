#!/usr/bin/env python3
"""Turn the keep list in library.json into the plan the chrome-apply extension executes.

Chrome's own bookmarks API is the only write path that is safe with bookmark sync on:
editing the Bookmarks file gets merged back from the server, and AppleScript `make` crashed Chrome (2026-12-23).
"""
import json, os, shutil, sys
import classify as C

D = C.data_dir(next((sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == '--data'), None))
RULES = C.load_rules(D)


def plan(lib):
    E = lib['entries']
    kept = [(u, e) for u, e in E.items() if e.get('keep')]
    kept.sort(key=lambda x: x[1].get('seq') or 10 ** 6)  # stable: entries without a Chrome position keep library order, after the rest
    on_bar = lambda e: e.get('bar', e['folders'][0] == '书签栏')
    theme = lambda e: RULES.CATS[e['cat'][0]][0]

    def place(e):
        if e.get('place') is not None: return e['place'] or theme(e)
        f = e['folders'][0]
        return f[4:] if f.startswith('书签栏/') else theme(e)

    item = lambda u, e: dict(t=e['title'] or u, u=u)
    bar = sorted([(u, e) for u, e in kept if on_bar(e)], key=lambda x: x[1].get('bar_order') or 10 ** 6)
    order = list(lib.get('folder_order') or [])
    groups = {}
    for u, e in kept:
        if on_bar(e): continue
        f = place(e)
        if f not in order: order.append(f)
        groups.setdefault(f, []).append(item(u, e))
    folders = [dict(path=f, items=groups.get(f, [])) for f in order]
    # `known` lets the extension refuse to run when Chrome holds a bookmark the library has never seen (saved after the last sync).
    return dict(bar=[item(u, e) for u, e in bar], folders=folders, total=len(kept), library_total=len(E),
                round=lib.get('round', ''), known=sorted(E))


def main():
    lib = json.load(open(D + '/library.json'))
    p = plan(lib)
    print(f"bookmark bar after cleanup: {p['total']} kept, {p['library_total']} in the library")
    for i in p['bar']: print('  ·', i['t'][:60])
    for f in p['folders']:
        print(f"  > {f['path']}  ({len(f['items'])})")
        if '-v' in sys.argv:
            for i in f['items']: print('      ·', i['t'][:60])
    if '--write' in sys.argv:
        # The extension is loaded from the data directory, not from the skill: its path must survive a skill update or reinstall.
        ext = D + '/chrome-apply'
        shutil.copytree(C.SKILL + '/chrome-apply', ext, dirs_exist_ok=True)
        open(ext + '/plan.js', 'w').write('const PLAN = ' + json.dumps(p, ensure_ascii=False) + ';\n')
        print('extension with this plan is at', ext)


if __name__ == '__main__':
    main()
