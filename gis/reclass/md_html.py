# Converte os .md desta pasta (regras e relatório da reclassificação) em .html com a cara do ARGOS
# (IBM Plex, cores do site/assets/site.css, claro/escuro). Só o pedaço de Markdown que os documentos usam:
# títulos, parágrafos, citação, listas (aninhadas por 3 espaços), tabelas, `código`, **negrito**, *itálico*, links, ---.
# Uso: py -3 md_html.py arquivo.md [mais.md ...]   (sem argumento: converte todos os .md da pasta)
import glob
import html
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))

CSS = """
:root{--bg:#f2f3f0;--paper:#fbfbf9;--fg:#1b2024;--muted:#5a636a;--line:#d6dad6;--accent:#b8431f;--sel:#f4e6df;
--t1:#3b82f6;--t2:#22c55e;--t3:#facc15;--code:#eceee9;
--f-display:"IBM Plex Sans Condensed","Arial Narrow",system-ui,sans-serif;--f-body:"IBM Plex Sans",system-ui,-apple-system,"Segoe UI",sans-serif;
--f-mono:"IBM Plex Mono",ui-monospace,Menlo,Consolas,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#000;--paper:#111314;--fg:#e7eaeb;--muted:#9aa4ab;--line:#2a2f33;
--accent:#f08a5d;--sel:#352b27;--code:#1c2124}}
:root[data-theme="dark"]{--bg:#000;--paper:#111314;--fg:#e7eaeb;--muted:#9aa4ab;--line:#2a2f33;--accent:#f08a5d;--sel:#352b27;--code:#1c2124}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.6 var(--f-body);-webkit-font-smoothing:antialiased}
.topo{background:var(--paper);border-bottom:1px solid var(--line)}
.topo div{max-width:980px;margin:0 auto;padding:18px 16px 14px}
.eyebrow{font:600 12px/1 var(--f-mono);letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.eyebrow b{color:var(--accent)}
main{max-width:980px;margin:0 auto;padding:8px 16px 64px}
h1{font:700 32px/1.1 var(--f-display);letter-spacing:-.01em;margin:10px 0 0}
h2{font:700 22px/1.2 var(--f-display);margin:40px 0 10px;padding-top:14px;border-top:1px solid var(--line)}
h3{font:700 17px/1.3 var(--f-display);margin:26px 0 6px}
p,li{max-width:76ch}
a{color:var(--accent)}
blockquote{margin:16px 0;padding:10px 16px;border-left:3px solid var(--accent);background:var(--paper);color:var(--fg)}
blockquote p{margin:4px 0}
code{font:13px var(--f-mono);background:var(--code);padding:1px 5px;border-radius:4px}
pre{font:13px/1.5 var(--f-mono);background:var(--code);padding:12px;border-radius:6px;overflow:auto}
pre code{background:none;padding:0}
hr{border:0;border-top:1px solid var(--line);margin:28px 0}
.tab{overflow-x:auto;margin:12px 0;border:1px solid var(--line);border-radius:8px;background:var(--paper)}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{font:600 12px/1.3 var(--f-mono);letter-spacing:.04em;text-transform:uppercase;color:var(--muted);background:var(--bg)}
tr:last-child td{border-bottom:0}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.cls{display:inline-block;font:700 12px/1 var(--f-mono);padding:3px 6px;border-radius:5px;color:#10151a}
.cls.T1{background:var(--t1)}.cls.T2{background:var(--t2)}.cls.T3{background:var(--t3)}
ul,ol{padding-left:22px}
@media (max-width:600px){h1{font-size:26px}body{font-size:14px}}
"""


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'`([^`]+)`', lambda m: '<code>%s</code>' % m.group(1), s)
    s = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'(?<![\w*])\*([^*\s][^*]*)\*(?!\w)', r'<i>\1</i>', s)
    s = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', s)
    s = re.sub(r'\b(T[123])\b(?![^<]*</code>)', r'<span class="cls \1">\1</span>', s)
    return s


def tabela(linhas):
    cel = lambda l: [c.strip() for c in l.strip().strip('|').split('|')]
    cab = cel(linhas[0])
    alinha = cel(linhas[1]) if len(linhas) > 1 else []
    dir_ = [a.endswith(':') and not a.startswith(':') for a in alinha]
    out = ['<div class="tab"><table><thead><tr>']
    for i, c in enumerate(cab):
        out.append('<th%s>%s</th>' % (' class="n"' if i < len(dir_) and dir_[i] else '', inline(c)))
    out.append('</tr></thead><tbody>')
    for l in linhas[2:]:
        out.append('<tr>' + ''.join('<td%s>%s</td>' % (' class="n"' if i < len(dir_) and dir_[i] else '', inline(c))
                                    for i, c in enumerate(cel(l))) + '</tr>')
    out.append('</tbody></table></div>')
    return ''.join(out)


