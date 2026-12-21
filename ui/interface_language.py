"""Presentation-only translations. Operational text and combo data are untouched."""
from PySide6.QtCore import QObject, QEvent, QSettings
import re
from PySide6.QtWidgets import (QApplication, QLabel, QPushButton, QCheckBox, QGroupBox, QDialog, QTableWidget, QTreeWidget, QComboBox, QTabWidget, QListWidget, QLineEdit, QPlainTextEdit, QAbstractSpinBox, QAbstractItemView, QWidget, QMessageBox)

TRANSLATIONS = dict(line.split('|',1) for line in '''ГЛАВНОЕ МЕНЮ|MAIN MENU
Состояние|Status
Состояние фильтра|Filter status
Фазор сети|Grid phasor
Измерения|Measurements
Гармоники|Harmonics
Параметры|Settings
Настройка фильтра|Filter settings
Журнал событий|Event log
Журнал аварий|Fault log
Подключение|Connection
Обзор электрических параметров и качества сети|Electrical parameters and power quality overview
Токи по фазам|Phase currents
THDi · сеть / нагрузка|THDi · grid / load
Тренд качества электроэнергии|Power quality trend
Относительные углы|Relative angles
Абсолютные углы|Absolute angles
Сохранить CSV|Save CSV
Открыть CSV|Open CSV
Диагностика данных|Data diagnostics
Дополнительные параметры|Additional parameters
Текущие электрические параметры по фазам|Live electrical parameters by phase
Таблица измерений|Measurement table
Параметры отображения|Display settings
Обновить|Refresh
Отчёт PDF|PDF report
Сохранить диаграмму PNG|Save chart as PNG
Углы и CompRate…|Angles and CompRate…
Общие смещения углов…|Global angle offsets…
Выгрузить CSV|Export CSV
Продолжить|Continue
Отмена|Cancel
Полный список параметров карты Silumin-Vostok V3.0|Complete Silumin-Vostok V3.0 register map
Сохранить параметры|Save parameters
Загрузить параметры|Load parameters
Каталог регистров по категориям|Register catalog by category
Прочитать доступные регистры|Read available registers
История локальных событий связи и чтения|Local communication and read event history
События|Events
Настройка гармоник H2–H50|H2–H50 harmonic settings
Сбросить углы…|Reset angles…
Сбросить MODE3…|Reset MODE3…
Настройка MODE3 Auto|MODE3 Auto settings
Экспорт настроек CSV|Export settings CSV
Оптимизация процессов|Process optimization
Настройка углов|Angle settings
Оптимизация углов|Angle optimization
Оптимизация компенсации|Compensation optimization
Оптимизация компенсации — проверка алгоритма|Compensation optimization — algorithm test
Алгоритм будет добавлен позже|Algorithm not yet implemented
Запустить тест|Run test
По умолчанию|Defaults
Сохранить|Save
Настройка углов и CompRate гармоник|Harmonic angle and CompRate settings
Закрыть|Close
Общие смещения углов|Global angle offsets
Загрузка проекта|Load project
Настройки фильтра|Filter settings
Загрузить|Load
Да|Yes
Нет|No
Активные аварии|Active faults
История изменений за текущий запуск|Fault history for this session
Настройки сетевого соединения с активным фильтром|Active filter network connection settings
Проверить подключение|Test connection
Интервалы обновления…|Refresh intervals…
Режим инженера|Engineering mode
Выйти из режима инженера|Exit engineering mode
Обновление программы|Software update
Настройка обновлений|Update settings
Скачать обновление|Download update
Интервалы обновления Modbus|Modbus refresh intervals
Сохранить и применить|Save and apply
Диагностика источников фазора|Phasor source diagnostics
ДАННЫЕ ПОЯВЯТСЯ ПОСЛЕ ПОДКЛЮЧЕНИЯ · СИМУЛЯЦИЯ ОТКЛЮЧЕНА|DATA AVAILABLE AFTER CONNECTION · SIMULATION DISABLED
Векторы:|Vectors:
Измерение:|Measurement:
Отображать:|Display:
Макс. точек:|Max. points:
Период автомасштаба:|Autoscale interval:
Организация|Organization
Гармоники для отчёта|Report harmonics
Прибавка от MAX Grid/Load, %:|Increase from MAX Grid/Load, %:
Гармоника|Harmonic
Состояние AHF|AHF status
Номинальный ток|Rated current
Активная компенсация|Active compensation
Состояние связи|Connection status
Язык интерфейса / Interface language|Interface language / Язык интерфейса
Тест математического алгоритма на искусственной модели. Запись в фильтр заблокирована: масштаб спектра и защитные пределы не подтверждены.|Mathematical algorithm test using a synthetic model. Filter writes are disabled: spectrum scaling and safety limits are not confirmed.
Результат теста появится здесь.|Test results will appear here.
Мин. Comp. Rate, %|Min CompRate %
Макс. Comp. Rate, %|Max CompRate %
Пробный шаг, п.п.|Trial step %
Время стабилизации, с|Stabilization s
Мин. улучшение, %|Min improvement %
Допустимое изменение нагрузки, %|Load change %
Допустимый рост THDI сети, п.п.|Grid THDI rise pp
Допустимый рост THDU сети, п.п.|Grid THDU rise pp
Допустимый рост тока гармоники, А|Individual harmonic rise A
Предел загрузки фильтра, %|Capacity limit %
Минимальный ток гармоники, А|Minimum harmonic A
Запустить|Start
Остановить|Stop
Экспериментальный режим. Подтвердите допустимость записи на работающем фильтре, масштаб спектра и защитные пределы.|Experimental mode. Verify live-write permission, spectrum scaling and safety limits.
'''.splitlines())

TRANSLATIONS.update(dict(line.split('|',1) for line in 'Настройка компенсации|Compensation settings\nНоминальный ток (Parallel Machine Capacity)|Rated current (Parallel Machine Capacity)\nФактический ток L1|Actual current L1\nФактический ток L2|Actual current L2\nФактический ток L3|Actual current L3\nМаксимальный ток фаз|Maximum phase current\nНачальный Comp. Rate|Initial Comp. Rate\nКонечный Comp. Rate|Final Comp. Rate\nКоличество точек измерения|Number of measurement points\nЗадание Grid mean|Grid mean target\nВремя фильтрации сигналов|Signal filtering time\nСохранить и закрыть|Save and close\nСброс настроек программы|Reset application settings\nЗапись данных для автонастройки / Record tuning data|Record tuning data\nВремя|Time\nУровень|Level\nОписание|Description\nПараметр|Parameter\nПоказатель|Metric\nЕд.|Unit\nСигнал|Signal\nАвария|Fault\nИзменение|Change\nФаза|Phase\nСеть, A|Grid, A\nНагрузка, A|Load, A\nФильтр, A|Filter, A\nНапряжение, В|Voltage, V\nЧастота, Hz|Frequency, Hz\nIP-адрес фильтра|Filter IP address\nTCP-порт|TCP port\nТайм-аут|Timeout\nПериод опроса|Polling interval\nКоличество повторов|Retry count\nПорядок слов FLOAT32|FLOAT32 word order\nОтключиться|Disconnect\nПодключиться|Connect\n●  ПОДКЛЮЧЕНО|●  CONNECTED\n●  НЕ ПОДКЛЮЧЕНО|●  DISCONNECTED\n●  ПОДКЛЮЧЕНИЕ|●  CONNECTING\n●  НЕТ СВЯЗИ|●  CONNECTION LOST\nВКЛЮЧИТЬ ФИЛЬТР|ENABLE FILTER\nОТКЛЮЧИТЬ ФИЛЬТР|DISABLE FILTER\nОЖИДАНИЕ…|WAITING…\nФИЛЬТР: —|FILTER: —\nФильтр: |Filter: \nРАБОТАЕТ|RUNNING\nОСТАНОВЛЕН|STOPPED\nЧтение…|Reading…\nОбновлено: |Updated: \nНет подключения.|Not connected.\nНет подключения к фильтру.|Filter not connected.\nНекорректные данные|Invalid data\nНедостоверные данные|Invalid data\nОчередь: |Queue: \nОчередь отменена|Queue cancelled\nначало измерений; в очереди|starting measurements; queued\nзадание|target\nошибка|error\nточки|points\nисходное|initial\nноминал|rated current\n, ток |, current \n, средний |, mean \nТок |Current \n А| A\n сек.| s\n с| s\nПодбор остановлен|Tuning stopped\nФильтр остановлен или авария|Filter stopped or fault active\nТребуется CT Load|CT Load required\nТребуется MODE1 без MODE2/3|MODE1 required without MODE2/3\nЗапись не подтверждена|Write not confirmed\nНоминальный ток недостоверен|Invalid rated current\nНеполное чтение|Incomplete read\nНекорректный диапазон или число точек (шаг 1%)|Invalid range or number of points (1% step)\nобнуление НЕ подтверждено|Zero reset NOT confirmed\nComp. Rate = 0% подтверждено|Comp. Rate = 0% confirmed\nПодбор недоступен: завершите текущую операцию или проверьте связь.|Tuning unavailable: finish the current operation or check the connection.\nНачальный Comp. Rate не должен превышать конечный.|Initial Comp. Rate must not exceed final Comp. Rate.\nНе удалось сохранить настройки.|Failed to save settings.\nДанные вкладки «Настройка фильтра»|Filter settings data\nобновлены|updated\nточек|points\nСвязь установлена: данные читаются|Connected: reading data\nДанные не подключены|No data connection\nОжидание данных|Waiting for data\nНет данных|No data\nНе прочитано|Not read\nСчитано|Read\nНедоступно|Unavailable\nОтключено|Disabled\nПроверено|Verified\nЗаписано · проверено|Written · verified\nСмещение|Offset\nПараметр / категория|Parameter / category\nФункция|Function\nАдрес HEX|HEX address\nБайт|Byte\nТип данных|Data type\nТекущее значение|Current value\nДоступ|Access\nНовое значение|New value\nДиапазон и примечание|Range and notes\nРЕГИСТРЫ ДЛЯ ЧТЕНИЯ|READ REGISTERS\nРЕГИСТРЫ ДЛЯ ЗАПИСИ|WRITE REGISTERS\nЧётные|Even\nНечётные|Odd\nВсе точки|All points\nНапряжение сети · Grid THDU|Grid voltage · Grid THDU\nТок нагрузки · Load THDI|Load current · Load THDI\nТок сети · Grid THDI|Grid current · Grid THDI\nТок нагрузки|Load current\nТок фильтра|Filter current\nТок сети|Grid current\nTHDi нагрузки|Load THDi\nTHDi сети|Grid THDi\nАктивная мощность нагрузки|Load active power\nРеактивная мощность сети|Grid reactive power\nCOSPHI сети|Grid COSPHI\nВведите инженерный пароль:|Enter engineering password:\nДоступ запрещён|Access denied\nНеверный пароль.|Incorrect password.\nНастройки|Settings\nОшибка|Error\nОбновление|Update\nЭкспорт CSV|Export CSV\nСохранить PDF|Save PDF\nОткрыть отчёт|Open report\nОткрыть папку|Open folder\nТекущие измерения|Current measurements\nЗафиксировать ДО|Capture BEFORE\nСравнительный отчёт (ДО и ПОСЛЕ)|Comparison report (BEFORE and AFTER)\nЭкспорт диаграммы|Export chart\nИнтервалы обновления|Refresh intervals\nОбщий период опроса|General polling interval\nСтатус / CT Location / Compensation Mode|Status / CT Location / Compensation Mode\nОбщие смещения углов (только открытое окно)|Global angle offsets (open dialog only)\nГармоники: углы и CompRate (открытое окно)|Harmonics: angles and CompRate (open dialog)\nВкладка Параметры (после кнопки чтения)|Settings tab (after read button)\nСостояние: аналоговые измерения|Status: analog measurements\nСостояние: статус и CT Location|Status: state and CT Location\nОсциллограммы состояния (один график за интервал)|Status waveforms (one chart per interval)\nСпектр Grid L1–L3|Grid spectrum L1–L3\nСпектр Load L1–L3|Load spectrum L1–L3\n'.splitlines()))


