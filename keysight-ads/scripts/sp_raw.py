"""Strict reader for the complex spectra.raw (MDS) file of an ADS S-parameter run.

An S_Param sweep writes one record per frequency: every variable (freq, S[i,j],
PORTZ[i]) as little-endian complex128, then one newline byte; the data ends with '#\\n\\n'.
scripts/mds_raw.py reads real (transient) data only; use this one for S-parameters.

    python3 sp_raw.py RUN_DIR          # grid ends and |S| at the first frequency
    import sp_raw
    freq, s = sp_raw.read(run_dir, grid)            # s[f, i, j]; grid is optional
    sp_raw.check(s)                                  # reciprocity and passivity
    diff, comm = sp_raw.modes(s, [n1, n2, f1, f2])   # ports: near1, near2, far1, far2
    z, gamma = sp_raw.extract(diff, 100.0, length)   # per-leg 50 -> diff 100, comm 25

RUN_DIR holds NAME.out, NAME.err and spectra.raw as fetched from the server.
The parsing logic ran on the S-parameter decks of a 59-deck ADS 2027 study; see references/lines-sparams.md.
"""
import re
import sys
from pathlib import Path

import numpy as np

MARKER = b'Binary:8:GFEDCBA@\n'
BAD_LOG = r'error detected|terminated due to|fatal|invalid|singular matrix'


def read(run_dir, grid=None):
    """Return (freq, s) with s shaped (n_freq, n_ports, n_ports). Raise on any doubt."""
    run_dir = Path(run_dir)
    log = ''.join(p.read_text(errors='replace') for p in sorted(run_dir.glob('*.out')))
    log += ''.join(p.read_text(errors='replace') for p in sorted(run_dir.glob('*.err')))
    if 'Simulation finished' not in log or re.search(BAD_LOG, log, re.I):
        raise ValueError(f'{run_dir}: log is not clean:\n{log[-2000:]}')
    head, sep, raw = (run_dir / 'spectra.raw').read_bytes().partition(MARKER)
    if not sep:
        raise ValueError(f'{run_dir}: no binary marker; not a complex sweep')
    names = re.findall(rb'^\s*(?:Variables:\s*)?\d+\s+(\S+)\s+[^\n]*?type=', head, re.M)
    if not names:
        raise ValueError(f'{run_dir}: no variables in the header')
    stride = 16 * len(names) + 1
    if not raw.endswith(b'#\n\n') or (len(raw) - 2) % stride:
        raise ValueError(f'{run_dir}: incomplete raw data (run did not finish)')
    records = np.frombuffer(raw[:-2], dtype=[('v', '<c16', (len(names),)), ('term', 'u1')])
    if not np.all(records['term'][:-1] == 10):
        raise ValueError(f'{run_dir}: record terminators out of place')
    data = dict(zip([n.decode() for n in names], records['v'].T))
    freq = data['freq'].real.copy()
    if grid is not None:
        np.testing.assert_allclose(freq, grid, rtol=1e-10)
    n = len([k for k in data if k.startswith('PORTZ[')])
    s = np.array([[data[f'S[{i + 1},{j + 1}]'] for j in range(n)]
                  for i in range(n)]).transpose(2, 0, 1)
    if not np.isfinite(s).all():
        raise ValueError(f'{run_dir}: non-finite S values')
    return freq, s


def check(s, recip_tol=1e-5, passive_max=1.002):
    """Raise unless s is reciprocal and passive at every frequency."""
    if np.max(np.abs(s - s.swapaxes(1, 2))) > recip_tol:
        raise ValueError('S fails reciprocity')
    if np.max(np.linalg.svd(s, compute_uv=False)) > passive_max:
        raise ValueError('S fails passivity')


def modes(s, ports):
    """Two ports: [block]. Four ports (near1, near2, far1, far2): [differential, common]."""
    p = np.array(ports) - 1
    block = s[:, p][:, :, p]
    if len(p) == 2:
        return [block]
    q = np.array([[1, -1, 0, 0], [0, 0, 1, -1], [1, 1, 0, 0], [0, 0, 1, 1]]) / np.sqrt(2)
    mixed = q @ block @ q.T
    return [mixed[:, :2, :2], mixed[:, 2:, 2:]]


def extract(s, zref, length=1.0):
    """Line impedance and propagation constant (per unit of length) of a uniform coupon."""
    a, b, c, d = s[:, 0, 0], s[:, 0, 1], s[:, 1, 0], s[:, 1, 1]
    big_b = zref * ((1 + a) * (1 + d) - b * c) / (2 * c)
    big_c = ((1 - a) * (1 - d) - b * c) / (2 * c * zref)
    z = np.sqrt(big_b / big_c)
    z = np.where(z.real < 0, -z, z)
    gamma = np.arccosh((1 - a * d + b * c) / (2 * c)) / length
    return z, gamma


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    f, s = read(sys.argv[1])
    check(s)
    print(f'{len(f)} points, {f[0]:.6g} to {f[-1]:.6g} Hz, {s.shape[1]} ports')
    print(np.abs(s[0]).round(4))
