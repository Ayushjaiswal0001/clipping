"""Loopback-only HTTP callback handling for owner-initiated Instagram OAuth."""

from __future__ import annotations

import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from socket import socket
from urllib.parse import parse_qs, urlsplit

from clipforge.oauth import MetaOAuth, OAuthError, TokenVault

MAX_CALLBACK_QUERY_BYTES = 8192
MAX_CALLBACK_REQUEST_SECONDS = 5.0
MAX_CALLBACK_REQUEST_BYTES = 16_384


@dataclass(frozen=True, slots=True)
class CallbackCompletion:
    username: str
    credential_id: str


class _LoopbackHTTPServer(HTTPServer):
    """Synchronous callback server that does not log untrusted request failures."""

    def handle_error(self, request, client_address) -> None:
        return


class _CallbackRequestReader:
    """Read bounded HTTP lines under one absolute per-request deadline."""

    def __init__(self, connection: socket, deadline: float) -> None:
        self.connection = connection
        self.deadline = deadline
        self.buffer = bytearray()
        self.bytes_read = 0

    def readline(self, limit: int = -1) -> bytes:
        line_limit = (
            MAX_CALLBACK_REQUEST_BYTES if limit < 0 else min(limit, MAX_CALLBACK_REQUEST_BYTES)
        )
        while True:
            newline = self.buffer.find(b"\n")
            if newline >= 0:
                length = newline + 1
                if length > line_limit:
                    raise ValueError("OAuth callback HTTP line exceeds its size limit")
                return self._take(length)
            if len(self.buffer) >= line_limit:
                raise ValueError("OAuth callback HTTP line exceeds its size limit")
            remaining_bytes = MAX_CALLBACK_REQUEST_BYTES - self.bytes_read
            if remaining_bytes <= 0:
                raise ValueError("OAuth callback request exceeds its size limit")
            remaining_time = self.deadline - time.monotonic()
            if remaining_time <= 0:
                raise TimeoutError("OAuth callback HTTP request timed out")
            self.connection.settimeout(remaining_time)
            chunk = self.connection.recv(min(4096, remaining_bytes))
            if not chunk:
                return self._take(len(self.buffer))
            self.bytes_read += len(chunk)
            self.buffer.extend(chunk)

    def _take(self, length: int) -> bytes:
        result = bytes(self.buffer[:length])
        del self.buffer[:length]
        return result

    def close(self) -> None:
        return


def process_callback_query(
    oauth: MetaOAuth,
    vault: TokenVault,
    query: str,
) -> CallbackCompletion:
    """Validate a Meta redirect query and store only a fully verified grant."""
    if len(query.encode("utf-8")) > MAX_CALLBACK_QUERY_BYTES:
        raise OAuthError("OAuth callback query is too large")
    try:
        parameters = parse_qs(query, keep_blank_values=True, max_num_fields=16)
    except ValueError as exc:
        raise OAuthError("OAuth callback query is malformed") from exc

    state = _single_parameter(parameters, "state")
    has_error = "error" in parameters
    has_code = "code" in parameters
    if has_error and has_code:
        oauth.consume_state(state)
        raise OAuthError("Instagram authorization callback was ambiguous")
    if has_error:
        _single_parameter(parameters, "error")
        oauth.consume_state(state)
        raise OAuthError("Instagram authorization was denied by the account owner")
    if not has_code:
        oauth.consume_state(state)
        raise OAuthError("OAuth callback did not contain an authorization code")

    code = _single_parameter(parameters, "code")
    grant = oauth.exchange_code(code=code, state=state)
    credential_id = oauth.store_verified_grant(grant, vault=vault)
    return CallbackCompletion(username=grant.username, credential_id=credential_id)


