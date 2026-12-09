import re
from PySide6.QtWidgets import QApplication
NAMES = dict(line.split('|',1) for line in '''Initialize flag|Признак инициализации
Running status|Состояние работы
Reserved|Резервный
Number of Slave|Количество ведомых модулей
CT ratio|Коэффициент трансформации ТТ
External transformer ratio|Коэффициент внешнего трансформатора
Parallel Machine Capacity|Номинал параллельных модулей
Harmonic Compensation Rate setting|Степень компенсации гармоник
Target Power Factor setting|Заданный коэффициент мощности
Working Mode|Режим работы
Power On Mode|Режим запуска
Compensation Mode|Режим компенсации
CT location|Расположение ТТ
Three-phase three-wire/Three-phase four-wire system|Трёхфазная трёхпроводная / четырёхпроводная сеть
CT Secondary Wiring|Соединение вторичных цепей ТТ
Inductance Current Calibration Process|Процесс калибровки тока индуктивности
Input Frequency Level|Частота сети
PPL Enable|Разрешение PPL
Input Current Abnormal Enable|Контроль отклонения входного тока
Temperature Derating Enable|Снижение мощности по температуре
Capacitive Reactive Power Compensation Enable|Компенсация ёмкостной реактивной мощности
Grid Voltage Adjustment Enable|Регулирование напряжения сети
Target voltage|Заданное напряжение
Constant reactive|Постоянная реактивная мощность
Voltage Upper Limit (%)|Верхний предел напряжения (%)
Voltage Lower Limit (%)|Нижний предел напряжения (%)
THDu Limit (%)|Предел THDu (%)
Unbalance Limit|Предел несимметрии
Reactive Power Tracking Control Value|Значение управления реактивной мощностью
Low Load Energy-saving Shutdown Mode|Энергосберегающее отключение при малой нагрузке
Fundamental phase angle offset|Смещение угла основной гармоники
Clear Fault|Сброс аварии
CT Zero Point Calibration Enable|Калибровка нуля ТТ
Power On|Включение
Power Off|Отключение
Protocol Version|Версия протокола
Software Version|Версия ПО
Device Address|Адрес устройства
Monitor Protocol Version|Версия протокола монитора
Monitor Software Version|Версия ПО монитора
Monitor Device Address|Адрес монитора
Operation Time|Время работы
Over 50% Load Operation Time|Время работы при нагрузке выше 50%
Below 50% Load Operation Time|Время работы при нагрузке ниже 50%
Positive DC Bus Voltage|Напряжение положительной шины DC
Negative DC Bus Voltage|Напряжение отрицательной шины DC
Inductor Temperature|Температура дросселя
Capacitance Current|Ток конденсатора
Fault record area|Область журнала аварий'''.splitlines())
TERMS = dict(line.split('|',1) for line in '''Capacitive Current Calibration|Калибровка ёмкостного тока
Inductive Current Calibration|Калибровка индуктивного тока
No Initialization|Нет инициализации
Initialization|Инициализация
Standby|Ожидание
Run|Работа
Low|Низкий
High|Высокий
Normal|Норма
Abnormal|Отклонение
Auto|Автоматический
Manual|Ручной
Intelligent|Интеллектуальный
Sequential|Последовательный
All|Все
Grid|Сеть (Supply)
Load|Нагрузка (Load)
Series|Последовательно
Parallel|Параллельно
Enable|Разрешено
Disable|Запрещено
Issue DSP module restart|Требуется перезапуск модуля DSP
issue DSP restart|Требуется перезапуск DSP
Accuracy|Точность
See Appendix II|См. приложение II
Advanced|Расширенная настройка
2 consecutive 16-bit registers|Два последовательных 16-битных регистра
128 points; one byte per point|128 точек, один байт на точку
60 points; 80 bytes per histogram|60 точек, 80 байт на гистограмму'''.splitlines())
MEASURE = dict(line.split('|',1) for line in '''Load Current|Ток нагрузки
Load THDI|THDI нагрузки
Load Power Factor|Коэффициент мощности нагрузки
Inductor Current|Ток дросселя
Grid Apparent Power|Полная мощность сети
Active Power|Активная мощность
Grid Current|Ток сети
Grid THDI|THDI сети
Grid Power Factor|Коэффициент мощности сети
Grid Reactive Power|Реактивная мощность сети
Grid COSPHI|cos φ сети
Load Reactive Power|Реактивная мощность нагрузки
Comp Current|Ток компенсации
Comp Current Load Rate|Загрузка по току компенсации
Load Apparent Power|Полная мощность нагрузки
Load Active Power|Активная мощность нагрузки
Load COSPHI|cos φ нагрузки
Grid Voltage|Напряжение сети
Grid Frequency|Частота сети
Grid THDU|THDU сети
Input Voltage Calibration|Калибровка входного напряжения
Inductance Current Calibration|Калибровка тока дросселя
CT Current Calibration|Калибровка тока ТТ
Inverter Current Calibration|Калибровка тока инвертора
phase angle offset|Смещение фазового угла'''.splitlines())
def _english_interface():
    app = QApplication.instance()
    manager = getattr(app, 'interface_language', None) if app is not None else None
    return getattr(manager, 'language', 'ru') == 'en'

def name_ru(s):
    if _english_interface(): return s
    if s in NAMES: return NAMES[s]
    m=re.fullmatch(r'(\d+)th Harmonic (phase angle offset|Comp degree)',s)
    if m: return ('Смещение угла' if m[2]=='phase angle offset' else 'Степень компенсации')+' гармоники H'+m[1]
    m=re.fullmatch(r'(L[123]|N Line) (.+)',s)
    if m:
        t=m[2]; suffix=''
        for a,b in [(' Waveform','Осциллограмма: '),(' Histogram','Гистограмма: ')]:
            if t.endswith(a): t=t[:-len(a)]; suffix=b
        if t in MEASURE: return suffix+MEASURE[t]+' '+m[1]
    m=re.fullmatch(r'Temperature\s*(\d+)',s)
    if m:return 'Температура '+m[1]
    m=re.fullmatch(r'Config Variable\s*(\d+)',s)
    if m:return 'Переменная конфигурации '+m[1]
    m=re.fullmatch(r'(\d+)\w+–(\d+)\w+ harmonic compensation mode (\d)',s)
    if m:return f'Режим MODE{m[3]} гармоник H{m[1]}–H{m[2]}'
    return s

def detail_ru(s):
    if _english_interface(): return s
    return re.sub(r'(?<!\w)('+ '|'.join(re.escape(k) for k in sorted(TERMS,key=len,reverse=True))+r')(?!\w)',lambda m:TERMS[m[0]],s)
