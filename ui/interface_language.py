"""Presentation-only translations. Operational text and combo data are untouched."""
from PySide6.QtCore import QObject, QEvent, QSettings
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QCheckBox, QGroupBox, QDialog, QTableWidget, QAbstractSpinBox, QMessageBox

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

class InterfaceLanguage(QObject):
    def __init__(self, app):
        super().__init__(app)
        self.settings = QSettings('Sinexcel AHF Control','Sinexcel AHF Control')
        self.language = str(self.settings.value('ui/interface_language','ru'))
        app.installEventFilter(self)
        # Translations are applied event-driven (Show/Paint), not by polling
        # every visible widget. Polling caused dynamic labels to flash in Russian
        # for up to 400 ms before the next refresh pass.
    def translate(self, value):
        if self.language != 'en': return value
        if value in TRANSLATIONS: return TRANSLATIONS[value]
        # Only explicit presentation fragments, never operational identifiers.
        for key in ('Ток фильтра', 'Фильтр: ', 'РАБОТАЕТ', 'ОСТАНОВЛЕН', 'Обновлено: ', 'Очередь: ', 'начало измерений; в очереди', ' | задание ', ' | ошибка ', ' | точки ', ', ток ', ', средний ', 'исходное', 'номинал', ' А', 'Данные вкладки «Настройка фильтра»', 'обновлены', 'точек', 'обнуление НЕ подтверждено', 'Comp. Rate = 0% подтверждено'):
            replacement = TRANSLATIONS.get(key, {' | задание ':' | target ', ' | ошибка ':' | error ', ' | точки ':' | points '}.get(key,key))
            value = value.replace(key,replacement)
        return value
    def refresh_visible(self):
        for widget in QApplication.allWidgets():
            if widget.isVisible(): self.apply(widget)
    def apply(self, widget):
        if isinstance(widget,QTableWidget):
            old = widget.blockSignals(True)
            try:
                for col in range(widget.columnCount()):
                    item = widget.horizontalHeaderItem(col)
                    if item is not None:
                        original = item.data(400)
                        if original is None: original = item.text(); item.setData(400,original)
                        target = self.translate(original)
                        if item.text()!=target: item.setText(target)
            finally: widget.blockSignals(old)
            return

        if isinstance(widget, (QLabel,QPushButton,QCheckBox)):
            getter, setter = widget.text, widget.setText
        elif isinstance(widget,QGroupBox):
            getter, setter = widget.title, widget.setTitle
        elif isinstance(widget,QDialog):
            getter, setter = widget.windowTitle, widget.setWindowTitle
        else:
            return
        current = getter()
        original = widget.property('_interface_ru')
        previous = widget.property('_interface_display')
        if original is None or current != previous:
            original = current
        translated = TRANSLATIONS.get(original)
        if translated is None and '    ' in original:
            prefix, title = original.split('    ',1)
            if title in TRANSLATIONS:
                translated = prefix+'    '+TRANSLATIONS[title]
        if translated is None:
            translated = self.translate(original)
        if translated == original and previous is None:
            return
        target = translated if self.language == 'en' else original
        widget.setProperty('_interface_ru',original)
        widget.setProperty('_interface_display',target)
        if current != target:
            setter(target)
    def eventFilter(self, obj, event):
        event_type = event.type()
        if event_type == QEvent.Type.Show:
            self.apply(obj)
        elif event_type == QEvent.Type.Paint and isinstance(
                obj, (QLabel, QPushButton, QCheckBox, QGroupBox, QDialog, QTableWidget)):
            # QWidget text setters schedule a paint event. Translate before Qt
            # paints the new text so dynamic updates never show the source language.
            self.apply(obj)
        return False
    def change(self, language):
        self.language = language
        self.settings.setValue('ui/interface_language',language)
        self.settings.sync()
        for widget in QApplication.allWidgets():
            self.apply(widget)
