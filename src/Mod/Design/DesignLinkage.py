# SPDX-License-Identifier: LGPL-2.1-or-later
"""B8 Mechanismus als Strichmännchen: in einer Skizze sind Linien die Glieder, zusammenfallende Linienenden die
Drehpunkte; was der Skizzen-Löser nicht verschieben kann, ist fest (Steg). Hilfslinien bleiben Hilfe (z. B. ein
Koppeldreieck für einen Koppelpunkt).

- trace(): dreht die Kurbel (kürzestes Glied am Steg) in kleinen Schritten an einer Kopie der Skizze und legt den Weg
  gewählter Punkte als Hilfs-BSpline in die Skizze (Bahnkurve).
- build(): „Fleisch dran“: je Glied ein Stab mit runden Enden in einer eigenen Komponente, in Lagen übereinander; an
  jedem Drehpunkt trägt das untere Glied einen Bolzen mit Kappe, das obere hat ein Loch mit Spiel (druckbar am Stück);
  dazu die Joints (Baum vom Steg aus, die Kurbel treibt; übrige Drehpunkte schließen die Kette).

ponytail: an einem Drehpunkt genau zwei Glieder; einmal gebaut, folgt das Gestänge der Skizze nicht (neu bauen)."""
import math

import FreeCAD as App
import Part

GAP = 0.4  # Luft zwischen den Lagen und unter der Kappe: druckbar am Stück
CAP = 1.2  # Höhe der Kappe über dem oberen Glied
STEP = 3.0  # Grad je Schritt der Kurbel beim Nachzeichnen
TAG = "MyCADPath"  # Kennung der Bahnkurven in der Skizze (beim Neuzeichnen ersetzt)


def _t(de, en, deutsch):
    return deutsch if de else en


def _close(a, b, tol=1e-6):
    return (a - b).Length < tol


def _copy(sk):
    """lose Kopie der Skizze in einem versteckten Dokument: nur Geometrie und Bedingungen ohne äußere Bezüge"""
    import Sketcher  # noqa: F401
    doc = App.newDocument("LinkageProbe", hidden=True, temp=True)  # temp: das aktive Design bleibt aktiv
    c = doc.addObject("Sketcher::SketchObject", "Probe")
    for i, g in enumerate(sk.Geometry):
        c.addGeometry(g, sk.getConstruction(i))
    cons = [x for x in sk.Constraints if all(g >= -2 or g == -2000 for g in (x.First, x.Second, x.Third))]
    if cons:
        c.addConstraint(cons)
    c.solve()
    return doc, c


def _lines(sk):
    return [i for i, g in enumerate(sk.Geometry) if g.TypeId == "Part::GeomLineSegment" and not sk.getConstruction(i)]


