#!/usr/bin/env python3
"""Test the real native transport against bounded original localhost fixtures.

Does not contact an iPhone or establish JIT/offline GTA startup capability.
"""
import json
from pathlib import Path
import plistlib
import socket
import struct
import subprocess
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'Reports/local/direct-service-20261003'
OUTPUT.mkdir(parents=True, exist_ok=True)
MAIN = '''import Foundation
import Darwin
@main struct FixtureClient {
    static func main() throws {
        let endpoint = DirectDeviceServiceProbe.Endpoint(interface: "fixture",
            address: "127.0.0.1", family: AF_INET, port: UInt16(CommandLine.arguments[1])!)
        let result = DirectDeviceServiceProbe.check(endpoint, timeoutSeconds: 0.25)
        print(String(data: try JSONEncoder().encode(result), encoding: .utf8)!)
    }
}
'''


def framed(fields):
    data = plistlib.dumps(fields)
    return struct.pack('>I', len(data)) + data


def exact(connection, length):
    data = b''
    while len(data) < length:
        chunk = connection.recv(length - len(data))
        if not chunk:
            raise RuntimeError('Request truncated')
        data += chunk
    return data


def serve(listener, mode, errors):
    try:
        with listener:
            connection, _ = listener.accept()
            with connection:
                connection.settimeout(2)
                size = struct.unpack('>I', exact(connection, 4))[0]
                assert 0 < size < 65536
                request = plistlib.loads(exact(connection, size))
                assert request == {'Label': 'PCGameRuntime', 'Request': 'QueryType'}
                if mode == 'timeout':
                    time.sleep(0.45)
                    return
                if mode == 'eof':
                    return
                if mode == 'oversized':
                    connection.sendall(struct.pack('>I', 65537))
                    return
                if mode == 'empty':
                    connection.sendall(bytes(4))
                    return
                if mode == 'malformed':
                    connection.sendall(struct.pack('>I', 3) + b'\x00\xff\x00')
                    return
                fields = {'Request': 'QueryType', 'Type': 'com.apple.mobile.lockdown'}
                if mode == 'wrong-service':
                    fields['Type'] = 'unrelated-service'
                payload = framed(fields)
                # Exercise fragmented headers and payloads, not one recv == frame.
                for position in range(0, len(payload), 7):
                    connection.sendall(payload[position:position + 7])
                    time.sleep(0.001)
    except Exception as error:
        errors.append(str(error))


with tempfile.TemporaryDirectory(prefix='pcgr-direct-service-') as temporary:
    folder = Path(temporary)
    (folder / 'Main.swift').write_text(MAIN)
    binary = folder / 'fixture-client'
    subprocess.run(['xcrun', 'swiftc', '-Onone', '-o', str(binary),
                    str(ROOT / 'PCGameRuntime/App/DirectDeviceServiceProbe.swift'),
                    str(folder / 'Main.swift')], check=True)
    results = []
    expected = {'confirmed': 'queryType', 'wrong-service': 'serviceIdentity',
                'oversized': 'responseSize', 'empty': 'responseSize',
                'malformed': 'propertyList', 'timeout': 'responseHeader', 'eof': 'responseHeader'}
    for mode, stage in expected.items():
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        port = listener.getsockname()[1]
        errors = []
        worker = threading.Thread(target=serve, args=(listener, mode, errors))
        worker.start()
        value = json.loads(subprocess.check_output([str(binary), str(port)], timeout=3))
        worker.join(timeout=3)
        assert not worker.is_alive() and not errors, (mode, errors)
        assert value['stage'] == stage, (mode, value)
        assert value['lockdownConfirmed'] is (mode == 'confirmed'), (mode, value)
        if mode == 'timeout':
            assert value['status'] == 'timedOut' and value['elapsedSeconds'] < 0.8, value
        results.append({'fixture': mode, 'result': value})
    # An allocated but non-listening port must fail promptly; TCP success alone
    # must never qualify a different or absent service.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(('127.0.0.1', 0))
        value = json.loads(subprocess.check_output([str(binary), str(listener.getsockname()[1])], timeout=3))
        assert value['stage'] == 'connect' and not value['lockdownConfirmed'], value
        results.append({'fixture': 'refused', 'result': value})
    report = {'status': 'HOST_PROTOCOL_FIXTURES_PASS', 'fixtures': results,
              'physicalDeviceTested': False, 'jitReadinessProven': False,
              'fiveToTenSecondOfflineGtaStartupProven': False}
    (OUTPUT / 'host-protocol-tests.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"PASS: {len(results)} native protocol/error/deadline fixtures; no physical iPhone claim.")
