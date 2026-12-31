"""Local academic PDF import using Poppler layout coordinates."""
import json
import re
import subprocess
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

START = {'abstract', 'resumo', 'introduction', 'introdução'}
STOP = {'references', 'bibliography', 'referências', 'referências bibliográficas',
        'bibliografia', 'biographies', 'biografias', 'author biographies'}
SKIP = {'acknowledgments', 'acknowledgements', 'agradecimentos', 'keywords',
        'palavras-chave', 'index terms'}
KNOWN = START | STOP | SKIP | {
    'related work', 'trabalhos relacionados', 'discussion', 'discussão',
    'methodology', 'metodologia', 'implementation', 'implementação',
    'results', 'resultados', 'conclusion', 'conclusions', 'conclusão',
    'conclusões', 'background', 'future work', 'experimental evaluation',
    'architecture', 'proposed architecture', 'evaluation', 'methods'}
NUMBER = re.compile(r'^(?:(?:[IVX]+[.)]?|[LCDM]+[.)])|\d+(?:\.\d+)*[.)]?|[A-Z][.)])\s+')
INLINE = re.compile(r'^(abstract|resumo|keywords|index terms|palavras-chave)\s*[:.—–-]+\s*(.*)', re.I)


def key(s):
    title = NUMBER.sub('', s.strip())
    # IEEE small caps often separate the initial capital from the word.
    title = re.sub(r'\b([A-Z]) (?=[A-Z]{2,}\b)', r'\1', title)
    return title.casefold().rstrip('.:')


def layout(path):
    try:
        proc = subprocess.run(['pdftotext', '-bbox-layout', '-enc', 'UTF-8',
                               str(path.resolve()), '-'], capture_output=True, timeout=90)
    except FileNotFoundError:
        raise ValueError('Missing pdftotext (Poppler). On macOS: brew install poppler')
    except subprocess.TimeoutExpired:
        raise ValueError(f'{path.name}: PDF import timed out')
    if proc.returncode:
        raise ValueError(f'{path.name}: cannot read PDF (encrypted or damaged?)')
    try:
        # Poppler may emit literal C0 control glyphs forbidden by XML 1.0.
        # Preserve tabs, CR, LF and valid Unicode. Keep structural errors visible.
        xml, count = re.subn(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]',
                             ' ', proc.stdout.decode('utf-8'))
        doc = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise ValueError(f'{path.name}: malformed layout: {exc}')
    pages = []
    for page in doc.findall('.//{*}page'):
        w, h = float(page.get('width')), float(page.get('height'))
        rows = []
        for i, block in enumerate(page.findall('.//{*}block')):
            for line in block.findall('{*}line'):
                s = ' '.join(x.text or '' for x in line.findall('{*}word')).strip()
                if not s:
                    continue
                x, y, right = (float(line.get(k)) for k in ('xMin','yMin','xMax'))
                rows.append((y/h, x/w, right/w, i, unicodedata.normalize('NFC', s)))
        pages.append(rows)
    if not any(pages):
        raise ValueError(f'{path.name}: no extractable text on any page. Check OCR or blank pages.')
    return pages, count


def ordered(rows):
    # Spanning lines split a page into horizontal bands. Read columns per band.
    band = []
    def flush():
        left = [r for r in band if r[1] < .49]
        right = [r for r in band if r[1] >= .49]
        if left and right and max(r[2] for r in left) <= min(r[1] for r in right)+.01:
            return left + right
        return band
    for row in sorted(rows):
        if row[1] < .45 and row[2] > .53:
            yield from flush()
            band.clear()
            yield row
        else:
            band.append(row)
    yield from flush()


def metadata(path):
    side = path.with_suffix('.json')
    if not side.exists():
        return {}
    if side.is_symlink():
        raise ValueError(f'Refusing symbolic link: {side}')
    data = json.loads(side.read_text(encoding='utf8'))
    if not isinstance(data, dict):
        raise ValueError(f'{side}: expected JSON object')
    for field in ('include_sections', 'exclude_sections'):
        items = data.get(field, [])
        if not isinstance(items, list) or any(not isinstance(s,str) or not key(s) for s in items):
            raise ValueError(f'{side}: invalid {field}')
    return data


