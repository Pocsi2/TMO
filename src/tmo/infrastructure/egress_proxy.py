"""Minimal loopback HTTP CONNECT proxy that pins each public DNS result."""

from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
from tmo.infrastructure.access_forensics import stage
from urllib.parse import urlsplit


class EgressDenied(PermissionError):
    """An outbound browser request violates the destination policy."""


class PinnedEgressProxy:
    """HTTP/HTTPS proxy with a per-connection DNS check and pinned socket IP.

    The proxy resolves each requested host once, rejects mixed or non-global
    address sets, and opens the socket to one validated numeric result. Chromium
    keeps the hostname in CONNECT and therefore in the TLS SNI/certificate check.
    """

    MAX_HEADER_BYTES = 64 * 1024
    ALLOWED_PORTS = {80, 443}
    HTTP_PORTS = {80}
    CONNECT_PORTS = {443}

    def __init__(self, *, host: str = "127.0.0.1", port: int = 0, max_connections: int = 16,
                 operation_timeout_seconds: float = 5.0) -> None:
        if not 1 <= max_connections <= 256 or not 0.1 <= operation_timeout_seconds <= 60:
            raise ValueError("proxy connection cap and timeout are outside their supported bounds")
        self._host = host
        self._port = port
        self._server: asyncio.AbstractServer | None = None
        self._max_connections = max_connections
        self._active_connections = 0
        self._operation_timeout_seconds = operation_timeout_seconds

    @property
    def address(self) -> str:
        if self._server is None or not self._server.sockets:
            raise RuntimeError("proxy has not started")
        port = self._server.sockets[0].getsockname()[1]
        return f"http://{self._host}:{port}"

    async def start(self) -> "PinnedEgressProxy":
        self._server = await asyncio.start_server(
            self._handle_client, self._host, self._port, limit=self.MAX_HEADER_BYTES
        )
        return self

    async def close(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    async def __aenter__(self) -> "PinnedEgressProxy":
        return await self.start()

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.close()

    @staticmethod
    def normalize_ip(value: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
        address = ipaddress.ip_address(value.split("%", 1)[0])
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
            return address.ipv4_mapped
        return address

    @classmethod
    def require_public(cls, values: list[str] | tuple[str, ...]) -> tuple[str, ...]:
        if not values:
            raise EgressDenied("destination did not resolve to an address")
        normalized: list[str] = []
        for value in values:
            address = cls.normalize_ip(value)
            if not address.is_global:
                raise EgressDenied("destination resolution includes a non-public address")
            normalized.append(str(address))
        return tuple(dict.fromkeys(normalized))

    async def _resolve_public(self, host: str, port: int) -> tuple[str, ...]:
        try:
            literal = self.normalize_ip(host)
        except ValueError:
            literal = None
        if literal is not None:
            return self.require_public((str(literal),))
        loop = asyncio.get_running_loop()
        try:
            with stage("proxy_dns"):
                results = await asyncio.wait_for(
                    loop.getaddrinfo(host, port, type=socket.SOCK_STREAM),
                    timeout=self._operation_timeout_seconds,
                )
        except (OSError, UnicodeError, ValueError) as error:
            raise EgressDenied("destination DNS resolution failed") from error
        addresses = [result[4][0] for result in results]
        return self.require_public(tuple(dict.fromkeys(addresses)))

    async def _connect_pinned(self, address: str, port: int):
        with stage("proxy_tcp_connect"):
            return await asyncio.wait_for(
                asyncio.open_connection(address, port), timeout=self._operation_timeout_seconds
            )

    @staticmethod
    def _authority(value: str, default_port: int) -> tuple[str, int]:
        if value.startswith("["):
            closing = value.find("]")
            if closing < 0:
                raise EgressDenied("invalid IPv6 destination authority")
            host = value[1:closing]
            suffix = value[closing + 1 :]
            if suffix and not suffix.startswith(":"):
                raise EgressDenied("invalid destination authority")
            port = int(suffix[1:]) if suffix else default_port
        else:
            if value.count(":") > 1:
                raise EgressDenied("IPv6 destinations must use brackets")
            host, separator, raw_port = value.rpartition(":")
            if separator:
                port = int(raw_port)
            else:
                host, port = value, default_port
        if not host or not 1 <= port <= 65535:
            raise EgressDenied("invalid destination authority")
        return host, port

    async def _handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        if self._active_connections >= self._max_connections:
            writer.write(b"HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\nContent-Length: 0\r\n\r\n")
            try:
                await writer.drain()
            except OSError:
                pass
            writer.close()
            return
        self._active_connections += 1
        try:
            await self._serve_client(reader, writer)
        finally:
            self._active_connections -= 1

    async def _serve_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        upstream_writer: asyncio.StreamWriter | None = None
        try:
            raw_header = await asyncio.wait_for(
                reader.readuntil(b"\r\n\r\n"), timeout=10
            )
            if len(raw_header) > self.MAX_HEADER_BYTES:
                raise EgressDenied("request headers exceed size limit")
            lines = raw_header.decode("iso-8859-1").split("\r\n")
            parts = lines[0].split(" ", 2)
            if len(parts) != 3:
                raise EgressDenied("malformed proxy request")
            method, target, protocol = parts
            if protocol not in {"HTTP/1.0", "HTTP/1.1"}:
                raise EgressDenied("unsupported HTTP version")

            if method.upper() == "CONNECT":
                host, port = self._authority(target, 443)
                if port not in self.CONNECT_PORTS:
                    raise EgressDenied("HTTPS proxy tunnels are limited to port 443")
                addresses = await self._resolve_public(host, port)
                upstream_reader, upstream_writer = await self._connect_pinned(addresses[0], port)
                writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                await writer.drain()
                await self._pipe_bidirectional(reader, writer, upstream_reader, upstream_writer)
                return

            parsed = urlsplit(target)
            if parsed.scheme.lower() != "http" or not parsed.hostname:
                raise EgressDenied("only absolute HTTP requests or HTTPS CONNECT are supported")
            port = parsed.port or 80
            if port not in self.HTTP_PORTS:
                raise EgressDenied("HTTP proxy requests are limited to port 80")
            host = parsed.hostname
            host_header = next(
                (line.split(":", 1)[1].strip() for line in lines[1:] if line.lower().startswith("host:")),
                None,
            )
            expected_hosts = {host.lower(), f"{host.lower()}:{port}"}
            if host_header is None or host_header.lower() not in expected_hosts:
                raise EgressDenied("HTTP Host header does not match proxy destination")
            addresses = await self._resolve_public(host, port)
            upstream_reader, upstream_writer = await self._connect_pinned(addresses[0], port)
            path = parsed.path or "/"
            if parsed.query:
                path += "?" + parsed.query
            forwarded = [f"{method} {path} {protocol}"]
            forwarded.extend(
                line for line in lines[1:-2]
                if line and not line.lower().startswith(("connection:", "proxy-connection:"))
            )
            forwarded.append("Connection: close")
            upstream_writer.write(("\r\n".join(forwarded) + "\r\n\r\n").encode("iso-8859-1"))
            await upstream_writer.drain()
            await self._pipe_bidirectional(reader, writer, upstream_reader, upstream_writer)
        except (EgressDenied, OSError, asyncio.TimeoutError, asyncio.IncompleteReadError,
                asyncio.LimitOverrunError, UnicodeError, ValueError):
            if not writer.is_closing():
                writer.write(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\nContent-Length: 0\r\n\r\n")
                try:
                    await writer.drain()
                except OSError:
                    pass
        finally:
            if upstream_writer is not None:
                upstream_writer.close()
                try:
                    await upstream_writer.wait_closed()
                except OSError:
                    pass
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    @staticmethod
    async def _pipe_bidirectional(
        client_reader: asyncio.StreamReader,
        client_writer: asyncio.StreamWriter,
        upstream_reader: asyncio.StreamReader,
        upstream_writer: asyncio.StreamWriter,
    ) -> None:
        async def copy(source: asyncio.StreamReader, destination: asyncio.StreamWriter) -> None:
            while chunk := await source.read(64 * 1024):
                destination.write(chunk)
                await destination.drain()
            if destination.can_write_eof():
                destination.write_eof()
                await destination.drain()

        tasks = {
            asyncio.create_task(copy(client_reader, upstream_writer)),
            asyncio.create_task(copy(upstream_reader, client_writer)),
        }
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        await asyncio.gather(*done, *pending, return_exceptions=True)


class BrowserRequestGuard:
    """Fail-closed Playwright route filter; proxy pins the actual destination."""

    @staticmethod
    def validate_url(url: str) -> None:
        parsed = urlsplit(url)
        if parsed.scheme.lower() not in {"http", "https"}:
            raise EgressDenied("browser request scheme is not allowed")
        if parsed.username is not None or parsed.password is not None:
            raise EgressDenied("credential-bearing browser URLs are not allowed")
        if not parsed.hostname:
            raise EgressDenied("browser request has no destination host")
        port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
        if port not in PinnedEgressProxy.ALLOWED_PORTS:
            raise EgressDenied("browser requests are limited to ports 80 and 443")
        host = parsed.hostname.lower().rstrip(".")
        if host == "localhost" or host.endswith(".localhost"):
            raise EgressDenied("localhost browser requests are blocked")
        try:
            address = PinnedEgressProxy.normalize_ip(host)
        except ValueError:
            address = None
        if address is not None:
            PinnedEgressProxy.require_public((str(address),))
        elif re.fullmatch(r"(?:0x[0-9a-f]+|[0-9]+)", host, flags=re.IGNORECASE):
            raise EgressDenied("ambiguous numeric browser host is blocked")

    async def handle(self, route) -> None:
        try:
            self.validate_url(route.request.url)
        except (EgressDenied, ValueError):
            await route.abort("blockedbyclient")
            return
        await route.continue_()