def analyse(sk, de=False):
    """Glieder, Drehpunkte und Steg der Skizze sk. Rückgabe dict:
    links: {geo: (p1, p2)}, pivots: [(Punkt, [geo, geo])], fixed: [bool je Drehpunkt], ground: geo, crank: geo"""
    links = {i: (sk.Geometry[i].StartPoint, sk.Geometry[i].EndPoint) for i in _lines(sk)}
    if len(links) < 2:
        raise ValueError(_t(de, "Draw the links as lines that meet at their ends",
                            "Zeichne die Glieder als Linien, die sich an den Enden treffen"))
    pivots = []
    for geo, ends in links.items():
        for p in ends:
            hit = next((q for q in pivots if _close(q[0], p)), None)
            if hit:
                hit[1].append(geo)
            else:
                pivots.append((p, [geo]))
    pivots = [(p, gs) for p, gs in pivots if len(gs) > 1]
    if any(len(gs) > 2 for _, gs in pivots):
        raise ValueError(_t(de, "Only two links may meet at a pivot", "An einem Drehpunkt dürfen sich nur zwei Glieder treffen"))
    # fest ist, was der Löser nicht verschieben kann (Fixieren, am Ursprung, Bemaßung zum Ursprung …)
    fixed = []
    for p, gs in pivots:
        geo = gs[0]
        pos = 1 if _close(links[geo][0], p) else 2
        doc, c = _copy(sk)
        try:
            c.moveGeometry(geo, pos, App.Vector(0.7, 0.3, 0), True)
            fixed.append(_close(c.getPoint(geo, pos), p, 1e-4))
        except Exception:
            fixed.append(True)
        finally:
            App.closeDocument(doc.Name)
    ends = {geo: [k for k, (p, gs) in enumerate(pivots) if geo in gs] for geo in links}
    grounds = [geo for geo, ks in ends.items() if len(ks) == 2 and all(fixed[k] for k in ks)]
    if not grounds:
        raise ValueError(_t(de, "Draw the frame as a line between two fixed pivots (fix it with Block)",
                            "Zeichne den Steg als Linie zwischen zwei festen Drehpunkten (mit Fixieren festhalten)"))
    ground = grounds[0]
    # Kurbel: das kürzeste Glied, das an einem festen Drehpunkt des Stegs hängt
    at_ground = [geo for geo in links if geo != ground and any(fixed[k] for k in ends[geo])]
    if not at_ground:
        raise ValueError(_t(de, "No link turns about a fixed pivot", "Kein Glied dreht sich um einen festen Drehpunkt"))
    crank = min(at_ground, key=lambda g: ((links[g][1] - links[g][0]).Length, g))
    # Grübler: Freiheitsgrade der ebenen Kette aus Gliedern und Drehgelenken; die Kurbel treibt genau einen
    # ponytail: zählt nur, sieht keine Sonderlagen (Parallelogramm mit einem Glied zu viel bewegt sich trotzdem)
    free = 3 * (len(links) - 1) - 2 * len(pivots)
    if free < 1:
        raise ValueError(_t(de, "These links cannot move: take a link away or join fewer of them",
                            "Diese Glieder können sich nicht bewegen: nimm ein Glied weg oder verbinde weniger"))
    if free > 1:
        raise ValueError(_t(de, "These links can move in %d ways at once, the crank alone cannot drive them: add a link "
                                "between them or fix a pivot" % free,
                            "Diese Glieder bewegen sich auf %d Arten zugleich, die Kurbel allein treibt sie nicht: verbinde "
                            "sie mit einem weiteren Glied oder halte einen Drehpunkt fest" % free))
    return {"links": links, "pivots": pivots, "fixed": fixed, "ground": ground, "crank": crank, "ends": ends}


def _sweep(c, crank, pts):
    """Kurbel der Skizze c schrittweise drehen; Rückgabe: [[Lage je Punkt] je Schritt], voll (eine ganze Umdrehung)"""
    import Sketcher
    g = c.Geometry[crank]
    a0 = math.degrees(math.atan2(g.EndPoint.y - g.StartPoint.y, g.EndPoint.x - g.StartPoint.x))
    # Glieder sind starr: Länge festhalten, wo sie noch frei ist. Eine doppelte Bedingung (fixierter Steg, schon
    # bemaßt) meldet der Löser nicht immer gleich, sondern erst bei manchen Winkeln (-2): also gar nicht erst setzen
    dimensioned = {x.First for x in c.Constraints if x.Type == "Distance" and x.Second == -2000}
    blocked = {x.First for x in c.Constraints if x.Type == "Block"}
    for i in _lines(c):
        if i in dimensioned or i in blocked:
            continue
        k = c.addConstraint(Sketcher.Constraint("Distance", i, c.Geometry[i].length()))
        if c.solve() != 0 or k in c.RedundantConstraints or k + 1 in c.RedundantConstraints:
            c.delConstraint(k)
    k = c.addConstraint(Sketcher.Constraint("Angle", crank, math.radians(a0)))
    if c.solve() != 0:
        c.delConstraint(k)
        return [], False
    start = c.Geometry

    def turn(deg):
        try:  # über 360° nimmt die Bedingung nicht an: in 0 … 360° umrechnen
            c.setDatum(k, App.Units.Quantity("%.12g deg" % (deg % 360)))
        except Exception:
            return False
        return c.solve() == 0

    def run(sign):
        c.Geometry = start
        out = []
        for n in range(1, int(360 / STEP) + 1):
            if not any(turn(a0 + sign * n * STEP + d) for d in (0, 0.3, -0.3)):  # knapp daneben, falls genau hier singulär
                break
            out.append([c.getPoint(geo, pos) for geo, pos in pts])
        return out

    first = [[c.getPoint(geo, pos) for geo, pos in pts]]
    ahead = run(1)
    if len(ahead) == int(360 / STEP):
        return first + ahead[:-1], True
    back = run(-1)
    return list(reversed(back)) + first + ahead, False


