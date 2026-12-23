#!/usr/bin/env python3
"""Bookmark atlas: library.json is the source of truth, index.html is a generated view.

  sync.py                 ingest Chrome bookmarks, merge into library.json, rebuild index.html
  sync.py --check         also re-probe every URL and append status changes
  sync.py --patch FILE    merge a patch exported from the page (keep flags), then rebuild
  sync.py --build         rebuild index.html only

Entries are keyed by URL (Chrome ids change on re-import). Nothing is ever deleted from the
library: a bookmark that disappears from Chrome is marked in_chrome=false and stays archived.
"""
import argparse, collections, concurrent.futures as cf, datetime, hashlib, json, os, re, shutil, socket, sqlite3, subprocess, sys, tempfile
from urllib.parse import urlparse
import classify as C

D = C.data_dir(next((sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == '--data'), None))  # the owner's data, never inside the tool
RULES = C.load_rules(D)
LIB, GUIDE = D + '/library.json', D + '/guide.json'
CHROME = os.path.expanduser({'darwin': '~/Library/Application Support/Google/Chrome', 'win32': '~/AppData/Local/Google/Chrome/User Data'}
                            .get(sys.platform, '~/.config/google-chrome') + '/' + os.environ.get('BOOKMARK_ATLAS_PROFILE', 'Default'))
TODAY = datetime.date.today().isoformat()
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
ZW = re.compile('[\u200b-\u200f\u2060-\u2064\u202a-\u202e\ufeff\u00ad]')
LOGIN = re.compile(r'login|signin|sign-in|passport|/sso|/auth|accounts\.google|oauth', re.I)
ROOTS = {'bookmark_bar': '书签栏', 'other': '其他书签', 'synced': '手机书签'}


def chrome_time(v):
    v = int(v or 0)
    return (datetime.datetime(1601, 1, 1) + datetime.timedelta(microseconds=v)).strftime('%Y-%m-%d') if v else ''


def reg(h):
    p = (h or '').split('.')
    if len(p) >= 3 and p[-2] in ('com', 'net', 'org', 'gov', 'edu', 'co') and len(p[-1]) == 2: return '.'.join(p[-3:])
    return '.'.join(p[-2:])


def load_lib():
    if os.path.exists(LIB): return json.load(open(LIB))
    return {'version': 1, 'created': TODAY, 'updated': TODAY, 'entries': {}}


def save_lib(lib):
    lib['updated'] = TODAY
    tmp = LIB + '.tmp'
    json.dump(lib, open(tmp, 'w'), ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, LIB)


# ---------- ingest ----------
def read_chrome(path):
    d = json.load(open(path))
    out = []
    def walk(node, trail):
        if node.get('type') == 'url':
            out.append(dict(id=node['id'], url=node['url'], name=node.get('name', ''), folder='/'.join(trail),
                            added=chrome_time(node.get('date_added')), last_used=chrome_time(node.get('date_last_used'))))
        else:
            for c in node.get('children', []): walk(c, trail + [node.get('name', '')])
    for k, label in ROOTS.items():
        for c in d['roots'][k].get('children', []): walk(c, [label])
    return out


def read_history():
    src = CHROME + '/History'
    if not os.path.exists(src): return {}
    tmp = tempfile.mkdtemp()
    try:
        shutil.copy(src, tmp + '/H')
        db = sqlite3.connect(tmp + '/H')
        return {u: (c, chrome_time(t)) for u, c, t in db.execute('select url, visit_count, last_visit_time from urls where visit_count > 0')}
    except Exception as e:
        print('history unreadable:', e); return {}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def legacy_path(folder):
    return folder.replace('书签栏', 'BAR').replace('其他书签', 'OTHER').replace('手机书签', 'MOBILE')


VALID = {sid for _, subs in RULES.CATS.values() for sid in subs}


