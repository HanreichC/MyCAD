# SPDX-License-Identifier: LGPL-2.1-or-later
"""F1 Zahnrad-Baukasten: Räder wie Legosteine. Die Kopplung kommt aus der Lage, nicht aus Gelenken: zwei Stirnräder mit
gleichem Modul und Eingriffswinkel, parallelen Achsen, Überlappung in der Höhe und Achsabstand m·(z1 + z2)/2 kämmen;
zwei Räder auf derselben Achse, die sich berühren, sitzen fest aufeinander (Stufe). Dreht man eins, drehen alle
gekoppelten (gegenläufig je Eingriff, Verhältnis z1/z2); widerspricht sich eine Schleife (drei Räder im Dreieck), klemmt
die Kette. Gilt für jedes Stirnrad im Design, gleich wie es hineinkam. Baukasten-Räder haben je eine eigene Komponente:
schieben und drehen ändert nur deren Lage, ohne neu zu rechnen."""
import math

import FreeCAD as App

V = App.Vector
MODULES = (0.5, 1.0, 1.5, 2.0)
TEETH = (12, 16, 20, 24, 30, 36, 40, 48, 60)
EPS = 0.01  # mm: berühren, gleiche Achse, gleiche Höhe


class Gear:
    """Stirnrad im Design: Mitte der Unterseite, Achse, Richtung des ersten Zahns (alles in Weltkoordinaten)"""

    def __init__(self, obj):
        import Design
        self.obj = obj
        self.name = obj.Name
        self.m, self.z = obj.Module.Value, int(obj.Teeth)
        self.alpha, self.x, self.h = obj.PressureAngle.Value, obj.ProfileShift, obj.Height.Value
        frame = Design.gearFrame(obj)
        self.center = frame.Base
        self.axis = frame.Rotation.multVec(V(0, 0, 1))
        self.tooth = frame.Rotation.multVec(V(1, 0, 0))
        self.r = self.m * self.z / 2
        self.ra = self.r + self.m * (1 + self.x)
        self.comp = Design.componentOf(obj)
        root = Design.root(obj.Document)
        self.own = self.comp != root and len(_bodies(self.comp)) == 1  # eigene Komponente: schieben und drehen über ihre Lage

    def span(self, a):
        """Höhe entlang der Richtung a: (unten, oben)"""
        s = self.center.dot(a)
        e = s + self.h * self.axis.dot(a)
        return min(s, e), max(s, e)

    def label(self):
        return self.comp.Label if self.own else self.obj.Label


def _bodies(group):
    """Körper in der Komponente samt Ordnern, jeder einmal (er steht im Ordner und in der Komponente)"""
    out = {}
    for o in group.Group:
        if o.TypeId == "Design::Body":
            out[o.Name] = o
        elif hasattr(o, "Group"):
            out.update((b.Name, b) for b in _bodies(o))
    return list(out.values())


def gears(doc):
    """alle Stirnräder, die gerade da sind (nicht zurückgerollt, nicht fehlerhaft)"""
    import Design
    items, marker = Design.timeline(doc), Design.rollbackMarker(doc)
    later = {o.Name for o in items[marker:]} if marker >= 0 else set()
    return [Gear(o) for o in doc.Objects if o.TypeId == "Design::Primitive" and o.Type == "Spur Gear"
            and "Invalid" not in o.State and o.Name not in later]


def _planar(v, a):
    return v - a * v.dot(a)


def _angle(a, b, axis):
    """Winkel von a nach b um axis (Bogenmaß, −π…π)"""
    return math.atan2(axis.dot(a.cross(b)), a.dot(b))


def _phase(g, u, axis):
    """Lage der Zähne von g in Richtung u: 0 = Zahnmitte, 0,5 = Lücke (Anteil einer Teilung)"""
    return (_angle(g.tooth, u, axis) * g.z / (2 * math.pi)) % 1.0


def parallel(a, b):
    return abs(a.axis.dot(b.axis)) > 1 - 1e-9


