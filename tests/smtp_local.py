"""Servidor SMTP mínimo y local para las pruebas: recibe correos de verdad y los guarda en memoria."""
import smtplib
import socket
import socketserver
from contextlib import contextmanager
from types import SimpleNamespace
import threading
from email import message_from_bytes, policy


class _Atender(socketserver.StreamRequestHandler):
    def handle(self):
        self.wfile.write(b"220 prueba\r\n")
        remitente, destinos = None, []
        while linea := self.rfile.readline():
            orden = linea.strip().upper()
            if orden.startswith((b"EHLO", b"HELO")):
                self.wfile.write(b"250 prueba\r\n")
            elif orden.startswith(b"MAIL FROM"):
                remitente = linea.split(b":", 1)[1].strip()
                self.wfile.write(b"250 ok\r\n")
            elif orden.startswith(b"RCPT TO"):
                destinos.append(linea.split(b":", 1)[1].strip().strip(b"<>").decode())
                self.wfile.write(b"250 ok\r\n")
            elif orden == b"DATA":
                self.wfile.write(b"354 fin con .\r\n")
                cuerpo = b""
                while (l := self.rfile.readline()) not in (b".\r\n", b""):
                    cuerpo += l[1:] if l.startswith(b"..") else l
                self.server.recibidos.append({"remitente": remitente, "destinos": destinos,
                                              "mensaje": message_from_bytes(cuerpo, policy=policy.default)})
                self.wfile.write(b"250 recibido\r\n")
            elif orden == b"QUIT":
                self.wfile.write(b"221 adios\r\n")
                return
            else:
                self.wfile.write(b"250 ok\r\n")


class ServidorSMTP(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Atender)
        self.recibidos = []
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @property
    def puerto(self) -> int:
        return self.server_address[1]


@contextmanager
def servidor_local(monkeypatch):
    """Usa el mismo diálogo SMTP por socketpair si el entorno prohíbe abrir puertos."""
    try:
        servidor = ServidorSMTP()
    except PermissionError:
        local = SimpleNamespace(puerto=2525, recibidos=[])

        def conectar(cliente, host, port, timeout):
            assert (host, port) == ("127.0.0.1", local.puerto)
            salida, entrada = socket.socketpair()
            salida.settimeout(timeout)

            def atender():
                with entrada:
                    _Atender(entrada, (host, port), local)

            threading.Thread(target=atender, daemon=True).start()
            return salida

        monkeypatch.setattr(smtplib.SMTP, "_get_socket", conectar)
        yield local
    else:
        with servidor:
            try:
                yield servidor
            finally:
                servidor.shutdown()
