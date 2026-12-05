"""A finite arithmetic table served through ordinary aligned file reads.

This is a time/space tradeoff experiment, not a CPU or GPU executor. Generation
runs locally. At runtime the client addresses pages and propagates carries;
the file server returns bytes generated earlier.
"""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

PAGE_BYTES = 4096
TABLE_BYTES = 256 * 256 * 2 * 2
Fetch = Callable[[int], Awaitable[bytes]]


def bounded_integer(value: int, maximum: int) -> None:
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError("integer outside the finite table domain")


def make_table() -> bytes:
    table = bytearray(TABLE_BYTES)
    for a in range(256):
        for b in range(256):
            for carry in range(2):
                address = (a << 10) | (b << 2) | (carry << 1)
                total = a + b + carry
                table[address] = total & 255
                table[address + 1] = total >> 8
    return bytes(table)


def address(a: int, b: int, carry: int) -> tuple[int, int]:
    bounded_integer(a, 255)
    bounded_integer(b, 255)
    bounded_integer(carry, 1)
    index = (a << 10) | (b << 2) | (carry << 1)
    return index & ~(PAGE_BYTES - 1), index & (PAGE_BYTES - 1)


def decode(page: bytes, slot: int) -> tuple[int, int]:
    if type(page) is not bytes or len(page) != PAGE_BYTES:
        raise ValueError("file response is not one complete table page")
    if type(slot) is not int or slot < 0 or slot > PAGE_BYTES - 2 or slot & 1:
        raise ValueError("invalid result offset")
    if page[slot + 1] > 1:
        raise ValueError("invalid carry value in file response")
    return page[slot], page[slot + 1]


async def add_u32(a: int, b: int, fetch: Fetch, *, prefetch: bool) -> tuple[int, int]:
    bounded_integer(a, 0xFFFFFFFF)
    bounded_integer(b, 0xFFFFFFFF)
    pages: dict[int, bytes] = {}
    if prefetch:
        # A whole page contains both possible carry inputs. Its address does
        # NOT depend on incoming carry: byte requests can be issued together.
        # This prevents a misleading claim of four unavoidable round trips.
        offsets = sorted({address((a >> shift) & 255, 0, 0)[0]
                          for shift in range(0, 32, 8)})
        values = await asyncio.gather(*(fetch(offset) for offset in offsets))
        pages = dict(zip(offsets, values))
    result = carry = 0
    for shift in range(0, 32, 8):
        offset, slot = address((a >> shift) & 255, (b >> shift) & 255, carry)
        page = pages[offset] if prefetch else await fetch(offset)
        value, carry = decode(page, slot)
        result |= value << shift
    return result, carry


def complete_table_storage(input_bits: int, output_bytes: int) -> int:
    bounded_integer(input_bits, 256)
    bounded_integer(output_bytes, 4096)
    if not output_bytes:
        raise ValueError("result must have at least one byte")
    return (1 << input_bits) * output_bytes