def overlap(a, b):
    lo1, hi1 = a.span(a.axis)
    lo2, hi2 = b.span(a.axis)
    return min(hi1, hi2) - max(lo1, lo2)


def distance(a, b):
    return _planar(b.center - a.center, a.axis).Length


def center_distance(a, b):
    """Achsabstand im Eingriff. ponytail: m(z1 + z2)/2 + m(x1 + x2) nähert den echten Betriebsachsabstand (inv α_w);
    bis |x1 + x2| ≈ 1 liegt der Fehler unter der Toleranz von 0,1·m"""
    return a.m * (a.z + b.z) / 2 + a.m * (a.x + b.x)


def same_kind(a, b):
    return abs(a.m - b.m) < 1e-9 and abs(a.alpha - b.alpha) < 1e-9


def meshes(a, b):
    return (same_kind(a, b) and parallel(a, b) and overlap(a, b) > EPS
            and abs(distance(a, b) - center_distance(a, b)) <= 0.1 * a.m)


def stacked(a, b):
    """auf derselben Achse und berühren sich an der Stirnseite: sitzen fest aufeinander"""
    return parallel(a, b) and distance(a, b) < EPS and abs(overlap(a, b)) < EPS


def phase_error(a, b):
    """Zahn in Lücke? 0 = genau, ±0,5 = Zahn auf Zahn (Anteil einer Teilung; beide haben am Teilkreis dieselbe)"""
    u = _planar(b.center - a.center, a.axis)
    u.normalize()
    e = _phase(a, u, a.axis) + _phase(b, -u, a.axis) - 0.5
    return (e + 0.5) % 1.0 - 0.5


def clashes(a, b):
    """stoßen an, ohne zu kämmen (oder kämmen Zahn auf Zahn)"""
    if not parallel(a, b) or overlap(a, b) <= EPS:
        return False
    if meshes(a, b):
        return abs(phase_error(a, b)) > 0.1
    return distance(a, b) < a.ra + b.ra - EPS


def links(gs):
    """Kopplungen: (a, b, Verhältnis der Drehung von b zu a, beide um die Achse von a gemessen)"""
    out = []
    for i, a in enumerate(gs):
        for b in gs[i + 1:]:
            if meshes(a, b):
                out.append((a, b, -a.z / b.z))
            elif stacked(a, b):
                out.append((a, b, 1.0))
    return out


def train(gs, driver):
    """Räder, die driver mitnimmt: {Name: Verhältnis um die Achse des Antriebs}, dazu ob die Kette klemmt"""
    ratio = {driver.name: 1.0}
    todo = [driver.name]
    edges = links(gs)
    jam = False
    while todo:
        n = todo.pop()
        for a, b, r in edges:
            if n not in (a.name, b.name):
                continue
            other = b if n == a.name else a
            want = ratio[n] * (r if n == a.name else 1 / r)
            if other.name in ratio:
                jam |= abs(ratio[other.name] - want) > 1e-9 * max(1.0, abs(want))
            else:
                ratio[other.name] = want
                todo.append(other.name)
    return ratio, jam


def rotate(g, degrees):
    """Rad um seine Achse drehen: eigene Komponente über ihre Lage, sonst über die Drehung des Schritts"""
    if g.own:
        comp = g.comp
        parent = comp.getGlobalPlacement().multiply(comp.Placement.inverse())
        turn = App.Placement(V(), App.Rotation(g.axis, degrees), g.center)
        comp.Placement = parent.inverse().multiply(turn.multiply(comp.getGlobalPlacement()))
    else:
        g.obj.Rotation = g.obj.Rotation.Value + degrees
    g.tooth = App.Rotation(g.axis, degrees).multVec(g.tooth)


def turn(doc, name, degrees, gs=None):
    """name um degrees drehen, die ganze Kette dreht mit. False, wenn sie klemmt (dann dreht nichts)"""
    gs = gs or gears(doc)
    by = {g.name: g for g in gs}
    ratio, jam = train(gs, by[name])
    if jam:
        return False
    a = by[name].axis
    for n, r in ratio.items():
        rotate(by[n], degrees * r * by[n].axis.dot(a))
    return True