def trace(sk, points=(), de=False):
    """Bahnkurven der Punkte [(geo, pos)] oder ["VertexN"] aus der Auswahl (leer: alle beweglichen Drehpunkte) als
    Hilfs-BSplines in die Skizze; frühere Bahnkurven werden ersetzt. Rückgabe: Anzahl der Kurven und ob die Kurbel
    ganz herumkommt"""
    import Sketcher
    info = analyse(sk, de)
    pts = [tuple(sk.getGeoVertexIndex(int(p[6:]) - 1)) if isinstance(p, str) else tuple(p) for p in points]
    if not pts:
        for (p, gs), fix in zip(info["pivots"], info["fixed"]):
            if not fix:
                pts.append((gs[0], 1 if _close(info["links"][gs[0]][0], p) else 2))
    doc, c = _copy(sk)
    try:
        steps, full = _sweep(c, info["crank"], pts)
    finally:
        App.closeDocument(doc.Name)
    if len(steps) < 3:
        raise ValueError(_t(de, "The crank cannot turn: check the lengths and the fixed pivots",
                            "Die Kurbel kann sich nicht drehen: prüfe Längen und feste Drehpunkte"))
    old = [i for i, g in enumerate(sk.Geometry) if any(getattr(e, "Value", "") == TAG for e in _extensions(g))]
    for i in reversed(old):
        sk.delGeometry(i)
    made = 0
    for j in range(len(pts)):
        path = [s[j] for s in steps]
        if max((q - path[0]).Length for q in path) < 1e-6:
            continue  # steht still
        curve = Part.BSplineCurve()
        curve.interpolate(path, PeriodicFlag=full)
        curve.setExtension(Part.GeometryStringExtension(TAG))
        # blockiert: sonst zählten ihre Pole als fehlende Maße („738 dimensions missing“)
        sk.addConstraint(Sketcher.Constraint("Block", sk.addGeometry(curve, True)))
        made += 1
    sk.Document.recompute()
    return {"paths": made, "full": full, "crank": info["crank"]}


def _extensions(g):
    try:
        return g.getExtensions()
    except Exception:
        return []


def _tree(info, de=False):
    """Breitensuche vom Steg aus, die Kurbel zuerst: (Reihenfolge, [(Eltern, Kind, Drehpunkt)], [übrige Drehpunkte])"""
    order, edges, used = [info["ground"]], [], set()
    queue = [info["ground"]]
    while queue:
        geo = queue.pop(0)
        nexts = []
        for k, (p, gs) in enumerate(info["pivots"]):
            if geo in gs and k not in used:
                other = gs[1] if gs[0] == geo else gs[0]
                if other not in order:
                    nexts.append((other != info["crank"], other, k))
        for _, other, k in sorted(nexts):
            if other not in order:
                order.append(other)
                edges.append((geo, other, k))
                used.add(k)
                queue.append(other)
    loose = [g for g in info["links"] if g not in order]
    if loose:
        raise ValueError(_t(de, "Every link must hang on the frame through pivots",
                            "Jedes Glied muss über Drehpunkte am Steg hängen"))
    rest = [k for k in range(len(info["pivots"])) if k not in used]
    return order, edges, rest


def _segment_distance(p, a, b):
    ab = b - a
    t = 0 if ab.Length < 1e-12 else max(0.0, min(1.0, (p - a).dot(ab) / ab.dot(ab)))
    return (p - (a + ab * t)).Length


