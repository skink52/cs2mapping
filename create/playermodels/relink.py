"""Relative links of a moved markdown file: relink.py <prefix> <file>... prefixes every relative target (](x), src="x", href="x") with <prefix>
(e.g. ../ after moving a file one folder down). Leaves http(s), mailto, #anchors and absolute paths alone."""
import re, sys


def relink(text, prefix, skip=()):
    def fix(t):
        if re.match(r'(?:[a-z]+:|#|/)', t) or t.split('#')[0] in skip: return t
        return prefix + t
    text = re.sub(r'(\]\()([^)\s]+)', lambda m: m.group(1) + fix(m.group(2)), text)
    return re.sub(r'((?:src|href)=")([^"]+)', lambda m: m.group(1) + fix(m.group(2)), text)


if __name__ == '__main__':
    for f in sys.argv[2:]:
        t = open(f, encoding='utf-8').read(); open(f, 'w', encoding='utf-8', newline='\n').write(relink(t, sys.argv[1]))
