"""tiny s-expression helpers for KiCad files"""
import re, uuid
def parse(text):
    tok = re.findall(r'"(?:\\.|[^"\\])*"|\(|\)|[^\s()"]+', text)
    def rd(i):
        lst = []
        while i < len(tok):
            t = tok[i]
            if t == '(':
                sub, i = rd(i + 1); lst.append(sub)
            elif t == ')': return lst, i + 1
            else: lst.append(t); i += 1
        return lst, i
    return rd(0)[0][0]
def ser(n, ind=0):
    if isinstance(n, str): return n
    flat = "(" + " ".join(ser(c) for c in n) + ")"
    if len(flat) < 110 or not any(isinstance(c, list) for c in n): return flat
    out = "(" + n[0]; head = True; parts = []
    for c in n[1:]:
        if isinstance(c, str) and head: out += " " + c
        else: head = False; parts.append("  " * (ind + 1) + ser(c, ind + 1))
    return out + "\n" + "\n".join(parts) + "\n" + "  " * ind + ")"
def q(s): return '"%s"' % s
def uq(s): return s[1:-1] if s.startswith('"') else s
def find(n, key): return [c for c in n if isinstance(c, list) and c and c[0] == key]
def U(): return str(uuid.uuid4())
SYMDIR = "/usr/share/kicad/symbols/"
_libs = {}
def lib_symbol(lib, name):
    """symbol definition from a KiCad library, 'extends' resolved; returns the s-expression with id 'lib:name'"""
    if lib not in _libs: _libs[lib] = {uq(s[1]): s for s in find(parse(open(SYMDIR + lib + ".kicad_sym").read()), "symbol")}
    syms = _libs[lib]; s = syms[name]; ext = find(s, "extends")
    if ext:
        base = syms[uq(ext[0][1])]
        new = ["symbol", q(lib + ":" + name)] + [c for c in base[2:] if not (isinstance(c, list) and c[0] == "property")]
        new[2:2] = [c for c in s if isinstance(c, list) and c[0] == "property"]
        for c in new:
            if isinstance(c, list) and c[0] == "symbol": c[1] = q(uq(c[1]).replace(uq(base[1]), name, 1))
        return new
    return ["symbol", q(lib + ":" + name)] + s[2:]
def pins(symdef):
    """[(number, name, x, y, angle, unit)] of a symbol definition"""
    out = []
    for sub in find(symdef, "symbol"):
        unit = int(uq(sub[1]).rsplit("_", 2)[-2])
        for p in find(sub, "pin"):
            at = find(p, "at")[0]
            out.append((uq(find(p, "number")[0][1]), uq(find(p, "name")[0][1]), float(at[1]), float(at[2]), int(float(at[3])) if len(at) > 3 else 0, unit))
    return out
