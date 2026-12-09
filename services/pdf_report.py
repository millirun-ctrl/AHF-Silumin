"""Read-only report snapshots and vector PDF output."""
import time, math
from datetime import datetime
from services.histogram_codec import decode_float32_be, registers_to_bytes
from services.filter_settings import phase_angle_register, mode_register, decode_mode_mask
from services.waveform_analysis import WAVEFORM_BLOCKS, decode_phase_waveform_block
from services.phasor_sine_fit import analyze_three_phase
from communication.modbus_tcp import ModbusError
PHASES=('L1','L2','L3')
SPECTRA={'load_thdi':('Load THDI',0x0B78),'grid_thdi':('Grid THDI',0x0BF0),'grid_thdu':('Grid THDU',0x0B00)}
WAVES={'voltage':'Grid V','load_current':'Load I','compensation_current':'Comp. I','grid_current':'Grid I'}
METRICS=[('Напряжение сети','В',0x76),('Частота сети','Гц',0x7c),('Ток нагрузки','А',0),('Ток сети','А',0x28),('Ток компенсации','А',0x52),('Load THDI','%',6),('Grid THDI','%',0x2e),('Grid THDU','%',0x82),('Cos φ сети','',0x46),('Cos φ нагрузки','',0x70)]
OPTIONS={'info':'Общая информация','metrics':'Электрические параметры',**{k:v[0] for k,v in SPECTRA.items()},'tables':'Таблицы гармоник','settings':'Настройки компенсации','angles':'Общие смещения углов','phasor':'Фазор сети',**WAVES}
HARMONIC_SELECTION = {'odd': 'Нечётные', 'even': 'Чётные', 'all': 'Все гармоники'}

def report_parities(selection):
    return {'odd': (1,), 'even': (0,), 'all': (1, 0)}[selection]

def collect(client, selected, identity, stopped):
    d={'identity':identity,'time':time.time(),'selected':list(selected),'errors':[],'spectra':{},'waves':{},'metrics':{},'info':{},'settings':[],'angles':{},'phasor':{}}
    def read(a,n):
        if stopped(): raise RuntimeError('Сбор отменён')
        for fn in (client.read_input_registers,client.read_holding_registers):
            try:
                w=fn(a,n)
                if len(w)==n:return w
            except ModbusError: pass
        d['errors'].append(f'Нет данных 0x{a:04X}'); return None
    def f(a):
        w=read(a,2)
        try:return decode_float32_be(w) if w else None
        except ValueError:return None
    for name,_,a in METRICS:
        if 'metrics' in selected or name in ('Ток нагрузки','Grid THDI','Load THDI','Частота сети'):
            d['metrics'][name]=[f(a+2*i) for i in range(3)]
    for name,a in [('CT Location',0x2022),('Коэффициент ТТ',0x2002),('Compensation Mode',0x2020)]:d['info'][name]=f(a)
    try:d['info']['Состояние фильтра']='Работа' if client.read_discrete_inputs(1,1)[0] else 'Остановлен'
    except ModbusError:d['info']['Состояние фильтра']=None
    for k,(_,a) in SPECTRA.items():
        if k in selected:
            d['spectra'][k]=[registers_to_bytes(w) if (w:=read(a+i*40,40)) else None for i in range(3)]
    for k,a in WAVEFORM_BLOCKS.items():
        if k in selected or ('phasor' in selected and k in ('voltage','load_current')):
            words=[read(a+i*64,64) for i in range(3)]
            if k in selected:d['waves'][k]=[decode_phase_waveform_block(w) for w in words]
            if 'phasor' in selected and k in ('voltage','load_current'):
                d['phasor'][k]=analyze_three_phase(dict(zip(PHASES,words)),dict(zip(PHASES,d['metrics']['Частота сети'])))
    if 'settings' in selected:
        rates=read(0x2a00,98); masks={}
        for h in range(2,51):
            row=[h,decode_float32_be(rates[(h-2)*2:(h-1)*2]) if rates else None,f(phase_angle_register(h))]
            for mode in ('mode1','mode2','mode3'):
                a,b=mode_register(h,mode)
                if a not in masks:
                    w=read(a,2)
                    try:masks[a]=decode_mode_mask(w) if w else None
                    except ValueError:masks[a]=None
                row.append(None if masks[a] is None else bool(masks[a]&(1<<b)))
            d['settings'].append(row)
    if 'angles' in selected:d['angles']={k:f(a) for k,a in zip(('Общее','L1','L2','L3'),(0x2500,0x250e,0x2510,0x2512))}
    d['end']=time.time();return d

