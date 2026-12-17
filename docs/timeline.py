"""Draws docs/sn<netuid>-timeline.svg: which weight vector each validator published, epoch by epoch.

    uv run --no-project --python 3.12 --with bittensor python docs/timeline.py 107 58 0 4 33 43
"""
import colorsys
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from watch import connect, fetch_history, same_vector  # noqa: E402

netuid, uids = int(sys.argv[1]), [int(u) for u in sys.argv[2:]]
COLS = 12
blocks, snaps = fetch_history(connect("archive"), netuid, COLS, 360)
known, grid = [], {}
for i, snap in enumerate(snaps):
    for u in uids:  # the first uid is the leader, so it names a new vector before anyone else
        w = snap.get(u) or {}
        hit = next((n for n, k in enumerate(known) if same_vector(w, k)), None)
        if hit is None:
            known.append(w)
            hit = len(known) - 1
        grid[u, i] = hit

X, Y, CW, CH = 190, 210, 84, 74
out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" font-family="Helvetica Neue, Arial">'
       '<rect width="1280" height="720" fill="#0f1b2d"/>'
       f'<text x="60" y="84" font-size="40" font-weight="700" fill="#f4f1ea">Subnet {netuid}: uid 43 is always one step behind</text>'
       f'<text x="60" y="126" font-size="23" fill="#b9c4d4">Each number is one weight vector. One column is 360 blocks, about 72 minutes.</text>']
for r, u in enumerate(uids):
    y = Y + r * CH + (18 if r else 0)
    out.append(f'<text x="60" y="{y + 43}" font-size="25" font-weight="{700 if not r else 400}" '
               f'fill="{"#f2a33a" if not r else "#f4f1ea"}">uid {u}</text>')
    for i in range(COLS):
        n = grid[u, i]
        c = "#%02x%02x%02x" % tuple(int(255 * v) for v in colorsys.hls_to_rgb((n * 0.381) % 1, 0.72, 0.6))
        out.append(f'<rect x="{X + i * CW}" y="{y}" width="{CW - 6}" height="{CH - 10}" rx="8" fill="{c}"/>'
                   f'<text x="{X + i * CW + (CW - 6) / 2}" y="{y + 42}" font-size="27" font-weight="700" '
                   f'text-anchor="middle" fill="#0f1b2d">{n + 1}</text>')
out.append(f'<text x="60" y="676" font-size="21" fill="#b9c4d4">Bittensor mainnet, blocks {blocks[0]:,} to {blocks[-1]:,}. '
           'Evidence of a delay, not proof of copying.</text></svg>')
(ROOT / "docs" / f"sn{netuid}-timeline.svg").write_text("\n".join(out))
for u in uids:
    print(u, [grid[u, i] + 1 for i in range(COLS)])
