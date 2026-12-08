# SPDX-License-Identifier: LGPL-2.1-or-later
"""F1 Zahnrad-Baukasten: Räder wie Legosteine. Die Kopplung kommt aus der Lage, nicht aus Gelenken: zwei Stirnräder mit
gleichem Modul und Eingriffswinkel, parallelen Achsen, Überlappung in der Höhe und Achsabstand m·(z1 + z2)/2 kämmen;
ein Stirnrad im Hohlrad im Abstand m·(z2 − z1)/2 auch (es dreht gleichsinnig), ein Stirnrad an einer Zahnstange, wenn
die Teilgerade den Teilkreis berührt (die Stange schiebt). Zwei Räder auf derselben Achse, die sich berühren, sitzen fest
aufeinander (Stufe). Dreht man eins, bewegen sich alle gekoppelten; widerspricht sich eine Schleife (drei Räder im
Dreieck), klemmt die Kette. Gilt für jedes Rad im Design, gleich wie es hineinkam. Baukasten-Räder haben je eine eigene
Komponente: schieben und drehen ändert nur deren Lage, ohne neu zu rechnen.

Jedes Teil bewegt sich in seinen eigenen Einheiten: Räder in Grad um die eigene Achse, Zahnstangen in mm entlang der
Stange (Richtung des ersten Zahns). Kopplungen sagen, wie viel sich b bewegt, wenn a sich um eins bewegt."""
import copy
import math

import FreeCAD as App

V = App.Vector
MODULES = (0.5, 1.0, 1.5, 2.0)
TEETH = (12, 16, 20, 24, 30, 36, 40, 48, 60)
KINDS = {"Spur Gear": "spur", "Ring Gear": "ring", "Gear Rack": "rack", "GT2 Pulley": "pulley", "Planet Carrier": "carrier",
         "Bevel Gear": "bevel", "Worm": "worm", "Cycloid Disc": "disc", "Pin Ring": "pinring",
         "Eccentric Shaft": "shaft"}
SELF_LOCK = 8.0  # Grad Steigungswinkel: darunter dreht das Rad die Schnecke nicht. ponytail: gedruckte Flanken reiben
# stark (PLA auf PLA μ ≈ 0,2–0,3, Stahl geschliffen ≈ 0,05); mit Fett oder Nylon sperrt sie erst bei kleinerem Winkel
GT2 = 2.0  # mm Teilung des GT2-Riemens
EPS = 0.01  # mm: berühren, gleiche Achse, gleiche Höhe
RING_GAP = 6  # so viele Zähne mehr braucht ein Hohlrad als sein Rad, sonst stoßen die Köpfe


class Gear:
    """Rad oder Zahnstange im Design: Lage (Mitte der Unterseite bzw. Anfang der Teilgeraden), Achse, Richtung des
    ersten Zahns (Hohlrad: der ersten Lücke; Zahnstange: entlang der Stange), alles in Weltkoordinaten"""

    def __init__(self, obj):
        import Design
        self.obj = obj
        self.name = obj.Name
        self.kind = KINDS[obj.Type]
        self.m, self.z = obj.Module.Value, int(obj.Teeth)
        self.alpha, self.h = obj.PressureAngle.Value, obj.Height.Value
        if self.kind == "pulley":  # Teilkreis z·2/π: wie ein Rad mit Modul 2/π; Bordscheiben je 1 mm dazu
            self.m, self.alpha = GT2 / math.pi, 0.0
            self.h += 2.0 if obj.Flanges else 0.0
        self.x = obj.ProfileShift if self.kind == "spur" else 0.0
        frame = Design.gearFrame(obj)
        self.center = frame.Base
        self.axis = frame.Rotation.multVec(V(0, 0, 1))
        self.tooth = frame.Rotation.multVec(V(1, 0, 0))
        self.r = self.m * self.z / 2  # Teilkreis (Zahnstange: ohne Bedeutung)
        back = obj.Back.Value
        self.inner = self.r - self.m if self.kind == "ring" else 0.0  # Kopfkreis der Ringzähne
        od = 2 * self.r - 0.508  # Riemenscheibe außen
        if self.kind == "bevel":  # F3d: Spitze auf der Achse, Zahnbreite entlang des Kegels
            self.delta = math.radians(obj.PitchAngle.Value)
            self.tip = self.r / math.tan(self.delta)
            self.h = obj.Height.Value * math.cos(self.delta)
        if self.kind == "worm":  # F3d Schnecke: Teilradius, Länge entlang der Achse, Steigung je Umdrehung
            self.r, self.h = obj.Radius.Value, obj.Length.Value
            self.lead = self.z * math.pi * self.m
            self.gamma = math.degrees(math.atan2(self.lead, 2 * math.pi * self.r))
        if self.kind in ("disc", "pinring"):  # F5 Zykloid: Bolzenkreis, Bolzen, Exzentrizität (Kurbelradius)
            self.r, self.m, self.pin = obj.Radius.Value, 0.0, obj.PinDiameter.Value
            self.e = obj.Eccentricity.Value
        if self.kind == "shaft":  # F5 Exzenterwelle: Nocken (Radius, Versatz e) in der Höhe der Scheibe
            self.r, self.m, self.e = obj.Radius.Value, 0.0, obj.Eccentricity.Value
        if self.kind == "carrier":  # F4 Steg: Bahnradius der Zapfen, Platte, Zapfen darüber
            self.r, self.m = obj.Radius.Value, 0.0
            self.planets, self.pin = int(obj.Planets), obj.Length.Value
        self.ra = {"spur": self.r + self.m * (1 + self.x), "bevel": self.r + self.m, "worm": self.r + self.m, "ring": self.r + 1.25 * self.m + back, "rack": 0.0,
                   "pulley": od / 2 + (1.5 if self.kind == "pulley" and obj.Flanges else 0.0),
                   "carrier": self.r + (obj.PinDiameter.Value / 2 + 3 if self.kind == "carrier" else 0.0),
                   "disc": self.r + obj.PinDiameter.Value / 2, "pinring": self.r + obj.PinDiameter.Value / 2 + back,
                   "shaft": obj.Radius.Value + obj.Eccentricity.Value}[self.kind]
        self.held = bool(getattr(obj, "Held", False))  # F4: festgehalten (dreht nicht)
        self.length = self.z * math.pi * self.m if self.kind == "rack" else 0.0
        self.ymin, self.ymax = -1.25 * self.m - back, self.m
        self.beta, self.double = obj.HelixAngle.Value, bool(obj.Herringbone)  # F3c schräg, Pfeil
        self.comp = Design.componentOf(obj)
        root = Design.root(obj.Document)
        self.own = self.comp != root and len(_bodies(self.comp)) == 1  # eigene Komponente: schieben und drehen über ihre Lage

    @property
    def y(self):
        """Zahnstange: Richtung zu den Zähnen"""
        return self.axis.cross(self.tooth)

    @property
    def rack(self):
        return self.kind == "rack"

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
    """alle Räder und Zahnstangen, die gerade da sind (nicht zurückgerollt, nicht fehlerhaft)"""
    import Design
    items, marker = Design.timeline(doc), Design.rollbackMarker(doc)
    later = {o.Name for o in items[marker:]} if marker >= 0 else set()
    return [Gear(o) for o in doc.Objects if o.TypeId == "Design::Primitive" and o.Type in KINDS
            and "Invalid" not in o.State and o.Name not in later]


def _planar(v, a):
    return v - a * v.dot(a)


def _unit(v, fallback):
    v = V(v)
    if v.Length < 1e-9:
        v = V(fallback)
    v.normalize()
    return v


def _angle(a, b, axis):
    """Winkel von a nach b um axis (Bogenmaß, −π…π)"""
    return math.atan2(axis.dot(a.cross(b)), a.dot(b))


def _phase(g, u, axis):
    """Lage der Zähne von g in Richtung u: 0 = Zahnmitte (Hohlrad: Lückenmitte), 0,5 = dazwischen (Anteil einer
    Teilung)"""
    return (_angle(g.tooth, u, axis) * g.z / (2 * math.pi)) % 1.0


def _wrap(e):
    return (e + 0.5) % 1.0 - 0.5


def _twist(g, t):
    """wie weit die Zähne t mm über der Unterseite weitergewandert sind (Rad: Grad um die Achse, Zahnstange: mm entlang);
    beim Pfeilrad bis zur Mitte hin, dann zurück"""
    if abs(g.beta) < 1e-9:
        return 0.0
    t = min(max(t, 0.0), g.h)
    if g.double and t > g.h / 2:
        t = g.h - t
    slope = math.tan(math.radians(g.beta))
    return t * slope if g.rack else math.degrees(t * slope / g.r)


def _at(g, level, a):
    """g, wie seine Zähne auf Höhe level (entlang a) liegen: schräge Zähne sind dort weitergewandert (nur im Speicher)"""
    t = (level - g.center.dot(a)) * g.axis.dot(a)
    shift = _twist(g, t)
    if abs(shift) < 1e-12:
        return g
    q = copy.copy(g)
    _nudge(q, shift)
    return q


def hands_fit(a, b):
    """schräge Zähne passen: außen gegenläufig (β1 = −β2), Hohlrad und Zahnstange gleichläufig; Pfeil zu Pfeil"""
    if a.double != b.double:
        return False
    if {a.kind, b.kind} == {"spur"}:
        return abs(a.beta + b.beta * a.axis.dot(b.axis)) < 1e-6
    return abs(a.beta - b.beta * a.axis.dot(b.axis)) < 1e-6


def _in_rack(k, point):
    """Lage eines Punkts zur Zahnstange k: (entlang der Stange, Abstand von der Teilgeraden zu den Zähnen hin)"""
    d = point - k.center
    return d.dot(k.tooth), d.dot(k.y)


def _pair(a, b, first):
    """(das Teil der Art first, das andere) aus a und b"""
    return (a, b) if a.kind == first else (b, a)


def parallel(a, b):
    return abs(a.axis.dot(b.axis)) > 1 - 1e-9


def overlap(a, b):
    lo1, hi1 = a.span(a.axis)
    lo2, hi2 = b.span(a.axis)
    return min(hi1, hi2) - max(lo1, lo2)


def distance(a, b):
    return _planar(b.center - a.center, a.axis).Length


def center_distance(a, b):
    """Abstand im Eingriff: zwischen den Achsen zweier Räder (Hohlrad: m(z2 − z1)/2), bei der Zahnstange von der
    Radachse zur Teilgeraden. ponytail: m(z1 + z2)/2 + m(x1 + x2) nähert den echten Betriebsachsabstand (inv α_w);
    bis |x1 + x2| ≈ 1 liegt der Fehler unter der Toleranz von 0,1·m; Hohlräder ohne Profilverschiebung"""
    kinds = {a.kind, b.kind}
    if kinds == {"spur"}:
        return a.m * (a.z + b.z) / 2 + a.m * (a.x + b.x)
    if kinds == {"spur", "ring"}:
        s, r = _pair(a, b, "spur")
        return s.m * (r.z - s.z) / 2 - s.m * s.x
    if kinds == {"spur", "rack"}:
        s, _ = _pair(a, b, "spur")
        return s.r + s.m * s.x
    return None


