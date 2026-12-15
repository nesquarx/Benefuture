"""Generate LI.80 (`seriation_v1`) pinned layout and `seriation_v0 -> seriation_v1` migration record."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lifeimage import layout_migration as lm  # noqa: E402
from lifeimage.render import basemap as bmod  # noqa: E402


def main():
    src = ROOT / "data/coarse/layout_seriation_v0.json"
    v0 = json.loads(src.read_text(encoding="utf-8"))
    angles_v1 = {i: round((ang + 180.0) % 360.0, 4) for i, ang in sorted(v0["angles"].items())}
    order_v0 = list(v0["order"])
    start_idx = min(range(len(order_v0)), key=lambda k: (angles_v1[order_v0[k]], k))
    order_v1 = order_v0[start_idx:] + order_v0[:start_idx]

    out_layout = ROOT / "data/coarse/layout_seriation_v1.json"
    payload = {
        "orientation": "v1",
        "ruling": "LI.80",
        "source": "180-degree rotation of layout_seriation_v0.json (North=personal, South=public/global, East=abstract, West=tangible)",
        "order": order_v1,
        "angles": angles_v1,
    }
    out_layout.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    bm_v0 = bmod.build_v0(root=ROOT, layout="seriation_v0", log=[])
    bm_v1 = bmod.build_v1(root=ROOT, layout="seriation_v1", log=[])
    rec = lm.migration(bm_v0, bm_v1, ruling="LI.80")
    out_mig = ROOT / "data/coarse/layout_migration_seriation_v1.json"
    lm.write(rec, out_mig)

    print(
        json.dumps(
            {
                "layout": str(out_layout.relative_to(ROOT)),
                "migration": str(out_mig.relative_to(ROOT)),
                "fields": len(order_v1),
                "mean_shift": rec["stats"]["field"]["mean"],
                "max_shift": rec["stats"]["field"]["max"],
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
