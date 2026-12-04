# lifeimage-playground (LI3)

Status: DONE 2026-12-03 (branch `wip/li-housekeeping-lowlift-playground`, off `claude/inspiring-cannon-uxvdxq`)

## Goal and acceptance
Local interactive playground for Life Image (`lifeImage/lifeimage/render/playground.py`, `lifeImage/tools/playground.py`, `lifeImage/tests/test_playground.py`):
- Serves the zoomable, inspectable circular basemap (`seriation_v0` default and `axes_v0`, MVT tiles in PMTiles v3 over HTTP Range `206 Partial Content`), with toggleable Basemap Grid outlines so the bare basemap is visible and clickable with zero patches.
- Composes live overlay patches (40 synthetic personas, 6 organisations, 10 public figures, 9 curated credential/milestone presets, 2,007 Wave-1 catalogue events, custom domain patches, and raw JSON evidence-row patches) in both Overlay (re-saturated additive sum) and Compare (`A`, `B`, `Overlap`, `Only A`, `Only B`) modes.
- Right-hand Domain Inspector shows domain metadata, clickable parent/child fly-to links, numeric RGB/saturation/grain bars, and contributing evidence rows tagged by patch.

## Launch
```bash
cd /Users/arko.sen/Desktop/BfTest/Benefuture-lifeimage/lifeImage
/Users/arko.sen/Desktop/BfTest/.venv-lifeimage/bin/python tools/playground.py --port 8765
```