# Additional English UI coverage for diagnostics, settings dialogs, waveform controls and updates.
TRANSLATIONS.update({
    "U RMS, В": "U RMS, V",
    "U угол: абс. / относит.": "U angle: absolute / relative",
    "U межфазный угол": "U phase-to-phase angle",
    "I RMS, А": "I RMS, A",
    "I угол: абс. / относит.": "I angle: absolute / relative",
    "Угол I относительно U": "I angle relative to U",
    "Достоверность / синхронность": "Validity / synchronization",
    "CT Location: UNKNOWN · Фазор не доступен до чтения настройки": "CT Location: UNKNOWN · Phasor unavailable until settings are read",
    "Допуск согласования окон по 64 отсчёта, °:": "64-sample window alignment tolerance, °:",
    "Максимальная разница фаз между первыми и следующими 64 отсчётами. ": "Maximum phase difference between the first and second 64 samples. ",
    "При превышении общего фазора напряжений нет.": "If exceeded, the common voltage phasor is unavailable.",
    "Допуск между захватами, °:": "Tolerance between captures, °:",
    "Допуск углов между тремя последовательными waveform-захватами. ": "Angle tolerance across three consecutive waveform captures. ",
    "До прохождения этого условия результат остаётся экспериментальным.": "Until this condition is met, the result remains experimental.",
    "Сплошная — U · пунктир — I": "Solid — U · dashed — I",
    "Последовательность: недостаточно данных об осциллограммах": "Sequence: insufficient waveform data",
    "Выборка фазора: нет данных": "Phasor sample: no data",
    "Гармоники · Grid THDI": "Harmonics · Grid THDI",
    "Ток нагрузки · Load I": "Load current · Load I",
    "Ток компенсации · Comp. I": "Compensation current · Comp. I",
    "Ток сети · Grid I": "Grid current · Grid I",
    "ТЕМПЕРАТУРА 1": "TEMPERATURE 1",
    "ТЕМПЕРАТУРА 2": "TEMPERATURE 2",
    "ТЕМПЕРАТУРА 3": "TEMPERATURE 3",
    "Экспериментальное измерение фазовых соотношений по waveform Sinexcel": "Experimental measurement of phase relationships using Sinexcel waveforms",
    "Histogram-регистры Sinexcel Ultra AHF · диагностическое отображение до подтверждения структуры точек": "Sinexcel Ultra AHF histogram registers · diagnostic view pending confirmation of the sample structure",
    "Ожидание чтения Histogram.": "Waiting for histogram read.",
    "Сравнение трёх фаз · L1 жёлтый / L2 зелёный / L3 красный": "Three-phase comparison · L1 yellow / L2 green / L3 red",
    "Прокрутка по горизонтали — полный диапазон точек": "Scroll horizontally to view the full sample range",
    "Диагностика сырых данных · 80 байт на фазу": "Raw data diagnostics · 80 bytes per phase",
    "HEX / DEC по двум байтам каждого Modbus-регистра": "HEX / DEC view of the two bytes in each Modbus register",
    "ГАРМОНИКИ · ": "HARMONICS · ",
    "Измерение изменено. Нажмите «Обновить» для чтения выбранных регистров.": "Measurement selection changed. Click “Refresh” to read the selected registers.",
    "Нет подключения. Histogram не прочитан; старые данные не считаются актуальными.": "Not connected. The histogram has not been read; previous data is no longer considered current.",
    "Чтение трёх фаз Histogram и соответствующих Float32 THD…": "Reading the three histogram phases and corresponding Float32 THD values…",
    "Вкладка «Гармоники»: ошибка чтения": "Harmonics tab: read error",
    "Ошибка чтения Histogram: ": "Histogram read error: ",
    ". Данные не обновлены.": ". Data was not updated.",
    "{phase}: нет данных": "{phase}: no data",
    "Чтение успешно · {thd_names[kind]} · {self.histogram_last_success:%d.%m.%Y %H:%M:%S}. ": "Read successful · {thd_names[kind]} · {self.histogram_last_success:%d.%m.%Y %H:%M:%S}. ",
    "ВНИМАНИЕ: структура 80 байт ещё не подтверждена. График показывает первые 60 сырых байтовых позиций ": "WARNING: the 80-byte structure has not yet been confirmed. The chart shows the first 60 raw byte positions ",
    "без назначения номера гармоники, единиц и коэффициента масштаба.": "without assigning harmonic numbers, units, or a scaling factor.",
    "Сначала успешно прочитайте Histogram.": "Read the histogram successfully first.",
    "Сохранить диагностические данные": "Save diagnostic data",
    "CSV сохранён: {path}": "CSV saved: {path}",
    "Подключите фильтр.": "Connect the filter.",
    "Для таблиц выберите спектр.": "Select a spectrum for the tables.",
    "Сначала зафиксируйте ДО с выбранными разделами.": "Capture BEFORE data for the selected sections first.",
    "Сбор данных…": "Collecting data…",
    "Часть данных недоступна. Продолжить?": "Some data is unavailable. Continue?",
    "Измерения ДО сохранены.": "BEFORE measurements saved.",
    "Измерения относятся к разным подключениям.": "The measurements belong to different connections.",
    "Отчёт успешно сохранён": "Report saved successfully",
    "Сохранить диаграмму": "Save chart",
    "Диаграмма сохранена: {path}": "Chart saved: {path}",
    "Не удалось сохранить изображение.": "Failed to save the image.",
    "Текущий язык: English. Переключить на Русский": "Current language: English. Switch to Russian",
    "Current language: Русский. Switch to English": "Current language: Russian. Switch to English",
    "Статус и аварии (FC02)": "Status and faults (FC02)",
    "Аналоговые измерения (FC03/FC04)": "Analog measurements (FC03/FC04)",
    "Осциллограммы и гистограмма": "Waveforms and histogram",
    "Информация о приборе и мониторе": "Device and monitor information",
    "Основные настройки · 0x2000": "Basic settings · 0x2000",
    "Фазовые углы · 0x2800": "Phase angles · 0x2800",
    "Степень компенсации гармоник · 0x2A00": "Harmonic compensation level · 0x2A00",
    "Команды и калибровки · 0x2C00": "Commands and calibration · 0x2C00",
    "Режимы компенсации гармоник": "Harmonic compensation modes",
    "Прочие области": "Other areas",
    "{categories[sheet]} · {len(items)} записей": "{categories[sheet]} · {len(items)} records",
    "Ожидание чтения": "Waiting for read",
    "Подключитесь к фильтру: чтение при открытии и каждые 5 с.": "Connect to the filter: data is read when opened and every 5 s.",
    "Запись доступна после чтения параметров с прибора.": "Writing is available after reading the parameters from the device.",
    "Загружено записей карты: {sum(1 for r in records if 'R' in r['access'].upper())} на чтение; {sum(1 for r in records if 'W' in r['access'].upper())} на запись. HEX адреса приведены как Modbus PDU offsets. В карте есть резервные и не полностью описанные области.": "Register map entries loaded: {sum(1 for r in records if 'R' in r['access'].upper())} readable; {sum(1 for r in records if 'W' in r['access'].upper())} writable. HEX addresses are Modbus PDU offsets. The map includes reserved and incompletely documented areas.",
    "У этого регистра нет права записи по карте.": "The register map does not permit writing to this register.",
    "Резервные адреса заблокированы.": "Reserved addresses are locked.",
    "Маской Mode управляйте на вкладке «Настройка фильтра».": "Manage the Mode mask on the “Filter Settings” tab.",
    "Команды и калибровочные регистры не включены в редактор параметров.": "Command and calibration registers are not included in the parameter editor.",
    "Поддерживаются только значения Float32, явно описанные в карте.": "Only Float32 values explicitly described in the map are supported.",
    "В карте нет точного списка вариантов или допустимого числового диапазона.": "The map does not specify an exact option list or an allowed numeric range.",
    "— выбрать —": "— select —",
    "см. вкладку фильтра": "see Filter Settings tab",
    "Сначала прочитайте параметры; выбор отправится сразу": "Read the parameters first; the selection will be sent immediately",
    "Сначала прочитайте параметры; диапазон {spec[0]:g} … {spec[1]:g}; Enter или переход к другой строке отправит запись": "Read the parameters first; range {spec[0]:g} … {spec[1]:g}; press Enter or move to another row to send the write",
    "Маски Mode записывайте на вкладке «Настройка фильтра», где проверяются схема и исходные биты.": "Write Mode masks on the “Filter Settings” tab, where the wiring scheme and original bits are validated.",
    "Нет подключения; запись не отправлена.": "Not connected; write was not sent.",
    "{record.get('name')}: сначала прочитайте параметры с прибора; запись не отправлена.": "{record.get('name')}: read the parameters from the device first; write was not sent.",
    "Введите число из указанного диапазона.": "Enter a number within the specified range.",
    "Допустимый диапазон: {bounds[0]:g} … {bounds[1]:g}; запись не отправлена.": "Allowed range: {bounds[0]:g} … {bounds[1]:g}; write was not sent.",
    "Некорректное число; запись не отправлена.": "Invalid number; write was not sent.",
    "{record.get('name')}: значение не изменилось.": "{record.get('name')}: value has not changed.",
    "Запись {record.get('name')} · {value:g} поставлена в очередь FC16.": "Write {record.get('name')} · {value:g} queued for FC16.",
    "H{harmonic}: задано {target:.5f}%, прочитано {actual:.5f}%": "H{harmonic}: set to {target:.5f}%, read back {actual:.5f}%",
    "H{harmonic}: задано {target:.5f}%, прочитано некорректное значение": "H{harmonic}: set to {target:.5f}%, invalid readback value",
    "Ошибка декодирования обратного чтения: {exc}": "Readback decoding error: {exc}",
    "FC16 принят, но обратное чтение неполное: получено ": "FC16 accepted, but readback is incomplete: received ",
    "{len(raw) if raw is not None else 0}/98 регистров.": "{len(raw) if raw is not None else 0}/98 registers.",
    "Устройство не подтвердило FC16.": "The device did not confirm FC16.",
    "Пакетная запись Comp.Rate завершена: 49 FC16-блоков (по 2 регистра) · ": "Comp.Rate batch write completed: 49 FC16 blocks (2 registers each) · ",
    "FC03 подтвердил 49/49 · изменено {changed_count} · всего {elapsed:.2f} с ": "FC03 confirmed 49/49 · changed {changed_count} · total {elapsed:.2f} s ",
    "(предчтение {pre_read:.3f} с, FC16 {fc16_total:.3f} с / {len(fc16_durations)} запросов, ": "(pre-read {pre_read:.3f} s, FC16 {fc16_total:.3f} s / {len(fc16_durations)} requests, ",
    "ожидание {wait_total:.3f} с, FC03 {fc03_read:.3f} с).": "wait {wait_total:.3f} s, FC03 {fc03_read:.3f} s).",
    "Comp.Rate записан": "Comp.Rate written",
    "Статус: УСПЕШНО\n": "Status: SUCCESS\n",
    "FC16: 49 последовательных запросов, по 2 регистра каждый\n": "FC16: 49 sequential requests, 2 registers each\n",
    "Диапазон: 0x2A00–0x2A61; контрольное чтение FC03: 98 регистров\n": "Range: 0x2A00–0x2A61; FC03 verification read: 98 registers\n",
    "Записано гармоник: 49\n": "Harmonics written: 49\n",
    "Подтверждено обратным чтением: 49\n": "Confirmed by readback: 49\n",
    "Расхождений: 0\nВремя: {elapsed:.2f} с": "Mismatches: 0\nTime: {elapsed:.2f} s",
    "Пакетная запись Comp.Rate не подтверждена: FC16 принят={accepted}, ": "Comp.Rate batch write not confirmed: FC16 accepted={accepted}, ",
    "совпало {confirmed}/49, расхождений {len(discrepancies)}, время {elapsed:.2f} с. ": "matched {confirmed}/49, mismatches {len(discrepancies)}, elapsed {elapsed:.2f} s. ",
    "Автоматического перехода на отдельные записи не выполнялось.": "No automatic fallback to individual writes was performed.",
    "\n… ещё {len(discrepancies) - 20}": "\n… {len(discrepancies) - 20} more",
    "Статус: НЕ ПОДТВЕРЖДЕНО\n": "Status: NOT CONFIRMED\n",
    "FC16-блоков подтверждено: {request.get('chunks_completed', 0)}/{request.get('chunks_total', 49)} ": "FC16 blocks confirmed: {request.get('chunks_completed', 0)}/{request.get('chunks_total', 49)} ",
    "(по 2 регистра на запрос)\n": "(2 registers per request)\n",
    "Контрольное чтение FC03: 98 регистров\n": "FC03 verification read: 98 registers\n",
    "Подтверждено: {confirmed}/49\nРасхождений: {len(discrepancies)}\n": "Confirmed: {confirmed}/49\nMismatches: {len(discrepancies)}\n",
    "Время: {elapsed:.2f} с\n\n{details}\n\n": "Time: {elapsed:.2f} s\n\n{details}\n\n",
    "Исходные значения сохранены в данных операции; автоматический повтор не выполнялся.": "Original values are preserved in the operation data; no automatic retry was performed.",
    "Проверка Comp.Rate": "Comp.Rate verification",
    "Откл.": "Off",
    "Отключение подтверждено FC04": "Disable confirmed by FC04",
    "Ожидается проверка FC04": "Waiting for FC04 verification",
    "Проверено": "Verified",
    "Проверка не совпала или недоступна": "Verification mismatch or unavailable",
    "FC16 принят; ожидается контрольное чтение": "FC16 accepted; waiting for verification read",
    "Контрольное чтение не совпало или недоступно": "Verification read mismatch or unavailable",
    "FC16 принят; ожидается итоговое контрольное чтение": "FC16 accepted; waiting for final verification read",
    "Контроль {r['address']:#06x}: задано {r['words']}, получено {raw}; {r.get('error', '')}": "Verification {r['address']:#06x}: expected {r['words']}, received {raw}; {r.get('error', '')}",
    "Массовая запись: подтверждено {confirmed}/{self.register_bulk_total}; {request.get('failure', '')}": "Bulk write: confirmed {confirmed}/{self.register_bulk_total}; {request.get('failure', '')}",
    "{request['bulk_mode_selection'].upper()} не включён": "{request['bulk_mode_selection'].upper()} is not enabled",
    " · FC16 {float(request.get('fc16_seconds', 0)):.3f} с": " · FC16 {float(request.get('fc16_seconds', 0)):.3f} s",
    " · readback {float(request.get('readback_seconds', 0)):.3f} с": " · readback {float(request.get('readback_seconds', 0)):.3f} s",
    "MODE 0x{address:04X}: FC16 отправлен, но подтверждение FC04 отсутствует или не совпало.": "MODE 0x{address:04X}: FC16 was sent, but FC04 confirmation is missing or does not match.",
    "Загрузка завершена: подтверждено {self.register_bulk_completed} из {self.register_bulk_total} параметров.": "Load complete: {self.register_bulk_completed} of {self.register_bulk_total} parameters confirmed.",
    "Запись завершена: подтверждено {self.register_bulk_completed} параметров с обратным чтением.": "Write complete: {self.register_bulk_completed} parameters confirmed by readback.",
    "Запись не подтверждена: ": "Write not confirmed: ",
    "Загрузка остановлена после {self.register_bulk_completed} подтверждённых записей; ": "Load stopped after {self.register_bulk_completed} confirmed writes; ",
    "не отправлено оставшихся: {remaining + 1}. Прочитайте параметры заново. {message}": "remaining items not sent: {remaining + 1}. Read the parameters again. {message}",
    "Частичная запись: подтверждено {self.register_bulk_completed}; остановлено до оставшихся {remaining + 1}. {message}": "Partial write: {self.register_bulk_completed} confirmed; stopped before the remaining {remaining + 1}. {message}",
    "Схема ТТ подтверждена; настройка MODE всех гармоник…": "CT configuration confirmed; configuring MODE for all harmonics…",
    "Выбор для автоматической настройки": "Selection for automatic tuning",
    "чтение при открытии": "read on opening",
    "Общая настройка смещения углов.": "Global angle offset settings.",
    "Готово к изменению.": "Ready to edit.",
    "Начальный угол, °": "Starting angle, °",
    "Конечный угол, °": "Ending angle, °",
    "Точки измерения": "Measurement points",
    "Стабилизация, с": "Stabilization, s",
    "Шаг поиска, °": "Search step, °",
    "Общий угол": "Global angle",
    "Выравнивание Grid": "Grid alignment",
    "Допуск, п.п.": "Tolerance, pp",
    "Выставить среднее значение": "Set average value",
    "Диапазон недостаточен для количества точек измерения": "The range is too small for the selected number of measurement points",
    ": сохранён": ": saved",
    "Диапазон общего угла": "Global angle range",
    "Диапазон фаз L1–L3": "L1–L3 phase range",
    "Дождитесь завершения записи перед закрытием.": "Wait for the write operation to finish before closing.",
    "Неполное чтение углов.": "Incomplete angle read.",
    "Недостоверное значение угла.": "Invalid angle value.",
    "Чтение завершено. Готово к изменению.": "Read complete. Ready to edit.",
    "Чтение четырёх параметров…": "Reading four parameters…",
    "Сброс MODE3": "Reset MODE3",
    "Нет связи или выполняется другая операция.": "No connection or another operation is in progress.",
    "Отключить все включённые MODE3 H2–H50 (чётные и нечётные)?": "Disable all enabled MODE3 settings for H2–H50 (even and odd)?",
    " Сброс отменён.": " Reset cancelled.",
    "Неполное чтение MODE3": "Incomplete MODE3 read",
    "Все MODE3 уже отключены. Запись не требуется.": "All MODE3 settings are already disabled. No write is needed.",
    "Нет связи или имеются незавершённые изменения.": "No connection or there are pending changes.",
    "Для сброса углов требуется подключение.": "A connection is required to reset the angles.",
    "Сброс Phase Angle": "Reset Phase Angle",
    "Записать Phase Angle = 0° для H2–H50? Каждая запись будет проверена обратным чтением.": "Write Phase Angle = 0° for H2–H50? Each write will be verified by readback.",
    "Условия изменились; сброс отменён.": "Conditions changed; reset cancelled.",
    "Ожидаю ближайший опрос для чтения Phase Angle…": "Waiting for the next polling cycle to read Phase Angle…",
    " Запись углов отменена.": " Angle write cancelled.",
    "Неполное чтение Phase Angle": "Incomplete Phase Angle read",
    "H{harmonic}: неверный адрес": "H{harmonic}: invalid address",
    "H{harmonic}: недостоверный угол": "H{harmonic}: invalid angle",
    "Запись углов отменена: {exc}": "Angle write cancelled: {exc}",
    "Запись углов: проверено {len(targets)}, пропущено {len(targets)-len(requests)}, к записи {len(requests)}": "Angle write: {len(targets)} checked, {len(targets)-len(requests)} skipped, {len(requests)} to write",
    "Все выбранные углы уже равны заданному значению; запись не требуется.": "All selected angles already match the target value; no write is needed.",
    "Дождитесь завершения текущей операции.": "Wait for the current operation to finish.",
    "H{harmonic}: запись Comp. Rate отсутствует в карте регистров.": "H{harmonic}: Comp. Rate write register is not defined in the register map.",
    "H{harmonic}: Comp. Rate должен быть 0–110%.": "H{harmonic}: Comp. Rate must be between 0 and 110%.",
    "H{harmonic}: запись Phase Angle отсутствует в карте регистров.": "H{harmonic}: Phase Angle write register is not defined in the register map.",
    "H{harmonic}: Phase Angle должен быть −180…180°.": "H{harmonic}: Phase Angle must be within −180…180°.",
    "{address}: сначала прочитайте параметр с прибора.": "{address}: read the parameter from the device first.",
    "{address}: значение вне допустимого диапазона.": "{address}: value is outside the allowed range.",
    "MODE: сначала необходимо успешно прочитать все девять блоков FC04.": "MODE: all nine FC04 blocks must be read successfully first.",
    "MODE: CT Location должен быть заново прочитан.": "MODE: CT Location must be read again.",
    "MODE: Compensation Mode не подтверждён; запись заблокирована.": "MODE: Compensation Mode is not confirmed; write is blocked.",
    "MODE: неизвестная схема CT Location; запись заблокирована.": "MODE: unknown CT Location configuration; write is blocked.",
    "MODE1 разрешён только при CT Location=Load.": "MODE1 is allowed only when CT Location=Load.",
    "MODE2 требует CT Location=Supply/Grid и Compensation Mode=Sequential.": "MODE2 requires CT Location=Supply/Grid and Compensation Mode=Sequential.",
    "H{h}: MODE1 и MODE2 нельзя включать одновременно.": "H{h}: MODE1 and MODE2 cannot be enabled at the same time.",
    "Не прочитана маска {mode.upper()} 0x{address:04X}; запись отменена.": "{mode.upper()} mask 0x{address:04X} has not been read; write cancelled.",
    "Нет изменений для записи.": "There are no changes to write.",
    "Полное сканирование пропущено; готовлю {len(proposals)} адресных записей FC16 с обратной проверкой…": "Full scan skipped; preparing {len(proposals)} addressed FC16 writes with readback verification…",
    "Для MODE требуется актуальная CT Location и маска; обновляю карту перед записью…": "MODE requires current CT Location and mask data; refreshing the map before writing…",
    "неизвестно (без предварительного чтения)": "unknown (not pre-read)",
    "CT Location не подтверждён или имеет неподдерживаемое значение; запись MODE отменена.": "CT Location is unconfirmed or has an unsupported value; MODE write cancelled.",
    "CT Location изменился: MODE1 запись отменена.": "CT Location changed: MODE1 write cancelled.",
    "CT Location изменился: MODE2 запись отменена.": "CT Location changed: MODE2 write cancelled.",
    "Исходную маску MODE повторно прочитать не удалось; запись отменена.": "Could not re-read the original MODE mask; write cancelled.",
    "Значения уже совпадают с устройством.": "Values already match the device.",
    "… ещё {len(requests)-25} параметров": "… {len(requests)-25} more parameters",
    "Подтверждение записи": "Confirm write",
    "Будут записаны {len(requests)} параметров. Каждая операция проверяется обратным чтением.\\n\\n": "{len(requests)} parameters will be written. Each operation will be verified by readback.\\n\\n",
    "\\n\\nПродолжить?": "\\n\\nContinue?",
    "Запись отменена пользователем.": "Write cancelled by user.",
    "Запись 0/{len(requests)}…": "Writing 0/{len(requests)}…",
    "Выберите, какие настройки необходимо загрузить:": "Select which settings to load:",
    "MODE3 и MODE3 Auto не загружаются.": "MODE3 and MODE3 Auto are not loaded.",
    "Подключитесь к фильтру и дождитесь завершения записи.": "Connect to the filter and wait for the write operation to finish.",
    "Экспорт настроек фильтра": "Export filter settings",
    "Чтение настроек…": "Reading settings…",
    "Недостоверное значение": "Invalid value",
    "Не удалось прочитать все настройки. Файл не сохранён.\n": "Could not read all settings. File was not saved.\n",
    "Сохранено параметров: {len(parameters)}\n{path}": "Parameters saved: {len(parameters)}\n{path}",
    "Подключитесь и прочитайте параметры с прибора перед сохранением.": "Connect and read the parameters from the device before saving.",
    "Нет поддерживаемых параметров, успешно прочитанных с прибора.": "No supported parameters have been read successfully from the device.",
    "Сохранить настройки фильтра": "Save filter settings",
    "Не удалось сохранить файл: {exc}": "Failed to save file: {exc}",
    "Сохранено прочитанных параметров: {len(parameters)} · {path}": "Read parameters saved: {len(parameters)} · {path}",
    "Подключитесь и прочитайте параметры с прибора перед загрузкой.": "Connect and read the parameters from the device before loading.",
    "Загрузить настройки фильтра": "Load filter settings",
    "Настройки (*.json *.csv);;JSON (*.json);;CSV (*.csv);;Все файлы (*)": "Settings (*.json *.csv);;JSON (*.json);;CSV (*.csv);;All files (*)",
    "Файл профиля превышает 1 МБ.": "Profile file exceeds 1 MB.",
    "Не удалось прочитать профиль: {exc}": "Failed to read profile: {exc}",
    "Формат файла не распознан как профиль настроек Sinexcel AHF.": "The file format was not recognized as a Sinexcel AHF settings profile.",
    "Запись параметра имеет неверный формат.": "Parameter entry has an invalid format.",
    "Неизвестный адрес {key[1] or '—'}.": "Unknown address {key[1] or '—'}.",
    "Адрес {key[1]} повторяется в файле.": "Address {key[1]} is duplicated in the file.",
    "{record.get('name')}: параметр не был прочитан с прибора.": "{record.get('name')}: parameter has not been read from the device.",
    "{record.get('name')}: значение должно быть конечным числом.": "{record.get('name')}: value must be a finite number.",
    "{record.get('name')}: маска MODE в профиле должна быть целым UInt32.": "{record.get('name')}: MODE mask in the profile must be an integer UInt32.",
    "{record.get('name')}: значение не представимо как число.": "{record.get('name')}: value cannot be represented as a number.",
    "{record.get('name')}: значение {value} вне вариантов/диапазона карты.": "{record.get('name')}: value {value} is outside the options/range in the map.",
    "{record.get('name')}: значение нельзя закодировать в регистры.": "{record.get('name')}: value cannot be encoded into registers.",
    "{request['record'].get('name')}: MODE несовместим с выбранной схемой ТТ / режимом компенсации.": "{request['record'].get('name')}: MODE is incompatible with the selected CT configuration / compensation mode.",
    "Сначала прочитайте все маски MODE.": "Read all MODE masks first.",
    "CSV изменяет MODE гармоник выше H50; загрузка запрещена.": "CSV modifies MODE settings above H50; loading is blocked.",
    "CSV приводит к одновременному MODE1 и MODE2.": "CSV would enable MODE1 and MODE2 simultaneously.",
    "Загрузка отменена: ": "Load cancelled: ",
    "Параметры уже совпадают с файлом; записывать нечего.": "Parameters already match the file; nothing to write.",
    "Подтверждение загрузки параметров": "Confirm parameter load",
    "Будет изменено параметров: {len(requests)}.\\n\\nПродолжить загрузку?": "Parameters to be changed: {len(requests)}.\\n\\nContinue loading?",
    "Загрузка отменена; прибор не изменялся.": "Loading cancelled; the device was not changed.",
    "Условия изменились; загрузка отменена.": "Conditions changed; loading cancelled.",
    "Запись профиля: 0 из {self.register_bulk_total} подтверждено.": "Profile write: 0 of {self.register_bulk_total} confirmed.",
    "Соединение потеряно; остановлено, осталось {remaining} параметров.": "Connection lost; operation stopped with {remaining} parameters remaining.",
    "Запись {index}/{self.register_bulk_total}: {request['record'].get('name')}…": "Writing {index}/{self.register_bulk_total}: {request['record'].get('name')}…",
    "Состояние аварийных сигналов и изменения, полученные по FC02": "Fault status and changes received through FC02",
    "Нет связи с фильтром · данные аварий не получены": "No connection to the filter · fault data not received",
    "История формируется по изменениям аварийных битов FC02; при потере связи сигналы не считаются сброшенными.": "History is based on changes in FC02 fault bits; signals are not considered cleared when communication is lost.",
    "Общий период: Состояние, Фазор сети, Измерения, Гармоники": "Global interval: Status, Grid Phasor, Measurements, Harmonics",
    "Опрос читает FC02 (75 бит), аналоговые регистры 0x0000–0x0087 и CT location 0x2022. Настройки изменяются на вкладке «Параметры».": "Polling reads FC02 (75 bits), analog registers 0x0000–0x0087, and CT Location 0x2022. Settings are changed on the “Parameters” tab.",
    "Восстановить все локальные настройки программы по умолчанию?\n": "Restore all local application settings to their defaults?\n",
    "Настройки активного фильтра и экспортированные файлы не изменятся.\n": "Active filter settings and exported files will not be changed.\n",
    "Программа закроется. Запустите её повторно.": "The application will close. Start it again.",
    "Не удалось полностью сбросить настройки. Проверьте права доступа.": "Could not completely reset the settings. Check access permissions.",
    "Подключите фильтр / Connect the filter first": "Connect the filter first",
    "Запись уже активна / Capture already active": "A capture is already active",
    "Экспорт записи / Export capture": "Export capture",
    "Ожидание запуска / Waiting for OFF → ON": "Waiting for start / OFF → ON",
    "Язык интерфейса": "Interface language",
    "Менеджер языков интерфейса не инициализирован.": "Interface language manager is not initialized.",
    "Текущий язык: Русский. Переключить на English": "Current language: Russian. Switch to English",
    "Current language: English. Switch to Русский": "Current language: English. Switch to Russian",
    "Канал": "Channel",
    "Угол выборки": "Sample angle",
    "К L1 группы": "Relative to group L1",
    "I−U (предв.)": "I−U (preliminary)",
    "Ожидание данных устройства": "Waiting for device data",
    "I/U и токовые межфазные углы предварительные: синхронность токов с другими захватами не подтверждена.": "I/U and current phase-to-phase angles are preliminary: current synchronization with other captures is not confirmed.",
    "Нет корректных данных": "No valid data",
    "Предварительная оценка I−U. Общая временная привязка токового и напряженческого захватов не подтверждена.": "Preliminary I−U estimate. A common time reference for current and voltage captures has not been confirmed.",
    "Фаза относительно начала собственного waveform-буфера; общая опора с напряжением не подтверждена.": "Phase relative to the start of its own waveform buffer; a common voltage reference has not been confirmed.",
    "Относительный угол рассчитан относительно {group_reference}.": "Relative angle calculated with respect to {group_reference}.",
    "Не удалось определить положение ТТ: токовый источник не выбран.": "Could not determine CT location: no current source is selected.",
    "Токовый источник: {snapshot.current.name}. Токовые захваты читаются последовательно и предварительны.": "Current source: {snapshot.current.name}. Current captures are read sequentially and are preliminary.",
    "Цикл {snapshot.cycle or '—'} · Fs={snapshot.sample_rate_hz:.0f} Гц · ": "Cycle {snapshot.cycle or '—'} · Fs={snapshot.sample_rate_hz:.0f} Hz · ",
    "f L1={snapshot.frequencies_hz.get('L1') if snapshot.frequencies_hz.get('L1') is not None else '—'} Гц · ": "f L1={snapshot.frequencies_hz.get('L1') if snapshot.frequencies_hz.get('L1') is not None else '—'} Hz · ",
    "T={timebase.get('period_ms', 0):.3f} мс · окно={timebase.get('buffer_duration_ms', 0):.3f} мс · ": "T={timebase.get('period_ms', 0):.3f} ms · window={timebase.get('buffer_duration_ms', 0):.3f} ms · ",
    "{timebase.get('expected_cycles', 0):.2f} периода · U: {snapshot.voltage.status} · {reason} · {current_warning}": "{timebase.get('expected_cycles', 0):.2f} cycles · U: {snapshot.voltage.status} · {reason} · {current_warning}",
    ". Напряжения синхронны по данным производителя; расчёт углов по waveform остаётся экспериментальным.": ". Voltages are synchronized according to the manufacturer; waveform-based angle calculations remain experimental.",
    "Предварительные измерения: синхронность токов и напряжений не подтверждена.": "Preliminary measurements: current and voltage synchronization has not been confirmed.",
    "Чтение фазора недостоверно: {message}": "Phasor read is invalid: {message}",
    "Данные фазора устарели; векторы временно скрыты.": "Phasor data is stale; vectors are temporarily hidden.",
    "Нет захвата для диагностики.": "No capture is available for diagnostics.",
    "Диагностика источников фазора": "Phasor source diagnostics",
    "Нет актуальных данных для сохранения.": "No current data is available to save.",
    "относительные углы": "relative angles",
    "абсолютные углы": "absolute angles",
    "Фазор сети — {mode}": "Grid phasor — {mode}",
    "Сохранить фазор": "Save phasor",
    "Нет захвата для сохранения.": "No capture is available to save.",
    "Сохранить диагностику фазора": "Save phasor diagnostics",
    "Сохранены Modbus-регистры, Uint8-точки и расчётная диагностика:\n{path}": "Modbus registers, Uint8 samples, and calculated diagnostics saved:\n{path}",
    "Открыть диагностику фазора": "Open phasor diagnostics",
    "Открытые сохранённые диагностические данные: {Path(path).name}. Новые Modbus-запросы не выполнялись.": "Opened saved diagnostic data: {Path(path).name}. No new Modbus requests were made.",
    "Напряжение сети": "Grid voltage",
    "Ток нагрузки": "Load current",
    "Ток компенсации": "Compensation current",
    "Ток сети": "Grid current",
    "Текущий кадр": "Current frame",
    "{selected[0]} · {selected[1]} · ось X: индекс отсчёта (0–127)": "{selected[0]} · {selected[1]} · X-axis: sample index (0–127)",
    "Блок осциллограммы заполнен нулями, но RMS-регистр показывает сигнал.\n": "The waveform block contains only zeros, but the RMS register indicates a signal.\n",
    "Эти отсчёты не отображаются как достоверная осциллограмма.": "These samples are not displayed as a valid waveform.",
    "Осциллограмма ещё не получена\nПодключитесь к фильтру и нажмите «Пуск» для чтения всех четырёх блоков.": "No waveform has been received yet.\nConnect to the filter and click “Start” to read all four blocks.",
    "OFF: точечная · ON: сплошная": "OFF: dotted · ON: solid",
    "Пуск": "Start",
    "Стоп": "Stop",
    "Время захвата:": "Capture duration:",
    "Без ограничения": "Unlimited",
    "Автомасштаб": "Autoscale",
    "Сбросить вид": "Reset view",
    "Фазы:": "Phases:",
    "Сохранить кадр": "Save frame",
    "Сравнить OFF/ON": "Compare OFF/ON",
    "Экспорт CSV": "Export CSV",
    "Ожидание данных. Сырые отсчёты отображаются в кодах 0–255; карта не указывает пересчёт в В/А или временную сетку.": "Waiting for data. Raw samples are displayed as codes 0–255; the register map does not specify conversion to V/A or a time scale.",
    "Метрики по отсчётам появятся после получения блока.": "Sample metrics will appear after a block is received.",
    "Сравнение разных блоков не подтверждает синхронность: общая временная метка/номер выборки в карте не указаны.": "Comparing different blocks does not confirm synchronization: the map does not specify a common timestamp/sample number.",
    "без ограничения": "unlimited",
    "{duration} с после получения первого полного кадра": "{duration} s after the first complete frame is received",
    "Захват запущен: {duration_text}. Ожидаю полный набор блоков в цикле Modbus (интервал 5 с); читаются только регистры R.": "Capture started: {duration_text}. Waiting for the full set of blocks in the Modbus cycle (5 s interval); only R registers are read.",
    "Расширенный захват четырёх блоков остановлен; обычный опрос и данные фазора продолжаются. Последний полный кадр оставлен на экране.": "Extended capture of the four blocks stopped; normal polling and phasor data collection continue. The last complete frame remains on screen.",
    "Выбранное время захвата завершено; последний кадр оставлен на экране.": "Selected capture duration completed; the last frame remains on screen.",
    "Нет кадра для сохранения. Сначала получите waveform-выборку.": "No frame to save. Acquire a waveform sample first.",
    "Кадр сохранён как {state}. Сравнение OFF/ON доступно, когда сохранены оба состояния.": "Frame saved as {state}. OFF/ON comparison is available after both states have been saved.",
    "Полный кадр ещё не получен: нет блока {missing}. Жду следующий цикл; предыдущий кадр сохранён.": "The complete frame has not been received yet: block {missing} is missing. Waiting for the next cycle; the previous frame is retained.",
    "{text} · на экране оставлен последний кадр без обновления.": "{text} · the last frame remains on screen without updates.",
    "Нет новых данных {age:.0f} с · сохранён последний кадр, он устарел.": "No new data for {age:.0f} s · the last frame is retained but is stale.",
    "Связь потеряна": "Connection lost",
    "{SIGNAL_LABELS[key]}: блок не получен": "{SIGNAL_LABELS[key]}: block not received",
    "{phase}: waveform-коды нулевые при RMS рег. {rms_register:.2f} {unit} · адрес/данные недостоверны": "{phase}: waveform codes are zero while RMS register reads {rms_register:.2f} {unit} · address/data are invalid",
    " · RMS рег. {rms_register:.2f} {unit}": " · RMS register {rms_register:.2f} {unit}",
    "{span * 1000:.0f} мс между началом/окончанием блоков": "{span * 1000:.0f} ms between the start/end of blocks",
    "неполный временной охват": "incomplete time coverage",
    "IP не указан": "IP address not specified",
    "Нет данных": "No data",
    "Сначала получите хотя бы одну waveform-выборку.": "Acquire at least one waveform sample first.",
    "Экспорт осциллограммы": "Export waveform",
    "Исходные отсчёты сохранены: {path}": "Raw samples saved: {path}",
    "Открыть осциллограмму CSV": "Open waveform CSV",
    "Загружен сохранённый CSV: {Path(path).name}. Связь с прибором не требуется.": "Loaded saved CSV: {Path(path).name}. No device connection is required.",
    "Ошибка CSV": "CSV error",
    "Не удалось прочитать осциллограмму: {exc}": "Failed to read waveform: {exc}",
    "Сохранить изображение осциллограммы": "Save waveform image",
    "Изображение сохранено: {path}": "Image saved: {path}",
    "Диагностический просмотр сырых байтов. Привязка к гармоникам и масштаб пока не подтверждены.": "Diagnostic view of raw bytes. Harmonic mapping and scaling have not yet been confirmed.",
    "В релизе отсутствует контрольная сумма для {asset_name}.": "The release does not include a checksum for {asset_name}.",
    "Файл SHA-256 для {asset_name} имеет неверный формат.": "The SHA-256 file for {asset_name} has an invalid format.",
    "SHA-256 не совпал для {asset_name}. Файл удалён.": "SHA-256 mismatch for {asset_name}. The file was deleted.",
    "Проверка публичных GitHub Releases…": "Checking public GitHub Releases…",
    "В последнем релизе GitHub не указан номер версии.": "The latest GitHub release does not specify a version number.",
    "В релизе нет установщика AHF-Silumin-Setup.exe.": "The release does not contain AHF-Silumin-Setup.exe.",
    "Подготовка установщика версии {latest_version}…": "Preparing installer version {latest_version}…",
    "В релизе нет ZIP-пакета обновления.": "The release does not contain a ZIP update package.",
    "Подготовка {'инкрементального' if kind == 'patch' else 'полного'} пакета {latest_version}…": "Preparing {'incremental' if kind == 'patch' else 'full'} package {latest_version}…",
    "Загрузка пакета {asset_name}…": "Downloading package {asset_name}…",
    "Загруженный установщик не является Windows EXE.": "The downloaded installer is not a Windows EXE.",
    "Проверка ZIP-архива обновления…": "Verifying update ZIP archive…",
    "В ZIP-архиве повреждён файл {bad}.": "The ZIP archive contains a corrupted file: {bad}.",
    "Версия внутри ZIP не совпадает с GitHub Release.": "The version inside the ZIP does not match the GitHub release.",
    "Патч предназначен для другой установленной версии.": "The patch is intended for a different installed version.",
    "Публичных релизов или файлов обновления пока нет.": "No public releases or update files are available yet.",
    "GitHub временно ограничил запросы. Повторите проверку позже.": "GitHub has temporarily rate-limited requests. Try again later.",
    "GitHub вернул HTTP {exc.code}.": "GitHub returned HTTP {exc.code}.",
    "Файл установщика не найден.": "Installer file not found.",
    "Файл установки не является Windows EXE.": "The installer file is not a Windows EXE.",
    "Инкрементальная установка доступна только в установленной EXE-версии.": "Incremental installation is available only in the installed EXE version.",
    "Не найден install_manifest.json. Сначала запустите Setup.": "install_manifest.json was not found. Run Setup first.",
    "ZIP-пакет обновления не найден.": "Update ZIP package not found.",
    "Некорректная контрольная сумма SHA-256.": "Invalid SHA-256 checksum.",
    "Проверка SHA-256 ZIP-пакета…": "Verifying update ZIP SHA-256…",
    "Контрольная сумма ZIP-пакета не совпала. Установка отменена.": "ZIP checksum mismatch. Installation cancelled.",
    "Повреждён ZIP-архив: {bad}.": "Corrupted ZIP archive: {bad}.",
    "Версия в ZIP-пакете не совпадает с релизом.": "The version in the ZIP package does not match the release.",
    "Версия install_manifest.json не совпадает с релизом.": "The install_manifest.json version does not match the release.",
    "Этот патч предназначен для другой установленной версии.": "This patch is intended for a different installed version.",
    "Неизвестный режим пакета обновления.": "Unknown update package type.",
    "Полный пакет не содержит все файлы итогового manifest.": "The full package does not contain all files listed in the final manifest.",
    "Файл {relative} отсутствует в итоговом manifest.": "File {relative} is missing from the final manifest.",
    "SHA-256 {relative} в метаданных не совпадает с manifest.": "SHA-256 for {relative} in the metadata does not match the manifest.",
    "Файл {relative} отсутствует в ZIP-пакете.": "File {relative} is missing from the ZIP package.",
    "Размер файла {relative} не совпадает с manifest.": "File size for {relative} does not match the manifest.",
    "Контрольная сумма файла {relative} не совпадает.": "File checksum for {relative} does not match.",
    "Проверка и подготовка изменённых файлов: {index}/{len(update_files)}": "Verifying and preparing changed files: {index}/{len(update_files)}",
    "Пакет одновременно удаляет и устанавливает один файл.": "The package both deletes and installs the same file.",
    "В установленной папке не найден основной EXE-файл.": "The main EXE file was not found in the installation folder.",
    "Ожидание закрытия AHF Control для замены изменённых файлов…": "Waiting for AHF Control to close before replacing changed files…",
    "Состояние": "Status",
    "Фазор сети": "Grid phasor",
    "Измерения": "Measurements",
    "Параметры": "Parameters",
    "Настройка фильтра": "Filter settings",
    "Журнал событий": "Event log",
    "Журнал аварий": "Fault log",
    "Подключение": "Connection",
    "Гармоники": "Harmonics",
    "Обзор электрических параметров и качества сети": "Electrical parameters and power quality overview",
    "Таблица измерений": "Measurement table",
    "Параметр": "Parameter",
    "Ед.": "Unit",
    "Напряжение": "Voltage",
    "Ток": "Current",
    "Компенсация": "Compensation",
    "Ожидание измерений": "Waiting for measurements",
    "ФАЗОР СЕТИ": "GRID PHASOR",
    "Сохранить изображение PNG": "Save PNG image",
    "Сохранить диагностику CSV": "Save diagnostics CSV",
    "Открыть CSV": "Open CSV",
    "Диагностика": "Diagnostics",
    "Векторы:": "Vectors:",
    "Читать Comp Current": "Read Comp Current",
    "Мин. амплитуда:": "Min. amplitude:",
    "Мин. SNR:": "Min. SNR:",
    "Мин. R²:": "Min. R²:",
    "Допуск периода:": "Period tolerance:",
    "Стабильность:": "Stability:",
    "Статус": "Status",
    "Нет данных для диагностики.": "No data available for diagnostics.",
    "Диагностика фазора": "Phasor diagnostics",
    "Сохранить CSV": "Save CSV",
    "Закрыть": "Close",
    "Сначала получите данные": "Acquire data first",
    "Недоступен": "Unavailable",
    "Данные фазора устарели": "Phasor data is stale",
    "ОЖИДАНИЕ": "WAITING",
    "Неполные данные": "Incomplete data",
    "Ошибка чтения": "Read error",
    "Связь потеряна. Последние данные устарели и не обновляются.": "Connection lost. The last data is stale and is no longer being updated.",
    "Фильтр: связь потеряна; показания неактуальны": "Filter: connection lost; readings are stale",
    "Связь установлена; чтение FC02 и FC04 успешно": "Connection established; FC02 and FC04 reads successful",
    "Нет связи": "No connection",
    "Последовательность: нет связи": "Sequence: no connection",
    "Выборка фазора: нет связи": "Phasor sample: no connection",
    "CT location не получен или имеет неизвестное значение": "CT Location was not received or has an unknown value",
    "Последовательность не определена · ошибка чтения фазных осциллограмм": "Sequence undefined · phase waveform read error",
    "Устарело": "Stale",
    "Отключено": "Disabled",
    "Нет связи с AHF": "No connection to AHF",
    "Связь остановлена до проверки": "Connection stopped before verification",
    "Проверка не выполнена": "Verification not performed",
    "Подключение к прибору…": "Connecting to the device…",
    "Чтение прервано": "Read interrupted",
    "Состояние подтверждено": "State confirmed",
    "Команда отправлена, состояние пока не подтверждено. Проверьте фильтр.": "Command sent; state has not yet been confirmed. Check the filter.",
    "Команда не подтверждена: {exc}. Автоповтор не выполняется.": "Command not confirmed: {exc}. No automatic retry will be performed.",
    "Неполное чтение общих углов": "Incomplete global angle read",
    "Неполное чтение или смена вкладки": "Incomplete read or tab change",
    "Предварительное чтение параметров выполнено.": "Preliminary parameter read completed.",
    "Предварительное чтение отменено: {exc}": "Preliminary read cancelled: {exc}",
    "Контрольное чтение завершено": "Verification read completed",
    "CT Location: неполное чтение; запись MODE запрещена": "CT Location: incomplete read; MODE write blocked",
    "CT Location: запись выбранного MODE запрещена": "CT Location: write for the selected MODE is blocked",
    "Не удалось прочитать схему ТТ и режим компенсации.": "Failed to read CT configuration and compensation mode.",
    "Текущая схема ТТ не соответствует выбранному режиму. ": "The current CT configuration does not match the selected mode. ",
    "MODE1 требует Load.": "MODE1 requires Load.",
    "MODE2 требует Supply/Grid.": "MODE2 requires Supply/Grid.",
    "MODE2 требует Compensation Mode = Sequential.": "MODE2 requires Compensation Mode = Sequential.",
    "Не удалось подтвердить режим компенсации.": "Could not confirm the compensation mode.",
    "Операция остановлена.": "Operation stopped.",
    "Контрольное чтение {key.upper()} не совпало. Операция остановлена.": "{key.upper()} verification read does not match. Operation stopped.",
    "Запись подтверждена.": "Write confirmed.",
    "Неполная маска MODE": "Incomplete MODE mask",
    "Некорректная маска MODE": "Invalid MODE mask",
    "Маска уже совпадает; FC16 пропущен": "Mask already matches; FC16 skipped",
    "Вкладка изменена; запись отменена.": "Tab changed; write cancelled.",
    "Исключение Modbus от устройства": "Modbus exception returned by device",
    "Неполный ответ FC03: получено {len(values)} из 18 регистров": "Incomplete FC03 response: received {len(values)} of 18 registers",
    "Неполный блок осциллограммы 0x{start:04X}: получено {len(registers)} из 64 регистров": "Incomplete waveform block 0x{start:04X}: received {len(registers)} of 64 registers",
    "{signal_name} {phase}: ошибка чтения осциллограммы 0x{address:04X}: {exc}": "{signal_name} {phase}: waveform read error at 0x{address:04X}: {exc}",
    "Неполный ответ: получено {len(candidate)} из 64 регистров": "Incomplete response: received {len(candidate)} of 64 registers",
    "Читаю {family}, адрес 0x{offset:04X}, элементов: {quantity}…": "Reading {family}, address 0x{offset:04X}, items: {quantity}…",
    "Карта опрошена: получено точек {len(values)}": "Map scan complete: {len(values)} samples received",
    "Чтение остановлено: получено точек {len(values)}": "Read stopped: {len(values)} samples received",
    "Неизвестный тип Histogram.": "Unknown histogram type.",
    "Неполный ответ: {len(candidate)}/40 регистров": "Incomplete response: {len(candidate)}/40 registers",
    "Неполный Float32: {len(candidate)}/2": "Incomplete Float32 value: {len(candidate)}/2",
    "Ошибка связи: {message}": "Communication error: {message}",
    "Нет актуальной связи · последнее состояние аварий сохранено на экране": "No active connection · last fault state remains on screen",
    "Неисправность ограничителя перенапряжения": "Surge protective device fault",
    "Короткое замыкание инвертора": "Inverter short circuit",
    "Аномальный выходной ток": "Abnormal output current",
    "Неисправность вспомогательного питания": "Auxiliary power supply fault",
    "Неисправность предохранителя": "Fuse fault",
    "Неисправность вентилятора": "Fan fault",
    "Перегрев инвертора": "Inverter overtemperature",
    "Ошибка настройки коэффициента ТТ": "CT ratio configuration error",
    "Перегрузка инвертора": "Inverter overload",
    "Системная неисправность": "System fault",
    "Аномальная частота сети": "Abnormal grid frequency",
    "Аномальное напряжение сети": "Abnormal grid voltage",
    "Нарушение чередования фаз": "Incorrect phase sequence",
    "Несовместимость ПО управления": "Control software incompatibility",
    "Ошибка настройки параметров контроллера": "Controller parameter configuration error",
    "Ошибка настройки параметров монитора": "Monitor parameter configuration error",
    "Ошибка чтения мощности": "Power reading error",
    "Аварийный останов EPO": "Emergency stop (EPO)",
    "Аномальный дифференциальный ток шины": "Abnormal bus differential current",
    "Ошибка калибровки нуля ТТ": "CT zero calibration error",
    "Ошибка связи с модулем": "Module communication error",
    "Несовместимость ПО модуля": "Module software incompatibility",
    "Активна при первом чтении": "Active on first read",
    "Авария активирована": "Fault activated",
    "Авария сброшена": "Fault cleared",
    "АКТИВНАЯ": "ACTIVE",
    "Активных аварий: {len(current)}": "Active faults: {len(current)}",
    "Аварийные сигналы не активны · последнее чтение получено": "No active fault signals · latest read received",
    "Связь прервана: проверьте Comp. Rate на фильтре": "Connection interrupted: check Comp. Rate on the filter",
    "Связь прервана. Файл не сохранён.": "Connection interrupted. File was not saved.",
    "Связь прервана. Проверьте состояние MODE3 на дисплее фильтра.": "Connection interrupted. Check MODE3 status on the filter display.",
    "Завершение фонового опроса…": "Stopping background polling…",
    "Сначала отключите связь с фильтром и дождитесь завершения опроса.": "Disconnect from the filter first and wait for polling to finish.",
    "Версия {APP_VERSION}": "Version {APP_VERSION}",
    "Проверить обновления": "Check for updates",
    "Проверка GitHub…": "Checking GitHub…",
    "Подключение к публичным обновлениям GitHub…": "Connecting to public GitHub updates…",
    "Загрузка пакета: {downloaded / 1048576:.1f} / {total / 1048576:.1f} МБ": "Downloading package: {downloaded / 1048576:.1f} / {total / 1048576:.1f} MB",
    "Загрузка…": "Downloading…",
    "Получено {downloaded / 1048576:.1f} МБ…": "Downloaded {downloaded / 1048576:.1f} MB…",
    "Выполняется…": "In progress…",
    "Не удалось выполнить обновление": "Update failed",
    "Установлена последняя версия {result.get('current', APP_VERSION)}": "Latest version {result.get('current', APP_VERSION)} is installed",
    "Обновлений нет.\nТекущая версия: {result.get('current', APP_VERSION)}": "No updates available.\nCurrent version: {result.get('current', APP_VERSION)}",
    "\nПоследняя версия GitHub: {result.get('latest', '—')}": "\nLatest GitHub version: {result.get('latest', '—')}",
    "Требуется первичная установка": "Initial installation required",
    "Для перехода на новую установочную систему доступна версия {result['latest']}.\n\n": "Version {result['latest']} is available to migrate to the new installation system.\n\n",
    "Установщик: {result.get('name', 'AHF-Silumin-Setup.exe')}\n": "Installer: {result.get('name', 'AHF-Silumin-Setup.exe')}\n",
    "Размер: {size_mb:.1f} МБ\nSHA-256 проверен.\n\n": "Size: {size_mb:.1f} MB\nSHA-256 verified.\n\n",
    "После установки программа будет запускаться из установленной папки. ": "After installation, the application will run from the installation folder. ",
    "Следующие обновления будут скачивать только изменённые файлы.\n\n": "Future updates will download only changed files.\n\n",
    "Запустить установщик сейчас?": "Run the installer now?",
    "Доступно обновление": "Update available",
    "Доступна новая версия {result['latest']} (установлена {APP_VERSION}).\n\n": "A new version {result['latest']} is available (installed: {APP_VERSION}).\n\n",
    "Пакет: {result.get('name', 'ZIP update')}\n": "Package: {result.get('name', 'ZIP update')}\n",
    "Размер: {size_mb:.2f} МБ\nSHA-256 проверен.\n\n": "Size: {size_mb:.2f} MB\nSHA-256 verified.\n\n",
    "Скачать и применить обновление сейчас?": "Download and install the update now?",
    "Обновление загружено и проверено; установка отложена": "Update downloaded and verified; installation postponed",
    "Запуск мастера установки…": "Launching installation wizard…",
    "Пакет обновления скачан и проверен": "Update package downloaded and verified",
    "Обновление загружено": "Update downloaded",
    "Пакет скачан и проверен:\n{result['path']}\n": "Package downloaded and verified:\n{result['path']}\n",
    "Для применения запустите установленную EXE-версию.": "Run the installed EXE version to apply the update.",
    "Проверка и подготовка изменённых файлов…": "Verifying and preparing changed files…",
    "Ошибка установки обновления": "Update installation error",
    "Установка обновления": "Installing update",
    "Изменённые файлы проверены и подготовлены. Сейчас программа закроется, ": "Changed files have been verified and prepared. The application will now close, ",
    "заменит только обновлённые файлы и автоматически запустится снова.": "replace only the updated files, and restart automatically.",
    "Доступ к интервалам обновления": "Refresh interval access",
    "Введите пароль:": "Enter password:",
    "Периоды чтения в секундах. Первичное чтение и проверка записи не задерживаются.": "Read intervals in seconds. Initial reads and write verification are not delayed.",
    "Осциллограммы: отдельная настройка на вкладке Измерения. Общий период задаётся без пароля на вкладке Подключение.": "Waveforms: configured separately on the Measurements tab. The global interval is set without a password on the Connection tab.",
    "Ошибка сохранения": "Save error",
    "Не удалось сохранить интервалы в постоянном хранилище. Проверьте права доступа.": "Could not save intervals to persistent storage. Check access permissions.",
    "Настройки сохранены и будут использованы при следующем запуске программы.": "Settings saved. They will be applied the next time the application starts.",
    "Остановка опроса…": "Stopping polling…",
    "Нужен IP-адрес": "IP address required",
    "Введите IP-адрес AHF.": "Enter the AHF IP address.",
    "Начат опрос {host}:{self.port.value()}, Unit ID {self.unit.value()}": "Polling started for {host}:{self.port.value()}, Unit ID {self.unit.value()}",
    "нет связи с AHF": "no connection to AHF",
    "U угол: абс. / относительно U L1": "U angle: absolute / relative to U L1",
    "I угол: абс. / относительно I L1": "I angle: absolute / relative to I L1",
    "экспериментальный": "experimental",
    "Недостоверен / нет данных": "Invalid / no data",
    "недостоверный": "invalid",
    "недостовер": "invalid",
    "предварительный": "preliminary",
    "предваритель": "preliminary",
    "не подтвержд": "not confirmed",
    "расчёт отложен": "calculation deferred",
    "текущий этап охватывает только напряжения": "the current stage covers voltage only",
    "расчёт отложен до отдельного этапа": "calculation deferred until a separate stage",
    "Источник угла U: {u_status}; I: {i_status}": "Angle source U: {u_status}; I: {i_status}",
    "Опора U L1": "U L1 reference",
    "Недоступен · расчёт токов отложен": "Unavailable · current calculation deferred",
    "Не рассчитывается на этом этапе": "Not calculated at this stage",
    "U угол относительно U L1": "U angle relative to U L1",
    "U абсолютный угол относительно U L1": "U absolute angle relative to U L1",
    "I угол относительно I L1": "I angle relative to I L1",
    "I абсолютный угол относительно U L1": "I absolute angle relative to U L1",
    "Оценка углов experimental, а не сертифицированное измерение производителя.": "Angle estimation is experimental, not a manufacturer-certified measurement.",
    "{('Относительный режим' if relative_mode else 'Абсолютный режим')} · U {voltage_fit['status']} · ": "{('Relative mode' if relative_mode else 'Absolute mode')} · U {voltage_fit['status']} · ",
    "результат экспериментальный; RMS взяты из регистров устройства": "result is experimental; RMS values are read from device registers",
    "{('Относительный режим' if relative_mode else 'Абсолютный режим')} · ": "{('Relative mode' if relative_mode else 'Absolute mode')} · ",
    "{('данные CSV · ' if bundle.get('offline_csv_path') else '')}углы U недостоверны: ": "{('CSV data · ' if bundle.get('offline_csv_path') else '')}U angles are invalid: ",
    "нет корректной частоты": "no valid frequency",
    "Источник угла: экспериментальная аппроксимация waveform · ": "Angle source: experimental waveform fit · ",
    "{('данные CSV · ' if bundle.get('offline_csv_path') else '')}": "{('CSV data · ' if bundle.get('offline_csv_path') else '')}",
    "отсчётов, fs={voltage_fit['sample_rate_hz']:.0f} Гц; ": "samples, fs={voltage_fit['sample_rate_hz']:.0f} Hz; ",
    "f={frequency_text} Гц; ": "f={frequency_text} Hz; ",
    "остаток L1={fit_l1.get('residual_rms_counts', 0):.2f} отсчёта; ": "L1 residual={fit_l1.get('residual_rms_counts', 0):.2f} samples; ",
    "допуск {self.phasor_window_tolerance.value():.1f}°); ": "tolerance {self.phasor_window_tolerance.value():.1f}°); ",
    "стабильность циклов: {'пройдена' if stable else 'ещё не подтверждена'} ": "cycle stability: {'passed' if stable else 'not yet confirmed'} ",
    "Tпериода={period_text} мс; ": "Period T={period_text} ms; ",
    "буфер={buffer_duration_text} мс / {cycles_text} периода. ": "buffer={buffer_duration_text} ms / {cycles_text} cycles. ",
    "128 отсчётов не трактуются как один период; ": "128 samples are not assumed to represent one period; ",
    "Проверка выполнена по полной выборке 128 точек; результат экспериментальный.": "Verification used the complete 128-point sample; the result is experimental.",
    "Экспорт фазора": "Export phasor",
    "Нет данных фазора для сохранения.": "No phasor data is available to save.",
    "Сохранить захват фазора": "Save phasor capture",
    "Исходные регистры, Uint8, RMS и диагностика аппроксимации сохранены:\n{path}": "Raw registers, Uint8 samples, RMS values, and fit diagnostics saved:\n{path}",
    "Загрузить захват фазора": "Load phasor capture",
    "CSV (*.csv);;Все файлы (*)": "CSV (*.csv);;All files (*)",
    "Загрузка фазора": "Load phasor",
    "Некорректный или недоступный файл CSV: {exc}": "Invalid or unavailable CSV file: {exc}",
    "В CSV не найдено ни одного полного шестидесятичетырёхрегистрового канала.": "No complete 64-register channel was found in the CSV.",
    "Последовательность: данные устарели": "Sequence: data is stale",
    "Выборка фазора: устарела ({age:.1f} с); векторы скрыты": "Phasor sample: stale ({age:.1f} s); vectors hidden",
    "Связь установлена; данные читаются": "Connection established; reading data",
    "Нет связи — выполняется повторное подключение": "Connection lost — reconnecting",
    "Чтение остановлено при смене вкладки": "Read stopped after tab change",
    "Запись отменена": "Write cancelled",
    "Опрос остановлен до адресного чтения FC03.": "Polling stopped before addressed FC03 read.",
    "Опрос остановлен до отправки FC16; запись не выполнялась.": "Polling stopped before FC16 was sent; no write was performed.",
    "Экспорт настроек CSV": "Export settings CSV",
    "Сохранить настройки": "Save settings",
    "Импорт настроек CSV": "Import settings CSV"
})