def neighbour_cat(E, u, e):
    """Without rules, a new bookmark goes where most of its folder already is, else where its site is, else the first category."""
    votes = collections.Counter(o['cat'] for k, o in E.items() if k != u and o['cat'] in VALID and o['folders'][:1] == e['folders'][:1])
    if votes: return votes.most_common(1)[0][0]
    h = reg(urlparse(u).hostname or '')
    votes = collections.Counter(o['cat'] for k, o in E.items() if k != u and o['cat'] in VALID and reg(urlparse(k).hostname or '') == h)
    return votes.most_common(1)[0][0] if votes else VALID_ORDER[0]


VALID_ORDER = [sid for _, subs in RULES.CATS.values() for sid in subs]


def ingest(lib, path):
    E = lib['entries']
    seed_ov = json.load(open(D + '/seed/overrides.json')) if os.path.exists(D + '/seed/overrides.json') else {}
    hist = read_history()
    seen, new = set(), []
    for b in read_chrome(path):
        u = b['url']; seen.add(u)
        e = E.get(u)
        if e is None:
            e = E[u] = dict(title='', added=b['added'], first_seen=TODAY, folders=[], chrome_ids=[], saves=0, cat=None, cat_manual=False,
                            status=None, status_note='', checked='', status_log=[], last_used='', visits=0, last_visit='',
                            keep=None, in_chrome=True, archived_at='', note='')
            new.append(u)
        title = ZW.sub('', b['name']).strip()
        if title: e['title'] = title
        if b['added'] and (not e['added'] or b['added'] < e['added']): e['added'] = b['added']
        if b['folder'] not in e['folders']: e['folders'].append(b['folder'])
        if b['id'] not in e['chrome_ids']: e['chrome_ids'].append(b['id'])
        e['last_used'] = max(e['last_used'], b['last_used'])
        e['in_chrome'], e['archived_at'] = True, ''
        if u in hist:
            e['visits'] = max(e['visits'], hist[u][0]); e['last_visit'] = max(e['last_visit'], hist[u][1])
        if not e['cat_manual']:
            ids = [i for i in e['chrome_ids'] if i in seed_ov]
            if ids: e['cat'], e['cat_manual'] = seed_ov[ids[0]], True
            elif RULES.classify: e['cat'] = RULES.classify(dict(id='', path=legacy_path(e['folders'][0]), name=e['title'], url=u, added=e['added']))
            elif e['cat'] not in VALID: e['cat'] = neighbour_cat(E, u, e)
    # Chrome is the truth for where a bookmark sits when a round starts; the page then edits on top of it.
    d = json.load(open(path))['roots']['bookmark_bar']
    order, pos = [], {}
    def walk(node, trail):
        for c in node.get('children', []):
            if c.get('type') == 'url': pos.setdefault(c['url'], ('/'.join(trail), len(pos) + 1))
            else:
                kids = c.get('children', [])
                if not kids or any(k.get('type') == 'url' for k in kids): order.append('/'.join(trail + [c.get('name', '')]))  # a pure parent comes along with its children
                walk(c, trail + [c.get('name', '')])
    walk(d, [])
    lib['folder_order'] = order
    for u in seen:
        f, n = pos.get(u, ('', 0))
        E[u]['bar'] = u in pos and f == ''
        E[u]['bar_order'] = n if E[u]['bar'] else 0
        E[u]['place'] = f
        E[u]['seq'] = n  # order inside its folder
    for u, e in E.items():
        e['saves'] = len(e['chrome_ids'])
        if u not in seen and e['in_chrome']:
            e['in_chrome'], e['archived_at'] = False, TODAY
    return new


# ---------- status ----------
def curl(u, extra=()):
    try:
        p = subprocess.run(['curl', '-sS', '-L', '-k', '-o', '/dev/null', '--max-time', '25', '--connect-timeout', '10', '-A', UA,
                            '-w', '%{http_code}\t%{url_effective}', *extra, u], capture_output=True, text=True, timeout=40)
        out = (p.stdout or '\t').split('\t')
        return dict(code=out[0], final=out[1] if len(out) > 1 else '', exit=p.returncode)
    except Exception:
        return dict(code='000', final='', exit=-1)


def probe(u):
    r = curl(u)
    if r['exit'] != 0 or r['code'] == '000':
        for extra in (('--noproxy', '*'), ()):
            r2 = curl(u, extra)
            if r2['exit'] == 0 and r2['code'] != '000': return r2
        try: socket.gethostbyname(urlparse(u).hostname)
        except Exception: r['nodns'] = True
    return r