def _layers(info, sk, width, thickness, pin, hole, de=False):
    """Lage je Glied, jedes für sich (eine gemeinsame Lage stieße zusammen, sobald eins über das andere streicht), und
    je Drehpunkt, ob die Kappe oben sitzt. Am Drehpunkt trägt ein Glied den Zapfen, das andere das Loch; der Zapfen
    reicht als Hülse durch die Lagen dazwischen, seine Kappe liegt in der Lage über dem oberen (oder unter dem unteren)
    Glied: dort darf kein anderes Glied über den Drehpunkt streichen, solange die Kurbel läuft. Also über die Bewegung
    (Skizzen-Löser) jede Reihenfolge prüfen, Lagen dürfen frei bleiben (für Kappen und Hülsen, wenn ein Gelenkpunkt
    übers Gestänge streicht); am liebsten flach, kurze Hülsen, Steg unten.
    Rückgabe: ({Glied: Lage}, {Drehpunkt: Kappe oben})
    ponytail: Prüfung alle 3° mit 0,5 mm Zugabe statt durchgehend; höchstens gut 20 000 Reihenfolgen (bei 6 Gliedern nur
    zwei freie Lagen), ab 7 Gliedern ohne Prüfung vom Steg aus gestapelt"""
    import itertools
    order = _tree(info, de)[0]
    if len(order) > 6:
        return {geo: n for n, geo in enumerate(order)}, {k: True for k in range(len(info["pivots"]))}
    pts = [(g, k) for g in order for k in (1, 2)]
    doc, c = _copy(sk)
    try:
        steps, _ = _sweep(c, info["crank"], pts)
    finally:
        App.closeDocument(doc.Name)
    steps = steps or [[info["links"][g][k - 1] for g, k in pts]]
    at = {}  # Drehpunkt -> Index seines Punkts in pts
    for k, (p, gs) in enumerate(info["pivots"]):
        at[k] = pts.index((gs[0], 1 if _close(info["links"][gs[0]][0], p) else 2))
    near = {(k, g): min(_segment_distance(st[at[k]], st[pts.index((g, 1))], st[pts.index((g, 2))]) for st in steps)
            for k in at for g in order if g not in info["pivots"][k][1]}
    pitch = thickness + GAP
    sleeve, cap = width / 2 + pin / 2 + 0.75 + 0.5, width / 2 + hole / 2 + 1 + 0.5

    def plan(layer):
        clash, span, up = 0, 0, {}
        for k, (p, gs) in enumerate(info["pivots"]):
            lo, hi = sorted(layer[g] for g in gs)
            span += hi - lo - 1
            others = [g for g in order if g not in gs]
            clash += sum(lo < layer[g] < hi and near[k, g] < sleeve for g in others)

            def hits(z0):  # Kappe von z0 bis z0 + CAP
                if z0 < -1e-9:
                    return len(order)
                return sum(layer[g] * pitch < z0 + CAP and layer[g] * pitch + thickness > z0 and near[k, g] < cap
                           for g in others)
            above, below = hits((hi + 1) * pitch), hits(lo * pitch - GAP - CAP)
            up[k] = above <= below
            clash += min(above, below)
        return (clash, max(layer.values()), span, layer[info["ground"]], sum(not u for u in up.values())), up

    n = len(order)
    free = max(e for e in range(n) if math.perm(n + e, n) <= 21000)
    best = min(({g: m for g, m in zip(order, perm)} for perm in itertools.permutations(range(n + free), n)),
               key=lambda layer: plan(layer)[0])
    key, up = plan(best)
    if key[0]:
        raise ValueError(_t(de, "In every order a link would run into a pin of another: try narrower links",
                            "In jeder Reihenfolge stieße ein Glied an einen Zapfen eines anderen: versuch schmalere Glieder"))
    return best, up


def _stadium(p1, p2, r):
    """Umriss eines Stabs um p1–p2 mit halber Breite r (zwei Linien, zwei Halbkreise), in Skizzenkoordinaten"""
    u = p2 - p1
    th = math.atan2(u.y, u.x)
    n = App.Vector(-math.sin(th), math.cos(th), 0) * r
    z = App.Vector(0, 0, 1)
    return [Part.LineSegment(p1 + n, p2 + n), Part.LineSegment(p2 - n, p1 - n),
            Part.ArcOfCircle(Part.Circle(p2, z, r), th - math.pi / 2, th + math.pi / 2),
            Part.ArcOfCircle(Part.Circle(p1, z, r), th + math.pi / 2, th + 3 * math.pi / 2)]