def same_kind(a, b):
    """passen zusammen, bis auf die Hand schräger Zähne (die stellt der Baukasten beim Einrasten selbst ein)"""
    return (abs(a.m - b.m) < 1e-9 and abs(a.alpha - b.alpha) < 1e-9 and abs(abs(a.beta) - abs(b.beta)) < 1e-6
            and a.double == b.double)


def meshes(a, b):
    if "bevel" in (a.kind, b.kind):
        return bevel_meshes(a, b)
    if "worm" in (a.kind, b.kind):
        return worm_meshes(a, b)
    if not (same_kind(a, b) and hands_fit(a, b) and parallel(a, b) and overlap(a, b) > EPS):
        return False
    kinds = {a.kind, b.kind}
    if kinds == {"spur"}:
        return abs(distance(a, b) - center_distance(a, b)) <= 0.1 * a.m
    if kinds == {"spur", "ring"}:
        s, r = _pair(a, b, "spur")
        return r.z - s.z >= RING_GAP and abs(distance(a, b) - center_distance(a, b)) <= 0.1 * a.m
    if kinds == {"spur", "rack"}:
        s, k = _pair(a, b, "spur")
        x, y = _in_rack(k, s.center)
        return -EPS <= x <= k.length + EPS and abs(y - center_distance(s, k)) <= 0.1 * a.m
    return False


def bevel_meshes(a, b):
    """F3d: zwei Kegelräder, Achsen im rechten Winkel, gemeinsame Spitze, Teilkegel passen (δ1 + δ2 = 90°, tan δ1 = z1/z2)"""
    return (a.kind == b.kind == "bevel" and abs(a.m - b.m) < 1e-9 and abs(a.alpha - b.alpha) < 1e-9
            and abs(a.axis.dot(b.axis)) < 1e-6 and (_apex(a) - _apex(b)).Length < 0.1 * a.m
            and abs(math.tan(a.delta) - a.z / b.z) < 0.01 * a.z / b.z)


def worm_meshes(a, b):
    """F3d: Schnecke und Rad: gleicher Modul, Achsen quer, Achsabstand r_Schnecke + r_Rad, die Schnecke läuft in der
    Höhe des Rads, das Rad ist um den Steigungswinkel der Schnecke schräg"""
    if {a.kind, b.kind} != {"worm", "spur"}:
        return False
    w, g = _pair(a, b, "worm")
    if abs(w.m - g.m) > 1e-9 or abs(w.alpha - g.alpha) > 1e-9 or abs(w.axis.dot(g.axis)) > 1e-6:
        return False
    n = w.axis.cross(g.axis)
    n.normalize()
    lo, hi = g.span(g.axis)
    level = w.center.dot(g.axis)
    return (abs(abs((g.center - w.center).dot(n)) - (w.r + g.r)) <= 0.1 * g.m and lo < level < hi
            and abs(abs(g.beta) - w.gamma) < 0.5)


def _worm_ratio(w, g):
    """wie weit das Rad dreht, wenn die Schnecke um eins dreht: das Gewinde scheint je Umdrehung um die Steigung entlang
    der Achse zu wandern (rechtsgängig: rückwärts), das Rad läuft am Berührpunkt mit"""
    to = _planar(w.center - g.center, g.axis)  # vom Rad zur Schneckenachse
    to = _unit(to - w.axis * to.dot(w.axis), w.axis.cross(g.axis))
    t = g.axis.cross(to)
    return -w.lead / (2 * math.pi) * w.axis.dot(t) / g.r


def _apex(g):
    return g.center + g.axis * g.tip


def _bevel_contact(a, b):
    """Berührpunkt auf der gemeinsamen Mantellinie, am Rücken: von der Spitze aus weg von beiden Achsen"""
    d = -(a.axis * math.cos(a.delta) + b.axis * math.cos(b.delta))
    return _apex(a) + d * (a.r / math.sin(a.delta))


def _bevel_ratio(a, b):
    """wie weit b dreht, wenn a um eins dreht: gleiche Geschwindigkeit am Berührpunkt"""
    p = _bevel_contact(a, b) - _apex(a)
    va, vb = a.axis.cross(p), b.axis.cross(p)
    return va.dot(vb) / vb.dot(vb)


def _bevel_phase(a, b):
    """Zahn in Lücke am Berührpunkt, jedes Rad um die eigene Achse gemessen"""
    p = _bevel_contact(a, b)
    fa = _phase(a, _unit(_planar(p - a.center, a.axis), a.tooth), a.axis)
    fb = _phase(b, _unit(_planar(p - b.center, b.axis), b.tooth), b.axis)
    return _wrap(fa - math.copysign(1, _bevel_ratio(a, b)) * fb - 0.5)


def belted(gs):
    """Riemen: (a, b) für jede Scheibe a, deren Riemen zu b läuft (Eigenschaft Belt am Schritt von a)"""
    by = {g.name: g for g in gs}
    out = []
    for a in gs:
        b = by.get(getattr(a.obj, "Belt", "")) if a.kind == "pulley" else None
        if b is not None and b.kind == "pulley" and b is not a and parallel(a, b):
            out.append((a, b))
    return out


def belt_length(a, b):
    """offener Riemen um zwei Teilkreise: 2C + π(D1 + D2)/2 + (D1 − D2)²/(4C)"""
    c, d1, d2 = distance(a, b), 2 * a.r, 2 * b.r
    return 2 * c + math.pi * (d1 + d2) / 2 + (d1 - d2) ** 2 / (4 * c)


def belt_distance(a, b, teeth):
    """Achsabstand, bei dem der Riemen genau teeth Zähne hat (Länge wächst mit dem Abstand: Halbierung)"""
    lo, hi = abs(a.r - b.r) + a.ra + b.ra, 10000.0
    want = teeth * GT2
    for _ in range(80):
        mid = (lo + hi) / 2
        c, d1, d2 = mid, 2 * a.r, 2 * b.r
        if 2 * c + math.pi * (d1 + d2) / 2 + (d1 - d2) ** 2 / (4 * c) < want:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def belt_text(a, b, de=None):
    de = _de(de)
    length = belt_length(a, b)
    return ("GT2-Riemen %s mm · %d Zähne" if de else "GT2 belt %s mm · %d teeth") % (_num(length, de), round(length / GT2))


def set_belt(doc, a, b):
    """Riemen von Scheibe a zu Scheibe b legen (b leer: abnehmen)"""
    obj = doc.getObject(a)
    if "Belt" not in obj.PropertiesList:
        obj.addProperty("App::PropertyString", "Belt", "Gear", "Pulley the belt runs to (F3b)")
    obj.Belt = b or ""


def stacked(a, b):
    """auf derselben Achse und berühren sich an der Stirnseite: sitzen fest aufeinander (Zahnstangen nie; auf dem Steg
    läuft ein Rad frei)"""
    return (not a.rack and not b.rack and not {"carrier", "shaft"} & {a.kind, b.kind} and parallel(a, b) and distance(a, b) < EPS
            and abs(overlap(a, b)) < EPS)


def _on_axis(g, c):
    """g dreht um dieselbe Achse wie der Steg c (Sonne, Hohlrad): bleibt im Eingriff, wenn der Steg umläuft"""
    return not g.rack and parallel(g, c) and distance(c, g) < EPS


def pins(c):
    """Zapfen des Stegs c: Mitten auf der Oberseite der Platte"""
    top = c.center + c.axis * c.h
    return [top + App.Rotation(c.axis, 360.0 * k / c.planets).multVec(c.tooth) * c.r for k in range(c.planets)]


def carrier_of(g, gs):
    """Steg, auf dessen Zapfen g steckt (Planet), sonst None"""
    if g.kind not in ("spur", "pulley"):
        return None
    for c in gs:
        if c.kind != "carrier" or not parallel(c, g):
            continue
        lo = g.span(c.axis)[0]
        top = (c.center + c.axis * c.h).dot(c.axis)
        if top - EPS <= lo <= top + c.pin + EPS and any(_planar(g.center - q, c.axis).Length < EPS for q in pins(c)):
            return c
    return None


def cycloid_ring(g, gs):
    """F5: der Bolzenring, in dem die Zykloidscheibe g läuft (gleiche Bolzen, um die Exzentrizität versetzt), sonst None"""
    if g.kind != "disc":
        return None
    for q in gs:
        if (q.kind == "pinring" and q.z == g.z and abs(q.r - g.r) < 1e-6 and parallel(q, g) and overlap(q, g) > EPS
                and abs(distance(q, g) - g.e) < 0.05):
            return q
    return None


def cycloid_drive(g, gs):
    """F5: (Scheibe, Ring, Kurbelgrad je Grad von g), wenn g die Scheibe, ihre Exzenterwelle oder ihre Abtriebsscheibe
    (Steg auf der Achse des Rings) ist, sonst None. Die Welle ist die Kurbel, die Abtriebsscheibe dreht 1 : (n − 1) zurück"""
    if g.kind == "disc":
        ring = cycloid_ring(g, gs)
        return (g, ring, 1.0) if ring is not None else None
    if g.kind not in ("shaft", "carrier"):
        return None
    for d in gs:
        ring = cycloid_ring(d, gs)
        if ring is not None and parallel(g, ring) and distance(ring, g) < EPS:
            s = g.axis.dot(ring.axis)
            return d, ring, s if g.kind == "shaft" else -s * (ring.z - 1)
    return None


def set_held(doc, name, held):
    """F4: Teil festhalten (dreht dann nicht, etwa das Hohlrad eines Planetengetriebes) oder loslassen"""
    obj = doc.getObject(name)
    if "Held" not in obj.PropertiesList:
        obj.addProperty("App::PropertyBool", "Held", "Gear", "Held in place: does not turn (F4)")
    obj.Held = bool(held)


def phase_error(a, b):
    """Zahn in Lücke? 0 = genau, ±0,5 = Zahn auf Zahn (Anteil einer Teilung; im Eingriff haben beide dieselbe).
    Verglichen auf der Höhe, auf der beide beginnen (schräge Zähne wandern mit der Höhe)"""
    if a.kind == b.kind == "bevel":
        return _bevel_phase(a, b)
    if "worm" in (a.kind, b.kind):
        return 0.0  # ponytail: Schnecke und Rad prüft die Zahnprüfung an den echten Körpern, keine Formel
    level = max(a.span(a.axis)[0], b.span(a.axis)[0])
    a, b = _at(a, level, a.axis), _at(b, level, a.axis)
    kinds = {a.kind, b.kind}
    if kinds == {"spur", "ring"}:
        s, r = _pair(a, b, "spur")
        u = _unit(_planar(s.center - r.center, r.axis), r.tooth)
        return _wrap(_phase(s, u, r.axis) - _phase(r, u, r.axis))
    if kinds == {"spur", "rack"}:
        s, k = _pair(a, b, "spur")
        x, _ = _in_rack(k, s.center)
        return _wrap(_phase(s, -k.y, k.axis) - ((x / (math.pi * k.m) - 0.5) % 1.0) - 0.5)
    u = _unit(_planar(b.center - a.center, a.axis), a.tooth)
    return _wrap(_phase(a, u, a.axis) + _phase(b, -u, a.axis) - 0.5)