def judge(u, s):
    """Map a probe result to (status, note)."""
    if not u.startswith('http'): return 'intranet', '本机文件'
    if C.is_intranet(u): return 'intranet', '内网地址，外部无法访问'
    if not s: return 'unsure', '未检测'
    code, ex = s['code'], s['exit']
    if ex != 0 or code == '000':
        if ex == 6 or s.get('nodns'): return 'dead', '域名已不存在'
        if ex == 28: return 'dead', '服务器不再响应（超时）'
        if ex == 47: return 'gated', '站点在，反复重定向，多半要登录'
        return 'unsure', '脚本连不上（连接被重置），浏览器里也许还能开'
    c = int(code) if code.isdigit() else 0
    if 200 <= c < 300:
        fin = s.get('final') or u
        a, b = urlparse(u), urlparse(fin)
        if LOGIN.search(fin) and not LOGIN.search(u): return 'gated', '站点在，需登录'
        if reg(a.hostname) != reg(b.hostname): return 'moved', '已跳转到 ' + (b.hostname or '')
        if len(a.path) > 1 and b.path in ('', '/') and not b.query: return 'moved', '原页面没了，跳回首页'
        return 'ok', '可访问'
    if c in (400, 401, 403, 405, 412, 429, 777): return 'gated', f'站点在，需登录或拦截了自动访问（{c}）'
    if c in (404, 410): return 'dead', f'页面已不存在（{c}）'
    if c >= 500: return 'dead', f'服务器报错（{c}）'
    return 'gated', f'状态不明（{c}）'


def set_status(e, st, note, day):
    if e['status'] != st: e['status_log'].append(dict(d=day, s=st, note=note))
    e['status'], e['status_note'], e['checked'] = st, note, day


def seed_status(lib):
    """First run only: reuse the probe results collected on 2026-12-23."""
    p = D + '/seed/status2.json'
    if not os.path.exists(p): return
    raw, dns = json.load(open(p)), json.load(open(D + '/seed/dns.json'))
    for u, e in lib['entries'].items():
        if e['status']: continue
        s = raw.get(u)
        if s and s['exit'] != 0 and dns.get(urlparse(u).hostname, 1) is None: s['nodns'] = True
        set_status(e, *judge(u, s), '2026-12-23')


def check(lib, only=None):
    E = lib['entries']
    todo = [u for u in (only or E) if u.startswith('http') and not C.is_intranet(u)]
    print(f'probing {len(todo)} urls', flush=True)
    with cf.ThreadPoolExecutor(16) as ex:
        for n, (u, r) in enumerate(zip(todo, ex.map(probe, todo))):
            set_status(E[u], *judge(u, r), TODAY)
            if n % 200 == 0: print(' ', n, flush=True)
    for u in (only or E):
        if u not in todo: set_status(E[u], *judge(u, None), TODAY)