def _move(g, delta):
    comp = g.comp
    parent = comp.getGlobalPlacement().multiply(comp.Placement.inverse())
    shift = App.Placement(delta, App.Rotation())
    comp.Placement = parent.inverse().multiply(shift.multiply(comp.getGlobalPlacement()))
    g.center = g.center + delta


def column(gs, g):
    """g und alles, was darauf gestapelt ist (in Richtung der Achse von g)"""
    out, todo = [g], [g]
    while todo:
        q = todo.pop()
        top = q.span(g.axis)[1]
        for o in gs:
            if o not in out and stacked(q, o) and o.span(g.axis)[0] >= top - EPS:
                out.append(o)
                todo.append(o)
    return out


def _top(gs, c, a):
    """oberstes Rad der Säule, auf der c steht (unter den Rädern gs)"""
    return max(column(gs, c), key=lambda q: q.span(a)[1])


def place(doc, name, point, gs=None):
    """Baukasten-Rad name (mit allem, was darauf steckt) an point schieben. Liegt point auf der Mitte eines anderen,
    kommt es obendrauf (gleiche Achse, dreht fest mit); kommt es an ein passendes Rad heran, rastet es ein: genauer
    Achsabstand, auf dessen Höhe, Zahn in Lücke. Sonst liegt es auf der Grundebene. Rückgabe: was geschah
    {"snap": Name oder "", "stack": Name oder "", "ratio": Verhältnis zum Partner, "clash": [Namen]}"""
    gs = gs or gears(doc)
    g = [q for q in gs if q.name == name][0]
    if not g.own:
        raise ValueError("Only gears in their own component can be moved")
    a = g.axis
    group = column(gs, g)
    others = [q for q in gs if q not in group and parallel(q, g)]
    p = _planar(point, a)
    level = 0.0
    target, snap, stack = p, None, None
    single = len(group) == 1
    for c in others:
        if _planar(c.center, a).sub(p).Length < 0.4 * c.r:
            top = _top(others, c, a)
            stack, target, level = top, _planar(top.center, a), top.span(a)[1]
            break
    if stack is None:
        reach = max(3.0, 3 * g.m)
        best = []
        lo, hi = g.span(a)
        for c in others:
            if not same_kind(g, c):
                continue
            clo, chi = c.span(a)
            if not single and min(hi, chi) - max(lo, clo) <= EPS:
                continue  # eine Säule bleibt auf ihrer Höhe
            aw = center_distance(g, c)
            d = p - _planar(c.center, a)
            if abs(d.Length - aw) < reach:
                best.append((abs(d.Length - aw), c, aw, d))
        best.sort(key=lambda t: t[0])
        for _, c, aw, d in best:
            u = V(d) if d.Length > 1e-9 else _planar(V(1, 0, 0), a)
            u.normalize()
            spot = _planar(c.center, a) + u * aw
            lvl = c.span(a)[0] if single else lo
            if not any(_clash_at(g, spot, lvl, o, a) for o in gs if o not in group and o is not c):
                snap, target, level = c, spot, lvl
                break
        if snap is None and not single:
            level = lo
    delta = target + a * (level - g.span(a)[0]) - _planar(g.center, a)
    for q in group:  # der Stapel geht mit
        _move(q, delta)
    if snap is not None:
        # Zahn in Lücke: das gezogene Rad samt Stapel um die Abweichung drehen
        err = phase_error(snap, g)
        for q in group:
            rotate(q, err * 360.0 / g.z * q.axis.dot(snap.axis))
    gs = gears(doc)
    me = [q for q in gs if q.name == name][0]
    return {"snap": snap.name if snap else "", "stack": stack.name if stack else "",
            "ratio": snap.z / g.z if snap else 1.0,
            "clash": sorted({o.name for o in gs if o.name != name and clashes(me, o)})}


