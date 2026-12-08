# SPDX-License-Identifier: LGPL-2.1-or-later
"""Zufalls-Workflows: zufällige, aber per Seed reproduzierbare Folgen echter Arbeitsschritte (Skizze auf Fläche, Kante
projizieren, Extrude/Cut durch mehrere Körper, Press Pull, Rundung, Löschen, Zurückrollen, Umsortieren, Speichern und
Laden), auf denselben Wegen wie die Oberfläche. Nach jedem Schritt gelten die Invarianten aus model_problems; nach
Speichern und Laden müssen alle Körper dasselbe Volumen haben. So fallen Kombinationen auf, an die beim Schreiben
gezielter Tests niemand denkt (der Abhängigkeitskreis aus "Monitor Light" entstand erst nach ~20 Schritten).

    FUZZ_SEEDS=200 FUZZ_STEPS=25 PATTERN=test_fuzz.py tests/design/run.sh      → länger suchen
    FUZZ_SEED=17 PATTERN=test_fuzz.py tests/design/run.sh                      → einen Fund nachstellen
    FUZZ_TRACE=1 …                                                             → jeden Schritt sofort ausgeben (Absturz)
    FUZZ_FILES=/pfad/a.mycad:/pfad/b.mycad PATTERN=test_fuzz.py …              → von echten Dateien aus (Kopie)
    FUZZ_TABLE=5 …                                                             → mit einer älteren Schritt-Tabelle
"""
import random
import shutil
import tempfile

from design import *

SEEDS = [int(os.environ["FUZZ_SEED"])] if os.environ.get("FUZZ_SEED") else range(int(os.environ.get("FUZZ_SEEDS", 12)))
STEPS = int(os.environ.get("FUZZ_STEPS", 14))
TABLE = int(os.environ.get("FUZZ_TABLE", 0)) or None
FILES = [f for f in os.environ.get("FUZZ_FILES", "").split(":") if f]
# Funde, die einmal abstürzten oder falsch rechneten: laufen immer mit (Seed, Schritte)
# Funde laufen mit der Schritt-Tabelle, mit der sie gefunden wurden (Workflow.TABLES): eine neue Schrittart ändert die
# Zufallsfolge, derselbe Seed wäre sonst ein anderer Ablauf. (Seed, Schritte, Tabelle)
REGRESSIONS = [(46, 25, 1),  # 01.12.2026: Press Pull nach Schnitten, elementHint auf ein fehlendes Element (SIGSEGV)
               (69, 9, 2),   # 01.12.2026: Passung in der Sitzung rot, nach dem Laden angewendet (offsetFaces)
               (15, 25, 7),  # 02.12.2026: Hohlrad um einen Planeten, der Steg lief trotzdem um (Eingriff verrutscht)
               (22, 25, 7),  # 02.12.2026: Zahnstange unter einem Planeten, dito
               (32, 25, 7),  # 02.12.2026: Riemenscheiben als Eingriff geprüft (Prüfung falsch, nicht MyCAD)
               (7, 25, 11)]  # 03.12.2026: Konfiguration nach dem Laden ohne Einheit ("12.11 | 11.31 mm")


def bodies(doc):
    return [o for o in doc.Objects if o.TypeId == "Design::Body" and not o.Shape.isNull() and o.Shape.Volume > 1e-6]


def rolled_back(obj):
    items, marker = Design.timeline(obj.Document), Design.rollbackMarker(obj.Document)
    return 0 <= marker <= items.index(obj) if obj in items else False


def planar_faces(b):
    return ["Face%d" % i for i, f in enumerate(b.Shape.Faces, 1) if f.Surface.TypeId == "Part::GeomPlane" and f.Area > 1]


def volumes(doc):
    return {b.Name: round(b.Shape.Volume, 2) for b in bodies(doc)}


