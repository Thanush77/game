"""Wire format: each message is a 4-byte big-endian length followed by UTF-8 JSON.

Every message is a JSON object with a "type" field:

    worker -> coordinator   hello {worker_id}, request, result {job_id, lease, value, elapsed}
    coordinator -> worker   welcome, job {job_id, lease, start, end}, wait {seconds}, ack {accepted}, shutdown
"""
from __future__ import annotations

import json
import socket
import struct

MAX_MESSAGE = 1 << 20
_HEADER = struct.Struct(">I")


class ConnectionClosed(Exception):
    """The peer closed the connection."""


def send(sock: socket.socket, message: dict) -> None:
    data = json.dumps(message, separators=(",", ":")).encode()
    if len(data) > MAX_MESSAGE:
        raise ValueError(f"message of {len(data)} bytes exceeds {MAX_MESSAGE}")
    sock.sendall(_HEADER.pack(len(data)) + data)


def _recv_exactly(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionClosed()
        buf += chunk
    return bytes(buf)


def recv(sock: socket.socket) -> dict:
    (length,) = _HEADER.unpack(_recv_exactly(sock, _HEADER.size))
    if length > MAX_MESSAGE:
        raise ValueError(f"message of {length} bytes exceeds {MAX_MESSAGE}")
    message = json.loads(_recv_exactly(sock, length))
    if not isinstance(message, dict) or not isinstance(message.get("type"), str):
        raise ValueError("malformed message")
    return message
