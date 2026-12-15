"""External keyboard stimulus synchronized by the existing OS-9 GDB observer.

The guest marker is test-only external assembly. Only emulated key state is
changed here: no guest instructions, process RAM, registers or results are set.
"""
import json
from bench_measure import monitor
from coco import RunnerError


def keys_for(vector):
    protocol = vector.get('keyboard_protocol')
    if (not isinstance(protocol, dict) or type(protocol.get('version')) is not int
            or protocol.get('version') != 1):
        raise RunnerError('unknown OS-9 keyboard protocol')
    keys = protocol.get('keys')
    if not isinstance(keys, list) or len(keys) != 3 or any(
            type(key) is not int or not (32 <= key < 127 or key == 13) for key in keys):
        raise RunnerError('keyboard protocol requires three printable ASCII keys or Enter')
    return keys


def require_completion(record):
    if (record.get('status') == 'PASS'
            and not record.get('resources', {}).get('keyboard_protocol_complete')):
        raise RunnerError('matching output without complete external keyboard protocol')


def observe(remote, vector, trace=None, legacy_keyboard=False):
    keys = keys_for(vector)
    if monitor(remote, 'input version') != 'coco-input-v1':
        raise RunnerError('OS-9 keyboard tests require the input-enabled XRoar')

    def command(text):
        response = monitor(remote, text)
        if response:
            raise RunnerError('external keyboard command failed: ' + response)

    command('input reset')
    command('input buttons 0')
    if remote.command('Z2,ff7d,1') != 'OK':
        raise RunnerError('OS-9 keyboard marker watchpoint unavailable')
    events = []
    held = None
    def save(state):
        if trace is not None:
            trace.write_text(json.dumps(dict(state=state, events=events), indent=2)+'\n')
    save('attached')
    try:
        for expected in range(1, 8):
            save('waiting for phase '+str(expected))
            if remote.command('c') != 'S05':
                raise RunnerError('OS-9 keyboard marker missing')
            registers = remote.registers()
            phase = registers['a']
            event = dict(phase=phase, action='observed', registers=registers)
            events.append(event)
            save('observed phase '+str(phase))
            if registers['x'] != phase:
                raise RunnerError('malformed OS-9 keyboard marker')
            if phase == 7:
                if held is not None:
                    command('input reset')
                event['action'] = 'finish'
                save('complete' if expected == 7 else 'early finish')
                return dict(keyboard_protocol_complete=expected == 7,
                            external_keyboard_events=events, keys=keys,
                            keyboard_layout='CoCo 1/2 OS-9' if legacy_keyboard else 'CoCo 3 OS-9')
            if phase != expected:
                raise RunnerError(f'keyboard phase {phase}, expected {expected}')
            if phase & 1:
                held = keys[(phase - 1) // 2]
                # XRoar's Unicode chords follow BASIC. CoCoIO's Level I
                # alphabetic shift convention is the reverse of CoCo 3 VTIO's.
                stimulus = held ^ 32 if legacy_keyboard and (65 <= held <= 90 or 97 <= held <= 122) else held
                command(f'input key {stimulus} 1')
                action = 'press'
            else:
                command('input reset')
                action = 'release'
            event.update(action=action, key=held, matrix=monitor(remote,'input matrix'))
            if action == 'press': event['unicode_stimulus'] = stimulus
            save('delivered phase '+str(phase))
    finally:
        remote.command('z2,ff7d,1')
    raise RunnerError('OS-9 keyboard protocol did not finish')
