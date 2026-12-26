"""Small async HTTP/HTTPS client."""
import asyncio
import ssl

try:
    import guard
except ImportError:  # running the tests on a computer
    guard = None

LIMIT = 1500000  # largest body accepted (album art)


def split_url(url):
    """'https://host:8/p?q' -> (secure, host, port, path)."""
    scheme, _, rest = url.partition("://")
    if scheme not in ("http", "https") or not rest:
        raise ValueError("bad url")
    cut = min([i for i in (rest.find("/"), rest.find("?")) if i >= 0] or [len(rest)])
    host, path = rest[:cut], rest[cut:] or "/"
    if not path.startswith("/"):
        path = "/" + path
    secure = scheme == "https"
    port = 443 if secure else 80
    if ":" in host:
        host, _, number = host.partition(":")
        port = int(number)
    return secure, host, port, path


def quote(text):
    safe = b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.~"
    return "".join(chr(b) if b in safe else "%%%02X" % b for b in text.encode())


async def _open(secure, host, port):
    if guard:
        guard.mark(guard.CONNECTING)
    if not secure:
        return await asyncio.open_connection(host, port)
    # WiiM devices use self-signed certificates, and nothing secret is sent
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return await asyncio.open_connection(host, port, ssl=context, server_hostname=host)


def _close(writer):
    try:
        # MicroPython's StreamWriter.close() does nothing; the socket is .s
        getattr(writer, "s", writer).close()
    except OSError:
        pass


async def _response(reader):
    """Return (status, headers, body, reusable)."""
    line = await reader.readline()
    if not line.startswith(b"HTTP/"):
        raise OSError("no response")
    status = int(line.split()[1])
    headers = {}
    while True:
        line = await reader.readline()
        if line in (b"\r\n", b"\n"):
            break
        if not line:
            raise OSError("closed in headers")
        key, _, value = line.decode("utf-8").partition(":")
        headers[key.strip().lower()] = value.strip()

    body = bytearray()
    reusable = headers.get("connection", "").lower() != "close"
    if headers.get("transfer-encoding", "").lower() == "chunked":
        while True:
            size = int((await reader.readline()).split(b";")[0], 16)
            if not size:
                await reader.readline()
                break
            if len(body) + size > LIMIT:
                raise ValueError("too large")
            body += await reader.readexactly(size)
            await reader.readexactly(2)
    else:
        length = int(headers.get("content-length", -1))
        if length > LIMIT:
            raise ValueError("too large")
        if length < 0:
            reusable = False
        while length < 0 or len(body) < length:
            part = await reader.read(4096 if length < 0 else min(4096, length - len(body)))
            if not part:
                if length < 0:
                    break
                raise OSError("closed early")
            body += part
            if len(body) > LIMIT:
                raise ValueError("too large")
    return status, headers, bytes(body), reusable


def _request(host, path, keep):
    return ("GET %s HTTP/1.1\r\nHost: %s\r\nUser-Agent: presto-wiim\r\nConnection: %s\r\n\r\n"
            % (path, host, "keep-alive" if keep else "close")).encode()


class Persistent:
    """One kept-alive connection to one host; requests are serialised."""

    def __init__(self, secure=True, port=443):
        self.secure, self.port, self.host = secure, port, ""
        self.streams = None
        self.lock = asyncio.Lock()

    def close(self):
        if self.streams:
            _close(self.streams[1])
        self.streams = None

    async def _once(self, path):
        if not self.streams:
            self.streams = await _open(self.secure, self.host, self.port)
        reader, writer = self.streams
        writer.write(_request(self.host, path, True))
        await writer.drain()
        status, _, body, reusable = await _response(reader)
        if not reusable:
            self.close()
        if status != 200:
            raise OSError("HTTP %d" % status)
        return body

    async def get(self, host, path, timeout=8):
        async with self.lock:
            if host != self.host:
                self.close()
                self.host = host
            fresh = not self.streams
            while True:
                try:
                    return await asyncio.wait_for(self._once(path), timeout)
                except Exception:
                    self.close()
                    if fresh:
                        raise
                    fresh = True  # the server dropped an idle connection: retry once


async def fetch(url, timeout=12):
    """One-off GET following redirects. Returns the body."""
    for _ in range(4):
        secure, host, port, path = split_url(url)

        async def once():
            reader, writer = await _open(secure, host, port)
            try:
                writer.write(_request(host, path, False))
                await writer.drain()
                return await _response(reader)
            finally:
                _close(writer)

        status, headers, body, _ = await asyncio.wait_for(once(), timeout)
        if status in (301, 302, 303, 307, 308):
            target = headers.get("location", "")
            url = target if "://" in target else url[:url.find("/", 8)] + target
            continue
        if status != 200:
            raise OSError("HTTP %d" % status)
        return body
    raise OSError("too many redirects")
