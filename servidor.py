# ARGOS no computador: um servidor local da pasta "site" (o mesmo conteúdo do /teste/ publicado) e o navegador aberto
# na Central. Precisa de internet para o satélite, as fontes e o Leaflet (vêm de fora, como no site).
# Uso: python servidor.py   (ou o "Abrir ARGOS.bat" no Windows / ./abrir-argos.sh no Mac e Linux)
import functools
import http.server
import os
import socket
import sys
import threading
import webbrowser

AQUI = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(AQUI, 'site')


def _pasta_tiles():
    cfg = os.path.join(AQUI, 'pasta_tiles.txt')       # (a cópia VERSÃO aponta para a pasta dela)
    if os.path.isfile(cfg):
        with open(cfg, encoding='utf-8-sig') as f:
            v = f.read().strip().strip('"')
            if v:
                return os.path.expandvars(v)
    return os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'ARGOS', 'tiles')


PASTA_TILES = _pasta_tiles()
TIPOS = {                       # (o Windows às vezes registra .js como text/plain: aqui o tipo é sempre o certo)
    '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.txt': 'text/plain; charset=utf-8',
    '.md': 'text/plain; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
    '.webp': 'image/webp', '.ico': 'image/x-icon', '.webmanifest': 'application/manifest+json', '.pdf': 'application/pdf',
    '.kmz': 'application/vnd.google-earth.kmz', '.kml': 'application/vnd.google-earth.kml+xml', '.zip': 'application/zip',
    '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    '.woff2': 'font/woff2', '.woff': 'font/woff', '.csv': 'text/csv; charset=utf-8', '.wasm': 'application/wasm',
}


class Pedido(http.server.SimpleHTTPRequestHandler):
    extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map, **TIPOS)

    def do_GET(self):                                   # /api/gis/…: busca na base GIS (gis/api_gis.py)
        if self.path.startswith('/api/gis/') or self.path.startswith('/api/vao/'):   # /api/vao/…: vão da rede (gis/api_vao.py)
            import json
            import urllib.parse
            u = urllib.parse.urlsplit(self.path)
            try:
                if self.path.startswith('/api/vao/'):
                    from gis import api_vao as api
                else:
                    from gis import api_gis as api
                cod, corpo = api.trata(u.path, urllib.parse.parse_qs(u.query))
            except Exception as e:                      # (sem a pasta gis ou sem o índice: a página avisa)
                cod, corpo = 500, {'ok': False, 'msg': str(e)}
            dados = json.dumps(corpo, ensure_ascii=False).encode('utf-8')
            self.send_response(cod)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)
            return
        super().do_GET()

    def translate_path(self, path):                     # imagens da rede (tiles): fora do OneDrive (~200 mil arquivos)
        p = path.split('?', 1)[0].split('#', 1)[0]
        if p.startswith('/dados/tiles/'):
            import urllib.parse
            rel = urllib.parse.unquote(p[len('/dados/tiles/'):])
            partes = [x for x in rel.split('/') if x and x not in ('.', '..')]
            return os.path.join(PASTA_TILES, *partes)
        return super().translate_path(path)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-cache')   # (arquivo trocado na pasta aparece no próximo F5)
        super().end_headers()

    def log_message(self, *a):                          # (sem uma linha por arquivo na janela)
        pass


class Servidor(http.server.ThreadingHTTPServer):
    request_queue_size = 256      # (rajadas de tiles do mapa: com a fila padrão de 5 o Windows recusava conexões)
    daemon_threads = True


def porta_livre(p):
    for q in range(p, p + 20):
        with socket.socket() as s:
            try:
                s.bind(('127.0.0.1', q))
                return q
            except OSError:
                continue
    raise SystemExit('Nenhuma porta livre entre %d e %d.' % (p, p + 19))


def main():
    if not os.path.isfile(os.path.join(SITE, 'index.html')):
        raise SystemExit('Não achei a pasta "site" ao lado deste arquivo (descompacte o zip inteiro).')
    porta = porta_livre(int(sys.argv[1]) if len(sys.argv) > 1 else 8765)
    srv = Servidor(('127.0.0.1', porta), functools.partial(Pedido, directory=SITE))
    url = 'http://localhost:%d/central/' % porta
    print('ARGOS rodando em %s' % url)
    print('Deixe esta janela aberta enquanto usa. Para parar: feche a janela ou Ctrl+C.')
    if '--sem-navegador' not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
