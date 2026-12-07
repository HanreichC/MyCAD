# SPDX-License-Identifier: LGPL-2.1-or-later
"""B11 Stempel: eine Timeline-Gruppe (Schraubdom mit Rundungen, Deckelrand, Lüftungsgitter) als Datei speichern und
auf einer ebenen Fläche neu einsetzen, auch in einem anderen Design. Danach sind es gewöhnliche Schritte in einer
Gruppe: Doppelklick ändert ihre Maße.

Erste Fassung (PLAN B11): die Gruppe beginnt mit einer Skizze auf einer Fläche; danach nur Extrudieren und Drehen aus
dieser Skizze sowie Abrunden und Fasen, alle am Körper dieser Fläche oder an Körpern, die die Gruppe selbst anlegt.
Kanten der Rundungen findet der Schritt am neuen Ort über ihre Lage wieder (ElementHints, mitverschoben).

Die Datei ist ein kleines Design ohne Bezüge nach außen: Skizze lose, Schritte ohne Körper und Profil, Formeln durch
ihre Werte ersetzt; was wohin gehört, steht in Meta["MyCADStamp"]."""
import json
import os
import re
import tempfile

import FreeCAD as App

STEPS = ("Design::Extrude", "Design::Revolve", "Design::Fillet", "Design::Chamfer")
DRESSUP = ("Design::Fillet", "Design::Chamfer")


def _t(de, en, deutsch):
    return deutsch if de else en


def members(doc, name):
    import Design
    return [o for o in Design.timeline(doc) if Design.timelineGroup(o) == name]


def _profiles(sketch):
    return [o for o in sketch.InList if o.TypeId == "Design::Profiles"][0]


def check(doc, name, de=False):
    """(Skizze, Körper der Fläche, [Rollen je Schritt]) oder ValueError mit dem Grund. Rolle je Körper eines Schritts:
    "anchor" (Körper der Fläche) oder die Nummer des Schritts, der ihn angelegt hat"""
    ms = members(doc, name)
    if not ms:
        raise ValueError(_t(de, "This group is empty", "Diese Gruppe ist leer"))
    sk = ms[0]
    support = list(sk.AttachmentSupport) if sk.TypeId == "Sketcher::SketchObject" else []
    if len(support) != 1 or sk.MapMode != "FlatFace" or not support[0][1] or not support[0][1][0].startswith("Face"):
        raise ValueError(_t(de, "A stamp starts with a sketch on a flat face of a body",
                            "Ein Stempel beginnt mit einer Skizze auf einer ebenen Fläche eines Körpers"))
    state = support[0][0]
    bodies = [state] if state.TypeId == "Design::Body" else list(getattr(state, "Bodies", []))
    if len(bodies) != 1:
        raise ValueError(_t(de, "The sketch of a stamp must lie on a face of one body",
                            "Die Skizze eines Stempels muss auf der Fläche eines einzelnen Körpers liegen"))
    anchor = bodies[0]
    prof = _profiles(sk)
    made, roles = {anchor: "anchor"}, []
    for k, f in enumerate(ms[1:]):
        if f.TypeId not in STEPS:
            raise ValueError(_t(de, "%s cannot go into a stamp yet: only Extrude, Revolve, Fillet and Chamfer",
                                "%s geht noch nicht in einen Stempel: nur Extrudieren, Drehen, Abrunden und Fasen")
                             % f.Label)
        if f.TypeId not in DRESSUP:
            if not f.Profile or f.Profile[0] != prof:
                raise ValueError(_t(de, "%s must use the sketch of the stamp", "%s muss die Skizze des Stempels nutzen")
                                 % f.Label)
            if f.TypeId == "Design::Extrude" and f.Extent == "To Object":
                raise ValueError(_t(de, "%s extrudes up to another object", "%s extrudiert bis zu einem anderen Objekt")
                                 % f.Label)
            if f.TypeId == "Design::Revolve" and f.Axis not in ("Sketch X", "Sketch Y"):
                raise ValueError(_t(de, "%s turns about an origin axis; use an axis of the sketch",
                                    "%s dreht um eine Ursprungsachse; nimm eine Achse der Skizze") % f.Label)
        if f.TypeId not in DRESSUP and f.Operation == "New Body":
            for b in f.Bodies:
                made[b] = k
            roles.append([])
            continue
        if any(b not in made for b in f.Bodies):
            raise ValueError(_t(de, "%s changes a body the stamp does not stand on",
                                "%s ändert einen Körper, auf dem der Stempel nicht steht") % f.Label)
        roles.append([made[b] for b in f.Bodies])
    return sk, anchor, roles


