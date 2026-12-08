# a3dp-450 machine overlay

Deployable config for the A3DP 450 build (CoreXY, 450 × 450 bed, same toolhead and
Z travel as the Rift 525). First boot selects it by hostname (`a3dp450*`,
`a3dp-450*`, `*450*`) or by `A3DP_MACHINE=a3dp-450` in
`/boot/firmware/a3dp-machine.conf`.

This tree is `machines/rift-525/` with **every 525 coordinate replaced by its
derived 450 value**. The derivation, the coordinate space of each option and the
list of values that must still be measured on the physical machine live in
**[MAPPING.md](MAPPING.md)** — read it before editing any number here.
Commissioning steps (endstop press test, plate origin, probe calibration, QGL/mesh
with the evidence each step must produce): **[COMMISSIONING.md](COMMISSIONING.md)**.
Cartographer install/plugin-pin trap and the scan/touch calibration path:
**[CARTOGRAPHER.md](CARTOGRAPHER.md)**.

Layout is unchanged from the parent overlay (include-based since 2026-11-15):

- `config/printer.cfg` — thin manifest: includes + MCU identity
- `config/heaters.cfg`, `motion.cfg`, `sensors.cfg`, `fans.cfg` — sections
- `config/macros/` — variables, compat, bed-gate, mcu-flasher, a3dp-remote
- `config/eddyprobe.cfg` — Cartographer probe + QGL + bed_mesh + safe Z
- `config/euclid.cfg` — dormant Euclid dock config (rescaled, not included by printer.cfg)
- `geometry.conf` — bed size, read by `tests/test_profile_coordinates.py`

Differences from rift-525 beyond the numbers:

- `motion.cfg`: `position_endstop`/`position_max` = 450 with the measurement
  caveat inline. **Do not ship a value you have not measured on a built unit.**
- `printer.cfg`: the reference unit's SAVE_CONFIG `[bed_mesh default]` (525
  extent) is removed — a saved mesh describes one plate and cannot be rescaled.
  Heater/extruder PID, cartographer models and input shaper are still inherited
  as family defaults; recalibrate them on the unit.
- Probe offsets are **unchanged** (`x_offset 35`, `y_offset 0`) — same toolhead.

Provenance: rift-525 overlay → coordinate mapping derived 2026-12-08 for Rob's
prep of the Brent 450 unit (Pi 192.168.50.92). Faulty regions are proportional
scalings, not measurements; see MAPPING.md §"What is derived vs. what must be
measured".
