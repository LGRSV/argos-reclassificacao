# Converte os .md desta pasta em .html com a cara do ARGOS (IBM Plex Sans/Mono, tokens do tema escuro de
# site/assets/site.css: fundo #000, papel #111314, acento #f08a5d). Só o Markdown que os documentos usam:
# títulos, parágrafos, citação, listas (aninhadas por 2+ espaços), tabelas, `código`, **negrito**, *itálico*, links, ---.
# Uso: py -3 -X utf8 md_html_v2.py arquivo.md [mais.md ...]   (sem argumento: todos os .md da pasta)
import glob
import html
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))

CSS = """
:root{color-scheme:dark;--bg:#000;--paper:#111314;--fg:#e7eaeb;--muted:#9aa4ab;--line:#2a2f33;--line-forte:#5f6b73;
--accent:#f08a5d;--sel:#352b27;--code:#1c2124;--t1:#3b82f6;--t2:#22c55e;--t3:#facc15;
--f-display:"IBM Plex Sans Condensed","Arial Narrow",system-ui,sans-serif;
--f-body:"IBM Plex Sans",system-ui,-apple-system,"Segoe UI",sans-serif;--f-mono:"IBM Plex Mono",ui-monospace,Menlo,Consolas,monospace}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.62 var(--f-body);-webkit-font-smoothing:antialiased}
.topo{background:var(--paper);border-bottom:1px solid var(--line)}
.topo div{max-width:1020px;margin:0 auto;padding:14px 16px;display:flex;gap:12px;align-items:baseline}
.topo b{font:700 20px/1 var(--f-display);letter-spacing:.04em;color:var(--accent)}
.topo span{color:var(--muted);font-size:13px}
main{max-width:1020px;margin:0 auto;padding:8px 16px 64px}
h1{font:700 clamp(26px,3.4vw,32px)/1.15 var(--f-display);margin:28px 0 12px}
h2{font:700 22px/1.2 var(--f-display);margin:36px 0 10px;padding-top:12px;border-top:1px solid var(--line)}
h3{font:600 17px/1.3 var(--f-body);margin:24px 0 8px;color:var(--accent)}
p,li{max-width:78ch}
a{color:var(--accent)}
code{font:13px/1.4 var(--f-mono);background:var(--code);padding:1px 5px;border-radius:5px;overflow-wrap:anywhere}
blockquote{margin:16px 0;padding:10px 14px;border-left:3px solid var(--accent);background:var(--paper);border-radius:0 10px 10px 0;color:var(--muted)}
blockquote p{margin:4px 0}
hr{border:0;border-top:1px solid var(--line);margin:28px 0}
.tab{overflow-x:auto;margin:12px 0 18px;border:1px solid var(--line);border-radius:10px;background:var(--paper)}
table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{font:600 12px/1.3 var(--f-body);text-transform:uppercase;letter-spacing:.04em;color:var(--muted);background:#15181a}
tr:last-child td{border-bottom:0}
td.n{text-align:right;font-family:var(--f-mono);white-space:nowrap}
ul,ol{padding-left:22px}
li{margin:3px 0}
.t1{color:var(--t1);font-weight:600}.t2{color:var(--t2);font-weight:600}.t3{color:var(--t3);font-weight:600}
@media (max-width:600px){body{font-size:14.5px}th,td{padding:6px 8px}}
"""


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'`([^`]+)`', lambda m: '<code>%s</code>' % m.group(1), s)
    s = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'(?<![*\w])\*([^*\n]+)\*(?!\w)', r'<i>\1</i>', s)
    s = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', s)
    s = re.sub(r'\b(T[123])(-[A-Z]+|-…|-x)?\b', lambda m: '<span class="t%s">%s</span>' % (m.group(1)[1], m.group(0)), s)
    return s