def _center(sk):
    """Mitte der Skizzengeometrie in Skizzenkoordinaten: dort sitzt der Stempel beim Einsetzen auf dem Klickpunkt"""
    bb = App.BoundBox()
    for i, g in enumerate(sk.Geometry):
        if not sk.getConstruction(i):
            bb.add(g.toShape().BoundBox)
    return App.Vector(bb.Center.x, bb.Center.y, 0) if bb.isValid() else App.Vector()


def file_name(name):
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip(" .") or "Stamp"


def save(doc, name, folder, de=False):
    """Gruppe name als Stempel in folder speichern (gleichnamiger wird ersetzt); Rückgabe: Pfad"""
    sk, _, roles = check(doc, name, de)
    ms = members(doc, name)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, file_name(name) + ".FCStd")
    copy = os.path.join(tempfile.mkdtemp(), "source.FCStd")
    doc.saveCopy(copy)
    active = App.ActiveDocument  # Öffnen macht die Kopie aktiv, Schließen ließe keins zurück (wie DesignExport)
    src = App.openDocument(copy, True)
    out = App.newDocument("Stamp", hidden=True)
    try:
        objs = [src.getObject(o.Name) for o in ms]
        steps = []
        for o, r in zip(objs[1:], roles):
            steps.append({"roles": r, "profile": list(o.Profile[1]) if o.TypeId not in DRESSUP else None,
                          "newBody": o.TypeId not in DRESSUP and o.Operation == "New Body"})
        for o in objs:  # nichts nach außen: Formeln als Werte, keine Körper, keine Anhängung, kein Profil
            for path_, _ in list(o.ExpressionEngine):
                o.setExpression(path_, None)
            if o.TypeId == "Sketcher::SketchObject":
                o.AttachmentSupport = None
                o.MapMode = "Deactivated"
                for i in reversed(range(len(o.ExternalGeometry))):  # projizierte Kanten der alten Fläche
                    o.delExternal(i)
            else:
                o.Bodies = []
                o.BaseFeatures = []
                if o.TypeId not in DRESSUP:
                    o.Profile = None
        copies = out.copyObject(objs, False)
        place = sk.Placement
        out.Meta = {"MyCADStamp": json.dumps({
            "name": name, "sketch": copies[0].Name, "steps": [c.Name for c in copies[1:]], "how": steps,
            "center": list(_center(sk)), "placement": list(place.Base) + list(place.Rotation.Q)})}
        out.saveAs(path)
    finally:
        App.closeDocument(src.Name)
        App.closeDocument(out.Name)
        os.remove(copy)
        if active is not None:
            App.setActiveDocument(active.Name)
    return path


def stamps(folder):
    """[(Name, Pfad)] der Stempel in folder, nach Name"""
    if not os.path.isdir(folder):
        return []
    return sorted((os.path.splitext(f)[0], os.path.join(folder, f)) for f in os.listdir(folder) if f.endswith(".FCStd"))


def _group_name(doc, name):
    import Design
    taken = {Design.timelineGroup(o) for o in Design.timeline(doc)}
    k, out = 1, name
    while out in taken:
        k += 1
        out = "%s %d" % (name, k)
    return out


