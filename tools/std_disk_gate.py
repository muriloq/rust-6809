"""Test-only BASIC handshake: execution starts after GDB installs its probes."""
from ebdt_disk import disk_image,read_files
READY=0x17f0
GO=0x17f1
PREFIX=b'3 POKE &H17F1,0\r4 POKE &H17F0,90\r5 IF PEEK(&H17F1)<>165 THEN 4\r'

def prepare(image, entry='TEST.BAS'):
    files=read_files(image)
    boot=files.pop('BOOT.SYS',None)
    basic=files[entry]
    if basic['ascii']!=255 or not basic['data'].startswith(b'10 '):raise ValueError('expected ASCII test launcher starting at line 10')
    output=disk_image([(name,f['type'],f['ascii'],PREFIX+f['data'] if name==entry else f['data']) for name,f in files.items()],boot_track=boot['data'] if boot else None)
    decoded=read_files(output)
    for name,f in files.items():
        wanted=PREFIX+f['data'] if name==entry else f['data']
        if decoded[name]['data']!=wanted:raise ValueError('startup gate changed disk payload')
    return output

def release(remote):
    remote.write(GO,b'\0');remote.write(READY,b'\0')
    if remote.command(f'Z2,{READY:x},1')!='OK':raise RuntimeError('startup gate watchpoint unavailable')
    for _ in range(16):
        if remote.command('c')!='S05':raise RuntimeError('emulator stopped before BASIC startup handshake')
        if remote.read(READY,1)==b'\x5a':break
    else:raise TimeoutError('BASIC startup handshake missing')
    remote.command(f'z2,{READY:x},1')
    remote.write(GO,b'\xa5')