def _clash_at(g, spot, level, o, a):
    """stieße g mit Mitte spot auf Höhe level an o?"""
    lo, hi = o.span(a)
    if min(level + g.h, hi) - max(level, lo) <= EPS:
        return False
    d = _planar(o.center, a).sub(spot).Length
    if same_kind(g, o) and abs(d - center_distance(g, o)) <= 0.1 * g.m:
        return False  # kämmt dort auch mit o
    return d < g.ra + o.ra - EPS


def bore_for(m, z):
    """Achsloch: 5 mm, bei kleinen Rädern so viel, dass um das Loch noch Fleisch bleibt (in halben Millimetern)"""
    root = m * z - 2.5 * m
    return min(5.0, math.floor(root * 0.6 * 2) / 2)


def add(doc, teeth, module=1.0, height=6.0, at=None, de=None, shift=0.0):
    """Baukasten-Rad: eigene Komponente mit Körper aus einem Stirnrad-Schritt. Ohne at rastet es am zuletzt gelegten
    Rad gleichen Moduls ein (rechts daneben, sonst ringsum, wo Platz ist); ganz ohne Räder liegt es im Ursprung"""
    import Design
    from DesignTemplates import german
    de = german() if de is None else de
    before = [g for g in gears(doc) if g.own and abs(g.m - module) < 1e-9]
    comp = Design.newComponent(Design.root(doc))
    comp.Label = ("Zahnrad %d" if de else "Gear %d") % teeth
    f = doc.addObject("Design::Primitive", "Gear")
    comp.addObject(f)
    Design.addToTimeline(f)
    f.Type = "Spur Gear"
    f.Module, f.Teeth, f.Height, f.ProfileShift = module, teeth, height, shift
    f.Bore = bore_for(module, teeth)
    f.Backlash = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD").GetFloat("PrintFitNormal", 0.2)
    body = Design.newBody(f)
    body.Label = f.Label = comp.Label
    doc.recompute()
    if at is None and before:
        last = before[-1]
        gs = gears(doc)
        me = [g for g in gs if g.obj == f][0]
        aw = center_distance(last, me)
        for k in range(12):
            u = App.Rotation(last.axis, -30 * k).multVec(V(1, 0, 0))
            spot = _planar(last.center, last.axis) + u * aw
            if not any(_clash_at(me, spot, last.span(last.axis)[0], o, last.axis) for o in gs if o is not me and o is not last):
                at = spot
                break
        place(doc, f.Name, at if at is not None else last.center + V(aw, 0, 0) * 2)
    elif at is not None:
        place(doc, f.Name, at)
    return f


def remove(doc, name):
    """Rad zurück in den Kasten: seine Komponente fällt weg"""
    import Design
    g = [q for q in gears(doc) if q.name == name][0]
    if not g.own:
        Design.removeFromTimeline(g.obj)
    else:
        for b in _bodies(g.comp):
            Design.removeFromTimeline(b)
        for o in list(g.comp.Group):  # leere Ordner „Bodies“, „Sketches“
            if o.TypeId == "App::DocumentObjectGroup" and not o.Group:
                doc.removeObject(o.Name)
        if not g.comp.Group:
            doc.removeObject(g.comp.Name)  # nimmt ihren Ursprung mit
    doc.recompute()


def _de(de):
    if de is None:
        from DesignTemplates import german
        return german()
    return de


def _num(v, de):
    s = ("%.2f" % v).rstrip("0").rstrip(".")
    return s.replace(".", ",") if de else s


def ratio_text(r, de=None):
    """Verhältnis der Drehzahlen als „1 : 2“ (langsamer) oder „3 : 1“ (schneller)"""
    r, de = abs(r), _de(de)
    return "1 : " + _num(1 / r, de) if r <= 1 else _num(r, de) + " : 1"


def speeds(doc, name, rpm, gs=None):
    """Drehzahl je Rad, wenn name mit rpm dreht (positiv = im Uhrzeigersinn von oben): {Name: U/min mit Vorzeichen}
    und ob die Kette klemmt"""
    gs = gs or gears(doc)
    ratio, jam = train(gs, [g for g in gs if g.name == name][0])
    return {n: rpm * r for n, r in ratio.items()}, jam


