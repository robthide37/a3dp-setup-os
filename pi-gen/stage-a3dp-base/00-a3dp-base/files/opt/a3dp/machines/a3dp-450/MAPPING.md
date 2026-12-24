# a3dp-450 — 525 → 450 coordinate mapping (derivation, not eyeballing)

Parent overlay: `machines/rift-525/` (live-verified a3dp525 tree). Geometry change
(stated by Rob, 2026-12-08): **same Z travel, same toolhead, X/Y build = 450 mm**.
Probe offsets are therefore unchanged (`cartographer x_offset 35`, `y_offset 0`).

Bed reference for both machines: **nozzle (0,0) = bed front-left corner**, bed
size = the profile's `geometry.conf`. For rift-525 this is corroborated inside the
config itself, not assumed: `euclid.cfg variable_position_center [262.5, 262.5]`
= 525/2, and the QGL points are symmetric about 265 (bed centre 262.5).

## Coordinate space of each option (verified against the shipped host build)

Kalico `v2026.11.00-30-g991e1823` source on the unit:

| Option | Space | Evidence |
|---|---|---|
| `quad_gantry_level points`, `bed_mesh mesh_min/mesh_max/faulty_region_*`, `axis_twist_compensation mesh_min/mesh_max`, `zero_reference_position` | **probe** coords — toolhead = point − offset | `klippy/extras/probe.py:1187` (`nextpos[0] -= self.probe_offsets[0]`), `bed_mesh.py:650` compares `zero_reference_position` against `mesh_min/max` |
| `resonance_tester probe_points`, `safe_z_home home_xy_position`, `gantry_corners` | **toolhead** coords | `resonance_tester.py:398` (`toolhead.manual_move(point, ...)`) |
| `[include]` duplicates | merge, **last include wins** | `klippy/configfile.py:568` (`strict=False`) |

Consequence worth knowing: `printer.cfg` includes `eddyprobe.cfg` (line 93) and
`sensors.cfg` (line 112), and both define `[resonance_tester]`. The **effective**
resonance point is therefore `sensors.cfg`'s single point, not eddyprobe's 4-point
list. Both were rescaled so they agree either way.

## Reference numbers (rift-525) and the rule used for each

