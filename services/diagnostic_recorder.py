"""Read-only diagnostic capture, driven by the existing Modbus worker."""
import csv
import json
import time
import struct
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


class DiagnosticRecorder:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = Lock()
        self.file = self.path.open('x', encoding='utf-8', newline='')
        self.csv = csv.writer(self.file)
        self.csv.writerow(['utc','elapsed_s','kind','function','address_hex','raw_hex','decoded_json','error'])
        self.started = None
        self.due = 0
        self.count = 0
        self.closed = False
        self.was_off = False
        self.row('armed')

    def row(self, kind, fc='', address=None, words=(), decoded=None, error=''):
        with self.lock:
            if self.closed:
                return
            self.csv.writerow([stamp(), '' if self.started is None else round(time.monotonic()-self.started,3), kind, fc, '' if address is None else f'0x{address:04X}', ' '.join(f'{int(w):04X}' for w in words), json.dumps(decoded, ensure_ascii=False, default=str), error])
            self.file.flush()

    def close(self, reason):
        self.row('end', decoded=reason)
        with self.lock:
            if not self.closed:
                self.closed = True
                self.file.close()

    def step(self, client, records, stop, pending):
        now = time.monotonic()
        if self.started is not None and now-self.started >= 300:
            self.close('completed'); return 'completed'
        if now < self.due or pending(): return None
        self.due = now + .5
        def read(kind, fc, addr, n, floats=False):
            if stop() or pending() or (self.started is not None and time.monotonic()-self.started >= 300):
                return None
            try:
                method = {2:client.read_discrete_inputs,3:client.read_holding_registers,4:client.read_input_registers}[fc]
                words = method(addr,n)
                if len(words)!=n: raise ValueError('short response')
                decoded = [struct.unpack('>f',struct.pack('>HH',*words[i:i+2]))[0] for i in range(0,n,2)] if floats else list(words)
                self.row(kind,fc,addr,words,decoded)
                return words
            except Exception as exc:
                self.row(kind,fc,addr,error=str(exc)); raise
        status = read('status',2,0,75)
        if status is None: return None
        if not status[1]: self.was_off = True
        if self.started is None:
            if not (self.was_off and status[1]): return 'waiting'
            self.started = time.monotonic(); self.row('trigger')
        for addr,n in [(0,12),(0x28,12),(0x52,12),(0x82,6)]: read('electrical',4,addr,n,True)
        for addr in range(0xB78,0xC68,40): read('spectrum',4,addr,40)
        # Parameter snapshots and raw waveforms every fifth cycle.
        if self.count % 5 == 0:
            for addr,n in [(0x2020,4),(0x2500,100),(0x2564,6),(0x2A00,100),(0x3200,18)]: read('settings',3,addr,n,True)
            for base in (0x500,0x5C0,0x680,0x740):
                for phase in range(3): read('waveform',3,base+64*phase,64)
        self.count += 1
        return f'{min(300,int(time.monotonic()-self.started))}/300 s; {self.count} cycles'