def clashes(a, b, phase=True):
    """stoßen an, ohne zu kämmen (mit phase auch: kämmen Zahn auf Zahn)"""
    if not parallel(a, b) or overlap(a, b) <= EPS:
        return False
    if meshes(a, b):
        return phase and abs(phase_error(a, b)) > 0.1
    kinds = {a.kind, b.kind}
    d = distance(a, b)
    round_ = {"spur", "pulley"}  # runde Teile: Stirnrad, Riemenscheibe
    if kinds <= round_:
        return d < a.ra + b.ra - EPS
    if "ring" in kinds and kinds - {"ring"} <= round_ and len(kinds) == 2:
        r, s = (a, b) if a.kind == "ring" else (b, a)
        return not (d + s.ra <= r.inner + EPS or d - s.ra >= r.ra - EPS)  # ganz drin oder ganz draußen
    if "rack" in kinds and kinds - {"rack"} <= round_ and len(kinds) == 2:
        k, s = (a, b) if a.rack else (b, a)
        x, y = _in_rack(k, s.center)
        dx, dy = max(-x, 0.0, x - k.length), max(k.ymin - y, 0.0, y - k.ymax)
        return dx * dx + dy * dy < (s.ra - EPS) ** 2
    if kinds == {"ring"}:
        small, big = sorted((a, b), key=lambda g: g.ra)
        return d < a.ra + b.ra - EPS and not d + small.ra <= big.inner + EPS
    return False  # ponytail: Zahnstange gegen Zahnstange oder Hohlrad prüft niemand; der Baukasten legt sie selten so


def _ratio(a, b):
    """wie weit sich b bewegt, wenn a sich um eins bewegt (jeweils in den eigenen Einheiten)"""
    kinds = (a.kind, b.kind)
    if kinds == ("spur", "spur"):
        return -a.z / b.z * a.axis.dot(b.axis)
    if kinds in (("spur", "ring"), ("ring", "spur")):
        return a.z / b.z * a.axis.dot(b.axis)
    if kinds == ("spur", "rack"):  # Rad dreht um +δ (um die Achse der Stange): Stange schiebt r·δ
        return a.r * math.pi / 180 * a.axis.dot(b.axis)
    if kinds == ("rack", "spur"):
        return 1 / (b.r * math.pi / 180 * b.axis.dot(a.axis))
    if kinds == ("bevel", "bevel"):
        return _bevel_ratio(a, b)
    if kinds == ("worm", "spur"):
        return _worm_ratio(a, b)
    if kinds == ("spur", "worm"):
        return 1 / _worm_ratio(b, a)
    raise ValueError("no coupling between %s and %s" % kinds)


def links(gs):
    """Kopplungen: (a, b, wie weit sich b bewegt, wenn a sich um eins bewegt)"""
    out = []
    for i, a in enumerate(gs):
        for b in gs[i + 1:]:
            if meshes(a, b):
                out.append((a, b, _ratio(a, b)))
            elif stacked(a, b):
                out.append((a, b, a.axis.dot(b.axis)))
    for a, b in belted(gs):  # Riemen: gleichsinnig, Verhältnis der Teilkreise
        out.append((a, b, a.r / b.r * a.axis.dot(b.axis)))
    return out


def train(gs, driver):
    """was driver mitnimmt: {Name: Bewegung je Bewegung des Antriebs, in eigenen Einheiten}, dazu ob die Kette klemmt.
    Mit Steg oder festgehaltenen Teilen (F4) als Gleichungssystem, sonst die Kette entlang"""
    by = {g.name: g for g in gs}
    edges = links(gs)
    planets = {g.name: c for g in gs for c in [carrier_of(g, gs)] if c is not None}
    near = {g.name: set() for g in gs}  # wer hängt an wem (Kopplungen und Planet–Steg)
    for a, b, _ in edges:
        near[a.name].add(b.name)
        near[b.name].add(a.name)
    for p, c in planets.items():
        near[p].add(c.name)
        near[c.name].add(p)
    group, todo = {driver.name}, [driver.name]
    while todo:
        for n in near[todo.pop()] - group:
            group.add(n)
            todo.append(n)
    if any(by[n].kind == "carrier" or (by[n].held and n != driver.name) for n in group):
        return _solve(by, edges, planets, group, driver)
    return _chain(edges, driver)


def _solve(by, edges, planets, group, driver):
    """F4 Kinematik als lineares Gleichungssystem: je Eingriff (ω_b − ω_Steg) = k (ω_a − ω_Steg) (Willis), gestapelt
    und Riemen ω_b = k ω_a, festgehalten ω = 0, Antrieb ω = 1. Widerspricht es sich, klemmt es. Bleibt etwas frei
    (nichts hält, Steg lose), gilt der Steg als fest, dann das Hohlrad: wie ein Rad auf fester Achse"""
    names = sorted(group)
    at = {n: i for i, n in enumerate(names)}
    rows, rhs = [], []

    def row(coef, value=0.0):
        r = [0.0] * len(names)
        for n, v in coef:
            r[at[n]] += v
        rows.append(r)
        rhs.append(value)

    row([(driver.name, 1.0)], 1.0)
    for n in names:
        if by[n].held and n != driver.name:
            row([(n, 1.0)])
    for a, b, k in edges:
        if a.name not in at:
            continue
        c = planets.get(a.name) or planets.get(b.name)
        if c is not None and meshes(a, b) and c.name in at:
            sa, sb = a.axis.dot(c.axis), b.axis.dot(c.axis)
            row([(b.name, 1.0), (c.name, -sb), (a.name, -k), (c.name, k * sa)])
            if not all(planets.get(g.name) is c or _on_axis(g, c) for g in (a, b)):
                row([(c.name, 1.0)])  # kämmt mit etwas neben der Stegachse (Zahnstange, fremdes Rad): Steg steht
        else:
            row([(b.name, 1.0), (a.name, -k)])
    free = [n for n in names if by[n].kind == "carrier"] + [n for n in names if by[n].kind == "ring"]
    while _eliminate(rows, rhs, len(names))[1] < len(names) and free:
        n = free.pop(0)
        if n != driver.name and not by[n].held:
            row([(n, 1.0)])
    x = _eliminate(rows, rhs, len(names))[0]
    jam = max(abs(sum(c * xi for c, xi in zip(r, x)) - v) for r, v in zip(rows, rhs)) > 1e-9
    return {n: x[at[n]] for n in names}, jam


def _eliminate(rows, rhs, n):
    """Gauß-Jordan mit Spaltenpivot: (Lösung, Rang); freie Unbekannte 0. Ohne numpy: das AppImage und das Flatpak
    bringen es nicht mit (vorher drehte dort nichts mit Steg oder festgehaltenem Rad)"""
    m = [list(r) + [v] for r, v in zip(rows, rhs)]
    scale = max([abs(c) for r in rows for c in r] + [1.0])
    pivots, top = [], 0
    for col in range(n):
        best = max(range(top, len(m)), key=lambda i: abs(m[i][col]), default=None)
        if best is None or abs(m[best][col]) <= 1e-12 * scale:
            continue
        m[top], m[best] = m[best], m[top]
        p = m[top][col]
        m[top] = [c / p for c in m[top]]
        for i in range(len(m)):
            if i != top and m[i][col]:
                f = m[i][col]
                m[i] = [a - f * b for a, b in zip(m[i], m[top])]
        pivots.append(col)
        top += 1
    x = [0.0] * n
    for i, col in enumerate(pivots):
        x[col] = m[i][n]
    return x, len(pivots)


def _chain(edges, driver):
    """ohne Steg: die Kette entlang, jede Kopplung einmal; trifft sie ein Teil zweimal verschieden, klemmt es"""
    ratio = {driver.name: 1.0}
    todo = [driver.name]
    jam = False
    while todo:
        n = todo.pop()
        for a, b, r in edges:
            if n not in (a.name, b.name):
                continue
            other = b if n == a.name else a
            want = ratio[n] * (r if n == a.name else 1 / r)
            if other.kind == "worm" and other.name not in ratio and other.gamma < SELF_LOCK and meshes(a, b):  # Rad dreht Schnecke nicht
                jam = True
                continue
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


def slide(g, mm):
    """Zahnstange entlang ihrer Zähne schieben: eigene Komponente über ihre Lage, sonst über die Position des Schritts"""
    if g.own:
        _move(g, g.tooth * mm)
        return
    a = math.radians(g.obj.Rotation.Value)  # Richtung der Stange in der Ebene des Schritts
    g.obj.PositionX = g.obj.PositionX.Value + mm * math.cos(a)
    g.obj.PositionY = g.obj.PositionY.Value + mm * math.sin(a)
    g.center = g.center + g.tooth * mm


def move(g, amount):
    """in eigenen Einheiten bewegen: Rad drehen (Grad), Zahnstange schieben (mm)"""
    slide(g, amount) if g.rack else rotate(g, amount)


def turn(doc, name, amount, gs=None):
    """name um amount bewegen (Grad, bei der Zahnstange mm), die ganze Kette geht mit. False, wenn sie klemmt (dann
    bewegt sich nichts)"""
    gs = gs or gears(doc)
    by = {g.name: g for g in gs}
    drive = cycloid_drive(by[name], gs)
    if drive is not None:  # F5: die Scheibe kreist mit der Kurbel um den Ring und dreht dabei langsam zurück
        g, ring, k = drive
        crank = amount * k
        revolve(g, ring, crank)
        rotate(g, -crank / (ring.z - 1) - crank * g.axis.dot(ring.axis))
        for q in gs:  # Welle und Abtriebsscheibe auf der Achse des Rings drehen mit
            if q.kind in ("shaft", "carrier") and parallel(q, ring) and distance(ring, q) < EPS:
                s = q.axis.dot(ring.axis)
                rotate(q, crank * s if q.kind == "shaft" else -crank / (ring.z - 1) * s)
        return True
    ratio, jam = train(gs, by[name])
    if jam:
        return False
    for n, r in ratio.items():  # Planeten auf einem Steg, der sich dreht, wandern mit ihm um seine Achse
        c = carrier_of(by[n], gs)
        if c is not None and c.name in ratio and by[n].own and abs(ratio[c.name]) > 1e-12:
            turned = amount * ratio[c.name]
            revolve(by[n], c, turned)
            move(by[n], amount * r - turned * by[n].axis.dot(c.axis))
        else:
            move(by[n], amount * r)
    return True


def revolve(g, c, degrees):
    """g um die Achse des Stegs c mitnehmen (Lage und Drehung), wie ein Planet auf seinem Zapfen"""
    comp = g.comp
    parent = comp.getGlobalPlacement().multiply(comp.Placement.inverse())
    turn = App.Placement(V(), App.Rotation(c.axis, degrees), c.center)
    comp.Placement = parent.inverse().multiply(turn.multiply(comp.getGlobalPlacement()))
    g.center = turn.multVec(g.center)
    g.tooth = App.Rotation(c.axis, degrees).multVec(g.tooth)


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