# Additional translations for settings, reports, phasor diagnostics and Modbus errors.
TRANSLATIONS.update({
    "Настройка": "Settings",
    "Начальный угол / Start angle": "Starting angle",
    "Конечный угол / End angle": "Ending angle",
    "Точки / Points": "Points",
    "Стабилизация / Settling (s)": "Stabilization (s)",
    "Шаг / Fine step": "Fine step",
    "Допуск": "Tolerance",
    "От": "From",
    "До": "Before",
    "Применить": "Apply",
    "Invalid range / Некорректный диапазон": "Invalid range",
    "Закрытие отменено: восстановление исходных углов не подтверждено.\n": "Close cancelled: restoring the original angles was not confirmed.\n",
    "Connection lost / Связь прервана": "Connection lost",
    "Ожидание завершения предыдущей записи…": "Waiting for the previous write to finish…",
    "Нет подключения. Значение не отправлено.": "Not connected. Value was not sent.",
    "{address}: регистр отсутствует в карте.": "{address}: register is not listed in the map.",
    "{address}: допустимо {low:g}…{high:g}°.": "{address}: allowed range is {low:g}…{high:g}°.",
    "{address}: нет значения в последнем общем опросе. Обновите общие параметры.": "{address}: no value in the latest general poll. Refresh the general parameters.",
    "{address}: отправка {value:.2f}° через FC16…": "{address}: sending {value:.2f}° via FC16…",
    "Остановка и восстановление исходных углов…": "Stopping and restoring the original angles…",
    "Нет формата данных": "No data format",
    "Ожидание": "Waiting",
    "Big-endian (по карте)": "Big-endian (per map)",
    "Статус и аварии": "Status and faults",
    "Аналоговые измерения": "Analog measurements",
    "Основные настройки": "Basic settings",
    "Фазовые углы": "Phase angles",
    "Степень компенсации гармоник": "Harmonic compensation level",
    "Команды и калибровки": "Commands and calibration",
    " записей": " records",
    "Не удалось сохранить CSV: {exc}": "Failed to save CSV: {exc}",
    "Δ отсчётов: {abs(self.cursor_samples[1][0] - self.cursor_samples[0][0]):.1f} · ": "Δ samples: {abs(self.cursor_samples[1][0] - self.cursor_samples[0][0]):.1f} · ",
    "Δ кода: {abs(self.cursor_samples[1][1] - self.cursor_samples[0][1]):.1f}": "Δ code: {abs(self.cursor_samples[1][1] - self.cursor_samples[0][1]):.1f}",
    "10 с": "10 s",
    "30 с": "30 s",
    "1 мин": "1 min",
    "5 мин": "5 min",
    "Сохранить PNG": "Save PNG",
    "Modbus TCP {device_ip} · кадр {stamp} · обновление {interval:g} с · CT Location {self.frame.get('ct_location','UNKNOWN')} · CT Ratio {ratio if ratio is not None else 'не прочитан'} · Grid Frequency {freq_text} Hz (регистры) · {span_text}.": "Modbus TCP {device_ip} · frame {stamp} · refresh {interval:g} s · CT Location {self.frame.get('ct_location','UNKNOWN')} · CT Ratio {ratio if ratio is not None else 'not read'} · Grid Frequency {freq_text} Hz (registers) · {span_text}.",
    " кодов": " codes",
    " дБ": " dB",
    " отсч.": " samples",
    "предвар": "preliminary",
    "не подтверж": "not confirmed",
    "Открыть диагностику": "Open diagnostics",
    "CSV не удалось прочитать: {exc}": "Failed to read CSV: {exc}",
    "Открыты сохранённые диагностические данные: {Path(path).name}. Новые Modbus-запросы не выполнялись.": "Opened saved diagnostic data: {Path(path).name}. No new Modbus requests were sent.",
    "Данные вкладки «Настройка фильтра» обновлены; {group}: {len(values)} точек": "Filter Settings tab data updated; {group}: {len(values)} points",
    "Неполный ответ": "Incomplete response",
    "Операция остановлена": "Operation stopped",
    "FC16 {r['address']:#06x}: {exc}; повтор не выполнялся": "FC16 {r['address']:#06x}: {exc}; no retry was performed",
    "FC16 принят; ожидается проверка": "FC16 accepted; waiting for verification",
    "; блоков с ответом-ошибкой {len(errors)}.": "; blocks with error responses: {len(errors)}.",
    "Соединение потеряно при пакетной записи Comp.Rate: ": "Connection lost during Comp.Rate batch write: ",
    "успешно FC16-блоков {completed_chunks}/{len(chunks)}; ": "{completed_chunks}/{len(chunks)} FC16 blocks completed successfully; ",
    "последний ответ не получен: {exc}. ": "last response not received: {exc}. ",
    "Часть значений могла примениться; автоматический повтор не выполнялся.": "Some values may have been applied; no automatic retry was performed.",
    "FC16 отклонён на блоке {completed_chunks + 1}/{len(chunks)}: {exc}. ": "FC16 rejected at block {completed_chunks + 1}/{len(chunks)}: {exc}. ",
    "Оставшиеся блоки не отправлялись; автоматический переход на одиночные записи не выполнялся.": "Remaining blocks were not sent; no automatic fallback to individual writes was performed.",
    "Все {completed_chunks}/{len(chunks)} FC16-блоков подтверждены, ": "All {completed_chunks}/{len(chunks)} FC16 blocks were confirmed, ",
    "но соединение потеряно при контрольном FC03: {exc}.": "but the connection was lost during FC03 verification: {exc}.",
    "но контрольное чтение FC03 не удалось: {exc}.": "but the FC03 verification read failed: {exc}.",
    "Подтверждены все {completed_chunks}/{len(chunks)} FC16-блоков ": "All {completed_chunks}/{len(chunks)} FC16 blocks confirmed ",
    "(шаг до 8 регистров); выполнено контрольное FC03 чтение 98 регистров.": "(up to 8 registers per block); FC03 verification read of 98 registers completed.",
    "FC04 предварительное чтение 0x{address:04X} не выполнено: ": "FC04 pre-read at 0x{address:04X} failed: ",
    "{mode_read_exc}. FC16 не отправлялся.": "{mode_read_exc}. FC16 was not sent.",
    "FC04 0x{address:04X}: получено {len(mode_words)} из 2 регистров.": "FC04 0x{address:04X}: received {len(mode_words)} of 2 registers.",
    "FC04 0x{address:04X}: некорректная Float32 маска MODE {mode_value!r}.": "FC04 0x{address:04X}: invalid Float32 MODE mask {mode_value!r}.",
    "Ответ FC16 не получен: {exc}. Значение могло примениться; автоматический повтор не выполнялся.": "FC16 response not received: {exc}. The value may have been applied; no automatic retry was performed.",
    "FC16 не подтверждён: {exc}. Повтор не выполнялся.": "FC16 not confirmed: {exc}. No retry was performed.",
    "FC16 подтверждён; соединение потеряно при проверке чтения: {exc}.": "FC16 confirmed; connection lost during readback verification: {exc}.",
    "FC16 подтверждён; чтение для проверки не удалось: {readback_error}.": "FC16 confirmed; verification read failed: {readback_error}.",
    "FC16 подтверждён; чтение регистра совпало с записанными словами.": "FC16 confirmed; register readback matches the written words.",
    "FC16 подтверждён устройством; карта не разрешила проверить чтение назад.": "FC16 confirmed by the device; the map does not allow readback verification.",
    "FC16 подтверждён, но прочитанное значение отличается; проверьте параметр.": "FC16 confirmed, but the read value differs; check the parameter.",
    "Неполное чтение токов фильтра": "Incomplete filter current read",
    "Неполное чтение угла": "Incomplete angle read",
    "Адресное чтение FC03 выполнено.": "Addressed FC03 read completed.",
    "Адресное чтение FC03 не выполнено: {exc}": "Addressed FC03 read failed: {exc}",
    "В релизе отсутствует ZIP-пакет обновления.": "The release does not contain an update ZIP package.",
    "Частота сети": "Grid frequency",
    "Гц": "Hz",
    "Cos φ сети": "Grid power factor",
    "Cos φ нагрузки": "Load power factor",
    "Общая информация": "General information",
    "Электрические параметры": "Electrical parameters",
    "Таблицы гармоник": "Harmonic tables",
    "Настройки компенсации": "Compensation settings",
    "Все гармоники": "All harmonics",
    "Сбор отменён": "Collection cancelled",
    "Нет данных 0x{a:04X}": "No data at 0x{a:04X}",
    "Коэффициент ТТ": "CT ratio",
    "Работа": "Running",
    "Остановлен": "Stopped",
    "Общее": "General",
    "Не удалось открыть PDF": "Failed to open PDF",
    "Вкл.": "On",
    "Выкл.": "Off",
    "Оборудование": "Equipment",
    "Модель": "Model",
    "Серийный номер": "Serial number",
    "Измерение": "Measurement",
    "п.п.": "pp",
    "Общая информация и измерения": "General information and measurements",
    "нечётные": "odd",
    "чётные": "even",
    "Необработанные байтовые позиции; соответствие H и масштаб не подтверждены": "Raw byte positions; harmonic mapping and scaling have not been confirmed",
    "Позиция": "Position",
    "Среднее": "Average",
    "Таблица: ": "Table: ",
    "Угол °": "Angle °",
    " · Uint8 · 40 мс": " · Uint8 · 40 ms",
    "Осциллограммы": "Waveforms",
    "Предварительные измерения: синхронность не подтверждена": "Preliminary measurements: synchronization has not been confirmed",
    "После": "After",
    "Снижение": "Reduction",
    "Снижение %": "Reduction %",
    "При изменении нагрузки сопоставимость ограничена.": "Comparability is limited when the load changes.",
    "Сравнение измерений": "Measurement comparison",
    "Нет выбранных данных": "No data selected",
    "декодирование невозможно: нет полной пары 16-битных слов": "decoding impossible: no complete pair of 16-bit words",
    "ошибка Float32: {exc}": "Float32 error: {exc}",
    "значение Float32 некорректно (NaN/Inf)": "invalid Float32 value (NaN/Inf)",
    "Float32 IEEE-754, порядок слов Big-Endian": "Float32 IEEE-754, Big-Endian word order",
    "  Сырые регистры: ответ отсутствует": "  Raw registers: no response",
    "  Сырые регистры (адрес: значение):": "  Raw registers (address: value):",
    "0x{address + start + index:04X}=н/д": "0x{address + start + index:04X}=N/A",
    "Нет полученной выборки фазора. Подключитесь к устройству и дождитесь цикла опроса.": "No phasor sample received. Connect to the device and wait for a polling cycle.",
    "Устройство: {bundle.get('device_ip') or 'не указано'} · цикл: {bundle.get('phasor_cycle_number', '—')}": "Device: {bundle.get('device_ip') or 'not specified'} · cycle: {bundle.get('phasor_cycle_number', '—')}",
    "Выборка: {_timestamp(bundle.get('measured_at'))}": "Sample: {_timestamp(bundle.get('measured_at'))}",
    "Waveform capture: {_timestamp(bundle.get('waveform_measured_at'))} · частота считана: ": "Waveform capture: {_timestamp(bundle.get('waveform_measured_at'))} · frequency read: ",
    "Запросы RMS (из штатного цикла; повторных запросов при открытии окна нет):": "RMS requests (from the normal polling cycle; no repeated requests are made when this window opens):",
    "ОТВЕТ ПОЛУЧЕН": "RESPONSE RECEIVED",
    "ОШИБКА / НЕТ ОТВЕТА": "ERROR / NO RESPONSE",
    "\n{request.get('source', 'Источник')}: {state}": "\n{request.get('source', 'Source')}: {state}",
    "  Запрос: {request.get('function', 'FC?')} 0x{address:04X}, количество {request.get('quantity', '—')} регистров": "  Request: {request.get('function', 'FC?')} 0x{address:04X}, quantity {request.get('quantity', '—')} registers",
    "  Время отправки: {sent} · получения: {received}": "  Sent at: {sent} · received at: {received}",
    "  Причина: {request['error']}": "  Reason: {request['error']}",
    "Декодирование RMS:": "RMS decoding:",
    "не определён": "not determined",
    "Источник тока по CT Location: {current_source}": "Current source based on CT Location: {current_source}",
    "запрос не найден в диагностике": "request not found in diagnostics",
    "  {title} 0x{address:04X}: НЕ ПОЛУЧЕНО · {reason or 'ответ отсутствует'}": "  {title} 0x{address:04X}: NOT RECEIVED · {reason or 'no response'}",
    "  {title} {function} 0x{address:04X}: НЕ ДЕКОДИРОВАНО · {raw_text} · {decode_status}": "  {title} {function} 0x{address:04X}: NOT DECODED · {raw_text} · {decode_status}",
    "  I L1/L2/L3: не декодировано · CT Location не определён, отображение RMS требует выбранной ветви": "  I L1/L2/L3: not decoded · CT Location is undetermined; RMS display requires a selected source path",
    "Экспериментальная синусоидальная аппроксимация waveform:": "Experimental sinusoidal waveform fit:",
    "  Fs: {sine_fit.get('sample_rate_hz', '—')} Гц; частоты f берутся из регистров 0x007C/0x007E/0x0080.": "  Fs: {sine_fit.get('sample_rate_hz', '—')} Hz; frequencies f are read from registers 0x007C/0x007E/0x0080.",
    "  Группа {title}: {fit.get('status', 'нет выборки')} · {fit.get('reason', 'осциллограмма ещё не прочитана')}": "  Group {title}: {fit.get('status', 'no sample')} · {fit.get('reason', 'waveform has not been read yet')}",
    "    {title} {phase}: данных нет": "    {title} {phase}: no data",
    "    {title} {phase}: addr={item.get('register_address', '—')} · {item.get('register_count', '—')} рег. · ": "    {title} {phase}: addr={item.get('register_address', '—')} · {item.get('register_count', '—')} registers · ",
    "N={item.get('sample_count', 0)} · f={item.get('frequency_hz', '—')} Гц · ": "N={item.get('sample_count', 0)} · f={item.get('frequency_hz', '—')} Hz · ",
    "T={item.get('expected_period_ms', '—')} мс · буфер={item.get('buffer_duration_ms', '—')} мс / ": "T={item.get('expected_period_ms', '—')} ms · buffer={item.get('buffer_duration_ms', '—')} ms / ",
    "{item.get('expected_cycles_in_buffer', '—')} периода · Fs={item.get('sample_rate_hz', sine_fit.get('sample_rate_hz', '—'))} Гц · ": "{item.get('expected_cycles_in_buffer', '—')} cycles · Fs={item.get('sample_rate_hz', sine_fit.get('sample_rate_hz', '—'))} Hz · ",
    "Δt частота/захват={item.get('frequency_waveform_delta_ms', '—')} мс · ": "Δt frequency/capture={item.get('frequency_waveform_delta_ms', '—')} ms · ",
    "φ-кандидат={item.get('phase_candidate_deg', item.get('phase_deg', '—'))}° · ": "φ candidate={item.get('phase_candidate_deg', item.get('phase_deg', '—'))}° · ",
    "φ-принятая={item.get('phase_deg', '—')}° · старый одно-периодный кандидат=": "φ accepted={item.get('phase_deg', '—')}° · legacy single-period candidate=",
    "{item.get('legacy_single_period_phase_deg', '—')}° · остаток={item.get('residual_rms_counts', '—')} · ": "{item.get('legacy_single_period_phase_deg', '—')}° · residual={item.get('residual_rms_counts', '—')} · ",
    "R²={item.get('explained_fraction', '—')} · SNR={item.get('snr_db', '—')} дБ · ": "R²={item.get('explained_fraction', '—')} · SNR={item.get('snr_db', '—')} dB · ",
    "уникальных={item.get('unique_sample_count', '—')} · клиппинг={item.get('clipped_sample_count', '—')} · ": "unique samples={item.get('unique_sample_count', '—')} · clipped samples={item.get('clipped_sample_count', '—')} · ",
    "Δφ окна 64/64={item.get('window_phase_delta_deg', '—')}° · ": "Δφ between 64/64 windows={item.get('window_phase_delta_deg', '—')}° · ",
    "статус={item.get('status', '—')} ({item.get('reason', '')})": "status={item.get('status', '—')} ({item.get('reason', '')})",
    "      время частоты: {_timestamp(frequency_read_at[0] if len(frequency_read_at) > 0 else None)} → ": "      frequency timestamp: {_timestamp(frequency_read_at[0] if len(frequency_read_at) > 0 else None)} → ",
    "      запрос: отправка {_timestamp(meta.get('sent_at'))}, приём {_timestamp(meta.get('received_at'))}, ": "      request: sent {_timestamp(meta.get('sent_at'))}, received {_timestamp(meta.get('received_at'))}, ",
    "длительность {meta.get('duration_ms', '—')} мс, успех={meta.get('success', False)}, ошибка={meta.get('error') or 'нет'}": "duration {meta.get('duration_ms', '—')} ms, success={meta.get('success', False)}, error={meta.get('error') or 'none'}",
    "      первые 64 Uint8: ": "      first 64 Uint8 samples: ",
    "Запись MODE3 не подтверждена": "MODE3 write not confirmed",
    "Неполные измерения": "Incomplete measurements",
    "Недостоверные измерения": "Invalid measurements",
    "Операция прервана": "Operation interrupted",
    "Фильтр остановлен": "Filter stopped",
    "Схема ТТ изменилась": "CT configuration changed",
    "Неполный спектр GRID": "Incomplete GRID spectrum",
    "Недостаточно измерений": "Insufficient measurements",
    "MODE3 отключён.": "MODE3 disabled.",
    "MODE3 уже включён вручную. Сначала отключите его для проверки.": "MODE3 is already enabled manually. Disable it first to run the check.",
    "Неизвестная схема ТТ": "Unknown CT configuration",
    "Нестабильные исходные измерения {key.upper()} L{i%3+1}; повторите проверку": "Unstable baseline measurements for {key.upper()} L{i%3+1}; repeat the check",
    "Быстрое отключение: рост более {fast_limit:g}: ": "Fast disable: increase above {fast_limit:g}: ",
    "Устойчивое ухудшение сети или изменение нагрузки: ": "Sustained grid deterioration or load change: ",
    "К концу проверки стабильность не подтверждена: ": "Stability was not confirmed by the end of the check: ",
    "MODE3 изменён извне": "MODE3 was changed externally",
    "Проверка завершена: MODE3 оставлен включённым.": "Check complete: MODE3 remains enabled.",
    "Отключение подтверждено.": "Disable confirmed.",
    "Проверка не выполнена.": "Check not performed.",
    "{exc}. Состояние MODE3 неизвестно: {rollback}. Проверьте фильтр на дисплее.": "{exc}. MODE3 state is unknown: {rollback}. Check the filter display.",
    "Опрос остановлен": "Polling stopped",
    "Нет TCP-соединения": "No TCP connection",
    "Устройство закрыло TCP-соединение": "The device closed the TCP connection",
    "Некорректный заголовок Modbus TCP ": "Invalid Modbus TCP header ",
    "(TID={tid}, ожидается {transaction_id}; protocol={protocol}; unit={unit})": "(TID={tid}, expected {transaction_id}; protocol={protocol}; unit={unit})",
    "Некорректная длина ответа Modbus TCP": "Invalid Modbus TCP response length",
    "Пустой PDU ответа Modbus TCP": "Empty Modbus TCP response PDU",
    "Исключение Modbus от устройства (код {code})": "Modbus exception returned by device (code {code})",
    "Код функции ответа не совпадает с запросом": "Response function code does not match the request",
    "Количество элементов вне ограничений Modbus": "Item count is outside Modbus limits",
    "Адрес запроса выходит за диапазон Modbus": "Request address is outside the Modbus range",
    "Некорректный ответ FC02": "Invalid FC02 response",
    "Некорректный ответ FC04": "Invalid FC04 response",
    "Некорректный ответ FC03": "Invalid FC03 response",
    "FC16 допускает от 1 до 123 регистров": "FC16 supports 1 to 123 registers",
    "Адрес FC16 выходит за диапазон Modbus": "FC16 address is outside the Modbus range",
    "Значение регистра должно быть целым числом 0–65535": "Register value must be an integer from 0 to 65535",
    "Некорректный ответ FC16": "Invalid FC16 response",
    "Ответ FC16 подтвердил другой адрес или количество регистров": "FC16 response confirmed a different address or register count",
    "Не удалось завершить обновление AHF Control: ": "Could not complete the AHF Control update: ",
    "Журнал: ": "Log: ",
    "Обновление AHF Control": "AHF Control update"
})



