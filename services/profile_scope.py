"""Selection of writable register groups for loading a saved profile."""


def profile_scope(record):
    address = int(str(record['address']), 16)
    if 0x320C <= address <= 0x3211:
        return None
    sheet = record.get('sheet')
    if sheet in ('Phase_Offsets', 'Comp_Degree', 'Harmonic_Modes'):
        return 'filter'
    return 'parameters'
