"""Create dummy test photos (shapes + colours, no real people).

Run:  .\\.venv\\Scripts\\python scripts\\make_sample_photos.py [out_dir] [count]
Default output: data/temp/samples/
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from pn_studio.devtools.samples import make_sample_photos  # noqa: E402

if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "temp" / "samples"
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    for p in make_sample_photos(out, count):
        print(p)
