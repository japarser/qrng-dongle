"""Load symbols from the KiCad symbol libraries (flattening 'extends')."""
import copy, os
from sexp import parse, find, first, Sym

SYMDIR = os.environ.get('KICAD_SYMBOL_DIR', '/usr/share/kicad/symbols')
_cache = {}

def _lib(lib):
    if lib not in _cache:
        _cache[lib] = parse(open(os.path.join(SYMDIR, lib + '.kicad_sym')).read())
    return _cache[lib]

def load(lib_id):
    """Return a flattened (symbol "Lib:Name" ...) node."""
    lib, name = lib_id.split(':')
    tree = _lib(lib)
    def get(n):
        for s in find(tree, 'symbol'):
            if s[1] == n:
                return s
        raise KeyError(lib_id)
    s = copy.deepcopy(get(name))
    ext = first(s, 'extends')
    if ext:
        parent = copy.deepcopy(get(ext[1]))
        # child properties override the parent's
        props = {p[1]: p for p in find(s, 'property')}
        out = []
        for c in parent:
            if isinstance(c, list) and c[0] == 'property' and c[1] in props:
                out.append(props.pop(c[1]))
            elif isinstance(c, list) and c[0] == 'symbol':
                c[1] = c[1].replace(ext[1], name, 1)
                out.append(c)
            else:
                out.append(c)
        if props:
            # properties only the derived symbol has: keep them (after the last inherited property)
            last = max(i for i, c in enumerate(out) if isinstance(c, list) and c[0] == 'property')
            out[last + 1:last + 1] = list(props.values())
        out[1] = name
        s = out
    s[1] = lib + ':' + name
    return s

def pins(symnode):
    """[(number, name, etype, x, y, angle, unit)] for a flattened symbol."""
    res = []
    for sub in find(symnode, 'symbol'):
        unit = int(sub[1].rsplit('_', 2)[-2])
        for p in find(sub, 'pin'):
            at = first(p, 'at')
            res.append((first(p, 'number')[1], first(p, 'name')[1], str(p[1]),
                        float(at[1]), float(at[2]), int(float(at[3])) if len(at) > 3 else 0, unit))
    return res

if __name__ == '__main__':
    import sys
    for lid in sys.argv[1:]:
        s = load(lid)
        fp = [p[2] for p in find(s, 'property') if p[1] == 'Footprint']
        print('==', lid, fp)
        print('  ' + '; '.join('%s:%s[%s]@%g,%g,%d' % (n, nm, t[:3], x, y, a) for n, nm, t, x, y, a, u in sorted(pins(s), key=lambda q: q[0])))