def extract(path):
    meta = metadata(path)
    include, exclude = ({key(s) for s in meta.get(k, [])}
                        for k in ('include_sections','exclude_sections'))
    pages, count = layout(path)
    def margin(r):
        return r[0] < .085 or r[0] > .91
    repeats = Counter(s for page in pages for s in {r[4] for r in page if margin(r)})
    sections, warnings = [], []
    skipped = [str(i) for i, rows in enumerate(pages, 1) if not rows]
    if skipped:
        warnings.append('Skipped pages without extractable text (blank or need OCR): ' + ', '.join(skipped))
    if count:
        warnings.append(f'Replaced {count} XML-invalid character(s) in Poppler output')
    current = parent = ''
    last = None
    for n, page in enumerate(pages):
        for y, x, end, block, s in ordered(page):
            if ((y < .085 or y > .91) and (repeats[s] > 1 or s.isdigit()) and key(s) not in KNOWN):
                continue
            if re.search(r'©|authorized licensed use|downloaded on .*IEEE Xplore', s, re.I):
                continue
            inline = INLINE.match(s)
            name = key(inline[1] if inline else s)
            numbered = (re.match(r'^(?:(?:[IVX]+[.)]?|[LCDM]+[.)])|\d+(?:\.\d+)*[.)]|[A-Z][.)])\s+[A-ZÀ-Ý]', s)
                        and len(s.split()) <= 12 and not s.endswith(('.',',',';')))
            if inline or name in KNOWN | include | exclude or numbered:
                if name in STOP:
                    return finish(path, sections, include, exclude, warnings, meta)
                if not current and name not in START | include:
                    continue
                sub = current and re.match(r'^(?:[A-Z]\.|\d+\.\d+)\s',s) and not re.match(r'^[IVX]\.', s)
                if not sub:
                    parent = name
                if sub and (parent in exclude or name in exclude):
                    current = name if parent not in exclude else parent
                elif sub and name not in include:
                    current = parent
                else:
                    current = name
                sections.append((current, []))
                last = None
                s = inline[2] if inline else ''
            if not current or not s or re.match(r'^(?:fig(?:ure|ura)?\.?|table|tabela)\s+[\dIVX]+|\[\d+\]\s+', s, re.I):
                continue
            if not re.search(r'[^\W\d_]{3}', s) or s.count('=') > 1:
                continue
            paras = sections[-1][1]
            if last == (n,block) and paras:
                if paras[-1].endswith('\u00ad'):
                    paras[-1] = paras[-1][:-1]+s
                elif paras[-1].endswith('-') and s[0].islower():
                    paras[-1] += s
                    warnings.append('Check line-end hyphenation')
                else:
                    paras[-1] += ' '+s
            else:
                paras.append(s)
            last = (n,block)
    return finish(path, sections, include, exclude, warnings, meta)


def finish(path, sections, include, exclude, warnings, meta):
    found = {name for name, paras in sections if paras}
    missing = include - found
    if missing:
        raise ValueError(f'{path.name}: sections missing or empty: {sorted(missing)}')
    selected = [(name,p) for name,p in sections if p and name not in SKIP | exclude
                and (not include or name in include)]
    if not selected:
        raise ValueError(f'{path.name}: no usable prose. Check headings or set include_sections in companion JSON.')
    chunks = ['## '+name+'\n\n'+'\n\n'.join(p) for name,p in selected]
    report = dict(file=path.name, sections=list(dict.fromkeys(name for name,_ in selected)),
                  warnings=sorted(set(warnings)))
    for k in ('language','genre','year','authorship','ai_assisted'):
        if k in meta:
            report[k] = meta[k]
    return '\n\n'.join(chunks)+'\n', report
