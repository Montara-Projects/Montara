"""Candidate MAIN exact-domain contract; no installation or release-feed change."""
import ast
import re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def pattern():
    tree=ast.parse((ROOT/'companion/companion.py').read_text())
    return next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
                and any(isinstance(t,ast.Name) and t.id=='DEFAULT_ORIGINS' for t in n.targets))

def windows_pattern():
    contents=(ROOT/'companion/windows_native/BundledService.cs').read_text()
    line=contents.split('start.Environment["MONTARA_COMPANION_ORIGINS"] =',1)[1].split(';',1)[0]
    return ''.join(re.findall(r'@"([^"]+)"',line))

def test_main_origin_is_exact_for_both_platforms():
    for value in (pattern(),windows_pattern()):
        compiled=re.compile('^(?:'+value+')$')
        assert compiled.fullmatch('https://montara.media')
        for denied in ('http://montara.media','https://montara.media.evil.com','https://fake-montara.media',
                       'https://montara.media:444','https://sub.montara.media','null',
                       'https://montara.media/path','https://montaraXmedia'):
            assert not compiled.fullmatch(denied),denied
    assert windows_pattern().find(r'montara-lab-jm\.memoriainvalida001\.workers\.dev')>=0
    assert 'return value is "https://montara.media/" or' in (ROOT/'companion/windows_native/Program.cs').read_text()