class LocalOAuthCallbackServer:
    """A bounded HTTP listener that accepts one callback on IPv4 loopback only."""

    def __init__(
        self,
        oauth: MetaOAuth,
        vault: TokenVault,
        redirect_uri: str,
        *,
        timeout_seconds: int = 300,
    ) -> None:
        if not 1 <= timeout_seconds <= 600:
            raise ValueError("OAuth callback timeout must be between 1 and 600 seconds")
        parsed = urlsplit(redirect_uri)
        if (
            parsed.scheme != "http"
            or parsed.hostname != "127.0.0.1"
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or not parsed.path.startswith("/")
        ):
            raise OAuthError("Interactive callback listener requires an HTTP 127.0.0.1 URI")
        try:
            port = parsed.port
        except ValueError as exc:
            raise OAuthError("OAuth callback URI has an invalid port") from exc
        if port is None or not 1 <= port <= 65535:
            raise OAuthError("OAuth callback URI must include a valid port")

        self.timeout_seconds = timeout_seconds
        self.completion: CallbackCompletion | None = None
        self.error: OAuthError | None = None
        self._finished = False
        self._request_deadline: float | None = None
        path = parsed.path

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def setup(self) -> None:
                deadline = owner._request_deadline
                if deadline is None:
                    deadline = time.monotonic() + timeout_seconds
                request_deadline = min(
                    deadline,
                    time.monotonic() + MAX_CALLBACK_REQUEST_SECONDS,
                )
                super().setup()
                self.rfile.close()
                self.rfile = _CallbackRequestReader(self.connection, request_deadline)

            def do_GET(self) -> None:
                request = urlsplit(self.path)
                if request.path != path:
                    self._respond(404, "This is not the configured ClipForge callback path.")
                    return
                try:
                    owner.completion = process_callback_query(oauth, vault, request.query)
                    body = (
                        "Instagram account verified for ClipForge. "
                        "You may close this page. Publishing remains disabled."
                    )
                    self._respond(200, body)
                except OAuthError as exc:
                    owner.error = exc
                    self._respond(
                        400,
                        "Authorization could not be completed. Check the ClipForge terminal.",
                    )
                except Exception as exc:
                    owner.error = OAuthError(
                        f"OAuth callback could not complete ({type(exc).__name__})"
                    )
                    self._respond(
                        500,
                        "Authorization could not be completed. Check the ClipForge terminal.",
                    )
                finally:
                    owner._finished = True

            def do_POST(self) -> None:
                self._respond(405, "Only the configured GET callback is supported.")

            def _respond(self, status: int, body: str) -> None:
                encoded = body.encode("utf-8")
                self.close_connection = True
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(encoded)))
                self.send_header("Connection", "close")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Security-Policy", "default-src 'none'")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(encoded)

            def log_message(self, format: str, *args: object) -> None:
                # Callback URLs contain one-time codes and state; never log request lines.
                return

        owner = self
        try:
            self._server = _LoopbackHTTPServer(("127.0.0.1", port), Handler)
        except OSError as exc:
            raise OAuthError("Could not bind the local OAuth callback port") from exc
        self._server.timeout = min(1, timeout_seconds)

    @property
    def address(self) -> tuple[str, int]:
        host, port = self._server.server_address[:2]
        return str(host), int(port)

    def serve(self) -> CallbackCompletion:
        """Wait for one callback until the configured timeout, then close the socket."""
        deadline = time.monotonic() + self.timeout_seconds
        self._request_deadline = deadline
        try:
            while not self._finished and time.monotonic() < deadline:
                self._server.timeout = min(1.0, deadline - time.monotonic())
                self._server.handle_request()
        finally:
            self.close()
        if self.error is not None:
            raise self.error
        if self.completion is None:
            raise OAuthError("Timed out waiting for the Instagram OAuth callback")
        return self.completion

    def close(self) -> None:
        self._server.server_close()


def _single_parameter(parameters: dict[str, list[str]], name: str) -> str:
    values = parameters.get(name, [])
    if len(values) != 1 or not values[0].strip():
        raise OAuthError(f"OAuth callback must contain exactly one non-empty {name}")
    return values[0]
