import sys,types,time,struct,threading
qt=types.ModuleType('PySide6.QtCore'); qt.QThread=object
class Signal:
 def __init__(self,*a): self.callback=None
 def emit(self,*a):
  if self.callback: self.callback(*a)
qt.Signal=Signal; sys.modules['PySide6']=types.ModuleType('PySide6');sys.modules['PySide6.QtCore']=qt
import services.connection_worker as m
calls=[]; samples=[]
class Client:
 def __init__(self,*a): self.sock=None
 def connect(self): self.sock=True
 def close(self): self.sock=None
 def interrupt(self): pass
 def read(self,f,a,n):
  calls.append((time.monotonic(),f,a,n));time.sleep(.07)
  if f==2:return [False]*n
  if a==0x2022:return [0x3f80,0]
  return [0]*n
 def read_discrete_inputs(self,a,n):return self.read(2,a,n)
 def read_input_registers(self,a,n):return self.read(4,a,n)
 def read_holding_registers(self,a,n):return self.read(3,a,n)
m.ModbusTCP=Client
w=m.ConnectionWorker('fake',502,1,1,2,0);w._waveform_capture.set();w.sample_received.callback=lambda s:samples.append((time.monotonic(),s));w.connection_failed.callback=lambda e:print('ERROR',e)
t=threading.Thread(target=w.run);t.start();time.sleep(12);w.stop();t.join(); fresh=[(t,s) for t,s in samples if s['analog_fresh']];print('full ms', [round(s['poll_duration_seconds']*1000) for t,s in fresh if s['status_fresh']]);print('analog ms', [round(s['poll_duration_seconds']*1000) for t,s in fresh if not s['status_fresh']]);print('intervals', [round(b[0]-a[0],3) for a,b in zip(fresh,fresh[1:])]);print('wave groups',[s['dashboard_waveform']['group'] for t,s in samples if s['dashboard_waveform']]);print('status calls',sum(f==2 for _,f,a,n in calls),'CT calls',sum(a==0x2022 for _,f,a,n in calls));assert len(fresh)>=10;assert sum(f==2 for _,f,a,n in calls)==3;assert sum(a==0x2022 for _,f,a,n in calls)==3
