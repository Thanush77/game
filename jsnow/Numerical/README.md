# JSNOW numerical experiment

Read [the engineering report](../../Docs/JSNOW-NUMERICAL.md). This native Swift
component follows the creator's JS Snow coding/test PDF: a numerical world,
CPU software rasterizer, original interactive scene and reproducible measurement.
It runs on physical CPU hardware. It is not GTA compatibility or AAA/120FPS/
phone-load/thermal qualification. Telegram is optional storage/transport.

From the repository root:

```sh
python3 Scripts/build_jsnow_numerical.py --benchmark --compare-direct-shading \
  --interactive-self-test --output Reports/local/jsnow-numerical-20261108/build-NEXT
```

The output contains a standalone Mac developer scene, ASan checks, raw JSON/CSV,
reference/output PNGs and an ARM64 iOS core object. No installation, account
connection, game data change or paid/external resource is performed.