def step(doc, name, rpm, seconds):
    """Animation: name dreht seconds lang mit rpm (positiv = im Uhrzeigersinn von oben), die Kette mit"""
    gs = gears(doc)
    g = [q for q in gs if q.name == name][0]
    return turn(doc, name, -rpm * 6.0 * seconds * (1 if g.axis.z >= 0 else -1), gs)


def speed_text(rpm, de=None):
    arrow, de = "↻" if rpm >= 0 else "↺", _de(de)
    return "%s %s %s" % (arrow, _num(abs(rpm), de), "U/min" if de else "rpm")


def summary(doc, name, de=None, gs=None):
    """eine Zeile fürs Panel: wie viele Räder mitdrehen, Verhältnis zum langsamsten und zum schnellsten"""
    gs, de = gs or gears(doc), _de(de)
    by = {g.name: g for g in gs}
    if name not in by:
        return ""
    ratio, jam = train(gs, by[name])
    if jam:
        return "Die Kette klemmt: eine Schleife dreht gegen sich selbst" if de else \
            "The train jams: a loop turns against itself"
    others = [abs(r) for n, r in ratio.items() if n != name]
    if not others:
        return ("%s dreht allein" if de else "%s turns alone") % by[name].label()
    slow, fast = min(others), max(others)
    if len(others) == 1:
        text = "1 Rad dreht mit" if de else "1 gear turns with it"
    else:
        text = ("%d Räder drehen mit" if de else "%d gears turn with it") % len(others)
    text += " · " + ratio_text(slow, de)
    if abs(fast - slow) > 1e-9:
        text += (" bis " if de else " to ") + ratio_text(fast, de)
    return text


def listing(doc):
    """fürs 3D-Fenster: je Rad Name, Zähne, Mitte der Oberseite, Achse, Kopfkreis, ob es sich schieben lässt"""
    out = []
    for g in gears(doc):
        top = g.center + g.axis * g.h
        out.append({"name": g.name, "z": g.z, "top": [top.x, top.y, top.z], "axis": [g.axis.x, g.axis.y, g.axis.z],
                    "ra": g.ra, "own": g.own})
    return out


def place_text(result, de=None):
    """Kapsel beim Schieben: (Text, schlecht?)"""
    de = _de(de)
    if result["clash"]:
        return ("Stößt an" if de else "Bumps into another gear"), True
    if result["stack"]:
        return ("Gestapelt: dreht fest mit" if de else "Stacked: turns along"), False
    if result["snap"]:
        return ("Rastet ein · " if de else "Snaps in · ") + ratio_text(result["ratio"], de), False
    return "", False


def teeth(doc):
    """Lage des ersten Zahns je Rad, vor einer Bewegung von außen (Drehgelenk beim Animieren)"""
    return {g.name: g.tooth for g in gears(doc)}


def follow(doc, before):
    """Räder, die sich seit before (teeth) um ihre Achse gedreht haben, ohne dass ihre Kette mitkam, nehmen sie mit.
    So dreht ein Drehgelenk beim Animieren das ganze Getriebe. False, wenn die Kette klemmt"""
    gs = gears(doc)
    by = {g.name: g for g in gs}
    for g in gs:
        if g.name not in before or g.tooth.isEqual(before[g.name], 1e-12):
            continue
        deg = math.degrees(_angle(before[g.name], g.tooth, g.axis))
        ratio, jam = train(gs, g)
        if jam:
            return False
        for n, r in ratio.items():
            if n != g.name:
                rotate(by[n], deg * r * by[n].axis.dot(g.axis))
        return True
    return True


# --- F2 Getriebe-Assistent: Übersetzung eintippen, die Räder liegen eingerastet da -----------------------------------
ZMIN, ZMAX = 12, 80  # Zähne je Rad im Assistenten
STAGE = 6.0  # bis 1 : 6 (bzw. 6 : 1) reicht eine Stufe, darüber zwei


