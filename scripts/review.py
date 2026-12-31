"""Local checks and style measurements. Rewriting belongs to the host agent."""
import argparse
import difflib
import json
import re
import statistics
import unicodedata
from pathlib import Path
from collections import Counter

FORMATS = {'.md', '.markdown', '.rst', '.txt', '.tex'}
FLAGS = set(map(chr, [0x00ad, 0xa0, 0x202f, 0xfeff, *range(0x200b,0x2010),
                      *range(0x202a,0x202f), *range(0x2060,0x2070)]))
FILLER = re.compile(r'\b(?:vale ressaltar|é crucial destacar|nesse contexto|em suma|'
                    r'it is worth noting|in conclusion|plays a pivotal role|delve into)\b', re.I)
TOKEN = re.compile(r'https?://\S+|[\w.:/@+%-]*\d[\w.:/@+%-]*|\b[A-Z]{2,}\b|'
                   r'\b(?:must|may|never|not|should|não|deve|pode|nunca)\b|'
                   r'\b\w+[_-]\w+\b')
MARKUP = re.compile(r'^\s*(?:[#>|%]|[*+-]\s|\d+[.)]\s|\.\. |={2}|-{2})|'
                    r'`|\\|\$|\[|\]|<|>|\||::|https?://|\*|__|^\s+\S')

def read(path):
    if path.suffix.lower() not in FORMATS:
        raise ValueError(f'Unsupported file: {path}')
    return path.read_bytes().decode('utf-8')

def save(path, data):
    with path.open('xb') as out:
        out.write(data.encode('utf-8'))

def lines(s):
    # Lock entire structured lines and common multiline code/math blocks.
    end = None
    for number, line in enumerate(s.splitlines(True)):
        stripped = line.strip()
        if end:
            yield line, True
            if end(stripped):
                end = None
            continue
        if number == 0 and stripped.lstrip('\ufeff') == '---':
            end = lambda x: x in ('---', '...')
            yield line, True
            continue
        fence = re.match(r'(`{3,}|~{3,})', stripped)
        env = re.search(r'\\begin\{(verbatim\*?|lstlisting|minted|equation\*?|align\*?|displaymath)\}', line)
        if fence:
            marker = fence[1]
            end = lambda x: x.startswith(marker) and not x.strip(marker[0])
        elif env:
            marker = r'\end{' + env[1] + '}'
            if marker not in line:
                end = lambda x: marker in x
        else:
            for start, stop in [('$$','$$'), ('\\[','\\]'), ('<!--','-->'), ('<pre>', '</pre>')]:
                if start in line and stop not in line.split(start,1)[1]:
                    end = lambda x: stop in x
                    break
        yield line, bool(end or MARKUP.search(line))

def audit(s):
    for n, (line, locked) in enumerate(lines(s), 1):
        for col, c in enumerate(line, 1):
            if c in FLAGS:
                yield [n, col, f'U+{ord(c):04X}', unicodedata.name(c,'unknown'), locked]
        if not locked:
            for match in FILLER.finditer(line):
                yield [n, match.start()+1, 'style', match[0], False]

def clean(s):
    # Only strip isolated invisible separators next to ordinary ASCII spaces.
    return ''.join(line if locked else re.sub(
        r'(?<= )[\u200b\ufeff]|[\u200b\ufeff](?= )', '', line)
        for line, locked in lines(s))

def validate(before, after):
    errors = []
    for name, extract in [
        ('protected lines', lambda s: [x for x, lock in lines(s) if lock]),
        ('identifiers, numbers or modality', lambda s: Counter(TOKEN.findall(s))),
        ('line endings', lambda s: set(re.findall(r'\r\n|\r|\n',s))),
        ('BOM', lambda s: s.startswith('\ufeff'))]:
        if extract(before) != extract(after):
            errors.append(name)
    if before.strip() and not after.strip():
        errors.append('empty output')
    return errors

def measure(files, documents=None):
    sentences, paragraphs, starts = [], [], Counter()
    for path in files:
        raw = documents[path] if documents and path in documents else read(path)
        prose = ''.join('\n' if lock else line for line, lock in lines(raw))
        for para in re.split(r'\n\s*\n', prose):
            sizes = []
            for part in re.split(r'(?<=[.!?])\s+', para.strip()):
                words = re.findall(r"[^\W\d_]+", part.lower())
                if words:
                    sizes.append(len(words))
                    starts[words[0]] += 1
            if sizes:
                sentences.extend(sizes)
                paragraphs.append(len(sizes))
    if not sentences:
        raise ValueError('No measurable prose')
    return dict(files=len(files), sentences=len(sentences),
                mean_words=round(statistics.mean(sentences),2),
                median_words=statistics.median(sentences),
                std_words=round(statistics.pstdev(sentences),2),
                sentences_per_paragraph=round(statistics.mean(paragraphs),2),
                repeated_openings={k:v for k,v in starts.most_common(12) if v>=3})

def main():
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=['audit','clean','validate','learn-style','update-style'])
    p.add_argument('source', type=Path, nargs='?')
    p.add_argument('--input', type=Path)
    p.add_argument('--corpus-dir', type=Path, help='New folder for extracted PDF Markdown')
    p.add_argument('revision', type=Path, nargs='?')
    p.add_argument('-o','--output', type=Path)
    p.add_argument('--diff', action='store_true')
    a = p.parse_args()
    if bool(a.source) == bool(a.input):
        p.error('Provide one source, by position or --input')
    a.source = a.source or a.input
    if a.corpus_dir and a.action != 'learn-style':
        p.error('--corpus-dir requires learn-style')
    if a.action == 'learn-style':
        files = [a.source] if a.source.is_file() else sorted(
            f for f in a.source.iterdir() if f.is_file() and not f.is_symlink()
            and f.suffix.lower() in FORMATS | {'.pdf'} and not f.name.startswith('.'))
        documents, reports = {}, []
        for path in files:
            if path.suffix.lower() == '.pdf':
                if __package__:
                    from .academic_pdf import extract
                else:
                    from academic_pdf import extract
                content, report = extract(path)
                measure([path], {path:content})
                documents[path] = content
                reports.append(report)
        result = measure(files, documents)
        if reports:
            result['pdf_imports'] = reports
        if a.corpus_dir:
            if not documents:
                p.error('No PDFs to export')
            a.corpus_dir.mkdir(mode=0o700)
            for i, (path, content) in enumerate(documents.items(), 1):
                save(a.corpus_dir / f'{i:04d}-{path.stem}.md', content)
    else:
        s = read(a.source)
        if a.action == 'audit':
            result = list(audit(s))
        else:
            if a.action == 'clean':
                if not a.output or a.output.suffix != a.source.suffix:
                    p.error('Use -o with a new path and matching extension')
                t = clean(s)
                save(a.output, t)
            else:
                if not a.revision:
                    p.error('Provide the revised file')
                t = read(a.revision)
            if a.diff:
                print(''.join(difflib.unified_diff(s.splitlines(True), t.splitlines(True),
                                                   'original','revision')))
            if a.action == 'clean':
                print('Removed:', len(s)-len(t))
                return
            if a.action == 'validate':
                result = validate(s,t)
                print(json.dumps(result))
                raise SystemExit(int(bool(result)))
            result = {'draft':measure([a.source]), 'edited':measure([a.revision])}
    report = json.dumps(result, ensure_ascii=False, indent=2)
    if a.output:
        save(a.output, report+'\n')
    else:
        print(report)

if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
