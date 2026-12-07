# SPDX-License-Identifier: LGPL-2.1-or-later
"""D16 Veröffentlichen-Paket für Printables und MakerWorld: ein Ordner, daneben derselbe als ZIP, mit
- je gedrucktem Teil einem 3MF in Druckrichtung,
- Titelbildern im Studiolicht (hell und dunkel),
- Explosionsansicht und Montageschritten aus Komponenten und Gelenken (ab zwei Komponenten),
- je Spalte einer Konfiguration einem Unterordner mit deren 3MF,
- einer Beschreibung README.md: Teile mit Druckzeit und Gramm, Normteile, Montage, Konfigurationen.
Bilder gibt es nur mit Oberfläche; sie entstehen offscreen in einer eigenen Szene, Ansicht und Design bleiben, wie
sie sind."""
import math
import os
import re
import shutil

import FreeCAD as App

LIGHT, DARK = "#F4F5F7", "#2A2A2E"  # MyStyle backgroundTop hell / dunkel, der Grund der 3D-Ansicht
EARLIER = "#8E8E93"  # MyStyle gray: in den Montageschritten die schon montierten Teile
NEW = "#0088FF"  # MyStyle accent: das Teil, das in diesem Schritt dazukommt (die Beschreibung nennt es auch)
SIZE = (1600, 1200)  # 4:3 wie die Galerien von Printables und MakerWorld


def file_name(label, taken):
    """Dateiname aus einem Namen (ohne / \\ : * ? " < > |); doppelte bekommen „ 2“, „ 3“ …"""
    base = re.sub(r'[\\/:*?"<>|]+', "-", label).strip(" .") or "Part"
    name, n = base, 1
    while name.lower() in taken:
        n += 1
        name = "%s %d" % (base, n)
    taken.add(name.lower())
    return name


def parts(doc):
    """[(Körper, Sekunden, Gramm)] der gedruckten Teile (ohne Normteile), Druckzeit und Gramm wie die Anzeige (A1)"""
    import DesignCost
    import DesignSheet
    up, s = DesignCost._up(doc), DesignCost.settings()
    out = []
    for b in DesignCost.printed_bodies(doc):
        t, g = DesignCost._raw(DesignSheet.world_shape(b), up)
        out.append((b, t * s["time_k"], g * s["gram_k"]))
    return out


def write_parts(doc, folder):
    """je Teil ein 3MF in folder, in Druckrichtung gedreht (der Slicer legt es aufs Bett). [(Name, Datei, s, g)].
    ponytail: eine Druckrichtung für das ganze Design; je Teil die beste wäre der nächste Schritt"""
    import DesignCost
    import DesignExport
    os.makedirs(folder, exist_ok=True)
    rotation = DesignExport.print_rotation(DesignCost._up(doc))
    taken, out = set(), []
    for b, t, g in parts(doc):
        name = file_name(b.Label, taken) + ".3mf"
        DesignExport.write_3mf(os.path.join(folder, name), [b], rotation=rotation)
        out.append((b.Label, name, t, g))
    return out


def groups(doc):
    """sichtbare Körper (auch Normteile) je Komponente, in Dokument-Reihenfolge: {Komponente: [Körper]}"""
    import Design
    out = {}
    for b in doc.Objects:
        if b.TypeId == "Design::Body" and b.Visibility and not b.Shape.isNull() and b.Shape.Solids:
            out.setdefault(Design.componentOf(b), []).append(b)
    return out


def assembly_steps(doc):
    """Montage als [(Komponente, Gelenk oder None)]: zuerst das Design selbst (sonst die erste Komponente), dann je
    Gelenk die Komponente, die es an schon Montiertes setzt; Komponenten ohne solches Gelenk zuletzt"""
    import Design
    gs = list(groups(doc))
    if not gs:
        return []
    root = Design.root(doc)
    first = root if root in gs else gs[0]
    steps, placed = [(first, None)], {first}
    joints = [j for j in doc.Objects if j.TypeId == "Design::Joint" and j.Moving in gs and j.Origin2]
    grew = True
    while grew:
        grew = False
        for j in joints:
            if j.Moving not in placed and Design.componentOf(j.Origin2[0]) in placed:
                steps.append((j.Moving, j))
                placed.add(j.Moving)
                grew = True
    return steps + [(g, None) for g in gs if g not in placed]


def _box(bodies):
    import DesignSheet
    bb = App.BoundBox()
    for b in bodies:
        bb.add(DesignSheet.world_shape(b).BoundBox)
    return bb


def explode(doc, steps, factor=0.6):
    """{Komponente: Verschiebung} für die Explosionsansicht: jede weg von der Mitte der ersten, um factor × Diagonale
    des Ganzen; die erste bleibt. ponytail: strahlenförmig, nicht entlang der Gelenkachsen"""
    gs = groups(doc)
    whole = _box([b for bs in gs.values() for b in bs])
    base = _box(gs[steps[0][0]]).Center
    out = {}
    for i, (c, _) in enumerate(steps):
        d = _box(gs[c]).Center - base
        if i == 0:
            out[c] = App.Vector()
            continue
        if d.Length < 1e-6 * whole.DiagonalLength:
            d = App.Vector(0, 0, 1)
        out[c] = App.Vector(d).normalize() * (factor * whole.DiagonalLength)
    return out


