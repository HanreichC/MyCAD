# SPDX-License-Identifier: LGPL-2.1-or-later
"""Testteil fürs Druckerprofil (Plan 12.4): Passungsplatte mit acht Löchern (Spiel 0,05 … 0,40 mm je Seite) und ein
Stift dazu, eine Grenzen-Platte mit Überhängen (30 … 70°) und dünnen Wänden (0,4 … 1,2 mm). Ausdrucken, ansehen und in
den Einstellungen anklicken, was passt: daraus werden Spiel, Überhanggrenze und kleinste Wand (values())."""

PIN = 6.0                                        # Stift-Durchmesser in mm
CLEARANCES = [0.05 * (i + 1) for i in range(8)]  # Spiel je Seite der Löcher 1 … 8
ANGLES = [30, 40, 50, 60, 70]                    # Überhänge, gemessen ab der Senkrechten (wie die Druckansicht)
WALLS = [0.4, 0.6, 0.8, 1.0, 1.2]                # Wandstärken in mm


def values(hole=None, angle=None, wall=None):
    """Einstellungen aus dem, was gepasst hat: hole = Loch 1 … 8, in das der Stift gerade so gleitet (normal);
    eng und locker je 0,1 mm weniger und mehr (Loch 4 ergibt die Vorgaben 0,1 / 0,2 / 0,3).
    angle = letzter saubere Überhang, wall = dünnste ganze Wand"""
    out = {}
    if hole:
        c = CLEARANCES[hole - 1]
        out.update(PrintFitTight=round(max(0.0, c - 0.1), 2), PrintFitNormal=round(c, 2), PrintFitLoose=round(c + 0.1, 2))
    if angle:
        out["OverhangAngle"] = float(angle)
    if wall:
        out["MinWall"] = float(wall)
    return out


def apply(**answers):
    """values() in die Einstellungen schreiben (Passung, Gewinde und Druckansicht lesen sie dort); Rückgabe: values()"""
    import FreeCAD as App
    found = values(**answers)
    grp = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")
    for key, value in found.items():
        grp.SetFloat(key, value)
    return found


# --- C12 Nachmessen: gedruckte Durchmesser messen, das Profil lernt den Ausgleich -----------------------------------
LIMIT = 1.0  # mehr als 1 mm daneben ist ein Tippfehler (55 statt 5,5) oder das falsche Loch, keine Druckabweichung
KINDS = {True: ("PrintHoleK", "PrintHoleC"), False: ("PrintShaftK", "PrintShaftC")}


def parse_number(text):
    """"5,31", "5.31", " 5.31 mm" → 5.31; None, wenn es keine Zahl ist (Messschieber tippen Punkt, Menschen Komma)"""
    t = str(text).strip().lower().replace("mm", "").replace("ø", "").replace(",", ".").strip()
    try:
        v = float(t)
    except ValueError:
        return None
    return v if v > 0 and v == v and v != float("inf") else None


def fit_line(pairs):
    """Ausgleichsgerade gedruckt = k · gezeichnet + c über [(gezeichnet, gedruckt)]. Ein Durchmesser allein (oder alle
    gleich): nur die Verschiebung (k = 1). k bleibt in 0,9 … 1,1, sonst ist die Messung zu klein gestreut"""
    n = len(pairs)
    if not n:
        return 1.0, 0.0
    mx = sum(p for p, _ in pairs) / n
    my = sum(m for _, m in pairs) / n
    sxx = sum((p - mx) ** 2 for p, _ in pairs)
    if sxx < 1.0:  # Durchmesser liegen weniger als ~1 mm auseinander: Steigung nicht bestimmbar
        return 1.0, my - mx
    k = sum((p - mx) * (m - my) for p, m in pairs) / sxx
    k = min(1.1, max(0.9, k))
    return k, my - k * mx


def measurements():
    """Gespeicherte Messungen [(Art, gezeichnet, gedruckt)] aus den Einstellungen (PrintMeasurements); Art True =
    Bohrung, False = Welle, "w" = Zahnweite W_k eines Stirnrads (F8)"""
    import FreeCAD as App
    text = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD").GetString("PrintMeasurements", "")
    out = []
    for item in text.split("|"):
        parts = item.split(";")
        if len(parts) == 3:
            try:
                out.append(({"h": True, "w": "w"}.get(parts[0], False), float(parts[1]), float(parts[2])))
            except ValueError:
                pass
    return out


