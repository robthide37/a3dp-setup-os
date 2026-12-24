# Cartographer on the A3DP 450 — install, calibration path, offsets

Applies to `machines/a3dp-450`. The probe is the same Cartographer + toolhead as
the Rift, so **probe offsets do not change**: `x_offset 35`, `y_offset 0`
(`config/eddyprobe.cfg`). `z_offset` and the scan/touch models are per-probe and
come from calibration, never from a sibling unit.

## 1. The host-side trap: plugin version, not config

Evidence collected on the 450 unit (`.92`, Kalico `v2026.11.00-30-g991e1823`),
2026-12-08:

```
$ /home/pi/klippy-env/bin/pip show cartographer3d-plugin | head -2
Name: cartographer3d-plugin
Version: 1.10.1                       # <- PyPI build
```

Parsing this profile against that plugin fails **at connect**, not at config
parse — `[axis_twist_compensation]` is enabled in `config/sensors.cfg` and the
PyPI 1.10.1 adapter reads `AxisTwistCompensation.horizontal_move_z`, which Kalico
`991e1823` removed when it moved ATC to the mesh model:

```
File ".../cartographer/adapters/klipper_like/axis_twist_compensation.py", line 30, in __init__
    self.move_height: float = self.compensation.horizontal_move_z
AttributeError: 'AxisTwistCompensation' object has no attribute 'horizontal_move_z'
```

Reproduced in a parse sandbox on the unit (config parsed, all objects loaded,
`[cartographer] Loaded Cartographer3D Plugin version 1.10.1 using KalicoAdapters`,
then the traceback above). This is the defect fixed in image v0.1.4: the image
installs the plugin from **git `be45bdd`** (`= 1.10.1 + 2 commits`, the tree the
live Rift runs as `1.10.1.post2`) instead of PyPI. Verified on the same unit the
same day, without touching its live venv (plugin installed to a scratch dir and
put first on `PYTHONPATH`):

```
[cartographer] Loaded Cartographer3D Plugin version 1.11.0b1 using KalicoAdapters
horizontal_move_z = 10      # quad_gantry_level
horizontal_move_z = 3       # bed_mesh
horizontal_move_z = 5       # axis_twist_compensation  <- this line is the fix
```

i.e. the **a3dp-450 profile, ATC enabled, loads clean on `be45bdd`** and fails only
on PyPI 1.10.1. The current `.92` card is v0.1.0-era, so **before a probe is
plugged into `.92`, bump the plugin**:

```
git clone https://github.com/Cartographer3D/cartographer3d-plugin.git /home/pi/cartographer3d-plugin
git -C /home/pi/cartographer3d-plugin checkout --detach be45bdd
/home/pi/klippy-env/bin/pip install /home/pi/cartographer3d-plugin scipy
printf 'from cartographer.extra import *\n' > /home/pi/klipper/klippy/plugins/cartographer.py
sudo systemctl restart klipper
```

Without that, the workaround on this unit is the commented-out
`#[axis_twist_compensation]` in its own `printer.cfg` — which also disables ATC.

## 2. Wiring section (already in the profile)

`config/eddyprobe.cfg`:

```ini
[mcu cartographer]
serial: /dev/serial/by-id/usb-Cartographer_614e_0D0010000643564738333920-if00
is_non_critical: True          # klippy reaches READY with the probe absent
```

`is_non_critical` is why the unit prints today with `[cartographer] MCU not
connected` instead of refusing to start. The serial is that of the Rift's probe;
**replace it with the 450's own by-id** (`ls /dev/serial/by-id/`) — a by-id path
from another probe is not a wiring guarantee. `[adxl345] cs_pin: cartographer:PA3`
is the V3 pin; V4 boards use `cartographer:PA0` (wrong choice = endless bootloop,
per the in-file comment).

## 3. Calibration path on Kalico v2026.11 + plugin 1.10.1(.post2)