def tabela(linhas):
    cel = lambda l: [c.strip() for c in l.strip().strip('|').split('|')]
    cab = cel(linhas[0])
    alin = cel(linhas[1])
    num = [a.endswith(':') and not a.startswith(':') for a in alin]
    out = ['<div class="tab"><table><thead><tr>' + ''.join('<th>%s</th>' % inline(c) for c in cab) + '</tr></thead><tbody>']
    for l in linhas[2:]:
        cs = cel(l)
        out.append('<tr>' + ''.join('<td%s>%s</td>' % (' class="n"' if i < len(num) and num[i] else '', inline(c))
                                    for i, c in enumerate(cs)) + '</tr>')
    out.append('</tbody></table></div>')
    return '\n'.join(out)


def lista(linhas):
    """Listas com aninhamento por indentação (2 ou mais espaços)."""
    out, pilha = [], []
    for l in linhas:
        ind = len(l) - len(l.lstrip(' '))
        txt = l.strip()
        ordenada = bool(re.match(r'\d+\.\s', txt))
        txt = re.sub(r'^(?:[-*]|\d+\.)\s+', '', txt)
        nivel = ind // 2
        while pilha and pilha[-1][0] > nivel:
            out.append('</li></%s>' % pilha.pop()[1])
        if not pilha or pilha[-1][0] < nivel:
            tag = 'ol' if ordenada else 'ul'
            out.append('<%s><li>' % tag)
            pilha.append((nivel, tag))
        else:
            out.append('</li><li>')
        out.append(inline(txt))
    while pilha:
        out.append('</li></%s>' % pilha.pop()[1])
    return ''.join(out)


def converte(md, titulo):
    L = md.split('\n')
    out, i = [], 0
    while i < len(L):
        l = L[i]
        if not l.strip():
            i += 1
            continue
        if l.startswith('#'):
            n = len(l) - len(l.lstrip('#'))
            out.append('<h%d>%s</h%d>' % (n, inline(l[n:].strip()), n))
            i += 1
        elif l.strip() == '---':
            out.append('<hr>')
            i += 1
        elif l.startswith('>'):
            bloco = []
            while i < len(L) and L[i].startswith('>'):
                bloco.append(L[i][1:].strip())
                i += 1
            out.append('<blockquote>' + ''.join('<p>%s</p>' % inline(b) for b in bloco if b) + '</blockquote>')
        elif l.lstrip().startswith('|') and i + 1 < len(L) and re.match(r'^\s*\|?\s*:?-{2,}', L[i + 1]):
            bloco = []
            while i < len(L) and L[i].lstrip().startswith('|'):
                bloco.append(L[i])
                i += 1
            out.append(tabela(bloco))
        elif re.match(r'^\s*(?:[-*]|\d+\.)\s+', l):
            bloco = []
            while i < len(L) and (re.match(r'^\s*(?:[-*]|\d+\.)\s+', L[i]) or (L[i].startswith('   ') and L[i].strip())):
                if re.match(r'^\s*(?:[-*]|\d+\.)\s+', L[i]):
                    bloco.append(L[i])
                else:
                    bloco[-1] += ' ' + L[i].strip()
                i += 1
            out.append(lista(bloco))
        else:
            bloco = []
            while i < len(L) and L[i].strip() and not re.match(r'^(#|>|\s*\||\s*(?:[-*]|\d+\.)\s|---)', L[i]):
                bloco.append(L[i].strip())
                i += 1
            out.append('<p>%s</p>' % inline(' '.join(bloco)))
    return ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s</title><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            '<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans+Condensed:wght@600;700&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">'
            '<style>%s</style></head><body><header class="topo"><div><b>ARGOS</b><span>Reclassificação v2 · T1 intermunicipal</span></div></header>'
            '<main>%s</main></body></html>') % (html.escape(titulo), CSS, '\n'.join(out))


def main():
    fs = sys.argv[1:] or sorted(glob.glob(os.path.join(AQUI, '*.md')))
    for f in fs:
        with open(f, encoding='utf-8') as h:
            md = h.read()
        m = re.search(r'^#\s+(.+)$', md, re.M)
        titulo = re.sub(r'[`*]', '', m.group(1)) if m else os.path.basename(f)
        dst = os.path.splitext(f)[0] + '.html'
        with open(dst, 'w', encoding='utf-8') as h:
            h.write(converte(md, titulo))
        print('ok', os.path.basename(dst))


if __name__ == '__main__':
    main()