| Value | rift-525 | Rule | a3dp-450 |
|---|---|---|---|
| bed plate | 525 × 525 | given | **450 × 450** |
| `stepper_x position_endstop` | 532 | physical switch — **must be measured on the unit**; shipped as the geometry value | **450** |
| `stepper_x position_max` | 535 (= endstop + 3) | same switch/carriage ⇒ Rift-proven +3 mm overtravel is available, but conservative until measured | **450** (→ 453 after the switch is measured, if the measured trigger is 450) |
| `stepper_x position_min` | −5 | frame feature, unchanged by build size | −5 |
| `stepper_y position_endstop` | 519 | physical switch — measured on the unit | **450** |
| `stepper_y position_max` | 526 (= endstop + 7) | Rift-proven +7 mm overtravel | **450** (→ 457 after measurement) |
| `stepper_y position_min` | −40 | frame feature | −40 |
| `homing_speed` X / Y | 150 / 200 | unchanged hardware | 150 / 200 |
| `safe_z_home home_xy_position` | 262.5, 467.5 | X = bed centre; Y = 57.5 mm in from the back edge (Z homes on a back strip) | **225, 400** (bed centre X, 50 mm in from the back edge) |
| `quad_gantry_level points` | 80,80 / 80,450 / 450,450 / 450,80 (probe) | preserve the bed-edge insets: near 80, far 525−450 = 75 ⇒ 450−75 = 375 | **80,80 / 80,375 / 375,375 / 375,80** (toolhead 45,80 … 340,375) |
| `quad_gantry_level gantry_corners` | −68,−16 → 568,555 | min side is frame-absolute (unchanged); max side = travel_max + the same belt overhang (X 535+33, Y 526+29) | **−68,−16 → 483,479** |
| `bed_mesh mesh_min` | 40,10 | near X is a nozzle margin, not the axis limit: the nozzle must stay on the plate. Probe 40 − `x_offset` 35 ⇒ toolhead X=+5; the old 30,10 ran the nozzle at −5 = `position_min` (the Nov 27 rift nozzle-crash fix, live on .219). Near Y = 10 mm bed inset | **40,10** (toolhead 5,10) |
| `bed_mesh mesh_max` | 505,520 | far inset preserved: X 525−20 ⇒ 450−20 = 430; Y 525−5 ⇒ 450−5 = 445 | **430,445** (toolhead 395,445) |
| `bed_mesh zero_reference_position` | 212.5, 212.5 | **probe**-space bed centre = bed centre + x_offset: (225+35, 225) | **260, 225** |
| `faulty_region_1..25` | 5×5 grid, X 15/120/240/360/480, Y 5/120/240/360/480, boxes 40×50 | proportional scale ×450/525 = 0.85714 (grid is the 25-magnet magbed footprint) | **X 12.9/102.9/205.7/308.6/411.4, Y 4.3/102.9/205.7/308.6/411.4, boxes 34.3×42.9** |
| `axis_twist_compensation mesh_min/mesh_max` | 30,30 → 480,480 | near inset 30 kept; far inset 525−480 = 45 ⇒ 450−45 | **30,30 → 405,405** |
| `resonance_tester probe_points` (sensors.cfg, effective) | 212.5,212.5,40 | toolhead space, bed centre | **225,225,40** |
| `resonance_tester probe_points` (eddyprobe.cfg) | 212.5,212.5,20 / 300,150,40 / 50,50,60 / 450,450,80 | centre → bed centre; in-bed points kept; 450,450 → 375,375 (same 75 mm far inset as QGL) | **225,225,20 / 300,150,40 / 50,50,60 / 375,375,80** |
| `euclid dock / exit` | 531 / 531 | dock is frame-mounted at the X travel end: travel_max − 4 | **446** |
| `euclid side` | 500 | travel_max − 35 | **415** |
| `euclid preflight` | 450,100 (overwritten at runtime to dock−150, dock+150) | dock_x − 150, dock_y + 150 | **296,120** |
| `euclid center` | 262.5,262.5 | bed centre | **225,225** |
| `euclid` post-`G28 X` retract move | `G0 X490` | travel_max − 45 | **`G0 X405`** |
| `euclid.cfg [bed_mesh]` (shipped, **not** included by printer.cfg) | 30,5 → 505,520 + 5×5 faulty grid at 15/134/253/371/490 (20×20 boxes) | same mesh rule / same proportional grid scale | **30,5 → 430,445**, grid ×0.85714 |
| `save_variables.cfg dock_x` | 531 | saved variable wins over the macro default at runtime (`EuclidProbe` reads `svv.dock_x`) | **446** |
| `START_PRINT` prime path (webui_macros) | `X534` → `Y-38` → `X510` → `X237 Y100` | X534 = travel_max − 1; Y−38 = Ymin + 2 (unchanged); X510 = travel_max − 25; X237 = bed centre − 25 | **`X449` → `Y-38` → `X425` → `X200 Y100`** |
| `PAUSE` park, `LINE_PURGE`, `PRINT_END`, timelapse | derived at runtime from `axis_maximum`, or fixed points < 450 (purge_x 20 + 120, X0/Y0, X5/Y5) | already geometry-independent | unchanged |
| SAVE_CONFIG `[bed_mesh default]` | 525 extent (min 30, max 505,520) | a saved mesh cannot be rescaled — it describes a different plate | **removed** from the shipped profile (unit must mesh its own bed) |
| SAVE_CONFIG `[heater_bed]` PID, `[extruder]` mpc, `[cartographer]` models, `[input_shaper]` | reference unit | inherited family defaults (unchanged by geometry) | kept — recalibrate per unit |

## What is derived vs. what must be measured on the physical unit

Derived (above, from the parent config + the stated geometry change): every
coordinate except the three physical switch positions.
`tests/test_profile_coordinates.py` also audits files that ship but are **not**
reachable through `printer.cfg` includes — that is how the dormant
`euclid.cfg [bed_mesh]` (a full 525 mesh) was found after the first pass: a
dormant file is a landmine, not a harmless leftover.

**Must be measured on the unit before the first QGL/mesh** (recorded in the task
card when the unit is commissioned):

1. `position_endstop` X and Y — press test: `QUERY_ENDSTOPS` must read `open`
   with the carriage off the switch and `TRIGGERED` when the switch is pressed,
   then home at 25 mm/s and compare the reported position with the measured
   trigger offset. Set `position_endstop` to the trigger, then `position_max`
   to endstop + 3 (X) / + 7 (Y) once the trigger is confirmed.
2. Bed origin — the derivation assumes nozzle (0,0) = bed front-left corner
   (true for rift-525). Confirm at the four bed corners; if the 450 plate is
   inset by Δx/Δy, shift every bed-relative number in the table by the same Δ.
3. Faulty-region grid — proportional scaling assumes the 450 plate carries the
   same 25-magnet footprint layout as the 525 plate. Wrong boxes silently
   replace real probe readings with interpolation, so check the first mesh
   against the plate: probe marks inside a box that does NOT sit on a magnet
   pocket ⇒ drop that region.
