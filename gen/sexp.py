"""Minimal s-expression reader/writer for KiCad files (no dependencies)."""
import re

class Sym(str):
    """Bare (unquoted) atom."""
    pass

_tok = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))')

def parse(text):
    pos = 0
    stack = [[]]
    n = len(text)
    while True:
        m = _tok.match(text, pos)
        if not m:
            break
        pos = m.end()
        if m.group(1):
            stack.append([])
        elif m.group(2):
            done = stack.pop()
            stack[-1].append(done)
        elif m.group(3) is not None:
            stack[-1].append(re.sub(r'\\(.)', lambda k: '\n' if k.group(1) == 'n' else k.group(1), m.group(3)))
        else:
            stack[-1].append(Sym(m.group(4)))
        if pos >= n:
            break
    return stack[0][0]

def dump(node, indent=0):
    if isinstance(node, list):
        simple = all(not isinstance(c, list) for c in node)
        if simple:
            return '(' + ' '.join(dump(c) for c in node) + ')'
        out = '(' + dump(node[0])
        i = 1
        while i < len(node) and not isinstance(node[i], list):
            out += ' ' + dump(node[i]); i += 1
        pad = '\n' + '\t' * (indent + 1)
        for c in node[i:]:
            out += pad + dump(c, indent + 1)
        out += '\n' + '\t' * indent + ')'
        return out
    if isinstance(node, Sym):
        return str(node)
    if isinstance(node, str):
        return '"' + node.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'
    if isinstance(node, float):
        s = ('%.4f' % node).rstrip('0').rstrip('.')
        return s if s not in ('-0', '') else '0'
    return str(node)

def find(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]

def first(node, name):
    r = find(node, name)
    return r[0] if r else None