# Standalone unit suffixes used by spin boxes and form fields.
TRANSLATIONS.update({
    " с": " s",
    " сек.": " s",
    " мин": " min",
    " мс": " ms",
    " МБ": " MB",
    " А": " A",
    " В": " V",
    " Гц": " Hz"
})

# Additional translations for graph annotations and report headings.
TRANSLATIONS.update({
    "ось X: индекс отсчёта (0–127)": "X-axis: sample index (0–127)",
    "Блок осциллограммы заполнен нулями, но RMS-регистр показывает сигнал.\nЭти отсчёты не отображаются как достоверная осциллограмма.": "Waveform block contains only zeros, but the RMS register indicates a signal.\nThese samples are not displayed as a valid waveform.",
    "Осциллограмма ещё не получена\nПодключитесь к фильтру и нажмите «Пуск» для чтения всех четырёх блоков.": "No waveform has been received yet.\nConnect to the filter and click “Start” to read all four blocks.",
    "Δ отсчётов:": "Δ samples:",
    "Δ кода:": "Δ code:",
    "Время, мс · Δt=0,3125 мс · 128 точек сохранены": "Time, ms · Δt=0.3125 ms · 128 samples retained",
    "Электрические градусы · f={self.frequency_hz:g} Hz · 128 точек сохранены": "Electrical degrees · f={self.frequency_hz:g} Hz · 128 samples retained",
    "Индекс отсчёта (0–127) · сохранён полный буфер": "Sample index (0–127) · full buffer retained",
    "Выберите до трёх сигналов и подключитесь к AHF для чтения осциллограмм.": "Select up to three signals and connect to the AHF to read waveforms.",
    "Текущий кадр": "Current frame",
    " · ошибка чтения": " · read error",
    "Фазор сети": "Grid phasor",
    "Общие смещения углов": "Global angle offsets",
    "Таблица: ": "Table: ",
    "Организация": "Organization",
    "Оборудование": "Equipment",
    "Модель": "Model",
    "Серийный номер": "Serial number",
    "Измерение": "Measurement",
    "нечётные": "odd",
    "чётные": "even",
    "Сравнение измерений": "Measurement comparison"
})

