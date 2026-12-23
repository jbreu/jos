import json, socket, subprocess, sys, time
from pathlib import Path
root = Path(__file__).resolve().parent
repo = Path.cwd()
qemu = 'qemu-system-x86_64'
address = '0xffff8000010bc9ae'
image = root/'disk.qcow2'
log = root/'record.bin'
subprocess.run(['qemu-img','create','-f','qcow2','-F','raw','-b',str((repo/'storage/disk.img').resolve()),str(image)],check=True)
def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0)); return sock.getsockname()[1]
class VM:
    def __init__(self,mode):
        self.mode=mode
        self.gport,self.qport=free_port(),free_port()
        self.err=open(root/f'{mode}-qemu.log','w')
        self.args=[qemu,'-display','none','-monitor','none','-S','-gdb',f'tcp:127.0.0.1:{self.gport}','-qmp',f'tcp:127.0.0.1:{self.qport},server=on,wait=off','-net','none','-action','panic=pause','-no-reboot','-no-shutdown','-icount',f'shift=auto,rr={mode},rrfile={log},rrsnapshot=init','-drive',f'file={image},format=qcow2,if=none,id=disk','-drive','driver=blkreplay,if=none,image=disk,id=disk-replay','-device','ide-hd,drive=disk-replay,bus=ide.0,unit=0','-drive',f'file={repo / "dist/x86_64/kernel.iso"},format=raw,if=none,id=cd,read-only=on','-drive','driver=blkreplay,if=none,image=cd,id=cd-replay,read-only=on','-device','ide-cd,drive=cd-replay,bus=ide.1,unit=0']
        (root/f'{mode}-command.json').write_text(json.dumps(self.args,indent=2))
        self.p=subprocess.Popen(self.args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=self.err,creationflags=subprocess.CREATE_NO_WINDOW)
        deadline=time.monotonic()+6
        while True:
            try:self.sock=socket.create_connection(('127.0.0.1',self.qport),timeout=3);break
            except OSError:
                if self.p.poll() is not None or time.monotonic()>deadline:raise
                time.sleep(.05)
        self.f=self.sock.makefile('rwb',buffering=0)
        self.f.readline();self.q('qmp_capabilities')
    def q(self,name,args=None):
        self.f.write((json.dumps({'execute':name,'arguments':args or {}})+'\n').encode())
        while True:
            line=self.f.readline()
            if not line:return {'closed':True}
            reply=json.loads(line)
            if 'return' in reply or 'error' in reply:return reply
    def close(self):
        if self.p.poll() is None:
            try:self.q('quit');self.p.wait(timeout=3)
            except Exception:self.p.kill();self.p.wait()
        self.sock.close();self.err.close()
def run_gdb(vm,name,commands):
    commands=['set pagination off','set confirm off','set disassembly-flavor intel',f'file {repo.as_posix()}/dist/x86_64/kernel.bin',f'target remote 127.0.0.1:{vm.gport}']+commands
    script=root/f'{name}.gdb';script.write_text('\n'.join(commands)+'\n')
    proc=subprocess.Popen(['gdb','-nx','-batch','-x',str(script)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        out,_=proc.communicate(timeout=35)
    except subprocess.TimeoutExpired:
        proc.kill();out,_=proc.communicate();(root/f'{name}-gdb.log').write_text(out)
        print(out,flush=True)
        try:print('TIMEOUT status:',vm.q('query-status'),vm.q('query-replay'),flush=True)
        except Exception as exc:print('QMP unavailable:',exc,flush=True)
        raise RuntimeError(f'{name}: GDB timed out')
    (root/f'{name}-gdb.log').write_text(out)
    print(out,flush=True)
    if proc.returncode:raise RuntimeError(f'{name}: gdb exit {proc.returncode}')
    return out
print('Artifacts:',root,flush=True)
vm=VM('record')
try:
    print('RECORDING to requested breakpoint',flush=True)
    out=run_gdb(vm,'record',[f'hbreak *{address}','continue','printf "RECORD_BREAK_PC=%#llx\\n", $pc','x/i $pc','monitor info replay','stepi 8','printf "RECORD_END_PC=%#llx\\n", $pc','monitor info replay','monitor quit'])
    if 'RECORD_BREAK_PC=0xffff8000010bc9ae' not in out:raise RuntimeError('Recording did not reach requested breakpoint')
finally:vm.close()
vm=VM('replay')
try:
    print('REPLAYING to requested breakpoint and executing rsi',flush=True)
    out=run_gdb(vm,'replay',[f'hbreak *{address}','continue','printf "REPLAY_BREAK_PC=%#llx\\n", $pc','x/i $pc','monitor info replay','rsi','printf "REVERSE_PC=%#llx\\n", $pc','x/i $pc','monitor info replay','stepi','printf "FORWARD_PC=%#llx\\n", $pc','monitor info replay'])
    if 'REPLAY_BREAK_PC=0xffff8000010bc9ae' not in out:raise RuntimeError('Replay did not reach requested breakpoint')
    if 'REVERSE_PC=0xffff8000010bc9a6' not in out:raise RuntimeError('Unexpected reverse step result')
    if 'FORWARD_PC=0xffff8000010bc9ae' not in out:raise RuntimeError('Forward step did not restore breakpoint PC')
    print('PASS: replay breakpoint -> rsi -> stepi round trip',flush=True)
finally:vm.close()

