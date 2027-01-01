"""HTTP transport over a private Unix socket."""

import socket
from http.client import HTTPConnection


class UnixHTTPConnection(HTTPConnection):

    def __init__(self, socket_path, timeout=120):
        super().__init__("localhost", timeout=timeout)
        self.socket_path = str(socket_path)

    def connect(self):
        sock = socket.socket(
            socket.AF_UNIX,
            socket.SOCK_STREAM,
        )

        sock.settimeout(self.timeout)

        try:
            sock.connect(self.socket_path)
        except BaseException:
            sock.close()
            raise

        self.sock = sock
