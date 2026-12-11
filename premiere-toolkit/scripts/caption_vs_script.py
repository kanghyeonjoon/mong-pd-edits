"""Shown caption text (L lines) against the written script: short replacements are likely ASR mishearings (15편 "물과 술로" → 솔로).
Usage: spec_vs_script.py <edit dir> <script md>"""
import difflib, importlib.util, re, sys
ed, md = sys.argv[1], sys.argv[2]
sys.path.insert(0, ed + '/scripts')
spec = importlib.import_module('spec')
def norm(t):
    return re.sub(r"[\s.,!?·“”‘’\"'()~…|\-:;「」『』<>\[\]#*/=+%]", "", t)
said = ''
for _, _, lines in spec.TURNS:
    for l in lines:
        if l['k'] == 'L': said += norm(l['text'])
src = open(md, encoding='utf-8').read()
# drop markdown headings/notes in brackets
src = re.sub(r'^#.*$', '', src, flags=re.M)
script = norm(src)
sm = difflib.SequenceMatcher(None, said, script, autojunk=False)
for op, a0, a1, b0, b1 in sm.get_opcodes():
    if op == 'replace' and (a1 - a0) <= 3 and (b1 - b0) <= 3:
        print('%-7s spec[%s] script[%s]   ...%s[%s]%s... | ...%s[%s]%s...' % (op, said[a0:a1], script[b0:b1],
              said[max(0,a0-10):a0], said[a0:a1], said[a1:a1+10], script[max(0,b0-10):b0], script[b0:b1], script[b1:b1+10]))
