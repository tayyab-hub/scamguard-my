# List the rows whose category changes between the baseline and a candidate (for inspection of
# what a candidate does; v3/v4 rows are listed as diagnostics only).

from __future__ import annotations

import sys

import mexp as M
from evaluate_candidates import build_candidates, load


def main() -> None:
    sets = load()
    cands, _ = build_candidates(sets)
    base_sets, _, _, _ = cands["baseline"]
    for name in sys.argv[1:]:
        s, patches, post, notes = cands[name]
        print(f"\n##### {name}: {notes}")
        for set_name in ("dev", "test", "v2", "v3", "v4"):
            rows, cls, emb = base_sets[set_name]
            base = M.run_all(rows, cls, emb)
            r2, c2, e2 = s[set_name]
            cand = M.run_all(r2, c2, e2, patches, post)
            for row, b, c in zip(rows, base, cand, strict=True):
                if b.level != c.level:
                    print(
                        f"  {set_name} {row.get('id', row['origin'])} {row['label'][:3]} "
                        f"{b.level}->{c.level} {b.reason}->{c.reason} {c.categories} | {row['text'][:120]}"
                    )


if __name__ == "__main__":
    main()