Command surface verified against the installed plugin
(`site-packages/cartographer`, registration list):
`CARTOGRAPHER_SCAN_CALIBRATE`, `CARTOGRAPHER_TOUCH_CALIBRATE`,
`CARTOGRAPHER_SCAN_MODEL`, `CARTOGRAPHER_TOUCH_MODEL`,
`CARTOGRAPHER_CALIBRATE` / `CARTOGRAPHER_TOUCH_PROBE` / `CARTOGRAPHER_SCAN_PROBE`,
`CARTOGRAPHER_AXIS_TWIST_COMPENSATION`, `CARTOGRAPHER_CALIBRATE_TEMPERATURE` /
`CARTOGRAPHER_TEMPERATURE_CALIBRATE`, `CARTOGRAPHER_ESTIMATE_BACKLASH`,
`CARTOGRAPHER_QUERY`, `CARTOGRAPHER_STREAM`, `CARTOGRAPHER_SCAN_ACCURACY`,
`CARTOGRAPHER_TOUCH_ACCURACY`, `CARTOGRAPHER_ADC_SMOOTH_COUNT`,
`CARTOGRAPHER_SENSOR_FREQ_DIVISOR`.

Order for a fresh 450 (each step gated on the one before it):

1. **X/Y endstops must actually trigger first.** Nothing below can run until
   `G28 X` / `G28 Y` report a trigger (see MAPPING.md §measure). On `.92` as of
   2026-12-08 they do not.
2. `PROBE_SETUP` (macro in `eddyprobe.cfg`) → `G28 X Y` +
   `CARTOGRAPHER_SCAN_CALIBRATE` (the eddy/scan model, ~3 min, nozzle stays
   above the plate).
3. `BED_MESH_CALIBRATE` with the 450 bounds (`mesh_min 40,10`,
   `mesh_max 430,445`) → validates reach and coverage without touching the
   plate.
4. `PROBE_CALIBRATE` (macro) → `CARTOGRAPHER_TOUCH_CALIBRATE` (physical touch,
   sets `z_offset`). Requires `xyz` homed — i.e. step 1 done.
5. `SAVE_CONFIG` → writes `[cartographer scan_model default]`
   (`coefficients`, `domain`, `z_offset`, `reference_temperature`) and
   `[cartographer touch_model default]` (`threshold`, `speed`, `z_offset`); the
   450 profile ships the Rift's models as inherited defaults and they must be
   replaced per unit (they are per-probe, and `mcu_version = CARTOGRAPHER 5.1.0`
   in them pins the probe firmware that was used).
6. `CARTOGRAPHER_ESTIMATE_BACKLASH` → `[cartographer] z_backlash` in
   SAVE_CONFIG (the 450 profile ships the Rift's `0.01231`).
7. `CARTOGRAPHER_AXIS_TWIST_COMPENSATION` → 3×3 mesh `30,30 → 405,405`
   (`config/sensors.cfg`; needs `[axis_twist_compensation cartographer]`, which
   the profile carries). Produces `z_compensations` in SAVE_CONFIG.
8. Optional: `CARTOGRAPHER_CALIBRATE_TEMPERATURE` for coil-temperature
   compensation (`[temperature_sensor cartographer]` is already declared,
   min 5 / max 105 °C).

## 4. 450-specific values touched by the probe

| Item | Value | Why |
|---|---|---|
| `cartographer x_offset` / `y_offset` | `35` / `0` | same toolhead as the Rift — **not** rescaled |
| `mesh_min` / `mesh_max` | `40,10` / `430,445` (probe space) | plate 450, probe offset applied by Klipper; toolhead reaches 5,10 … 395,445. `mesh_min` 40 keeps the nozzle at X=+5 (Nov 27 nozzle-crash margin; 30,10 put it at −5) |
| QGL points | `80,80 / 80,375 / 375,375 / 375,80` (probe space) | 75 mm far inset preserved from the 525 build |
| ATC mesh | `30,30 → 405,405` | 45 mm far inset preserved |
| `zero_reference_position` | `260, 225` | bed centre in probe space (225 + 35) |
| faulty regions | 25 boxes, 0.85714 × the 525 grid | magnet footprint; **verify against the 450 plate** before trusting a mesh |

See `MAPPING.md` for the derivation of each row and for what still has to be
measured on the machine.
