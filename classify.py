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
    classify = staticmethod(lambda r: 'A1')
    default_keep = None


def load_rules(d):
    """The owner's my_rules.py as a module; attributes it leaves out fall back to Default."""
    p = os.path.join(d, 'my_rules.py')
    if not os.path.exists(p): return Default
    spec = importlib.util.spec_from_file_location('my_rules', p)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    for k, v in vars(Default).items():
        if not k.startswith('_') and not hasattr(m, k): setattr(m, k, v.__func__ if isinstance(v, staticmethod) else v)
    INTRA_SUFFIX.extend(s for s in getattr(m, 'INTRA_SUFFIX', []) if s not in INTRA_SUFFIX)
    return m
