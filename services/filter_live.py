"""Pure calculations for completed filter polling groups."""
from services.filter_settings import HARMONICS, decode_spectrum_byte
from services.histogram_codec import decode_float32_be


def spectrum_rows(source, blocks):
    if source not in ('grid', 'load') or len(blocks) != 3 or any(len(b) != 40 for b in blocks):
        raise ValueError('Incomplete spectrum group')
    return {h: (*values, sum(values) / 3) for h in HARMONICS
            for values in [tuple(decode_spectrum_byte(b, h - 1) for b in blocks)]}


def thdi_rows(regs):
    def read(address):
        if len(regs[address:address+2]) != 2 or None in regs[address:address+2]:
            return None
        try:
            value = decode_float32_be(regs[address:address+2])
            return value if abs(value) < 1e9 else None
        except (ValueError, TypeError, OverflowError):
            return None
    grid = [read(a) for a in (0x2E, 0x30, 0x32)]
    load = [read(a) for a in (6, 8, 10)]
    return [(g, l, l-g if g is not None and l is not None else None) for g,l in zip(grid,load)]
