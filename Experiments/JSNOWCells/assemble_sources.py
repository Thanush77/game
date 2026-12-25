"""Rebuild the Xcode target's combined Swift source without touching app data."""
from pathlib import Path

def assemble():
    source = Path(__file__).resolve().parent / 'Sources'
    order = ['Core', 'Normals', 'Prepare', 'App', 'TestApp', 'Actors',
             'Telegram', 'OpenWorld', 'Surface', 'Import', 'GTAIntake', 'Drive', 'Playback', 'Alive', 'Shadow', 'Body', 'Real', 'Rate', 'Road', 'Asphalt', 'Sea', 'Smoke', 'Saltline', 'Life', 'Film', 'Store', 'StoreScreen']
    combined = b''.join((source / (name + '.swift')).read_bytes() for name in order)
    target = source / 'CellsApp.swift'
    if target.read_bytes() != combined:
        target.write_bytes(combined)
    sim = source.parent.parent / 'ProvingGround' / 'sim'
    for name, content in [('pg_sim.cpp', (sim / 'pg_sim.cpp').read_bytes() + b'\n' + (sim / 'ow_sim.cpp').read_bytes()),
                          ('pg_sim.h', (sim / 'pg_sim.h').read_bytes())]:
        destination = source / name
        if not destination.exists() or destination.read_bytes() != content:
            destination.write_bytes(content)

if __name__ == '__main__':
    assemble()