def parse_ratio(text):
    """„1:3,5“, „1 : 4“, „1/3“, „4:1“ oder „3,5“ (Untersetzung) → Drehzahl Abtrieb / Antrieb; None, wenn unlesbar"""
    import re
    t = text.replace(",", ".").replace(" ", "").replace("i=", "")
    m = re.fullmatch(r"(\d+(?:\.\d+)?)[:/](\d+(?:\.\d+)?)", t)
    if m:
        a, b = float(m[1]), float(m[2])
        return a / b if a > 0 and b > 0 else None
    m = re.fullmatch(r"\d+(?:\.\d+)?", t)
    return 1 / float(t) if m and float(t) > 0 else None


def _pairs():
    """alle Paare (treibend, getrieben) mit ihrem Drehzahlverhältnis, sortiert"""
    out = sorted((a / b, a, b) for a in range(ZMIN, ZMAX + 1) for b in range(ZMIN, ZMAX + 1) if 1 / STAGE <= a / b <= STAGE)
    return out, [p[0] for p in out]


def _closest(speed, pairs, keys):
    """Paar, dessen Verhältnis speed am nächsten kommt; bei gleichem Fehler das mit weniger Zähnen"""
    import bisect
    i = bisect.bisect_left(keys, speed)
    near = [pairs[j] for j in range(max(0, i - 40), min(len(pairs), i + 40))]
    return min(near, key=lambda p: (round(abs(p[0] - speed) / speed, 12), p[1] + p[2]))


def design_train(speed, module=1.0, distance=None):
    """Zähnezahlen für das Drehzahlverhältnis speed (Abtrieb / Antrieb): [(z treibend, z getrieben, Verschiebung des
    getriebenen)] je Stufe. Bis 1 : 6 eine Stufe, darüber zwei (zweites Paar auf derselben Achse wie das erste
    getriebene). Mit distance (eine Stufe): Zähne aus dem Achsabstand, der Rest über die Profilverschiebung"""
    if speed is None or speed <= 0:
        raise ValueError("Type a ratio like 1:3")
    if distance:
        if not 1 / STAGE <= speed <= STAGE:
            raise ValueError("With a centre distance there is one stage, up to 1 : 6")
        total = int(math.floor(2 * distance / module + 1e-9))  # z1 + z2; was fehlt, schiebt die Verschiebung nach
        best = None
        for s in (total, total - 1):
            for a in range(ZMIN, s - ZMIN + 1):
                b = s - a
                err = abs(a / b - speed) / speed
                if best is None or err < best[0] - 1e-12:
                    best = (err, a, b)
        if best is None:
            raise ValueError("The centre distance is too small for gears with at least 12 teeth")  # fester Satz: übersetzt
        _, a, b = best
        return [(a, b, round(distance / module - (a + b) / 2, 4))]
    pairs, keys = _pairs()
    if 1 / STAGE <= speed <= STAGE:
        _, a, b = _closest(speed, pairs, keys)
        return [(a, b, 0.0)]
    best = None
    for r1, a, b in pairs:  # erste Stufe frei, die zweite trifft den Rest so gut wie möglich
        if (r1 < 1) != (speed < 1):
            continue
        r2, c, d = _closest(speed / r1, pairs, keys)
        key = (round(abs(r1 * r2 - speed) / speed, 9), a + b + c + d)
        if best is None or key < best[0]:
            best = (key, [(a, b, 0.0), (c, d, 0.0)])
    return best[1]


def contact_ratio(z1, z2, alpha=20.0, x1=0.0, x2=0.0):
    """Überdeckungsgrad: wie viele Zähne im Mittel gleichzeitig tragen (unter 1,2 läuft es unruhig)"""
    a = math.radians(alpha)
    r1, r2 = z1 / 2, z2 / 2  # Modul 1, kürzt sich heraus
    ra1, ra2 = r1 + 1 + x1, r2 + 1 + x2
    rb1, rb2 = r1 * math.cos(a), r2 * math.cos(a)
    aw = r1 + r2 + x1 + x2
    return (math.sqrt(ra1 ** 2 - rb1 ** 2) + math.sqrt(ra2 ** 2 - rb2 ** 2) - aw * math.sin(a)) / (math.pi * math.cos(a))


