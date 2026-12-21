"""Independent hand-assembled PE for the exact RDX atomic, no game bytes."""
from pathlib import Path
import struct
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Scripts'))
from check_jsnow_delay_import_metadata import owned_pe,rva_offset


def fixture(address=None):
    raw=bytearray(owned_pe(delay=False));struct.pack_into('<H',raw,0x96,0x22)
    struct.pack_into('<II',raw,0x98+112,0,0)  # No export table in this process.
    code=bytearray.fromhex('4883ec28')
    if address is None:
        code+=b'\x48\x8d\x15'+struct.pack('<i',0x2280-(0x1000+len(code)+7))
    else:code+=b'\xba'+struct.pack('<I',address)
    code+=bytes.fromhex('b8fffffffff00fc10283f807')
    branches=[len(code)];code+=b'\x75\x00'
    code+=bytes.fromhex('833a06');branches.append(len(code));code+=b'\x75\x00'
    def exit_call(value):
        nonlocal code
        code+=b'\xb9'+struct.pack('<I',value)
        code+=b'\xff\x15'+struct.pack('<i',0x20a0-(0x1000+len(code)+6))
    exit_call(0);failure=len(code);exit_call(1)
    for branch in branches:code[branch+1]=failure-(branch+2)
    raw[rva_offset(0x1000):rva_offset(0x1000)+len(code)]=code
    struct.pack_into('<I',raw,rva_offset(0x2280),7)
    return bytes(raw)