def _fit(g, c, p, a):
    """Wo käme g (Bezugspunkt p in der Ebene) hin, um mit c zu kämmen? (Abweichung, neuer Bezugspunkt) oder None"""
    kinds = (g.kind, c.kind)
    cc = _planar(c.center, a)
    if kinds in (("spur", "spur"), ("spur", "ring"), ("ring", "spur")):
        if "ring" in kinds and _pair(g, c, "ring")[0].z - _pair(g, c, "spur")[0].z < RING_GAP:
            return None
        aw = center_distance(g, c)
        d = p - cc
        return abs(d.Length - aw), cc + _unit(d, _planar(V(1, 0, 0), a)) * aw
    if kinds == ("spur", "rack"):
        x, y = _in_rack(c, p + a * c.center.dot(a))
        if not 0 <= x <= c.length:
            return None
        aw = center_distance(g, c)
        return abs(y - aw), cc + c.tooth * x + c.y * aw
    if kinds == ("rack", "spur"):
        d = cc - p
        x, y = d.dot(g.tooth), d.dot(g.y)
        if not 0 <= x <= g.length:
            return None
        aw = center_distance(c, g)
        return abs(y - aw), p + g.y * (y - aw)
    return None


def _ghost(g, spot, level, a):
    """g, wie es an spot auf Höhe level läge (nur im Speicher)"""
    q = copy.copy(g)
    q.center = spot + a * (level + g.center.dot(a) - g.span(a)[0])
    return q


def _nudge(g, amount):
    """im Speicher ein wenig bewegen (Grad bzw. mm)"""
    if g.rack:
        g.center = g.center + g.tooth * amount
    else:
        g.tooth = App.Rotation(g.axis, amount).multVec(g.tooth)


def _phase_fix(c, g):
    """wie weit g sich bewegen muss (eigene Einheiten), damit Zahn in Lücke von c greift"""
    e0 = phase_error(c, g)
    q = copy.copy(g)
    _nudge(q, 1e-3)
    de = _wrap(phase_error(c, q) - e0)
    return -e0 * 1e-3 / de if abs(de) > 1e-12 else 0.0


def place(doc, name, point, gs=None, ignore=()):
    """Baukasten-Teil name (mit allem, was darauf steckt) an point schieben (Rad: seine Mitte, Zahnstange: ihr Anfang).
    Liegt point auf der Mitte eines Stirnrads, kommt es obendrauf (gleiche Achse, dreht fest mit); kommt es an ein
    passendes Teil heran, rastet es ein: genauer Abstand, auf dessen Höhe, Zahn in Lücke. Sonst liegt es auf der
    Grundebene. Rückgabe: was geschah {"snap": Name oder "", "stack": Name oder "", "ratio": Drehzahl gegenüber dem
    Partner (None bei Zahnstangen), "clash": [Namen]}. ignore: Namen, die beim Einrasten nicht im Weg sind (sie rücken
    gleich selbst nach, resnap)"""
    gs = gs or gears(doc)
    g = [q for q in gs if q.name == name][0]
    if not g.own:
        raise ValueError("Only gears in their own component can be moved")
    if g.kind in ("bevel", "worm", "disc", "pinring", "shaft"):  # steht schräg, liegt quer, kreist: bleibt, wie gelegt
        raise ValueError("Bevel gears and worms stay where their pair was laid")
    a = g.axis
    group = column(gs, g)
    others = [q for q in gs if q not in group and parallel(q, g)]
    p = _planar(point, a)
    level, target, snap, stack = 0.0, p, None, None
    single = len(group) == 1
    lo, hi = g.span(a)
    if g.kind in ("spur", "pulley"):  # Stirnräder und Scheiben stapeln (ein Hohlrad um ein Rad ist kein Stapel)
        for c in others:
            if c.kind in ("spur", "pulley") and _planar(c.center, a).sub(p).Length < 0.4 * c.r:
                top = _top(others, c, a)
                stack, target, level = top, _planar(top.center, a), top.span(a)[1]
                break
    if stack is None:
        reach = max(3.0, 3 * g.m)
        best = []
        for c in others:
            if not same_kind(g, c):
                continue
            clo, chi = c.span(a)
            if not single and min(hi, chi) - max(lo, clo) <= EPS:
                continue  # eine Säule bleibt auf ihrer Höhe
            fit = _fit(g, c, p, a)
            if fit and fit[0] < reach:
                best.append((fit[0], fit[1], c))
        best.sort(key=lambda t: t[0])
        for _, spot, c in best:
            lvl = c.span(a)[0] if single else lo
            ghost = _ghost(g, spot, lvl, a)
            if not any(clashes(ghost, o, phase=False) for o in gs if o not in group and o is not c and o.name not in ignore):
                snap, target, level = c, spot, lvl
                break
        if snap is None and not single:
            level = lo
    belt = ""
    if stack is None and snap is None and g.kind == "pulley":  # Riemen: Abstand rastet auf ganze Riemenzähne
        partners = [q for b1, b2 in belted(gs) for q in (b1, b2) if g in (b1, b2) and q is not g and q not in group]
        if partners:
            q = partners[0]
            qc = _planar(q.center, a)
            ghost = _ghost(g, target, level, a)
            teeth = max(round(belt_length(ghost, q) / GT2), 1)
            target = qc + _unit(target - qc, _planar(V(1, 0, 0), a)) * belt_distance(g, q, teeth)
            belt = q.name
    delta = target + a * (level - lo) - _planar(g.center, a)
    for q in group:  # der Stapel geht mit
        _move(q, delta)
    _set_partner(g.obj, "%s %.6f" % (snap.name, center_distance(snap, g)) if snap is not None else "")
    if snap is not None and not hands_fit(snap, g):  # schräge Zähne: Hand umstellen (außen gegenläufig, sonst gleich)
        g.obj.HelixAngle = -g.beta
        doc.recompute()
        g.beta = -g.beta
    if snap is not None:  # Zahn in Lücke: das gezogene Teil samt Stapel ein wenig weiterbewegen
        amount = _phase_fix(snap, g)
        for q in group:
            move(q, amount * (1.0 if q.rack else q.axis.dot(g.axis)))
    gs = gears(doc)
    me = [q for q in gs if q.name == name][0]
    ratio = None
    if snap is not None and not snap.rack and not g.rack:
        ratio = abs(_ratio(snap, g))
    return {"snap": snap.name if snap else "", "stack": stack.name if stack else "", "ratio": ratio,
            "clash": sorted({o.name for o in gs if o.name != name and clashes(me, o)}),
            "belt": belt_text(me, [q for q in gs if q.name == belt][0]) if belt else ""}


def _set_partner(obj, text):
    """F8: woran das Rad eingerastet ist und mit welchem Achsabstand ("Gear001 30.000000"); resnap() rastet neu ein,
    wenn sich der Abstand durch andere Zähnezahlen ändert (Konfiguration)"""
    if "Partner" not in obj.PropertiesList:
        if not text:
            return
        obj.addProperty("App::PropertyString", "Partner", "Gear", "Gear it snapped to and the centre distance (F8)")
        obj.setPropertyStatus("Partner", "Hidden")
    if obj.Partner != text:
        obj.Partner = text


_following = False


def resnap(doc):
    """F8: nach dem Neuberechnen (AppDesign ruft es, wenn ein Rad einen Partner hat): Räder, deren Achsabstand zum
    Partner sich geändert hat (eine Konfiguration schaltet die Zähnezahl um), rasten wieder ein, in derselben Richtung
    vom Partner aus, samt Stapel. Hat nur die Lage sich geändert (von Hand verschoben), bleibt alles, wie es ist"""
    global _following
    if _following:
        return
    _following = True
    try:
        gs = gears(doc)
        partner = {o.Name: getattr(o, "Partner", "").partition(" ")[0] for o in doc.Objects if o.TypeId == "Design::Primitive"}

        def followers(n):  # was an n hängt (auch über mehrere Räder): rückt danach selbst nach, ist also nicht im Weg
            out, todo = set(), [n]
            while todo:
                x = todo.pop()
                new = {k for k, v in partner.items() if v == x and k not in out}
                out |= new
                todo += new
            return out
        for o in doc.Objects:
            text = getattr(o, "Partner", "") if o.TypeId == "Design::Primitive" else ""
            if not text:
                continue
            by = {g.name: g for g in gs}
            name, _, was = text.partition(" ")
            g, c = by.get(o.Name), by.get(name)
            if g is None or c is None or not g.own or g.rack or c.rack or not same_kind(g, c):
                continue
            need = center_distance(c, g)
            if abs(need - float(was or 0)) < 1e-6:
                continue
            a = c.axis
            d = _planar(g.center - c.center, a)
            d = d * (1 / d.Length) if d.Length > 1e-9 else _planar(c.tooth, a)
            place(doc, g.name, _planar(c.center, a) + d * need, gs, followers(g.name))
            gs = gears(doc)
    finally:
        _following = False


def bore_for(m, z):
    """Achsloch: 5 mm, bei kleinen Rädern so viel, dass um das Loch noch Fleisch bleibt (in halben Millimetern)"""
    root = m * z - 2.5 * m
    return min(5.0, math.floor(root * 0.6 * 2) / 2)


LABELS = {"spur": ("Gear %d", "Zahnrad %d"), "ring": ("Ring Gear %d", "Hohlrad %d"), "rack": ("Rack %d", "Zahnstange %d"),
          "pulley": ("Pulley GT2 %d", "Riemenscheibe GT2 %d"), "bevel": ("Bevel Gear %d", "Kegelrad %d"),
          "worm": ("Worm %d-start", "Schnecke %d-gängig")}
TYPES = {v: k for k, v in KINDS.items()}