def render(path, org, snapshots, selected, logo, harmonic_selection="all"):
    from PySide6.QtGui import QPdfWriter,QPainter,QPageSize,QPageLayout,QFont,QColor,QPen,QImage
    from PySide6.QtCore import QRectF,Qt
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    language_manager = getattr(app, "interface_language", None) if app is not None else None
    def tr(value):
        return language_manager.translate(str(value)) if language_manager is not None else str(value)
    pdf=QPdfWriter(path);pdf.setResolution(96);pdf.setPageSize(QPageSize(QPageSize.PageSizeId.A4));pdf.setPageOrientation(QPageLayout.Orientation.Landscape)
    p=QPainter(pdf)
    if not p.isActive():raise RuntimeError('Не удалось открыть PDF')
    W=pdf.width();H=pdf.height(); pages=[]; colors=['#c5a000','#159447','#df3434']
    def txt(x,y,s,size=10,color='#182b40'):
        p.setFont(QFont('Arial',size));p.setPen(QColor(color));p.drawText(int(x),int(y),tr(s))
    def fmt(v):return 'Нет данных' if v is None else ('Вкл.' if v else 'Выкл.') if isinstance(v,bool) else f'{v:.2f}' if isinstance(v,float) else str(v)
    def table(headers,rows,y=115):
        widths=[(W-60)/len(headers)]*len(headers)
        if len(headers)==5:widths=[(W-60)*.32]+[(W-60)*.17]*4
        for i,row in enumerate([headers]+rows):
            x=30
            for j,v in enumerate(row):txt(x+3,y+i*21,fmt(v),9);x+=widths[j]
    def add(title,fn):pages.append((title,fn))
    for ix,d in enumerate(snapshots):
        suffix=(' — '+tr('ДО' if ix==0 else 'ПОСЛЕ')) if len(snapshots)>1 else ''
        if 'info' in selected or 'metrics' in selected:
            def overview(d=d):
                y=105
                if 'info' in selected:
                    for k,v in {'Организация':org,'Оборудование':'Sinexcel AHF','Модель':None,'Серийный номер':None,'Измерение':datetime.fromtimestamp(d['time']).isoformat(sep=' ',timespec='seconds'),'Подключение':d['identity'],**d['info']}.items():txt(30,y,f'{k}: {fmt(v)}',9);y+=18
                if 'metrics' in selected:
                    rows=[[k,u,*d['metrics'].get(k,[None]*3)] for k,u,_ in METRICS];a=d['metrics']['Load THDI'];b=d['metrics']['Grid THDI'];rows.append(['Load − Grid','п.п.',*[x-y if x is not None and y is not None else None for x,y in zip(a,b)] ]);table(['Параметр','Ед.','L1','L2','L3'],rows,y+15)
            add('Общая информация и измерения'+suffix,overview)
        for k,(name,_) in SPECTRA.items():
            if k not in selected:continue
            for parity in report_parities(harmonic_selection):
                hs=list(range(3 if parity else 2,51,2)); title=name+' — '+('нечётные' if parity else 'чётные')+suffix
                def bars(d=d,k=k,hs=hs):
                    data=d['spectra'].get(k,[None]*3); top=100;bottom=H-95;left=45;step=(W-left-25)/len(hs); bw=(step-4)/3
                    maximum=max([1]+[v[h-1] for s in snapshots for v in s['spectra'].get(k,[]) if v for h in hs])*1.15
                    txt(30,85,'Необработанные байтовые позиции; соответствие H и масштаб не подтверждены',9)
                    for i,h in enumerate(hs):
                        for j,v in enumerate(data):
                            if v is None:continue
                            val=v[h-1];x=left+i*step+j*bw; height=val/maximum*(bottom-top);p.fillRect(QRectF(x,bottom-height,bw-1,height),QColor(colors[j]));txt(x,bottom-height-3,val,7,colors[j])
                        txt(left+i*step,bottom+15,f'H{h}',8)
                    for j, c in enumerate(colors):txt(45+j*70,bottom+35,PHASES[j],10,c)
                add(title,bars)
                if 'tables' in selected:
                    def values(d=d,k=k,hs=hs):
                        rows=[]
                        for h in hs:
                            v=[a[h-1] if a else None for a in d['spectra'].get(k,[None]*3)];rows.append([f'H{h}',*v,sum(v)/3 if None not in v else None])
                        table(['Позиция','L1','L2','L3','Среднее'],rows)
                    add('Таблица: '+title,values)
        if 'settings' in selected:
            for start in (0,25):add('Настройки компенсации'+suffix,lambda d=d,start=start:table(['H','Comp. Rate %','Angle °','MODE1','MODE2','MODE3'],d['settings'][start:start+25]))
        if 'angles' in selected:add('Общие смещения углов'+suffix,lambda d=d:table(['Параметр','Угол °'],list(d['angles'].items())))
        if d['waves']:
            def waves(d=d):
                for i,(k,series) in enumerate(d['waves'].items()):
                    x=30+(i%2)*(W-60)/2;y=110+(i//2)*(H-150)/2;w=(W-80)/2;h=(H-180)/2;txt(x,y,WAVES[k]+' · Uint8 · 40 мс',10)
                    for j,v in enumerate(series):
                        if not v:continue
                        p.setPen(QPen(QColor(colors[j]),1));
                        for n in range(1,len(v)):p.drawLine(int(x+(n-1)*w/128),int(y+15+h*(1-v[n-1]/255)),int(x+n*w/128),int(y+15+h*(1-v[n]/255)))
            add('Осциллограммы'+suffix,waves)
        if 'phasor' in selected:
            def phasor(d=d):
                txt(30,90,'Предварительные измерения: синхронность не подтверждена',10);rows=[];cx=W*.75;cy=H*.48;r=H*.28
                p.setPen(QColor('#8290a0'));p.drawEllipse(QRectF(cx-r,cy-r,2*r,2*r))
                for k,a in d['phasor'].items():
                    for j,phase in enumerate(PHASES):
                        ch=a.get('channels',{}).get(phase,{});angle=ch.get('phase_deg');rows.append([WAVES[k]+' '+phase,ch.get('rms'),angle]);
                        if angle is not None:
                            t=math.radians(angle);p.setPen(QPen(QColor(colors[j]),2));p.drawLine(int(cx),int(cy),int(cx+r*math.cos(t)),int(cy-r*math.sin(t)))
                for i,row in enumerate(rows):txt(30,125+i*25,' | '.join(fmt(v) for v in row),9)
            add('Фазор сети'+suffix,phasor)
    if len(snapshots)==2 and 'metrics' in selected:
        def comparison():
            rows=[]
            for k in ('Grid THDI','Load THDI','Ток нагрузки'):
                for i,ph in enumerate(PHASES):
                    a,b=[d['metrics'][k][i] for d in snapshots];rows.append([k+' '+ph,a,b,a-b if a is not None and b is not None else None,(a-b)/a*100 if a and b is not None else None])
            table(['Параметр','До','После','Снижение','Снижение %'],rows);txt(30,350,'При изменении нагрузки сопоставимость ограничена.',10)
        add('Сравнение измерений',comparison)
    if not pages:p.end();raise ValueError('Нет выбранных данных')
    try:
        for i,(title,fn) in enumerate(pages):
            if i:pdf.newPage()
            txt(30,25,'SILUMIN-VOSTOK  |  ENGINEERING MONITORING SYSTEM',12);txt(30,55,title,16)
            img=QImage(str(logo))
            if not img.isNull():p.drawImage(QRectF(W-125,5,95,35),img)
            fn();txt(30,H-12,datetime.now().strftime('%d.%m.%Y %H:%M')+f'  |  SILUMIN-VOSTOK  |  {i+1}/{len(pages)}',9)
    finally:p.end()
