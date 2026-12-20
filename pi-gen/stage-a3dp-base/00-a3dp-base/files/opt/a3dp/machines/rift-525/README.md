# rift-525 machine overlay

Deployable config for fresh flashes (a3dp-image). Since 2026-11-15 (t_a0980f4a)
this uses the include-based layout: thin `config/printer.cfg` manifest +
`heaters.cfg`/`motion.cfg`/`sensors.cfg`/`fans.cfg` + `macros/`.

The full file map and edit rules live in the printer-hardware repo:
`configs/rift/README.md`. This tree is byte-identical to that repo tree except:

- `[include macros/a3dp-remote.cfg]` in printer.cfg (remote-access macros,
  overlay-only; backed by gcode_shell_command sections in a3dp-remote.cfg)
- printer.cfg carries the reference unit's SAVE_CONFIG block as family
  defaults for first boot (live machines keep their own machine-specific tail)
- `[mcu]` stays USB serial reference (`usb-a3dp_stm32f446xx_main-if00` /
  `usb-a3dp_stm32g0b1xx_head0-if00`); live .219 is CAN (`canbus_uuid` is
  board-specific, never ship it)
- `heaters.cfg` uses `control: watermark` on `heater_bed` — correct for a fresh
  uncalibrated unit; live .219 runs its (`pid`) calibration
- `macros/bed-gate.cfg` carries the a3dp-setup-os v0.1.4 WHO-mandatory +
  pause-prompt lineage (live .219 carries the separate t_5ae80426 block-UX
  stream — left to the bed-gate owner)
- `eddyprobe.cfg` keeps the fresh-unit `[safe_z_home] home_xy_position 262.5, 467.5`
  and `[quad_gantry_level] points 80,80 / 80,450 / 450,450 / 450,80`. Live .219
  carries TEMP 00033B-recovery values (`home_xy_position 450,515`, QGL
  `80,10 / 80,515 / 450,515 / 450,10`) that must NOT ship to fresh units.
  `bed_mesh mesh_min 40,10` matches live: the Nov 27 nozzle-crash margin
  (probe `x_offset` 35; `mesh_min 30` put the nozzle at −5)

Live drift fixes synced into this overlay 2026-12-20 (t_094d839c, from live
.219 / printer-hardware `configs/rift` @ `12a1860`):
`webui_macros.cfg` (`SAVE/RESTORE_GCODE_STATE NAME=PAUSE_STATE` casing,
`G90` else-branch in the PAUSE park block, stale-pause `CLEAR_PAUSE` +
defensive `G90` at PRINT_START top) and `macros/compat.cfg`
(M190/M109 `TEMPERATURE_WAIT` MINIMUM-only — `MAXIMUM={s+1}` hung cool-down
waits whenever the heater was already above target).
