# Sinexcel AHF Monitor v1.8.20

Русскоязычная программа мониторинга и настройки Sinexcel Ultra AHF по Modbus TCP.

## Запуск в Windows

1. Установите Python 3.10–3.13 и включите `Add Python to PATH`.
2. Запустите `START_AHF_MONITOR.bat` двойным щелчком.
3. При первом запуске BAT создаст `.venv`, установит зависимости из `requirements.txt` и запустит приложение.
4. Для первой установки пакетов требуется доступ к Интернету.

Ручной запуск из PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

## Структура папок

- `main.py` — точка входа приложения.
- `ui/` — интерфейс, страницы, виджеты и изображения.
- `services/` — обработка данных, настройки фильтра, фазор, осциллограммы и Modbus worker.
- `communication/` — Modbus TCP транспорт.
- `registers/register_map.json` — карта регистров, используемая приложением.
- `requirements.txt` — зависимости Python.
- `START_AHF_MONITOR.bat` — запуск в Windows.
- `version.py` — номер текущей версии и настройки публичного репозитория обновлений.

## Особенности

- Modbus TCP: FC02, FC03, FC04 и FC16.
- Страница «Гармоники»: чтение выбранного Histogram для трёх фаз и THD Float32.
- Настройка Comp.Rate, Phase Angle и MODE1/2/3 с проверкой записи.
- MODE1/2/3 — 32-битные беззнаковые маски; запись выполняется FC16 с обратной проверкой.
- Фазор и осциллограммы используют отдельные сервисы анализа waveform.
- Опрос данных переключается в зависимости от активной вкладки; пользовательские записи имеют приоритет над фоновыми чтениями.

## Важно

Программа предназначена для работы с реальным устройством. Перед изменением параметров убедитесь, что подключены к нужному AHF и выбраны правильные CT Location и параметры связи. После записи проверяйте сообщение о результате и контрольное чтение, если оно поддерживается регистром.

Фактическое поведение зависит от версии прошивки Sinexcel и доступности соответствующих регистров.


## Сборка Windows EXE

На Windows установите Python 3.10–3.13 (при установке включите `Add Python to PATH`).
Затем дважды запустите `BUILD_WINDOWS_EXE.bat`. Скрипт установит PySide6 и PyInstaller
в локальное виртуальное окружение и соберёт оконное приложение.

Готовый файл появится здесь:

`dist/Silumin-Vostok_AHF_Control.exe`

Для сборки требуется Интернет при первой установке зависимостей. Сам EXE собирается
на Windows; запускать сборочный BAT в Linux нельзя.


## v1.8.17 — чтение только активной вкладки
- Убрано автоматическое полное сканирование карты регистров при входе во вкладку «Настройка фильтра» и при подключении.
- Histogram читается только кнопкой «Обновить»; автообновление и его интервал удалены.
- Worker продолжает опрашивать только данные текущей активной вкладки; при переходе на другую вкладку следующий цикл переключается на неё.
- Ручные команды чтения, записи и контрольного чтения после записи сохранены.


## v1.8.17 — полный опрос вкладки настройки фильтра

- При входе на вкладку «Настройка фильтра» запускается полный адресный опрос только используемых на ней регистров.
- Пока вкладка открыта, данные повторно читаются каждые 2,5 секунды: Comp.Rate H2–H50, индивидуальные Phase Angle H2–H50, MODE1/2/3, шесть THDI-спектров Grid/Load L1–L3, CT Location и Compensation Mode.
- Опрос прекращается при переходе на другую вкладку; полное сканирование карты регистров не запускается. Верхние текущие THDI и статус фильтра продолжают обновляться штатным циклом измерений.
- Кнопка переименована в «Общие смещения углов…». Окно явно отличает фундаментальное и фазные смещения L1/L2/L3 от индивидуальных Phase Angle гармоник H2–H50. Значения общих смещений теперь попадают в кэш из опроса вкладки и доступны для записи с обратной проверкой.


## v1.8.17 — массовый выбор MODE

На вкладке «Настройка фильтра» доступен выпадающий список MODE1 / MODE2 / MODE3.
MODE1 разрешён только для CT Location=Load, MODE2 — только для CT Location=Supply/Grid.
MODE3 последовательно включает гармоники выбранной чётности и оценивает два последующих чтения
спектра (Grid при CT=Load, Load при CT=Supply/Grid). При росте любой фазы более чем на 3 единицы
режим для текущей гармоники снимается с обратной проверкой; в остальных случаях остаётся включённым.


## v1.8.19 — MODE Float32 correction

MODE 1/2/3 masks use integer-valued IEEE-754 Float32, Big-Endian, high word first.
The filter-page worker reads nine two-register blocks using FC04. Each MODE write uses
a fresh FC04 pre-read, merges only changed bits, sends one FC16 block and verifies by FC04.
MODE2 requires CT Location=Supply/Grid and Compensation Mode=Sequential (1).


## v1.8.20 — Modbus TCP transport tuning

- Preserved the existing single-connection, one-request-at-a-time worker model so devices that reject pipelining continue to support reliable writes.
- Enabled TCP_NODELAY to reduce small Modbus packet latency.
- Enabled TCP keep-alive with best-effort idle/interval/count tuning where supported by the operating system.
- Added a transaction lock so accidental calls from multiple threads cannot interleave frames on the same socket.
- Improved MBAP response validation and address-range validation.
- No register map, scaling, FC16 write sequence, active-page polling, or write verification behavior was intentionally changed.
- Parallel pipelining is not enabled in the production worker; actual device compatibility must be tested before enabling it.

## Обновление через публичный GitHub Releases

Программа проверяет публичные релизы репозитория `millirun-ctrl/AHF-Silumin`. Ввод Personal Access Token не требуется. При проверке обновлений приложение получает последний Release, скачивает EXE и файл SHA-256, сверяет контрольную сумму и проверяет сигнатуру Windows EXE перед предложением установки.

### Первичная публикация исходников

1. Распакуйте проект в обычную папку Windows.
2. Установите Git for Windows и войдите в GitHub через Git Credential Manager.
3. Убедитесь, что у вас есть право записи в `millirun-ctrl/AHF-Silumin`.
4. Запустите `PUBLISH_TO_GITHUB.bat`. Скрипт отправит исходники в ветку `main`.
5. GitHub Actions автоматически соберёт EXE и создаст публичный Release. Результат сборки можно проверить на вкладке Actions, готовый EXE появится во вкладке Releases.

### Публикация следующей версии

1. Запустите `PUBLISH_RELEASE.bat`.
2. Введите новый номер версии, например `1.8.21` (он должен быть больше текущего).
3. Скрипт обновит `APP_VERSION` и отправит исходники в `main`.
4. GitHub Actions соберёт Windows EXE, рассчитает SHA-256 и создаст или обновит Release `v1.8.21`.

Пользователям достаточно нажать «Проверить обновления». Токен GitHub им не нужен. Пользовательские настройки сохраняются отдельно от EXE.

**Важно:** `AHF-Silumin` сейчас публичный. При публикации исходников весь код репозитория будет доступен всем. Не помещайте в него пароли, токены, конфиденциальные журналы или данные заказчика.