def listas(linhas):
    """Linhas de lista (com recuo) → html aninhado."""
    out, pilha = [], []                       # pilha de (recuo, tag)
    for l in linhas:
        m = re.match(r'^(\s*)([*-]|\d+\.)\s+(.*)$', l)
        if not m:                             # continuação do item anterior
            out[-1] = out[-1][:-5] + ' ' + inline(l.strip()) + '</li>'
            continue
        rec, mk, txt = len(m.group(1)), m.group(2), m.group(3)
        tag = 'ol' if mk[0].isdigit() else 'ul'
        while pilha and rec < pilha[-1][0]:
            _, t, dentro = pilha.pop()
            out.append('</%s>' % t + ('</li>' if dentro else ''))
        if not pilha or rec > pilha[-1][0]:
            if pilha and out and out[-1].endswith('</li>'):
                out[-1] = out[-1][:-5]        # abre a sublista dentro do item
                pilha.append((rec, tag, True))
            else:
                pilha.append((rec, tag, False))
            out.append('<%s>' % tag)
        out.append('<li>%s</li>' % inline(txt))
    while pilha:
        rec, tag, dentro = pilha.pop()
        out.append('</%s>' % tag + ('</li>' if dentro else ''))
    # fecha os itens que abriram sublista
    return ''.join(out)


def converte(md, titulo=None):
    L = md.split('\n')
    out, i, h1 = [], 0, None
    while i < len(L):
        l = L[i]
        if not l.strip():
            i += 1
            continue
        if l.startswith('```'):
            j = i + 1
            while j < len(L) and not L[j].startswith('```'):
                j += 1
            out.append('<pre><code>%s</code></pre>' % html.escape('\n'.join(L[i + 1:j])))
            i = j + 1
            continue
        m = re.match(r'^(#{1,3})\s+(.*)', l)
        if m:
            n = len(m.group(1))
            if n == 1 and h1 is None:
                h1 = m.group(2)
            ident = re.sub(r'[^a-z0-9]+', '-', m.group(2).lower()).strip('-')
            out.append('<h%d id="%s">%s</h%d>' % (n, ident, inline(m.group(2)), n))
            i += 1
            continue
        if l.strip() == '---':
            out.append('<hr>')
            i += 1
            continue
        if l.startswith('|'):
            j = i
            while j < len(L) and L[j].startswith('|'):
                j += 1
            out.append(tabela(L[i:j]))
            i = j
            continue
        if l.startswith('>'):
            j = i
            bl = []
            while j < len(L) and L[j].startswith('>'):
                bl.append(L[j][1:].strip())
                j += 1
            out.append('<blockquote><p>%s</p></blockquote>' % inline(' '.join(bl)))
            i = j
            continue
        if re.match(r'^\s*([*-]|\d+\.)\s+', l):
            j = i
            bl = []
            while j < len(L) and L[j].strip() and (re.match(r'^\s*([*-]|\d+\.)\s+', L[j]) or L[j].startswith(' ')):
                bl.append(L[j])
                j += 1
            out.append(listas(bl))
            i = j
            continue
        j = i
        bl = []
        while j < len(L) and L[j].strip() and not re.match(r'^(#|\||>|```|\s*([*-]|\d+\.)\s)', L[j]):
            bl.append(L[j].strip())
            j += 1
        out.append('<p>%s</p>' % inline(' '.join(bl)))
        i = j
    tit = titulo or re.sub(r'\s*\(.*\)$', '', h1 or 'ARGOS')
    return ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s</title>'
            '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans+Condensed:wght@600;700&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap">'
            '<style>%s</style></head><body><header class="topo"><div><span class="eyebrow"><b>ARGOS</b> · Versão · Reclassificação de trechos</span></div></header>'
            '<main>%s</main></body></html>') % (html.escape(tit), CSS, ''.join(out))


def main():
    fs = sys.argv[1:] or sorted(glob.glob(os.path.join(AQUI, '*.md')))
    for f in fs:
        with open(f, encoding='utf-8') as fh:
            md = fh.read()
        saida = os.path.splitext(f)[0] + '.html'
        with open(saida, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(converte(md))
        print('ok', os.path.basename(saida))


if __name__ == '__main__':
    main()
