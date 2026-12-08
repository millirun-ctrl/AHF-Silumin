"""CSV interchange for filter compensation settings (not device commands)."""
import csv
import math
from pathlib import Path

FIELDS = ('sheet', 'address', 'name', 'value', 'saved_at')

def write_csv(path, profile):
    with Path(path).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, delimiter=';')
        writer.writeheader()
        for entry in profile['parameters']:
            writer.writerow(dict(entry, saved_at=profile['saved_at']))

def read_csv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream, delimiter=';', strict=True)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError('Неверные столбцы CSV настроек фильтра.')
        entries = []
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError('Неверное количество столбцов CSV.')
            raw = row['value'].strip().replace(',', '.')
            value = int(raw) if row['sheet'] == 'Harmonic_Modes' else float(raw)
            if not math.isfinite(value):
                raise ValueError('Неконечное значение CSV.')
            entries.append(dict(sheet=row['sheet'], address=row['address'], name=row['name'], value=value))
        if not entries:
            raise ValueError('CSV не содержит настроек.')
    return dict(format='sinexcel-ahf-parameter-profile', schema_version=1, parameters=entries)
