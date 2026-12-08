#!/usr/bin/env python3
"""Geometry lint for every machine profile in the image.

The v0.1.x defect this pins (t_a4eedc2f): the image shipped only a rift-525
profile, so a 450 mm build inherited 525 mm probe/QGL/mesh coordinates and every
QGL/mesh run errored out-of-range on the real machine. Coordinates were only
ever checked by running the printer.

What it checks, per profile with `geometry.conf` (bed_x/bed_y, nozzle origin =
bed front-left corner):

  * stepper_x/y `position_endstop` <= `position_max`, and both inside the frame's
    stated build size (endstop may not sit more than 100 mm past the bed edge);
  * probe-space options (`bed_mesh`, `quad_gantry_level points`,
    `axis_twist_compensation`, `zero_reference_position`, `faulty_region_*`):
    the PROBE must be over the plate (0..bed) and the TOOLHEAD
    (point - probe offset) must be inside position_min..position_max;
  * toolhead-space options (`resonance_tester probe_points`,
    `safe_z_home home_xy_position`): inside position_min..position_max and, for
    resonance points, inside the plate;
  * includes are resolved in order and later includes win, matching Kalico's
    configparser (`strict=False`, klippy/configfile.py:568) — so sensors.cfg's
    `[resonance_tester]` correctly overrides eddyprobe.cfg's.

Run: python3 tests/test_profile_coordinates.py
"""
import glob
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# A probe point closer than this to the plate edge is treated as a defect: the
# eddy coil needs plate under it. The tightest inset any shipped profile uses is
# the 5 mm back-edge inset of the rift-525 bed_mesh.
MIN_EDGE_INSET = 5.0

MACHINES = os.environ.get("A3DP_MACHINES_DIR") or os.path.join(
    REPO, "pi-gen", "stage-a3dp-base", "00-a3dp-base",
    "files", "opt", "a3dp", "machines")