# Safe phrase fragments used by dynamically assembled status messages.
FRAGMENT_TRANSLATIONS = {
    "Неполное чтение": "Incomplete read",
    "Чтение остановлено": "Read stopped",
    "Чтение завершено": "Read complete",
    "Чтение успешно": "Read successful",
    "Ошибка чтения": "Read error",
    "Ошибка декодирования": "Decoding error",
    "Запись отменена": "Write cancelled",
    "Запись подтверждена": "Write confirmed",
    "Запись не подтверждена": "Write not confirmed",
    "Сброс отменён": "Reset cancelled",
    "Загрузка отменена": "Loading cancelled",
    "Проверка не выполнена": "Verification not performed",
    "Подтверждено": "Confirmed",
    "подтверждено": "confirmed",
    "не подтверждено": "not confirmed",
    "недостоверный": "invalid",
    "недостовер": "invalid",
    "предварительный": "preliminary",
    "предваритель": "preliminary",
    "экспериментальный": "experimental",
    "расчёт отложен": "calculation deferred",
    "нет данных": "no data",
    "Нет данных": "No data",
    "Нет подключения": "Not connected",
    "Нет связи": "No connection",
    "Связь потеряна": "Connection lost",
    "ожидание": "waiting",
    "Ожидание": "Waiting",
    "сохранено": "saved",
    "Сохранено": "Saved",
    "задано": "set to",
    "прочитано": "read back",
    "получено": "received",
    "изменено": "changed",
    "пропущено": "skipped",
    "всего": "total",
    "Записано": "Written",
    "сброшено": "cleared",
    "Отключено": "Disabled",
    "Включено": "Enabled",
    "Ошибка": "Error",
    "ошибка": "error",
    "ошибок": "errors",
    "Параметр": "Parameter",
    "Параметры": "Parameters",
    "Устройство": "Device",
    "Подключение": "Connection",
    "Фильтр": "Filter",
    "фильтр": "filter",
    "Состояние": "Status",
    "Схема ТТ": "CT configuration",
    "коэффициента ТТ": "CT ratio",
    "Ток фильтра": "Filter current",
    "Ток нагрузки": "Load current",
    "Ток сети": "Grid current",
    "Напряжение сети": "Grid voltage",
    "Начальный угол": "Starting angle",
    "Конечный угол": "Ending angle",
    "Стабилизация": "Stabilization",
    "Точки измерения": "Measurement points",
    "Сохранить": "Save",
    "Отмена": "Cancel",
    "Продолжить": "Continue",
}
FRAGMENT_TRANSLATIONS.update({
    "Организация": "Organization",
    "Оборудование": "Equipment",
    "Модель": "Model",
    "Серийный номер": "Serial number",
    "Измерение": "Measurement",
    "Фазор сети": "Grid phasor",
    "Общие смещения углов": "Global angle offsets",
    "Таблица: ": "Table: ",
    "Сравнение измерений": "Measurement comparison",
    "нечётные": "odd",
    "чётные": "even",
    "ошибка чтения": "read error",
    "ДО": "BEFORE",
    "ПОСЛЕ": "AFTER",
    " сек.": " s",
    " с": " s",
    " мин": " min",
    " мс": " ms",
    " МБ": " MB",
    " А": " A",
    " В": " V",
    " Гц": " Hz",
})

