"""Run from the book root with Python 3 and Pandoc. Pass a Pandoc path if needed."""
from pathlib import Path
import re, subprocess, sys, zipfile, unicodedata
from xml.etree import ElementTree as ET
from urllib.parse import unquote
import posixpath
read=lambda p:Path(p).read_text(encoding='utf-8-sig').strip()
out=Path('build')
out.mkdir(exist_ok=True)
pages=[]
for name in read('filelist.txt').splitlines():
    s=read(name)
    if Path(name).name.startswith('part'):
        s='# '+s.splitlines()[1]+' — '+s.splitlines()[3].strip('*')
    pages.append(s)
assert len(pages)==32 and [int(x) for x in re.findall(r'^# Chapter (\d+)', '\n'.join(pages),re.M)]==list(range(1,28))
master=out/'paladins-rise-review.md'
master.write_text('\n\n'.join(pages)+'\n',encoding='utf8')
epub=master.with_suffix('.epub')
meta=out/'review.yml'
meta.write_text("""---
title: "Paladin's Rise"
subtitle: "Review edition"
author: Ryan Ginstrom
lang: en-US
date: 2026-12-30
rights: "© 2025 Ryan Ginstrom. All rights reserved."
identifier: "urn:uuid:fe249f0b-26ac-4c58-8db5-c96534827faf"
cover-image: images/cover.png
---
""",encoding='utf8')
r=subprocess.run([sys.argv[1] if len(sys.argv)>1 else 'pandoc',str(master),'--metadata-file='+str(meta),'--to=epub3','--toc','--toc-depth=1','--split-level=1','--css=epub.css','-o',str(epub)],capture_output=True,text=True)
print('returncode',r.returncode,r.stdout,r.stderr)
r.check_returncode()
def words(s):
    return re.findall(r'[a-z0-9]+',unicodedata.normalize('NFKD',s.lower()))
with zipfile.ZipFile(epub) as z:
    assert z.testzip() is None
    nav=next(n for n in z.namelist() if n.endswith('/nav.xhtml'))
    toc=ET.fromstring(z.read(nav)).find('.//{*}nav')
    links=toc.findall('.//{*}a')
    assert len(links)==32,len(links)
    for a,s in zip(links,pages):
        page=posixpath.normpath(posixpath.join(posixpath.dirname(nav),unquote(a.get('href').split('#')[0])))
        body=ET.fromstring(z.read(page)).find('.//{*}body')
        assert words(''.join(a.itertext()))==words(s.splitlines()[0]),page
        actual=words(''.join(body.itertext()))
        assert actual==words(s),(page,len(actual),len(words(s)),[(x,y) for x,y in zip(actual,words(s)) if x!=y][:3])
    print('Verified every word in 27 chapters and 5 part titles, in navigation order.',len(master.read_text(encoding='utf8').split()),'whitespace-separated words.')