def add(doc, teeth, module=1.0, height=6.0, at=None, de=None, shift=0.0, kind="spur", helix=0.0, herringbone=False):
    """Baukasten-Teil: eigene Komponente mit Körper aus einem Zahnrad-Schritt. Ohne at rastet es am zuletzt gelegten
    Stirnrad gleichen Moduls ein (ein Rad rechts daneben, sonst ringsum, wo Platz ist; eine Zahnstange darunter; ein
    Hohlrad drumherum); ganz ohne Räder liegt es im Ursprung. Eine Riemenscheibe (F3b) kommt rechts neben die zuletzt
    gelegte und bekommt gleich einen Riemen zu ihr (Abstand auf ganze Riemenzähne)"""
    import Design
    de = _de(de)
    everything = gears(doc)
    before = [g for g in everything if g.own and g.kind == "spur" and abs(g.m - module) < 1e-9
              and abs(abs(g.beta) - abs(helix)) < 1e-6 and g.double == bool(herringbone)]
    comp = Design.newComponent(Design.root(doc))
    _label(comp, LABELS[kind][de] % teeth)
    f = doc.addObject("Design::Primitive", "Gear")
    comp.addObject(f)
    Design.addToTimeline(f)
    f.Type = TYPES[kind]
    f.Module, f.Teeth, f.Height = module, teeth, height
    f.HelixAngle, f.Herringbone = helix, herringbone
    if kind == "spur":
        f.ProfileShift, f.Bore = shift, bore_for(module, teeth)
    elif kind == "pulley":  # 6 mm breiter GT2-Riemen: 7 mm Zahnbreite, Achsloch wie bei Rädern
        f.Height, f.Bore = max(height, 7.0), min(5.0, math.floor((teeth * GT2 / math.pi - 2.5) * 0.6 * 2) / 2)
    else:
        f.Back = max(3.0, 2 * module)
    f.Backlash = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD").GetFloat("PrintFitNormal", 0.2)
    body = Design.newBody(f)
    _label(body, comp.Label)
    _label(f, comp.Label)
    doc.recompute()
    pulleys = [g for g in everything if g.own and g.kind == "pulley"]
    if at is None and kind == "pulley" and pulleys:
        last = pulleys[-1]
        me = [g for g in gears(doc) if g.obj == f][0]
        set_belt(doc, f.Name, last.name)
        place(doc, f.Name, _planar(last.center, last.axis) + V(1, 0, 0) * (3 * (last.r + me.r) + 10))
    elif at is None and before and kind != "pulley":
        last = before[-1]
        gs = gears(doc)
        me = [g for g in gs if g.obj == f][0]
        a = last.axis
        lc = _planar(last.center, a)
        if kind == "rack":  # mittig unter das Rad
            at = lc - me.y * center_distance(last, me) - me.tooth * (me.length / 2)
        elif kind == "ring":  # drumherum, das Rad sitzt rechts im Ring
            at = lc - V(1, 0, 0) * center_distance(last, me)
        else:
            aw = center_distance(last, me)
            for k in range(12):
                spot = lc + App.Rotation(a, -30 * k).multVec(V(1, 0, 0)) * aw
                if not any(clashes(_ghost(me, spot, last.span(a)[0], a), o, phase=False)
                           for o in gs if o.name not in (me.name, last.name)):
                    at = spot
                    break
            at = at if at is not None else lc + V(aw, 0, 0) * 2
        place(doc, f.Name, at)
    elif at is not None:
        if kind == "rack":  # at ist die Mitte der Stange (dort, wo sie aus dem Panel fiel)
            me = [g for g in gears(doc) if g.obj == f][0]
            at = at - me.tooth * (me.length / 2)
        place(doc, f.Name, at)
    elif everything:  # nichts Passendes da: frei rechts neben alles, statt in andere hinein
        me = [g for g in gears(doc) if g.obj == f][0]
        x0 = max(g.center.x + max(g.ra, g.length) for g in everything)
        place(doc, f.Name, V(x0 + me.ra + 10, 0, 0))
    return f


def remove(doc, name):
    """Rad zurück in den Kasten: seine Komponente fällt weg (mit ihr Riemen, die zu ihr liefen)"""
    import Design
    g = [q for q in gears(doc) if q.name == name][0]
    for q in gears(doc):
        if getattr(q.obj, "Belt", "") == name:
            q.obj.Belt = ""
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


def _up(v):
    """Vorzeichen, mit dem ein Teil von oben gesehen dreht (waagrechte Achse: wie sie liegt)"""
    return 1.0 if v.z >= 0 else -1.0


def ratio_text(r, de=None):
    """Verhältnis der Drehzahlen als „1 : 2“ (langsamer) oder „3 : 1“ (schneller)"""
    r, de = abs(r), _de(de)
    return "1 : " + _num(1 / r, de) if r <= 1 else _num(r, de) + " : 1"


def _rate(g, rpm):
    """eigene Einheiten je Sekunde, wenn g mit rpm läuft (Rad: U/min, positiv im Uhrzeigersinn von oben;
    Zahnstange: mm/s entlang der Stange)"""
    return rpm if g.rack else -rpm * 6.0 * _up(g.axis)


def _shown(g, rate):
    """eigene Einheiten je Sekunde zurück in U/min (im Uhrzeigersinn von oben) bzw. mm/s"""
    return rate if g.rack else -rate / 6.0 * _up(g.axis)


def speeds(doc, name, rpm, gs=None):
    """Tempo je Teil, wenn name mit rpm läuft (Rad: U/min, positiv im Uhrzeigersinn von oben; Zahnstange: mm/s):
    {Name: Tempo mit Vorzeichen} und ob die Kette klemmt"""
    gs = gs or gears(doc)
    by = {g.name: g for g in gs}
    ratio, jam = train(gs, by[name])
    rate = _rate(by[name], rpm)
    return {n: _shown(by[n], rate * r) for n, r in ratio.items()}, jam


def step(doc, name, rpm, seconds):
    """Animation: name läuft seconds lang mit rpm (bzw. mm/s), die Kette mit"""
    gs = gears(doc)
    g = [q for q in gs if q.name == name][0]
    return turn(doc, name, _rate(g, rpm) * seconds, gs)


def speed_text(value, de=None, rack=False):
    de = _de(de)
    if rack:
        return "%s %s mm/s" % ("→" if value >= 0 else "←", _num(abs(value), de))
    return "%s %s %s" % ("↻" if value >= 0 else "↺", _num(abs(value), de), "U/min" if de else "rpm")


def summary(doc, name, de=None, gs=None):
    """eine Zeile fürs Panel: wie viele Teile mitlaufen, Verhältnis zum langsamsten und zum schnellsten Rad"""
    gs, de = gs or gears(doc), _de(de)
    by = {g.name: g for g in gs}
    if name not in by:
        return ""
    drive = cycloid_drive(by[name], gs)
    if drive is not None:
        ring = drive[1]
        return ("Zykloid: die Scheibe dreht %s gegen die Kurbel" if de else "Cycloid: the disc turns %s against the crank") % \
            ratio_text(1 / (ring.z - 1), de)
    ratio, jam = train(gs, by[name])
    if jam and any(g.kind == "worm" and g.gamma < SELF_LOCK and g.name not in ratio for g in gs):
        return "Die Schnecke sperrt: sie ist selbsthemmend, das Rad kann sie nicht drehen" if de else \
            "The worm locks: it is self-locking, the wheel cannot turn it"
    if jam:
        return "Die Kette klemmt: eine Schleife dreht gegen sich selbst" if de else \
            "The train jams: a loop turns against itself"
    others = [n for n in ratio if n != name]
    if not others:
        return ("%s dreht allein" if de else "%s turns alone") % by[name].label()
    if len(others) == 1:
        text = "1 Teil läuft mit" if de and by[others[0]].rack else "1 Rad dreht mit" if de else \
            "1 part moves with it" if by[others[0]].rack else "1 gear turns with it"
    else:
        text = ("%d Teile laufen mit" if de else "%d parts move with it") % len(others) \
            if any(by[n].rack for n in others) else ("%d Räder drehen mit" if de else "%d gears turn with it") % len(others)
    wheels = [abs(ratio[n]) for n in others if not by[n].rack and abs(ratio[n]) > 1e-12]  # gehaltene drehen nicht
    if wheels and not by[name].rack:
        slow, fast = min(wheels), max(wheels)
        text += " · " + ratio_text(slow, de)
        if abs(fast - slow) > 1e-9:
            text += (" bis " if de else " to ") + ratio_text(fast, de)
    for a, b in belted(gs):  # eine Scheibe nennt ihren Riemen: Länge und Zähne zum Bestellen
        if name in (a.name, b.name):
            text += "\n" + belt_text(a, b, de)
    return text


def listing(doc):
    """fürs 3D-Fenster: je Teil Name, Art, Zähne, Mitte der Oberseite (Zahnstange: Anfang der Teilgeraden oben), Achse,
    Außenradius (Hohlrad: Kranz), Innenradius (Hohlrad), Richtungen und Maße der Zahnstange, ob es sich schieben lässt"""
    out = []
    vec = lambda v: [v.x, v.y, v.z]
    gs = gears(doc)
    belts = {a.name: b for a, b in belted(gs)}
    for g in gs:
        top = g.center + g.axis * g.h
        item = {"name": g.name, "kind": g.kind, "z": g.z, "top": vec(top), "axis": vec(g.axis), "ra": g.ra,
                "inner": g.inner, "x": vec(g.tooth), "y": vec(g.y), "length": g.length, "ymin": g.ymin, "ymax": g.ymax,
                "own": g.own, "held": g.held}
        if g.kind == "worm":  # quer liegend: von oben ein Rechteck wie eine Zahnstange, Ziehen entlang dreht sie
            up = _unit(_planar(V(0, 0, 1), g.axis), g.y)
            side = up.cross(g.axis)
            item.update({"top": vec(g.center + up * g.ra), "axis": vec(up), "x": vec(g.axis), "y": vec(side),
                         "length": g.h, "ymin": -g.ra, "ymax": g.ra, "lead": g.lead})
        if g.name in belts:  # Riemen dieser Scheibe: Weg um beide Teilkreise und was er ist
            item["belt"] = [vec(v) for v in belt_path(g, belts[g.name])]
            item["belttext"] = belt_text(g, belts[g.name])
        out.append(item)
    return out


def belt_path(a, b, n=24):
    """Punkte des offenen Riemens um die Teilkreise von a und b, auf halber Höhe von a (für die Anzeige)"""
    ax = a.axis
    level = a.center.dot(ax) + a.h / 2
    c1, c2 = _planar(a.center, ax), _planar(b.center, ax)
    d = (c2 - c1).Length
    if d < abs(a.r - b.r) + 1e-6:
        return []
    u = _unit(c2 - c1, V(1, 0, 0))
    v = ax.cross(u)
    phi = math.asin((a.r - b.r) / d)
    t = math.pi / 2 + phi  # Winkel (von u aus) der Berührpunkte am Rand
    at = lambda c, r, w: c + u * (r * math.cos(w)) + v * (r * math.sin(w)) + ax * level
    pts = [at(c1, a.r, t + (2 * math.pi - 2 * t) * k / n) for k in range(n + 1)]  # um a herum, außen
    pts += [at(c2, b.r, -t + 2 * t * k / n) for k in range(n + 1)]  # um b herum
    return pts


def belt_toggle(doc, at=None, de=None):
    """Riemen an oder ab. Mit at: an die Scheibe dort (zur nächsten anderen auf gleicher Höhe), ohne: zwischen den
    beiden zuletzt gelegten Scheiben. Rückgabe: was geschah, fürs Panel"""
    de = _de(de)
    gs = gears(doc)
    pulleys = [g for g in gs if g.kind == "pulley"]
    if at is not None:
        hit = [g for g in pulleys if _planar(g.center - at, g.axis).Length <= g.ra]
        if not hit:
            return "Leg den Riemen auf eine Riemenscheibe" if de else "Drop the belt on a pulley"
        a = hit[0]
        others = [g for g in pulleys if g is not a and parallel(g, a) and overlap(g, a) > EPS]
        if not others:
            return "Es fehlt eine zweite Riemenscheibe" if de else "A second pulley is missing"
        b = min(others, key=lambda g: distance(a, g))
    else:
        if len(pulleys) < 2:
            return "Leg erst zwei Riemenscheiben" if de else "Lay two pulleys first"
        a, b = pulleys[-1], pulleys[-2]
    pairs = [(x.name, y.name) for x, y in belted(gs)]
    if (a.name, b.name) in pairs or (b.name, a.name) in pairs:
        set_belt(doc, a.name, "")
        set_belt(doc, b.name, "")
        return "Riemen abgenommen" if de else "Belt taken off"
    set_belt(doc, a.name, b.name)
    if a.own:
        place(doc, a.name, a.center)  # Abstand auf ganze Riemenzähne
    gs = gears(doc)
    by = {g.name: g for g in gs}
    return belt_text(by[a.name], by[b.name], de)


