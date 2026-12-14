"""Link motion tracks into the optional window task, preserving the published scalar task."""
import math
import struct

from .capture import HERE


def ease(seconds, duration):
    # EASE_OUT is the unit cubic with handles (0, 0) and (0.58, 1).
    if seconds >= duration:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(32):
        u = (lo + hi) / 2
        if u*u*(1.74 - 0.74*u) < seconds/duration:
            lo = u
        else:
            hi = u
    return u*u*(3 - 2*u)


def weights(table, press):
    # Position and velocity coefficients of the damped progress spring.
    omega = math.tau / 0.4
    damping, frequency = 0.8 * omega, 0.6 * omega
    def decay(t):
        return math.exp(-damping*t) * math.sin(frequency*t) / frequency
    def spring(t, period):
        phase = math.tau*t/period
        return (1+phase)*math.exp(-phase)
    values = {
        "flow_spring": lambda t: spring(t, 0.30),
        "flow_leave": lambda t: spring(t, 0.24),
        "flow_in": lambda t: ease(t, 0.20),
        "flow_out": lambda t: ease(t, 0.18),
        "glide_pos": lambda t: math.exp(-damping*t)*math.cos(frequency*t) + damping*decay(t),
        "glide_vel": decay,
        "glide_ease": lambda t: ease(t, 0.24),
        "press_down": lambda t: ease(t, 0.10),
        "press_up": lambda t: ease(t, 0.14),
    }
    for name, sample in values.items():
        if name.startswith("press_") != press:
            continue
        count = {"flow_spring": 41, "flow_leave": 41, "flow_in": 13, "flow_out": 12,
                 "glide_ease": 16, "press_down": 7, "press_up": 10}.get(name, 61)
        yield table(name, (struct.unpack("<I", struct.pack("<f", sample(i/60)))[0]
                           for i in range(count)))


def attach(source, replace, table):
    # These are the only extension points. Fail if the reviewed task changes
    # shape, and keep operation 10 with x=0 byte-compatible for scalar replay.
    state, paint = (HERE / "motion.kn").read_text().split("  proc motion_bar()")
    edit, glide = (HERE / "flow.kn").read_text().split("  proc flow_row(")
    state = replace(state, "  proc lesser(", edit + "\n  proc lesser(")
    routing = (HERE / "routing.kn").read_text()
    hooks = [
        ("  proc pointer(", routing + "  proc pointer("),
        ("    let slot=hit(count,offset,x,y);", "    let slot=pointer_slot(op,x,y);"),
        ("info[0].result=hit(count,offset,x,y);", "info[0].result=window_hit(x,y);"),
        ("    if n>count {", "    edit_begin(slot,n,animate);\n    if n>count {"),
        ("  proc draw_list(bar) {", "  proc flow_row(" + glide +
         "\n  proc draw_list(bar) {\n    if flow_list(bar)!=0 { return 0; }"),
        ("  proc moving() {", "  proc moving() {\n"
         "    if density>=1 && density<=2 && now<edited+41 { return 1; }"),
        ("layout Row {", "layout ColorTrack { keys:i64, changed:i64, mark:i64, fill_pos:i64, "
         "fill_vel:i64, text_pos:i64, text_vel:i64 }\nlayout Row {"),
        ("  var items;", "  var items;\n" + state),
        ("  proc draw_row(", "  proc motion_bar()" + paint + "\n  proc draw_row("),
        ("    now=15;", "    now=15;\n    reset_tracks(); edited=-60; density=0;"),
        ("    count=n;", "    redirect(slot,n,flag,mode,done,animate);\n    count=n;"),
        ("    press_from=size;", "    press_clock(slot);\n    press_from=size;"),
        ("    if op==10 { return draw(); }",
         "    if op==10 { density=x; return draw(); }"),
        ("    if width>0 { emit(0,24,24,width,4,2,blue()); }",
         "    if motion_bar()==0 && width>0 { emit(0,24,24,width,4,2,blue()); }"),
        ("    if pressed==2*count && size>=5000", "    if density==0 && pressed==2*count && size>=5000"),
        ("    label(2,258,bar", "    add_motion(bar);\n    label(2,258,bar"),
        ("    label(2,278,top+10", "    motion_row(id,slot,top,alpha);\n    label(2,278,top+10"),
        ("    if keyboard!=0 && focus>=2*count", "    motion_footer();\n    if keyboard!=0 && focus>=2*count"),
    ]
    for old, new in hooks:
        source = replace(source, old, new)
    return "\n".join([*weights(table, False), source])