def _sketch_at(comp, place, z, geos):
    import Design
    s = Design.newSketch(comp)
    s.Placement = place.multiply(App.Placement(App.Vector(0, 0, z), App.Rotation()))
    for g in geos:
        s.addGeometry(g)
    s.Visibility = False
    return s


def _extrude(doc, comp, s, h, body=None):
    import Design
    s.Document.recompute()
    prof = [o for o in s.InList if o.TypeId == "Design::Profiles"][0]
    faces = sorted(range(len(prof.Shape.Faces)), key=lambda i: -prof.Shape.Faces[i].Area)
    f = doc.addObject("Design::Extrude", "Extrude")
    comp.addObject(f)
    Design.addToTimeline(f)
    f.Profile = (prof, ["Face%d" % (faces[0] + 1)])  # der Stab mit seinen Löchern (nicht die Lochscheiben)
    f.Distance = h
    if body is None:
        f.Operation = "New Body"
        body = Design.newBody(f, comp)
    else:
        f.Operation = "Join"
        Design.attachToBodies(f, [body])
    return f, body


def _axis_face(body, at, radius, place):
    """Name der Zylinderfläche mit Radius radius, deren Achse durch den Drehpunkt at (Skizzenkoordinaten) geht"""
    want = place.multVec(at)
    axis = place.Rotation.multVec(App.Vector(0, 0, 1))
    for i, f in enumerate(body.Shape.Faces, 1):
        s = f.Surface
        if s.TypeId == "Part::GeomCylinder" and abs(s.Radius - radius) < 1e-6:
            d = s.Center - want
            if (d - axis * d.dot(axis)).Length < 1e-6:
                return "Face%d" % i, s.Axis
    raise ValueError("no pivot face at %s" % at)