def place_text(result, de=None):
    """Kapsel beim Schieben: (Text, schlecht?)"""
    de = _de(de)
    if result["clash"]:
        return ("Stößt an" if de else "Bumps into another gear"), True
    if result["stack"]:
        return ("Gestapelt: dreht fest mit" if de else "Stacked: turns along"), False
    if result["snap"]:
        text = "Rastet ein" if de else "Snaps in"
        return text + (" · " + ratio_text(result["ratio"], de) if result["ratio"] else ""), False
    if result.get("belt"):
        return result["belt"], False
    return "", False


def teeth(doc):
    """Lage je Teil (erster Zahn, Bezugspunkt) vor einer Bewegung von außen (Gelenk beim Animieren)"""
    return {g.name: (g.tooth, g.center) for g in gears(doc)}


def follow(doc, before):
    """Teile, die sich seit before (teeth) bewegt haben (Rad gedreht, Zahnstange geschoben), ohne dass ihre Kette
    mitkam, nehmen sie mit. So bewegt ein Gelenk beim Animieren das ganze Getriebe. False, wenn die Kette klemmt"""
    gs = gears(doc)
    by = {g.name: g for g in gs}
    for g in gs:
        if g.name not in before:
            continue
        tooth, center = before[g.name]
        amount = (g.center - center).dot(g.tooth) if g.rack else math.degrees(_angle(tooth, g.tooth, g.axis))
        if abs(amount) < 1e-9:
            continue
        ratio, jam = train(gs, g)
        if jam:
            return False
        for n, r in ratio.items():
            if n != g.name:
                move(by[n], amount * r)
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


def lay_train(doc, speed, module=1.0, height=6.0, distance=None, de=None, helix=0.0, herringbone=False):
    """Räder für speed hinlegen (rechts neben allem, was schon da ist), eingerastet und gestapelt. Rückgabe: Name des
    Antriebs und eine Zeile fürs Panel"""
    de = _de(de)
    stages = design_train(speed, module, distance)
    gs = gears(doc)
    x0 = max((g.center.x + max(g.ra, g.length) for g in gs), default=-1e9)
    start = V(0, 0, 0) if x0 < -1e8 else V(x0 + module * ZMAX / 2 + 10, 0, 0)
    style = {"helix": helix, "herringbone": herringbone}  # schräg: die Hand stellt das Einrasten
    first = add(doc, stages[0][0], module, height, at=start, de=de, shift=stages[0][2] / 2, **style)
    driven = None
    for i, (a, b, x) in enumerate(stages):  # Verschiebung (nur mit Achsabstand) halb und halb: keine spitzen Köpfe
        drive = first if i == 0 else add(doc, a, module, height, at=_one(doc, driven).center, de=de, **style)
        gd = _one(doc, drive.Name)
        driven = add(doc, b, module, height, shift=x / 2, de=de,
                     at=gd.center + V(center_distance(gd, _plain(b, module, x / 2)), 0, 0), **style).Name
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
    """Stirnrad, das es noch nicht gibt: nur, was center_distance braucht"""
    kind = "spur"

    def __init__(self, z, m, x):
        self.z, self.m, self.x = z, m, x


def _one(doc, name):
    return [g for g in gears(doc) if g.name == name][0]


# --- F6 Drehverhalten: Drehmoment, Spiel, stoßen die Zähne beim Drehen? -----------------------------------------------
def _power_unit(kind):
    """für die Leistung: Bogenmaß je Grad (alles, was dreht), Meter je mm (Zahnstange)"""
    return 1e-3 if kind == "rack" else math.pi / 180


def _paths(gs, driver):
    """je Teil der Kette: Bewegung je Bewegung des Antriebs, Zahl der Eingriffe auf dem Weg dorthin und das Spiel, das
    sich bis dorthin ansammelt, wenn der Antrieb festgehalten wird (Rad: Grad, Zahnstange: mm). Spiel je Eingriff:
    Flankenspiel beider Teile am Teilkreis, umgerechnet aufs getriebene; weiter hinten wächst es mit der Übersetzung"""
    edges = links(gs)
    out = {driver.name: (1.0, 0, 0.0)}
    todo = [driver.name]
    while todo:
        n = todo.pop(0)
        r, meshes_, play = out[n]
        for a, b, k in edges:
            if n not in (a.name, b.name):
                continue
            this, other = (a, b) if n == a.name else (b, a)
            if other.name in out:
                continue
            ro = r * (k if n == a.name else 1 / k)
            if stacked(a, b):  # gleiche Welle
                out[other.name] = (ro, meshes_, play)
            elif not meshes(a, b):  # Riemen: kein Flankenspiel, aber eine Stufe mit Verlust
                out[other.name] = (ro, meshes_ + 1, play * abs(ro / r))
            else:
                j = this.obj.Backlash.Value + other.obj.Backlash.Value
                new = j if other.rack else math.degrees(j / other.r)
                out[other.name] = (ro, meshes_ + 1, play * abs(ro / r) + new)
            todo.append(other.name)
    # F4: mit Steg oder festgehaltenen Teilen stimmen die Verhältnisse nur aus dem Gleichungssystem (Planeten laufen
    # mit dem Steg um); der Steg selbst hängt an keinem Eingriff, er bekommt die Stufen seiner Planeten
    ratio, _ = train(gs, driver)
    for n, r in ratio.items():
        steps, play = out[n][1:] if n in out else (max((v[1] for v in out.values()), default=0) + 1, 0.0)
        out[n] = (r, steps, play)
    return {n: v for n, v in out.items() if n in ratio}


def loads(doc, name, rpm, torque=0.0, efficiency=0.98, gs=None):
    """{Name: (Tempo, Moment, Spiel)}: Tempo in U/min bzw. mm/s (wie speeds), Moment in N·m bzw. Kraft in N an der
    Zahnstange (am Antrieb torque, ist er eine Zahnstange, in N), Spiel in Grad bzw. mm. Das Moment wächst, wie das
    Tempo fällt, je Eingriff um den Wirkungsgrad gemindert. Ehrlich: kinematisch und statisch, ohne Trägheit und Reibung
    außer dem Wirkungsgrad"""
    gs = gs or gears(doc)
    by = {g.name: g for g in gs}
    d = by[name]
    rate = _rate(d, rpm)
    out = {}
    for n, (r, k, play) in _paths(gs, d).items():  # gehalten (r = 0): trägt, dreht aber nicht, kein Moment ausgewiesen
        moment = torque * _power_unit(d.kind) / (abs(r) * _power_unit(by[n].kind)) * efficiency ** k if abs(r) > 1e-12 else 0.0
        out[n] = (_shown(by[n], rate * r), moment, play)
    return out


def interference(doc, name, samples=8, gs=None):
    """Stoßen Zähne beim Laufen? Je Eingriff der Kette die echten Körper (mit allem, was später an ihnen geändert
    wurde) über eine Teilung in samples Schritten mitbewegen und schneiden. [(Teil, Teil, mm³, wo beim ersten)];
    leer = läuft frei. Nur Teile mit eigener Komponente (die anderen tragen fremde Körper mit)"""
    import DesignSheet
    gs = gs or gears(doc)
    by = {g.name: g for g in gs}
    ratio, jam = train(gs, by[name])
    hits = []

    def moved(shape, g, amount):
        s = shape.copy()
        if g.rack:
            s.translate(g.tooth * amount)
        else:
            s.rotate(g.center, g.axis, amount)
        return s

    for a, b, k in links(gs):
        if not meshes(a, b) or a.name not in ratio or not (a.own and b.own):  # gestapelt, Riemen: berühren sich nicht
            continue
        sa, sb = (DesignSheet.world_shape(_bodies(g.comp)[0]) for g in (a, b))
        pitch = math.pi * a.m if a.rack else 360.0 / a.z
        worst = (0.0, 0.0)
        for s in range(samples):
            da = pitch * s / samples
            v = moved(sa, a, da).common(moved(sb, b, da * k)).Volume
            if v > worst[0]:
                worst = (v, da)
        if worst[0] > 0.01:
            hits.append((a.name, b.name, round(worst[0], 3), round(worst[1], 2)))
    return hits


def torque_text(nm, de=None, rack=False):
    de = _de(de)
    if rack:
        return "%s N" % _num(nm, de)
    return "%s N·m" % _num(nm, de) if nm >= 0.01 else "%s N·mm" % _num(nm * 1000, de)


def captions(doc, name, rpm, torque=0.0, efficiency=0.98, de=None):
    """Kapsel je Teil beim Laufen: „↻ 15 U/min · 1,96 N·m · ✓ 2,4×“, an der Zahnstange „→ 12 mm/s · 80 N“ (Moment und
    ob der Zahn hält (F7) nur, wenn eins am Antrieb anliegt)"""
    de = _de(de)
    gs = gears(doc)
    by = {g.name: g for g in gs}
    held = strength(doc, name, torque, efficiency, gs) if torque > 0 else {}
    return {n: ("gehalten" if de else "held") if by[n].held and n != name else
            speed_text(s, de, by[n].rack) + (" · " + torque_text(t, de, by[n].rack) if torque > 0 else "")
            + (" · " + strength_text(held[n][1], de) if n in held else "")
            for n, (s, t, _) in loads(doc, name, rpm, torque, efficiency, gs).items()}


def play_text(doc, name, de=None):
    """Spiel am Abtrieb (dem Teil mit den meisten Eingriffen davor, bei gleich vielen dem langsamsten), wenn der
    Antrieb festgehalten wird"""
    de = _de(de)
    gs = gears(doc)
    by = {g.name: g for g in gs}
    if name not in by:  # das Rad ist weg (zurückgelegt, gelöscht)
        return ""
    paths = _paths(gs, by[name])
    if len(paths) < 2:
        return ""
    out = min((n for n in paths if n != name), key=lambda n: (-paths[n][1], abs(paths[n][0])))  # am weitesten weg
    unit = " mm" if by[out].rack else "°"
    return ("Spiel am Abtrieb (%s): %s%s" if de else "Play at the output (%s): %s%s") % (by[out].label(),
                                                                                         _num(paths[out][2], de), unit)