# ----------------------------------------------------------------- config parse
def _read(path, seen=None):
    """Return [(section, key, value)] in final-effective order (later wins)."""
    seen = seen if seen is not None else []
    lines = []
    section = None
    pending = None
    with open(path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.rstrip("\n")
            if line.startswith("#*#") or line.lstrip().startswith("#"):
                continue
            stripped = line.split("#", 1)[0].rstrip()
            if not stripped.strip():
                continue
            if stripped.startswith("[include") and stripped.endswith("]"):
                inc = stripped[len("[include"):-1].strip()
                target = os.path.join(os.path.dirname(path), inc)
                if os.path.exists(target):
                    lines.extend(_read(target, seen + [path]))
                continue
            if stripped.startswith("[") and stripped.endswith("]"):
                section = stripped[1:-1].strip()
                pending = None
                continue
            indent = len(line) - len(line.lstrip())
            if ":" in stripped:
                k, v = stripped.split(":", 1)
            elif "=" in stripped:
                k, v = stripped.split("=", 1)
            else:
                # bare continuation line of a multi-line list (e.g. QGL points)
                if indent and pending is not None and lines:
                    lines[-1] = (lines[-1][0], pending,
                                 lines[-1][2] + "|" + stripped.strip())
                continue
            k = k.strip()
            v = v.strip()
            if indent and pending is not None and section and k.replace(".", "").replace("-", "").isdigit():
                # continuation line of a multi-line list (e.g. probe_points)
                lines[-1] = (section, pending, lines[-1][2] + "|" + k + (":" + v if v else ""))
                continue
            if not v:
                pending = k
                lines.append((section, k, ""))
                continue
            pending = None
            lines.append((section, k, v))
    return lines


def _sections(lines):
    secs = {}
    for sec, k, v in lines:
        secs.setdefault(sec, {})[k] = v
    return secs


def _pairs(v):
    out = []
    for chunk in v.split("|"):
        parts = [p.strip() for p in chunk.replace(",", " ").split()]
        parts = [p for p in parts if p]
        nums = []
        ok = True
        for p in parts:
            try:
                nums.append(float(p))
            except ValueError:
                ok = False
                break
        if ok and nums:
            out.append(nums)
    return out


def _floats(v):
    v = v.split("|")[0].strip()
    try:
        return [float(p.strip()) for p in v.replace(",", " ").split() if p.strip()]
    except ValueError:
        return []


def load_profile(pdir):
    cfg = os.path.join(pdir, "config", "printer.cfg")
    geo = {}
    for line in open(os.path.join(pdir, "geometry.conf"), encoding="utf-8"):
        line = line.split("#", 1)[0].strip()
        if "=" in line:
            k, v = line.split("=", 1)
            geo[k.strip()] = float(v.strip())
    return _sections(_read(cfg)), geo


# ------------------------------------------------------------------------ checks
class Fail(Exception):
    pass


def check_profile(name, pdir):
    secs, geo = load_profile(pdir)
    bed_x, bed_y = geo["bed_x"], geo["bed_y"]
    problems = []

    def need(sec, key):
        if sec in secs and key in secs[sec]:
            return secs[sec][key]
        raise Fail("%s: missing [%s] %s" % (name, sec, key))

    def axis(ax):
        s = "stepper_%s" % ax
        endstop = _floats(need(s, "position_endstop"))
        pmax = _floats(need(s, "position_max"))
        pmin = _floats(need(s, "position_min") or "-40")
        if not endstop or not pmax:
            raise Fail("%s: [%s] position_endstop/position_max not numeric" % (name, s))
        endstop, pmax, pmin = endstop[0], pmax[0], pmin[0]
        bed = bed_x if ax == "x" else bed_y
        if endstop > pmax:
            problems.append("%s: stepper_%s position_endstop %.1f > position_max %.1f"
                            % (name, ax, endstop, pmax))
        if abs(endstop - bed) > 100:
            problems.append("%s: stepper_%s position_endstop %.1f is >100 mm from the "
                            "%.0f mm bed edge — profile geometry mismatch?"
                            % (name, ax, endstop, bed))
        return pmin, pmax

    xmin, xmax = axis("x")
    ymin, ymax = axis("y")

    off = [0.0, 0.0]
    for sec in ("cartographer", "probe"):
        if sec in secs:
            if "x_offset" in secs[sec]:
                off[0] = _floats(secs[sec]["x_offset"])[0]
            if "y_offset" in secs[sec]:
                off[1] = _floats(secs[sec]["y_offset"])[0]
            break

    def check_probe_space(label, x, y):
        tx, ty = x - off[0], y - off[1]
        if not (0.0 <= x <= bed_x and 0.0 <= y <= bed_y):
            problems.append("%s: %s probe (%.1f,%.1f) is off the %.0fx%.0f plate"
                            % (name, label, x, y, bed_x, bed_y))
        elif (x < MIN_EDGE_INSET or y < MIN_EDGE_INSET
              or x > bed_x - MIN_EDGE_INSET or y > bed_y - MIN_EDGE_INSET):
            problems.append("%s: %s probe (%.1f,%.1f) sits on the plate edge "
                            "(< %.0f mm inset) — recycled numbers from a larger build?"
                            % (name, label, x, y, MIN_EDGE_INSET))
        if not (xmin <= tx <= xmax and ymin <= ty <= ymax):
            problems.append("%s: %s toolhead (%.1f,%.1f) = probe - offset outside travel "
                            "x[%.1f,%.1f] y[%.1f,%.1f]"
                            % (name, label, tx, ty, xmin, xmax, ymin, ymax))

    # bed_mesh
    if "bed_mesh" in secs:
        bm = secs["bed_mesh"]
        mn = _floats(bm["mesh_min"]) if "mesh_min" in bm else None
        mx = _floats(bm["mesh_max"]) if "mesh_max" in bm else None
        if mn and mx:
            if mx[0] <= mn[0] or mx[1] <= mn[1]:
                problems.append("%s: bed_mesh mesh_max <= mesh_min" % name)
            check_probe_space("bed_mesh min", mn[0], mn[1])
            check_probe_space("bed_mesh max", mx[0], mx[1])
        if "zero_reference_position" in bm and mn and mx:
            zr = _floats(bm["zero_reference_position"])
            if zr:
                if not (mn[0] <= zr[0] <= mx[0] and mn[1] <= zr[1] <= mx[1]):
                    problems.append("%s: zero_reference_position (%.1f,%.1f) outside the mesh"
                                    % (name, zr[0], zr[1]))
                check_probe_space("zero_reference_position", zr[0], zr[1])
        i = 1
        while ("faulty_region_%d_min" % i) in bm:
            a = _floats(bm["faulty_region_%d_min" % i])
            b = _floats(bm["faulty_region_%d_max" % i])
            if not a or not b:
                problems.append("%s: faulty_region_%d unparsable" % (name, i))
                break
            if b[0] <= a[0] or b[1] <= a[1]:
                problems.append("%s: faulty_region_%d max <= min" % (name, i))
            if not (a[0] >= 0 and a[1] >= 0):
                problems.append("%s: faulty_region_%d starts off the plate (%.1f,%.1f)"
                                % (name, i, a[0], a[1]))
            i += 1

    # quad_gantry_level
    if "quad_gantry_level" in secs:
        q = secs["quad_gantry_level"]
        if "points" in q:
            pts = _pairs(q["points"])
            if len(pts) != 4:
                problems.append("%s: quad_gantry_level needs 4 points, parsed %d"
                                % (name, len(pts)))
            for p in pts:
                if len(p) >= 2:
                    check_probe_space("qgl point", p[0], p[1])

    # axis_twist_compensation
    if "axis_twist_compensation" in secs:
        atc = secs["axis_twist_compensation"]
        mn = _floats(atc.get("mesh_min", ""))
        mx = _floats(atc.get("mesh_max", ""))
        if mn and mx:
            check_probe_space("axis_twist_compensation min", mn[0], mn[1])
            check_probe_space("axis_twist_compensation max", mx[0], mx[1])

    # resonance_tester (toolhead space)
    if "resonance_tester" in secs and "probe_points" in secs["resonance_tester"]:
        for p in _pairs(secs["resonance_tester"]["probe_points"]):
            if len(p) < 2:
                continue
            if not (xmin <= p[0] <= xmax and ymin <= p[1] <= ymax):
                problems.append("%s: resonance point (%.1f,%.1f) outside travel" % (name, p[0], p[1]))
            if not (0.0 <= p[0] <= bed_x and 0.0 <= p[1] <= bed_y):
                problems.append("%s: resonance point (%.1f,%.1f) off the plate" % (name, p[0], p[1]))
            elif (p[0] > bed_x - MIN_EDGE_INSET or p[1] > bed_y - MIN_EDGE_INSET):
                problems.append("%s: resonance point (%.1f,%.1f) on the plate edge — "
                                "recycled numbers from a larger build?" % (name, p[0], p[1]))

    # safe_z_home (toolhead space)
    if "safe_z_home" in secs and "home_xy_position" in secs["safe_z_home"]:
        p = _floats(secs["safe_z_home"]["home_xy_position"])
        if p:
            if not (xmin <= p[0] <= xmax and ymin <= p[1] <= ymax):
                problems.append("%s: safe_z_home (%.1f,%.1f) outside travel" % (name, p[0], p[1]))
            if not (0.0 <= p[0] <= bed_x and 0.0 <= p[1] <= bed_y):
                problems.append("%s: safe_z_home (%.1f,%.1f) off the plate" % (name, p[0], p[1]))

    audit_orphan_files(name, pdir, off, (xmin, xmax, ymin, ymax),
                       bed_x, bed_y, problems)

    return problems, off


def _reachable(cfg):
    """Files reachable from printer.cfg through [include] (paths relative to their own dir)."""
    seen, todo = set(), [cfg]
    while todo:
        f = todo.pop()
        if f in seen or not os.path.exists(f):
            continue
        seen.add(f)
        for line in open(f, encoding="utf-8", errors="replace"):
            line = line.split("#", 1)[0].strip()
            if line.startswith("[include") and line.endswith("]"):
                todo.append(os.path.join(os.path.dirname(f),
                                         line[len("[include"):-1].strip()))
    return seen


def audit_orphan_files(name, pdir, off, limits, bed_x, bed_y, problems):
    """Shipped-but-not-included configs must not carry another build's numbers.

    A dormant file is a landmine: enable it later (Euclid probe, a hand deploy)
    and the 525/450 mismatch is back. Coordinates are checked standalone, with
    the profile's own axis limits and probe offset.
    """
    xmin, xmax, ymin, ymax = limits
    cfg = os.path.join(pdir, "config", "printer.cfg")
    live = _reachable(cfg)
    for path in sorted(glob.glob(os.path.join(pdir, "config", "**", "*.cfg"), recursive=True)):
        if path in live:
            continue
        secs = _sections(_read(path))
        tag = "%s/%s" % (name, os.path.relpath(path, os.path.join(pdir, "config")))

        def chk(label, x, y):
            tx, ty = x - off[0], y - off[1]
            if not (0.0 <= x <= bed_x and 0.0 <= y <= bed_y):
                problems.append("%s: %s (%.1f,%.1f) off the %.0fx%.0f plate"
                                % (tag, label, x, y, bed_x, bed_y))
            if not (xmin <= tx <= xmax and ymin <= ty <= ymax):
                problems.append("%s: %s toolhead (%.1f,%.1f) outside travel"
                                % (tag, label, tx, ty))

        if "bed_mesh" in secs:
            bm = secs["bed_mesh"]
            mn = _floats(bm.get("mesh_min", ""))
            mx = _floats(bm.get("mesh_max", ""))
            if mn and mx:
                chk("bed_mesh min", mn[0], mn[1])
                chk("bed_mesh max", mx[0], mx[1])
            i = 1
            while ("faulty_region_%d_min" % i) in bm:
                a = _floats(bm["faulty_region_%d_min" % i])
                b = _floats(bm["faulty_region_%d_max" % i])
                if a and b and (a[0] < 0 or a[1] < 0):
                    problems.append("%s: faulty_region_%d starts off the plate" % (tag, i))
                i += 1
        if "quad_gantry_level" in secs and "points" in secs["quad_gantry_level"]:
            for pt in _pairs(secs["quad_gantry_level"]["points"]):
                if len(pt) >= 2:
                    chk("qgl point", pt[0], pt[1])
        if "axis_twist_compensation" in secs:
            atc = secs["axis_twist_compensation"]
            mn = _floats(atc.get("mesh_min", ""))
            mx = _floats(atc.get("mesh_max", ""))
            if mn and mx:
                chk("axis_twist_compensation min", mn[0], mn[1])
                chk("axis_twist_compensation max", mx[0], mx[1])


def main():
    profiles = sorted(d for d in glob.glob(os.path.join(MACHINES, "*"))
                      if os.path.exists(os.path.join(d, "geometry.conf"))
                      and os.path.exists(os.path.join(d, "config", "printer.cfg")))
    if not profiles:
        print("FAIL: no machine profile with geometry.conf found under %s" % MACHINES)
        return 1
    bad = 0
    for pdir in profiles:
        name = os.path.basename(pdir)
        try:
            problems, off = check_profile(name, pdir)
        except Fail as e:
            print("FAIL %s" % e)
            bad += 1
            continue
        if problems:
            bad += 1
            for p in problems:
                print("FAIL %s" % p)
        else:
            print("ok   %-16s probe offset (%.0f,%.0f)" % (name, off[0], off[1]))
    print("\n%d profile(s) checked, %d with problems" % (len(profiles), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