# --- Bilder (nur mit Oberfläche) -----------------------------------------------------------------------------

def _rgb(hex_):
    return tuple(int(hex_[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def _body_node(shape, rgb, tolerance):
    from pivy import coin
    sep = coin.SoSeparator()
    hints = coin.SoShapeHints()
    hints.vertexOrdering = coin.SoShapeHints.COUNTERCLOCKWISE  # beidseitig beleuchtet
    hints.creaseAngle = 0.5  # Rundungen weich, Kanten scharf
    material = coin.SoMaterial()
    material.diffuseColor = rgb
    material.ambientColor = tuple(0.25 * c for c in rgb)
    material.specularColor = (0.25, 0.25, 0.25)
    material.shininess = 0.35
    points, facets = shape.tessellate(tolerance)
    coords = coin.SoCoordinate3()
    coords.point.setValues(0, len(points), [(p.x, p.y, p.z) for p in points])
    faces = coin.SoIndexedFaceSet()
    index = []
    for a, b, c in facets:
        index += [a, b, c, -1]
    faces.coordIndex.setValues(0, len(index), index)
    for n in (hints, material, coords, faces):
        sep.addChild(n)
    # Kanten dunkler in der Farbe des Teils, wie in der Ansicht
    lines = [e.discretize(Deflection=tolerance) for e in shape.Edges]
    lines = [ps for ps in lines if len(ps) > 1]
    if lines:
        edge = coin.SoSeparator()
        color = coin.SoBaseColor()
        color.rgb = tuple(0.45 * c for c in rgb)
        style = coin.SoDrawStyle()
        style.lineWidth = 1.5
        c3 = coin.SoCoordinate3()
        flat = [(p.x, p.y, p.z) for ps in lines for p in ps]
        c3.point.setValues(0, len(flat), flat)
        ls = coin.SoLineSet()
        ls.numVertices.setValues(0, len(lines), [len(ps) for ps in lines])
        light = coin.SoLightModel()
        light.model = coin.SoLightModel.BASE_COLOR
        for n in (light, color, style, c3, ls):
            edge.addChild(n)
        sep.addChild(edge)
    return sep


def render(items, path, background, size=SIZE):
    """items [(Form in Weltlage, (r, g, b))] schräg von vorn rechts oben (wie Isometrisch) im Studiolicht: Hauptlicht
    links oben, Aufheller rechts, Kante von hinten; als PNG nach path"""
    import FreeCADGui
    from pivy import coin
    bb = App.BoundBox()
    for s, _ in items:
        bb.add(s.BoundBox)
    tolerance = max(0.01, bb.DiagonalLength / 2000)
    root = coin.SoSeparator()
    camera = coin.SoPerspectiveCamera()
    root.addChild(camera)
    env = coin.SoEnvironment()
    env.ambientIntensity = 0.6
    root.addChild(env)
    # zusammen knapp unter 100 % auf einer Fläche von oben: sonst laufen kräftige Farben ins Weiße aus
    for direction, intensity in (((-0.3, 1.7, -1.8), 0.75), ((-1.9, 0.1, -0.7), 0.35), ((1.0, -1.0, -1.2), 0.25)):
        light = coin.SoDirectionalLight()
        light.direction = direction
        light.intensity = intensity
        root.addChild(light)
    geometry = coin.SoSeparator()
    for s, rgb in items:
        geometry.addChild(_body_node(s, rgb, tolerance))
    root.addChild(geometry)
    # die Kugel um alles passt mit etwas Rand in die Höhe des Bilds (quer ist mehr Platz)
    c, r = bb.Center, max(bb.DiagonalLength / 2, 1e-3)
    camera.heightAngle = 0.6
    d = r / math.sin(0.3) * 1.08
    look = App.Vector(-1, 1, -1).normalize()
    eye = c - look * d
    camera.position = (eye.x, eye.y, eye.z)
    camera.pointAt(coin.SbVec3f(c.x, c.y, c.z), coin.SbVec3f(0, 0, 1))
    camera.nearDistance = max(d - 1.2 * r, 1e-3)
    camera.farDistance = d + 1.2 * r
    renderer = FreeCADGui.SoQtOffscreenRenderer(*size)
    renderer.setBackgroundColor(*_rgb(background))
    renderer.setNumPasses(4)  # glatte Kanten
    if not renderer.render(root):
        raise RuntimeError("Could not render " + os.path.basename(path))
    renderer.writeToImage(path)
    return path


def _color(body):
    import DesignExport
    return DesignExport.body_color(body) or (0.62, 0.66, 0.72)


def pictures(doc, folder, steps):
    """Titelbilder hell und dunkel, ab zwei Komponenten Explosionsansicht und je Montageschritt ein Bild (neu dazu
    blau, schon Montiertes grau). Rückgabe: Dateinamen"""
    import DesignSheet
    gs = groups(doc)
    everything = [(DesignSheet.world_shape(b), _color(b)) for c, _ in steps for b in gs[c]]
    out = [render(everything, os.path.join(folder, "cover.png"), LIGHT),
           render(everything, os.path.join(folder, "cover_dark.png"), DARK)]
    if len(steps) > 1:
        offsets = explode(doc, steps)
        moved = []
        for c, _ in steps:
            for b in gs[c]:
                s = DesignSheet.world_shape(b)
                s.translate(offsets[c])
                moved.append((s, _color(b)))
        out.append(render(moved, os.path.join(folder, "exploded.png"), LIGHT))
        for k in range(1, len(steps)):
            shown = [(DesignSheet.world_shape(b), _rgb(NEW if i == k else EARLIER))
                     for i, (c, _) in enumerate(steps[:k + 1]) for b in gs[c]]
            out.append(render(shown, os.path.join(folder, "step_%02d.png" % k), LIGHT))
    return [os.path.basename(p) for p in out]


# --- Beschreibung und Paket ----------------------------------------------------------------------------------

def description(doc, written, steps, configs, images, de=False):
    """README.md: was im Paket ist, zum Kopieren in die Beschreibung auf Printables oder MakerWorld"""
    import Design
    import DesignCost
    t, g = sum(w[2] for w in written), sum(w[3] for w in written)
    material = DesignCost.settings()["material"]
    lines = ["# " + doc.Label, ""]
    lines += ["## Teile" if de else "## Parts", "",
              "| Teil | Datei | Druckzeit | Filament |" if de else "| Part | File | Print time | Filament |",
              "|---|---|---|---|"]
    lines += ["| %s | %s | %s | %s |" % (label, name, DesignCost.format_time(s, de), DesignCost.format_grams(gr, de))
              for label, name, s, gr in written]
    lines += ["", ("Zusammen etwa %s und %s %s. Die Teile liegen in den Dateien schon in Druckrichtung."
                   if de else "About %s and %s of %s in total. The parts already lie in their print direction.")
              % (DesignCost.format_time(t, de), DesignCost.format_grams(g, de), material), ""]
    bought = Design.partsList(doc)
    if bought:
        lines += ["## Normteile" if de else "## Hardware", ""]
        lines += ["- %d × %s" % (n, name) for name, n in sorted(bought.items())]
        lines.append("")
    if len(steps) > 1:
        lines += ["## Montage" if de else "## Assembly", ""]
        for k, (c, j) in enumerate(steps[1:], 1):
            how = " (%s)" % j.Type if j is not None else ""
            lines.append("%d. %s%s%s" % (k, c.Label, how, " – step_%02d.png" % k if "step_%02d.png" % k in images else ""))
        lines.append("")
    if configs:
        lines += ["## Konfigurationen" if de else "## Configurations", ""]
        for name, folders in configs:
            lines.append("- %s: %s" % (name, ", ".join(folders)))
        lines.append("")
    lines.append("Erstellt mit MyCAD." if de else "Made with MyCAD.")
    return "\n".join(lines) + "\n"


def target(doc, de=False):
    """Ordner fürs Paket: neben der Design-Datei (ungespeichert: im Home-Ordner), nie ein schon vorhandener"""
    where = os.path.dirname(doc.FileName) if doc.FileName else os.path.expanduser("~")
    taken = {n.lower() for n in os.listdir(where)} if os.path.isdir(where) else set()
    base = file_name(doc.Label + (" – zum Veröffentlichen" if de else " – to publish"), set())
    name, n = base, 1
    while name.lower() in taken or (name + ".zip").lower() in taken:
        n += 1
        name = "%s %d" % (base, n)
    return os.path.join(where, name)


def publish(doc, folder, de=None, images=None):
    """das Paket in folder (wird angelegt) und folder.zip. images: Bilder rendern (Vorgabe: mit Oberfläche).
    Rückgabe {"folder", "zip", "parts", "images", "configurations"}; ValueError, wenn nichts zu drucken ist"""
    import DesignNotes
    import DesignSheet
    de = DesignSheet.german() if de is None else de
    images = App.GuiUp if images is None else images
    if not parts(doc):
        raise ValueError("There is nothing to print in this design")
    written = write_parts(doc, folder)
    steps = assembly_steps(doc)
    configs = []
    for _, name, options, _ in DesignNotes.configurations(doc):
        taken, folders = set(), []

        def shot(i, name=name, options=options, taken=taken, folders=folders):
            folders.append(file_name("%s %s" % (name, options[i]), taken))
            write_parts(doc, os.path.join(folder, folders[-1]))

        DesignNotes.gallery(doc, name, shot=shot)  # stellt danach alles wörtlich wieder her
        configs.append((name, folders))
    shots = pictures(doc, folder, steps) if images else []
    with open(os.path.join(folder, "README.md"), "w", encoding="utf-8") as f:
        f.write(description(doc, written, steps, configs, shots, de))
    archive = shutil.make_archive(folder, "zip", folder)
    return {"folder": folder, "zip": archive, "parts": len(written), "images": len(shots), "configurations": len(configs)}
