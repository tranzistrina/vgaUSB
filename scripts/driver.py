"""Prepare the pinned driver locally. Upstream files stay outside Git."""

import subprocess
from pathlib import Path

src = Path(".refs/espvgax2")
commit = "f70aac3e02cb88015be7077fa6debd3e128d0e4f"
assert (
    subprocess.check_output(["git", "-C", src, "rev-parse", "HEAD"], text=True).strip()
    == commit
)
s = subprocess.check_output(["git", "-C", src, "show", "HEAD:ESPVGAX2.cpp"], text=True)
a = s.index("void " + "\n#if F_CPU")
b = s.index("vga_handler()", a)
s = s[:a] + """volatile uint32_t scans=0;
void IRAM_ATTR
""" + s[b:]
s = s.replace("case 525:", "case 525: ++scans;")
(src / "ESPVGAX2.cpp").write_text(s)