class InterfaceLanguage(QObject):
    def __init__(self, app):
        super().__init__(app)
        self.settings = QSettings('Sinexcel AHF Control', 'Sinexcel AHF Control')
        self.language = str(self.settings.value('ui/interface_language', 'ru'))
        self._template_translations = []
        for source, target in TRANSLATIONS.items():
            if '{' not in source or source.count('{') != target.count('{'):
                continue
            placeholders = re.findall(r'\{[^{}]*\}', source)
            pattern = re.escape(source)
            for placeholder in placeholders:
                pattern = pattern.replace(re.escape(placeholder), '(.+?)', 1)
            prefix = source.split('{', 1)[0]
            self._template_translations.append(
                (prefix, target, re.compile('^' + pattern + '$', re.DOTALL))
            )
        app.installEventFilter(self)

    def translate(self, value):
        if self.language != 'en' or not isinstance(value, str):
            return value
        exact = TRANSLATIONS.get(value)
        if exact is not None:
            return exact
        # Multiline confirmations and diagnostic summaries are assembled from
        # separate source strings. Translate each line independently so every
        # line-level entry and formatted template is applied consistently.
        if "\n" in value:
            return "\n".join(self.translate(line) for line in value.split("\n"))

        # Translate formatted messages after their runtime values have been inserted.
        for prefix, target, pattern in self._template_translations:
            if prefix and prefix not in value:
                continue
            match = pattern.fullmatch(value)
            if match:
                values = iter(match.groups())
                return re.sub(r'\{[^{}]*\}', lambda _m: next(values, ''), target)

        # Phrase fragments cover messages assembled from several Python strings.
        unit_fragments = {" сек.", " с", " мин", " мс", " МБ", " А", " В", " Гц"}
        for key in sorted(FRAGMENT_TRANSLATIONS, key=len, reverse=True):
            if key not in value:
                continue
            if key in unit_fragments:
                # A unit is translated only when it follows a numeric value,
                # so the Russian preposition "с" is not changed to "s".
                pattern = r'(?<=\d)' + re.escape(key) + r'(?=$|[^A-Za-zА-Яа-яЁё])'
                value = re.sub(pattern, FRAGMENT_TRANSLATIONS[key], value)
            else:
                value = value.replace(key, FRAGMENT_TRANSLATIONS[key])

        # Legacy live-status fragments retained for compatibility.
        for key in (
            'Ток фильтра', 'Фильтр: ', 'РАБОТАЕТ', 'ОСТАНОВЛЕН', 'Обновлено: ',
            'Очередь: ', 'начало измерений; в очереди', ' | задание ', ' | ошибка ',
            ' | точки ', ', ток ', ', средний ', 'исходное', 'номинал',
            'Данные вкладки «Настройка фильтра»', 'обновлены', 'точек',
            'обнуление НЕ подтверждено', 'Comp. Rate = 0% подтверждено'
        ):
            replacement = TRANSLATIONS.get(
                key,
                {' | задание ': ' | target ', ' | ошибка ': ' | error ',
                 ' | точки ': ' | points '}.get(key, key)
            )
            value = value.replace(key, replacement)
        return value

    def refresh_visible(self):
        # Kept as a manual refresh hook for callers; no timer polls the UI.
        for widget in QApplication.allWidgets():
            if widget.isVisible():
                self.apply(widget)

    def _apply_text_property(self, widget, getter, setter, suffix):
        current = getter()
        if current is None:
            return
        original_key = f'_interface_{suffix}_source'
        display_key = f'_interface_{suffix}_display'
        original = widget.property(original_key)
        previous = widget.property(display_key)
        if original is None or current != previous:
            original = current
        target = self.translate(original) if self.language == 'en' else original
        if widget.property(original_key) != original:
            widget.setProperty(original_key, original)
        if widget.property(display_key) != target:
            widget.setProperty(display_key, target)
        if current != target:
            setter(target)

    def _translate_item_text(self, item, getter, setter, data_getter, data_setter):
        current = getter()
        original = data_getter(400)
        previous = data_getter(401)
        if original is None or current != previous:
            original = current
        target = self.translate(original) if self.language == 'en' else original
        if data_getter(400) != original:
            data_setter(400, original)
        if data_getter(401) != target:
            data_setter(401, target)
        if current != target:
            setter(target)

    def apply(self, widget):
        # QApplication's global event filter may also receive QWindow events.
        # Only QWidget instances expose the text/tooltip API used below.
        if not isinstance(widget, QWidget):
            return
        # Translate tooltips and help text for every QWidget.
        self._apply_text_property(widget, widget.toolTip, widget.setToolTip, 'tooltip')
        self._apply_text_property(widget, widget.statusTip, widget.setStatusTip, 'statustip')
        self._apply_text_property(widget, widget.whatsThis, widget.setWhatsThis, 'whatsthis')

        if isinstance(widget, QAbstractSpinBox):
            self._apply_text_property(widget, widget.suffix, widget.setSuffix, 'suffix')
            self._apply_text_property(widget, widget.prefix, widget.setPrefix, 'prefix')

        if isinstance(widget, QTableWidget):
            old = widget.blockSignals(True)
            try:
                for col in range(widget.columnCount()):
                    header = widget.horizontalHeaderItem(col)
                    if header is not None:
                        original = header.data(400)
                        previous = header.data(401)
                        current = header.text()
                        if original is None or current != previous:
                            original = current
                        target = self.translate(original) if self.language == 'en' else original
                        if header.data(400) != original:
                            header.setData(400, original)
                        if header.data(401) != target:
                            header.setData(401, target)
                        if current != target:
                            header.setText(target)
                for row in range(widget.rowCount()):
                    for col in range(widget.columnCount()):
                        item = widget.item(row, col)
                        if item is None:
                            continue
                        original = item.data(400)
                        previous = item.data(401)
                        current = item.text()
                        if original is None or current != previous:
                            original = current
                        target = self.translate(original) if self.language == 'en' else original
                        if item.data(400) != original:
                            item.setData(400, original)
                        if item.data(401) != target:
                            item.setData(401, target)
                        if current != target:
                            item.setText(target)
            finally:
                widget.blockSignals(old)
            return

        if isinstance(widget, QTreeWidget):
            old = widget.blockSignals(True)
            try:
                header = widget.headerItem()
                if header is not None:
                    for col in range(widget.columnCount()):
                        original = header.data(col, 400)
                        previous = header.data(col, 401)
                        current = header.text(col)
                        if original is None or current != previous:
                            original = current
                        target = self.translate(original) if self.language == 'en' else original
                        if header.data(col, 400) != original:
                            header.setData(col, 400, original)
                        if header.data(col, 401) != target:
                            header.setData(col, 401, target)
                        if current != target:
                            header.setText(col, target)
                stack = [widget.topLevelItem(i) for i in range(widget.topLevelItemCount())]
                while stack:
                    item = stack.pop()
                    for col in range(widget.columnCount()):
                        original = item.data(col, 400)
                        previous = item.data(col, 401)
                        current = item.text(col)
                        if original is None or current != previous:
                            original = current
                        target = self.translate(original) if self.language == 'en' else original
                        if item.data(col, 400) != original:
                            item.setData(col, 400, original)
                        if item.data(col, 401) != target:
                            item.setData(col, 401, target)
                        if current != target:
                            item.setText(col, target)
                    stack.extend(item.child(i) for i in range(item.childCount()))
            finally:
                widget.blockSignals(old)
            return

        if isinstance(widget, QComboBox):
            old = widget.blockSignals(True)
            try:
                for index in range(widget.count()):
                    current = widget.itemText(index)
                    original = widget.itemData(index, 400)
                    previous = widget.itemData(index, 401)
                    if original is None or current != previous:
                        original = current
                    target = self.translate(original) if self.language == 'en' else original
                    if widget.itemData(index, 400) != original:
                        widget.setItemData(index, original, 400)
                    if widget.itemData(index, 401) != target:
                        widget.setItemData(index, target, 401)
                    if current != target:
                        widget.setItemText(index, target)
            finally:
                widget.blockSignals(old)
            return

        if isinstance(widget, QTabWidget):
            bar = widget.tabBar()
            for index in range(widget.count()):
                current = widget.tabText(index)
                stored = bar.tabData(index)
                if not isinstance(stored, dict):
                    stored = {'source': current, 'display': None}
                elif current != stored.get('display'):
                    stored['source'] = current
                target = self.translate(stored['source']) if self.language == 'en' else stored['source']
                stored['display'] = target
                if bar.tabData(index) != stored:
                    bar.setTabData(index, stored)
                if current != target:
                    widget.setTabText(index, target)
            return

        if isinstance(widget, QListWidget):
            old = widget.blockSignals(True)
            try:
                for index in range(widget.count()):
                    item = widget.item(index)
                    current = item.text()
                    original = item.data(400)
                    previous = item.data(401)
                    if original is None or current != previous:
                        original = current
                    target = self.translate(original) if self.language == 'en' else original
                    if item.data(400) != original:
                        item.setData(400, original)
                    if item.data(401) != target:
                        item.setData(401, target)
                    if current != target:
                        item.setText(target)
            finally:
                widget.blockSignals(old)
            return

        if isinstance(widget, QLineEdit):
            self._apply_text_property(
                widget, widget.placeholderText, widget.setPlaceholderText, 'placeholder'
            )
        elif isinstance(widget, QPlainTextEdit):
            self._apply_text_property(
                widget, widget.placeholderText, widget.setPlaceholderText, 'placeholder'
            )

        if isinstance(widget, (QLabel, QPushButton, QCheckBox)):
            getter, setter = widget.text, widget.setText
        elif isinstance(widget, QGroupBox):
            getter, setter = widget.title, widget.setTitle
        elif isinstance(widget, QDialog):
            getter, setter = widget.windowTitle, widget.setWindowTitle
        else:
            return
        self._apply_text_property(widget, getter, setter, 'text')

    def eventFilter(self, obj, event):
        # A global QApplication event filter sees both QWidget and QWindow
        # objects. Ignore QGuiWindow/QWindow, which have no QWidget tooltip API.
        if not isinstance(obj, QWidget):
            return False
        event_type = event.type()
        if event_type == QEvent.Type.Show:
            self.apply(obj)
        elif event_type == QEvent.Type.Paint and isinstance(
            obj, (QLabel, QPushButton, QCheckBox, QGroupBox, QDialog)
        ):
            # Translate live text widgets before paint. Item views, combo-box
            # models and custom-drawn canvases are deliberately excluded here:
            # touching their models from Paint causes redundant model/view
            # invalidation while charts and other widgets are being refreshed.
            self.apply(obj)
        return False

    def change(self, language):
        self.language = language
        self.settings.setValue('ui/interface_language', language)
        self.settings.sync()
        for widget in QApplication.allWidgets():
            self.apply(widget)


# Final UI coverage: rich-text legend, live status, update prompts and phasor diagnostics.
TRANSLATIONS.update({
    "<span style='color:#42a5f5'>● THDi сети</span>　 <span style='color:#f0a93a'>● THDi нагрузки</span>　·　Среднее по L1/L2/L3": "<span style='color:#42a5f5'>● Grid THDi</span>　 <span style='color:#f0a93a'>● Load THDi</span>　·　Average across L1/L2/L3",
    "Фильтр: нет актуальных данных": "Filter: no current data",
    "Ток фильтра: L1: — А   L2: — А   L3: — А": "Filter current: L1: — A   L2: — A   L3: — A",
    "Дождитесь завершения текущей записи.": "Wait for the current write operation to finish.",
    "Доступна новая версия {result['latest']} (установлена {APP_VERSION}).\n\n": "A new version {result['latest']} is available (installed version: {APP_VERSION}).\n\n",
    "Пакет: {result.get('name', 'ZIP update')}\n": "Package: {result.get('name', 'ZIP update')}\n",
    "Размер: {size_mb:.2f} МБ\nSHA-256 проверен.\n\n": "Size: {size_mb:.2f} MB\nSHA-256 verified.\n\n",
    "Скачать и применить обновление сейчас?": "Download and install this update now?",
    "Обновление загружено и проверено; установка отложена": "Update downloaded and verified; installation postponed",
    "Запуск мастера установки…": "Launching the installation wizard…",
    "Пакет обновления скачан и проверен": "Update package downloaded and verified",
    "Обновление загружено": "Update downloaded",
    "Пакет скачан и проверен:\n{result['path']}\n": "Package downloaded and verified:\n{result['path']}\n",
    "Для применения запустите установленную EXE-версию.": "Run the installed EXE version to apply the update.",
    "Проверка и подготовка изменённых файлов…": "Verifying and preparing changed files…",
    "Ошибка установки обновления": "Update installation error",
    "Установка обновления": "Installing update",
    "Изменённые файлы проверены и подготовлены. Сейчас программа закроется, ": "Changed files have been verified and prepared. The application will now close, ",
    "заменит только обновлённые файлы и автоматически запустится снова.": "replace only the updated files, then restart automatically.",
    "Доступ к интервалам обновления": "Refresh interval access",
    "Введите пароль:": "Enter password:",
    "Периоды чтения в секундах. Первичное чтение и проверка записи не задерживаются.": "Read intervals are specified in seconds. Initial reads and write verification are not delayed.",
    "Осциллограммы: отдельная настройка на вкладке Измерения. Общий период задаётся без пароля на вкладке Подключение.": "Waveforms are configured separately on the Measurements tab. The general polling interval can be set without a password on the Connection tab.",
    "Ошибка сохранения": "Save error",
    "Не удалось сохранить интервалы в постоянном хранилище. Проверьте права доступа.": "Could not save the intervals to persistent storage. Check access permissions.",
    "Настройки сохранены и будут использованы при следующем запуске программы.": "Settings saved. They will be applied the next time the application starts.",
    "Остановка опроса…": "Stopping polling…",
    "Нужен IP-адрес": "IP address required",
    "Введите IP-адрес AHF.": "Enter the AHF IP address.",
    "Начат опрос {host}:{self.port.value()}, Unit ID {self.unit.value()}": "Polling started for {host}:{self.port.value()}, Unit ID {self.unit.value()}",
    "нет связи с AHF": "no connection to AHF",
    "U угол: абс. / относительно U L1": "U angle: absolute / relative to U L1",
    "I угол: абс. / относительно I L1": "I angle: absolute / relative to I L1",
    "расчёт отложен": "calculation deferred",
    "текущий этап охватывает только напряжения": "the current stage covers voltage only",
    "предварительный": "preliminary",
    "экспериментальный": "experimental",
    "Недостоверен / нет данных": "Invalid / no data",
    "недостоверный": "invalid",
    "расчёт отложен до отдельного этапа": "calculation deferred until a separate stage",
    "Источник угла U: {u_status}; I: {i_status}": "Angle source U: {u_status}; I: {i_status}",
    "Опора U L1": "U L1 reference",
    "Недоступен · расчёт токов отложен": "Unavailable · current calculation deferred",
    "Не рассчитывается на этом этапе": "Not calculated at this stage",
    "недостовер": "invalid",
    "предваритель": "preliminary",
    "не подтвержд": "not confirmed",
    "U угол относительно U L1": "U angle relative to U L1",
    "U абсолютный угол относительно U L1": "Absolute U angle relative to U L1",
    "I угол относительно I L1": "I angle relative to I L1",
    "I абсолютный угол относительно U L1": "Absolute I angle relative to U L1",
    "Оценка углов experimental, а не сертифицированное измерение производителя.": "Angle estimation is experimental and is not a manufacturer-certified measurement.",
    "{('Относительный режим' if relative_mode else 'Абсолютный режим')} · U {voltage_fit['status']} · ": "{('Relative mode' if relative_mode else 'Absolute mode')} · U {voltage_fit['status']} · ",
    "результат экспериментальный; RMS взяты из регистров устройства": "result is experimental; RMS values are read from device registers",
    "{('Относительный режим' if relative_mode else 'Абсолютный режим')} · ": "{('Relative mode' if relative_mode else 'Absolute mode')} · ",
    "{('данные CSV · ' if bundle.get('offline_csv_path') else '')}углы U недостоверны: ": "{('CSV data · ' if bundle.get('offline_csv_path') else '')}U angles are invalid: ",
    "нет корректной частоты": "no valid frequency",
    "Источник угла: экспериментальная аппроксимация waveform · ": "Angle source: experimental waveform fit · ",
    "{('данные CSV · ' if bundle.get('offline_csv_path') else '')}": "{('CSV data · ' if bundle.get('offline_csv_path') else '')}",
    "{len(fit_l1.get('samples', []))} отсчётов, fs={voltage_fit['sample_rate_hz']:.0f} Гц; ": "{len(fit_l1.get('samples', []))} samples, fs={voltage_fit['sample_rate_hz']:.0f} Hz; ",
    "f={frequency_text} Гц; ": "f={frequency_text} Hz; ",
    "Δt частота/захват={fit_l1.get('frequency_waveform_delta_ms') if fit_l1.get('frequency_waveform_delta_ms') is not None else '—'} мс; ": "Δt frequency/capture={fit_l1.get('frequency_waveform_delta_ms') if fit_l1.get('frequency_waveform_delta_ms') is not None else '—'} ms; ",
    "остаток L1={fit_l1.get('residual_rms_counts', 0):.2f} отсчёта; ": "L1 residual={fit_l1.get('residual_rms_counts', 0):.2f} samples; ",
    "R²={fit_l1.get('explained_fraction', 0):.3f}; Δφ между окнами 64/64=": "R²={fit_l1.get('explained_fraction', 0):.3f}; Δφ between 64/64 windows=",
    "(допуск {self.phasor_window_tolerance.value():.1f}°); ": "(tolerance {self.phasor_window_tolerance.value():.1f}°); ",
    "стабильность циклов: {'пройдена' if stable else 'ещё не подтверждена'} ": "cycle stability: {'passed' if stable else 'not yet confirmed'} ",
    "Tпериода={period_text} мс; ": "Period T={period_text} ms; ",
    "буфер={buffer_duration_text} мс / {cycles_text} периода. ": "buffer={buffer_duration_text} ms / {cycles_text} cycles. ",
    "128 отсчётов не трактуются как один период; ": "128 samples are not assumed to represent one period; ",
    "Проверка выполнена по полной выборке 128 точек; результат экспериментальный.": "Verification used the full 128-point sample; the result is experimental.",
    "Экспорт фазора": "Export phasor",
    "Нет данных фазора для сохранения.": "No phasor data is available to save.",
    "Сохранить захват фазора": "Save phasor capture",
    "Исходные регистры, Uint8, RMS и диагностика аппроксимации сохранены:\n{path}": "Raw registers, Uint8 samples, RMS values, and fit diagnostics saved:\n{path}",
    "; блоков с ответом-ошибкой {len(errors)}.": "; blocks with error responses: {len(errors)}.",
    "Нет актуальных данных для сохранения.": "No current data is available to save.",
    "Выберите до трёх сигналов и подключитесь к AHF для чтения осциллограмм.": "Select up to three signals and connect to the AHF to read waveforms."
})