def check(drawn, printed):
    """Fehlertext für eine Messung oder "" (gültig)"""
    if printed is None:
        return "not a number"
    if abs(printed - drawn) > LIMIT:
        return "more than %g mm off" % LIMIT
    return ""


def learn(new, replace=False):
    """Messungen [(Art, gezeichnet, gedruckt)] dazunehmen (replace: nur diese), Geraden je Art neu rechnen und
    speichern, offene Designs mit Druck-Schritten neu rechnen. Ungültige (check) bleiben draußen. Zahnweiten (Art "w"):
    der Mittelwert, um den sie gedruckt größer sind, wird PrintGearSpan; die Räder zeichnen ihre Zähne so viel dünner.
    ponytail: eine Zahl für alle Räder; hängt es vom Modul ab, je Modul mitteln.
    Rückgabe: {"holes": n, "shafts": n, "gears": n, "rejected": [(…, Grund)]}"""
    import FreeCAD as App
    grp = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")
    keep, rejected = [], []
    for m in new:
        why = check(m[1], m[2])
        (rejected.append((m, why)) if why else keep.append(m))
    allm = keep if replace else measurements() + keep
    grp.SetString("PrintMeasurements", "|".join("%s;%.4f;%.4f" % ("w" if h == "w" else "h" if h else "s", d, p)
                                                for h, d, p in allm))
    for hole, (kk, cc) in KINDS.items():
        k, c = fit_line([(d, p) for h, d, p in allm if h is hole])
        grp.SetFloat(kk, k)
        grp.SetFloat(cc, c)
    spans = [p - d for h, d, p in allm if h == "w"]
    grp.SetFloat("PrintGearSpan", sum(spans) / len(spans) if spans else 0.0)
    refresh()
    return {"holes": sum(1 for m in allm if m[0] is True), "shafts": sum(1 for m in allm if m[0] is False),
            "gears": len(spans), "rejected": rejected}


def forget():
    """Alle Messungen verwerfen: kein Ausgleich mehr"""
    import FreeCAD as App
    grp = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")
    grp.SetString("PrintMeasurements", "")
    for kk, cc in KINDS.values():
        grp.SetFloat(kk, 1.0)
        grp.SetFloat(cc, 0.0)
    grp.SetFloat("PrintGearSpan", 0.0)
    refresh()


def compensation(diameter, hole):
    """Um wie viel gezeichnet größer (negativ: kleiner), damit es gedruckt diameter misst (wie Design.printCompensation)"""
    import FreeCAD as App
    grp = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")
    kk, cc = KINDS[bool(hole)]
    k, c = grp.GetFloat(kk, 1.0), grp.GetFloat(cc, 0.0)
    return 0.0 if not 0.5 <= k <= 1.5 else (diameter - c) / k - diameter


def gear_span():
    """F8: um so viel kommt die Zahnweite gedruckt größer heraus (mm; wie Design.printGearSpan, Unsinn zählt nicht)"""
    import FreeCAD as App
    c = App.ParamGet("User parameter:BaseApp/Preferences/MyCAD").GetFloat("PrintGearSpan", 0.0)
    return c if abs(c) <= 1 else 0.0


GEARS = ("Spur Gear", "Ring Gear", "Gear Rack", "Bevel Gear", "Worm")  # lesen PrintGearSpan


def refresh():
    """Schritte, die den Ausgleich lesen (Druck-Passung, Druck-Gewinde, Einschmelzmutter), in allen offenen Designs neu
    rechnen: das Profil gilt sofort, nicht erst bei der nächsten Änderung"""
    import FreeCAD as App
    for doc in App.listDocuments().values():
        touched = False
        for o in doc.Objects:
            print_fit = o.TypeId == "Design::Fitting" and str(o.Fit).startswith("3D print")
            print_thread = o.TypeId == "Design::Thread" and o.ForPrinting
            insert = o.TypeId == "Design::Fastener" and o.Bottom == "Heat-set insert"
            gear = o.TypeId == "Design::Primitive" and o.Type in GEARS
            if print_fit or print_thread or insert or gear:
                o.touch()
                touched = True
        if touched:
            doc.recompute()


