# Getting ADS results into Python

Two routes. A headless `hpeesofsim` run writes `spectra.raw` into its working folder; a
GUI run (or a run from a workspace) writes a dataset (`.ds`) that the ADS Python reads.

## 1. spectra.raw (MDS raw format)

Seen on ADS 2027 transient runs. Header (text):

```
File Format: MDS
Revision:  2.01
Title: tl_smoke.net
Date: ...
Plotname: TRAN Tran1[1] <tl_smoke.net>   time=(0 s->3 ns)
Flags: real
No. Sweep Variables: 0
No. Variables: 6
Variables:	0	time	time type=real indep=yes
		1	n1	voltage type=real indep=no
		...
		4	V1.i	current type=real indep=no
		5	tranorder	none type=real indep=no mixop=none
Binary:8:<8-byte byte-order marker>
```

Data: one row per time point, `nvar` little-endian float64 values, then **one byte**:
`0x0A` after every row and `0x23` (`#`) after the last row of the block. The file ends
with two extra newline bytes. Several plots can follow each other, each starting with
`File Format:`. A block that does not end in `#` was cut short.

`scripts/mds_raw.py` reads it with numpy only:

```
py -3 mds_raw.py dump spectra.raw                       # vectors, points, first/last, max|x|
py -3 mds_raw.py reduce spectra.raw NAME --tstop 3e-9   # NAME.npz + NAME_check.txt
```

`py -3` is the Windows workstation form (plain `python` can be the Microsoft Store stub
there); on the server use `& $AdsPy -I mds_raw.py ...`, on Linux `python3`.

`reduce` takes the last plot, drops `tranorder`, checks `time[-1] >= 0.999 * tstop`,
interpolates every vector onto `arange(0, tstop, dt)` (default 1 ps) and writes
`NAME.npz` (with `time`) and `NAME_check.txt` (`plot`, `last_time`, `tstop`, `points`,
`vectors`, `reached_end`). It exits 1 when the run did not reach `tstop`.

Run `reduce` on the server with the ADS Python: `& $AdsPy -I mds_raw.py reduce ...`.
The bundled Python has numpy; the raw file is many times larger than the `.npz`, and the
reduced file is what you fetch. `-I` keeps user site-packages and the current folder out
of the import path.

Choose the grid step so it resolves the fastest edge you evaluate; interpolation onto a
coarser grid hides overshoot. Keep the raw file on the server for the first smoke runs so
you can re-reduce without re-running.

## 2. ADS datasets (keysight.ads.dataset)

In the ADS Python on the server (environment from `scripts/ads_env.ps1`):

```python
from pathlib import Path
import numpy as np
import keysight.ads.dataset as dataset

ds = dataset.open(Path(r"<full path of the .ds file>"))
blk = ds["Tran1.TRAN"]                 # block name: <analysis instance>.<TYPE>
print([v.name for v in blk.dvars])     # dependent vectors; blk.ivars = independent ones
df = blk.to_dataframe().reset_index()
t = df["time"].to_numpy()
v = np.real(df["out"].to_numpy())      # values can be complex-typed; take the real part
```

Subcircuit nodes carry the instance prefix (`X1.node`). The ADS Python modules print Qt
noise lines (`qt.qpa`, `DPI awareness`, `QThreadStorage`); filter them out of the output.

## 3. Comparing two runs of the same circuit

For GUI against headless, or a re-run against the first run: interpolate one onto the
other's grid and report max and rms |difference| per node, plus the headline metrics in
both. Small netlists were bit-identical between runs; a large one was not (small, non-zero
differences), so give the tolerance you accept. On fast edges the differences are not small:
the same large transient deck run twice differed by 81 mV peak (1.3 mV rms), and by up to
about 0.7 V on another node's fast edges, while the scores agreed. Compare scores and
peaks there, not the largest pointwise difference.