# Remaining English coverage for parameter screens, service diagnostics and Modbus errors.
TRANSLATIONS.update({
    "Напряжение сети · Grid THDU": "Grid voltage · Grid THDU",
    "Ток нагрузки · Load THDI": "Load current · Load THDI",
    "Ток сети · Grid THDI": "Grid current · Grid THDI",
    "Все точки": "All samples",
    "Чётные": "Even",
    "Нечётные": "Odd",
    "Смещение": "Offset",
    "Текущие измерения": "Current measurements",
    "Зафиксировать ДО": "Capture BEFORE",
    "Сравнительный отчёт (ДО и ПОСЛЕ)": "Comparison report (BEFORE and AFTER)",
    "Сохранить PDF": "Save PDF",
    "Открыть отчёт": "Open report",
    "Открыть папку": "Open folder",
    "Экспорт диаграммы": "Export chart",
    "Показатель": "Metric",
    "Сигнал": "Signal",
    "Авария": "Fault",
    "Изменение": "Change",
    "IP-адрес фильтра": "Filter IP address",
    "TCP-порт": "TCP port",
    "Тайм-аут": "Timeout",
    "Период опроса": "Polling interval",
    "Количество повторов": "Retry count",
    "Порядок слов FLOAT32": "FLOAT32 word order",
    "Сброс настроек программы": "Reset application settings",
    "Запись данных для автонастройки / Record tuning data": "Record data for automatic tuning",
    "Доступ запрещён": "Access denied",
    "Неверный пароль.": "Incorrect password.",
    "Состояние: аналоговые измерения": "Status: analog measurements",
    "Состояние: статус и CT Location": "Status: status and CT Location",
    "Осциллограммы состояния (один график за интервал)": "Status waveforms (one chart per interval)",
    "Спектр Grid L1–L3": "Grid spectrum L1–L3",
    "Спектр Load L1–L3": "Load spectrum L1–L3",
    "Статус / CT Location / Compensation Mode": "Status / CT Location / Compensation Mode",
    "Общие смещения углов (только открытое окно)": "Global angle offsets (open dialog only)",
    "Гармоники: углы и CompRate (открытое окно)": "Harmonics: angles and CompRate (open dialog)",
    "Вкладка Параметры (после кнопки чтения)": "Parameters tab (after clicking Read)",
    "Общий период опроса": "General polling interval",
    "Интервалы обновления": "Refresh intervals",
    "Сохранить настройки": "Save settings",
    "Сначала прочитайте параметры с прибора": "Read the parameters from the device first",
    "Нет актуальных данных": "No current data",
    "; блоков с ответом-ошибкой {len(errors)}.": "; blocks with error responses: {len(errors)}.",
    "Запись MODE3 не подтверждена": "MODE3 write not confirmed",
    "Неполные измерения": "Incomplete measurements",
    "Недостоверные измерения": "Invalid measurements",
    "Операция прервана": "Operation interrupted",
    "Фильтр остановлен": "Filter stopped",
    "Схема ТТ изменилась": "CT configuration changed",
    "Неполный спектр GRID": "Incomplete GRID spectrum",
    "Недостаточно измерений": "Insufficient measurements",
    "MODE3 отключён.": "MODE3 disabled.",
    "MODE3 уже включён вручную. Сначала отключите его для проверки.": "MODE3 is already enabled manually. Disable it first to run the check.",
    "Неизвестная схема ТТ": "Unknown CT configuration",
    "Нестабильные исходные измерения {key.upper()} L{i%3+1}; повторите проверку": "Unstable baseline measurements {key.upper()} L{i%3+1}; repeat the check",
    "Быстрое отключение: рост более {fast_limit:g}: ": "Fast disable: increase above {fast_limit:g}: ",
    "Устойчивое ухудшение сети или изменение нагрузки: ": "Sustained grid deterioration or load change: ",
    "К концу проверки стабильность не подтверждена: ": "Stability was not confirmed by the end of the check: ",
    "MODE3 изменён извне": "MODE3 was changed externally",
    "Проверка завершена: MODE3 оставлен включённым.": "Check complete: MODE3 remains enabled.",
    "Отключение подтверждено.": "Disable confirmed.",
    "Проверка не выполнена.": "Check not performed.",
    "{exc}. Состояние MODE3 неизвестно: {rollback}. Проверьте фильтр на дисплее.": "{exc}. MODE3 state is unknown: {rollback}. Check the filter display.",
    "Опрос остановлен": "Polling stopped",
    "Нет TCP-соединения": "No TCP connection",
    "Устройство закрыло TCP-соединение": "The device closed the TCP connection",
    "Некорректный заголовок Modbus TCP ": "Invalid Modbus TCP header ",
    "(TID={tid}, ожидается {transaction_id}; protocol={protocol}; unit={unit})": "(TID={tid}, expected {transaction_id}; protocol={protocol}; unit={unit})",
    "Некорректная длина ответа Modbus TCP": "Invalid Modbus TCP response length",
    "Пустой PDU ответа Modbus TCP": "Empty Modbus TCP response PDU",
    "Исключение Modbus от устройства (код {code})": "Modbus exception returned by device (code {code})",
    "Код функции ответа не совпадает с запросом": "Response function code does not match the request",
    "Количество элементов вне ограничений Modbus": "Item count is outside Modbus limits",
    "Адрес запроса выходит за диапазон Modbus": "Request address is outside the Modbus range",
    "Некорректный ответ FC02": "Invalid FC02 response",
    "Некорректный ответ FC04": "Invalid FC04 response",
    "Некорректный ответ FC03": "Invalid FC03 response",
    "FC16 допускает от 1 до 123 регистров": "FC16 supports 1 to 123 registers",
    "Адрес FC16 выходит за диапазон Modbus": "FC16 address is outside the Modbus range",
    "Значение регистра должно быть целым числом 0–65535": "Register value must be an integer from 0 to 65535",
    "Некорректный ответ FC16": "Invalid FC16 response",
    "Ответ FC16 подтвердил другой адрес или количество регистров": "FC16 response confirmed a different address or register count",
    "статус={item.get('status', '—')} ({item.get('reason', '')})": "status={item.get('status', '—')} ({item.get('reason', '')})",
    "      время частоты: {_timestamp(frequency_read_at[0] if len(frequency_read_at) > 0 else None)} → ": "      frequency timestamp: {_timestamp(frequency_read_at[0] if len(frequency_read_at) > 0 else None)} → ",
    "      запрос: отправка {_timestamp(meta.get('sent_at'))}, приём: {received}": "      request: sent {_timestamp(meta.get('sent_at'))}, received: {received}",
    "      запрос: отправка {_timestamp(meta.get('sent_at'))}, приём {_timestamp(meta.get('received_at'))}, ": "      request: sent {_timestamp(meta.get('sent_at'))}, received {_timestamp(meta.get('received_at'))}, ",
    "длительность {meta.get('duration_ms', '—')} мс, успех={meta.get('success', False)}, ошибка={meta.get('error') or 'нет'}": "duration {meta.get('duration_ms', '—')} ms, success={meta.get('success', False)}, error={meta.get('error') or 'none'}",
    "      первые 64 Uint8: ": "      first 64 Uint8 samples: ",
    "      следующие 64 Uint8: ": "      next 64 Uint8 samples: ",
    "Статус источников углов:": "Angle source status:",
    "  Углы waveform — экспериментальная синусоидальная аппроксимация, не заводское измерение.": "  Waveform angles are based on an experimental sine fit, not a factory measurement.",
    "  I относительно U скрыт до подтверждения общего синхронного захвата.": "  I relative to U remains hidden until a common synchronized capture is confirmed.",
    "  Не использовать 0x250E/0x2510/0x2512: в карте это phase angle offset (настройки), а не измеренные углы.": "  Do not use 0x250E/0x2510/0x2512: the map defines these as phase angle offsets (settings), not measured angles.",
    "Закрытие отменено: восстановление исходных углов не подтверждено.\n": "Close cancelled: restoring the original angles was not confirmed.\n",
    "Connection lost / Связь прервана": "Connection lost",
    "Доступ к интервалам обновления": "Refresh interval access",
    "Запросы RMS (из штатного цикла; повторных запросов при открытии окна нет):": "RMS requests (from the normal polling cycle; no additional reads are performed when the window opens):",
    "ОТВЕТ ПОЛУЧЕН": "RESPONSE RECEIVED",
    "ОШИБКА / НЕТ ОТВЕТА": "ERROR / NO RESPONSE",
    "Декодирование RMS:": "RMS decoding:",
    "не определён": "not determined",
    "запрос не найден в диагностике": "request not found in diagnostics"
})


# Text painted directly by the trend chart.
TRANSLATIONS.update({
    "Ожидание данных Modbus TCP": "Waiting for Modbus TCP data",
    "Сбор данных для тренда…": "Collecting trend data…",
    "Старые данные": "Previous data",
    "Сейчас": "Now"
})


# Final dynamic status and confirmation dialogs translated for English mode.
TRANSLATIONS.update({
    "Статус: УСПЕШНО\n": "Status: SUCCESS\n",
    "FC16: 49 последовательных запросов, по 2 регистра каждый\n": "FC16: 49 sequential requests, 2 registers each\n",
    "Диапазон: 0x2A00–0x2A61; контрольное чтение FC03: 98 регистров\n": "Range: 0x2A00–0x2A61; FC03 verification read: 98 registers\n",
    "Записано гармоник: 49\n": "Harmonics written: 49\n",
    "Подтверждено обратным чтением: 49\n": "Confirmed by readback: 49\n",
    "Расхождений: 0\nВремя: {elapsed:.2f} с": "Mismatches: 0\nTime: {elapsed:.2f} s",
    "\n… ещё {len(discrepancies) - 20}": "\n… {len(discrepancies) - 20} more",
    "Статус: НЕ ПОДТВЕРЖДЕНО\n": "Status: NOT CONFIRMED\n",
    "(по 2 регистра на запрос)\n": "(2 registers per request)\n",
    "Контрольное чтение FC03: 98 регистров\n": "FC03 verification read: 98 registers\n",
    "Подтверждено: {confirmed}/49\nРасхождений: {len(discrepancies)}\n": "Confirmed: {confirmed}/49\nMismatches: {len(discrepancies)}\n",
    "Время: {elapsed:.2f} с\n\n{details}\n\n": "Time: {elapsed:.2f} s\n\n{details}\n\n",
    "Закрытие отменено: восстановление исходных углов не подтверждено.\n": "Close cancelled: restoring the original angles was not confirmed.\n",
    "Будут записаны {len(requests)} параметров. Каждая операция проверяется обратным чтением.\\\\n\\\\n": "{len(requests)} parameters will be written. Each operation will be verified by readback.\\\\n\\\\n",
    "\\\\n\\\\nПродолжить?": "\\\\n\\\\nContinue?",
    "Не удалось прочитать все настройки. Файл не сохранён.\n": "Could not read all settings. File was not saved.\n",
    "Сохранено параметров: {len(parameters)}\n{path}": "Parameters saved: {len(parameters)}\n{path}",
    "Восстановить все локальные настройки программы по умолчанию?\n": "Restore all local application settings to their defaults?\n",
    "Настройки активного фильтра и экспортированные файлы не изменятся.\n": "Active filter settings and exported files will not be changed.\n",
    "Обновлений нет.\nТекущая версия: {result.get('current', APP_VERSION)}": "No updates available.\nCurrent version: {result.get('current', APP_VERSION)}",
    "\nПоследняя версия GitHub: {result.get('latest', '—')}": "\nLatest GitHub version: {result.get('latest', '—')}",
    "Для перехода на новую установочную систему доступна версия {result['latest']}.\n\n": "Version {result['latest']} is available to migrate to the new installation system.\n\n",
    "Установщик: {result.get('name', 'AHF-Silumin-Setup.exe')}\n": "Installer: {result.get('name', 'AHF-Silumin-Setup.exe')}\n",
    "Размер: {size_mb:.1f} МБ\nSHA-256 проверен.\n\n": "Size: {size_mb:.1f} MB\nSHA-256 verified.\n\n",
    "Следующие обновления будут скачивать только изменённые файлы.\n\n": "Future updates will download only changed files.\n\n",
    "Доступна новая версия {result['latest']} (установлена {APP_VERSION}).\n\n": "A new version {result['latest']} is available (installed: {APP_VERSION}).\n\n",
    "Пакет: {result.get('name', 'ZIP update')}\n": "Package: {result.get('name', 'ZIP update')}\n",
    "Размер: {size_mb:.2f} МБ\nSHA-256 проверен.\n\n": "Size: {size_mb:.2f} MB\nSHA-256 verified.\n\n",
    "Пакет скачан и проверен:\n{result['path']}\n": "Package downloaded and verified:\n{result['path']}\n",
    "Исходные регистры, Uint8, RMS и диагностика аппроксимации сохранены:\n{path}": "Raw registers, Uint8 samples, RMS values, and fit diagnostics saved:\n{path}",
    "Вкладка «{sample.get('source_page', 'не указана')}»: опрос {sample.get('poll_duration_seconds', 0)*1000:.0f} мс; аналоговые: {sample.get('analog_fresh', True)}; статус/CT: {sample.get('status_fresh', True)}": "Tab “{sample.get('source_page', 'not specified')}”: poll {sample.get('poll_duration_seconds', 0)*1000:.0f} ms; analog: {sample.get('analog_fresh', True)}; status/CT: {sample.get('status_fresh', True)}",
    "Выбор обновлён. Читаются только выбранные каналы в следующем цикле Modbus; захват последовательный.": "Selection updated. Only the selected channels will be read in the next Modbus cycle; captures are sequential.",
    "Каналы выбраны. Подключитесь к AHF, чтобы начать чтение осциллограмм.": "Channels selected. Connect to the AHF to start reading waveforms.",
    "Период чтения выбранных каналов: {seconds:g} с (2 с × число Slave devices).": "Selected-channel read interval: {seconds:g} s (2 s × number of slave devices).",
    "Пуск принят · сначала выберите каналы осциллограмм.": "Start command received · select waveform channels first.",
    "Пуск: выбранные каналы будут читаться в следующем цикле.": "Start: selected channels will be read in the next cycle.",
    "Сначала подключитесь к фильтру на вкладке «Подключение».": "Connect to the filter on the Connection tab first.",
    "Чтение карты…": "Reading register map…",
    "Запрос принят. На активной вкладке чтение карты выполняется без фонового опроса остальных разделов.": "Request accepted. The register map is read for the active tab without background polling of other sections.",
    " Запись отменена; автоматический повтор не выполнялся.": " Write cancelled; no automatic retry was performed.",
    "Адресное чтение FC03 неполное: {len(values)}/{quantity} регистров. Запись отменена.": "Addressed FC03 read incomplete: {len(values)}/{quantity} registers. Write cancelled.",
    "Адресное чтение вернуло недостоверный Comp.Rate H{harmonic}; запись отменена.": "Addressed read returned an invalid Comp.Rate for H{harmonic}; write cancelled.",
    "Адресное FC03 0x{address:04X}, {quantity} регистров: {request.get('duration_seconds', 0):.3f} с": "Addressed FC03 0x{address:04X}, {quantity} registers: {request.get('duration_seconds', 0):.3f} s",
    "Чтение карты остановлено при смене вкладки.": "Register map read stopped because the tab changed.",
    "1 · ВКЛ": "1 · ON",
    "0 · ВЫКЛ": "0 · OFF",
    "{len(words)} рег. · {shown}{' …' if len(words) > 8 else ''}": "{len(words)} regs · {shown}{' …' if len(words) > 8 else ''}",
    "Сырые слова Modbus: ": "Raw Modbus words: ",
    " · отображено полей: {updated}": " · fields displayed: {updated}",
    "Сохранены Modbus-регистры, Uint8-точки и расчётная диагностика:\n{path}": "Modbus registers, Uint8 samples, and calculated diagnostics saved:\n{path}",
    "; блоков с ответом-ошибкой {len(errors)}. ": "; blocks with error responses: {len(errors)}. ",
    "\n{request.get('source', 'Источник')}: {state}": "\n{request.get('source', 'Source')}: {state}"
})