class Workflow:
    """Ein Lauf: rng wählt Schritte und Werte, log hält fest, was geschah (für die Fehlermeldung)"""

    def __init__(self, doc, rng):
        self.doc, self.rng, self.log = doc, rng, []

    def pick(self, items):
        return self.rng.choice(items) if items else None

    # --- Schritte; jeder gibt eine Beschreibung zurück oder None (nicht möglich) ---------------------------------------
    def box(self):
        x, y = self.rng.uniform(-40, 40), self.rng.uniform(-40, 40)
        w, d, h = self.rng.uniform(5, 30), self.rng.uniform(5, 30), self.rng.uniform(3, 20)
        _, b = extrude(self.doc, sketch(self.doc, rect(x, y, x + w, y + d)), h)
        return "box %s at (%.1f, %.1f) %.1f x %.1f x %.1f" % (b.Name, x, y, w, d, h)

    def sketch_on_face(self):
        b = self.pick(bodies(self.doc))
        face = self.pick(planar_faces(b)) if b else None
        if not face:
            return None
        obj, sub = Design.stableRef(b, face)  # wie "Create Sketch" auf einer Körperfläche
        sk = sketch(self.doc, [], support=(obj, sub))
        f = b.Shape.getElement(face)
        c = sk.getGlobalPlacement().inverse().multVec(f.CenterOfMass)
        r = max(0.5, math.sqrt(f.Area) / self.rng.uniform(3, 8))
        geos = rect(c.x - r, c.y - r, c.x + r, c.y + r) if self.rng.random() < 0.6 else circle(c.x, c.y, r)
        for g in geos:
            sk.addGeometry(g)
        text = "sketch %s on %s.%s" % (sk.Name, b.Name, face)
        if self.rng.random() < 0.5:  # Körperkante projizieren / Maß an Körperkante: die Oberfläche gibt den Body selbst
            edge = "Edge%d" % self.rng.randint(1, len(b.Shape.Edges))
            sk.addExternal(b.Name, edge)
            text += " + external %s.%s" % (b.Name, edge)
        self.doc.recompute()
        return text

    def extrude_last(self):
        # nur Skizzen vor dem Marker: zurückgerollte sind in der Oberfläche nicht wählbar
        sketches = [o for o in Design.timeline(self.doc) if o.TypeId == "Sketcher::SketchObject" and not rolled_back(o)]
        sk = sketches[-1] if sketches else None
        if not sk or not profiles(sk).Shape.Faces:
            return None
        d = self.rng.choice([-1, 1]) * self.rng.uniform(1, 40)
        op = self.rng.choice(["New Body", "Join", "Cut", "Cut"])
        targets = []
        if op != "New Body":
            targets = self.rng.sample(bodies(self.doc), k=min(len(bodies(self.doc)), self.rng.randint(1, 3)))
            if not targets:
                return None
        f, _ = extrude(self.doc, sk, abs(d), op=op, bodies=targets, Reversed=d < 0)
        return "extrude %s %s %.1f into %s" % (f.Name, op, d, [t.Name for t in targets])

    def press_pull(self):
        b = self.pick(bodies(self.doc))
        face = self.pick(planar_faces(b)) if b else None
        if not face:
            return None
        d = self.rng.choice([-1, 1]) * self.rng.uniform(0.5, 30)
        others = [o for o in bodies(self.doc) if o is not b] if d < 0 else []
        targets = [b] + self.rng.sample(others, k=min(len(others), self.rng.randint(0, 2)))
        pull = feature(self.doc, "Design::PressPull", Design.componentOf(b), Edges=[face], Distance=d)
        Design.attachToBodies(pull, targets)
        self.doc.recompute()
        return "press pull %s %s.%s %.1f through %s" % (pull.Name, b.Name, face, d, [t.Name for t in targets])

    def fillet(self):
        b = self.pick(bodies(self.doc))
        if not b or not b.Shape.Edges:
            return None
        edge = "Edge%d" % self.rng.randint(1, len(b.Shape.Edges))
        f = dress(self.doc, "Design::Fillet", b, [edge], Size=self.rng.uniform(0.2, 2))
        return "fillet %s %s.%s" % (f.Name, b.Name, edge)

    def delete(self):
        obj = self.pick(Design.timeline(self.doc))
        if not obj:
            return None
        name = obj.Name
        Design.removeFromTimeline(obj)
        self.doc.recompute()
        return "delete " + name

    def rollback(self):
        n = len(Design.timeline(self.doc))
        at = self.rng.choice([-1, -1, self.rng.randint(0, max(0, n - 1))])
        Design.setRollbackMarker(self.doc, at)
        return "rollback marker %d" % at

    def move(self):
        items = Design.timeline(self.doc)
        obj = self.pick(items)
        if not obj:
            return None
        to = self.rng.randint(0, len(items) - 1)
        try:
            Design.moveInTimeline(obj, to)
        except ValueError:
            return None  # nicht erlaubt (abhängig): die Oberfläche sagt das auch nur
        self.doc.recompute()
        return "move %s to %d" % (obj.Name, to)

    def edit_distance(self):
        f = self.pick([o for o in self.doc.Objects if o.TypeId in ("Design::Extrude", "Design::PressPull")])
        if not f:
            return None
        d = self.rng.uniform(0.5, 40)
        f.Distance = d if f.TypeId == "Design::Extrude" else self.rng.choice([-1, 1]) * d
        self.doc.recompute()
        return "edit %s distance %.1f" % (f.Name, f.Distance.Value)

    def hole(self):
        """Bohrung von oben in einen Körper (Norm oder frei, durch oder mit Tiefe, auch mit Senkung)"""
        b = self.pick(bodies(self.doc))
        if not b:
            return None
        bb = b.Shape.BoundBox
        x, y = self.rng.uniform(bb.XMin, bb.XMax), self.rng.uniform(bb.YMin, bb.YMax)
        sk = sketch(self.doc, [Part.Point(V(x, y, 0))], App.Placement(V(0, 0, bb.ZMax), App.Rotation()))
        f = feature(self.doc, "Design::Hole", Design.componentOf(b), Sketch=sk)
        if self.rng.random() < 0.6:
            f.Standard = "ISO metric"
            f.Size = self.rng.choice(["M3x0.5", "M4x0.7", "M5x0.8"])
            f.Kind = self.rng.choice(["Clearance hole", "Tapped hole"])
            f.HoleType = self.rng.choice(["Simple", "Counterbore", "Countersink"])
        else:
            f.Diameter = self.rng.uniform(1, 8)
        f.ThroughAll = self.rng.random() < 0.5
        f.Depth = self.rng.uniform(1, 12)
        Design.attachToBodies(f, [b])
        self.doc.recompute()
        return "hole %s in %s at (%.1f, %.1f) %s %s" % (f.Name, b.Name, x, y, f.Size if f.Standard != "Custom" else
                                                        "Ø%.1f" % f.Diameter.Value, "through" if f.ThroughAll else "")

    def fit(self):
        """Passung (Druck oder ISO) auf eine runde Fläche, Bohrung oder Welle"""
        b = self.pick(bodies(self.doc))
        if not b:
            return None
        faces = ["Face%d" % i for i, f in enumerate(b.Shape.Faces, 1) if f.Surface.TypeId == "Part::GeomCylinder"]
        face = self.pick(faces)
        if not face:
            return None
        f = feature(self.doc, "Design::Fitting", Design.componentOf(b), Edges=[face])
        f.Fit = self.rng.choice(["3D print tight", "3D print normal", "3D print loose", "H7/g6", "H7/h6"])
        Design.attachToBodies(f, [b])
        self.doc.recompute()
        return "fit %s %s.%s %s" % (f.Name, b.Name, face, f.Fit)

    def learn_printer(self):
        """C12: der Drucker lernt einen Ausgleich (oder vergisst ihn); Druck-Schritte rechnen neu"""
        import DesignCalibrate
        if self.rng.random() < 0.3:
            DesignCalibrate.forget()
            return "printer forgets its measurements"
        off = self.rng.uniform(-0.3, 0.3)
        DesignCalibrate.learn([(True, d, d + off + self.rng.uniform(-0.02, 0.02)) for d in (3, 5, 8, 12)]
                              + [(False, 8, 8 - off / 2)], replace=True)
        return "printer learns holes %+.2f" % off

    def parameter(self):
        """A5-Vorbereitung: ein Maß (Extrudieren, Drücken/Ziehen, Rundung) hängt an einem Parameter einer Notiz,
        manchmal mit Konfiguration S | M"""
        f = self.pick([o for o in self.doc.Objects if o.TypeId in ("Design::Extrude", "Design::PressPull", "Design::Fillet")
                       and not o.ExpressionEngine])
        if not f:
            return None
        prop = "Size" if f.TypeId == "Design::Fillet" else "Distance"
        k = len([o for o in self.doc.Objects if o.TypeId == "Design::Note"]) + 1
        v = getattr(f, prop).Value
        if self.rng.random() < 0.3:
            text = "C%d: S | M\nP%d = %.4g mm | %.4g mm" % (k, k, v, v * self.rng.uniform(0.5, 1.5))
        else:
            text = "P%d = %.4g mm" % (k, v)
        n = self.doc.addObject("Design::Note", "Note")
        n.Text = text
        Design.syncNoteParameters(n)
        f.setExpression(prop, "Parameters.P%d" % k)
        self.doc.recompute()
        return "parameter P%d on %s.%s: %r" % (k, f.Name, prop, text)

    def snapshot(self):
        """was die Galerie nicht ändern darf: Körper, Notizen, Formeln, was rot ist"""
        pset = Design.parameterSet(self.doc, False)
        # Volumen und Fläche: exakt; jede Hüllbox schwankt nach Neuberechnung (lose, oder je nach vorhandenem Netz)
        shapes = {b.Name: (round(b.Shape.Volume, 3), round(b.Shape.Area, 3)) for b in bodies(self.doc)}
        return (shapes, sorted(o.Text for o in self.doc.Objects if o.TypeId == "Design::Note"),
                sorted(pset.ExpressionEngine) if pset else [], sorted(o.Name for o in self.doc.Objects if "Invalid" in o.State))

    def variants(self):
        """A5: Galerie über einen Parameter oder eine Konfiguration; danach steht alles wie vorher. Manchmal wird eine
        Stufe übernommen, dann gilt ihr Wert"""
        import DesignNotes as N
        c = self.pick(N.gallery_choices(self.doc, de=False))
        if not c:
            return None
        before = self.snapshot()
        values = None
        if c["kind"] == "parameter":
            v = c["value"]
            lo, hi = sorted((v * self.rng.uniform(0.2, 1.0), v * self.rng.uniform(1.0, 2.5))) if v else (-2.0, 2.0)
            values = N.steps(v, lo, hi, self.rng.choice([4, 5, 6]))
        out = N.gallery(self.doc, c["name"], values)
        after = self.snapshot()
        if before != after:
            raise AssertionError("variants of %s changed the design: %s -> %s" % (c["name"], before, after))
        for s in out:
            if not all(math.isfinite(x) for x in (s["time"], s["grams"], s["mass"], s["overhang"], s["thin"], s["radius"])):
                raise AssertionError("variants of %s: step %r" % (c["name"], s))
            N.variant_lines(s, c["unit"], de=False)
        if sum(s["current"] for s in out) > 1:
            raise AssertionError("variants of %s: more than one current step" % c["name"])
        if self.rng.random() < 0.3:
            s = self.pick(out)
            N.take(self.doc, c["name"], s["value"])
            got = next(x for x in N.gallery_choices(self.doc, de=False) if x["name"] == c["name"])["value"]
            if got != s["value"] if c["kind"] == "configuration" else abs(got - s["value"]) > 1e-5 * max(1, abs(s["value"])):  # take schreibt %.6g
                raise AssertionError("took %r of %s, it is %r" % (s["value"], c["name"], got))
            return "variants %s: %d steps, took %r" % (c["name"], len(out), s["value"])
        return "variants %s: %d steps" % (c["name"], len(out))

    def gear(self):
        """F1: Rad aus dem Baukasten, eingerastet ans zuletzt gelegte oder irgendwohin"""
        import DesignGears as G
        z, m = self.rng.choice(G.TEETH), self.rng.choice([1.0, 1.0, 1.5])
        at = None if self.rng.random() < 0.6 else V(self.rng.uniform(-60, 60), self.rng.uniform(-60, 60), 0)
        f = G.add(self.doc, z, module=m, at=at, de=False)
        return "gear %s z%d m%g at %s" % (f.Name, z, m, at)

    def gear_drag(self):
        """F1: Rad schieben, meist an ein anderes heran (einrasten) oder auf dessen Mitte (stapeln)"""
        import DesignGears as G
        gs = G.gears(self.doc)
        g = self.pick([q for q in gs if q.own])
        if not g:
            return None
        other = self.pick(gs)
        if self.rng.random() < 0.7:
            cd = G.center_distance(g, other)  # Zahnstange zu Zahnstange: keiner (dann irgendwo daneben)
            d = self.rng.choice([self.rng.uniform(0, 2), (cd if cd is not None else 30.0) + self.rng.uniform(-2.5, 2.5)])
            a = self.rng.uniform(0, 2 * math.pi)
            p = other.center + V(math.cos(a), math.sin(a), 0) * d
        else:
            p = V(self.rng.uniform(-60, 60), self.rng.uniform(-60, 60), 0)
        r = G.place(self.doc, g.name, p)
        if r["snap"]:
            by = {q.name: q for q in G.gears(self.doc)}
            me, s = by[g.name], by[r["snap"]]
            if not G.meshes(me, s) or abs(G.phase_error(s, me)) > 1e-6 or s.name in r["clash"]:
                raise AssertionError("gear %s snapped to %s without tooth in gap (%.4f) or bumps it: %s"
                                     % (g.name, s.name, G.phase_error(s, me), r))
        self.doc.recompute()
        return "drag gear %s to (%.1f, %.1f): %s" % (g.name, p.x, p.y, r)

    def gear_turn(self):
        """F1: Rad drehen; die Kette dreht mit und bleibt im Eingriff, eine klemmende Kette bewegt sich gar nicht"""
        import DesignGears as G
        gs = G.gears(self.doc)
        g = self.pick(gs)
        if not g:
            return None
        before = {(a.name, b.name): G.phase_error(a, b) for a, b, r in G.links(gs) if G.meshes(a, b)}
        teeth = {q.name: (q.tooth, q.center) for q in gs}
        deg = self.rng.uniform(-400, 400)
        turned = G.turn(self.doc, g.name, deg)
        _, jam = G.train(G.gears(self.doc), g)
        by = {q.name: q for q in G.gears(self.doc)}
        if turned == jam:
            raise AssertionError("turn %s said %s, the train jams: %s" % (g.name, turned, jam))
        if not turned and any(not by[n].tooth.isEqual(t, 1e-9) or not by[n].center.isEqual(c, 1e-9)
                              for n, (t, c) in teeth.items()):
            raise AssertionError("a jammed train moved")
        for (a, b), e in before.items():
            d = (G.phase_error(by[a], by[b]) - e + 0.5) % 1.0 - 0.5
            if abs(d) > 1e-6:
                raise AssertionError("turning %s by %.1f° changed the mesh of %s and %s by %.6f" % (g.name, deg, a, b, d))
        self.doc.recompute()
        return "turn gear %s %.1f°%s" % (g.name, deg, "" if turned else " (jams)")

    def flex(self):
        """B9: Filmscharnier oder Festkörpergelenk als eigener Körper (die Warnung kommt genau dann, wenn die Dehnung
        über dem Wert für PLA liegt), oder Biegeschnitte von oben in einen Körper (nimmt nur weg, bleibt gültig)"""
        kind = self.rng.choice(["Living Hinge", "Flexure", "Kerf Bend", "Kerf Bend"])
        if kind != "Kerf Bend":
            t, g, angle = self.rng.uniform(0.3, 1.2), self.rng.uniform(1, 30), self.rng.uniform(5, 180)
            f = feature(self.doc, "Design::Primitive", Type=kind, Length=self.rng.uniform(4, 40),
                        Width=self.rng.uniform(4, 30), Height=self.rng.uniform(1.5, 10), Thickness=t, BendLength=g,
                        BendAngle=angle, PositionX=self.rng.uniform(-60, 60), PositionY=self.rng.uniform(-60, 60))
            new_body(f)
            self.doc.recompute()
            if "Invalid" not in f.State and ("may break" in f.Warning) != (t * math.radians(angle) / (2 * g) > 0.025):
                raise AssertionError("%s %s: warning %r at strain %.3f" % (kind, f.Name, f.Warning,
                                                                          t * math.radians(angle) / (2 * g)))
            return "%s %s t%.2f g%.1f %.0f° %s" % (kind, f.Name, t, g, angle, "warns" if f.Warning else "holds")
        b = self.pick(bodies(self.doc))
        tops = ["Face%d" % i for i, face in enumerate(b.Shape.Faces, 1) if face.Surface.TypeId == "Part::GeomPlane"
                and abs(face.normalAt(0, 0).z - 1) < 1e-6] if b else []
        if not tops:
            return None
        before = b.Shape.Volume
        f = feature(self.doc, "Design::Primitive", Design.componentOf(b), Type=kind, Radius=self.rng.uniform(2, 40),
                    BendAngle=self.rng.uniform(20, 180), RowSpacing=self.rng.uniform(0.5, 4))
        f.Plane = Design.stableRef(b, self.pick(tops))
        f.Operation = "Cut"
        Design.attachToBodies(f, [b])
        self.doc.recompute()
        if "Invalid" not in f.State and b.Shape.Volume > before + 1e-6:
            raise AssertionError("kerf %s added material to %s: %.3f -> %.3f" % (f.Name, b.Name, before, b.Shape.Volume))
        return "kerf %s in %s R%.1f %.0f° rows %.1f%s" % (f.Name, b.Name, f.Radius.Value, f.BendAngle.Value,
                                                         f.RowSpacing.Value, " refused" if "Invalid" in f.State else "")

    def mill(self):
        """E17: Fräsansicht eines Körpers mit zufälligem Fräser (die markierten Flächen sind nie mehr als die
        Oberfläche, Ecken sind Kanten der Form), dann die scharfen Innenecken runden oder freistellen: geht der Schritt
        ohne Warnung, bleibt keine scharfe Innenecke; Runden gibt Material dazu, Dogbone nimmt weg"""
        b = self.pick(bodies(self.doc))
        if not b or not b.Shape.Solids:
            return None
        Design.setProcess(self.doc, "CNC")
        tool, ratio = self.rng.uniform(1, 10), self.rng.uniform(1, 6)
        r = Design.millCheck(b, V(0, 0, 1), tool, ratio)
        marked = r["unreachable"] + r["narrow"] + r["deep"]
        if marked > b.Shape.Area * 1.01 + 1e-6 or min(r["unreachable"], r["narrow"], r["deep"]) < 0:
            raise AssertionError("mill %s marks %.1f mm² of %.1f mm²: %s" % (b.Name, marked, b.Shape.Area, r))
        if any(int(n[4:]) > len(b.Shape.Edges) for n in r["corners"]):
            raise AssertionError("mill %s: corners %s, the shape has %d edges" % (b.Name, r["corners"], len(b.Shape.Edges)))
        corners = Design.millCheck(b)["corners"]
        text = "mill %s Ø%.1f ×%.1f: %d corners" % (b.Name, tool, ratio, len(corners))
        if not corners or self.rng.random() < 0.4:
            return text
        dogbone, before = self.rng.random() < 0.5, b.Shape.Volume
        f = Design.millCorners(b, dogbone)
        self.doc.recompute()
        if "Invalid" in f.State or f.Warning:
            return text + (", dogbone" if dogbone else ", round") + " refused"
        left = Design.millCheck(b)["corners"]
        if left or (b.Shape.Volume > before + 1e-6 if dogbone else b.Shape.Volume < before - 1e-6):
            raise AssertionError("%s %s on %s: corners left %s, volume %.3f -> %.3f" % (
                "dogbone" if dogbone else "round", f.Name, b.Name, left, before, b.Shape.Volume))
        return text + (", dogbone " if dogbone else ", round ") + f.Name

    def laser(self):
        """E17 Laser: Scheiben aus einem Körper (jede Scheibe eine Platte, keine steckt in einer anderen) oder ein Kasten
        aus 5–6 Platten irgendwo mit Fingerzinken (kein Material verloren oder doppelt, jede Wand bleibt eine Platte),
        danach der DXF-Export dieser Platten"""
        import DesignLaser
        Design.setProcess(self.doc, "Laser")
        out = os.path.join(tempfile.mkdtemp(), "fuzz.dxf")
        if self.rng.random() < 0.5:
            b = self.pick(bodies(self.doc))
            if not b or not b.Shape.Solids:
                return None
            t = self.rng.uniform(1.5, 8)
            f = feature(self.doc, "Design::Slices", Design.componentOf(b), Thickness=t,
                        Method=self.rng.choice(["Stacked", "Interlocked"]), Spacing=self.rng.uniform(2 * t, 40))
            f.SourceBodies = [b]
            f.SourceFeatures = [Design.stateAtMarker(b)]  # wie der Befehl; b.Tip läge hinter der Marke (Zyklus, Seed 23)
            layers = Design.newBody(f)
            self.doc.recompute()
            text = "slices %s of %s %s t%.1f s%.1f" % (f.Name, b.Name, f.Method, t, f.Spacing.Value)
            if "Invalid" in f.State:
                return text + " refused: " + f.getStatusString()
            solids = layers.Shape.Solids
            # Krümel, in jeder Richtung kürzer als das Blatt dick ist, zählen nicht als Platte (plateOf)
            flat = [i for i, a in enumerate(solids) if Design.plate(a) is None and max(a.BoundBox.XLength,
                                                                                    a.BoundBox.YLength, a.BoundBox.ZLength) > t + 1e-6]
            touching = [(i, j) for i, a in enumerate(solids[:30]) for j, c in enumerate(solids[i + 1:30], i + 1)
                        if a.common(c).Volume > 1e-4]
            if not solids or flat or touching:
                raise AssertionError("%s: %d slices, not flat %s, overlapping %s; %s" % (
                    text, len(solids), flat, touching, [(str(a.BoundBox), len(a.Faces)) for a in solids[:4]]))
            plates = [layers]
            crumbs = sum(1 for a in solids if Design.plate(a) is None)  # erlaubt, siehe oben; der Export lässt sie weg
            text += ": %d" % len(solids)
        else:
            x0, y0, z0 = (self.rng.uniform(-200, 200) for _ in range(3))
            w, d, h, t = [self.rng.uniform(30, 150) for _ in range(3)] + [self.rng.uniform(1.5, 6)]
            blocks = [(x0, y0, z0, x0 + w, y0 + d, z0 + t), (x0, y0, z0, x0 + w, y0 + t, z0 + h),
                      (x0, y0 + d - t, z0, x0 + w, y0 + d, z0 + h), (x0, y0, z0, x0 + t, y0 + d, z0 + h),
                      (x0 + w - t, y0, z0, x0 + w, y0 + d, z0 + h)]
            if self.rng.random() < 0.5:
                blocks.append((x0, y0, z0 + h - t, x0 + w, y0 + d, z0 + h))  # Deckel
            plates = []
            for a in blocks:
                sk = sketch(self.doc, rect(*a[:2], *a[3:5]), App.Placement(V(0, 0, a[2]), App.Rotation()))
                plates.append(extrude(self.doc, sk, a[5] - a[2])[1])
            crumbs = 0
            union = plates[0].Shape.fuse([p.Shape for p in plates[1:]]).Volume
            f = Design.fingerJoints(plates)
            f.FingerWidth = self.rng.uniform(3, 30)
            self.doc.recompute()
            text = "finger joints %s: %d plates %.0f×%.0f×%.0f t%.1f width %.1f" % (
                f.Name, len(plates), w, d, h, t, f.FingerWidth.Value)
            if "Invalid" in f.State:
                return text + " refused: " + f.getStatusString()
            shapes = [p.Shape for p in plates]
            total, fused = sum(s.Volume for s in shapes), shapes[0].fuse(shapes[1:]).Volume
            bad = [p.Name for p in plates if len(p.Shape.Solids) != 1 or Design.plate(p.Shape.Solids[0]) is None]
            overlap = [(a.Name, c.Name) for i, a in enumerate(plates) for c in plates[i + 1:]
                       if a.Shape.common(c.Shape).Volume > 1e-4]
            if abs(total - union) > 1e-6 * union + 1e-3 or abs(fused - union) > 1e-6 * union + 1e-3 or bad or overlap:
                raise AssertionError("%s: volume %.3f / fused %.3f / before %.3f, not plates %s, overlapping %s" % (
                    text, total, fused, union, bad, overlap))
        try:
            files, skipped = DesignLaser.write(self.doc, out, plates)
        except ValueError as e:  # größer als das Blatt: die Oberfläche sagt es
            return text + ", export refused: " + str(e)[:60]
        if len(skipped) > crumbs:
            raise AssertionError("%s: export left out plates %s (%d crumbs)" % (text, skipped, crumbs))
        return text + ", %d files" % len(files)

    def resin(self):
        """E17 Harz: einen Körper manchmal erst ganz aushöhlen (Wandstärke ohne Öffnung), dann Harzansicht (markierte
        Flächen nie mehr als die Oberfläche) und Ablauflöcher: geht der Schritt ohne Fehler, bleibt kein geschlossener
        Hohlraum, und es kommt kein Material dazu"""
        b = self.pick(bodies(self.doc))
        if not b or not b.Shape.Solids:
            return None
        Design.setProcess(self.doc, "Resin")
        text = "resin %s" % b.Name
        if self.rng.random() < 0.6:
            shell = feature(self.doc, "Design::Shell", Design.componentOf(b), Edges=[], Size=self.rng.uniform(0.8, 4))
            Design.attachToBodies(shell, [b])
            self.doc.recompute()
            text += ", hollowed %s %.1f%s" % (shell.Name, shell.Size.Value, " refused" if "Invalid" in shell.State else "")
        r = Design.resinCheck(b)
        if r["overhang"] + r["thin"] > b.Shape.Area * 2.01 + 1e-6 or min(r["overhang"], r["thin"]) < 0:
            raise AssertionError("%s marks %.1f mm² of %.1f mm²: %s" % (text, r["overhang"] + r["thin"], b.Shape.Area, r))
        text += ": %d hollows" % r["hollows"]
        if not r["hollows"]:
            return text
        before = b.Shape.Volume
        f = Design.drainHollows(b)
        if f is None:
            raise AssertionError("%s: hollows but no drain holes" % text)
        if "Invalid" in f.State:
            return text + ", drain refused: " + f.getStatusString()
        left = Design.resinCheck(b)["hollows"]
        if left or b.Shape.Volume > before + 1e-6:
            raise AssertionError("%s, drain %s: %d hollows left, volume %.3f -> %.3f" % (
                text, f.Name, left, before, b.Shape.Volume))
        return text + ", drained " + f.Name

    def gear_part(self):
        """F3: Zahnstange oder Hohlrad aus dem Baukasten, am letzten Stirnrad oder irgendwo"""
        import DesignGears as G
        kind = self.rng.choice(["rack", "ring"])
        z = self.rng.randint(8, 30) if kind == "rack" else self.rng.randint(40, 72)
        m = self.rng.choice([1.0, 1.0, 1.5])
        at = None if self.rng.random() < 0.6 else V(self.rng.uniform(-60, 60), self.rng.uniform(-60, 60), 0)
        f = G.add(self.doc, z, module=m, at=at, de=False, kind=kind)
        return "%s %s z%d m%g at %s" % (kind, f.Name, z, m, at)

    def gear_helical(self):
        """F3c: schräges oder Pfeil-Rad (auch Hohlrad, Zahnstange); rastet ein, die Hand stellt das Einrasten"""
        import DesignGears as G
        kind = self.rng.choice(["spur", "spur", "spur", "ring", "rack"])
        z = {"spur": self.rng.choice(G.TEETH), "ring": self.rng.randint(48, 72), "rack": self.rng.randint(8, 24)}[kind]
        beta, herring = self.rng.choice([15.0, 20.0, 25.0]), self.rng.random() < 0.5
        f = G.add(self.doc, z, height=8, kind=kind, helix=beta, herringbone=herring, de=False)
        return "helical %s %s z%d β%g%s" % (kind, f.Name, z, beta, " herringbone" if herring else "")

    def gear_pulley(self):
        """F3b: Riemenscheibe (die zweite bekommt gleich einen Riemen) oder Riemen auf/ab"""
        import DesignGears as G
        if self.rng.random() < 0.3:
            return "belt toggle: " + G.belt_toggle(self.doc, de=False)
        z = self.rng.randint(12, 48)
        f = G.add(self.doc, z, kind="pulley", de=False)
        return "pulley %s z%d" % (f.Name, z)

    def gear_planetary(self):
        """F4: Planetengetriebe (mit Steg und gehaltenem Hohlrad) oder Lager zum Drucken in einem Stück; manchmal das
        Hohlrad loslassen oder ein Teil festhalten"""
        import DesignGears as G
        gs = G.gears(self.doc)
        if gs and self.rng.random() < 0.3:
            g = self.pick(gs)
            return "hold: " + G.toggle_held(self.doc, g.name, de=False)
        speed = 1 / self.rng.uniform(3, 9)
        herring = self.rng.random() < 0.3
        name, text = G.lay_planetary(self.doc, speed, module=self.rng.choice([1.0, 1.5]), height=8,
                                     planets=self.rng.choice([3, 3, 4]), helix=20 if herring else 0, herringbone=herring,
                                     de=False)
        return "planetary %s: %s" % (name, text)

    def gear_bevel(self):
        """F3d: Kegelradpaar im rechten Winkel"""
        import DesignGears as G
        name, text = G.lay_bevel(self.doc, self.rng.choice([1.0, 0.8, 1.25]), module=self.rng.choice([1.0, 1.5]), de=False)
        return "bevel %s: %s" % (name, text)

    def gear_worm(self):
        """F3d: Schnecke und Rad"""
        import DesignGears as G
        name, text = G.lay_worm(self.doc, 1 / self.rng.choice([10, 20, 30, 40]), module=self.rng.choice([1.0, 1.5]),
                                de=False)
        return "worm %s: %s" % (name, text)

    def gear_cycloid(self):
        """F5: Zykloidgetriebe; danach die Kurbel ein Stück drehen (an der Welle oder an der Scheibe, ohne weiteren Zufall:
        die Zufallsfolge der Funde bleibt) und prüfen, dass sich Scheibe, Bolzenring, Welle und Abtrieb nicht schneiden"""
        import DesignGears as G
        import DesignSheet
        name, text = G.lay_cycloid(self.doc, 1 / self.rng.choice([6, 10, 15, 25]), de=False)
        crank = self.rng.uniform(-200, 200)
        gs = {g.name: g for g in G.gears(self.doc)}
        disc = gs[name]
        ring = G.cycloid_ring(disc, list(gs.values()))
        on_axis = [g for g in gs.values() if g.kind in ("shaft", "carrier") and G.distance(ring, g) < G.EPS]
        shaft = [g for g in on_axis if g.kind == "shaft"]
        G.turn(self.doc, shaft[0].name if crank > 0 and shaft else name, crank)
        gs = {g.name: g for g in G.gears(self.doc)}
        parts = [gs[n] for n in [name, ring.name] + [g.name for g in on_axis]]
        world = [DesignSheet.world_shape(G._bodies(g.comp)[0]) for g in parts]
        for i in range(len(parts)):
            for j in range(i + 1, len(parts)):
                v = world[i].common(world[j]).Volume
                if v > 0.05:
                    raise AssertionError("cycloid: %s cuts %s by %.3f mm³ after %.1f° of crank" % (
                        parts[i].obj.Type, parts[j].obj.Type, v, crank))
        return "cycloid %s: %s, crank %.1f°" % (name, text, crank)

    def save_reload(self):
        before = volumes(self.doc)
        self.doc = save_and_reload(self.doc)
        self.doc.recompute()
        after = volumes(self.doc)
        if before != after:
            raise AssertionError("save and reload changed bodies: %s -> %s" % (before, after))
        return "save and reload"

    # Tabellen nie ändern, nur eine neue anhängen (REGRESSIONS hängen daran); STEPS ist die neueste
    TABLES = {1: [(box, 3), (sketch_on_face, 4), (extrude_last, 5), (press_pull, 2), (fillet, 1), (delete, 1),
                  (rollback, 1), (move, 1), (edit_distance, 2), (save_reload, 1)]}
    STEPS = [(box, 3), (sketch_on_face, 4), (extrude_last, 5), (press_pull, 2), (fillet, 1), (delete, 1), (rollback, 1),
             (move, 1), (edit_distance, 2), (save_reload, 1), (hole, 2),
             (fit, 1), (learn_printer, 1)]
    TABLES[2] = list(STEPS)  # 01.12.2026: Bohrung, Passung, Drucker lernt (Phase 15)
    STEPS += [(gear, 2), (gear_drag, 2), (gear_turn, 2)]
    TABLES[3] = list(STEPS)  # 01.12.2026: Zahnrad-Baukasten (F1)
    STEPS += [(gear_part, 1)]
    TABLES[4] = list(STEPS)  # 01.12.2026: Zahnstange und Hohlrad (F3)
    STEPS += [(gear_helical, 1)]
    TABLES[5] = list(STEPS)  # 01.12.2026: Schräg- und Pfeilverzahnung (F3c)
    STEPS += [(gear_pulley, 1)]
    TABLES[6] = list(STEPS)  # 01.12.2026: Riemenscheiben und Riemen (F3b)
    STEPS += [(gear_planetary, 1)]
    TABLES[7] = list(STEPS)  # 02.12.2026: Planetengetriebe, Steg, Halten (F4)
    STEPS += [(gear_bevel, 1)]
    TABLES[8] = list(STEPS)  # 02.12.2026: Kegelradpaar (F3d)
    STEPS += [(gear_worm, 1)]
    TABLES[9] = list(STEPS)  # 02.12.2026: Schnecke und Rad (F3d)
    STEPS += [(gear_cycloid, 1)]
    TABLES[10] = list(STEPS)  # 02.12.2026: Zykloidgetriebe (F5)
    STEPS += [(parameter, 2), (variants, 2)]
    TABLES[11] = list(STEPS)  # 03.12.2026: Parameter in der Notiz, Varianten-Galerie (A5)
    STEPS += [(flex, 2)]
    TABLES[12] = list(STEPS)  # 03.12.2026: Filmscharnier, Festkörpergelenk, Biegeschnitte (B9)
    STEPS += [(mill, 2)]
    TABLES[13] = list(STEPS)  # 03.12.2026: Fertigungsart CNC, Fräsansicht, Innenecken (E17)
    STEPS += [(laser, 2)]
    TABLES[14] = list(STEPS)  # 03.12.2026: Laser, Fingerzinken, Scheiben (E17)
    STEPS += [(resin, 2)]
    TABLES[15] = STEPS  # 04.12.2026: Harz, Hohlräume, Ablauflöcher (E17)

    def step(self):
        fns, weights = zip(*getattr(self, "table", self.STEPS))
        fn = self.rng.choices(fns, weights)[0]
        if os.environ.get("FUZZ_TRACE"):  # hängt ein Schritt, steht hier welcher
            print("  start: " + fn.__name__, flush=True)
        try:
            text = fn(self)
        except (AssertionError, AttributeError, TypeError, NameError):  # Fehler im Test oder echter Befund
            raise
        except Exception as e:  # Schritt nicht möglich (FreeCAD/OCC lehnt ab): die Oberfläche zeigt dann nur einen Hinweis
            text = "%s refused: %s" % (fn.__name__, str(e).splitlines()[0][:80] if str(e) else type(e).__name__)
        if text:
            self.log.append(text)
            if os.environ.get("FUZZ_TRACE"):  # stürzt der Prozess ab, steht hier, was bis dahin geschah
                print("  step: " + text, flush=True)