def _engrave(solid, texts, font, size, top):
    """Ziffern 0,6 mm tief in die Oberseite (z = top) schneiden: [(Text, x, y)]; ohne Schrift nur Kerben am ersten"""
    import FreeCAD as App
    import Part
    V = App.Vector
    cutters = []
    for text, x, y in texts:
        if font:
            for char in Part.makeWireString(text, font, size):
                if char:
                    face = Part.makeFace(char, "Part::FaceMakerBullseye")
                    face.translate(V(x, y, top - 0.6))
                    cutters.append(face.extrude(V(0, 0, 1)))
        elif text in ("1", "30", "0.4"):  # ponytail: ohne Schrift zählt man ab der Kerbe; reicht für acht Löcher
            cutters.append(Part.makeCylinder(0.8, 1, V(x + 1, y + size / 2, top - 0.6)))
    return solid.cut(Part.makeCompound(cutters)).removeSplitter() if cutters else solid


def shapes(font=""):
    """[(Name, Solid)]: Passungsplatte, Stift, Grenzen-Platte; flach aufs Bett gelegt, nebeneinander"""
    import math
    import FreeCAD as App
    import Part
    V = App.Vector
    # Passungsplatte 88 x 24 x 4: Löcher in einer Reihe, darunter ihre Nummer
    plate = Part.makeBox(88, 24, 4)
    holes = [Part.makeCylinder(PIN / 2 + c, 6, V(8 + 10 * i, 15, -1)) for i, c in enumerate(CLEARANCES)]
    plate = plate.cut(Part.makeCompound(holes))
    plate = _engrave(plate, [(str(i + 1), 6.5 + 10 * i, 2.5) for i in range(len(CLEARANCES))], font, 4, 4)
    # Stift: steht (wird rund), oben 0,5 mm Fase zum Einführen
    pin = Part.makeCylinder(PIN / 2, 12, V(100, 12, 0))
    pin = pin.makeChamfer(0.5, [e for e in pin.Edges if e.CenterOfMass.z > 11.9])
    # Grenzen-Platte 70 x 36 x 2 hinter der Passungsplatte: links Überhänge (Finnen, die um den Winkel kippen),
    # rechts Wände; jede Reihe 7 mm, dahinter ihre Zahl
    y0, h = 34, 5
    limits = Part.makeBox(70, 36, 2, V(0, y0, 0))
    for k, a in enumerate(ANGLES):
        lean = h * math.tan(math.radians(a))
        y = y0 + 2 + 7 * k
        profile = Part.Face(Part.makePolygon([V(3, y, 2), V(5, y, 2), V(5 + lean, y, 2 + h), V(3 + lean, y, 2 + h), V(3, y, 2)]))
        limits = limits.fuse(profile.extrude(V(0, 4, 0)))
    for k, t in enumerate(WALLS):
        y = y0 + 3.5 + 7 * k
        limits = limits.fuse(Part.makeBox(14, t, 8, V(38, y - t / 2, 2)))
    labels = [(str(a), 21, y0 + 2 + 7 * k) for k, a in enumerate(ANGLES)]
    labels += [(("%.1f" % t), 55, y0 + 2 + 7 * k) for k, t in enumerate(WALLS)]
    limits = _engrave(limits.removeSplitter(), labels, font, 3.5, 2)
    return [("Fit Plate", plate), ("Pin", pin), ("Limits", limits)]


def make(doc, font="", names=None):
    """Testteile als Körper in doc (je ein Eintrag in der Timeline), names: übersetzte Namen; Rückgabe: die Körper"""
    import Design
    root = Design.root(doc)
    bodies = []
    for i, (name, solid) in enumerate(shapes(font)):
        name = names[i] if names else name
        feature = doc.addObject("Design::Import", "Import")
        feature.Label = name + " (Test)"  # der Körper trägt den Namen; gleiche Namen machte FreeCAD zu "Pin001"
        feature.Imported = solid
        root.addObject(feature)
        Design.addToTimeline(feature)
        body = Design.newBody(feature)
        body.Label = name
        bodies.append(body)
    doc.recompute()
    return bodies