# English labels and validation messages used by tuning and phasor calculation services.
TRANSLATIONS.update({
    "Некорректные настройки поиска": "Invalid search settings",
    "Остановлено": "Stopped",
    "Задание не подтверждено повторно": "Target was not confirmed by a second read",
    "Исходное значение вне диапазона поиска": "Initial value is outside the search range",
    "Некорректное F": "Invalid F value",
    "Фильтр остановлен или активен сигнал аварии": "Filter is stopped or a fault signal is active",
    "Требуется CT Load": "CT Location must be Load",
    "Достигнут предел загрузки": "Filter capacity limit reached",
    "H{h}: запись не подтверждена": "H{h}: write not confirmed",
    "Требуется MODE1": "MODE1 is required",
    "H{h}: проверка исходных данных": "H{h}: baseline data check",
    "Изменение нагрузки": "Load change",
    "Превышение защитного порога GRID": "GRID protection threshold exceeded",
    "Режим изменён": "Mode changed",
    "H{h}: запись {x}%": "H{h}: writing {x}%",
    "Задание достигнуто": "Target reached",
    "Лучшее найденное значение": "Best value found",
    "Фильтр остановлен": "Filter stopped",
    "{exc}; откат не подтверждён: {err}": "{exc}; rollback not confirmed: {err}",
    "{exc}; исходное значение восстановлено": "{exc}; original value restored",
    "H{h};{x:.2f};{candidate:.0f};Nominal only / Номинал, не измеренный оптимум": "H{h};{x:.2f};{candidate:.0f};Nominal only / not a measured optimum",
    "Изменение нагрузки или превышение защитного порога": "Load change or protection threshold exceeded",
    "H{h}: {x}% → {best}%; F {base:.3f} → {f(final,h):.3f}; расчёт {predicted}": "H{h}: {x}% → {best}%; F {base:.3f} → {f(final,h):.3f}; predicted {predicted}",
    "Итоговая проверка не пройдена": "Final verification failed",
    "Нет подходящих гармоник": "No suitable harmonics",
    "; Откат не подтверждён: ": "; rollback not confirmed: ",
    "; откат подтверждён": "; rollback confirmed",
    "Нужны три различных значения Comp. Rate": "Three distinct Comp. Rate values are required",
    "Недопустимые значения": "Invalid values",
    "Ожидается 80 байт спектра": "Expected 80 bytes of spectrum data",
    "H1={spectrum[0]}%: ожидается 99–101%": "H1={spectrum[0]}%: expected 99–101%",
    "Ненулевые дополнительные байты спектра 61–80": "Non-zero extra spectrum bytes at positions 61–80",
    "Насыщение спектра H{spectrum[:60].index(255)+1}: 255": "Spectrum saturation at H{spectrum[:60].index(255)+1}: 255",
    "Недопустимые измерения": "Invalid measurements",
    "Расхождение THDI: {calculated:.2f} / {thdi:.2f} %": "THDI mismatch: {calculated:.2f} / {thdi:.2f} %",
    "Некорректный блок CSV": "Invalid CSV block",
    "Некорректный диапазон или число точек (шаг 1%)": "Invalid range or number of points (1% step)",
    "Неполное чтение": "Incomplete read",
    "Недостоверные данные": "Invalid data",
    "Номинальный ток недостоверен": "Rated current is invalid",
    "Подбор остановлен": "Tuning stopped",
    "Фильтр остановлен или авария": "Filter stopped or fault active",
    "Требуется MODE1 без MODE2/3": "MODE1 is required, with MODE2/3 disabled",
    "Ток {max(v):.1f} > {nominal:.1f} А": "Current {max(v):.1f} > {nominal:.1f} A",
    "Запись не подтверждена": "Write not confirmed",
    "H{h}: GRID {g}, LOAD {l}, ток {v}, средний {sum(v)/3:.2f} А": "H{h}: GRID {g}, LOAD {l}, current {v}, average {sum(v)/3:.2f} A",
    "H{h}: исходное {original}%, GRID {base:.2f}, номинал {nominal} А": "H{h}: initial {original}%, GRID {base:.2f}, rated current {nominal} A",
    "H{h}: {x}% | GRID {y:.2f} | задание {cfg[\"target\"]:.2f} | ошибка {y-cfg[\"target\"]:+.2f} | точки {points}": "H{h}: {x}% | GRID {y:.2f} | target {cfg[\"target\"]:.2f} | error {y-cfg[\"target\"]:+.2f} | points {points}",
    "{exc}; обнуление НЕ подтверждено: {err}": "{exc}; zero reset NOT confirmed: {err}",
    "{exc}; Comp. Rate = 0% подтверждено": "{exc}; Comp. Rate = 0% confirmed",
    "Для блока Comp.Rate требуется ровно 49 значений H2–H50.": "Exactly 49 values for H2–H50 are required for the Comp.Rate block.",
    "H{index}: Comp.Rate должен быть конечным числом 0–110%.": "H{index}: Comp.Rate must be a finite number from 0 to 110%.",
    "Проверка блока требует 49 значений и ровно 98 регистров.": "Block verification requires 49 values and exactly 98 registers.",
    "Неверные столбцы CSV настроек фильтра.": "Invalid columns in the filter settings CSV.",
    "Неверное количество столбцов CSV.": "Invalid number of CSV columns.",
    "Неконечное значение CSV.": "CSV value is not finite.",
    "CSV не содержит настроек.": "CSV contains no settings.",
    "Для H{h} нет адреса Phase Angle в карте регистров.": "No Phase Angle address is defined for H{h} in the register map.",
    "Неизвестный режим: {mode!r}": "Unknown mode: {mode!r}",
    "H{h} вне диапазона регистров MODE.": "H{h} is outside the MODE register range.",
    "Для маски MODE требуется ровно два регистра.": "A MODE mask requires exactly two registers.",
    "Слова MODE должны быть в диапазоне 0…65535.": "MODE words must be in the range 0…65535.",
    "Некорректная Float32 маска MODE: {value!r}.": "Invalid Float32 MODE mask: {value!r}.",
    "Маска MODE должна быть целым Float32, получено {value!r}.": "MODE mask must be an integer-valued Float32, received {value!r}.",
    "Маска MODE {mask} выходит за диапазон 23 бит.": "MODE mask {mask} exceeds the 23-bit range.",
    "Маска MODE должна быть целым значением в диапазоне 0…0x7FFFFF.": "MODE mask must be an integer in the range 0…0x7FFFFF.",
    "Значение должно быть конечным числом.": "Value must be a finite number.",
    "Индекс отсчёта спектра вне прочитанного блока.": "Spectrum sample index is outside the read block.",
    "нет корректных данных": "no valid data",
    "ожидались 128 Uint8-отсчётов": "expected 128 Uint8 samples",
    "частота или отсчёты некорректны": "frequency or samples are invalid",
    "временное окно вырождено для заданной частоты": "time window is degenerate for the specified frequency",
    "модель рассчитана": "model calculated",
    "нулевая гармоника": "zero harmonic",
    "Не удалось определить положение ТТ": "Could not determine CT Location",
    "Предварительный: общая временная привязка токов и напряжений не подтверждена": "Preliminary: a common time reference for currents and voltages has not been confirmed",
    "канал не прочитан: нужны ровно 64 регистра": "channel not read: exactly 64 registers are required",
    "частота сети не получена из регистров": "grid frequency was not read from registers",
    "предварительный · синхронность не подтверждена": "preliminary · synchronization not confirmed",
    "U sync по данным производителя": "U synchronization per manufacturer data",
    "каналы читаются последовательно; синхронность не подтверждена": "channels are read sequentially; synchronization is not confirmed",
    "предварительный · захваты последовательные": "preliminary · captures are sequential",
    "Ток по CT Location": "Current source based on CT Location",
    "межцикловая стабильность не подтверждена: нужно 3 последовательных захвата": "inter-cycle stability not confirmed: 3 consecutive captures are required",
    "угол меняется больше допуска {self.stability_tolerance_deg:g}°": "angle changes by more than the {self.stability_tolerance_deg:g}° tolerance",
    "предварительный · {state}": "preliminary · {state}",
    "предварительный · стабильность не подтверждена": "preliminary · stability not confirmed",
    "нет полного блока из 64 регистров": "no complete block of 64 registers",
    "остаточный сигнал выше заданного порога": "residual signal exceeds the specified threshold",
    "качество DFT прошло настроенные пороги": "DFT quality passed the configured thresholds",
    "осциллограмма отсутствует": "waveform is missing",
    "осциллограмма плоская или повреждена": "waveform is flat or corrupted",
    "низкая амплитуда основной гармоники": "low fundamental harmonic amplitude",
    "низкое отношение сигнал/шум осциллограммы": "low waveform signal-to-noise ratio",
    "Недостаточно данных": "Insufficient data",
    "Прямая": "Positive sequence",
    "Обратная": "Negative sequence",
    "Несоответствие": "Mismatch",
    "Не определено": "Undetermined",
    "Q+ = отставание": "Q+ = lagging",
    "Q+ = опережение": "Q+ = leading",
    "аппроксимация не выполнена": "fit not performed",
    "основная гармоника ниже {thresholds.min_amplitude_counts:g} кодов": "fundamental harmonic is below {thresholds.min_amplitude_counts:g} codes",
    "SNR ниже {thresholds.min_snr_db:g} дБ": "SNR is below {thresholds.min_snr_db:g} dB",
    "R² ниже {thresholds.min_r_squared:.2f}": "R² is below {thresholds.min_r_squared:.2f}",
    "недостаточно уникальных отсчётов": "not enough unique samples",
    "есть клиппинг Uint8 на границе 0/255": "Uint8 clipping detected at the 0/255 boundary",
    "временная структура не подтверждена": "time structure not confirmed",
    "качество проходит настраиваемые критерии; оценка waveform экспериментальная": "quality passes the configurable criteria; waveform assessment is experimental",
    "нет корректных исходных данных": "no valid input data",
    "частота и длина окна не позволяют разделить компоненты синуса": "frequency and window length do not allow sine components to be separated",
    "амплитуда основной гармоники ниже {MIN_WAVEFORM_FUNDAMENTAL_PEAK:g} кодов": "fundamental harmonic amplitude is below {MIN_WAVEFORM_FUNDAMENTAL_PEAK:g} codes",
    "обнаружено ограничение Uint8 по границе 0/255": "Uint8 clipping detected at the 0/255 boundary",
    "экспериментальный": "experimental",
    "модель рассчитана; точность waveform не сертифицирована": "model calculated; waveform accuracy is not certified",
    "синусоидальная модель не объясняет вариацию отсчётов при заданных частотах": "the sinusoidal model does not explain the sample variation at the specified frequencies",
    "ожидались ровно 64 корректных регистра": "exactly 64 valid registers were expected",
    "частота сети не прочитана из регистров": "grid frequency was not read from registers",
    "вся выборка 128 точек: ": "full 128-point sample: ",
    "качество не прошло": "quality check failed",
    "одна из половин буфера не прошла проверку качества": "one half of the buffer failed the quality check",
    "фазы первых и следующих 64 отсчётов не согласуются с временной моделью": "the phases of the first and second 64 samples do not match the time model",
    "128-точечная модель и обе половины согласуются; точность waveform не сертифицирована": "the 128-point model and both halves are consistent; waveform accuracy is not certified",
    "экспериментальный расчёт; точность производителем не подтверждена": "experimental calculation; accuracy has not been confirmed by the manufacturer",
    "проверка структуры окна или качества данных не пройдена": "window structure or data quality check failed",
    "нет 128 корректных точек": "128 valid samples are not available",
    "частота или параметры временной шкалы некорректны": "frequency or time-scale parameters are invalid",
    "частота или параметры временной шкалы вне допустимых границ": "frequency or time-scale parameters are outside the allowed limits",
    "измеренная частота не соответствует одному полному периоду в 128-точечном буфере": "measured frequency does not correspond to one complete period in the 128-point buffer",
    "в буфере один период; временная структура согласуется": "one period is present in the buffer; time structure is consistent"
})


# English templates for the formatted phasor diagnostics panel.
TRANSLATIONS.update({
    "  Запрос: {request.get('function', 'FC?')} 0x{address:04X}, количество {request.get('quantity', '—')} регистров": "  Request: {request.get('function', 'FC?')} 0x{address:04X}, quantity {request.get('quantity', '—')} registers",
    "  Время отправки: {sent} · получения: {received}": "  Sent at: {sent} · received: {received}",
    "  Причина: {request['error']}": "  Reason: {request['error']}",
    "  {title} 0x{address:04X}: НЕ ПОЛУЧЕНО · {reason or 'ответ отсутствует'}": "  {title} 0x{address:04X}: NOT RECEIVED · {reason or 'no response'}",
    "  {title} {function} 0x{address:04X}: НЕ ДЕКОДИРОВАНО · {raw_text} · {decode_status}": "  {title} {function} 0x{address:04X}: NOT DECODED · {raw_text} · {decode_status}",
    "  I L1/L2/L3: не декодировано · CT Location не определён, отображение RMS требует выбранной ветви": "  I L1/L2/L3: not decoded · CT Location is undetermined; RMS display requires a selected source path",
    "  Fs: {sine_fit.get('sample_rate_hz', '—')} Гц; частоты f берутся из регистров 0x007C/0x007E/0x0080.": "  Fs: {sine_fit.get('sample_rate_hz', '—')} Hz; frequencies f are read from registers 0x007C/0x007E/0x0080.",
    "  Группа {title}: {fit.get('status', 'нет выборки')} · {fit.get('reason', 'осциллограмма ещё не прочитана')}": "  Group {title}: {fit.get('status', 'no sample')} · {fit.get('reason', 'waveform has not been read yet')}",
    "    {title} {phase}: данных нет": "    {title} {phase}: no data",
    "    {title} {phase}: addr={item.get('register_address', '—')} · {item.get('register_count', '—')} рег. · ": "    {title} {phase}: addr={item.get('register_address', '—')} · {item.get('register_count', '—')} registers · ",
    "N={item.get('sample_count', 0)} · f={item.get('frequency_hz', '—')} Гц · ": "N={item.get('sample_count', 0)} · f={item.get('frequency_hz', '—')} Hz · ",
    "T={item.get('expected_period_ms', '—')} мс · буфер={item.get('buffer_duration_ms', '—')} мс / ": "T={item.get('expected_period_ms', '—')} ms · buffer={item.get('buffer_duration_ms', '—')} ms / ",
    "{item.get('expected_cycles_in_buffer', '—')} периода · Fs={item.get('sample_rate_hz', sine_fit.get('sample_rate_hz', '—'))} Гц · ": "{item.get('expected_cycles_in_buffer', '—')} cycles · Fs={item.get('sample_rate_hz', sine_fit.get('sample_rate_hz', '—'))} Hz · ",
    "Δt частота/захват={item.get('frequency_waveform_delta_ms', '—')} мс · ": "Δt frequency/capture={item.get('frequency_waveform_delta_ms', '—')} ms · ",
    "φ-кандидат={item.get('phase_candidate_deg', item.get('phase_deg', '—'))}° · ": "φ candidate={item.get('phase_candidate_deg', item.get('phase_deg', '—'))}° · ",
    "φ-принятая={item.get('phase_deg', '—')}° · старый одно-периодный кандидат=": "φ accepted={item.get('phase_deg', '—')}° · legacy single-period candidate=",
    "{item.get('legacy_single_period_phase_deg', '—')}° · остаток={item.get('residual_rms_counts', '—')} · ": "{item.get('legacy_single_period_phase_deg', '—')}° · residual={item.get('residual_rms_counts', '—')} · ",
    "R²={item.get('explained_fraction', '—')} · SNR={item.get('snr_db', '—')} дБ · ": "R²={item.get('explained_fraction', '—')} · SNR={item.get('snr_db', '—')} dB · ",
    "уникальных={item.get('unique_sample_count', '—')} · клиппинг={item.get('clipped_sample_count', '—')} · ": "unique samples={item.get('unique_sample_count', '—')} · clipped samples={item.get('clipped_sample_count', '—')} · ",
    "Δφ окна 64/64={item.get('window_phase_delta_deg', '—')}° · ": "Δφ between 64/64 windows={item.get('window_phase_delta_deg', '—')}° · ",
    "статус={item.get('status', '—')} ({item.get('reason', '')})": "status={item.get('status', '—')} ({item.get('reason', '')})",
    "      время частоты: {_timestamp(frequency_read_at[0] if len(frequency_read_at) > 0 else None)} → ": "      frequency timestamp: {_timestamp(frequency_read_at[0] if len(frequency_read_at) > 0 else None)} → ",
    "      запрос: отправка {_timestamp(meta.get('sent_at'))}, приём {_timestamp(meta.get('received_at'))}, ": "      request: sent {_timestamp(meta.get('sent_at'))}, received {_timestamp(meta.get('received_at'))}, ",
    "длительность {meta.get('duration_ms', '—')} мс, успех={meta.get('success', False)}, ошибка={meta.get('error') or 'нет'}": "duration {meta.get('duration_ms', '—')} ms, success={meta.get('success', False)}, error={meta.get('error') or 'none'}",
    "      первые 64 Uint8: ": "      first 64 Uint8 samples: ",
    "      следующие 64 Uint8: ": "      next 64 Uint8 samples: "
})

FRAGMENT_TRANSLATIONS.update({
    "Запрос: ": "Request: ",
    "количество ": "quantity ",
    " регистров": " registers",
    "Время отправки:": "Sent at:",
    "получения:": "received:",
    "Причина:": "Reason:",
    "НЕ ПОЛУЧЕНО": "NOT RECEIVED",
    "ответ отсутствует": "no response",
    "НЕ ДЕКОДИРОВАНО": "NOT DECODED",
    "нет выборки": "no sample",
    "осциллограмма ещё не прочитана": "waveform has not been read yet",
    "данных нет": "no data",
    " рег. ": " registers ",
    " периода": " cycles",
    "буфер=": "buffer=",
    "частоты f берутся из регистров": "frequencies f are read from registers",
    "старый одно-периодный кандидат=": "legacy single-period candidate=",
    "остаток=": "residual=",
    "уникальных=": "unique samples=",
    "клиппинг=": "clipped samples=",
    "статус=": "status=",
    "приём": "received",
    "длительность": "duration",
    "успех=": "success=",
    "ошибка=": "error=",
    "первые 64 Uint8:": "first 64 Uint8 samples:",
    "следующие 64 Uint8:": "next 64 Uint8 samples:",
    "не декодировано": "not decoded",
    "не определён": "not determined",
    "не указано": "not specified"
})


# Exact composite labels used by the sidebar buttons and uppercase panel headings.
TRANSLATIONS.update({
    "▦    Состояние": "▦    Status",
    "◎    Фазор сети": "◎    Grid phasor",
    "◉    Измерения": "◉    Measurements",
    "∿    Гармоники": "∿    Harmonics",
    "▤    Параметры": "▤    Parameters",
    "⚙    Настройка фильтра": "⚙    Filter settings",
    "♧    Журнал событий": "♧    Event log",
    "⚠    Журнал аварий": "⚠    Fault log",
    "⌁    Подключение": "⌁    Connection",
    "КАТАЛОГ РЕГИСТРОВ ПО КАТЕГОРИЯМ": "REGISTER CATALOG BY CATEGORY"
})


# Diagnostic status shown when a register block is valid but contains no waveform variation.
FRAGMENT_TRANSLATIONS.update({
    "Плоский waveform-ответ при ненулевом RMS:": "Flat waveform block despite non-zero RMS: ",
})
