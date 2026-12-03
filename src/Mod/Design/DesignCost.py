# SPDX-License-Identifier: LGPL-2.1-or-later
"""A1 Druckzeit und Gramm, während man konstruiert.

Eine eigene, schnelle Schätzung aus der Form statt eines Slicer-Laufs: Wände (Umfang × Linienbreite) und Deckel/Boden
(waagrechte Flächen × Dicke) sind voll, das Innere mit der Füllung; daraus Kunststoff in mm³, Gramm über die Dichte des
Filaments, Zeit über den Durchsatz plus etwas je Schicht. Warum kein Slicer im Hintergrund: seine Kommandozeile nimmt
die eingebauten Vorgaben statt der Profile, die man in seiner Oberfläche gewählt hat (geprüft mit PrusaSlicer 2.9:
0,3-mm-Schichten, Dichte 0 → „0 g“), und aus dem Flatpak heraus darf MyCAD keine Programme außerhalb starten und lesen.
Stattdessen gleicht man die Schätzung einmal mit dem ab, was der eigene Slicer für ein Design sagt (calibrate): danach
stimmen Zeit und Gramm für ähnliche Teile auf wenige Prozent.

Alles in den Einstellungen MyCAD/…: EstimateMaterial, EstimateInfill (%), EstimateTimeK, EstimateGramK.
"""
import FreeCAD as App

MATERIALS = {"PLA": 1.24, "PETG": 1.27, "ABS": 1.04, "ASA": 1.07, "TPU": 1.21, "Nylon": 1.14, "PP": 0.90}  # g/cm³
WALLS = 2 * 0.45      # zwei Umfänge à 0,45 mm
SHELL = 0.8           # Deckel und Boden: vier Schichten à 0,2 mm
LAYER = 0.2
FLOW = 10.0           # mm³/s, gängiger Drucker mit 0,4-mm-Düse
PER_LAYER = 1.5       # s je Schicht für Wege, Wechsel, Kühlpausen


def params():
    return App.ParamGet("User parameter:BaseApp/Preferences/MyCAD")


def settings():
    p = params()
    material = p.GetString("EstimateMaterial", "PLA")
    return {"material": material if material in MATERIALS else "PLA",
            "infill": min(100.0, max(0.0, p.GetFloat("EstimateInfill", 15.0))),
            "time_k": p.GetFloat("EstimateTimeK", 1.0), "gram_k": p.GetFloat("EstimateGramK", 1.0)}


def _raw(shape, up):
    """(Sekunden, Gramm) ohne Abgleich für eine Form; up = Druckrichtung"""
    if shape.isNull() or not shape.Solids:
        return 0.0, 0.0
    s = settings()
    volume = shape.Volume
    flat = side = 0.0
    for f in shape.Faces:
        try:
            u0, u1, v0, v1 = f.ParameterRange
            n = f.normalAt(0.5 * (u0 + u1), 0.5 * (v0 + v1))
            share = abs(n.dot(up))
        except Exception:  # Fläche ohne Normale (entartet): als Seite zählen
            share = 0.0
        flat += f.Area * share
        side += f.Area * (1 - share)
    shell = min(volume, side * WALLS + flat * SHELL)
    plastic = shell + s["infill"] / 100.0 * max(0.0, volume - shell)
    heights = [v.Point.dot(up) for v in shape.Vertexes] or [0.0]
    layers = max(1.0, (max(heights) - min(heights)) / LAYER)
    grams = plastic / 1000.0 * MATERIALS[s["material"]]
    seconds = plastic / FLOW + layers * PER_LAYER
    return seconds, grams


def printed_bodies(doc):
    """Was gedruckt wird: die sichtbaren Körper ohne Normteile und Schrauben (wie das Werkstattblatt)"""
    import DesignSheet
    return DesignSheet.drawing_bodies(doc)


def _up(doc):
    import Design
    try:
        up = Design.printUp(doc)
    except Exception:
        up = App.Vector(0, 0, 1)
    return up if up.Length > 1e-9 else App.Vector(0, 0, 1)


def raw(doc):
    """(Sekunden, Gramm) aller gedruckten Körper ohne Abgleich"""
    import DesignSheet
    up = _up(doc)
    t = g = 0.0
    for b in printed_bodies(doc):
        dt, dg = _raw(DesignSheet.world_shape(b), up)
        t, g = t + dt, g + dg
    return t, g