# ---------- keep ----------
def default_keep(u, e):
    """First guess for a bookmark nobody has decided on yet; the owner's rules may replace it."""
    if RULES.default_keep: return RULES.default_keep(u, e)
    if e['status'] == 'dead': return False
    ago = lambda days: (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    return e['last_used'] >= ago(365) or e['last_visit'] >= ago(365) or e['visits'] >= 5 or e['added'] >= ago(90)


def apply_patch(lib, path):
    p = json.load(open(path)); n = 0
    for u, k in p.get('keep', {}).items():
        if u in lib['entries']: lib['entries'][u]['keep'] = bool(k); n += 1
    print('patched keep flags:', n)
    valid = {sid for _, subs in RULES.CATS.values() for sid in subs}
    m = 0
    for u, c in p.get('cat', {}).items():
        if u in lib['entries'] and c in valid:
            lib['entries'][u]['cat'] = c; lib['entries'][u]['cat_manual'] = True; m += 1
    print('patched categories:', m)
    for u, f in p.get('folder', {}).items():  # which Chrome folder a kept bookmark stays in
        if u in lib['entries']: lib['entries'][u]['place'] = f
    if 'folders' in p: lib['folder_order'] = p['folders']  # folder order on the bar, including ones created empty
    if 'bar' in p:  # placement: straight on the bookmark bar instead of inside a theme folder
        bar = {u: n + 1 for n, u in enumerate(p['bar'])}
        for u, e in lib['entries'].items(): e['bar'] = u in bar; e['bar_order'] = bar.get(u, 0)
        print('on the bar itself:', len(bar))


# ---------- handing the judgment to an AI, any AI ----------
AI_PROMPT = '''# 请帮我整理浏览器书签

下面是我的全部书签，每行一条：`编号 | 收藏年份 | 原文件夹 | 是否用过 | 标题 | 网址`。标着 [内网] 的是公司内部地址，只给了文件夹，按文件夹判断即可。

请做三件事，只回复一个 JSON，不要任何别的文字：

1. **设计分类**：按这些书签实际的内容设计，最多 8 个大类，编号必须是 A 到 H；每个大类下若干小类，编号是大类字母加数字（A1、A2…）。每个大类配一句俏皮的短评 `tag`。
2. **逐条归类**：每一条书签都要归到一个小类，一条都不能漏。
3. **写诊断**：根据收藏年份和「是否用过」，写一段对这个收藏夹的诊断。口吻要短、俏皮、自嘲，不要念数字当标题；正文里引用的数字必须是你从下面的数据里数出来的。

JSON 格式：

```json
{
  "cats": {"A": {"name": "大类名", "tag": "一句短评", "subs": {"A1": "小类名", "A2": "小类名"}}},
  "assign": {"A1": ["编号", "编号"], "A2": ["编号"]},
  "guide": {"title": "页面大标题", "tagline": "副标题", "verdict": "一段总评",
            "findings": [{"t": "发现的标题", "d": "一两句说明"}],
            "rules": [{"t": "建议的标题", "d": "一两句说明"}]}
}
```

如果一次写不完，先给 `cats` 和前一半 `assign`，我说「继续」后再给剩下的 `assign` 和 `guide`，每次都是一个完整的 JSON。

## 书签

'''


def ai_ids(E):
    n = 6
    while len({hashlib.sha1(u.encode()).hexdigest()[:n] for u in E}) < len(E): n += 1
    return {hashlib.sha1(u.encode()).hexdigest()[:n]: u for u in E}


def ai_export(lib):
    """One file a person can hand to any chat AI. Intranet entries go without title or URL, the rest without credential parameters."""
    E = lib['entries']; rows = []
    for i, u in ai_ids(E).items():
        e = E[u]; folder = e['folders'][0]; used = '用过' if e['last_used'] or e['visits'] else '没用过'
        if C.is_intranet(u): rows.append(f"{i} | {e['added'][:4]} | {folder} | {used} | [内网] | -")
        else: rows.append(f"{i} | {e['added'][:4]} | {folder} | {used} | {e['title'][:60].replace('|', '/')} | {scrub(u)[:110]}")
    open(D + '/ai-request.md', 'w').write(AI_PROMPT + '\n'.join(rows) + '\n')
    hidden = sum(1 for u in E if C.is_intranet(u))
    print(f'wrote {D}/ai-request.md: {len(rows)} bookmarks, {hidden} intranet ones without title or URL. It leaves this machine only if you upload it.')


def ai_import(lib, paths):
    """Merge what the AI sent back. Several files are fine: a long answer usually arrives in parts."""
    E, ids = lib['entries'], ai_ids(lib['entries'])
    tp = D + '/taxonomy.json'
    tax = json.load(open(tp)) if os.path.exists(tp) else {}
    assign, guide = {}, None
    for p in paths:
        raw = open(p).read()
        r = json.loads(raw[raw.index('{'):raw.rindex('}') + 1])  # tolerate a code fence or a sentence around the JSON
        if r.get('cats'):
            bad = [b for b, v in r['cats'].items() if b not in 'ABCDEFGH' or len(b) != 1 or any(not s.startswith(b) for s in v['subs'])]
            if bad: sys.exit(f'{p}: categories must be A to H with sub ids like A1; offending: {bad}')
            tax['cats'] = r['cats']
        for k, v in (r.get('assign') or {}).items():
            if isinstance(v, list): assign.update({i: k for i in v})   # {"A1": [ids]}
            else: assign[k] = v                                        # {"id": "A1"}
        guide = r.get('guide') or guide
    if not tax.get('cats'): sys.exit('no "cats" in the answer and no taxonomy.json yet')
    valid = {s for v in tax['cats'].values() for s in v['subs']}
    done = unknown_id = unknown_cat = 0
    for i, c in assign.items():
        if i not in ids: unknown_id += 1
        elif c not in valid: unknown_cat += 1
        else: E[ids[i]]['cat'], E[ids[i]]['cat_manual'] = c, True; done += 1
    json.dump(tax, open(tp, 'w'), ensure_ascii=False, indent=1)
    if guide and guide.get('verdict'):
        json.dump(dict(guide, date=TODAY), open(GUIDE, 'w'), ensure_ascii=False, indent=1)
    left = [u for u, e in E.items() if e['cat'] not in valid]
    print(f'categorised {done}; ignored {unknown_id} unknown ids and {unknown_cat} unknown categories; still without a category: {len(left)}')
    if left: print('  ask the AI to continue, or these fall into the first category:', *[E[u]['title'][:40] or u[:40] for u in left[:5]], sep='\n    ')
    globals().update(RULES=C.load_rules(D))
    globals().update(VALID={s for _, subs in RULES.CATS.values() for s in subs}, VALID_ORDER=[s for _, subs in RULES.CATS.values() for s in subs])


# ---------- build ----------
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')


SECRET = re.compile(r'token|key|secret|passw|auth|sig|session|code|ticket|access|sid$|^t$', re.I)


def scrub(u):
    """Drop the query parameters that can carry a credential, keep the ones that identify the page (?v=, ?id=)."""
    p = urlparse(u)
    q = '&'.join(kv for kv in p.query.split('&') if kv and not SECRET.search(kv.split('=')[0]))
    frag = '' if SECRET.search(p.fragment) else p.fragment
    return p._replace(query=q, fragment=frag).geturl()


def redact(data):
    """The version that may be shown to strangers: no work, no intranet, no query strings, no keep list."""
    drop_cats, drop_hosts = set(RULES.PUBLIC_DROP_CATS), RULES.PUBLIC_DROP_HOSTS
    out, seen, dropped = [], set(), collections.Counter()
    for i in data['items']:
        why = ('category' if i['c'][0] in drop_cats else 'intranet' if i['s'] == 'intranet' or C.is_intranet(i['u'])
               else 'work host or title' if drop_hosts and (drop_hosts.search(i['u']) or drop_hosts.search(i['t'])) else None)
        u = scrub(i['u'])
        if not why and u in seen: why = 'duplicate once scrubbed'
        if why: dropped[why] += 1; continue
        seen.add(u)
        out.append(dict(i, u=u, t=EMAIL.sub('…', i['t']), f='', k=0, b=0, o=0, p=None))
    cats = [c for c in data['cats'] if c['id'] not in drop_cats]
    # The diagnosis is written about the whole library and names work. A public one has to be written separately, or it is left out.
    g, pg = data['guide'] or {}, D + '/guide.public.json'
    guide = json.load(open(pg)) if os.path.exists(pg) else dict(title=g.get('title'), tagline=g.get('tagline'))
    return dict(data, public=True, guide=guide, items=out, cats=cats, eras=[], folder_order=[], total=sum(i['n'] for i in out),
                tags={k: v for k, v in data['tags'].items() if k not in drop_cats}), dropped


def build(lib, public=False):
    items = []
    for u, e in lib['entries'].items():
        h = urlparse(u).hostname or ''
        items.append(dict(u=u, t=e['title'] or (h + urlparse(u).path)[:60] or u[:60], h=h or '本机文件', d=reg(h) if h else '本机文件',
                          y=e['added'], c=e['cat'] if e['cat'] in VALID else VALID_ORDER[0], f=e['folders'][0], s=e['status'], sn=e['status_note'], n=e['saves'],
                          lu=e['last_used'], lv=e['last_visit'], vc=e['visits'], k=1 if e['keep'] else 0, ic=1 if e['in_chrome'] else 0,
                          b=1 if e.get('bar', e['folders'][0] == '书签栏') else 0, o=e.get('bar_order', 0), p=e.get('place')))
    items.sort(key=lambda i: i['y'])
    cats = [dict(id=b, name=bn, subs=[dict(id=s, name=sn) for s, sn in subs.items()]) for b, (bn, subs) in RULES.CATS.items()]
    guide = json.load(open(GUIDE)) if os.path.exists(GUIDE) else None
    data = dict(brand=RULES.BRAND, tags=RULES.TAG, eras=RULES.ERAS, round=lib.get('round', ''), folder_order=lib.get('folder_order'), items=items, cats=cats, total=sum(e['saves'] for e in lib['entries'].values()), today=TODAY,
                checked=max((e['checked'] for e in lib['entries'].values()), default=''), guide=guide)
    render = lambda d: open(C.SKILL + '/assets/template.html').read().replace('/*DATA*/', json.dumps(d, ensure_ascii=False).replace('</', '<\\/'))
    open(D + '/index.html', 'w').write(render(data))
    if public:
        os.makedirs(D + '/public', exist_ok=True)
        pub, dropped = redact(data)
        open(D + '/public/index.html', 'w').write(render(pub))
        print('built public/index.html:', len(pub['items']), 'entries; left out', dict(dropped))
    print('built index.html:', len(items), 'entries', dict(collections.Counter(i['s'] for i in items)), 'keep', sum(i['k'] for i in items))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true'); ap.add_argument('--build', action='store_true')
    ap.add_argument('--preflight', action='store_true', help='say what a run reads and writes, then stop')
    ap.add_argument('--ai-export', action='store_true', help='write ai-request.md, the file to hand to any chat AI');
    ap.add_argument('--ai-import', nargs='+', metavar='FILE', help='merge the JSON the AI sent back, then rebuild');
    ap.add_argument('--patch'); ap.add_argument('--public', action='store_true', help='also write public/index.html, the redacted page'); ap.add_argument('--data', help='data directory (default: $BOOKMARK_ATLAS_DATA or ../bookmark-atlas-data)'); ap.add_argument('--bookmarks', default=CHROME + '/Bookmarks')
    a = ap.parse_args()
    if a.preflight:
        n = lambda p: f"{p}  ({'found' if os.path.exists(p) else 'missing'})"
        print('reads :', n(a.bookmarks), '\n        ', n(CHROME + '/History'), '(copied to a temp file, visit counts only)')
        print('writes:', D, '(library.json, backups/, index.html; nothing outside this directory)')
        print('network: one request per bookmarked URL to see whether it still answers; nothing about you is sent anywhere')
        print('Chrome : never written by this script; only the chrome-apply extension changes bookmarks, when you press its button')
        return
    lib = load_lib()
    if not a.build:
        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')  # one file per run, a later run must never overwrite an earlier backup
        shutil.copy(a.bookmarks, f'{D}/backups/Bookmarks.{stamp}.json')
        lib['round'] = stamp
        new = ingest(lib, a.bookmarks)
        seed_status(lib)
        fresh = [u for u in new if not lib['entries'][u]['status'] or lib['entries'][u]['status_note'] == '未检测']
        if a.check: check(lib)
        elif fresh: check(lib, fresh)
        for u, e in lib['entries'].items():
            if e['keep'] is None: e['keep'] = default_keep(u, e)
        gone = [u for u, e in lib['entries'].items() if e['archived_at'] == TODAY]
        print(f'new: {len(new)}  archived today: {len(gone)}  total: {len(lib["entries"])}')
        for u in new[:40]: print('  +', lib['entries'][u]['cat'], lib['entries'][u]['title'][:50], '|', u[:60])
    if a.patch: apply_patch(lib, a.patch)
    if a.ai_import: ai_import(lib, a.ai_import)
    if a.ai_export: ai_export(lib)
    save_lib(lib)
    build(lib, a.public)


if __name__ == '__main__':
    main()
