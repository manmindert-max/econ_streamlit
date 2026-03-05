from __future__ import annotations

from pathlib import Path

from econ_engine import EconInputs
from econ_workbook import build_matching_workbook_bytes


def main() -> int:
    inputs = EconInputs()
    out = Path("econ_projection_generated.xlsx")
    out.write_bytes(build_matching_workbook_bytes(inputs))
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