def lay_train(doc, speed, module=1.0, height=6.0, distance=None, de=None):
    """Räder für speed hinlegen (rechts neben allem, was schon da ist), eingerastet und gestapelt. Rückgabe: Name des
    Antriebs und eine Zeile fürs Panel"""
    de = _de(de)
    stages = design_train(speed, module, distance)
    gs = gears(doc)
    x0 = max((g.center.x + g.ra for g in gs), default=-1e9)
    start = V(0, 0, 0) if x0 < -1e8 else V(x0 + module * ZMAX / 2 + 10, 0, 0)
    first = add(doc, stages[0][0], module, height, at=start, de=de, shift=stages[0][2] / 2)
    driven = None
    for i, (a, b, x) in enumerate(stages):  # Verschiebung (nur mit Achsabstand) halb und halb: keine spitzen Köpfe
        drive = first if i == 0 else add(doc, a, module, height, at=_one(doc, driven).center, de=de)
        gd = _one(doc, drive.Name)
        driven = add(doc, b, module, height, shift=x / 2, de=de,
                     at=gd.center + V(center_distance(gd, _plain(b, module, x / 2)), 0, 0)).Name
    real = 1.0
    warn = []
    for a, b, x in stages:
        real *= a / b
        if contact_ratio(a, b, 20.0, x / 2, x / 2) < 1.2:
            warn.append(("Überdeckung unter 1,2: läuft unruhig" if de else "Contact ratio under 1.2: runs rough"))
    teeth = " → ".join("%d/%d" % (a, b) for a, b, _ in stages)
    text = ratio_text(real, de) + (" mit " if de else " with ") + teeth
    if abs(real - speed) / speed > 1e-9:
        text += (" (gewünscht " if de else " (asked ") + ratio_text(speed, de) + ")"
    if distance:
        text += (" · Achsabstand %s mm" if de else " · centre distance %s mm") % _num(distance, de)
    return first.Name, " · ".join([text] + warn)


class _plain:
    """Rad, das es noch nicht gibt: nur, was center_distance braucht"""

    def __init__(self, z, m, x):
        self.z, self.m, self.x = z, m, x


def _one(doc, name):
    return [g for g in gears(doc) if g.name == name][0]


# --- F6 Drehverhalten: Drehmoment, Spiel, stoßen die Zähne beim Drehen? -----------------------------------------------
def _paths(gs, driver):
    """je Rad der Kette: Verhältnis, Zahl der Eingriffe auf dem Weg vom Antrieb und das Spiel in Grad, das sich bis
    dorthin ansammelt (Antrieb festgehalten). Spiel je Eingriff: Flankenspiel beider Räder am Teilkreis, als Winkel am
    getriebenen Rad; weiter hinten wächst es mit der Übersetzung"""
    edges = links(gs)
    by = {g.name: g for g in gs}
    out = {driver.name: (1.0, 0, 0.0)}
    todo = [driver.name]
    while todo:
        n = todo.pop(0)
        r, meshes, play = out[n]
        for a, b, k in edges:
            if n not in (a.name, b.name):
                continue
            other = b if n == a.name else a
            if other.name in out:
                continue
            ro = r * (k if n == a.name else 1 / k)
            if k == 1.0:  # gestapelt: gleiche Welle
                out[other.name] = (ro, meshes, play)
            else:
                j = by[n].obj.Backlash.Value + other.obj.Backlash.Value
                out[other.name] = (ro, meshes + 1, play * abs(ro / r) + math.degrees(j / (other.m * other.z / 2)))
            todo.append(other.name)
    return out