def build(sk, width=8.0, thickness=3.0, pin=3.0, clearance=0.3, de=False):
    """Gestänge aus der Skizze sk bauen; Rückgabe: Namen der neuen Objekte (Komponenten zuerst)"""
    import Design
    info = analyse(sk, de)
    hole = pin + 2 * clearance
    if width <= hole + 2 or thickness <= 0 or pin <= 0 or clearance < 0:
        raise ValueError(_t(de, "Make the links wider than the pin holes (at least 2 mm more)",
                            "Mach die Glieder breiter als die Bolzenlöcher (mindestens 2 mm mehr)"))
    doc = sk.Document
    order, edges, rest = _tree(info, de)
    layer, up = _layers(info, sk, width, thickness, pin, hole, de)
    # je Drehpunkt: welches Glied den Zapfen trägt, welches das Loch (Kappe oben: das untere trägt)
    carrier = {k: sorted(gs, key=lambda g: layer[g])[0 if up[k] else 1] for k, (p, gs) in enumerate(info["pivots"])}
    parent = Design.componentOf(sk)
    place = sk.Placement  # Skizze in ihrer Komponente; die neuen Komponenten liegen dort ohne eigene Lage
    bottom = {g: layer[g] * (thickness + GAP) for g in order}
    comps, bodies, made = {}, {}, []
    names = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for n, geo in enumerate(order):
        comp = Design.newComponent(parent)
        comp.Label = _t(de, "Frame", "Steg") if geo == info["ground"] else (
            _t(de, "Crank", "Kurbel") if geo == info["crank"] else _t(de, "Link ", "Glied ") + names[n % 26])
        holes = [Part.Circle(p, App.Vector(0, 0, 1), hole / 2) for k, (p, gs) in enumerate(info["pivots"])
                 if geo in gs and carrier[k] != geo]
        p1, p2 = info["links"][geo]
        s = _sketch_at(comp, place, bottom[geo], _stadium(p1, p2, width / 2) + holes)
        f, body = _extrude(doc, comp, s, thickness)
        comps[geo], bodies[geo] = comp, body
        made += [comp, s, f]
    for k, (p, gs) in enumerate(info["pivots"]):  # Zapfen: Hülse bis zum anderen Glied, mittig durch dessen Loch, Kappe dahinter
        low, high = sorted(gs, key=lambda g: layer[g])
        own, other = carrier[k], (high if carrier[k] == low else low)
        top = bottom[low] + thickness
        # Hülse von z0 bis z1, Zapfen ab zp, Kappe ab zc (oben oder unten)
        z0, z1 = (top, bottom[high] - GAP) if up[k] else (top + GAP, bottom[high])
        zp = bottom[other] - GAP
        zc = bottom[other] + thickness + GAP if up[k] else bottom[other] - GAP - CAP
        if z1 > z0 + 1e-9:  # Abstandshalter durch die Lagen dazwischen
            s = _sketch_at(comps[own], place, z0, [Part.Circle(p, App.Vector(0, 0, 1), pin / 2 + 0.75)])
            made += [s, _extrude(doc, comps[own], s, z1 - z0, bodies[own])[0]]
        s = _sketch_at(comps[own], place, zp, [Part.Circle(p, App.Vector(0, 0, 1), pin / 2)])
        made += [s, _extrude(doc, comps[own], s, thickness + 2 * GAP, bodies[own])[0]]
        s = _sketch_at(comps[own], place, zc, [Part.Circle(p, App.Vector(0, 0, 1), hole / 2 + 1)])
        made += [s, _extrude(doc, comps[own], s, CAP, bodies[own])[0]]
    doc.recompute()

    def element(geo, k):
        return _axis_face(bodies[geo], info["pivots"][k][0], pin / 2 if geo == carrier[k] else hole / 2, place)

    def joint(moving, other, k):  # wie der Befehl Joint: im Ordner Joints, Bezug auf den Körper im Zustand von jetzt
        j = doc.addObject("Design::Joint", "Joint")
        Design.folder(Design.root(doc), "Joints").addObject(j)
        a, da = element(moving, k)
        b, db = element(other, k)
        j.Type = "Revolute"
        j.Moving = comps[moving]
        j.Origin1 = Design.stableRef(bodies[moving], a)
        j.Origin2 = Design.stableRef(bodies[other], b)
        j.Flip = da.dot(db) < 0
        made.append(j)
        return j

    for par, child, k in edges:  # Baum: jede Komponente folgt ihrem Joint; Winkel so, dass sie bleibt, wo sie ist
        j = joint(child, par, k)
        doc.recompute()
        comps[child].setExpression("Placement", j.Name + ".Result")
        doc.recompute()
        _settle(doc, j, comps[child])
    for k in rest:  # übrige Drehpunkte schließen die Kette (der Löser rechnet sie zusammen)
        a, b = info["pivots"][k][1]
        moving = b if order.index(b) > order.index(a) else a
        joint(moving, a if moving == b else b, k)
    doc.recompute()
    group = _t(de, "Linkage", "Gestänge")
    taken = {Design.timelineGroup(o) for o in Design.timeline(doc)}
    name, n = group, 1
    while name in taken:
        n += 1
        name = "%s %d" % (group, n)
    Design.setTimelineGroup([o for o in made if o in Design.timeline(doc)], name)
    return [o.Name for o in made]


def _settle(doc, j, comp):
    """Winkel des Joints so wählen, dass die Komponente an ihrem Platz bleibt (Rahmen der Zylinder sind beliebig gedreht)"""
    p = comp.Placement
    if p.isIdentity() or (p.Base.Length < 1e-7 and abs(p.Rotation.Angle) < 1e-9):
        return
    phi = math.degrees(p.Rotation.Angle)
    for a in (-phi, phi):
        j.Angle = a
        doc.recompute()
        q = comp.Placement
        if q.Base.Length < 1e-6 and (abs(q.Rotation.Angle) < 1e-7 or abs(q.Rotation.Angle - 2 * math.pi) < 1e-7):
            return
    raise ValueError("joint %s does not settle: %s" % (j.Name, comp.Placement))
