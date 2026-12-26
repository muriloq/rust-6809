"""Locate current Orbital disks and archived builds with their original names."""
import json
from pathlib import Path


def disk_name(mode):
    return {'pmode3': 'orbitp3.dsk', 'pmode4': 'orbitp4.dsk'}.get(mode, 'orbital-patrol.dsk')


def disk_path(build):
    build = Path(build)
    manifest = json.loads((build / 'manifest.json').read_text())
    return build / manifest.get('disk_filename', 'orbital-patrol.dsk')


def launch_name(files):
    return 'ORBIT' if 'ORBIT.BAS' in files else 'DEMO'