def check_text(doc, name, de=None):
    """vor dem Laufen: stoßen Zähne? (Text, [Teile]); leer, wenn alles frei läuft"""
    de = _de(de)
    hits = interference(doc, name)
    if not hits:
        return "", []
    by = {g.name: g for g in gears(doc)}
    a, b, _, at = hits[0]
    where = _num(at, de) + (" mm" if by[a].rack else "°")
    text = ("Zähne von %s und %s stoßen bei %s" if de else "Teeth of %s and %s collide at %s") % (
        by[a].label(), by[b].label(), where)
    return text, sorted({n for h in hits for n in h[:2]})


# --- F7 Hält der Zahn? Zahnfußspannung nach Lewis --------------------------------------------------------------------
# Formfaktor Y nach Lewis (20°, Normalverzahnung) über der Zähnezahl; Zahnstange und Hohlrad wie die Stange
LEWIS = [(12, 0.245), (13, 0.261), (14, 0.277), (15, 0.290), (16, 0.296), (17, 0.303), (18, 0.309), (19, 0.314),
         (20, 0.322), (21, 0.328), (22, 0.331), (24, 0.337), (26, 0.346), (28, 0.353), (30, 0.359), (34, 0.371),
         (38, 0.384), (43, 0.397), (50, 0.409), (60, 0.422), (75, 0.435), (100, 0.447), (150, 0.460), (300, 0.472)]
RACK_Y = 0.485
# zulässige Biegespannung in MPa für gedruckte Räder, flach gedruckt (Schichten quer zur Achse): grob ein Drittel bis
# die Hälfte der Zugfestigkeit in der Schichtebene. ponytail: Richtwerte aus Maker-Messungen, kein Datenblatt; quer
# zu den Schichten gedruckt hält ein Zahn weniger als die Hälfte (siehe A2)
ALLOWED = {"PLA": 25.0, "PETG": 20.0, "ABS": 17.0, "ASA": 18.0, "Nylon": 25.0, "TPU": 5.0, "PP": 10.0}


def lewis_y(z):
    if z <= LEWIS[0][0]:
        return LEWIS[0][1]
    for (z0, y0), (z1, y1) in zip(LEWIS, LEWIS[1:]):
        if z <= z1:
            return y0 + (y1 - y0) * (z - z0) / (z1 - z0)
    return LEWIS[-1][1]


def material():
    """Filament aus den Einstellungen der Druckschätzung (A1)"""
    name = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD").GetString("EstimateMaterial", "PLA")
    return name if name in ALLOWED else "PLA"


def tooth_stress(g, torque):
    """Zahnfußspannung in MPa, wenn am Rad g das Moment torque (N·m) anliegt (Zahnstange: Kraft in N).
    σ = F / (b · m · Y), F am Teilkreis. ponytail: schräge Zähne wie gerade gerechnet (etwas vorsichtig)"""
    force = torque if g.rack else torque * 1000 / g.r
    y = RACK_Y if g.kind in ("rack", "ring") else lewis_y(g.z)
    return force / (g.h * g.m * y)


def strength(doc, name, torque, efficiency=0.98, gs=None):
    """{Name: (Spannung MPa, Sicherheit)} je Rad der Kette (Riemenscheiben nicht: dort trägt der Riemen)"""
    gs = gs or gears(doc)
    by = {g.name: g for g in gs}
    allowed = ALLOWED[material()]
    out = {}
    for n, (_, t, _) in loads(doc, name, 30, torque, efficiency, gs).items():
        g = by[n]
        if g.kind in ("pulley", "carrier", "disc", "pinring", "shaft") or t <= 0:  # Riemen, Zapfen, Zykloid: kein Lewis
            continue
        s = tooth_stress(g, t)
        out[n] = (s, allowed / s if s > 0 else float("inf"))
    return out


def strength_text(factor, de=None):
    """„✓ 2,4×“ hält, „≈ 1,2×“ knapp, „⚠ 0,6×“ bricht (Text sagt es, Farbe nie allein)"""
    de = _de(de)
    if factor >= 1.5:
        return "✓ %s×" % _num(factor, de)
    if factor >= 1.0:
        return ("≈ %s× knapp" if de else "≈ %s× tight") % _num(factor, de)
    return ("⚠ %s× bricht" if de else "⚠ %s× breaks") % _num(factor, de)


def advice(doc, name, torque, efficiency=0.98, de=None):
    """fürs Panel: das schwächste Rad und was es halten ließe (Dicke oder nächstes Modul, Sicherheit 1,5)"""
    de = _de(de)
    gs = gears(doc)
    by = {g.name: g for g in gs}
    if name not in by or torque <= 0:
        return ""
    res = strength(doc, name, torque, efficiency, gs)
    if not res:
        return ""
    weakest = min(res, key=lambda n: res[n][1])
    s, factor = res[weakest]
    g = by[weakest]
    text = ("Schwächstes Rad: %s %s (%s)" if de else "Weakest gear: %s %s (%s)") % (
        g.label(), strength_text(factor, de), material())
    if factor < 1.5:
        need = g.h * 1.5 / factor  # Spannung fällt mit der Dicke
        larger = [m for m in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0) if m > g.m]
        fix = ("Dicke %s mm" if de else "thickness %s mm") % _num(math.ceil(need), de)
        for m in larger:  # gleiche Zähne, größeres Modul: Kraft sinkt mit r, Spannung mit m
            if factor * (m / g.m) ** 2 >= 1.5:
                fix += (" oder Modul %s" if de else " or module %s") % _num(m, de)
                break
        text += (" · hält mit " if de else " · holds with ") + fix
    return text


# --- F4 Planetengetriebe ------------------------------------------------------------------------------------------
def design_planetary(speed, module=1.0, planets=3):
    """Zähne für ein Planetengetriebe, Hohlrad fest, Antrieb Sonne, Abtrieb Steg: Drehzahl Steg / Sonne = zs / (zs + zr).
    Bedingungen: zr = zs + 2 zp, (zs + zr) / Planeten ganzzahlig (gleich verteilt montierbar), Planeten berühren sich
    nicht, jedes Rad mindestens 12 Zähne. Rückgabe (zs, zp, zr); bei gleichem Fehler das kleinste"""
    if speed is None or not 0 < speed < 1:
        raise ValueError("A planetary gear runs slower, type a ratio like 1:5")
    best = None
    for zs in range(ZMIN, ZMAX + 1):
        for zp in range(ZMIN, ZMAX + 1):
            zr = zs + 2 * zp
            if (zs + zr) % planets:
                continue
            a = module * (zs + zp) / 2
            if a * math.sin(math.pi / planets) <= module * (zp / 2 + 1) + 0.5:  # Planeten stießen aneinander
                continue
            key = (round(abs(zs / (zs + zr) - speed) / speed, 9), zr)
            if best is None or key < best[0]:
                best = (key, (zs, zp, zr))
    if best is None:
        raise ValueError("No planetary gear fits these numbers")
    return best[1]


def lay_planetary(doc, speed, module=1.0, height=6.0, planets=3, de=None, helix=0.0, herringbone=False):
    """Planetengetriebe hinlegen, rechts neben das, was schon da ist: Sonne in der Mitte, Planeten eingerastet, Hohlrad
    drumherum (festgehalten), darunter der Steg mit Zapfen (Abtrieb). Pfeilverzahnt ohne Steg und ohne Halten: das
    Lager zum Drucken in einem Stück (Gear Bearing), es dreht sich, wie es liegt. Rückgabe: Name der Sonne, Text"""
    import Design
    de = _de(de)
    zs, zp, zr = design_planetary(speed, module, planets)
    gs = gears(doc)
    x0 = max((g.center.x + max(g.ra, g.length) for g in gs), default=-1e9)
    center = V(0, 0, 0) if x0 < -1e8 else V(x0 + module * zr / 2 + 15, 0, 0)
    style = {"helix": helix, "herringbone": herringbone}
    sun = add(doc, zs, module, height, at=center, de=de, **style)
    a = module * (zs + zp) / 2
    for k in range(planets):
        u = App.Rotation(V(0, 0, 1), 360.0 * k / planets).multVec(V(1, 0, 0))
        add(doc, zp, module, height, at=center + u * a, de=de, **style)
    ring = add(doc, zr, module, height, at=center, de=de, kind="ring", **style)
    bearing = bool(herringbone)
    if not bearing:  # Steg unter den Planeten, Zapfen etwas dünner als ihre Bohrung
        set_held(doc, ring.Name, True)
        comp = Design.newComponent(Design.root(doc))
        _label(comp, "Steg" if de else "Carrier")
        f = doc.addObject("Design::Primitive", "Gear")
        comp.addObject(f)
        Design.addToTimeline(f)
        f.Type = "Planet Carrier"
        bore = bore_for(module, zp)
        f.Planets, f.Radius, f.Height, f.Length = planets, a, 3.0, height
        f.PinDiameter, f.Bore = max(1.0, bore - 0.4), min(bore_for(module, zs) + 1, 2 * a - bore - 2)
        body = Design.newBody(f)
        _label(body, comp.Label)
        _label(f, comp.Label)
        comp.Placement = App.Placement(center - V(0, 0, 3.0), App.Rotation())
        doc.recompute()
    real = zs / (zs + zr) if not bearing else zs / zr
    text = ("Planetengetriebe %s · Sonne %d, %d Planeten %d, Hohlrad %d" if de else
            "Planetary gear %s · sun %d, %d planets %d, ring %d") % (ratio_text(real, de), zs, planets, zp, zr)
    text += ((" · Hohlrad gehalten, Abtrieb am Steg" if de else " · ring held, output at the carrier") if not bearing else
             (" · druckt in einem Stück (Lager)" if de else " · prints in one piece (gear bearing)"))
    return sun.Name, text


def toggle_held(doc, name, de=None):
    """Knopf „Halten“: das Teil festhalten oder loslassen; Text fürs Panel"""
    de = _de(de)
    g = [q for q in gears(doc) if q.name == name][0]
    set_held(doc, name, not g.held)
    if g.held:
        return ("%s dreht wieder" if de else "%s turns again") % g.label()
    return ("%s wird festgehalten" if de else "%s is held") % g.label()


def _label(obj, text):
    """Name setzen, auch wenn ein anderes Teil schon so heißt: sonst machte FreeCAD aus dem zweiten „Zahnrad 12“ ein
    „Zahnrad 013“ (Endziffern ersetzt) und der Körper hieße anders als seine Komponente"""
    params = App.ParamGet("User parameter:BaseApp/Preferences/Document")
    duplicates = params.GetBool("DuplicateLabels", False)
    params.SetBool("DuplicateLabels", True)
    try:
        obj.Label = text
    finally:
        params.SetBool("DuplicateLabels", duplicates)


def _part(doc, type_name, label, props):
    """Baukasten-Teil, das sich nicht einrastet (Steg, Kegelrad): eigene Komponente, Körper aus einem Zahnrad-Schritt"""
    import Design
    comp = Design.newComponent(Design.root(doc))
    _label(comp, label)
    f = doc.addObject("Design::Primitive", "Gear")
    comp.addObject(f)
    Design.addToTimeline(f)
    f.Type = type_name
    for k, v in props.items():
        setattr(f, k, v)
    f.Backlash = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD").GetFloat("PrintFitNormal", 0.2)
    body = Design.newBody(f)
    _label(body, label)
    _label(f, label)
    doc.recompute()
    return f, comp