def insert(doc, path, target, face, at, de=False):
    """Stempel aus path auf die ebene Fläche face von target (Körper) setzen, Mitte auf den Punkt at (global).
    Rückgabe: die neuen Schritte (Skizze zuerst), als Gruppe in der Timeline"""
    import Design
    if target.TypeId != "Design::Body":
        raise ValueError(_t(de, "Click a flat face of a body", "Klicke eine ebene Fläche eines Körpers an"))
    active = App.ActiveDocument
    stamp = App.openDocument(path, True)
    try:
        meta = json.loads(stamp.Meta.get("MyCADStamp", "null") or "null")
        if not meta:
            raise ValueError(_t(de, "This file is not a stamp", "Diese Datei ist kein Stempel"))
        src = stamp.getObject(meta["sketch"])
        group = _group_name(doc, meta["name"])
        component = Design.componentOf(target)
        sk = Design.newSketch(component)
        sk.Label = meta["name"]
        for i, g in enumerate(src.Geometry):
            sk.addGeometry(g, src.getConstruction(i))
        # ohne Bezüge auf projizierte Kanten der alten Fläche (GeoId ≤ −3; −2000 = unbenutzt)
        constraints = [c for c in src.Constraints if all(g >= -2 or g == -2000 for g in (c.First, c.Second, c.Third))]
        if constraints:
            sk.addConstraint(constraints)
        sk.AttachmentSupport = [Design.stableRef(target, face)]
        sk.MapMode = "FlatFace"
        doc.recompute()
        frame = sk.Placement  # Lage der Fläche ohne Versatz (in der Komponente)
        local = component.getGlobalPlacement().inverse().multVec(App.Vector(at))
        inplane = frame.inverse().multVec(local)
        center = App.Vector(*meta["center"])
        sk.AttachmentOffset = App.Placement(App.Vector(inplane.x - center.x, inplane.y - center.y, 0), App.Rotation())
        doc.recompute()
        p = meta["placement"]
        move = sk.Placement.multiply(App.Placement(App.Vector(*p[:3]), App.Rotation(*p[3:])).inverse())
        prof = _profiles(sk)
        made, steps = {}, []
        for k, (name, how) in enumerate(zip(meta["steps"], meta["how"])):
            # einzeln kopieren und gleich verbinden: ein Recompute dazwischen (Körper anhängen) fände sonst eine
            # Rundung ohne Körper ("Select edges of one body")
            f = doc.copyObject([stamp.getObject(name)], False)[0]
            steps.append(f)
            _wire(f, how, k, made, target, component, prof, move)
    finally:
        App.closeDocument(stamp.Name)
        if active is not None:
            App.setActiveDocument(active.Name)
    doc.recompute()
    Design.setTimelineGroup([sk] + steps, group)
    return [sk] + steps


def _wire(f, how, k, made, target, component, prof, move):
    """kopierten Schritt k in Timeline, Profil und Körper einhängen; Rundungen suchen ihre Kanten am neuen Ort"""
    import Design
    component.addObject(f)
    Design.addToTimeline(f)
    if how["profile"] is not None:
        f.Profile = (prof, how["profile"])
    if how["newBody"]:
        made[k] = Design.newBody(f, component)
        return
    if f.TypeId in DRESSUP:  # Kanten über ihre (verschobene) Lage wiederfinden: der alte Name gilt hier nicht
        hints = []
        for h in f.ElementHints:
            v = [float(x) for x in h.split()] if h else []
            if len(v) >= 3:
                q = move.multVec(App.Vector(*v[:3]))
                h = " ".join("%.17g" % c for c in [q.x, q.y, q.z] + v[3:])
            hints.append(h)
        f.ElementHints = hints
        f.ElementMaps = ["stamp:" + e for e in f.Edges]  # nicht auflösbar: sucht nach Lage
    Design.attachToBodies(f, [target if r == "anchor" else made[r] for r in how["roles"]])
