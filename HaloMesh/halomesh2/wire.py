"""Binary messages: an 8-byte prefix (JSON header length, payload length), the JSON header, then raw bytes.

    node -> display     hello {node_id}, ready, result {frame, tile, render_ms, raw, compressed} + pixels
    display -> node     welcome, prepare {width, height}, tile {frame, tile, y0, y1, width, height, t, angle,
                        layers, compress}, bye
"""
from __future__ import annotations

import json
import socket
import struct

_LENGTHS = struct.Struct(">II")
MAX_HEADER = 1 << 16
MAX_PAYLOAD = 64 << 20


class ConnectionClosed(Exception):
    """The peer closed the connection."""


def send(sock: socket.socket, header: dict, payload: bytes = b"") -> None:
    data = json.dumps(header, separators=(",", ":")).encode()
    if len(data) > MAX_HEADER or len(payload) > MAX_PAYLOAD:
        raise ValueError("message too large")
    sock.sendall(_LENGTHS.pack(len(data), len(payload)) + data + payload)


def _read(sock: socket.socket, n: int) -> bytes:
    buf = bytearray(n)
    view = memoryview(buf)
    got = 0
    while got < n:
        k = sock.recv_into(view[got:], n - got)
        if k == 0:
            raise ConnectionClosed()
        got += k
    return bytes(buf)


def recv(sock: socket.socket) -> tuple[dict, bytes]:
    header_length, payload_length = _LENGTHS.unpack(_read(sock, _LENGTHS.size))
    if header_length > MAX_HEADER or payload_length > MAX_PAYLOAD:
        raise ValueError("message too large")
    header = json.loads(_read(sock, header_length))
    if not isinstance(header, dict) or not isinstance(header.get("type"), str):
        raise ValueError("malformed header")
    return header, _read(sock, payload_length)
