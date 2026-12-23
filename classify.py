"""Generic half of classification: where the data lives, what counts as an intranet URL, and loading the owner's rules.

Everything personal (taxonomy, keyword rules, what to keep by default, what to hide from a public page) lives in
`my_rules.py` inside the data directory. Without that file the tool still runs with one catch-all category.
"""
import importlib.util, os, re
from urllib.parse import urlparse

TOOL = os.path.dirname(os.path.abspath(__file__))


def data_dir(arg=None):
    """--data, then $BOOKMARK_ATLAS_DATA, then a sibling `bookmark-atlas-data`, then ~/bookmark-atlas-data."""
    sib = os.path.join(os.path.dirname(TOOL), 'bookmark-atlas-data')
    d = arg or os.environ.get('BOOKMARK_ATLAS_DATA') or (sib if os.path.isdir(sib) else os.path.expanduser('~/bookmark-atlas-data'))
    os.makedirs(os.path.join(d, 'backups'), exist_ok=True)
    return os.path.abspath(d)


PRIVATE = re.compile(r'^(10\.|172\.(1[6-9]|2\d|3[01])\.|192\.168\.|127\.|localhost|www\.localhost\.com)')
INTRA_SUFFIX = ['.local']  # the owner's rules may extend this


def host(u):
    try:
        return (urlparse(u).hostname or '').lower()
    except Exception:
        return ''


def is_intranet(u):
    h = host(u)
    if not u.startswith('http'): return True
    if PRIVATE.match(h) or re.match(r'^\d+\.\d+\.\d+\.\d+$', h): return True
    if '.' not in h: return True
    return h.endswith(tuple(INTRA_SUFFIX))


class Default:
    BRAND = '我的互联网记忆'
    CATS = {'A': ('未分类', {'A1': '未分类'})}
    TAG, ERAS = {}, []
    PUBLIC_DROP_CATS, PUBLIC_DROP_HOSTS = [], None
    classify = None       # None: a new bookmark takes the category of its neighbours (same folder, then same site)
    default_keep = None


def load_rules(d):
    """Defaults, then taxonomy.json (plain data, what any AI can hand back), then my_rules.py (hand-written Python, optional)."""
    import json, types
    r = types.SimpleNamespace(**{k: v for k, v in vars(Default).items() if not k.startswith('_')})
    p = os.path.join(d, 'taxonomy.json')
    if os.path.exists(p):
        t = json.load(open(p))
        if t.get('cats'):
            r.CATS = {b: (v['name'], dict(v['subs'])) for b, v in t['cats'].items()}
            r.TAG = {b: v.get('tag', '') for b, v in t['cats'].items()}
        r.BRAND, r.ERAS = t.get('brand', r.BRAND), t.get('eras', r.ERAS)
        r.PUBLIC_DROP_CATS = t.get('public_drop_cats', r.PUBLIC_DROP_CATS)
    p = os.path.join(d, 'my_rules.py')
    if os.path.exists(p):
        spec = importlib.util.spec_from_file_location('my_rules', p)
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        for k in vars(Default):
            if not k.startswith('_') and hasattr(m, k): setattr(r, k, getattr(m, k))
        INTRA_SUFFIX.extend(s for s in getattr(m, 'INTRA_SUFFIX', []) if s not in INTRA_SUFFIX)
    return r