def output_problems(doc):
    """Phase 15: was aus jedem Design herauskommen muss, egal wie es entstand. Werkstattblatt (12.5): jedes Blatt
    entsteht, jede Bohrung hat einen Text, das PDF ist geschrieben. Texte, leer = gut"""
    import DesignSheet
    problems = []
    try:
        pages = DesignSheet.pages(doc, de=False)
        for p in pages:
            for row in p.meta["holes"]:
                if not row[3] or "None" in row[3] or "nan" in row[3]:
                    problems.append("workshop sheet: bad hole text %r" % (row,))
        if pages:
            DesignSheet.write_pdf(os.path.join(tempfile.mkdtemp(), "fuzz.pdf"), pages)
    except Exception as e:
        problems.append("workshop sheet failed: %s: %s" % (type(e).__name__, e))
    try:  # C12 Nachmessen: dieselben Kennungen wie das Blatt, jeder Durchmesser positiv
        for m in DesignSheet.measurable(doc, de=False):
            if not m["diameter"] > 0 or not m["id"]:
                problems.append("measure the print: bad row %r" % (m,))
    except Exception as e:
        problems.append("measure the print failed: %s: %s" % (type(e).__name__, e))
    try:  # A1 Druckzeit und Gramm: endlich, nicht negativ; je Schritt endlich
        import math
        import DesignCost
        t, g = DesignCost.estimate(doc)
        if not (math.isfinite(t) and math.isfinite(g) and t >= 0 and g >= 0):
            problems.append("print estimate: %r, %r" % (t, g))
        for o in Design.timeline(doc):
            d = DesignCost.step_delta(o)
            if d and not all(math.isfinite(v) for v in d):
                problems.append("print estimate of step %s: %r" % (o.Name, d))
    except Exception as e:
        problems.append("print estimate failed: %s: %s" % (type(e).__name__, e))
    try:  # A3 Kippt es?: endliche Werte, Richtung ein Einheitsvektor
        import DesignNotes
        s = DesignNotes.stability(doc)
        if s and not (math.isfinite(s["angle"]) and math.isfinite(s["height"])
                      and (s["toward"] == (0.0, 0.0) or abs(math.hypot(*s["toward"]) - 1) < 1e-6)):
            problems.append("stability: %r" % (s,))
    except Exception as e:
        problems.append("stability failed: %s: %s" % (type(e).__name__, e))
    try:  # A5: was die Galerie zur Wahl stellt, geht als JSON ans Panel
        import json
        import DesignNotes
        json.dumps(DesignNotes.gallery_choices(doc, de=False))
    except Exception as e:
        problems.append("variant choices failed: %s: %s" % (type(e).__name__, e))
    try:  # D16 Veröffentlichen: je gedrucktes Teil ein 3MF und das ZIP; das Design danach wie vorher (Konfigurationen)
        import DesignPublish

        def state():
            return ({o.Name: o.Shape.Volume for o in doc.Objects if o.TypeId == "Design::Body" and not o.Shape.isNull()},
                    {o.Name: o.Text for o in doc.Objects if o.TypeId == "Design::Note"})

        (vol0, text0), n = state(), len(DesignPublish.parts(doc))
        if n:
            r = DesignPublish.publish(doc, os.path.join(tempfile.mkdtemp(), "package"), de=False, images=False)
            files = [f for f in os.listdir(r["folder"]) if f.endswith(".3mf")]
            if r["parts"] != n or len(files) != n or not os.path.isfile(r["zip"]):
                problems.append("publish: %d parts, %d files %s" % (n, len(files), files))
        vol1, text1 = state()
        moved = [k for k in vol0 if k not in vol1 or abs(vol0[k] - vol1[k]) > 1e-6 * max(1.0, vol0[k])]
        if moved or text0 != text1:
            problems.append("publish changed the design: bodies %s, notes %s" % (moved, [
                (k, [l for l in text0[k].splitlines() if l not in text1.get(k, "").splitlines()],
                 [l for l in text1.get(k, "").splitlines() if l not in text0[k].splitlines()])
                for k in text0 if text1.get(k) != text0[k]]))
    except Exception as e:
        problems.append("publish failed: %s: %s" % (type(e).__name__, e))
    try:  # C13 Handy: das Modell fürs Handy ist das sichtbare Design 1:1 in Metern, y oben, auf dem Tisch (y = 0)
        import DesignPhone
        import DesignPublish
        import DesignSheet
        ms = DesignPhone.meshes(doc)
        if ms:
            bb = App.BoundBox()
            for b in [b for bs in DesignPublish.groups(doc).values() for b in bs]:
                bb.add(DesignSheet.world_shape(b).optimalBoundingBox(False, False))  # BoundBox umfasst Pole
            pts = [p for _, ps, _, _ in ms for p in ps]
            size = [1000 * (max(p[k] for p in pts) - min(p[k] for p in pts)) for k in range(3)]
            want = (bb.XLength, bb.ZLength, bb.YLength)
            # Tessellierung liegt auf den Flächen: höchstens die Toleranz kleiner als der Hüllquader
            if any(abs(s - w) > max(0.05, bb.DiagonalLength / 500) for s, w in zip(size, want)) \
                    or abs(min(p[1] for p in pts)) > 1e-6:
                problems.append("phone model %s mm, design %s mm" % ([round(s, 3) for s in size],
                                                                     [round(w, 3) for w in want]))
            folder = tempfile.mkdtemp()
            DesignPhone.write_glb(ms, os.path.join(folder, "m.glb"))
            DesignPhone.write_usdz(ms, os.path.join(folder, "m.usdz"))
    except Exception as e:
        problems.append("phone model failed: %s: %s" % (type(e).__name__, e))
    try:  # A2 Hält das? Größter Körper, oben belastet, unten gehalten: ein bekannter Satz oder endliche Werte, linear
        solids = [o for o in doc.Objects if o.TypeId == "Design::Body" and o.Visibility and not o.Shape.isNull()
                  and o.Shape.Faces and o.Shape.Volume > 1e-6]
        if solids:
            b = max(solids, key=lambda o: o.Shape.Volume)
            fs = b.Shape.Faces
            top = "Face%d" % (1 + max(range(len(fs)), key=lambda k: fs[k].CenterOfMass.z))
            bottom = "Face%d" % (1 + min(range(len(fs)), key=lambda k: fs[k].CenterOfMass.z))
            if top != bottom:
                try:
                    r1 = Design.holdCheck(b, [top], App.Vector(0, 0, -10), [bottom], None, 3000)
                    r2 = Design.holdCheck(b, [top], App.Vector(0, 0, -20), [bottom], None, 3000)
                    if r1["cells"] != r2["cells"]:  # dieselbe Form: dieselben Würfel (fand: Netz änderte den Strahlenschnitt)
                        problems.append("hold %s: %d cells, then %d" % (b.Label, r1["cells"], r2["cells"]))
                    if not (math.isfinite(r1["sag"]) and r1["safety"] > 0 and math.isfinite(r1["voxel"])
                            and sum(r1["colors"]) > 0
                            and (r1["safety"] > 1e200 or abs(r2["safety"] * 2 - r1["safety"]) <= 2e-3 * r1["safety"])):
                        problems.append("hold %s: %r / %r" % (b.Label, r1, r2))
                except ValueError as e:
                    if not any(k in str(e) for k in ("too small", "not connected", "no volume")):
                        problems.append("hold %s: %s" % (b.Label, e))
    except Exception as e:
        problems.append("hold failed: %s: %s" % (type(e).__name__, e))
    try:  # D15 Review-Datei: jede Fläche im Betrachter (sonst ein Loch), Fläche wie der Körper, Zahlen endlich, liest sich zurück
        import base64
        import struct
        import DesignPublish
        import DesignReview
        import DesignSheet
        m = DesignReview.model(doc)
        # gleiche Reihenfolge wie model() (Namen können doppelt sein)
        pairs = [(b.Label, s) for bs in DesignPublish.groups(doc).values() for b in bs
                 for s in [DesignSheet.world_shape(b)] if s.Faces]
        if [n for n, _ in pairs] != [b["name"] for b in m["bodies"]]:
            problems.append("review model has %s, design %s" % ([b["name"] for b in m["bodies"]], [n for n, _ in pairs]))
        for b, (_, s) in zip(m["bodies"], pairs):
            pos = struct.unpack("<%df" % (len(base64.b64decode(b["pos"])) // 4), base64.b64decode(b["pos"]))
            tri = struct.unpack("<%dI" % (len(base64.b64decode(b["tri"])) // 4), base64.b64decode(b["tri"]))
            face = set(struct.unpack("<%dI" % (len(base64.b64decode(b["face"])) // 4), base64.b64decode(b["face"])))
            area = 0.0
            for t in range(0, len(tri), 3):
                p = [App.Vector(*pos[3 * tri[t + k]:3 * tri[t + k] + 3]) for k in range(3)]
                area += (p[1] - p[0]).cross(p[2] - p[0]).Length / 2
            missing = [n for n, f in enumerate(s.Faces, 1) if n not in face and f.Area > 1e-3]
            if missing or not all(map(math.isfinite, pos)) or abs(area - s.Area) > 0.02 * s.Area + 0.01:
                problems.append("review model %s: faces %s missing, area %.3f of %.3f" % (b["name"], missing, area, s.Area))
        if m["bodies"]:
            path = os.path.join(tempfile.mkdtemp(), "review.html")
            DesignReview.export(doc, path)
            r = DesignReview.read(path)
            if r["uid"] != doc.Uid or r["notes"] or r["strokes"]:
                problems.append("review file reads back as %r" % ({k: r[k] for k in ("uid", "notes", "strokes")},))
    except Exception as e:
        problems.append("review file failed: %s: %s" % (type(e).__name__, e))
    try:  # F1 Zahnräder: Räder im Eingriff mit Zahn in Lücke überlappen nie (solange niemand ihren Körper änderte)
        import json
        import DesignGears as G
        import DesignSheet
        gs = G.gears(doc)

        def plain(g):
            bodies = G._bodies(g.comp) if g.own else []
            return len(bodies) == 1 and abs(bodies[0].Shape.Volume - g.obj.Shape.Volume) < 1e-6

        for a, b, r in G.links(gs):
            if not G.stacked(a, b) and abs(G.phase_error(a, b)) < 1e-6 and plain(a) and plain(b):
                v = DesignSheet.world_shape(G._bodies(a.comp)[0]).common(DesignSheet.world_shape(G._bodies(b.comp)[0])).Volume
                if v > 0.05:
                    problems.append("gears %s (z%d) and %s (z%d) mesh but overlap by %.3f mm³" % (a.name, a.z, b.name, b.z, v))
        json.dumps(G.listing(doc))
        for a, b in G.belted(gs):  # Riemen: endliche Länge, mindestens um beide Scheiben herum
            length = G.belt_length(a, b)
            if not math.isfinite(length) or length < math.pi * (a.r + b.r):
                problems.append("belt %s-%s: %r mm" % (a.name, b.name, length))
        for g in gs:
            if not G.summary(doc, g.name, de=False):
                problems.append("gear %s has no summary" % g.name)
            G.advice(doc, g.name, 1.0, de=False)  # was das Panel für jedes Rad als Antrieb zeigt
            G.captions(doc, g.name, 30, torque=1.0, de=False)
        if gs:  # F6: Drehzahl, Moment, Spiel endlich; unveränderte Räder im Eingriff stoßen auch beim Drehen nicht
            g = gs[0]
            for n, values in G.loads(doc, g.name, 30, torque=1.0).items():
                if not all(math.isfinite(v) for v in values):
                    problems.append("gear %s loads: %r" % (n, values))
            G.play_text(doc, g.name, de=False)
            by = {q.name: q for q in gs}
            for a, b, v, at in G.interference(doc, g.name, samples=4):  # 4 reichen hier, die Phase ist exakt
                if plain(by[a]) and plain(by[b]) and abs(G.phase_error(by[a], by[b])) < 1e-6:
                    problems.append("gears %s and %s collide at %.1f° while turning (%.3f mm³)" % (a, b, at, v))
    except Exception as e:
        problems.append("gears failed: %s: %s" % (type(e).__name__, e))
    try:  # B11 Stempel: ein Dom mit Rundung auf die größte ebene Fläche (an einer Kopie): fehlerfrei, nie mehr als er selbst
        problems += stamp_problems(doc)
    except Exception as e:
        problems.append("stamp failed: %s: %s" % (type(e).__name__, e))
    return problems


_stamp = {}


def stamp_problems(doc):
    import DesignStamp
    if "path" not in _stamp:  # einmal je Lauf: Platte, Dom r 4 × 8 mit 1 mm Rundung oben
        src = new_doc("StampSource")
        _, a = box(src, 30, 30, 5)
        plate = a.Shape.Volume
        sk = sketch(src, [], support=(a, top_face(a)))
        c = sk.Placement.inverse().multVec(App.Vector(15, 15, 5))
        sk.addGeometry(Part.Circle(App.Vector(c.x, c.y, 0), App.Vector(0, 0, 1), 4))
        src.recompute()
        f, _ = extrude(src, sk, 8, op="Join", bodies=[a])
        fil = dress(src, "Design::Fillet", a, [edge_where(a, lambda p: abs(p.z - 13) < 1e-6)], Size=1)
        Design.setTimelineGroup([sk, f, fil], "Boss")
        _stamp["gain"] = a.Shape.Volume - plate
        _stamp["path"] = DesignStamp.save(src, "Boss", os.path.join(tempfile.mkdtemp(), "Stamps"))
        App.closeDocument(src.Name)
    best = None
    for b in doc.Objects:
        if b.TypeId != "Design::Body" or b.Shape.isNull() or not b.Shape.Solids:
            continue
        for i, f in enumerate(b.Shape.Faces, 1):
            c = f.CenterOfMass
            if f.Surface.TypeId == "Part::GeomPlane" and f.isInside(c, 1e-6, True) and (not best or f.Area > best[0]):
                best = (f.Area, b.Name, "Face%d" % i, c)
    if not best or best[0] < 400:
        return []
    copy = os.path.join(tempfile.mkdtemp(), "copy.FCStd")
    doc.saveCopy(copy)
    d = App.openDocument(copy, True)
    try:
        d.recompute()
        body = d.getObject(best[1])
        before = body.Shape.Volume
        at = Design.componentOf(body).getGlobalPlacement().multVec(best[3])  # Shape liegt in der Komponente
        made = DesignStamp.insert(d, _stamp["path"], body, best[2], at)
        bad = [(o.Name, o.getStatusString()) for o in made if "Invalid" in o.State]
        gain = body.Shape.Volume - before
        tol = 1e-5 * before + 1e-6 * _stamp["gain"]  # Volumen von BSpline-Flächen ist nur auf ~1e-6 genau (Seed 9)
        if bad or gain < -tol or gain > _stamp["gain"] + tol:
            return ["stamp on %s.%s: %s, gained %.3f of %.3f mm³" % (best[1], best[2], bad, gain, _stamp["gain"])]
        return []
    finally:
        App.closeDocument(d.Name)


class Fuzz(DesignTest):
    def tearDown(self):
        import DesignCalibrate
        DesignCalibrate.forget()  # der gelernte Ausgleich gilt sonst in allen folgenden Tests
        super().tearDown()

    def run_seed(self, seed, start=None, table=None):
        print("fuzz seed %d%s" % (seed, " on " + start if start else ""), flush=True)  # bricht der Prozess ab: welcher
        import DesignCalibrate
        DesignCalibrate.forget()  # jeder Seed für sich: was ein früherer gelernt hat, änderte sonst die Formen
        wf = Workflow(self.doc if start is None else App.openDocument(start), random.Random(seed))
        table = table or TABLE
        if table:
            wf.table = Workflow.TABLES[table]
        if start is None:
            wf.box()
        for i in range(STEPS):
            wf.step()
            problems = model_problems(wf.doc)
            if problems:
                self.fail("FUZZ_SEED=%d%s, after step %d:\n  %s\nproblems:\n  %s" % (
                    seed, " FUZZ_FILES=" + start if start else "", i + 1, "\n  ".join(wf.log), "\n  ".join(problems)))
        problems = output_problems(wf.doc)
        if problems:
            self.fail("FUZZ_SEED=%d%s, outputs at the end:\n  %s\nproblems:\n  %s" % (
                seed, " FUZZ_FILES=" + start if start else "", "\n  ".join(wf.log), "\n  ".join(problems)))

    def test_random_workflows(self):
        for seed in SEEDS:
            with self.subTest(seed=seed):
                for d in list(App.listDocuments()):
                    App.closeDocument(d)
                self.doc = new_doc("Fuzz%d" % seed)
                self.run_seed(seed)

    def test_regressions(self):
        global STEPS
        for seed, steps, table in REGRESSIONS:
            with self.subTest(seed=seed):
                for d in list(App.listDocuments()):
                    App.closeDocument(d)
                self.doc = new_doc("Fuzz%d" % seed)
                old, STEPS = STEPS, steps
                try:
                    self.run_seed(seed, table=table)
                finally:
                    STEPS = old

    def test_random_workflows_on_real_files(self):
        if not FILES:
            self.skipTest("FUZZ_FILES not set")
        for path in FILES:
            for seed in SEEDS:
                with self.subTest(file=path, seed=seed):
                    for d in list(App.listDocuments()):
                        App.closeDocument(d)
                    copy = os.path.join(tempfile.mkdtemp(), "real.FCStd")
                    shutil.copy(path, copy)
                    self.run_seed(seed, copy)