def loads(doc, name, rpm, torque=0.0, efficiency=0.98, gs=None):
    """{Name: (U/min, Drehmoment in N·m, Spiel in Grad)}: Drehmoment wächst, wie die Drehzahl fällt, je Eingriff
    um den Wirkungsgrad gemindert. Ehrlich: kinematisch und statisch, ohne Trägheit und Reibung außer dem Wirkungsgrad"""
    gs = gs or gears(doc)
    driver = [g for g in gs if g.name == name][0]
    return {n: (rpm * r, torque / abs(r) * efficiency ** meshes, play)
            for n, (r, meshes, play) in _paths(gs, driver).items()}


def interference(doc, name, samples=8, gs=None):
    """Stoßen Zähne beim Drehen? Je Eingriff der Kette die echten Körper (mit allem, was später an ihnen geändert
    wurde) über eine Teilung in samples Schritten mitdrehen und schneiden. [(Rad, Rad, mm³, Grad am ersten)];
    leer = läuft frei. Nur Räder mit eigener Komponente (die anderen tragen fremde Körper mit)"""
    import DesignSheet
    gs = gs or gears(doc)
    by = {g.name: g for g in gs}
    ratio, jam = train(gs, by[name])
    hits = []
    for a, b, k in links(gs):
        if k == 1.0 or a.name not in ratio or not (a.own and b.own):
            continue
        sa, sb = (DesignSheet.world_shape(_bodies(g.comp)[0]) for g in (a, b))
        worst = (0.0, 0.0)
        for s in range(samples):
            da = 360.0 / a.z * s / samples
            pa, pb = sa.copy(), sb.copy()
            pa.rotate(a.center, a.axis, da)
            pb.rotate(b.center, a.axis, da * k)  # k: Drehung von b je Drehung von a, um die Achse von a
            v = pa.common(pb).Volume
            if v > worst[0]:
                worst = (v, da)
        if worst[0] > 0.01:
            hits.append((a.name, b.name, round(worst[0], 3), round(worst[1], 2)))
    return hits


def torque_text(nm, de=None):
    de = _de(de)
    return "%s N·m" % _num(nm, de) if nm >= 0.01 else "%s N·mm" % _num(nm * 1000, de)


def captions(doc, name, rpm, torque=0.0, efficiency=0.98, de=None):
    """Kapsel je Rad beim Drehen: „↻ 15 U/min · 1,96 N·m“ (Drehmoment nur, wenn eins am Antrieb anliegt)"""
    de = _de(de)
    return {n: speed_text(s, de) + (" · " + torque_text(t, de) if torque > 0 else "")
            for n, (s, t, _) in loads(doc, name, rpm, torque, efficiency).items()}


def play_text(doc, name, de=None):
    """Spiel am Abtrieb (dem Rad mit den meisten Eingriffen davor, bei gleich vielen dem langsamsten), wenn der Antrieb
    festgehalten wird"""
    de = _de(de)
    gs = gears(doc)
    by = {g.name: g for g in gs}
    if name not in by:  # das Rad ist weg (zurückgelegt, gelöscht)
        return ""
    paths = _paths(gs, by[name])
    if len(paths) < 2:
        return ""
    out = min((n for n in paths if n != name), key=lambda n: (-paths[n][1], abs(paths[n][0])))  # am weitesten weg
    return ("Spiel am Abtrieb (%s): %s°" if de else "Play at the output (%s): %s°") % (by[out].label(),
                                                                                       _num(paths[out][2], de))


def check_text(doc, name, de=None):
    """vor dem Drehen: stoßen Zähne? (Text, [Räder]); leer, wenn alles frei läuft"""
    de = _de(de)
    hits = interference(doc, name)
    if not hits:
        return "", []
    by = {g.name: g for g in gears(doc)}
    a, b, _, at = hits[0]
    text = ("Zähne von %s und %s stoßen bei %s°" if de else "Teeth of %s and %s collide at %s°") % (
        by[a].label(), by[b].label(), _num(at, de))
    return text, sorted({n for h in hits for n in h[:2]})