def estimate(doc):
    """(Sekunden, Gramm) mit Abgleich"""
    t, g = raw(doc)
    s = settings()
    return t * s["time_k"], g * s["gram_k"]


def step_delta(feature):
    """Was ein Schritt an Zeit und Gramm ändert: Zustand danach minus davor, für die Körper, die er ändert. None, wenn
    der Schritt keinen Körper ändert (Skizze, Ebene, Notiz)"""
    base_list = list(getattr(feature, "BaseFeatures", []) or [])
    if not hasattr(feature, "Bodies") or not feature.Bodies or feature.Shape.isNull():
        return None
    up = _up(feature.Document)
    s = settings()
    after = _raw(feature.Shape, up)
    seen, before = set(), [0.0, 0.0]
    for base in base_list:
        if base is not None and base.Name not in seen and not base.Shape.isNull():
            seen.add(base.Name)
            bt, bg = _raw(base.Shape, up)
            before[0] += bt
            before[1] += bg
    return (after[0] - before[0]) * s["time_k"], (after[1] - before[1]) * s["gram_k"]


def calibrate(doc, seconds, grams):
    """Abgleich mit dem eigenen Slicer: was er für dieses Design sagt (Sekunden, Gramm; 0 = nicht abgleichen). Die
    Faktoren bleiben in 0,2 … 5 (sonst ist es ein anderes Design oder ein Tippfehler). Rückgabe: (Zeit-, Gramm-Faktor)"""
    t, g = raw(doc)
    p = params()
    if seconds > 0 and t > 0:
        p.SetFloat("EstimateTimeK", min(5.0, max(0.2, seconds / t)))
    if grams > 0 and g > 0:
        p.SetFloat("EstimateGramK", min(5.0, max(0.2, grams / g)))
    s = settings()
    return s["time_k"], s["gram_k"]


def reset():
    p = params()
    p.SetFloat("EstimateTimeK", 1.0)
    p.SetFloat("EstimateGramK", 1.0)


def parse_time(text):
    """"2:14", "2 h 14 min", "134 min", "1h 2m 3s", "45m" → Sekunden; None, wenn nichts zu lesen ist"""
    import re
    t = str(text).strip().lower().replace(",", ".")
    if not t:
        return None
    m = re.fullmatch(r"(\d+):(\d{1,2})(?::(\d{1,2}))?", t)
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3) or 0)
    total, found = 0.0, False
    for value, unit in re.findall(r"(\d+(?:\.\d+)?)\s*(d|h|std|min|m|s|sek|sec)\b", t):
        found = True
        total += float(value) * {"d": 86400, "h": 3600, "std": 3600, "min": 60, "m": 60, "s": 1, "sek": 1, "sec": 1}[unit]
    if found:
        return total
    try:
        return float(t) * 60  # nur eine Zahl: Minuten
    except ValueError:
        return None


def format_time(seconds, de=False):
    m = int(round(seconds / 60.0))
    if m < 60:
        return "%d min" % max(1, m) if seconds > 0 else "0 min"
    return "%d h %d min" % (m // 60, m % 60)


def format_grams(grams, de=False):
    text = ("%.0f g" % grams) if grams >= 10 else ("%.1f g" % grams)
    return text.replace(".", ",") if de else text


def summary(doc, de=None):
    """Text für die Anzeige: "≈ 2 h 14 min · 38 g (PLA)" oder "" ohne druckbaren Körper"""
    import DesignSheet
    de = DesignSheet.german() if de is None else de
    if not printed_bodies(doc):
        return ""
    t, g = estimate(doc)
    return "≈ %s · %s" % (format_time(t, de), format_grams(g, de))


def delta_text(feature, de=None):
    """Text für die Zeitleiste: "≈ +4 min, +2 g" (leer, wenn der Schritt nichts am Druck ändert)"""
    import DesignSheet
    de = DesignSheet.german() if de is None else de
    d = step_delta(feature)
    if not d or (abs(d[0]) < 30 and abs(d[1]) < 0.05):
        return ""
    sign = lambda v: "+" if v >= 0 else "−"
    minutes = abs(d[0]) / 60.0
    time = ("%s%d min" % (sign(d[0]), round(minutes))) if minutes >= 1 else ("%s%d s" % (sign(d[0]), round(abs(d[0]))))
    grams = "%s%s" % (sign(d[1]), format_grams(abs(d[1]), de))
    return "≈ %s, %s" % (time, grams)
