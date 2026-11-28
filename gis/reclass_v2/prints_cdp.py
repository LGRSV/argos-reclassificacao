# Abre o mapa_conferencia.html no Edge headless (porta 9450, perfil próprio no scratchpad), tira um print por alimentador
# (Depois e Antes) e fecha o Edge. Cliente CDP em Python puro (WebSocket feito à mão, sem bibliotecas).
# Uso: py -3 -X utf8 prints_cdp.py <pasta do perfil> [AL01020023 ...]
import base64
import json
import os
import socket
import struct
import subprocess
import sys
import time
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
PORTA = 9450
EDGE = [r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe', r'C:\Program Files\Microsoft\Edge\Application\msedge.exe']


class WS:
    def __init__(self, url):
        assert url.startswith('ws://')
        hostport, path = url[5:].split('/', 1)
        host, port = hostport.split(':')
        self.s = socket.create_connection((host, int(port)), timeout=60)
        chave = base64.b64encode(os.urandom(16)).decode()
        req = ('GET /%s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
               'Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n') % (path, hostport, chave)
        self.s.sendall(req.encode())
        resp = b''
        while b'\r\n\r\n' not in resp:
            resp += self.s.recv(4096)
        if b' 101 ' not in resp.split(b'\r\n')[0]:
            raise RuntimeError(resp[:200])
        self.buf = resp.split(b'\r\n\r\n', 1)[1]
        self.id = 0

    def _ler(self, n):
        while len(self.buf) < n:
            d = self.s.recv(1 << 20)
            if not d:
                raise RuntimeError('conexão fechada')
            self.buf += d
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def envia(self, txt):
        dados = txt.encode()
        cab = bytearray([0x81])
        n = len(dados)
        if n < 126:
            cab.append(0x80 | n)
        elif n < 65536:
            cab.append(0x80 | 126)
            cab += struct.pack('>H', n)
        else:
            cab.append(0x80 | 127)
            cab += struct.pack('>Q', n)
        m = os.urandom(4)
        cab += m
        self.s.sendall(bytes(cab) + bytes(b ^ m[i % 4] for i, b in enumerate(dados)))

    def recebe(self):
        partes = b''
        while True:
            b1, b2 = self._ler(2)
            n = b2 & 0x7f
            if n == 126:
                n = struct.unpack('>H', self._ler(2))[0]
            elif n == 127:
                n = struct.unpack('>Q', self._ler(8))[0]
            dados = self._ler(n)
            partes += dados
            if b1 & 0x80:
                return partes.decode('utf-8', 'replace')

    def cmd(self, metodo, **params):
        self.id += 1
        meu = self.id
        self.envia(json.dumps(dict(id=meu, method=metodo, params=params)))
        while True:
            r = json.loads(self.recebe())
            if r.get('id') == meu:
                if 'error' in r:
                    raise RuntimeError(r['error'])
                return r.get('result', {})


def main():
    perfil = sys.argv[1]
    als = sys.argv[2:]
    os.makedirs(perfil, exist_ok=True)
    edge = next(e for e in EDGE if os.path.isfile(e))
    proc = subprocess.Popen([edge, '--headless=new', '--remote-debugging-port=%d' % PORTA, '--user-data-dir=' + perfil,
                             '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--window-size=1400,900',
                             'about:blank'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                lst = json.loads(urllib.request.urlopen('http://127.0.0.1:%d/json' % PORTA, timeout=2).read())
                pag = next(x for x in lst if x.get('type') == 'page')
                break
            except Exception:
                time.sleep(0.5)
        ws = WS(pag['webSocketDebuggerUrl'])
        ws.cmd('Page.enable')
        ws.cmd('Emulation.setDeviceMetricsOverride', width=1400, height=900, deviceScaleFactor=1, mobile=False)
        destino = os.path.join(AQUI, 'prints')
        os.makedirs(destino, exist_ok=True)
        base = 'file:///' + os.path.join(AQUI, 'mapa_conferencia.html').replace(os.sep, '/')
        for al in als:
            zoom = ''
            if '@' in al:                          # AL01020023@lat,lon,z: print de perto (só Depois)
                al, zoom = al.split('@')
            for modo in ((',depois,' + zoom,) if zoom else ('', ',antes')):
                ws.cmd('Page.navigate', url=base + '#' + al + modo)
                time.sleep(1.0)
                ws.cmd('Page.reload', ignoreCache=False)
                for _ in range(40):
                    r = ws.cmd('Runtime.evaluate', expression='!!window.__pronto', returnByValue=True)
                    if r.get('result', {}).get('value'):
                        break
                    time.sleep(0.5)
                time.sleep(6)                      # satélite
                img = ws.cmd('Page.captureScreenshot', format='png')['data']
                nome = '%s_%s.png' % (al, 'zoom_' + zoom.replace(',', '_') if zoom else 'antes' if modo else 'depois')
                with open(os.path.join(destino, nome), 'wb') as f:
                    f.write(base64.b64decode(img))
                print('print', nome, flush=True)
        try:
            ws.cmd('Browser.close')
        except Exception:
            pass
    finally:
        time.sleep(1)
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(10)
            except Exception:
                proc.kill()
        # processos filhos do Edge com este perfil (só eles; o Edge do usuário não é tocado)
        ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | Where-Object { $_.CommandLine -like '*%s*' } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }") % perfil.replace("'", "''")
        subprocess.run(['powershell', '-NoProfile', '-Command', ps], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    main()