def lay_bevel(doc, speed=1.0, module=1.0, width=None, de=None):
    """F3d Kegelradpaar im rechten Winkel, rechts neben das, was schon da ist: Rad 1 liegt (Achse nach oben), Rad 2 steht
    daneben, beide mit derselben Kegelspitze, Zahn in Lücke. speed = Drehzahl Rad 2 / Rad 1, von 1 : 1,25 bis 1,25 : 1
    (darüber stoßen die genäherten Zähne, siehe bevelGear; 1 : 1 ist das übliche Winkelgetriebe). Rückgabe: Name von
    Rad 1, Text"""
    de = _de(de)
    if speed is None or not 0.8 - 1e-9 <= speed <= 1.25 + 1e-9:
        raise ValueError("A bevel pair works from 1:1.25 to 1.25:1")
    z1, z2 = (20, round(20 / speed)) if speed <= 1 else (round(20 * speed), 20)
    d1 = math.degrees(math.atan2(z1, z2))
    r1, r2 = module * z1 / 2, module * z2 / 2
    tip1, cone = r1 / math.tan(math.radians(d1)), r1 / math.sin(math.radians(d1))
    b = width or round(min(cone / 3.2, 8 * module), 1)
    gs = gears(doc)
    x0 = max((g.center.x + max(g.ra, g.length) for g in gs), default=-1e9)
    c1 = V(0, 0, 0) if x0 < -1e8 else V(x0 + r1 + 15, 0, 0)
    f1, comp1 = _part(doc, "Bevel Gear", LABELS["bevel"][de] % z1, {"Module": module, "Teeth": z1, "PitchAngle": d1,
                                                                  "Height": b, "Bore": bore_for(module, z1)})
    comp1.Placement = App.Placement(c1, App.Rotation())
    apex = c1 + V(0, 0, tip1)
    f2, comp2 = _part(doc, "Bevel Gear", LABELS["bevel"][de] % z2, {"Module": module, "Teeth": z2, "PitchAngle": 90 - d1,
                                                                  "Height": b, "Bore": bore_for(module, z2)})
    comp2.Placement = App.Placement(apex + V(1, 0, 0) * r1, App.Rotation(V(0, 1, 0), -90))  # Achse zeigt zur Spitze
    by = {g.name: g for g in gears(doc)}
    rotate(by[f2.Name], _phase_fix(by[f1.Name], by[f2.Name]))  # Zahn in Lücke
    text = ("Kegelradpaar %s · %d und %d Zähne, 90°" if de else "Bevel pair %s · %d and %d teeth, 90°") % (
        ratio_text(z1 / z2, de), z1, z2)
    return f1.Name, text


def lay_worm(doc, speed=0.05, module=1.0, height=6.0, starts=1, de=None, helix=0.0, herringbone=False):
    """F3d Schnecke und Rad, rechts neben das, was schon da ist: das Rad liegt (Schrägrad mit dem Steigungswinkel der
    Schnecke), die Schnecke liegt quer daneben auf halber Höhe des Rads. speed = Drehzahl Rad / Schnecke = Gänge / Zähne
    (1 : 20 → 0,05). Zahn in Lücke: die Schnecke wird so weit gedreht, bis sich die echten Körper am wenigsten schneiden.
    Rückgabe: Name der Schnecke, Text"""
    import DesignSheet
    import Part
    de = _de(de)
    if speed is None or not 1 / 80 <= speed <= 1 / 10 * starts:
        raise ValueError("A worm gear runs from 1:10 to 1:80")
    zg = round(starts / speed)
    rw = 5 * module  # Durchmesserfaktor 10, wie üblich
    lead = starts * math.pi * module
    gamma = math.degrees(math.atan2(lead, 2 * math.pi * rw))
    gs = gears(doc)
    x0 = max((g.center.x + max(g.ra, g.length) for g in gs), default=-1e9)
    rg = module * zg / 2
    c = V(0, 0, 0) if x0 < -1e8 else V(x0 + rg + 15, 0, 0)
    wheel = add(doc, zg, module, height, at=c, de=de, helix=gamma)
    length = round(max(4 * lead, 1.2 * rg), 1)
    f, comp = _part(doc, "Worm", LABELS["worm"][de] % starts,
                    {"Module": module, "Teeth": starts, "Radius": rw, "Length": length,
                     "Bore": min(5.0, math.floor((rw - 1.25 * module) * 2 * 0.6 * 2) / 2)})
    # quer daneben: Achse entlang X, Achsabstand rw + rg, auf halber Höhe des Rads
    comp.Placement = App.Placement(c + V(-length / 2, rw + rg, height / 2), App.Rotation(V(0, 1, 0), 90))
    by = {g.name: g for g in gears(doc)}
    sw = DesignSheet.world_shape(_bodies(by[f.Name].comp)[0])
    sg = DesignSheet.world_shape(_bodies(by[wheel.Name].comp)[0])
    w = by[f.Name]
    # berühren können sich beide nur im Zylinder um die Schneckenachse (ihr Kopfradius) und längs der Achse höchstens
    # so weit von der Mitte, wie der Kopfkreis des Rads dort noch hineinreicht. Einmal beide auf diesen Quader
    # zuschneiden (die Schnecke bleibt beim Drehen darin), dann je Drehung nur die Stücke schneiden: dasselbe Ergebnis,
    # aber das Legen fror die Oberfläche sonst Sekunden ein (CI: über 10 s)
    ra_w, ra_g = rw + module, by[wheel.Name].ra
    u = math.sqrt(max(ra_g ** 2 - (rg - module) ** 2, 0.0)) + module
    axis_y, axis_z = c.y + rw + rg, c.z + height / 2
    clip = Part.makeBox(2 * u, 2 * ra_w + 2, 2 * ra_w + 2, V(c.x - u, axis_y - ra_w - 1, axis_z - ra_w - 1))
    sw, sg = sw.common(clip), sg.common(clip)

    def overlap_at(k):
        s = sw.copy()
        s.rotate(w.center, w.axis, 360.0 / starts * k / 12)
        return sg.common(s).Volume
    best = min(range(12), key=overlap_at)
    rotate(w, 360.0 / starts * best / 12)
    lock = gamma < SELF_LOCK
    text = ("Schnecke %d-gängig und Rad %d · %s · %s" if de else "Worm with %d start(s) and wheel %d · %s · %s") % (
        starts, zg, ratio_text(starts / zg, de),
        ("selbsthemmend: das Rad dreht die Schnecke nicht" if de else "self-locking: the wheel cannot turn the worm")
        if lock else ("nicht selbsthemmend" if de else "not self-locking"))
    return f.Name, text


def lay_cycloid(doc, speed=0.1, module=1.0, height=6.0, de=None, helix=0.0, herringbone=False):
    """F5 Zykloidgetriebe, rechts neben das, was schon da ist: Bolzenring mit n Bolzen, darin die Scheibe mit n − 1
    Höckern, um die Exzentrizität versetzt, Löcher für vier Abtriebsbolzen. In ihrer Bohrung der Nocken der
    Exzenterwelle (die Kurbel, auf der Achse des Rings), darunter die Abtriebsscheibe, deren Bolzen durch die Löcher
    reichen. speed = Drehzahl Abtrieb / Kurbel = 1 / (n − 1), von 1 : 6 bis 1 : 40. Dreht man die Welle (oder die
    Scheibe am Rand), kreist die Scheibe um die Mitte und dreht sich mit dem Abtrieb langsam rückwärts.
    ponytail: Nocken und Welle gleiten direkt in Scheibe und Abtrieb (Spiel „normal“); für Dauerlauf ein Kugellager
    in die Bohrung der Scheibe setzen. Rückgabe: Name der Scheibe, Text"""
    de = _de(de)
    if speed is None or not 1 / 40 - 1e-9 <= speed <= 1 / 6 + 1e-9:
        raise ValueError("A cycloidal drive runs from 1:6 to 1:40")
    n = round(1 / speed) + 1
    pin = 4.0
    radius = max(25.0, round((pin + 2) / (2 * math.sin(math.pi / n)), 1))
    e = round(min(1.5, 0.5 * radius / n), 2)
    gs = gears(doc)
    x0 = max((g.center.x + max(g.ra, g.length) for g in gs), default=-1e9)
    c = V(0, 0, 0) if x0 < -1e8 else V(x0 + radius + 20, 0, 0)
    common = {"Teeth": n, "Radius": radius, "PinDiameter": pin, "Height": height}
    ring, rcomp = _part(doc, "Pin Ring", ("Bolzenring %d" if de else "Pin Ring %d") % n, dict(common, Back=4.0, Eccentricity=e))
    rcomp.Placement = App.Placement(c, App.Rotation())
    disc, dcomp = _part(doc, "Cycloid Disc", ("Zykloidscheibe %d" if de else "Cycloid Disc %d") % (n - 1),
                        dict(common, Eccentricity=e, Planets=4, Length=round(radius * 0.55, 1), Bore=round(radius * 0.3, 1)))
    # Kurbel bei 0°: Scheibe um e zur +x-Seite versetzt, ungedreht; so ist ihr Profil erzeugt (früher per Probe mit den
    # echten Körpern gesucht: vier Schnitte, Sekunden; für 1:6 bis 1:40 gewann immer diese Lage, test_gears prüft es)
    dcomp.Placement = App.Placement(c + V(e, 0, 0), App.Rotation())
    # Nocken mit Spiel in der Bohrung der Scheibe, die Welle ganz darin (halbe Millimeter); die Abtriebsscheibe 0,5 mm
    # unter der Scheibe, ihre Bolzen (Ø wie die des Rings) bis zur Oberkante der Scheibe, die Welle steckt in ihrer Mitte
    play, gap, plate = disc.Backlash.Value, 0.5, 3.0
    cam = disc.Bore.Value / 2 - play / 2
    thick = math.floor((cam - e - 0.3) * 4) / 2
    out, ocomp = _part(doc, "Planet Carrier", "Abtriebsscheibe" if de else "Output Disc",
                       dict(Planets=disc.Planets, Radius=disc.Length.Value, PinDiameter=pin, Height=plate,
                            Length=gap + height, Bore=thick + play))
    ocomp.Placement = App.Placement(c - V(0, 0, plate + gap), App.Rotation())
    shaft, scomp = _part(doc, "Eccentric Shaft", "Exzenterwelle" if de else "Eccentric Shaft",
                         dict(Radius=cam, Eccentricity=e, Height=height, Bore=thick, Length=plate + gap + 5))
    scomp.Placement = App.Placement(c, App.Rotation())
    text = ("Zykloidgetriebe %s · %d Bolzen, Scheibe mit %d Höckern, Exzentrizität %s mm, Welle Ø %s mm" if de else
            "Cycloidal drive %s · %d pins, disc with %d lobes, eccentricity %s mm, shaft Ø %s mm") % (
        ratio_text(1 / (n - 1), de), n, n - 1, _num(e, de), _num(thick, de))
    return disc.Name, text
