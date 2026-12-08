# Commissioning runbook — A3DP 450 (do these in order, on the machine)

Nothing here is optional for a customer unit. Each step states the evidence that
proves it passed. Derived numbers are in `MAPPING.md`; probe specifics in
`CARTOGRAPHER.md`.

## 0. Preconditions

- `state: ready`, `print_stats.state: standby`, nobody printing.
- `/dev/serial/by-id/` shows `usb-a3dp_stm32f446xx_main-if00` +
  `usb-a3dp_g0b1xx_head0-if00` (and the Cartographer probe for steps 4+).
- Nobody else is cycling the machine (one command at a time, verify between
  commands).

## 1. Endstop press test — the gate everything else waits on

```
QUERY_ENDSTOPS            # carriage off both switches
# --> x:open  y:open        (z:TRIGGERED is expected: probe:z_virtual_endstop)
```
Press and hold the X switch by hand, `QUERY_ENDSTOPS` again → `x:TRIGGERED`.
Release → `x:open`. Repeat for Y (`y:TRIGGERED`).

If a pin never changes, stop: switch, wiring, or `endstop_pin` is wrong for this
frame. Pins in the profile are the Rift's (`!head0:PA5` X on the toolboard,
`PG6` Y on the main board) — a 450 frame may wire them differently. **Record
which pin moved.** On `.92` (2026-12-08) both stayed `open` and both homing
attempts ended in `No trigger on x/y after full movement`.

## 2. Home at low speed, then set the real endstop

With `homing_speed` temporarily 25 on both axes:

```
G28 X      # expect: carriage moves +X, switch clicks, position ~ position_endstop - 2 (retract)
G28 Y
```
Measure the physical trigger: with the carriage off the switch, jog slowly toward
it and note the position where `QUERY_ENDSTOPS` flips to `TRIGGERED`
(`FORCE_MOVE` or 1 mm jogs). That position **is** `position_endstop`.

Then in `config/motion.cfg` (and on the unit):

- `position_endstop` = the measured trigger
- `position_max` = endstop + 3 (X) / + 7 (Y) — the overtravel the Rift's identical
  carriage/switch proves out; do not exceed it
- `homing_speed` = 150 (X) / 200 (Y) — never leave the 25 mm/s test value
- `FIRMWARE_RESTART`, then `G28 X` and `G28 Y` again; both must complete without
  a trigger warning.

## 3. Plate origin (the assumption behind every bed-relative number)

Move the nozzle to `X0 Y0`, then to `X450 Y450`, with a light behind the plate:

```
G28 X Y
G1 X0 Y0 F3000
G1 X450 Y450 F3000
```
The nozzle must sit exactly over the front-left and back-right **bed corners**.
If the plate is inset by Δx/Δy, shift every bed-relative value in MAPPING.md by
the same Δ (mesh bounds, QGL points, ATC mesh, zero reference, faulty regions)
and re-run `tests/test_profile_coordinates.py`.

## 4. Cartographer: plugin first, then probe

1. Plugin must be the git pin, **not** PyPI 1.10.1 (crashes at connect with
   `[axis_twist_compensation]` — see CARTOGRAPHER.md §1).
2. Replace `[mcu cartographer] serial:` with the unit's own by-id.
3. `FIRMWARE_RESTART`; klippy must log
   `[cartographer] Loaded Cartographer3D Plugin version 1.10.1 …` and, once the
   probe enumerates, no `MCU not connected` warning.
4. `PROBE_SETUP` → `G28 X Y` + `CARTOGRAPHER_SCAN_CALIBRATE`.
5. `PROBE_CALIBRATE` → `CARTOGRAPHER_TOUCH_CALIBRATE` (physical touch).
6. `SAVE_CONFIG`; verify `[cartographer scan_model default]` /
   `[cartographer touch_model default]` now carry this probe's numbers, not the
   Rift's inherited defaults.
7. `CARTOGRAPHER_ESTIMATE_BACKLASH`, `CARTOGRAPHER_AXIS_TWIST_COMPENSATION`.

## 5. QGL + bed mesh on the corrected numbers

```
QUAD_GANTRY_LEVEL     # 4 points, retries 5, tolerance 0.012
BED_MESH_CALIBRATE    # 100x100 over 30,10 -> 430,445 (probe space)
```
Evidence to paste into the task card: the QGL result line (per-corner offsets and
retry count), the mesh min/max/range, and a screenshot/JSON of the mesh. Any
`Move out of range` means a coordinate from another build size is still in the
config — run `tests/test_profile_coordinates.py` before touching the machine
again.

Mesh sanity pass (magnet boxes): open the mesh in Mainsail and look at the
substituted points. Every faulty region must sit on a magnet pocket of the 450
plate. Spots that interpolate over clean plate = delete that
`faulty_region_N_*` pair.

## 6. Record

Update the task card with: measured `position_endstop` X/Y, plate origin Δ,
plugin commit, probe by-id, scan/touch calibration values, QGL result, mesh
range, and any faulty region dropped.
