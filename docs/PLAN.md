# MyCAD – Masterplan

> Stand: 2026-11-10 (Phase 10 neu) · Basis: FreeCAD 27.1-dev, Commit `e9b474306f`
> Zielplattform: **Linux** (entwickelt auf CachyOS mit KDE Plasma, Wayland; seit Phase 12 auch über Flathub für jedes Linux)

---

## 1. Vision

MyCAD ist ein schlankes, parametrisches CAD-Programm für **Skizzen und Volumenkörper**.
Es arbeitet wie **Fusion 360** und sieht aus wie eine **native Apple-App mit Liquid Glass**.
Alles andere (FEM, CAM, BIM, TechDraw, Animation, Rendering, Elektronik …) lassen wir weg.
Seit Phase 12 (4.6): **„Das Fusion für Linux. Lokal, ohne Abo, gemacht für den 3D-Druck.“** Zeichnungen kommen als
Werkstattblatt ohne eigene Werkbank, Meshes (STL/3MF/OBJ) als Eingang.
Seit Phase 15 (4.9): **„Die Schleife schließen“**: Kosten, Zweck und echte Welt gehören ins CAD. Eine Belastungs-Ampel als
Prüfung (ohne Simulations-Arbeitsbereich), Prüfungen auch für Harz, Laser und CNC (ohne CAM).

### Feste Entscheidungen

| Thema | Entscheidung |
|---|---|
| Plattform | Nur Linux (entwickelt auf CachyOS; ab 12.6 Flatpak für jedes Linux). Systempakete statt LibPack. Kein Windows-/macOS-Code. |
| Projektmodell | Wie Fusion: **eine Design-Datei**, beliebig viele **Komponenten**. Jede Komponente hat Bodies, Sketches, Construction-Geometrie und einen eigenen Ursprung. Darüber liegt eine **globale Timeline**. |
| Anordnung | Move/Copy und Align ab sofort. **Joints erst in einer späteren Phase** (Phase 9). |
| Formate | Export: **STL, 3MF, STEP**, Skizzen als **DXF**. Import: **STEP, STL, 3MF, OBJ** (Meshes werden Körper: Ebenen als eine Fläche, Bohrungen als echte Zylinder), **DXF, SVG** (in eine Skizze). Nativ: `.mycad` (ZIP, auf Basis von FCStd). |
| Theme | **Hell + Dunkel**, folgt dem KDE-Farbschema. |
| Sprache | **Englisch**, gleiche Begriffe wie Fusion. |
| UI-Technik | **Neue Oberfläche in Qt Quick / QML**. Der 3D-Viewport ist ein Item im Scene Graph, damit die Glass-Panels den Viewport-Inhalt echt weichzeichnen und brechen können. |
| Lizenz | FreeCAD steht unter LGPL-2.1+. MyCAD bleibt LGPL-2.1+, alle Lizenz-Header bleiben erhalten. |

---

## 2. Rechercheergebnisse

### 2.1 Fusion 360: Datenmodell

- **Design** (Datei) → **Root Component** → verschachtelte **Components** (Occurrences mit eigener Transformation).
- Eine **Component** enthält: Origin (3 Ebenen, 3 Achsen, Punkt), Sketches, Bodies, Construction (Ebenen, Achsen, Punkte) und Unterkomponenten.
- **Bodies** haben keine eigene Historie. Features erzeugen sie oder verändern sie.
- **Timeline**: eine lineare, globale Feature-Historie am unteren Bildschirmrand. Sie bietet:
  - Rollback-Marker (Zurückspulen und an dieser Stelle einfügen)
  - Drag & Drop zum Umsortieren (sofern Abhängigkeiten es erlauben)
  - Unterdrücken, Bearbeiten, Gruppieren
  - Fehler- und Warnmarkierung pro Feature
  - Ist eine Komponente aktiv, zeigt die Timeline nur deren Features.
- **Operation pro Feature**: `New Body | Join | Cut | Intersect | New Component`, dazu die Auswahl der betroffenen Bodies („Objects to cut“).
- **Browser** links: Document Settings, Named Views, Origin, Sketches, Bodies, Construction, Components. Jeder Eintrag hat ein Sichtbarkeits-Auge.
- **Parameters** (Change Parameters): Benutzerparameter mit Ausdrücken. Jede Bemaßung ist automatisch ein Modellparameter.

### 2.2 Fusion 360: Sketch-Funktionsumfang (Ziel: vollständig)

**Create**
- Line (mit Tangentenbogen per Drag), Centerline / Construction-Toggle
- Rectangle: 2-Point, 3-Point, Center
- Circle: Center Diameter, 2-Point, 3-Point, 2-Tangent, 3-Tangent
- Arc: 3-Point, Center Point, Tangent
- Polygon: Circumscribed, Inscribed, Edge
- Ellipse, Elliptical Arc
- Slot: Center-to-Center, Overall, Center Point, Three-Point Arc, Center Point Arc
- Spline: Fit Point (mit Krümmungsgriffen), Control Point
- Conic Curve (rho-Wert)
- Point
- Text (auch auf Pfad)
- Mirror, Circular Pattern, Rectangular Pattern
- Project / Include: Project, Intersect, Include 3D Geometry, Project to Surface, Intersection Curve
- Sketch Dimension (eine smarte Bemaßung: linear, ausgerichtet, Winkel, Radius, Durchmesser)

**Modify**
- Fillet, Chamfer (Equal Distance / Distance-Angle / Two Distances)
- Offset, Trim, Extend, Break
- Sketch Scale, Move/Copy
- Change Parameters

**Constraints** (12 + 1)
- Horizontal/Vertical, Coincident, Tangent, Equal, Parallel, Perpendicular, Fix/Unfix
- Midpoint, Concentric, Collinear, Symmetry, Curvature (G2)
- Polygon: laut einem Tutorial seit März 2026 neu, bei Autodesk nicht bestätigt; nachrangig

**Sketch Palette**
- Optionen: Look At, Sketch Grid, Snap, Slice, Show Profile, Show Points, Show Dimensions, Show Constraints, Show Projected Geometries, 3D Sketch
- Freiheitsgrade-Anzeige
- Farbcodierung: blau = unterbestimmt, schwarz/weiß = voll bestimmt, rot = überbestimmt
- Automatische Constraints während des Zeichnens, Inferenzlinien, Bemaßungseingabe per Tab direkt am Cursor (Heads-Up Display)

### 2.3 Fusion 360: Solid-Funktionsumfang (Ziel: vollständig, ohne Surface/Form/Plastic)

**Create**
- New Component, Create Sketch
- Extrude, Revolve, Sweep, Loft
- Rib, Web, Emboss
- Hole (Simple, Counterbore, Countersink, Gewinde), Thread (cosmetic / modeled)
- Box, Cylinder, Sphere, Torus, Coil, Pipe
- Pattern (Rectangular, Circular, on Path), Mirror

**Modify**
- Press Pull, Fillet (konstant, variabel, Rule Fillet), Chamfer, Shell, Draft, Scale, Combine
- Offset Face, Replace Face, Split Face, Split Body, Silhouette Split
- Move/Copy, Align, Delete
- Physical Material, Appearance, Change Parameters, Compute All

**Construct**
- Offset Plane, Plane at Angle, Tangent Plane, Midplane, Plane through Two Edges, Plane through Three Points, Plane Tangent to Face at Point, Plane along Path
- Axis: through Cylinder/Cone/Torus, Perpendicular at Point, through Two Planes, through Two Points, through Edge, Perpendicular to Face at Point
- Point: at Vertex, through Two Edges, through Three Planes, at Center of Circle/Sphere/Torus, at Edge and Plane, along Path

**Inspect**
- Measure, Interference, Section Analysis, Center of Mass, Display Component Colors

**Bewusst ausgelassen**: Surface-Workspace, Form (T-Splines), Mesh-Workspace, Plastic-Features (Boss, Snap Fit, Lip, Rest), Sheet Metal, Animation, Render, Simulation, Manufacture, Drawing, Electronics.

### 2.4 Abgleich mit FreeCAD: was es schon gibt, was neu entsteht

| Fusion | FreeCAD-Basis | Aufwand |
|---|---|---|
| Sketch-Solver | `Sketcher/App/planegcs` (sehr gut) | übernehmen |
| Line/Rect/Circle/Arc/Polygon/Ellipse/Slot/Spline/Point/Text | `DrawSketchHandler*` (Text vorhanden) | übernehmen, UI neu |
| Conic Curve | – | **neu** (rationaler B-Spline mit rho) |
| Fillet/Chamfer/Offset/Trim/Extend/Break/Scale/Move/Mirror/Patterns | `DrawSketchHandler{Fillet,Offset,Trimming,Extend,Splitting,Scale,Translate,Rotate,Symmetry}` | übernehmen, Circular Pattern ergänzen |
| Project/Intersect | External Geometry (inkl. Intersection-Modus) | übernehmen |
| Constraints | alle vorhanden außer Polygon | übernehmen |
| Extrude/Revolve/Sweep/Loft/Hole/Helix(Coil)/Primitives | `PartDesign` Pad/Pocket/Revolution/Groove/Pipe/Loft/Hole/Helix/Primitive | **Algorithmen** übernehmen, Datenmodell neu |
| Fillet/Chamfer/Shell(Thickness)/Draft/Patterns/Mirror | `PartDesign` DressUp/Transformed | Algorithmen übernehmen |
| Combine, Split Body, Split Face | `Part` Booleans, `BOPAlgo`/`BRepAlgoAPI_Splitter` | neu, auf OCCT-Basis |
| Press Pull, Offset Face, Replace Face, Delete Face | `PartDesign::Defeaturing`, OCCT `BRepOffset`, `BRepAlgoAPI_Defeaturing` | neu |
| Rib, Web, Emboss, Thread (modeled), Pipe, Scale | teils (Hole hat modellierte Gewinde) | neu |
| Construct (Ebenen/Achsen/Punkte) | `PartDesign` Datum*, `Attacher` | übernehmen, Modi auf Fusion abbilden |
| Measure | `Mod/Measure` | übernehmen, UI neu |
| STEP | `Mod/Import` (`ReaderStep`/`WriterStep`) | übernehmen |
| DXF | `Mod/Import/App/dxf` (C++) | übernehmen, Ziel: Skizze |
| SVG-Import | nur Python in Draft | **neu** (C++-Parser → Sketch-Geometrie) |
| STL/3MF | `Mod/Mesh` Exporter + `MeshPart` Tessellierung | Teilmenge übernehmen |
| Topologische Benennung | `Part::TopoShape` Element-Maps (TNP-Fix seit FreeCAD 1.0) | übernehmen, zentral |

### 2.5 Liquid Glass / Apple HIG: Designprinzipien für MyCAD

1. **Inhalt zuerst.** Der 3D-Viewport füllt das ganze Fenster. Alle Bedienelemente **schweben** als Glass-Ebene darüber, es gibt keine Docks und keine grauen Rahmen.
2. **Glass nur für die Navigations- und Steuerebene** (Toolbar, Browser, Timeline, Inspector, Popover). Inhalte selbst sind nie aus Glas.
3. **Kein Glass auf Glass.** Elemente in einem Panel nutzen Fill/Vibrancy, kein zweites Glas.
4. **Varianten**: *Regular* ist der Standard (adaptiv, Blur, Lensing). *Clear* nur über ruhigem Inhalt, mit Dimming.
5. **Konzentrische Geometrie.** Eckradien sind ineinander verschachtelt (Fenster 26 → Panel 20 → Control 12 → Chip 8). Kapsel-Formen für Buttons.
6. **Farbe sparsam.** Eine Akzentfarbe (System-Blau oder KDE-Akzent) nur für primäre Aktionen und die Auswahl. Tinting nur für das prominenteste Element.
7. **Morphing & Bewegung.** Panels gehen fließend ineinander über, z. B. wird der Toolbar-Button zum Popover. Animationen sind federbasiert (Spring). *Reduce Motion* wird respektiert.
8. **Barrierefreiheit.** *Reduce Transparency* ersetzt Glass durch opake Flächen. Kontrast mindestens WCAG AA.
9. **Typografie.** Klare Hierarchie (Large Title, Headline, Body, Caption). SF Pro darf nur auf Apple-Plattformen genutzt werden, deshalb verwenden wir **Inter** (sehr ähnlich, OFL) und **JetBrains Mono / SF-Mono-Ersatz** für Zahlenwerte.
10. **Icons.** SF Symbols dürfen außerhalb von Apple-Plattformen nicht genutzt werden. Wir bauen ein **eigenes Icon-Set im SF-Symbols-Stil** (gleichmäßige Strichstärke, auf SVG-Basis; Grundlage: Lucide/Phosphor, MIT) und ergänzen CAD-spezifische Symbole selbst.

---

## 3. Zielarchitektur

```
MyCAD/
├── CMakeLists.txt            # neu, schlank, nur Linux
├── cmake/                    # aufgeräumte Helper (nur Linux, System-Pakete)
├── src/
│   ├── 3rdParty/             # PyCXX, FastSignals, GSL, json, lru-cache, zipios++, (OndselSolver → Phase 9)
│   ├── Base/                 # aus FreeCAD (Kernel: Typen, Parameter, Quantity, Units, Python)
│   ├── App/                  # aus FreeCAD (Dokument, Properties, Expressions, Transactions)
│   ├── Gui/                  # aus FreeCAD, stark entschlackt: Selection, ViewProvider, Command, Coin-Integration
│   ├── Main/                 # neuer Einstiegspunkt `mycad`
│   ├── Mod/
│   │   ├── Material/         # Abhängigkeit von Part (Appearance/Physical Material)
│   │   ├── Part/             # OCCT-Wrapper, TopoShape, Attacher
│   │   ├── Sketcher/         # Solver + Sketch-Objekt + Edit-Mode-Logik
│   │   ├── Design/           # NEU: Fusion-Datenmodell (Component, Body, Timeline, Features)
│   │   ├── Import/           # STEP, DXF
│   │   ├── Mesh/ MeshPart/   # nur Exporter STL/3MF + Tessellierung (stark reduziert)
│   │   └── Measure/
│   └── UI/                   # NEU: komplette Qt-Quick-Oberfläche
│       ├── Viewport/         # Coin-Rendering als QQuickItem (OpenGL-RHI)
│       ├── Glass/            # Liquid-Glass-Shader, Materials, Tokens
│       ├── Components/       # QML-Controls (Button, Segmented, Field, Popover, Menu …)
│       ├── Panels/           # Toolbar, Browser, Timeline, Inspector, Sketch Palette, HUD
│       ├── Bridge/           # C++↔QML: Document-, Selection-, Command-Modelle
│       └── Resources/        # Icons, Fonts (Inter), Sounds
├── data/                     # Templates, Default-Parameter
├── tests/
├── packaging/arch/PKGBUILD   # CachyOS-Paket
└── docs/
```

### 3.1 Das neue Datenmodell `Mod/Design`

- **`Design::Component`** (Grundlage: `App::Part`/`GeoFeatureGroupExtension`): Origin, Placement und Kinder. Die Root Component wird automatisch angelegt.
- **`Design::Body`**: ein leichtes Objekt mit Name, Farbe, Material und Sichtbarkeit. Seine `Shape` ist das Ergebnis des **letzten Features, das ihn verändert hat** (bis zum Rollback-Marker).
- **`Design::Feature`** (Basisklasse): `Operation` (NewBody/Join/Cut/Intersect/NewComponent), `TargetBodies`, `Previous` (globale Verkettung = Timeline), `Suppressed`, `Group` (Timeline-Gruppe).
  - Jedes Feature rechnet auf dem **Body-Zustand** seiner Komponente (`map<BodyId, TopoShape>`) und gibt den neuen Zustand aus.
  - Algorithmen stammen aus `PartDesign` (Prism, Revolution, Pipe, Loft, Hole, Fillet …) und werden in wiederverwendbare Funktionen ausgelagert.
- **`Design::Timeline`**: ein Dokument-Singleton mit geordneter Feature-Liste und Marker-Index. Er kümmert sich um Rollback (Recompute bis Marker), Umsortieren (Abhängigkeitsprüfung über DAG) und Gruppen.
- **Sketches** bleiben `Sketcher::SketchObject`, angehängt über `Attacher` an Origin-Ebenen, Construction-Ebenen oder Body-Flächen.
- **Parameters**: `App::Expression` und benannte Benutzerparameter (Dokument-Varset) ersetzen das Spreadsheet.
- **Warum nicht einfach `PartDesign::Body` pro Body?** PartDesign erzwingt eine Feature-Kette pro Body. Fusion-Operationen über mehrere Bodies (ein Extrude schneidet drei Bodies, Combine, Split Body) und die globale Timeline lassen sich darauf nur mit fragilen Hilfskonstrukten abbilden. Das eigene Modell ist sauberer und wartbarer.

### 3.2 Die neue Oberfläche `src/UI`

- **Fenster**: `QQuickWindow` mit OpenGL-RHI (Coin braucht Legacy-GL). Rahmenlos, eigene Titelleiste mit Traffic-Light-ähnlichen Fensterknöpfen links (abschaltbar → KDE-Deko). KWin-Blur über `KWindowEffects` (KF6) für Fensterbereiche ohne Viewport.
- **Viewport**: `CoinViewportItem : QQuickFramebufferObject`. Er nutzt `SoRenderManager`/`SoEventManager` aus Quarter wieder und rendert in ein FBO. Die Textur steht den Glass-Shadern zur Verfügung.
- **Liquid-Glass-Shader** (`MultiEffect` reicht nicht → eigener `ShaderEffect`/QSB):
  - Gaußscher Blur (zweistufig, downsampled), Lensing-Verzerrung an den Rändern (Normalen aus SDF der Rounded Rect), Specular-Highlight-Kante, adaptive Tönung (Hell/Dunkel abhängig von der Luminanz dahinter), leichter Schatten.
  - Fallback *Reduce Transparency*: opake Fläche.
- **Layout** (alles schwebende Glass-Panels über dem Viewport):
  - **Oben**: Kapsel-Toolbar mit Workspace-Segmenten `Sketch | Solid | Construct | Inspect`, darunter kontextabhängige Werkzeuggruppen, rechts Suche (⌘K-artige Command Palette mit `Ctrl+K`/`S`).
  - **Links**: Browser (Components, Bodies, Sketches, Construction), einklappbar.
  - **Rechts**: Inspector. Er ersetzt FreeCADs Task-Panels: Feature-Parameter, Sketch Palette, Eigenschaften der Auswahl.
  - **Unten**: Timeline als Glass-Kapsel mit Feature-Chips, Marker, Playback-Steuerung.
  - **Rechts oben**: ViewCube (neu gezeichnet, Glass) und Navigationsleiste.
  - **Am Cursor**: Heads-Up-Eingabe für Bemaßungen beim Zeichnen, Marking Menu (Radial-Menü) per Rechtsklick wie in Fusion.
- **Navigation**: Fusion-Mausbelegung als Standard (Mitte = Pan, Shift+Mitte = Orbit, Rad = Zoom zum Cursor), Alternativen umschaltbar.
- **Rendering-Look**: Modern statt CAD-Standard. Weiche Umgebungsbeleuchtung (Image-Based-artig über Matcap/Hemisphere-Licht), feine Silhouetten-Kanten, Ambient Occlusion (SSAO als Post-Pass), dezenter Bodenschatten, Hintergrund-Verlauf passend zum Theme, Auswahl-Highlight in der Akzentfarbe mit weichem Glow.
- **Bridge**: `DocumentModel` (QAbstractItemModel für Browser), `TimelineModel`, `SelectionModel`, `CommandRegistry` (wickelt `Gui::Command` ein), `InspectorModel` (Property-Schema → QML-Formulare).

---

## 4. Stand und Plan

### 4.1 Was steht (Stand 2026-11-13)

Die Phasen 0 bis 8 des ursprünglichen Plans sind erledigt, nur anders als geplant: Die Oberfläche ist kein QML-Neubau,
sondern Glass-Panels über dem vorhandenen 3D-Viewer (Entscheidung vom 2026-10-10). Die Lücken vom 2026-11-10 hat
Phase 10 geschlossen (Verweise in Klammern).

| Bereich | Stand | Noch offen |
|---|---|---|
| Fundament | Build im Container, AppImage per CI, `.mycad`, Einstellungen, Deutsch, Hilfe; Tests (C, H, G) in der CI, rot = kein Release; Container auf festem Datum gepinnt (10.0). CI seit 2026-11-19: Push auf main baut und testet (nicht bei reiner Doku, neuerer Push löst ab), Release nur per Tag `v*`, „Run workflow“ oder nachts, wenn main neu ist | – |
| Oberfläche | Liquid Glass, Hell/Dunkel, Toolbar, Browser, Inspector, Timeline, ViewCube, Startseite, Notizen, Scribble, Materialien; Befehlssuche (L10); Timeline umsortieren und gruppieren (L7); Fehler mit Erklärung und Reparaturvorschlag (10.2); Maße an der Fläche ändern (10.3); Notiz als Parameterliste (10.4); Rotstift (10.8) | – |
| Datenmodell | Komponenten, Bodies, globale Timeline, Rollback, Suppress, Parameter, topologische Benennung; verlorene Bezüge werden gemeldet statt still auf alte Kantennummern zu fallen (10.2); immer gespeichert, Versionen, Varianten (10.7) | – |
| Skizze | 12 Zeichen-, 7 Ändern-Werkzeuge, 9 Constraints, Bemaßung am Cursor, Conic; große DXF-Importe (10.000 Elemente) bearbeitbar (10.9) | bei sehr großen Skizzen je neuer Linie noch ~0,3 s (2026-11-17 um 25–30 % schneller: Hüllquader für den Maßstab zwischengespeichert, kleine Diagnose-Blöcke ohne eigenen Thread, Redundanz-Prüfung bei einem Auto-Constraint an freier Geometrie übersprungen, Parameter-Tabelle als Hash). Rest: FreeCAD baut den Solver je Änderung über die ganze Skizze neu auf; schneller ginge nur ein inkrementeller Solver (großer Umbau). Profile folgen nach dem Verlassen im Hintergrund (10.9) |
| Körper | 16 Create-, 12 Modify-, 6 Construct-Werkzeuge, Measure, Section; Extrude mit allen Ausdehnungen, Verjüngung, dünnwandig (L1); Bohrung nach Norm (L2); Gewinde nach Norm, auch zum Drucken (L3); Spiegeln/Muster/Drehen an freien Bezügen und entlang Pfad (L4); Rundung variabel, Fasen-Varianten, Tangentenkette (L5); Passung, „Schraube hier“, Einschmelzmuttern (10.5) | – |
| Baugruppe | Joints Rigid/Revolute/Slider/Cylindrical, Planar, Kugel, Pin-Slot; Ketten, Grenzen, Bewegen und Animieren mit Kollisionsanzeige; geschlossene Ketten über OndselSolver (L6) | – |
| Austausch | STL, 3MF, STEP, DXF raus; STEP, DXF, SVG rein; 3MF mit Farben, Namen und Auflösung, STEP mit Farben und Komponenten (L8); Drucken öffnet den Slicer (10.6) | – |
| Prüfen | Messen mit Volumen; physisches Material, Masse und Schwerpunkt (L9); Druckansicht mit Überhang, Bett und Wanddicke (10.6) | – |

### 4.2 Phase 10: Neu gedacht

Ziel: MyCAD wird so leicht wie Papier, ohne an Präzision zu verlieren. Die Lücken aus 4.1 werden zuerst geschlossen,
danach kommen sieben neue Ideen. Notizen und Scribble waren der Anfang.

**Reihenfolge** (nach Abhängigkeiten, nicht nach Nummer):

| Etappe | Inhalt | baut auf |
|---|---|---|
| 10.0 | Test-Fundament | – |
| 10.1 | Lücken schließen | 10.0 |
| 10.2 | Idee 6: Fehler, die sich erklären und reparieren | 10.1 (alle neuen Features nutzen das Fehlermodell) |
| 10.3 | Idee 2: Fläche antippen, Zahl ändern | 10.2 |
| 10.4 | Idee 3: Die Notiz ist die Parameterliste | 10.3 (Maß am Modell ↔ Parameter ↔ Notiz) |
| 10.5 | Idee 4: Werkzeuge für den Zweck | 10.1 (Normtabellen), 10.2 |
| 10.6 | Idee 5: Der Druck gehört in den Viewport | 10.1 (3MF mit Farben) |
| 10.7 | Idee 7: Keine Angst (Speichern, Versionen, Varianten) | 10.0 |
| 10.8 | Idee 1: Handschrift ist der Befehl | 10.1, 10.3, 10.5 |
| 10.9 | Große Skizzen (DXF-Import) bearbeitbar | – |

**Testarten** (jede Funktion bekommt alle, die passen):

- **C** Logik-Check ohne FreeCAD: `tests/<name>_check.cpp`, header-only Logik, `g++ -std=c++20 -I src …` (wie die Scribble-Checks).
- **H** Headless-Test: `tests/design/test_<name>.py` mit `FreeCADCmd` und `unittest` aus der Standardbibliothek. Prüft
  Geometrie über Volumen, Flächen, Maße, Gültigkeit; deckt Speichern/Laden und Undo ab.
- **G** GUI-Test: `tests/gui/test_<name>.py`, echte Klicks wie bisher, in CI unter Xvfb.
- **Fehlerklassen statt Einzelfälle** (seit 2026-11-17, nach "Monitor Light"):
  - Jeder H-Test prüft am Ende `model_problems`: kein Abhängigkeitskreis, nach dem Neuberechnen bleibt nichts liegen.
  - `tests/design/test_fuzz.py`: zufällige, per Seed reproduzierbare Arbeitsabläufe auf den Wegen der Oberfläche,
    Invarianten nach jedem Schritt. Länger suchen: `FUZZ_SEEDS=200 FUZZ_STEPS=25`, echte Dateien: `FUZZ_FILES=a.mycad:b.mycad`,
    Fund nachstellen: `FUZZ_SEED=n`.
  - Log-Wächter in `tests/gui/run.sh`: Kreis, Endlos-Neuberechnung, Rechnen im Rechnen, Absturz, Python-Traceback im Log
    = FAIL (absichtliche: `# log-ok: <Text>` im Test).
  - `test_reentrancy`: Klicks und Esc mitten in einer langen Neuberechnung.
- Jede neue Oberfläche geht durch MyStyle § 14 (Hell, Dunkel, Kontrast, Transparenz und Bewegung reduziert, Deutsch).

**Fertig heißt** für jedes Paket: alle Tests grün (auch die alten), Hilfe-Artikel EN/DE, Übersetzungen, README-Abschnitt
wenn sichtbar für Nutzer, ein Commit auf `main`.

---

#### 10.0 Test-Fundament · erledigt (2026-11-10)

| # | Aufgabe | Umsetzung |
|---|---|---|
| 0.1 | Headless-Läufer | `tests/design/run.sh`: startet `FreeCADCmd` im Container, führt alle `test_*.py` aus, Exit-Code ≠ 0 bei Fehler |
| 0.2 | GUI-Tests ohne Desktop | `tests/gui/run.sh` nimmt ohne `WAYLAND_DISPLAY` Xvfb (`QT_QPA_PLATFORM=xcb`); `run_all.sh` sammelt `FAIL`-Zeilen |
| 0.3 | CI | `release.yml`: Unit-Tests (ctest), C-Checks, H-Tests und eine GUI-Auswahl vor dem AppImage. Rot = kein Release |
| 0.4 | Gepinnter Container | `Dockerfile` auf festes Datum aus dem Arch Linux Archive; Aktualisieren = Datum ändern, Tests laufen lassen |
| 0.5 | Grundlinie | alle vorhandenen GUI-Tests laufen lassen, Ergebnis festhalten; rote Tests vor 10.1 reparieren oder begründen. Ergebnis: Absturz bei Skizzen-Offset (ungeprüfte Geometrie) behoben, Toolbar bleibt bei eingeklappter Seitenleiste mittig, Xvfb-Displays kollidierten, vier Tests waren veraltet, Bildrate und Zwei-GPU-Test gelten nur auf passender Hardware |

Tests: H `test_smoke.py` (Design anlegen, Extrude, Speichern, Laden, gleiche Volumen). Der Läufer selbst ist der Test für 0.1–0.3.

---

#### 10.1 Lücken schließen

**L1 Extrude: Ausdehnungen, Verjüngung, dünnwandig** · erledigt (2026-11-10)
- `Extent` bekommt „To Object“ (Fläche, Ebene, Body) und „All“ (durch alles, aus der Bounding Box statt 10 m).
- `TaperAngle` (beide Seiten, über `makeElementDraft` bzw. `makeElementPrismUntil`), `Thin` mit `Thickness` und Seite (innen, außen, Mitte) für offene und geschlossene Profile.
- Wiederverwendung: `TopoShape::makeElementPrismUntil`, `makeElementDraft`, `makeElementThickSolid`.
- Tests H: Volumen je Modus gegen Formel (Quader, Zylinder, Kegelstumpf bei Verjüngung); „To Object“ an schräger Fläche; „All“ durch zwei Bodies; dünnwandiges Rohr aus Kreis; Fehler bei Ziel, das nicht getroffen wird; Speichern/Laden; alte Dateien ohne neue Properties laden.
- Tests G: Extrude-Dialog stellt Modus und Ziel um, Vorschau aktualisiert sich.

**L2 Bohrung nach Norm** · erledigt (2026-11-10)
- Typen: Einfach, Durchgang (ISO 273 fein/mittel/grob), Gewinde (ISO metrisch Regel/Fein, UNC/UNF), dazu Senkung und Flachsenkung aus der Schraubennorm (ISO 4762, ISO 10642).
- Tabellen aus `PartDesign::Hole::threadDescription` und `metricHoleDiameters` (schon im Repo), nicht kopieren.
- Gewindebohrung modelliert oder kosmetisch (nur Kernloch plus Kennzeichnung im Browser).
- „Durch alles“ aus der Bounding Box der Ziel-Bodies.
- Tests H (die Tabellen kommen aus PartDesign, also mit FreeCAD): Tabellen-Lookup M5, M6, M8, 1/4 (Kernloch, Durchgang, Kopfmaße). H: Volumen der Bohrung gegen Formel; Durch alles bei 3 m großem Body; Senkung koaxial; Gewindebohrung gültiges Solid. G: Norm und Größe im Dialog wählen.

**L3 Gewinde nach Norm, auch zum Drucken** · erledigt (2026-11-10)
- ISO-Profil mit Abflachungen (H/8, H/4) statt V-Profil, Größen aus derselben Tabelle wie L2 (Auto nach Durchmesser), Links/Rechts. Läuft über die ganze Fläche und endet dort bündig (kein Auslauf).
- Gefunden beim Testen: das alte Gewinde schnitt gar nichts (Wendel mit `makeHelix` legt das Profil auf den doppelten Radius); der alte GUI-Test prüfte nur Logausgaben.
- `Clearance`: Spiel je Flanke (0 = Norm; Preset „3D-Druck“ 0,2 mm), wird in 10.5 wiederverwendet.
- Tests H: Außen- und Innengewinde M8 ineinander: mit Spiel keine Überschneidung (Common-Volumen 0), ohne Spiel und mit Übermaß Überschneidung > 0; Profiltiefe 0,6134·P ± 1 %; gültiges Solid für M3 bis M24; zu kurze Fläche gibt Fehler mit Lösung.

**L4 Freie Bezüge für Spiegeln, Muster, Drehen** · erledigt (2026-11-10)
- Neues `Reference` (LinkSub) bei Mirror, Pattern (Richtung 1/2, Achse), Move (Drehachse): Ursprungsebene/-achse, Konstruktionsebene/-achse, ebene Fläche, gerade Kante, Zylinderfläche (Achse). Ist es leer, gilt das alte Enum (alte Dateien laden unverändert).
- Muster entlang Pfad (Kante oder Skizze) als dritter Typ.
- Tests H: Spiegeln an schräger Konstruktionsebene (Schwerpunkt gespiegelt), an Körperfläche; Muster entlang Kante unter 30°; kreisförmig um Zylinderachse; entlang Bogen; alte Datei mit Enum lädt gleich.

**L5 Rundung und Fase** · erledigt (2026-11-10); die Tangentenkette macht OCCT selbst, ein Schalter entfällt
- Tangentenkette: eine Kante wählt alle tangential anschließenden (Schalter, Standard an, wie in Fusion).
- Rundung variabel: Start- und Endradius je Kante.
- Fase: „Zwei Abstände“ und „Abstand und Winkel“, Seite tauschen.
- Tests H: Kette an einem abgerundeten Rechteck-Profil (8 Kanten aus 1); variable Rundung gültig und Volumen zwischen den beiden konstanten; Fasen-Varianten gegen Formel am Quader.

**L6 Baugruppe bewegt sich** · erledigt (2026-11-10): Ketten, Grenzen, Pin-Slot/Planar/Kugel, Animieren mit Kollisionsanzeige; geschlossene Ketten (Viergelenk) über OndselSolver (FreeCAD-Fork als Submodul, mit dem Benutzer abgestimmt) hinter der dünnen Schnittstelle `AssemblySolver.h`, damit ein anderer Solver (z. B. Project Chrono) nur diese Datei ersetzt. Der erste Joint der Kette treibt, die übrigen folgen; offene Ketten rechnen wie bisher direkt. Widersprüche meldet eine Nachprüfung (der Solver selbst liefert dann einen Kompromiss); gestreckte Ketten knicken über Startversuche ±10°/±30°. Pin-Slot schließt Schleifen (Punkt auf Linie + parallele Achsen); Grenzen der folgenden Joints werden nach dem Lösen geprüft und gemeldet
- Joints werden in Abhängigkeitsreihenfolge gelöst; Konflikte (zwei Joints bewegen dieselbe Komponente gegensätzlich) melden statt still überschreiben.
- Grenzen (min/max) für Winkel und Weg; neue Typen Planar, Ball, Pin-Slot.
- Bewegen: Joint im Viewport ziehen oder „Animieren“ (Hin und Her zwischen den Grenzen), Kollision optional rot.
- Geschlossene Ketten (Viergelenk) brauchen einen echten Solver: **Entscheidung** OndselSolver aus FreeCAD übernehmen (LGPL, wie MyCAD). Erst wenn Ketten ohne Schleifen sauber laufen.
- Tests H: Kette aus drei Komponenten folgt; Grenze klemmt den Wert; Konflikt meldet Fehler; Viergelenk schließt sich (nach Solver). G: Joint ziehen dreht die Komponente, Animation läuft und stoppt mit Esc.

**L7 Timeline** · erledigt (2026-11-10)
- Ziehen zum Umsortieren, nur wenn die Abhängigkeiten es erlauben (sonst springt der Eintrag zurück, Hinweis nennt die Abhängigkeit).
- Gruppen: Einträge markieren, „Gruppieren“, auf- und zuklappen, umbenennen.
- Tests H: gültiges Umsortieren gibt dieselben Volumen; ungültiges wird abgelehnt; Gruppe übersteht Speichern/Laden; Undo stellt die Reihenfolge wieder her. G: Ziehen mit der Maus.

**L8 Austausch** · erledigt (2026-11-10); STEP-Farben über ImportGui (nur mit Oberfläche prüfbar)
- 3MF mit Farben je Body (3MF Materials-Erweiterung) und Objektnamen; Auflösung grob/normal/fein (Abweichung 0,1/0,02/0,005 mm, Winkel) im Export-Dialog und in den Einstellungen.
- STEP über `ImportGui` (Farben, Komponentenstruktur, Namen).
- Tests H: 3MF entpacken und XML prüfen (Farben, Anzahl Objekte, Dreiecke steigen mit der Auflösung); STEP exportieren und wieder einlesen: gleiche Anzahl Komponenten, Farben, Volumen.

**L9 Physisches Material und Gewicht** · erledigt (2026-11-10)
- Jeder Body hat ein physisches Material (Dichte aus `Mod/Material`); Appearance schlägt das passende vor (Walnuss → Holz, Alu eloxiert → Aluminium, PLA → PLA). Messen zeigt Masse und Schwerpunkt.
- Tests H: 10-cm-Würfel Aluminium = 2,70 kg ± 1 %; Wechsel der Appearance setzt das Material, eigene Wahl bleibt. G: Messen zeigt Masse.

**L10 Befehlssuche** · erledigt (2026-11-10); `S` ist schon „Skizze“, daher nur `Strg+K` und die Lupe in WERKZEUGE
- `S` oder `Strg+K` öffnet eine Suche (Glas-Popover): Befehle EN/DE mit Synonymen („Bohrung“, „Loch“, „hole“), zuletzt benutzte oben, Tastenkürzel daneben; Objekte im Design (Bodies, Skizzen, Parameter) als zweite Gruppe.
- Tests C: Ranking (Präfix vor Teilwort vor Synonym, Umlaute, Tippfehler um 1 Zeichen). G: Tippen „boh“, Enter startet Bohrung; Esc schließt; Tastatur und Fokusring.

**L11 Plan aktuell halten** – dieses Dokument nach jeder Etappe nachziehen.

---

#### 10.2 Idee 6: Fehler, die sich erklären und reparieren · erledigt (2026-11-10); markiert wird über die Auswahl (Akzentfarbe) statt Rot, Text und Symbol tragen die Bedeutung

- **Fehlermodell:** Features melden `Code`, Text und Vorschläge (`Fix`: Beschriftung, Property, Wert). Die Timeline zeigt sie in einem Glas-Popover am Eintrag, der Viewport hebt die betroffenen Kanten/Flächen rot hervor (mit Symbol, nie nur Farbe).
- **Vorschläge mit Rechnung:** Rundung/Fase zu groß → größter Wert, der noch geht (Bisektion, max. 12 Versuche; `ponytail:` Kosten = 12 Rundungen, reicht für einzelne Features). Shell zu dick, Gewinde zu kurz, Drehachse durch das Profil, Ziel nicht getroffen (Richtung tauschen), leeres Ergebnis bei Cut (Operation prüfen).
- **Bezüge:** Heute fällt `DressUp::elements` still auf die alte Kantennummer zurück, wenn ein Name verloren geht. Neu: Rückfall wird erkannt, das Feature bekommt eine Warnung „Bezug unsicher“ und Kandidaten (gleicher Typ, nächste Lage, ähnliche Länge). „War es diese Kante?“ zeigt sie zur Wahl.
- Tests H: je Fehlerart ein Aufbau, der den Fehler auslöst; Code und Vorschlag stimmen; Vorschlag anwenden macht das Feature gültig. Bezug: Fillet auf Kante, davor ein Feature einfügen, das die Topologie ändert → Warnung statt falscher Kante; Kandidat wählen repariert. G: Popover öffnet sich am roten Eintrag, Klick auf den Vorschlag behebt den Fehler, Undo nimmt ihn zurück.

#### 10.3 Idee 2: Fläche antippen, Zahl ändern · erledigt (2026-11-10); Erzeuger einer Fläche über die Kette der Features und die Trägerfläche statt über die Element-Map (MyCADs Formen tragen keine Objekt-Tags)

- **Treibende Maße finden** (App, ohne GUI): `Design::drivingDimensions(body, "FaceN")` liefert die Werte, die diese Fläche erzeugen: Deckfläche eines Extrudes → `Distance`; Seitenfläche → Bemaßungen der Skizzenkante, aus der sie gezogen wurde; Bohrungswand → Durchmesser; Rundungsfläche → Radius; Press-Pull-Fläche → Abstand; Grundkörper → Länge/Breite/Höhe/Radius. Weg über die Element-Map (Entstehungsgeschichte der Fläche).
- **Am Modell:** Klick auf eine Fläche ohne aktives Werkzeug zeigt die Maße als kleine Glas-Chips an der Fläche. Klick (oder Tab) öffnet das Feld, Enter rechnet neu (eine Transaktion, Undo), Esc bricht ab. Ausdrücke und Parameter-Namen gehen; ist das Maß an einen Parameter gebunden, ändert sich der Parameter (und in 10.4 die Notiz).
- Timeline bleibt für Fortgeschrittene, man muss sie nicht mehr kennen.
- Tests H: Quader aus Extrude: Deckfläche → Distance; Seitenfläche → Skizzenmaß; Bohrung → Durchmesser; Rundung → Radius; Grundkörper; Wert setzen ändert Volumen wie erwartet; nach Einfügen eines Features davor findet es noch dieselben Maße; Maß mit Parameter gibt den Parameter zurück. G: Fläche klicken, Chip erscheint, „30“ tippen, Enter, Körper ändert sich, Strg+Z stellt zurück; Tastatur-Bedienung (Tab, Esc).

#### 10.4 Idee 3: Die Notiz ist die Parameterliste · erledigt (2026-11-10); abgeglichen wird bei Enter und beim Verlassen der Notiz, nicht bei jedem Tastendruck; Werte stehen als „40.00 mm“ wie in den Rechenzeilen

- Zeilen `Name = Ausdruck` in einer Notiz (ohne `=` am Ende) legen Parameter an oder ändern sie. Rechenzeilen (`… =`) bleiben wie heute.
- Hinter einer Parameterzeile mit Formel steht der Wert grau („Breite = Wand * 20 → 40 mm“). Doppelte Namen in zwei Notizen: die zweite Zeile bekommt Fehlersymbol und Text.
- Umlaute erlaubt: „Wandstärke“ wird intern `Wandstaerke`, alle Maßfelder verstehen beide Schreibweisen.
- Zeile löschen: Parameter verschwindet, außer er wird noch benutzt; dann bleibt er, und die Notiz zeigt, wo er benutzt wird (kein stiller Datenverlust).
- Zwei Richtungen: Ändert man den Parameter im Dialog oder am Modell (10.3), ändert sich die Zeile in der Notiz. Der Parameter-Dialog zeigt die Quelle („Notiz 2“).
- Tests C: Zeilen-Parser (Definition, Rechnung, Kommentar, Dezimalkomma, Einheiten, Umlaute, ungültige Namen, Leerzeichen). H: Notiztext → Parameter; Formel zwischen Parametern; Feature folgt; Löschen eines benutzten Parameters bleibt erhalten; Konflikt; Rückweg Parameter → Notiz; Speichern/Laden. G: in Notiz tippen, Körper ändert sich; Wert am Modell ändern, Notiz zeigt den neuen Wert.

#### 10.5 Idee 4: Werkzeuge für den Zweck · erledigt (2026-11-10); Passung ist ein Feature über bis zu zwei Bodies und setzt beim Druck nur die Bohrung (sonst die Welle bzw. ebene Flächen) zurück; „Schraube hier“ nimmt einen Klick auf die Oberseite oder eine Kreiskante, das untere Teil ist der nächste Body auf der Achse; ISO 7380 als Kopftabelle ergänzt; Einschmelzmuttern M2–M8 nach gängigen Messingeinsätzen

- **Passung:** zwei Flächen (Welle/Bohrung oder zwei ebene Flächen) wählen, Passung aussuchen: ISO 286 (H7/g6, H7/h6, H7/k6, H7/p6, H8/f7) oder 3D-Druck (eng/normal/locker, Werte in den Einstellungen, Standard 0,1/0,2/0,3 mm je Seite). Ein Timeline-Feature versetzt die Fläche auf das Mittelmaß und zeigt das Spiel an.
- **Schraube hier:** Punkt oder Achse durch zwei Komponenten wählen, Schraube aussuchen (ISO 4762, ISO 10642, ISO 7380; M2 bis M12; Länge vorgeschlagen). Ein Feature macht in der oberen Komponente Durchgang plus Senkung, in der unteren Gewinde, Einschmelzmutter-Loch (3D-Druck) oder Mutterfalle.
- **Druckgewinde:** Gewinde (L3) mit Preset „3D-Druck“ und Hinweis bei zu kleiner Steigung.
- Tests C: ISO-286-Tabelle (Ø20 H7 = 0/+21 µm, g6 = −7/−20 µm, Bereichsgrenzen 3/6/10/18/30/50/80 mm). H: Passung auf Welle Ø20 → gemessener Durchmesser im Toleranzfeld; 3D-Druck-Passung vergrößert die Bohrung um 2 × Spiel; Schraube M4 ISO 4762: Bohrungen koaxial, Durchmesser laut Tabelle, Einschmelzmutter-Loch; gleiche Funktion über Komponentengrenzen. G: Werkzeug aus der Befehlssuche, zwei Flächen klicken, Passung wählen.

#### 10.6 Idee 5: Der Druck gehört in den Viewport · erledigt (2026-11-10); Überhang, Bett und Wanddicke rechnet die App je Dreieck (`Design.printCheck`), die Ansicht legt gemusterte Overlays darüber (Schraffur, Punkte, Kreuz) statt den Material-Shader umzubauen; Grenzen in den Einstellungen; der Druck-3MF liegt mit der gewählten Unterseite nach unten; Slicer: OrcaSlicer, Bambu Studio, PrusaSlicer, UltiMaker Cura, auch als Flatpak (Datei über das Dokumenten-Portal) und AppImage, gestartet ohne MyCADs Bibliothekspfade

- **Druckansicht** (Schalter in der Toolbar, wie ein Material): Überhänge über dem Grenzwinkel (Standard 45°) rot schraffiert, Flächen auf dem Bett grün, Wände unter der Mindestdicke (Standard 0,8 mm) gelb; Legende mit Text. Druckrichtung wählbar („Diese Fläche nach unten“).
- Überhang im Shader (`BodyShading`), Wanddicke auf der CPU per Strahl gegen die Normale je Tessellierungspunkt (`ponytail:` O(Punkte × Flächen); Obergrenze 50 000 Punkte, darüber ausgedünnt).
- **Drucken:** findet OrcaSlicer, Bambu Studio, PrusaSlicer (Pfad, Flatpak, AppImage in `~/Applications`), schreibt 3MF mit Farben (L8) und öffnet den Slicer damit; merkt sich die Wahl. Ohne Slicer: Export-Dialog.
- Tests C: Überhang-Klassifikation (Normale gegen Richtung, Grenzfälle 45°, waagerechte Decke). H: Wanddicke an einer 0,5-mm- und einer 2-mm-Platte; Druckrichtung drehen ändert die Überhänge. Slicer-Suche mit einem falschen Slicer im PATH, der seine Argumente protokolliert. G: Druckansicht an/aus, Screenshot hell/dunkel.

#### 10.7 Idee 7: Keine Angst · erledigt (2026-11-10, „Immer gespeichert“ mit dem Benutzer abgestimmt); Absturzschutz ist das Speichern selbst (höchstens 2 s gehen verloren), keine eigene Wiederherstellungsdatei; Versionen und Varianten im Fenster „Versionen“, Varianten auch im Browser (Rechtsklick aufs Design); „Speichern unter“ eines still angelegten Designs nimmt die Versionen mit und legt den ersten Ordner in den Papierkorb; Logik in `DesignVersions.py`

- **Immer gespeichert:** Neue Designs bekommen gleich einen Ordner im Projektordner. Nach jeder abgeschlossenen Aktion wird gespeichert, sobald MyCAD 2 s ruht. „Speichern“ heißt künftig „Version sichern…“ (mit Name).
- **Absturz:** Wiederherstellungsdatei bei jeder Aktion; beim Start bietet ein MyCAD-Hinweis die Wiederherstellung an.
- **Versionen:** Bei Änderungen eine Kopie im Ordner `versions/` (mit Vorschaubild), Aufbewahrung wie Time Machine: alle von heute, stündlich für eine Woche, täglich danach (`ponytail:` reine Dateikopien; bei sehr großen Designs Platz beobachten). Liste mit Vorschaubildern, öffnen nur zum Ansehen, „Wiederherstellen“ legt eine neue Version an, löscht nie.
- **Vergleich:** Geisterbild einer Version über dem aktuellen Stand, hinzugekommen grün, entfernt rot (mit Schraffur und Legende), dazu die Liste geänderter Features.
- **Varianten:** „Was wäre wenn“: Kopie als Variante, Umschalten im Browser, vergleichen wie oben, „Übernehmen“ macht die Variante zum Hauptstand (der alte wird Version). Kein Zusammenführen.
- Tests C: Aufbewahrungsregel (welche Versionen bleiben bei gegebenen Zeitstempeln). H: Version nur bei Änderung; Wiederherstellen ergibt dieselben Volumen; Vergleich findet hinzugefügte, entfernte und geänderte Features; Variante anlegen, ändern, umschalten, übernehmen; Wiederherstellung nach simuliertem Absturz. G: Versionsliste, Vergleich anzeigen, Variante wechseln.

#### 10.8 Idee 1: Handschrift ist der Befehl · erledigt (2026-11-10); Rotstift ist ein Scribble mit Transparentpapier, Blatt zur Kamera vor dem Modell; die Tinte zielt entlang der Blatt-Normale aufs Modell (`Design.readCorrection`); Zeigen hebt das Ziel hervor, „Zeigen“ setzt das Ergebnis probehalber ein (offene Transaktion, solange speichert MyCAD nicht); `3×` mustert entlang der nächsten Achse X/Y/Z mit 1,5 × Größe Abstand; ein gerader, eher waagerechter Strich oder „weg“ entfernt die Fläche (neues Feature „Fläche entfernen“, Defeaturing)

- **Rotstift:** Scribble direkt aufs Modell (Striche liegen auf den Flächen). Gelesene Zeilen werden zu Befehlen am nächsten Element:
  - `M5` an Punkt/Kreuz → Gewindebohrung; an Zylinder → Gewinde
  - `Ø8` an Kreis/Bohrung → Durchmesser setzen (über 10.3); an Punkt → Bohrung
  - `R2` an Kante → Rundung; `2×45°`/`C2` → Fase
  - `3×` an Feature → Muster (Richtung aus der Lage, sonst Rückfrage)
  - Zahl an einem Maß-Chip → Wert setzen (10.3); `+5`/`−5` auf Fläche → Press Pull
  - `H7` oder „Druck“ an Bohrung → Passung (10.5); durchgestrichene Fläche → Fläche entfernen
- Jede erkannte Korrektur erscheint als Karte („R2 → Rundung an 1 Kante“) mit Vorschau, Ausführen und Verwerfen, dazu „Alle ausführen“. Es entstehen normale Timeline-Features; die Tinte bleibt als Ebene „Korrekturen“.
- Mehrdeutig (zwei Kanten gleich nah): Auswahl mit Vorschau statt Raten.
- Tests C: Grammatik mit HTR-Verwechslungen (`MS`→`M5`, `R 2`, `2x45`, `o8`, `3x`/`3×`), ungültige Eingaben. C mit echtem Modell: synthetische Handschrift „M5“, „R2“, „Ø8“, „3×“ (wie `scribble_read_check`). H: Ziel-Element aus Tintenlage am Quader (Kante, Fläche, Punkt), Mehrdeutigkeit erkannt; Ausführen erzeugt die richtigen Features. G: mit simuliertem Stift „R2“ an eine Kante schreiben, Karte bestätigen, Rundung da; Undo.

#### 10.9 Große Skizzen (DXF-Import) · erledigt (2026-11-12/13)

Anlass: ein DXF-Import mit 10.102 Elementen (Platinen-Layout, keine Constraints) war nicht bearbeitbar. Ursache waren
quadratische Stellen im übernommenen FreeCAD-Code, nicht der Rechner. Gemessen an diesem Design:

| Aktion | vorher | nachher |
|---|---|---|
| Design öffnen | 26 s | ~2 s |
| Skizze lösen | 13 s | 0,16 s |
| Neuberechnen des Designs | 100 s | ~9 s |
| Mausbewegung in der Skizze | ~450 ms | 13–20 ms |
| Linie zeichnen (Klick) | 13,5 s (mit Neuberechnen) | 0,4 s |

- **Solver** (`planegcs`): Diagnose pro unabhängigem Block statt einer QR-Zerlegung über alles (Eigen SparseQR wuchs
  stark überlinear: 800 freie Bögen 11 s → 0,07 s); Parameter ohne Constraint gehen gar nicht erst hinein.
  Abhängigkeitsgruppen in einem Durchgang; Geometrie-Historie (ID-Wiederverwendung) über Hash-Raster und R-Baum per
  Bulk-Load statt einer Abfrage je Punkt; `getVertexIndexGeoPos` binär statt linear.
- **Formen:** `makeElementWires` mit Bounding-Box-Vorfilter vor `MakeWire::Add` (gleiches Ergebnis).
- **Profile:** während die Skizze bearbeitet wird (Profile ausgeblendet) erst beim Verlassen neu berechnet; Splitter parallel.
- **Anzeige (mit dem Benutzer abgestimmt):** Kurven fängt die Bildschirmsuche mit demselben Radius wie vorher der
  Strahltest (5 px, beim Zeichnen 12,5 px), bei mehreren gewinnt die nächstliegende; Punkte als geglättete
  GL-Punkte statt Bitmap-Marker (gleiche Größe, Ränder jetzt glatt). Der Lichthof um Linien, Punkte und Maße ist seit
  2026-11-16 ersetzt (wirkte dick, keine Profi-CAD macht das): bei offener Skizze treten Körper zur Hintergrundfarbe
  zurück, Maße und Symbole stehen auf einem Schild wie Creos Maß-Hintergrund (`test_sketch_contrast`).
  Flackern beim Drehen einer Skizze auf einer Körperfläche (2026-11-16): der projizierte Rand lag Linie auf Linie auf den
  Körperkanten, nur tausendstel Millimeter angehoben; aus der Ferne weniger als eine Tiefeneinheit. Alles der Skizze
  (und ihr Raster) hat jetzt einen festen Vorsprung im Tiefenpuffer (Tiefenbereich um 4e-6 verkürzt, ~60 Einheiten);
  Flächen schob ihr Polygon-Offset schon vorher zurück (`test_sketch_depth`).
- **Dabei gefunden:** Absturz, wenn die Anzeige-Ebenen der Skizze während der Bearbeitung neu gebaut werden (Knotenlisten
  zeigten auf gelöschte Knoten), und leere Skizze danach; beides behoben.
- Tests H: `test_big_sketch.py` (800 freie Bögen lösen in < 2 s, Freiheitsgrade, Konflikte und Redundanzen neben freier
  Geometrie, ID-Wiederverwendung). G: `test_sketch_layers.py`; `test_sketch_tools` prüft weiter das Fangen aus Abstand.
- Nachgezogen (2026-11-13, nach Review und mit dem Benutzer abgestimmt):
  - Profile beim Verlassen einer geänderten Skizze im Hintergrund (eigener Thread, Splitter nicht-destruktiv): „Fertig“
    kehrt nach dem Neuberechnen der Skizze zurück (1,6 s statt 7–10 s), die Profile folgen; ein Werkzeug, das sie
    vorher braucht, wartet auf das Ergebnis. Profile, deren Neuberechnen beim Bearbeiten übersprungen wurde, werden als
    offen gespeichert (nach einem Absturz in der Skizze keine veralteten Profile als aktuell).
  - DXF einfügen mit Prüfung: Größe, „Gezeichnet in“ (Zoll, cm, m), Ebenen wählen, Winzlinge (< 0,001 mm) und Doppelte
    entfernen (`DxfCleanup.h`, `tests/dxf_cleanup_check.cpp`, `test_dxf_import`). Dabei drei Fehler in FreeCADs
    DXF-Leser behoben (hängende Python-Ausnahme ohne Draft, vererbte Ebene, Absturz bei Element ohne Ebene).
  - Leistungsgrenzen in den Tests: `test_big_sketch` (10.000 Elemente: Lösen < 1 s, Hinzufügen < 0,3 s, Neuberechnen
    < 6 s), `test_big_sketch_ui` (Mausbewegung < 30 ms, Linie per Klick < 1,5 s; auch in der CI-Auswahl).
  - Tests brechen ab, wenn der Build älter ist als der Code (`tests/build_stale.sh`; `ALLOW_STALE=1` übergeht das).
  - GUI-Tests am echten Bildschirm: `run.sh` lässt auf dem Desktop `spectacle` auf Anfrage fotografieren, Harness
    `screen_shot`, `screen_position`, `screen_region`, `looks_like`; erster Test `test_screen_popup`.
  - Design löschen im Browser legt den eigenen Projektordner samt Versionen in den Papierkorb (wie die Startseite).
  - Absturz-Erfassung: neben jedem Bericht des Crash-Reporters ein lesbarer Stack (`<Bericht>.txt`,
    `backtrace_symbols_fd`), beim nächsten Start ein Glas-Hinweis mit „Bericht zeigen“ (`test_crash_report`, zweimal).
    Ausgewertet: ein echter Absturz vom 12.11. 21:11 (SIGABRT beim Anlegen eines Strings in
    `Selection::getObjectList`, ausgelöst über `FaceDimensions::selectedFace`), mit einem Nachbau des damaligen Stands
    aufgelöst. Muster eines Heap-Schadens, der früher entstand; die Ursache lässt sich aus dem Bericht nicht belegen
    (Kandidat: die am 13.11. behobenen hängenden Knotenlisten der Skizzenanzeige). Gezielt geprüft und sauber:
    verzögerte Lambdas und Signal-Verbindungen im MyCAD-Code halten keine hängenden Zeiger.
  - Weitere Tests am echten Bildschirm: `test_screen_windows` (Menü, Glas-Rückfrage, Einstellungen ohne schwarze Ecken;
    Harness `screen_baseline`/`new_black` mit Selbstprüfung).
- Bleibt: ~0,4 s je neuer Linie in einer Skizze mit 10.000 Elementen (Lösen und Neuaufbau der Anzeige für alle
  Elemente); die Profile selbst brauchen dort weiterhin ~7 s, nur eben im Hintergrund.

---

### 4.4 Phase 11: CAD neu denken (beschlossen 2026-11-16)

Ziel: die beste CAD-Software überhaupt. Nicht vor allem mehr Funktionen, sondern das Bestehende schneller, klarer und
vorausschauender als Fusion. Mit dem Benutzer abgestimmt: zuerst 11.1, 11.2, 11.3, danach der Rest in dieser Reihenfolge,
ein Feature nach dem anderen (je Tests, Hilfe EN/DE, README, Wiki, ein Commit). Status je Punkt hier nachtragen.

| Nr. | Feature | Kern | Status |
|---|---|---|---|
| 11.1 | Maß am Maß eintippen | Das Schild des Maßes wird selbst zum Eingabefeld (kein Fenster „Insert Length“); Enter übernimmt, Esc verwirft, Tab springt zum nächsten Maß der Skizze. Parameter und Formeln wie bisher. | erledigt 2026-11-16: Feld mit R/⌀ und Referenz in einer Zeile, ohne Abdunklung; aus der Constraint-Liste weiter die Karte mit Name (`test_dimension_inline`) |
| 11.2 | Abhängigkeiten sichtbar, bevor es knallt | Maus über einem Timeline-Schritt hebt im Modell und in der Timeline hervor, was daran hängt. Vor dem Löschen zeigt eine Vorschau, was mitgeht oder eine Warnung bekommt (proaktiv statt „Fläche weg“ hinterher). | erledigt 2026-11-16: Hover hebt abhängige Schritte in der Timeline hervor, Tooltip „Wird gebraucht von“; Löschen fragt mit Liste (Körper gehen mit, Skizzen verlieren ihre Fläche, Schritte ihre Eingabe), Abbrechen ist Standard (`test_workflow_sketch`, `test_timeline_ui`). Im Modell keine Hervorhebung: ein Schritt hat dort keine eigene Geometrie, nur der Körper. Seit 2026-11-17 auch beim Löschen eines ganzen Körpers: Kopien, Kombinieren mit ihm als einzigem Werkzeug, Skizzen und Schritte anderer Körper auf seinen Flächen (`test_delete_body_impact`) |
| 11.3 | Druckbar machen mit einem Klick | Die Druckansicht repariert, was sie findet: Überhang → 45°-Fase, Bohrung von der Seite → Tropfenform, zu dünne Wand → Mindestwand. Als Vorschläge im Fehlermodell (Idee 6), einzeln bestätigen. | erledigt 2026-11-16: Legende der Druckansicht „Druckbar machen“ mit Ausführen je Vorschlag und „Alle ausführen“ (eine Transaktion): Bohrung quer → Tropfenform (`Teardrop`), Rundung mit überhängenden Unterkanten → dort Fase statt Rundung (`PrintChamfer`), Schale/dünne Extrusion → Mindestwand. Allgemeine Überhänge ohne Rundung bleiben ein Hinweis (keine Kante, die man sicher fasen kann). Dabei behoben: Bohrungen galten fälschlich als dünne Wand (`test_print_fixes`, `test_print_fixes_ui`, `test_print`) |
| 11.4 | Messen ohne Werkzeug | Zwei gewählte Elemente zeigen sofort Abstand/Winkel/Durchmesser klein daneben; Klick darauf macht ein Maß oder einen Parameter. | erledigt 2026-11-17: Glas-Karte unter der Mitte der kürzesten Verbindung: Abstand, bei berührenden Elementen nur der Winkel, Kreis/Zylinder allein der Durchmesser; Klick öffnet die Parameter mit dem Wert, Name + Enter legt an. Nicht bei offenem Werkzeug oder in der Skizze (dort gibt es das Maß-Werkzeug). Das Messen-Panel rechnet Abstand/Winkel jetzt mit derselben Funktion; Kante zu Fläche ist dort jetzt der Winkel zur Fläche statt zu ihrer Normalen (`test_quick_measure`, `test_quick_measure_ui`) |
| 11.5 | Bohrung per Klick zu Ende denken | Fangen auf Flächenmitte und Kantenmitten, Maße zu den zwei nächsten Kanten automatisch (heute `ponytail`), mehrere Klicks mit gleichem Randabstand werden ein Muster. | erledigt 2026-11-17: Klick fängt auf Kreismitten (deckungsgleich) und auf die Mitte der Fläche quer zu jeder Kante (12 px), sonst 0,5-mm-Raster; zwei Maße zu den nächsten nicht parallelen Kanten, Punkt voll bestimmt (`test_hole_snap`). Dabei behoben: die nächste Bohrung ohne Auswahl nahm die verborgene Skizze der letzten statt auf einen Klick zu warten. Ergänzt 2026-11-17: weitere Klicks bei offenem Dialog machen weitere Bohrungen derselben Art; gleicher Randabstand wie eine frühere rastet ein und wird an deren Maß gebunden (`Constraints.RowN`), die Reihe bewegt sich gemeinsam. Damit erledigt |
| 11.6 | „Was fehlt noch?“ in der Skizze | Je Element sichtbar, welche Freiheit fehlt; ein Klick schlägt Maße nach Absicht vor (Symmetrie, Bezug zum Ursprung). | erledigt 2026-11-17: Zeile in der Sketch Palette „4 Maße fehlen“ / „Voll bestimmt“, ein Klick ergänzt nach Absicht (mittig um den Ursprung → symmetrisch, dann Längen/Durchmesser/Radien, dann Abstand zum Ursprung, Linien waagrecht/senkrecht/Winkel); jedes Maß bleibt nur, wenn es einen Freiheitsgrad nimmt, Hilfslinien bleiben frei; eine Transaktion. „Zeigen, was sich bewegen kann“ wählt das Freie (`test_complete_dimensions`, `test_sketch_complete_ui`). Pfeile je Element nicht gebaut: Auswahl + Zähler zeigen es schon |
| 11.7 | Konfigurationen aus der Parameter-Notiz | Spalten (S/M/L …) in der Notiz schalten das Teil live um (baut auf Idee 3 und 7). | erledigt 2026-11-17: Kopfzeile `Größe: S \| M \| L`, Werte je Spalte mit `\|`, Auswahl `Größe = M` (ohne: erste); je Zeile gilt die nächste Kopfzeile darüber. Spalten als Knöpfe oben in der Notiz, ein Klick schaltet um. Maß am Modell ändert nur die aktive Spalte. ⚠ bei falscher Spaltenzahl/unbekannter Auswahl. Strg+Z dreht wie bei allen Notizen den Text nicht zurück (Note::onBeforeChange), zurück per Knopf (`note_parameters_check`, `test_note_params`, `test_note_config_ui`) |
| 11.8 | Werkzeuge über Komponentengrenzen | Cut/Bohrung durch Körper anderer Komponenten (globale Links + Transformationen, `ponytail` in `addFeature`). | erledigt 2026-11-17: ein Cut (Extrude, Bohrung, alles über `applyTool`) bringt sein Werkzeug je Körper in dessen Komponente; der automatische Cut nimmt Körper anderer Komponenten mit, sobald er an der eigenen Komponente Cut ist (ein neues Teil, das nur fremde Komponenten überlappt, bleibt eigener Körper, `test_joint`). Komponente bewegt → Schritte über Grenzen rechnen neu (AppDesign-Hook). `test_cross_component`, `test_cross_component_ui` |
| 11.9 | Foto wird Skizze | Foto auf Rasterpapier/Kalibrierkarte, Kontur maßstabsgetreu als Skizze (Ersatzteile nachbauen). | erledigt 2026-11-17 (ohne Kalibrierkarte): Einfügen nimmt auch PNG/JPG (und Strg+K „Foto zu Skizze“): Otsu-Schwelle, größte Fläche, die den Bildrand nicht berührt, Umriss und Löcher (marching squares), Douglas-Peucker 1,5 px; Maßstab aus der eingegebenen Breite. `PhotoContour.h` ohne FreeCAD geprüft (`photo_contour_check`), `test_photo_sketch`. Kreise als Kreise (Kreis-Fit, ≤ 1,5 px Abweichung) und Maßstab über Rasterpapier (Periode der Rasterlinien per Autokorrelation, über viele Kästchen verfeinert; nur die Kästchengröße wird gefragt) seit 2026-11-17. Seit 2026-11-17 auch schräge Fotos: liegt das Teil auf einem ganzen A4-Blatt (alle vier Ecken im Bild, dunklerer Tisch), findet MyCAD die Ecken, entzerrt per Homographie und kennt den Maßstab vom Blatt, ganz ohne Eingabe (schräges Testfoto: 60,4 × 40,4 mm statt 60 × 40, Loch r 9,95 statt 10). Grenzen (`ponytail`): Ecken als äußerste Punkte der Diagonalen (bis ~35° Drehung), nur A4; Raster- und glattes Papier weiter nur gerade von oben |
| 11.10 | Absicht statt Befehl | Strg+K versteht Sätze wie „4 Löcher M3 in die Ecken, 5 mm vom Rand“, zeigt eine Vorschau, Enter übernimmt (Grundlage: Handschrift-Lesen). | erledigt 2026-11-17 (erster Satz): Strg+K versteht „N Löcher M3/Ø3,4 in die Ecken, 5 mm vom Rand“ (DE/EN, Dezimalkomma, ohne Abstand 2× Nenndurchmesser) als ersten Treffer; Enter öffnet die Bohrung mit Vorschau auf der gewählten Fläche bzw. oben auf dem Körper, ISO-Durchgangsloch durch alles, Randabstände als Reihe gebunden. Parser `CommandSearch::intent` ohne FreeCAD geprüft (`command_search_check`), `test_intent`. Seit 2026-11-17 auch Rundung und Fase: „Kanten 2 mm abrunden“ / „fillet R2“ (gewählte Kanten), „alle Kanten 1 mm fasen“ (jede Kante des Körpers). Seit 2026-11-17 auch Bohrmuster: Lochkreis („6 Löcher M4 auf Lochkreis 40“ / „6 holes M4 on a 40 mm circle“, Hilfskreis mit Durchmesser) und Reihe („5 Löcher M3 in einer Reihe, 10 mm Abstand“ / „… in a row, 10 mm apart“, ohne Abstand gleichmäßig); jeder Satz DE und EN geprüft |
| 11.11 | Bezüge, die sich selbst prüfen | Jede unsichere geometrische Zuordnung wird angezeigt und per Klick repariert (systematisch statt je Fall). | erledigt 2026-11-17: `Design::referenceIssues` sammelt an einer Stelle Warnungen der Schritte (Profil weg, Skizze ohne Fläche, Kanten nach Lage wiedergefunden) und jeden Verweis, den FreeCAD als verloren markiert (`?`), in jeder Link-Eigenschaft jedes Objekts. Strg+K oder Menü eines Schritts mit Warnung → Bezüge prüfen (kein eigener Knopf: die Werkzeugleiste ist bei 1500 px voll, ein Knopf mehr bricht sie in drei Zeilen, `test_glass`): je Zeile Zeigen (Schritt + betroffene Elemente), Bearbeiten (neu wählen), bei Vermutungen Stimmt so (`test_reference_issues`, `test_references_ui`) |

Kleinigkeiten aus dem Check vom 16.11.: ~~Zeittests an der Maschinengeschwindigkeit kalibrieren~~ (erledigt 2026-11-17:
`harness.slowness()` misst eine feste Arbeit und vergrößert die Grenzen um bis zu 4×; in der CI 31–40 ms bei 30 ms
Grenze, unter lokaler Last Faktor 3,4); ~~Körper treten im Phong-Modus nicht zurück~~ (erledigt 2026-11-17: schlichter Shader nur bei offener Skizze, `test_sketch_contrast`); ~~`install.sh` auch mit
Docker statt Podman~~ (erledigt 2026-11-17: `ENGINE=docker`, ohne Podman von selbst; Docker läuft als Benutzer mit
seinen Gruppen; 2026-11-17 echt geprüft in Ubuntu 26.04 unter WSL2 mit docker.io: frischer Klon → Build → Start über Wayland mit GPU (d3d12). Dabei behoben: fehlende Untermodule holt das Skript selbst, `/dev/dri` nur wenn vorhanden (WSL: `/dev/dxg` + `/usr/lib/wsl`), Docker bekommt `/etc/passwd`/`/etc/group` (sonst „Getting HOME path from system failed“)).

---

### 4.5 Aufräumliste (beschlossen 2026-11-17)

Alles, was nach Phase 11 noch im Plan oder als `ponytail` im Code stand, mit dem Benutzer durchgegangen. Reihenfolge:
A, dann B (5, 6, 4, 9, die übrigen), dann F26, dann C und E; D (Fotos) erst mit echten Fotos des Benutzers. Je Punkt:
Tests, Hilfe/README/Wiki wo sichtbar, Status hier, ein Commit.

| Nr. | Punkt | Status |
|---|---|---|
| A1–A3 | Veraltete Notizen: PLAN zur Bohrung per Klick, Kommentar zu `addFeature` (Komponenten), `fadeBodies` (Phong) | erledigt 2026-11-17 |
| B5 | Löschen eines ganzen Körpers ohne Vorschau | erledigt 2026-11-17 (`test_delete_body_impact`) |
| B6 | Ausrichtung beim Platzieren (Commands.cpp, `ponytail` „folgt späteren Änderungen nicht“) und Abstand bei Ebenen („bleibt stehen, wenn sich die Flächen verschieben“): einmal berechnet | erledigt 2026-11-17: Mittelebene ist ein eigener Typ `Design::Midplane` (Lage aus beiden Flächen, rechnet neu, wenn eine sich bewegt); Ausrichten merkt sich beide Bezüge (`AlignFrom`/`AlignTo`) und richtet bei jeder Neuberechnung neu aus, fehlt einer, bleibt die letzte Lage mit Warnung (`test_midplane`, `test_align_follows`). Bestehende Dateien rechnen wie bisher |
| B4 | Geometrischer statt topologischer Abgleich: Skizze, die ihre Fläche verliert (nächste Fläche über den Schwerpunkt), Teilung in 3+ Teile (Teile rücken auf), Wiederfinden nach Lage bei zwei deckungsgleichen Elementen | erledigt 2026-11-18: `elementName` entscheidet bei mehreren Treffern über Identität, dann Normale bzw. Laufrichtung; `faceBefore` nimmt die Fläche mit der größten Überdeckung (Mitte eines Rahmens liegt im Loch); Teilung merkt sich gelöschte Teile (`Dropped`), die übrigen rücken nicht auf und das letzte bekommt kein fremdes Teil mehr (`test_matching`) |
| B9 | Aussehen je Fläche: nur die Farbe wechselt, Glanz/Metall/Lack kommen von der ersten Fläche | zurückgestellt 2026-11-18: FreeCAD füllt alle Materialwerte je Fläche, aber Coin wechselt bei PER_PART nur Farbe und Transparenz. Echte Abhilfe = eigene Zeichengruppen je Material im SoBrepFaceSet samt Umrechnung von Auswahl/Vorauswahl (Flächen-Index); rein optisch, Risiko für die Auswahl. Erst wenn es im Alltag stört |
| B7 | Gewinde ohne Auslauf und Fase an den Flächenenden | erledigt 2026-11-18 (Fase): Außengewinde mit 45°-Fase bis zum Kern an freien Enden, nicht an einem Absatz (Probe hinter der Stirn); neue Gewinde aus der Oberfläche mit Fase, alte Dateien unverändert (`test_thread_chamfer`). Auslauf (auslaufender Gang) bewusst nicht: andere Gewindegeometrie |
| B8 | Rippe/Steg nur aus geraden Linien | erledigt 2026-11-18 (Steg): Steg auch aus Bögen, Splines und geschlossenen Kurven (Grundfläche = Kurve um die halbe Dicke nach beiden Seiten versetzt, Kreis = Ringwand auf dem Boden); offene Kurven brauchen an beiden Enden eine Wand (`test_web_curved`). Rippe in der Skizzenebene bleibt bei geraden Linien (Versatz bis zum Körper überschlägt sich innen am Bogen) |
| B10 | Aussehen „Standard“ an Farbe/Textur erkannt: Gleichaussehendes wird mit umgefärbt | erledigt 2026-11-18: ein im Aussehen-Panel gewählter Look ist am Körper markiert (`AppearanceChosen`) und bleibt beim Wechsel des Körper-Materials, auch wenn er gleich aussieht; einzeln gefärbte Flächen bleiben, die übrigen Flächen folgen (`test_material`). Ältere Dateien und Skripte ohne Markierung: wie bisher am Look erkannt |
| B11 | Scribble: Achter-Umrisse füllen nur Teilbereiche; keine Ellipsen, Dreiecke, Bögen; Aufräumen trifft auch kleine Zeichnungen; Zeichnungen werden als Text gelesen | erledigt 2026-11-18: Füllen nach Umlaufzahl (Acht, doppelt umfahren ganz gefüllt); Halten erkennt Bogen (neue Strichart, in der Skizze ein Kreisbogen), Ellipse (auch gedreht) und Dreieck (`scribble_shapes_check`, `test_scribble_shapes`); gelesene Zeilen ab 3 Zeichen zählen nur als Schrift, wenn das Modell sicher genug ist (≥ 0,6) und die Zeile breiter als hoch ist, das gilt fürs Suchen, Maße, Rotstift und Aufräumen (`scribble_read_check`). Grenze: kleine Zeichnungen, die als 1–2 Zeichen gelesen werden, bleiben Text (eine Ziffer ist ein Maß) |
| F26 | Wackeliger Test `test_sketch_fillet_radius` (unter Last rot, allein grün): Ursache klären | erledigt 2026-11-18: Testfehler, kein MyCAD-Fehler. Der Klick öffnet den Radius-Dialog über die Ereignisschleife; unter Last kamen die Tasten vor dem Dialog an, die Rundung behielt ihren Vorschlag (0,707). Der Test wartet jetzt auf den Dialog und auf sein Schließen (fünf Kopien parallel unter Last grün) |
| F27 | Testumgebung wartet pauschal 0,1 s statt die Zeichenzeit zu messen | bleibt so (2026-11-18): gilt nur beim Aufnehmen der Hilfe-Clips, nicht für Testergebnisse; genaues Messen hieße die Zeichen-Ereignisse der 3D-Ansicht aus Python umzuleiten (Risiko für alle Tests) |
| C12 | Große Skizzen: Löser baut je Änderung die ganze Skizze neu auf (inkrementeller Löser = großer Umbau) | zurückgestellt 2026-11-18 mit Messung: nach den Optimierungen vom 17.11. (Bounding-Box-Cache, keine Diagnose-Threads für kleine Blöcke, keine zweite Diagnose bei Auto-Bedingung) 0,50 s statt 0,70 s je neuer Linie in einer Skizze mit 10.000 Elementen; der Rest ist `setUpSketch` (Aufbau des ganzen Gleichungssystems). Ein inkrementeller Löser wäre ein Umbau von planegcs; erst, wenn Skizzen dieser Größe im Alltag vorkommen |
| C13 | Baugruppen: jeder Joint löst die ganze Gruppe neu; Kollision prüft jedes Paar | teilweise 2026-11-18: die Lösung einer geschlossenen Kette wird für gleiche Eingaben (feste Teile, Joints) wiederverwendet, statt dass jeder Joint der Gruppe dasselbe löst (n → 1); Kollision rechnet Lage und Hüllquader je Körper einmal statt je Paar. Bleibt: Paare n × m mit Schnittmenge, wo sich Hüllquader überlappen (für einige hundert Körper genug) (`test_joints`) |
| C14 | Druckansicht: Wanddicke ab 50.000 Dreiecken nur stichprobenhaft | erledigt 2026-11-18: Wanddicke prüft jedes Dreieck bis 400 000 (statt 50 000), Strahlen parallel über alle Kerne, je Faden ein eigener Schnitt-Rechner (`test_print`, `test_print_ui`) |
| C15 | Versionen als ganze Dateikopien (Platz bei großen Designs) | bewusst so (2026-11-18): Platz = Dateigröße × behaltene Versionen (alle der letzten 24 h, je Stunde eine Woche lang, danach je Tag; neue Version nur bei echter Änderung). Bei 1–5 MB je Design bleibt das unter 1 GB. Eine Ablage nur der Unterschiede nähme den Versionen die Eigenschaft, normale `.mycad`-Dateien zu sein, die man öffnen, vergleichen und zurückholen kann; erst bei Designs von 50 MB und mehr neu abwägen |
| E20 | Bohrung per Klick: festes 0,5-mm-Raster unabhängig vom Zoom; Maßstab fürs Fangen nur in einer Richtung | erledigt 2026-11-18: Raster je Kante nach Zoom (0,1/0,2/0,5/1/2/5/10 mm, ein Schritt mindestens 6 px); der Maßstab der Ansicht gilt je Richtung (schräg gesehen kürzer), fürs Fangen wie fürs Raster (`test_hole_snap`) |
| E21 | Messkarte und Flächen-Maße folgen der Kamera per Timer statt per Ereignis | erledigt 2026-11-18: `CameraFollow` (Coin-Sensor auf der Kamera, neu angehängt bei Wechsel Perspektive/Orthografisch, Größenänderung der Ansicht) für beide Karten, Bild für Bild statt im 50-ms-Takt (`test_quick_measure_ui`: Karte folgt nach Drehen). Ob ein Werkzeug aufging, prüft die Messkarte weiter ruhig im 250-ms-Takt: FreeCAD meldet das nicht |
| E22 | Befehle ohne eigenes MyCAD-Symbol zeigen ein ausgegrautes FreeCAD-Symbol | erledigt 2026-11-18: gemessen, welche Befehle in Leisten, Menüs und Strg+K ohne eigenes Bild erscheinen; neu gezeichnet die sieben Ansichten (verdeckte Seiten: kleiner Würfel, Fläche abgesetzt), Skizze ansehen/verlassen, Sperren, Winkel, Radius, Durchmesser, Horizontal/Vertikal; Körper, Löschen, Speichern unter, neue Skizze, Raster, Fangen, Schnitt und die Maß-Varianten zeigen ein vorhandenes passendes Bild. Selten genutzte Sketcher-Befehle (B-Spline-Anzeige, Auswahl-Hilfen, Kopieren) bleiben grau |
| E23 | Scribble-Wert 0,25 ist kein MyStyle-Token | erledigt 2026-11-18: Token `opacity.markerDark` in MyStyle (Commit 76abda7, Plattform-Dateien neu gebaut), in MyCAD `Token::OpacityMarkerDark` |
| E24 | Touchpad-Gesten: feste Schwellen; unter manchen Compositors (Sway) dreht 3-Finger-Wischen doppelt | erledigt 2026-11-18 (Sway): selbst gelesenes 3-Finger-Wischen trägt ein eigenes Gerät; sobald es ankommt, verwirft der Trackpad-Filter 3-Finger-Gesten anderer Herkunft, das Doppel dreht nicht mit (`test_gestures`). Schwellen (8 % Spreizen, 12 px Weg) bleiben: an echten Gesten gemessen, ohne Touchpad hier nicht neu einzustellen |
| E25 | Kleinkram: Materialien ohne Zuordnung (Messing, Kupfer, Gummi, Stein, Lacke); Normgrößen außerhalb der Tabellen geschätzt; feste Werte für Einschmelzmuttern; Holztextur feiner als echt | erledigt 2026-11-18: Messing (Copper-443) und Kupfer aus der FreeCAD-Bibliothek, eigene Dichte-Karten für Gummi, Silikon, Granit, Marmor, Keramik (`Standard/Elastomer`, `Standard/Stone`); Lacke und Pulverlack bleiben bewusst ohne Werkstoff (`test_physical`). Durchgangsbohrung für Größen, die ISO 273 nicht nennt (M9, M11 …): Spiel zwischen den Nachbarn verteilt (`test_hole`). Bleibt so: Einschmelzmuttern mit Ruthex-Werten (üblich im 3D-Druck, andere Hersteller per Hand); Holzmaserung bis 3× feiner als echt, echte Größe bräuchte 4K-Scans (App 4× schwerer), ein Ausschnitt kachelt nicht nahtlos |
| D16–D19 | Foto zu Skizze: Blattecken nur bis ~35° Drehung, nur A4; Raster/glattes Papier nur gerade von oben; Bild auf 1000 px verkleinert; nie mit echten Handyfotos getestet | zurückgestellt, bis echte Fotos da sind |
| F28 | Echter Rechner (CachyOS, Podman, echte GPU) nur durch Nutzung abgedeckt; Tests laufen mit Software-Rendering | Hinweis |
| F29 | Ubuntu 26.04 in WSL bleibt für künftige Tests (`install.sh` mit Docker, Start über WSLg); Benutzer `tester`, Klon unter `~/MyCAD`, `docker.io` | so beschlossen |

---

### 4.6 Phase 12: Das Fusion für Linux (beschlossen 2026-11-19)

Grundlage: `docs/ANALYSE.md` (Standort, Markt 2026, Wechselgründe, Ideen). Mit dem Benutzer abgestimmt: alles
übernehmen. Zuerst die README neu (Botschaft), dann eine Anleitung für Flathub, danach die Pakete in sinnvoller
Reihenfolge, je eins nach dem anderen (Tests, Hilfe EN/DE, README, ein Commit). Status je Punkt hier nachtragen.

**Botschaft:** „Das Fusion für Linux. Lokal, ohne Abo, gemacht für den 3D-Druck.“ Zielgruppe: Maker und Konstrukteure
auf Linux, die für 3D-Druck, Laser und CNC entwerfen; dazu kleine Werkstätten, die an die Grenzen der
Fusion-Personal-Lizenz stoßen. Nicht: Teams mit PDM, CAM, tausende Teile.

**Änderungen an der Vision (1.):** Zeichnung kommt als Werkstattblatt ohne eigene Werkbank (12.5); Plattform jedes
Linux, nicht nur CachyOS (12.6); Mesh-Import (12.1). Weiter bewusst nicht: CAM, Flächen/T-Splines, Blech,
Rendering-Workspace, Simulation, Cloud-Zusammenarbeit, Windows/macOS.

| Nr. | Paket | Kern | Aufwand | Status |
|---|---|---|---|---|
| 12.0 | README neu | Botschaft vorn, Wechselgründe, ehrlich was fehlt; Funktionen nach Nutzen statt nach Menü | S | erledigt 2026-11-19: Kopf „Fusion-style CAD. Native on Linux. Local. No subscription. Made for 3D printing.“ (Marke Fusion nur beschreibend), „Why MyCAD.“ mit fünf Wechselgründen, Abschnitte nach Nutzen (Druck, Versionen, Hilfe vorn; Liquid Glass hinten), „Coming next.“ ehrlich als geplant, Plattform/Import/Download ehrlich (AppImage nur Arch); Wiki-Startseite gleich |
| 12.0b | Anleitung Flathub | `docs/FLATHUB.md`: Manifest, App-ID, Metainfo, Sandbox (Wayland, GPU, Tablett, Slicer), Abhängigkeiten aus den Quellen, Einreichen, Pflege | S | erledigt 2026-11-19: App-ID `io.github.HanreichC.MyCAD` (com.github nimmt Flathub nicht mehr), KDE-Runtime + PySide-BaseApp (prüfen), Module wie im Dockerfile, Sandbox-Änderungen (Projektordner in Dokumente, Slicer über OpenURI statt Host-Start, Tablett-Hinweis statt pkexec, `--device=input`), Linter, Einreichen über `new-pr`, Verifizieren, Pflege; Arbeitsliste für 12.6 in Kapitel 9 |
| 12.1 | Mesh-Brücke | Stufe 1: STL/3MF/OBJ als Referenz öffnen (halbtransparent, fangen, messen, Skizze auf Mesh-Ebene). Stufe 2: Ebenen, Zylinder, Kegel erkennen (RANSAC) und als Features übernehmen. Stufe 3 (Forschung): einfache Meshes werden Körper | L | erledigt 2026-11-20 (Stufe 1 und 2 für Ebenen und Bohrungen): Einfügen nimmt STL, 3MF, OBJ (`DesignMesh.py`). Statt einer halbtransparenten Referenz wird das Mesh gleich ein Körper (Design::Import wie STEP): am Mesh werden gleiche Ebenen zu einer Fläche mit Rand-Polygon, volle, nach innen gewölbte Zylinder (eigene Erkennung: Achse aus den Normalen, Kreis-Fit, voller Umfang, beide Enden an je einer Ebene) zu echten Zylindern mit Kreisen als Rand; erst dann vernäht OCCT die wenigen Flächen. Bohrplatte mit 24 Löchern: 100 000 Dreiecke in 0,8 s (vorher über OCCT-removeSplitter: 30 000 in 145 s). FreeCADs getSegmentsOfType("Cylinder") war unbrauchbar (fand nichts oder hielt Zapfen für Bohrungen). Zapfen, Rundungen, Kegel, Freiform bleiben Dreiecke; Grenzen 200 000 Dreiecke und 40 000 einzeln bleibende (Freiform vernäht OCCT mit rund 0,45 ms je Dreieck), darüber und bei offenen Meshes eine Meldung mit Lösung. Offen: Zapfen und Kegel (Senkungen) als echte Flächen, Vereinfachen großer Freiform-Meshes, Stufe 3. Tests: tests/design/test_mesh.py, tests/gui/test_mesh_insert.py |
| 12.2 | Kontext-Leiste | Glas-Kapsel an der Auswahl mit 4–6 passenden Werkzeugen + „Mehr…“ (Strg+K gefiltert); auf dem Grafiktablett als Radialmenü auf einer Stift-Taste | M | erledigt 2026-11-19 (Leiste): `ContextBar` in Design/Gui/Commands.cpp (wie die Messkarte: Glas-Kapsel in der Szene, folgt der Kamera): Profil → Extrude, Revolve, Sweep, Loft; ebene Fläche → Press Pull, Skizze, Bohrung, Shell, Aussehen; runde Fläche → Press Pull, Gewinde, Passung, Aussehen; Kante → Rundung, Fase; Körper → Bewegen, Spiegeln, Muster, Shell, Aussehen (zwei Körper: Kombinieren vorn); Ebene → Skizze, versetzte Ebene; Lupe am Ende. Über dem angeklickten Punkt, ohne Platz darunter, nie darauf (sonst trifft der zweite Klick eines Doppelklicks die Leiste; gefunden mit `test_face_dims`). Aus bei offenem Werkzeug, in Skizze und Scribble; Einstellung „Werkzeuge an der Auswahl“. Symbole wie die Werkzeugleiste (`Shell::iconOf`). `test_context_bar`, CI-Auswahl grün. Radialmenü auf der Stift-Taste → 12.12 |
| 12.3 | Werkzeugleiste als Kategorien | eine Zeile: Kategorien als Knöpfe (Skizze, Erzeugen, Ändern, Konstruieren, Baugruppe, Prüfen, Drucken) + die häufigsten Werkzeuge direkt; Klick öffnet Glas-Popover mit Raster und Namen; Kategorie „Drucken“ bündelt Druckansicht, Druckbar machen, Druckrichtung, Kalibrierung, Teilen, Slicer | M | erledigt 2026-11-19: wie Fusion, eine Zeile mit acht Gruppen (Datei, Erstellen, Ändern, Konstruieren, Zusammenfügen, Prüfen, Drucken, Werkzeuge); jede zeigt ihre häufigsten Werkzeuge (Version sichern, Rückgängig, Wiederholen · Skizze, Extrude, Bohrung · Press Pull, Rundung · Versetzte Ebene · Komponente · Messen · Druckansicht · Suche), die Überschrift darunter ist ein Knopf „ERSTELLEN ⌄“ und öffnet ein Text-Glas-Popover mit allen Werkzeugen der Gruppe im Raster mit Namen (`categoryTools`, `showCategory` in Shell/Shell.cpp); Klick startet und schließt, zweiter Klick, Klick daneben oder Esc schließen. „Drucken“ bündelt Druckansicht, Unterseite, Passung, Export, Slicer. Einstellung Darstellung › Werkzeugleiste: Kompakt (Standard) | Alle Werkzeuge (`MyCAD/ToolbarFull`, schaltet sofort um). Eine Reihe ab 1600 px Fensterbreite mit offener Seitenleiste, schmaler bricht sie wie bisher um. Hilfe-Schritte nennen den Weg über die Überschrift. Test: tests/gui/test_toolbar_categories.py (Harness zeigt für alle anderen Tests alle Werkzeuge) |
| 12.4 | Druckerprofil und Kalibrierung | Testteil (Bolzen/Löcher in 0,05-mm-Stufen, Gewindeprobe, Überhangtreppe, Brücke); anklicken, was passt; Profil (Spiel je Passungsart, Lochschrumpf, Überhanggrenze, kleinste Wand, Bettgröße) gilt in Passung, Bohrung, Gewinde, Einschmelzmutter, Druckansicht | M | erledigt 2026-11-19 (Kern): Befehl „Printer Test“ (Kategorie Drucken; auch Einstellungen › 3D-Druck › Testteil anlegen) legt ein neues Design an: Passungsplatte mit acht Löchern (6 mm + 0,05 … 0,40 mm Spiel je Seite, eingravierte Nummern, ohne Schrift eine Kerbe an Loch 1), Stift 6 mm, Grenzen-Platte mit Überhängen 30 … 70° und Wänden 0,4 … 1,2 mm, dazu eine Notiz mit den Schritten (`DesignCalibrate.py`). Neue Karte Einstellungen › 3D-Druck: „Stift gleitet in Loch 1–8“ setzt Spiel eng/normal/locker (Loch − 0,1 / Loch / Loch + 0,1; Loch 4 = alte Vorgaben), „Letzter sauberer Überhang“ und „Dünnste ganze Wand“ setzen die Grenzen der Druckansicht; die Felder darunter folgen sofort. Gilt in Passung, druckbaren Gewinden, Druckansicht, „Druckbar machen“. Bewusst noch nicht: Gewindeprobe, Brücke, Lochschrumpf, Bettgröße (kommt mit 12.8), Bohrung/Schraube hier bleiben bei ISO-Durchgangsmaßen. Tests: tests/design/test_calibrate.py, tests/gui/test_printer_profile.py |
| 12.5 | Werkstattblatt | ein Knopf: Ansichten (drei Seiten + Iso, Schnitt durch Bohrungen), Bohrungs-/Passungs-/Gewindetabelle, Hauptmaße aus Skizzen, Schriftfeld aus dem Design; PDF und DXF; ändern übers Modell | L | erledigt 2026-12-01: „Workshop Sheet“ (DATEI, Strg+K „Zeichnung“, „pdf“) in `DesignSheet.py`: ein Blatt je Körper (Auswahl, sonst alle sichtbaren ohne Normteile und Schrauben von „Schraube hier“). Vorder-, Drauf-, Seitenansicht nach Methode 1 über OCCT-HLR mit verdeckten Kanten (gestrichelt), Isometrie, Hauptmaße (Breite, Höhe, Tiefe), Mittellinien. Bohrungen geometrisch (koaxiale innere Zylinder und Kegel = eine Bohrung mit Senkung; Viertelzylinder von Rundungen zählen nicht), beschriftet aus Bohrung (Norm, Gewinde, Senkung), Schraube hier (oben Durchgang, unten Gewinde/Einschmelzmutter/Mutterfalle), Gewinde (auch Außengewinde) und Passung (H7 an der Bohrung, g6 an der Welle, mit Spiel); Kennung A1, A2 … je gleicher Bohrung, Lage ab der Ecke unten links der Ansicht, in der sie rund ist. A4 oder A3 mit größtem Normmaßstab; zu viele Bohrungen → zweites Blatt. Schriftfeld: Name, Werkstoff, Masse, Maßstab, Methode 1, ISO 2768-m, Datum, letzte benannte Version. Eigener PDF-Schreiber (Helvetica, WinAnsi) und DXF R12 (Ebenen, Linientypen, %%c), ohne Abhängigkeit, auch ohne Oberfläche. Bewusst nicht: Schnittansicht (verdeckte Kanten zeigen die Tiefen), Bemaßung jeder Kante (Lage steht in der Tabelle). Fuzzer prüft am Ende jedes Laufs, dass ein Blatt entsteht (`output_problems`), und hat einen Bohrungs-Schritt; dabei gefunden und behoben: Absturz in `elementHint` bei einem Element der Geschichte, das im Körper fehlt (Seed 46, jetzt in `REGRESSIONS`). Tests: tests/design/test_sheet.py (21), tests/gui/test_workshop_sheet_ui.py, test_fuzz |
| 12.6 | Flathub | Flatpak bauen und einreichen (nach 12.0b), „läuft auf jedem Linux“ | M | teilweise 2026-11-20: Schritte 1 und 2 aus docs/FLATHUB.md § 9 erledigt (Desktop-Datei, Symbol, Metainfo, MIME unter `io.github.HanreichC.MyCAD` in src/XDGData, auch für install.sh und AppImage; Wayland-App-ID; Drucken über das OpenURI-Portal und Tablett-Hinweis im Flatpak; Validatoren grün). Dazu Manifest flatpak/io.github.HanreichC.MyCAD.yml, flatpak/submission.sh und die Action Flatpak (von Hand, bei Tags). Offen: erster grüner Bau, von Hand testen, Einreichen durch Christopher (docs/FLATHUB.md § 6) |
| 12.7 | Normteile und Zweck-Werkzeuge | Schrauben, Muttern, Scheiben, Einschmelzmuttern, Lager, Magnete, Alu-Profile als echte Körper („Schraube hier“ setzt die Schraube ein, Stückliste); Zahnrad (Evolvente), Feder, Scharnier (auch Print-in-Place), Schnapphaken, Gehäuse mit Deckel; eigene Teile-Bibliothek aus früheren Designs | M | teilweise 2026-11-20 (12.7a): Zahnrad (12.7b): Typ „Spur Gear“ (Befehl „Gear“) mit Modul, Zähnen, Eingriffswinkel, Bohrung, Drehung; Evolventen-Flanken als glatte Kurven, Kopf und Fuß als Kreisbögen; zwei Räder im Abstand m·(z1+z2)/2 kämmen ohne Überlappung (Test). Normteile als weitere Grundkörper-Typen von Design::Primitive (Befehl „Standard Part“, Panel wie Quader): Zylinder-, Senk- und Linsenkopfschraube (ISO 4762, 10642, 7380, mit Innensechskant, ohne Gewinde), Sechskantmutter ISO 4032, Scheibe ISO 7089, Einschmelzmutter, Kugellager 623–6200, Scheiben- und Quadermagnet, Alu-Profil 2020/2040/3030 (Nut B). „Parts List“ zählt Normteile und kopiert sie als Tabelle (Design.partName). Scharnier und Schnapphaken (12.7c): „Hinge“ druckt in einem Stück (zwei freie Hälften, Spiel aus dem Druckerprofil „locker“), „Snap Hook“ warnt über 2,5 % Dehnung am Fuß und schlägt die Länge vor, die hält. „Screw Here“ setzt die Schraube mit ein (2026-11-23: dritter Körper „Screw“ des Befestigungs-Schritts, Geometrie aus screwSolid wie Standard Part, Kopf auf dem Grund der Senkung; zieht mit Größe, Art, Länge; Stückliste zählt Schraube, Mutter, Einschmelzmutter; tests/design/test_purpose.py). Gehäuse mit Deckel: Vorlagen Box mit Deckel und Platinengehäuse (12.11). Zahnrad mit Profilverschiebung und Spiel (2026-11-23: ProfileShift x, Backlash am Teilkreis; neue Räder nehmen das normale Spiel aus dem Druckerprofil; tests/design/test_standard_parts.py). Eigene Teile-Bibliothek (2026-11-23): Einfügen nimmt frühere Designs (.mycad/.FCStd); ihre sichtbaren Körper kommen mit Namen als Teile herein (je Volumen ein Körper), das andere Design wird unsichtbar geöffnet und wieder geschlossen (DesignExport.design_bodies; tests/gui/test_part_library.py). passende Aussparung zum Schnapphaken (erledigt 2026-11-23: „Snap Recess“ legt ein Fenster vom Typ „Snap Hook Recess“ an, Maße und Lage per Ausdruck am Haken, Unterkante an der Halteseite der Nase, rundum Spiel, Ausschneiden im Teil über der Nase; tests/design/test_standard_parts.py, tests/gui/test_snap_recess.py); Muster/Spiegeln in der Stückliste mitzählen (erledigt 2026-11-23: Design.partsList zählt Körper-Kopien aus Muster und Spiegeln rekursiv; Feature-Muster eingefügter Normteile zählen einfach). Tests: tests/design/test_standard_parts.py, tests/gui/test_standard_parts.py |
| 12.8 | Druckfertig von Ende zu Ende | Mehrfarben je Fläche in den 3MF; Druckrichtung vorschlagen (wenig Stützfläche, geringe Höhe); zu groß fürs Bett → teilen mit Verbindern (Schwalbenschwanz, Stifte, Laschen) mit Spiel aus 12.4 | M | teilweise 2026-11-20 (12.8a): 3MF trägt die Farbe je Fläche (Aussehen mit gewählten Flächen; je Dreieck p1 auf die Farbtabelle, MeshPart mit Segments=True ordnet Dreiecke den Flächen zu). „Suggest Orientation“ (Druckansicht-Legende, Kategorie PRINT): probiert die Achsen und die 24 größten ebenen Flächen als Unterseite, Kosten = Stützmaterial (Überhangfläche waagrecht × Höhe über dem Bett) / Volumen + 0,5 · Bauhöhe / Diagonale; was nicht aufs Bett passt, nur wenn nichts passt (Design.suggestPrintUp). Bettgröße in Einstellungen › 3D-Druck (220 × 220 × 250), die Legende meldet rot, wenn das Design in seiner Lage größer ist (Design.printSize, fitsPrintBed). Zu groß (12.8b): „Split for Printing“ (Knopf „Split“ in der Legende, PRINT) schneidet den ersten zu großen Körper mitten durch die Richtung, die das Bett am weitesten überragt (Design.printSplitPlane, eine Ebene je Klick); Split bekommt „Connector = Pins“: auf jeder Schnittfläche unter der Ebene ein oder zwei Zapfen (r = Platz/3, 1,5–4 mm, 5 r lang, Abstand > 6 r), oben Bohrungen mit Spiel „normal“; zu schmal → Warnung, geteilt wird trotzdem. Bett wird je Körper geprüft (der Slicer verteilt sie). Mehrere Schnitte (2026-11-23): so viele gleich lange Stücke wie nötig (n = aufgerundet Länge/Bett), je Schnitt das erste Stück ab, bis alles passt (tests/gui/test_print_split_ui.py). Schwalbenschwanz (2026-11-23): Connector „Dovetail“, Feder über die kürzere Richtung der Schnittfläche (Trapez 15°, Breite 30 % der Fläche, 3–15 mm, Tiefe 0,6 × Breite), Nut mit Spiel, nur im Material des oberen Stücks; verriegelt gegen Auseinanderziehen, gleitet entlang der Feder (tests/design/test_print_split.py). Laschen nicht gebaut: Stifte und Schwalbenschwanz decken das ab. Tests: tests/design/test_print.py (Suggest), test_print_split.py, test_export.py (Flächenfarben), tests/gui/test_print_ui.py |
| 12.9 | Lokaler Assistent | erst eine kleine, geprüfte Befehlssprache (ohne KI nutzbar und testbar, baut auf 11.10 und Rotstift), dann optional ein lokales Sprachmodell (llama.cpp, Download auf Wunsch) für Sätze; jede Antwort als Vorschau, Enter übernimmt; „Warum ist das rot?“, „Was hängt daran?“ | L | erledigt (Rest bewusst nicht gebaut) 2026-11-20 (12.9a): Strg+K versteht die Fragen „Warum ist das rot?“ / „Was ist falsch?“ / „why is this red?“ (Design.problems: erst was nicht rechnet mit Fehlertext, dann Warnungen und verlorene Bezüge; mit Auswahl nur deren Schritte; Hinweis unter dem ViewCube, Betroffene gewählt; ohne Fehler in der Druckansicht: rote Streifen = Überhang) und „Was hängt daran?“ / „what depends on this?“ (Design.dependents, durch die verborgenen Profile einer Skizze hindurch). Parser `CommandSearch::intent` (Kind WhyRed, DependsOn) in command_search_check geprüft. Seit 2026-11-23 auch Körper per Satz: „Quader 40 x 30 x 10“, „Würfel 20“, „Zylinder Ø20 x 30“ / „d20 h30“ / „r10 h30“, „Wand 2 mm“ / „aushöhlen“ / „shell“ (Kind Box, Cylinder, Shell; Enter öffnet das Werkzeug mit den Maßen; tests/gui/test_intent_bodies.py). Dabei behoben: Wandstärke ohne gewählte Fläche (geschlossener Hohlkörper) scheiterte an OCCT, jetzt Versatz und Differenz (tests/design/test_shell.py). Verschieben per Satz (2026-11-23): „10 mm nach oben“, „move 20 mm left“, „verschieben x 10 y -5“ (Kind Move; Richtungen wie von vorn gesehen, ohne Richtung kein Satz). Lokales Sprachmodell (llama.cpp): zurückgestellt 2026-11-23 (Christopher: erst mal, wenn überhaupt, nicht nötig; MyCAD ist ohne KI schlau genug, die geprüfte Befehlssprache deckt die häufigen Sätze ab). Tests: tests/design/test_questions.py, tests/gui/test_questions_ui.py |
| 12.10 | Code-Schritt | Timeline-Schritt aus Python-Code (build123d-artig auf MyCADs Funktionen) mit Parametern aus der Notiz; ausführen nur nach Bestätigung | M | erledigt 2026-11-20: Design::CodeStep (Befehl „Code Step“, ERSTELLEN) mit Code als Text; DesignCode.run baut die Form (box, cylinder, cone, sphere, torus, move, rotate, mirror, union, cut, common, dazu Part und App), Parameter der Notiz als p.Name, Neuer Körper/Join/Cut/Intersect wie Grundkörper; hängt an der Parameter-Tabelle (rechnet bei Notiz-Änderung neu). Sicherheit: läuft nur, wenn genau dieser Text auf diesem Rechner freigegeben ist (SHA-256 in den Einstellungen unter MyCAD/ApprovedCode, nie in der Datei); „Run“ im Panel gibt frei, geänderter oder fremder Code bleibt rot mit Hinweis. Kein Sandkasten: Freigabe heißt dem Code vertrauen (steht in der Hilfe). Tests: tests/design/test_code_step.py, tests/gui/test_code_step_ui.py |
| 12.11 | Vorlagen und Umsteiger-Hilfe | beim ersten Start Vorlagen mit Notiz-Parametern (Box mit Deckel, Wandhalter, Platinengehäuse, Distanzhülse, Kabelclip); Hilfe-Pfad „Von Fusion umsteigen“ (Begriffe, Kürzel, was anders ist) | S | erledigt 2026-11-20: Startseite „New from Template“ (Menü) baut eins von fünf Designs (src/Mod/Design/DesignTemplates.py): Box mit Deckel (Rand mit Spiel), Wandhalter (zwei Schraublöcher durch die Rückwand), Platinengehäuse (vier Sockel mit Loch), Distanzhülse, Kabelclip (offener Ring, Lasche). Alles aus Grundkörpern mit Ausdrücken auf Parameter, die als Zeilen „Name = Wert“ in einer Notiz stehen (deutsche Namen bei deutscher Oberfläche). Hilfe „Vorlagen“ und „Von Fusion umsteigen“ (gleiche Namen, bekannte Tasten, was anders ist: S = Skizze, Strg+K, keine Cloud, Parameter in der Notiz, Druck eingebaut). Beim ersten Start zeigt die Startseite die Vorlagen über den Knopf, kein eigener Dialog. Tests: tests/design/test_templates.py, tests/gui/test_templates_ui.py |
| 12.12 | Stift zuerst | mit dem Stift gezeichnete Linien/Kreise direkt als Skizzengeometrie mit Bedingungen; Gesten (Häkchen = Fertig, Kritzeln = Löschen, Pfeil von Fläche = Press Pull); optional Handschrift-Erkennung auf die eigene Schrift anlernen | M | erledigt (Rest bewusst nicht gebaut) 2026-11-23: Stift in der offenen Skizze zeichnet Skizzengeometrie (Halten = erkannte Form, sonst Freihand; waagerecht/senkrecht, Enden rasten an Skizzenpunkten ein, fa2613ef). Gesten (ScribbleShapes::isTick, isScratch, in tests/scribble_shapes_check.cpp geprüft): Häkchen = Skizze fertig, Durchkritzeln löscht die Geometrie im Rechteck um den Strich (eine Transaktion). Pfeil von einer Fläche = Press Pull (2026-11-23): im Rotstift, ein Strich mit Haken am Ende oder das Pfeil-Werkzeug (ScribbleShapes::arrowTip); Design.readArrow zieht die Fläche unter dem Pfeilanfang um die Pfeillänge, zeigt der Pfeil im Bild ins Teil, wird gedrückt (tests/design/test_red_pen.py). Bewusst nicht im freien 3D: dort wählt und dreht der Stift wie eine Maus. Handschrift auf die eigene Schrift anlernen: gestrichen 2026-11-23 (Christopher: zu aufwendig, nicht nötig; Anlernen bräuchte ein Trainings-Framework neben onnxruntime, Lesefehler korrigiert man auf der Karte). Tests: tests/gui/test_sketch_pen.py, tests/gui/test_sketch_gestures.py |
| 12.13 | Oberfläche klüger | Browser eingeklappt als Kapsel, aufgeklappt mit Parametern und Notizen; Timeline-Vorschau beim Überfahren, Filter nach Körper | S | erledigt 2026-11-20: Browser war schon so (eingeklappt Kapsel mit Name, W-1; aufgeklappt mit Parameters und Notizen). Timeline: Überfahren eines Schritts setzt die Vorauswahl auf den Körper, den er ändert (Bodies; Skizze über die Schritte ihrer Profile), er leuchtet im Modell auf; ist ein Körper gewählt, werden die Schritte anderer Körper blass (Deckkraft opacity.disabled 0,4), ohne Auswahl alles gleich. ponytail: Vorauswahl kennt ein Objekt, bei mehreren Körpern leuchtet der erste. Test: tests/gui/test_timeline_filter.py |
| 12.14 | Bestehendes verbessern | SpaceMouse (spnav im FreeCAD-Kern prüfen), Auto-Bedingungen nach ganzen Formen, Rundung/Fase robuster mit Teilergebnis; dazu weiter C12, C13, D16–D19 nach Bedarf | M | teilweise 2026-11-23: Rundung/Fase mit Teilergebnis: geht ein Wert nicht für alle Kanten, werden die gerundet bzw. gefast, die einzeln gehen, die anderen stehen in ErrorElements mit Warnung (Schritt orange statt rot), der Vorschlag „größter Wert für alle“ bleibt. Auto-Bedingungen nach ganzen Formen: „Was fehlt noch?“ erkennt geschlossene Linienzüge (3–8 Linien) und macht fast rechte Winkel rechtwinklig, fast parallele Gegenseiten parallel, fast gleich lange Seiten gleich, bevor die Größen kommen (tests/design/test_complete_dimensions.py). SpaceMouse: FreeCADs Linux-Anbindung über libspnav/spacenavd (Socket, auch Wayland) war aus (FREECAD_USE_3DCONNEXION_LEGACY OFF, libspnav fehlte); jetzt standardmäßig an, libspnav im Container (eigene Schicht) und im Flatpak (Modul wie FreeCAD, Socket /run/spnav.sock). C12, C13, D16–D19 bleiben zurückgestellt (nach Bedarf bzw. erst mit echten Fotos). Test: tests/design/test_fillet.py (Partial) |
| 12.15 | Versionen zusammenführen | Varianten zusammenführen wie Onshape-Branches; erst, wenn danach gefragt wird | M | zurückgestellt |

### 4.7 Phase 13: Alltagstest – arbeiten wie ein Konstrukteur, Grundlagen und Leistung (geplant 2026-11-23, Start 24.11.)

**Anlass:** An zwei Wochenenden echter Arbeit (14./15.11. und 20./22.11.) fielen grundlegende Fehler auf, die die
Tests nicht fanden, und MyCAD ruckelte, vor allem beim Skizzieren auf Körperflächen und beim Extrudieren. Die meisten
Tests bauen das Modell per Skript und prüfen das Ergebnis; der Weg dazwischen (Klicks, Panels, Vorschau, Fokus, die
Reihenfolge eines Menschen, spätere Änderungen) blieb ungeprüft.

**Fehlerklassen der beiden Runden** (aus den Commits, daran richten sich die Szenarien aus):

| Klasse | Beispiele (Commit) |
|---|---|
| Skizze auf Körperfläche | Rand projizieren und fangen (35be70be), Rand nur Hilfslinie (82018017), Versatz des projizierten Umrisses (114ad07d), Klick wählt Skizze statt Körper (82e04e9e) |
| Extrude-Logik | ins Material → Cut (eff93548, ed28bd4b), nur sichtbare Skizze (0ad716e1), ausgeblendeter Körper (e9b2d52f, 39322e4d), Join wählt sichtbaren Körper (54c1af0c), weiteres Profil per Klick (bce004f1) |
| Spätere Änderungen | Profil weg nach Skizzenänderung (71b5d47f), Profile zuverlässig wiederfinden (f084492c), alte Dateien (75a2bf9a), Körper löschen und seine Skizzen (bb45014f) |
| Tastatur und Fokus | Enter bei Fokus in der Leiste (16132aee), Esc mit Auswahl (97ca9625), Pfeiltasten in Feldern (395ae9a9), Hauptmaß hat den Fokus (ea2e3c74) |
| Skizzen-Bedingungen | Abrunden mit Null-Linie (77a43b2f), Abstand 0 (a0058bfb), Maß unlösbar (ac07fa5b), Versatz gebunden (8ae97ce9) |
| Darstellung | Maße in der Perspektive (7b0a1ecf, 816b79a0), Zoom-Grenzen (a3c24152), Raster (f3ecd7a7), Flimmern (f739ea65) |
| Leistung | Vorschau beim Tippen (6976de64); dazu H2/H3 (Neuzeichnen) |

**Grundsätze:**
- Nur über die Oberfläche, wie ein Mensch: echte Klicks auf Flächen und Kanten, Tippen in die Felder, Enter, Esc, Tab,
  Rechtsklick; kein Anlegen per Skript außer zum Prüfen. Grundlage: `tests/gui/harness.py` (`click`, `view_click`,
  `real_click`, Tablett-Ereignisse); fehlende Bausteine (Klick auf eine bestimmte Fläche, Ziehen am Pfeil) kommen dazu.
- Jedes Szenario ist ein Ablauf über viele Schritte und endet mit Ändern, Rückgängig/Wiederholen, Speichern und
  Neuöffnen (Ergebnis gleich).
- Leistung wird gemessen, nicht geschätzt: Zeit je Handlung mit Budget; was darüber liegt, wird profiliert.
- Je Fund: Ursache statt Symptom, ein Regressionstest, ein Commit; Status hier.
- Einschränkung: Container und CI rendern in Software (Xvfb, llvmpipe). Zeichenzeiten dort sind nicht die der
  Grafikkarte; gemessen werden vor allem Rechnen (Profile, Neuberechnung, Tessellierung, Python) und Neuzeichnungen
  (Anzahl). Für das echte Ruckeln kommt 13.1 dazu.

| Nr. | Paket | Inhalt | Status |
|---|---|---|---|
| 13.0 | Messinstrument | `timed()` im Harness: Wandzeit je Schritt inkl. Ereignisverarbeitung, Zahl der Neuzeichnungen (wie H2/H3), Ausgabe als Tabelle `*.perf.txt`; Budgets: Vorauswahl/Hover < 50 ms, Panel öffnen < 200 ms, Vorschau nach Tippen < 300 ms, Skizze öffnen < 500 ms, Extrude OK < 500 ms bei 20 Schritten. `perf` (Linux-Profiler) als eigene Schicht in den Container | erledigt 24.11.: `timed()` (Zeit bis Ruhe, längste Blockade, Bilder), `click_at`/`face_point`; perf im Container. Nur Software-OpenGL: die WSL-GPU (d3d12) brachte Windows' Grafiktreiber zum Absturz |
| 13.1 | Ruckel-Protokoll auf dem echten Rechner | Wächter im Hauptthread: hängt die Ereignisschleife länger als 150 ms, schreibt MyCAD Dauer, laufenden Befehl/Dialog und offenes Werkzeug in `~/.local/share/MyCAD/slow.log` (Einstellungen › Diagnose: an/aus, „Protokoll öffnen“). So zeigt Christophers Arbeit am echten Bildschirm, wo es hängt | erledigt 24.11.: Wächter im Hauptthread, slow.log in den Benutzerdaten (Zeit, Dauer, letzter Befehl, Werkzeug, Neuberechnung mit langsamstem Schritt), Einstellungen › Allgemein: an/aus, „Protokoll öffnen“ (test_slow_log). Christopher: bitte nach ein paar Tagen Arbeit die Datei schicken |
| 13.2 | Szenario A: Halter | Skizze auf XY, Rechteck mit Maßen (Tab), Extrude 5; Skizze auf der Deckfläche (Projektion, Fangen an den Kanten), zwei Kreise, Extrude ins Material (Cut); Rundung an Außenkanten (Klick, Feld), Fase; erste Skizze ändern (breiter) → alles folgt; 10× Rückgängig/Wiederholen; Speichern, Neuöffnen, Vergleich (Volumen, Flächenzahl, Timeline) | erledigt 24.11. (test_scenario_holder, in der CI): keine Fehler gefunden |
| 13.3 | Szenario B: Gehäuse mit Deckel | Quader, Wandstärke (offene Deckfläche), Skizze auf der Innenseite des Bodens, Sockel extrudieren (Join), Screw Here, Deckel als zweiter Körper in eigener Komponente, Gelenk, Passung; Druckansicht, Lage vorschlagen, Zum Drucken teilen; Drucken (3MF), Export STEP, Stückliste | erledigt 24.11. (test_scenario_housing, CI). Funde behoben: Schraube stand unten aus dem Gehäuse; Kopf fiel durch dünnen Deckel; eine Schraube verschob den per Gelenk gesetzten Deckel (Gelenk jetzt auf die Fläche von damals) und rechnete doppelt. Stückliste = Normteile (so gewollt) |
| 13.4 | Szenario C: Skizzenarbeit | Polylinie mit Bögen, Versatz, Spiegeln, Muster, Trimmen, Abrunden, alle Bedingungen, Maße am Modell und in der Skizze, „Was fehlt noch?“, Esc/Enter/Tab/Entf; Skizze verlassen und wieder öffnen; große DXF | erledigt 24.11. (test_scenario_sketch, CI). Funde behoben: Ecke abrunden mit getipptem Radius streckte die ganze Skizze (Auto-Skalierung, Löser); gespiegelter Halbkreis machte die Skizze rot. Versatz, Muster, DXF: eigene Tests gibt es schon |
| 13.5 | Szenario D: später ändern | in einem fertigen Teil (20+ Schritte): frühe Skizze ändern (Profil größer/kleiner, Linie löschen, neue Fläche), Schritt in der Mitte löschen, unterdrücken, verschieben, Rollback-Marker setzen; Warnungen und „Warum ist das rot?“ müssen stimmen | erledigt 24.11. (test_scenario_change, CI). Funde behoben: ein Schnitt, der nach einer Änderung nichts mehr trifft, lief still ins Leere (jetzt Warnung mit Grund); Löschen eines früheren Schritts ließ spätere Rundungen falsch warnen. Beobachtet: Skizzen auf Flächen melden nach manchen Änderungen „missing element reference“; geprüft mit 14 Varianten (0–3 Bohrungen, Schnitte löschen, Platte schmaler/breiter): die Skizze bleibt immer auf der richtigen Fläche, nur Rauschen im Protokoll |
| 13.6 | Szenario E: Baugruppe | Komponenten, Gelenke (fest, drehend, schiebend), Bewegen, Kollision, Stückliste | erledigt 24.11. (test_scenario_assembly, CI). Funde behoben: Drehgelenk ohne Versatz (Arm steckte in der Platte), „Kollisionen zeigen“ prüfte erst beim Bewegen |
| 13.7 | Leistung: Skizze auf Körper und Extrude | gemessen in A/B/D und gezielt: Skizze auf einer Fläche eines Körpers mit 20/50/100 Schritten bzw. 500 Flächen (gemusterte Bohrungen) erstellen, Profil wählen, Extrude-Vorschau beim Tippen und beim Ziehen am Pfeil, OK; Verdacht: Projektion des Flächenrands, Profile-Neuaufbau, Neuberechnung aller Schritte, Tessellierung; profilieren und die Ursachen beheben | gemessen 24.11. (test_perf_sketch_on_body, test_perf_heavy mit 44 Schritten): Skizze öffnen/schließen, Extrude-Vorschau meist < 100 ms Blockade; teuer nur das erste Skizze-Öffnen der Sitzung (~0,5 s), das erste Extrude-Panel (~0,25 s), Maß ändern mit 44 Schritten (~0,6 s). Kontaktschatten entfernt (neuer GL-Kontext + ganze Szene nach jeder Änderung). Offen: läuft MyCAD bei Christopher wirklich auf der GPU? |
| 13.8 | Leistung: übrige Alltagswege | Vorauswahl/Hover auf großen Körpern, Timeline-Neuaufbau, Browser, Startseite mit vielen Designs, automatisches Speichern, Wechsel zwischen Designs | gemessen 24.11. (test_perf_heavy): Vorauswahl ~20 ms je Mausbewegung, automatisches Speichern 68 ms + Version 6 ms; kein Handlungsbedarf ohne Daten aus slow.log |
| 13.9 | Zufallsabläufe | eine Runde zufälliger, gültiger Bedienfolgen (Werkzeug, Klick, Wert, OK/Esc, Rückgängig) mit festem Startwert: findet Abstürze und Zustände, die kein Szenario trifft; jede gefundene Folge wird ein fester Test | erledigt 24.11. (test_fuzz_ui, CI): 3 Startwerte × 30 Schritte, keine Funde; OK ohne Auswahl lehnt das Panel mit Meldung ab (Fusion graut OK aus, gleiches Ergebnis) |
| 13.10 | Abschluss | Bericht (Funde, Messwerte vorher/nachher, offene Punkte), README/Hilfe wo nötig; Regel für die Zukunft in 6. Arbeitsweise: jede neue Funktion bekommt einen Ablauf-Test über die Oberfläche | erledigt 24.11.: Bericht unten, Regel in 6. |

**Bericht 24.11.2026.** Fünf Szenarien über die Oberfläche (A Halter, B Gehäuse, C Skizze, D später ändern,
E Baugruppe) und Zufallsabläufe laufen jetzt in der CI. Gefunden und behoben, je mit Test:
- Screw Here: Spitze stand unten aus dem Gehäuse, die Kernbohrung ging durch den Boden; auf dünnem Deckel fiel der
  Kopf durch ein Loch in Kopfgröße.
- Gelenk: eine spätere Bohrung in der Gelenkfläche verschob die Komponente (und rechnete doppelt); jetzt bezieht sich
  das Gelenk auf die Fläche von damals. Drehgelenk ohne Versatz; „Kollisionen zeigen“ prüfte erst beim Bewegen.
- Skizze: Ecke abrunden mit getipptem Radius streckte die ganze Skizze (Auto-Skalierung, Löser); ein gespiegelter
  Halbkreis machte sie rot (überzählige Bedingung).
- Später ändern: ein Schnitt, der nichts mehr trifft, war still; das Löschen eines früheren Schritts ließ spätere
  Rundungen falsch warnen.
- Leistung: Kontaktschatten entfernt (neuer GL-Kontext und die ganze Szene nach jeder Änderung). Gemessen (Software-GL,
  Teil mit 44 Schritten): Skizze öffnen/schließen und Extrude-Vorschau meist < 100 ms Blockade; spürbar nur das erste
  Skizze-Öffnen der Sitzung (~0,5 s), das erste Extrude-Panel (~0,25 s) und eine frühe Maßänderung (~0,65 s, OCCT).
  Echtes Ruckeln auf Christophers Rechner (ThinkPad P1 Gen 3, T2000) sammelt jetzt slow.log (13.1).
- Flatpak baut wieder (lokal mit flatpak-builder geprüft): nlohmann-Header, freecad-Paket unter /app/Ext.
Offen: slow.log von der echten Arbeit auswerten; danach gezielt die dort langsamsten Schritte.

**Reihenfolge:** 13.0 und 13.1 zuerst (ohne Messung kein Leistungsurteil; das Protokoll sammelt schon, während der
Rest läuft), dann 13.2 und 13.7 zusammen (Christophers Ruckeln: Skizze auf Körper, Extrude), dann 13.3–13.6, 13.8,
13.9, 13.10.

---

### 4.8 Phase 14: flüssig auch auf schwacher Hardware, Chaos-Tests (24.11.2026)

Anspruch (Christopher): MyCAD läuft auch auf schwacher Hardware und in WSL mit Software-OpenGL flüssig, die Optik
bleibt schön; dazu MyCAD „falsch“ benutzen wie Menschen, um Fehler zu finden.

**Gemessen** (Software-OpenGL 1600 x 1000, `test_perf_session`, `test_perf_frame_ab`): Drehen/Verschieben flüssig,
ein Bild ~25 ms, davon ~7 ms CPU im Hauptthread, der Rest Pixelarbeit des Rasterisierers und Übergabe an X11.
Realistische Materialien ~2 ms, Achsenkreuz ~1,7 ms je Bild. Spürbare Hänger kamen von Einmal-Arbeit.

**Behoben:**
- Python ohne vorkompilierte Dateien: AppImage, Flatpak und Container übersetzten bei jedem Start neu (pivy allein
  0,25 s beim ersten Skizze-Öffnen). Jetzt compileall beim Bauen; erstes Skizze-Öffnen 407 -> 191 ms Blockade.
- Skizze öffnen/schließen wechselte die Werkbank: FreeCADs Leisten samt Icons entstanden und wurden gleich versteckt.
- Achsenkreuz lud seine Buchstaben bei jedem Bild als Textur hoch.
- Strg+Z rechnete nicht nach: nach Rückgängig fehlte eine Bohrung, bis irgendetwas anderes neu rechnete.
- Absturz: Enter, Fehlermeldung, Enter in einem Werkzeug (TaskView griff über einen ungültigen Iterator zu).
- Linie quer durch ein schon extrudiertes Profil: galt als verloren, alles darauf wurde rot. Jetzt nimmt der Schritt
  die Teile, die das alte Profil genau füllen.
- Drücken/Ziehen auf Flächen mit Mini-Kanten (Reste früherer Boolescher Schritte) wurde ungültig, das nächste
  Hineindrücken ließ den Körper verschwinden (ConceptKey, Rand von Basis).
- Neuer Kreis um ein vorhandenes Loch (oder über den Profilrand) veränderte den extrudierten Körper und schrieb die
  Schlüssel dauerhaft um (ConceptKey: Löcher 2,6 -> 3,8 mm). Jetzt über die Lage: die Teile im alten Profil, die es
  genau füllen; ein freier neuer Kreis bleibt ein Loch, eine Kerbe lässt das Rechteck ganz.
- ConceptKey 25.11. (chaotisch in alten Skizzen weitergearbeitet): ein zweites Teilen desselben Profils, neue Inseln
  (Versätze) darin und eine Skizze, die ihre Fläche verlor, ließen das ganze Modell stehen (neue Skizzen erschienen
  erst nach Neustart, mit alten Linien). Jetzt: Teile dürfen weiter geteilt werden, Inseln zählen zur Fläche, Skizzen
  und Ebenen ohne Fläche bleiben an ihrem Platz mit Warnung, „Sketch has no closed profile“ eines Schritts mit Profil
  und Flächen teilen ohne Treffer sind Warnungen (`test_wild_edits`).
- Bug-Liste 25.11. abends: CI `test_workflow_sketch` (Kerbe lässt das Rechteck ganz, Test auf echtes L umgestellt);
  Verbinden ganz im Körper warnt („Fügt nichts hinzu“, ConceptKey 1-mm-Versatz unter dem Rand); Verschieben einer
  Skizze; Profile von vorher in der Datei (keine still falschen Flächen nach dem Öffnen); Flächen über ihre Lage
  wiederfinden (Anheftung, Projektion samt Reihenfolge/Richtung der Linien, Rundung/Drücken/Ziehen); Mittelpunkt-Fang
  ein paar Pixel statt 5 % der Linie; Winkel-Snap auch mit Raster; Sketcher-Info „Autoconstraints cause redundancy“
  nur ins Protokoll; Druckansicht-Panel rechts unter dem ViewCube, Knöpfe untereinander, Verlassen blau; Warte-Hinweis
  bei Druckansicht, Export und Öffnen.
- Drehpunkt „Mitte des Körpers unter dem Cursor“ schaut durch durchsichtige Körper (Acrylglas über ConceptKey drehte
  um die Mitte von allem; `test_orbit_split`). Entschieden 25.11.: Standard ist jetzt der Punkt unter dem
  Cursor wie Fusion/Onshape (die Mitte der Platine über die ganze Länge war nicht gemeint); die anderen bleiben wählbar.
- „Alles einpassen“ lief zweimal hintereinander und dauerte auf langsamer Grafik bis 0,5 s: jetzt eine Fahrt, fest
  0,2 s (Software-OpenGL: 535 -> 212 ms Blockade).
- Nach einer drastischen Änderung und Rückgängig blieb „Das Modell hat sich geändert“ an der Rundung stehen; jetzt geht
  die Warnung, sobald alle Elemente wieder genau dort liegen, wo sie gewählt wurden.
- „Transparenz reduzieren“ war langsamer als das echte Glas (Schattenringe je Bild): jetzt einmal gezeichnet, 27,9 ->
  19,8 ms je Bild, der sparsamste Modus. Das GL-Glas kostet ~7 ms je Bild in Software.
- Chaos-Tests `test_chaos_ui` bis `test_chaos4_ui` in der CI.
- Härtetest 2 (26.11., `tests/design/stress_edits.py`): ein Halter wird zufällig bearbeitet und nach jeder Maßänderung
  mit einem frisch gebauten Teil derselben Maße verglichen; was nichts ändern darf (Linie in alter Skizze,
  Unterdrücken, Zurückrollen, Speichern/Laden, Rückgängig, ein unmögliches Maß und zurück), ändert nichts. Funde:
  - Rundung verlor ihre Kante (Bohrung kurz so groß, dass die Ecke weg war) und blieb nach dem Zurückstellen bei der
    geratenen Ersatzkante. Jetzt merkt sie sich beim Raten auch die Namen von damals (`WarnedMaps`) und nimmt die
    gewählte Kante wieder, sobald sie zurück ist.
  - Scheiterte ein Schritt (Platte kurz 4 mm breit), überschrieb er trotzdem, was er sich über seine Kanten gemerkt
    hatte; zurückgestellt lag an der gemerkten Stelle zufällig eine fremde Kante, ohne Warnung. Jetzt bleibt das
    Gedächtnis vom letzten Mal, als der Schritt rechnete (`Feature::execute`).
  - Lose Linie mitten in einem Profil (berührt den Rand nicht) blieb als innere Kante in der Profilfläche: der Körper
    bekam eine Phantomkante, eine Fase am Rand des Zapfens scheiterte. Profilflächen jetzt ohne lose Kanten. Trifft die Linie den Rand
    (ein Ende im Kreis, eins draußen), blieb dort ein Punkt: der Kreis in zwei Bögen, die Fase fand nur einen. Stücke
    derselben Kurve werden wieder eine Kante.
  - Profil aus zusammengesetzten Teilflächen: die Kanten des Körpers heißen nur „Edge2“ (mit Anhang späterer
    Schritte), dem traute die Rundung und rutschte bei der nächsten Änderung still weiter. Jetzt gelten solche
    Nummern-Namen auch mit Anhang als unsicher und werden über die Lage geprüft.
  - ConceptKey, Härtetest 1 Seed 19: fast deckungsgleiche Linien (0,00002 mm daneben gezeichnet) trennte der
    Flächenteiler mal, mal nicht, je nachdem, was sonst in der Skizze lag; eine neue Linie weit weg ließ eine Lasche
    still zur ganzen Innenfläche werden (Basis 201 -> 773 cm³). Jetzt feste Unschärfe 0,0001 mm im Teiler. Dadurch fallen Flächen mit Inhalt null weg und die Profilflächen zählen neu durch: „Lost reference: Face34“ an einem Schritt, der sein Profil über den Schlüssel längst gefunden hat, wird nicht mehr gemeldet.
  - Platte kurz 0,6 statt 6,6 mm und zurück: eine Skizze auf der Deckfläche ging mit nach unten, zurück hieß die Fläche
    anders und lag nicht mehr in der alten Ebene, die Skizze blieb mit „Fläche weg“ unten. Jetzt nimmt sie die Fläche, die
    laut Entstehungsgeschichte aus der alten hervorging, wenn es genau eine ist (`AttachExtension::refindFace`; nicht
    „die Fläche darunter“, das ließ beim Zurückrollen eine Skizze vom Zapfen auf die Platte springen).
  - Dabei lag die Oberkante des Zapfens genau dort, wo vorher sein Fuß war, und die Fase nahm zurück still den Fußring:
    eine Regel ließ ein unverändertes Element an der gemerkten Stelle die Entstehungsgeschichte überstimmen. Jetzt gilt
    die Geschichte, wenn ihr Element dieselbe Größe hat (nur verschoben); die Regel bleibt für den ConceptKey-Fall, in dem
    die Geschichte eine ganz andere Fläche nannte.
  - Umsortieren in der Zeitleiste: eine Rundung ließ sich vor den ersten Schritt ihres Körpers ziehen, eine Fase vor
    den Zapfen, an dessen Rand sie sitzt, der Zapfen hinter seine Fase (die Kette der Körperzustände wird neu
    verbunden und zählte nicht als Abhängigkeit). Folge: Fehler oder still eine fremde Kante, Skizzen danach verloren
    ihre Fläche, zurückschieben ging nicht immer. Jetzt sagt MyCAD „It needs …“ / „It is needed by …“: der Körper
    muss an der neuen Stelle da sein, Kanten genau so, Flächen mindestens ihre Ebene (`DressUp::elementsIn`).
  - Projizierte Körperkante (ein Schlitz hängt per Maß an ihr): war sie einen Zwischenstand lang nicht zu finden,
    löschte FreeCAD die Verknüpfung, die Linie fror still ein. Jetzt hängt die Skizze verwaiste Linien wieder an die
    gerade Körperkante, die unter ihnen liegt, und gibt der Linie den neuen Schlüssel: dieselbe Linie, das Maß bleibt
    dran, keine zweite Linie (`SketchObject::reattachOrphanedEdges`, auch gleich nach einem Neuaufbau, der sie verlor).
  - Kreis um eine Ecke der Grundskizze, dann Breite ändern: zwei Teilflächen hatten dieselbe Kennung (Viertel innen,
    drei Viertel außen), und eine Regel sammelte Teilstücke über ihre Kanten: das Profil nahm die Kreishälfte außerhalb
    der Platte mit (+173 mm³). Jetzt wird das ursprüngliche Profil aus genau seinen eigenen Linien nachgebaut, Teil
    des Schritts ist, was darin liegt; mehrdeutige Teile stehen mit ihrem Schwerpunkt im Schlüssel. Die Kanten eines
    zusammengesetzten Profils heißen nach den Skizzenlinien und -punkten statt nach ihrer Reihenfolge, so folgt eine
    Eckrundung ihrer Ecke statt still an eine andere zu springen.
- „Alles einpassen“ hält die Oberfläche nicht mehr an (27.11.): die Kamera gleitet über FreeCADs Animator
  (`FitAnimation`, in Schritten, damit Zoomen währenddessen bleibt) statt in eigener Ereignisschleife; Software-OpenGL
  längste Blockade 72 statt über 200 ms. Eine abgebrochene Kamerafahrt landet am Ziel statt halb gedreht, Skizze öffnen
  passt nach der Drehung ein, und ein Zugriff aus Python auf die Ansicht beendet eine laufende Fahrt: Skripte, die
  einpassen und gleich danach die Kamera lesen oder ein Bild speichern, sehen die eingepasste Ansicht.
- Erstes Extrude-Panel der Sitzung (gemessen 27.11., Zeitstempel je Qt-Ereignis): MyCADs eigener Anteil ~70 ms
  (Feature, Panel, Vorschau ~35 ms), der Rest der ~0,2 s ist Zeichnen in Software-OpenGL. Bleibt so.
- Bug-Liste 27.11. (Christopher und Suche über die Oberfläche):
  - Material ging verloren: Teilen gab den Stücken das Standard-Material, Material auf einzelnen Flächen (Aussehen mit
    gewählter Fläche, der Normalfall nach einem Klick in die Ansicht) fiel nach Extrudieren oder Teilen auf das der
    ersten Fläche zurück. Jetzt wandert die Liste auf die neuen Flächen (Entstehungsgeschichte, sonst Lage, eine
    herausgezogene Deckfläche erbt von der verschwundenen alten; `ViewProviderBody::keepFaceMaterials`), Stücke,
    Spiegel- und Musterkopien bekommen das Aussehen des Körpers (`test_material_kept`, `test_material_follows`).
  - F2 benannte nur im Browser um; jetzt auch mit Fokus in der 3D-Ansicht (`test_rename_f2`).
  - Notiz: Enter mitten in der Liste übernimmt den Wert und springt auf die nächste Zeile statt eine Leerzeile
    einzufügen, Umschalt+Enter fügt eine ein (`test_note_parameters`).
  - Strg+C/Strg+V an Körpern zeigte FreeCADs Dialog zu Abhängigkeiten, kopierte Skizzen und Schritte mit und ließ die
    Kopie aus der Zeitleiste; Strg+X tat nichts. Jetzt wie Fusion: eingefügt wird ein fester Körper (Schritt
    „Eingefügt“, Aussehen und Werkstoff wie das Original), Verschieben öffnet gleich; ausgeschnitten kommt er unter
    seinem Namen zurück (`test_copy_paste_body`).
  - Ohne Fund geprüft: Entf aus Ansicht, Browser und Fenster; Bearbeiten, Abbrechen, Esc, Rückgängig/Wiederholen;
    Aussehen-Panel; Unterdrücken; alle 170 GUI-Tests; Härtetest 2 MODEL 1 und 2 (Seeds 31–80, bis 80 Schritte),
    403 Headless-Tests (30.11.).
- [x] Härtetest `tests/design/stress_profiles.py` (ConceptKey, je 40 Zufallsänderungen): Seeds 1–15 grün (25.11.).
  Nötig waren: Anheftung bei FreeCADs automatischer Umbenennung prüfen statt sofort springen; Außennormale (linke und
  rechte Wand); Projektion in der Ebene der Skizze wiederfinden und vorhandene Linien umschreiben; projizierte Linien
  behalten Nummer und Richtung; Rundung/Drücken/Ziehen nehmen keine fremde Fläche, geteilte Flächen ganz; Mini-Kanten
  vor jedem Prisma weg; Teile eines geteilten Profils wieder zu einer Fläche (auch Kanten vereinheitlicht).
  `test_stress_profiles` läuft Seed 3 im Kleinen in den Design-Tests mit.
- [x] Lehre aus ConceptKey 25.11. ((1) erledigt mit c8ce3011, PreviousShape/-Signatures in der Datei; (2) mit 31617a82,
  Flächen über die Lage; (3) am 25.11. wie Fusion, mit Christopher abgestimmt: roter Schritt reicht durch): (1) Nach dem Laden kennt Profiles die Flächen von vorher nicht (nur im Speicher);
  die erste Skizzenänderung nach dem Öffnen fällt auf die Kanten-Ähnlichkeit zurück, und die nahm still falsche
  Flächen (Grundplatte 86 -> 9 cm³ ohne Warnung). Die Flächen der gewählten Profile mit dem Schritt speichern.
  (2) Skizzen/Ebenen auf Körperflächen über die Lage wiederfinden (Ebene + größte Überdeckung), nicht über die
  Flächennummer; die Reparatur am 25.11. hat das per Skript getan (Skizze001–004, Ebene). (3) Überlegen: wie Fusion
  jeden scheiternden Schritt überspringen (Warnung, Körper durchreichen), statt dass ein Fehler alles danach anhält.

### 4.9 Phase 15: Die Schleife schließen (beschlossen 2026-12-01)

**Anlass:** Die Lücken aus `docs/ANALYSE.md` sind bis auf das Werkstattblatt (12.5) und das Einreichen bei Flathub zu.
Noch mehr Werkzeuge heben MyCAD nicht mehr ab. Jedes große CAD arbeitet in derselben Schleife (Skizze → Feature →
Export) und ist an drei Stellen blind: **was eine Entscheidung kostet** (Druckzeit, Gramm, ob es hält: das sagt erst der
Slicer oder der Bruch), **wozu das Teil da ist** (Halter für X, Mechanismus, Regeln) und **die echte Welt**
(Messschieber, Handy, gedrucktes Teil). Phase 15 schließt diese Schleife. Alles bleibt deterministisch, ohne KI
(Entscheidung vom 2026-11-23).

**Mit Christopher abgestimmt (2026-12-01):** A, B, C, D und E ganz übernehmen, **ohne B6** („Halter dafür / Gehäuse
drumherum“, gestrichen); dazu F (Zahnräder vollständig). Arbeitsweise wie bisher: ein Punkt nach dem anderen, je Tests
(C/H/G), Hilfe EN/DE, README, Wiki, ein Commit; Status hier nachtragen; neue Oberfläche durch MyStyle § 14.

**Änderungen an der Vision (1.):** Eine **Belastungs-Ampel** (A2) kommt als Prüfung wie die Druckansicht, ohne
Simulations-Arbeitsbereich, ohne Netz-Einstellungen, ohne Lastfall-Dialog. **Fertigungsart** (E17) erweitert die Prüfungen
auf Harz, Laser und CNC; CAM (Werkzeugwege) bleibt weiter bewusst draußen. Weiter bewusst nicht: Flächen/T-Splines, Blech,
Rendering-Workspace, Cloud-Zusammenarbeit, Windows/macOS, KI.

**Reihenfolge** (Nutzen gegen Aufwand, Abhängigkeiten): vorher 12.5 Werkstattblatt (letzte Lücke der Analyse, erledigt 2026-12-01) →
C12 → A1 → B7 → A4 + B10 + A3 (als Paket „Die Notiz rechnet rückwärts“) → F → A5 → C14 → B9 → E17 → D16 → C13 → B11 →
B8 → D15 → A2 (größter Brocken zuletzt, wenn der Rest steht) → Reste aus F → Doku-Runde (siehe unten).

**Doku-Runde ganz am Schluss von Phase 15**, nach A2 und allem anderen Offenen (auch den Resten von F5 und F8), damit
sie am Ende vollständig ist (mit Christopher abgestimmt am 02.12.). Die neuen Funktionen sind zwar je Punkt knapp
beschrieben, aber nicht so, dass man sie ohne uns findet und versteht. Darum zum Abschluss ausführlich, für alle
Punkte der Phase:
- **GIFs neu** (`src/Gui/Shell/help/images/<Befehl>.gif`, aufgenommen in der echten Oberfläche): Design_GearKit (Räder
  ziehen, einrasten, drehen; Zahnstange, Hohlrad, Schräg/Pfeil, Riemen, Planet, Kegel, Schnecke, Zykloid, Halten,
  Festigkeit), Design_WorkshopSheet (12.5), Design_MeasurePrint (C12), Design_GridfinityPhoto (B7); Design_Gear
  erneuern (zeigt noch nicht Schräg-/Pfeilverzahnung, Kopffase und die neuen Typen); dazu die Strg+K-Sätze
  („Zahnrad 20 Zähne“, „Übersetzung 1:4“, „Planetengetriebe 1:5“), die rückwärts rechnende Notiz (A4, B10, A3) und
  jeder neue Befehl aus A5, C14, B9, E17, D16, C13, B11, B8, D15, A2.
- **Hilfe in MyCAD** (`tools/help_content.py`, EN/DE): je Befehl aus Phase 15 ein ausführlicher Artikel mit Ablauf
  Schritt für Schritt, Beispielen, Grenzen (Kegelpaar 1:1,25 bis 1,25:1, Schnecke selbsthemmend unter 8°, Festigkeit
  nach Lewis als Abschätzung) und Verweisen untereinander; `--check` grün, Hilfe-GUI-Test.
- **README**: Abschnitt zu Phase 15 mit Bildern, Zahnrad-Baukasten als eigener Punkt.
- **Wiki** (`docs/wiki/`): Seite „Zahnräder“ (Baukasten, alle Typen, Kinematik, Halten, Festigkeit, Werkstattblatt),
  Features.md um A1, A3, A4, B7, B10, C12 und 12.5 ergänzen.
Älter, aber auch ohne GIF: Design_SnapRecess, Design_SketchComplete, Design_PrintSuggest, Design_PrintSplit,
Design_PrintDown (gleich mit erledigen, wenn die Aufnahme ohnehin läuft).

**Stand 2026-12-08:** erledigt. 22 Clips neu in `tools/help_clips/workshop2.py` (A2, Baukasten, C14, B9 dreimal, E17 Fingerzinken/Scheiben/Laser-Export, B8 Bahnkurve/Gestänge, 12.5, D16, D15 hin und zurück, C13, B7, C12, B11, A5, A1, Regeln/Ziel in der Notiz, Zahnrad schräg mit Kopffase); Hilfe: Grenzen/Beispiele bei Festkörpergelenk, Bahnkurve, Zahnrad ergänzt (die übrigen Artikel waren schon ausführlich); README: Abschnitt „Gears like building bricks.“, Bilder zu Hält das?, Varianten, Review, Gestänge, „30 create“, fehlende Werkzeuge in den Listen; Wiki: Seite Gears (Features.md hatte A1, A3, A4, B7, B10, C12, 12.5 schon). Nachgeholt am selben Tag: Artikel mit Clip für Zahnräder per Satz (Strg+K „ratio 1:4“), Maße ergänzen, Lage vorschlagen und Zum Drucken teilen (SnapRecess und PrintDown zeigen schon die Clips von Schnapphaken und Druckansicht); jetzt 131 Artikel, jeder mit Clip. Dabei gefunden: help.qrc war nach c119a182 nicht neu erzeugt, die 22 Clips fehlten in der App; `help_content.py --check` prüft jetzt auch help.qrc. GUI-Fuzz (tests/gui/test_fuzz_ui.py) kennt jetzt die Werkzeuge aus Phase 15 (FUZZ_SEEDS, FUZZ_STEPS; protokolliert jeden Schritt sofort), 18 Seeds × 40 Schritte fanden: Absturz der Druck-Legende im nächsten Design nach Schließen (alte Knöpfe in der Liste), Absturz bei Esc in Hält das? mit an Druckansicht (Druckansicht im Destruktor, „Preparing …“ verarbeitete Ereignisse), und die unbehandelte Ausnahme „Could not find reference to 3D View camera“ (Kamera-Befehle fragten mitten im Neuberechnen eine Ansicht ohne Kamera; getCamera gibt jetzt leer zurück). Danach alle 18 Seeds grün; run.sh zeigt bei Log-Funden die Zeile danach (Fehlertext).

#### A. Konsequenzen sofort sehen

| Nr. | Feature | Kern | Aufwand | Status |
|---|---|---|---|---|
| A1 | Druckzeit und Gramm live | Im Hintergrund schneidet der gefundene Slicer per Kommandozeile (PrusaSlicer `--export-gcode`, Zeit und `filament used [g]` stehen als Kommentar im G-Code; OrcaSlicer `--slice`, Ergebnis ist ein `.gcode.3mf`, Kommentare darin erst an einer Probe prüfen) mit dem Profil aus den Einstellungen. Anzeige unten rechts („2 h 14 min · 38 g“), je Timeline-Schritt der Unterschied beim Überfahren („Rundung: +4 min, +2 g“). Ohne Slicer eine Schätzung aus Volumen, Hülle und Füllung (deutlich als „≈“). Läuft nur in Ruhe (nach dem Speichern, wie die Versionen), nie während einer Neuberechnung; ein neuer Lauf bricht den alten ab | M | erledigt 2026-12-01, **anders als geplant: eigene Schätzung statt Slicer im Hintergrund**. Geprüft in einem Wegwerf-Container mit PrusaSlicer 2.9: die Kommandozeile nimmt ihre eingebauten Vorgaben, nicht die Profile der Oberfläche (0,3-mm-Schichten, Dichte 0 → „0 g“), und aus dem Flatpak darf MyCAD keine Programme draußen starten und lesen. `DesignCost.py`: Wände (Seitenflächen × 2 × 0,45 mm) und Deckel/Boden (waagrechte Fläche × 0,8 mm, nach Druckrichtung) voll, Inneres mit Füllung; Gramm über die Dichte (PLA, PETG, ABS, ASA, TPU, Nylon), Zeit über 10 mm³/s plus 1,5 s je Schicht; gedruckt wird, was das Werkstattblatt zeichnet (ohne Normteile, Schrauben). „Mit Slicer abgleichen …“ (Einstellungen › 3D-Druck) nimmt Zeit und Gramm, die der eigene Slicer für das offene Design sagt, als Faktoren (0,2 … 5). Anzeige unter dem Browser neben „Gesichert“, neu nach jeder Neuberechnung in Ruhe; Zeitleisten-Tooltip „Druck: ≈ +4 min, +2 g“ (erst beim Überfahren gerechnet). 20-mm-Würfel liegt in der Größenordnung von PrusaSlicer. Fuzzer prüft Schätzung und jeden Schritt. Tests: tests/design/test_cost.py, tests/gui/test_print_estimate_ui.py |
| A2 | „Hält das?“ (Belastungs-Ampel) | Pfeil auf eine Fläche ziehen, Last eintippen („5 kg“, „50 N“), feste Flächen anklicken (Schraublöcher als Vorschlag). Ein grober linear-elastischer Voxel-Löser (CPU, alle Kerne, Sekunden) färbt das Teil als Ampel nach Sicherheitsfaktor, keine MPa-Zahlen als Hauptaussage. Schichtbewusst: quer zu den Schichten zählt nur ein Bruchteil der Festigkeit (Literatur: ein FDM-Versuch ~55 %; Faktor je Werkstoff in den Einstellungen, vorsichtig voreingestellt). „Druckrichtung vorschlagen“ bezieht Lasten ein. Ehrlich beschriftet als Abschätzung | L–XL | erledigt 2026-12-08: „Will It Hold?“ (PRÜFEN und DRUCKEN, Strg+K „Last“, „Festigkeit“). Panel: Last eintippen („5 kg“, „50 N“, „2 lb“; ohne Einheit kg), Richtung Nach unten / Drücken / Ziehen, Lastflächen und gehaltene Flächen anklicken (nach der ersten Lastfläche wechselt es zu „gehalten“), „Schraublöcher nehmen“ (Bohrungen bis Ø 9 mm). Statt Pfeil-Ziehen ein Klick und die Richtung als Segment. Löser in C++ (`holdCheck` in Features.cpp): Voxel mit Füllgrad aus 3×3 Strahlen je Säule, lineare Hexaeder (8 Knoten), matrixfreies PCG mit Jacobi auf allen Kernen, 40 000 Zellen, Sekunden; Wände (0,9 mm) voll, das Innere mit der Füllung aus der Druckschätzung. Linear in der Last: einmal mit 1 N gerechnet, die Ampel folgt dem Eintippen sofort. Spannung im Werkstoff selbst an der Ecke mit der größten Vergleichsspannung, geglättet über gleich tiefe Nachbarn; Sicherheit = min(Festigkeit/von Mises, Anteil quer · Festigkeit/Zug quer zu den Schichten). Anteil quer je Filament in Einstellungen › 3D-Druck (PLA 50 %, PETG 55 %, ABS/ASA 45 %, TPU 60 %). Ampel als Muster (grün Gitter ≥ 2×, gelb Kreuz ≥ 1×, rot Streifen), roter Punkt an der schwächsten Stelle, Satz statt MPa, Durchbiegung in mm; liegt das Teil anders besser (6 Achsen, ≥ 1,25× und +0,2), bietet „So drucken“ die Lage an. OK speichert den Lastfall am Körper (Flächen über Lage und Normale, übersteht Umbau); „Lage vorschlagen“ bestraft Lagen unter 2× Sicherheit. Genauigkeit am Kragbalken: Durchbiegung ±2 %, Sicherheit −20 … +6 % (`ponytail`). Grenzen: Wände dünner als eine Zelle verschwinden, mit nur einer Zelle durch die Dicke ist das lineare Hexaeder zu steif; keine Scherung zwischen den Schichten, keine großen Verformungen (TPU biegt viel weiter), Zellen an gehaltenen Flächen nehmen die Werte ihrer Nachbarn (Schrauben geben nach). Ausbaupfad: Mehrgitter statt Jacobi für feinere Netze. Tests: tests/design/test_hold.py (7, Kragbalken gegen Balkentheorie), tests/gui/test_hold_ui.py, test_fuzz (Lastfall am größten Körper, endlich, linear) |
| A3 | Kippt es? | Aus Schwerpunkt (gibt es, L9) und Auflagepolygon (konvexe Hülle der Flächen auf der Standfläche): steht/kippt, Kippwinkel je Richtung, Pfeil zur schwächsten Seite. Standfläche = Druckunterseite oder gewählte Fläche | S | erledigt 2026-12-01: `DesignNotes.stability` (alle sichtbaren Körper, nach Masse gewichtet, ohne Werkstoff nach Volumen; Standfläche = konvexe Hülle von allem, was in der untersten Ebene aufliegt; Kippwinkel = atan(Abstand Schwerpunkt–Kante / Höhe) je Kante, der kleinste zählt, mit Richtung). Strg+K „Kippt es?“ / „Does it tip over?“ (CommandSearch Kind TipOver, C-Check) antwortet als Hinweis; Regel „steht bis 15°“. Standfläche ist die tatsächliche Unterseite (wie modelliert), nicht die Druckunterseite. Tests: tests/design/test_note_rules.py (Stability), tests/gui/test_note_rules_ui.py |
| A4 | Zielwert-Suche | In der Notiz: `Wand = ? bis Masse = 80 g` (auch Volumen, Abstand, Winkel eines Gelenks, Druckzeit aus A1). Bisektion/Sekante über den einen Parameter in seinen Grenzen, jede Probe in einer Transaktion, die zurückgerollt wird; Ergebnis als Wert in der Zeile, Enter übernimmt. Kein Treffer → sagt, wie nah es kommt | S–M | erledigt 2026-12-01, **Schreibweise geändert**: `Ziel: Masse = 80 g mit Wand` / `Goal: Mass = 80 g by Wall` statt `Wand = ? bis …` (zwei „=“ in einer Zeile hätten mit den Parameterzeilen kollidiert); der Parameter steht weiter in seiner eigenen Zeile und wird dort umgeschrieben. Größen: Masse, Filament, Druckzeit (A1), Volumen, Höhe, Breite, Tiefe, Kippwinkel; Einheiten g, kg, h, min, cm³, mm, cm, m, °. `DesignNotes.solve`: Klammer durch Vervielfachen (1,1 … 100), dann Bisektion bis 0,1 %, Werte mit scheiternden Schritten überspringen, unerreichbar → nächster Wert mit „⚠ nicht erreichbar“. Läuft auf Enter in der Notiz (eine Transaktion „Goal“, Strg+Z), nie von selbst. Bewusst nicht: Gelenkwinkel als Größe. Tests: tests/design/test_note_rules.py (Goals), tests/gui/test_note_rules_ui.py |
| A5 | Varianten-Galerie | Ein Parameter in 4–6 Stufen (oder die Spalten einer Konfiguration) als Vorschaubilder nebeneinander, je mit Masse, Gramm/Zeit (A1) und Ampel (Druckansicht). Klick übernimmt den Wert. Bilder offscreen wie die Vorschau der Startseite | M | erledigt 2026-12-03: Befehl „Varianten“ (WERKZEUGE, neben Parameter ändern) und Strg+K „Varianten Wand 1 bis 3“ / „Variants of Wall 1 to 3“ (CommandSearch Kind Variants, C-Check; vor „Wand 2 mm“ geprüft). Parameter aus Notiz oder Parameter-Fenster oder eine Konfiguration wählen, Von/Bis (vorbelegt ±50 %) und 4/5/6 Stufen; `DesignNotes.gallery` rechnet jede Stufe, misst Druckzeit und Gramm (A1), Masse, Überhang und dünne Wände (Druckansicht) und stellt danach Parameter und Notizen wörtlich wieder her; Bilder über `saveImage` der Ansicht (eingepasst, durchsichtig), alle im selben Maßstab (kleinere Stufen kleiner gezeichnet). Kachel: Wert, „≈ Zeit · Gramm“, Masse, Ampel als Punkt und in Worten; Rahmen in Akzentfarbe an der geltenden Stufe; Klick übernimmt in einer Transaktion (Strg+Z). Nebenbei: Einheit für Zielwert und Galerie aus der Größe statt aus dem Anzeigetext (große Längen zeigt FreeCAD in m). Fuzz-Tabelle 11 (Parameter an Maßen, Galerie ändert nichts, Übernehmen gilt); ihr Fund: beim Laden einer Datei schrieb der Abgleich Parameter → Notiz die aktive Spalte einer Konfiguration ohne Einheit zurück („12.11 | 11.31 mm“), der Abgleich ruht jetzt beim Laden (Regression 7/25/11). Tests: tests/design/test_note_rules.py (Variants), test_note_params.py, tests/gui/test_variants_ui.py |

#### B. Vom Zweck her konstruieren

| Nr. | Feature | Kern | Aufwand | Status |
|---|---|---|---|---|
| B6 | ~~„Halter dafür“ / „Gehäuse drumherum“~~ | gestrichen 2026-12-01 (Christopher) | – | gestrichen |
| B7 | Gridfinity-Einsatz aus dem Foto | Werkzeug auf A4 fotografieren (Foto zu Skizze, 11.9) → Gridfinity-Behälter nach Standard (42-mm-Raster, 7-mm-Höhen-Einheit, Fuß mit Profil, optional Magnetlöcher 6×2) mit Aussparung in Werkzeugform, Spiel aus dem Druckerprofil, Griffmulden zum Herausnehmen. Größe in Rastern aus dem Umriss vorgeschlagen. Als Vorlage mit Notiz-Parametern (12.11), bleibt voll editierbar (der Unterschied zu Tracefinity/Tooltrace). Mehrere Werkzeuge auf einem Foto = mehrere Aussparungen | S–M | erledigt 2026-12-01: „Gridfinity Bin from Photo“ (ERSTELLEN, Strg+K „gridfinity“, „Werkzeugeinsatz“): Foto wählen, neues Design, Foto zu Skizze nimmt mit `all` alle Teile (PhotoContour::partMask `others` = 5 % der größten Fläche, Staub fällt weg; C-Check), `DesignGridfinity.make`: Notiz mit GridX, GridY, Units, Depth (12), Gap (1), Notch (20), Magnets (0) und ein Code-Schritt (gleich freigegeben, MyCAD hat ihn geschrieben), Umrisse im Code. Fuß je Feld nach Standard (0,8 Fase, 1,8 senkrecht, 2,15 Fase, oben 41,5 mm, R 3,75), Raster und Höhe aus der Größe der Werkzeuge, Taschen um Gap vergrößert (runde Ecken), Löcher im Werkzeug zählen nicht (`outer_outlines`), Griffmulde an der höchsten Stelle, Magnetlöcher Ø6,5 × 2,4. Zu tief → Fehler nennt die nötigen Units. Bewusst nicht: Stapelrand (ponytail, steht in der Hilfe), Spiel aus dem Druckerprofil (Werkzeuge brauchen deutlich mehr Luft als Passungen, eigene Zeile Gap). Tests: tests/design/test_gridfinity.py (9), tests/photo_contour_check.cpp (mehrere Teile), tests/gui/test_gridfinity_ui.py |
| B8 | Mechanismus als Strichmännchen | In einer Skizze Glieder (Linien) und Drehpunkte (Punkte) zeichnen, „Bewegen“ zieht am Glied (Skizzen-Löser), Bahnkurven eines Punkts sichtbar. „Fleisch dran“ macht daraus Komponenten: Glieder als Stäbe mit Breite/Dicke, Drehpunkte als druckbare Gelenke (Print-in-Place aus dem Scharnier, Spiel aus dem Profil), Joints gleich mit; Animieren mit Kollision (L6) | L | erledigt 2026-12-07: Skizze aus Linien (Glieder), die sich an den Enden treffen (Drehpunkte), der Steg eine fixierte Linie zwischen zwei festen Drehpunkten; Konstruktionslinien zählen nicht. **Bahnkurve** (Skizze › WERKZEUGE): dreht die Kurbel (kürzestes Glied am Steg) an einer Kopie der Skizze in 3°-Schritten mit dem Skizzen-Löser, Längen der unbemaßten Glieder festgehalten, und zeichnet die Wege aller beweglichen Drehpunkte (oder der gewählten) als fixierte Hilfskurven; ganz herum periodisch, sonst bis die Glieder gestreckt sind (die Meldung sagt, ob); ein zweiter Lauf ersetzt die Kurven. **Gestänge bauen** (ZUSAMMENFÜGEN): Panel Breite/Dicke/Zapfen/Spiel (Spiel „locker“ aus dem Druckertest wie das Scharnier), baut sofort und bei jeder Änderung neu; je Glied eine Komponente mit Stadion-Körper in eigener Lage; am Drehpunkt trägt ein Glied Zapfen mit Kappe (und Hülse durch die Lagen dazwischen), das andere ein Loch mit Spiel. Die Lagen wählt ein Durchlauf der Kurbel (Skizzen-Löser, alle 3°): jede Reihenfolge, auch mit freien Lagen und Kappe oben oder unten, bei der kein Glied über eine Hülse oder Kappe streicht; am liebsten flach, kurze Hülsen, Steg unten (geht keine, sagt es: schmalere Glieder). Nichts berührt sich, druckt am Stück (obere Glieder mit Stützen). Fuzz `test_random_four_bars` (FUZZ_SEED): zufällige Viergelenke, Bahnkurve ganz herum genau nach Grashof, gebaut kein Überlappen alle 30° und jeder Drehpunkt zu; fand: die Hülse der Koppel stand in der Lage der Schwinge, die darüber strich (Seed 0), und ein Gelenkpunkt, der über den Steg streicht, braucht zwei freie Lagen; Fünfgelenk und Starres sagt Grübler. Drehgelenke im Ordner Joints über stabile Bezüge, Baum vom Steg aus, die übrigen schließen die Kette (OndselSolver), die Kurbel treibt; eine Gruppe „Gestänge“ in der Timeline, in einem Schritt rückgängig (`test_linkage`: dreht 30/90/200°, kein Überlappen, jeder Drehpunkt bleibt zu, Laden behält die Lage; `test_linkage_ui`). Grenzen: höchstens zwei Glieder je Drehpunkt; das Gestänge folgt späteren Skizzenänderungen nicht (neu bauen); „Bewegen“ ist das gewohnte Ziehen in der Skizze; Kollisionen zeigt das Gelenk (Animieren) |
| B9 | Biegegelenke (nachgiebig) | Filmscharnier und Festkörpergelenk als Schritt mit Dehnungsprüfung wie der Schnapphaken (zulässige Dehnung je Werkstoff, PP/PETG/TPU/PLA); für den Laser Biegeschnitte (Kerf-Muster) in eine Platte, Biegeradius → Musterlänge | M | erledigt 2026-12-03: drei Normteil-Typen (ERSTELLEN, bei Scharnier). **Filmscharnier**: zwei Blätter, dazwischen auf dem Bett ein Film (Dicke, Biegelänge, Biegewinkel, voreingestellt 0,5 × 3 mm, 180°). **Festkörpergelenk**: zwei Blöcke, dazwischen ein stehendes Blatt über die ganze Höhe (0,8 × 10 mm, ±15°), druckt ohne Stütze. Dehnung ε = t·θ/(2g) gegen die zulässige Dehnung des Filaments aus Einstellungen › 3D-Druck (PLA 2,5 %, PETG/ABS/ASA 4 %, Nylon 8 %, PP 25 %, TPU 50 %; Richtwerte, ponytail), Warnung mit Knopf für die Biegelänge, die hält; der Schnapphaken nimmt jetzt dieselbe Tabelle; PP neu in der Filamentliste (Dichte 0,90, Zahnfestigkeit 10 MPa). **Biegeschnitte**: Fläche einer Platte wählen, das Muster setzt sich mittig, Schlitze quer zur längeren Seite, so breit wie die Fläche und durch die Platte (schneidet); Länge = Außenbogen θ·(R + Dicke), nur lesbar; Reihenabstand wählbar, jede zweite Reihe versetzt und am Rand offen, Stege 3 mm, Schlitze 0,3 mm und höchstens 25 mm. Fuzz-Tabelle 12. Tests: tests/design/test_flex.py, tests/gui/test_flex_ui.py. Fund vom 2026-12-07 (Stempel-Fuzz, Seed 24): Biegeschnitte auf einer Zykloidscheibe rechneten bis eine Minute und gingen leer aus („Result would be empty“). Behoben 2026-12-08 an der Wurzel: `planeAxes` gab für manche Flächen ein linkshändiges Achsenkreuz zurück, alles darauf Gesetzte entstand gespiegelt (Volumen negativ), der Schnitt schnitt dann nur das Innere aus; jetzt rechtshändig, ≤ 2 s (Test `test_cuts_a_face_with_a_left_handed_frame`) |
| B10 | Prüfregeln in der Notiz | Zeilen `Regel: Wand ≥ 1,6 mm`, `Regel: nur M3, M4`, `Regel: passt in 180 × 180 × 100`, `Regel: Masse ≤ 120 g`, `Regel: Überhang ≤ 50°`. Geprüft nach jeder Neuberechnung über vorhandene Funktionen (printCheck, Bohrungen, Hülle, Masse); Verstoß = Schritt mit Warnung im Fehlermodell (10.2), „Warum ist das rot?“ nennt die Regel. Parser header-only, im C-Check geprüft | S–M | erledigt 2026-12-01: `DesignNotes.parse_rule`/`check_rule` (Python statt header-only: die Prüfungen brauchen ohnehin das Modell; Parser mit allen Formen DE/EN im H-Test). Regeln: Wand, Überhang (Druckansicht-Prüfung mit dem Grenzwert der Regel), nur M…, passt in, Masse, Filament, Druckzeit, Bohrung, steht. Hinweis „→ ok“ / „⚠ …“ hinter der Zeile, auf Enter und nach jeder Neuberechnung in Ruhe (Takt der Druckschätzung); eine neu verletzte Regel meldet sich einmal, „Warum ist das rot?“ nennt sie. Abweichung: kein roter Schritt in der Zeitleiste (eine Regel gehört zu keinem Schritt). Tests: tests/design/test_note_rules.py, tests/gui/test_note_rules_ui.py |
| B11 | Stempel | Eine Timeline-Gruppe (Schraubdom mit Rundungen, Deckelrand, Lüftungsgitter) als Stempel speichern; auf eine Fläche ziehen setzt die Schritte dort neu ein, Maße als Parameter des Stempels. Bibliothek wie die eigenen Teile (12.7). Schwer: Bezüge auf die neue Fläche umhängen (Skizzen-Anheftung an die Zielfläche, Kanten über ConceptKey); erst Stempel, deren Schritte nur an einer Fläche hängen | M–L | erledigt 2026-12-07: Rechtsklick auf eine Timeline-Gruppe › „Als Stempel speichern“ legt <Projektordner>/Stamps/<Name>.FCStd ab, ein kleines Design ohne Bezüge nach außen (Formeln als Werte, Skizze lose, was wohin gehört in Meta); „Stempel“ (ERSTELLEN) zeigt die Liste, ein Klick auf eine ebene Fläche setzt die Schritte mit der Skizzenmitte auf den Klickpunkt neu ein, als eigene Gruppe (zweimal: „Boss 2“), in einem Schritt rückgängig; Rundungen und Fasen finden ihre Kanten am neuen Ort über die mitverschobene Lage (ElementHints), ohne Warnung; Körper, die die Gruppe selbst anlegt, entstehen neu (`test_stamp`, `test_stamp_ui`). Grenzen der ersten Fassung: eine Skizze auf einer Fläche, danach nur Extrudieren, Drehen (um eine Skizzenachse), Abrunden, Fasen; was mehr braucht, sagt beim Speichern warum. Statt Stempel-Parametern ändert Doppelklick die Maße danach; die Drehung in der Fläche folgt deren Rahmen |

#### C. Die echte Welt als Ein- und Ausgabe

| Nr. | Feature | Kern | Aufwand | Status |
|---|---|---|---|---|
| C12 | Nachmessen-Schleife | Nach dem Druck listet „Nachmessen“ (Kategorie Drucken) die kritischen Maße: Bohrungen, Passungen, Gewinde, Außenmaße, je mit Soll. Ist-Wert eintippen oder mit dem Messschieber senden (USB-Messschieber melden sich als Tastatur und tippen den Wert ins Feld, kein Treiber); Feld springt weiter wie Tab bei Maßen (11.1). MyCAD rechnet daraus die Korrektur je Durchmesser (Ausgleichsgerade über alle Messungen, getrennt innen/außen) und speichert sie im Druckerprofil; Passung, Bohrung, Gewinde, Einschmelzmutter nehmen sie. Das ist der „Lochschrumpf“, der in 12.4 noch fehlte. Je Messung sichtbar, wie viel sie verschoben hat; Zurücksetzen | M | erledigt 2026-12-01: „Measure the Print“ (DRUCKEN, Strg+K „nachmessen“, „Messschieber“): Tabelle der runden Maße aller sichtbaren Körper mit den Kennungen des Werkstattblatts (`DesignSheet.measurable`, gemeinsames `identify`), Messfeld der ersten Zeile offen, Enter springt in die nächste (USB-Messschieber), Komma und Punkt. `DesignCalibrate.learn` speichert die Messungen (PrintMeasurements) und je Art eine Ausgleichsgerade gedruckt = k · gezeichnet + c (ein Durchmesser: nur verschieben; k in 0,9 … 1,1; mehr als 1 mm daneben = übergangen), C++ liest nur k und c (`Design::printCompensation`). Angewendet in Druck-Passung (Bohrung und Welle), druckbarem Gewinde (innen wie Bohrung, außen wie Welle) und Einschmelzmutter-Loch; ISO-Passungen nicht. Offene Designs rechnen sofort neu. „Alle Messungen vergessen“. Bewusst nicht: Außenmaße (macht der Slicer mit XY-Ausgleich), eine Liste je Messung (die Zeile unter der Tabelle nennt das Ergebnis bei Ø5/Ø8). Fuzzer: Schritte Passung und „Drucker lernt“, `measurable` in `output_problems`; Regressionen laufen jetzt mit ihrer Schritt-Tabelle (`Workflow.TABLES`). Dabei gefunden und behoben: Passung in der Sitzung rot, nach dem Laden angewendet (BRepOffset scheiterte an der Form aus dem Boolean; `offsetFaces` versucht es einmal mit der über BREP neu gelesenen Form, Seed 69). Dazu Werkstattblatt: Passung an einem Bohrungs-Schritt wurde nicht genannt. Tests: tests/design/test_calibrate.py (Measure, 9), test_sheet.py, tests/gui/test_measure_print_ui.py, test_fuzz |
| C13 | Handy als Kamera und AR-Fenster | „Handy verbinden“ zeigt einen QR-Code; das Handy öffnet eine kleine lokale Seite (nur im eigenen Netz, Port nur solange offen, Einmal-Schlüssel im Link). (1) Foto aufnehmen → landet direkt in Foto zu Skizze. (2) „Auf den Tisch stellen“: Modell als glTF (Android Scene Viewer) bzw. USDZ (iOS AR Quick Look) in 1:1. Beide verlangen meist HTTPS: selbst signiertes Zertifikat, einmal auf dem Handy bestätigen, Hilfe erklärt es. Flatpak: Netzwerk-Recht prüfen | M | erledigt 2026-12-07 (am echten Handy noch zu prüfen): „Handy verbinden“ (DATEI, in der Leiste bei Einfügen) zeigt QR-Code und Adresse; DesignPhone nur mit Standardbibliothek: QR-Code (Byte-Modus, Stufe L, Version 1–5, beste Maske), http.server im eigenen Netz auf Port 48080 (belegt: irgendeiner), Einmal-Schlüssel im Pfad, ohne ihn 404, läuft nur solange das Fenster offen ist, danach Fotos gelöscht. „Foto aufnehmen“ über `<input capture>` und fetch (geht ohne HTTPS, also kein Zertifikat), nur JPEG/PNG/WebP bis 40 MB, landet in Foto zu Skizze (askAndTrace). „Auf den Tisch stellen“: glb (Scene Viewer, resizable=false) bzw. usdz (AR Quick Look, allowsContentScaling=0), beide selbst geschrieben aus der Tessellierung, Meter, y oben, unten auf dem Tisch, Körperfarben; das Modell wird erst gebaut, wenn das Handy es holt, also immer der aktuelle Stand. Flatpak: --share=network. Nebenbei: make_icons.py schrieb das qrc nur aus seiner Tabelle, dadurch fehlten seit 20.11. 30 Symbole (Zahnrad, Scharnier, Foto zu Skizze, Ansichten …); jetzt alle SVGs im Ordner. Grenzen (ponytail): einfaches HTTP, der Schlüssel schützt vor Zugriff, nicht vor Mitlesen im WLAN; keine Normalen (Handy schattiert flach), keine Farben je Fläche. Fuzz-Tabelle 15 prüft das Handymodell (Größe = sichtbares Design, steht auf 0). Tests: tests/design/test_phone.py (mit eigenem QR-Leser), tests/gui/test_phone_ui.py |
| C14 | Größenvergleich | Bezugsobjekte neben das Modell stellen: Hand, AA-Batterie, Handy, 1-€-Münze, Kreditkarte, Zollstock. Halbtransparent, nicht im Export, nicht in der Stückliste | S | erledigt 2026-12-03: Befehl „Größenvergleich“ (PRÜFEN, neben Messen; Strg+K „Größenvergleich“, „wie groß“, „Münze“ …). Panel mit sechs Checkboxen; `DesignCompare` baut die Dinge in echten Maßen (Hand 19 cm aus Handfläche, Fingern und Daumen in einem Stück, AA 50,5 × 14,5, Handy 147 × 71,5 × 7,8 mit Radien, Münze 23,25 × 2,33, Karte ISO/IEC 7810 ID-1 mit Ecken r 3,18, Zollstockglied 200 × 16 × 3 mit Strichen je cm) und stellt sie in einer Reihe rechts neben das Modell, vorne bündig auf seine Unterseite; nur als Coin-Knoten unter der Auswahl-Wurzel (zählt fürs Einpassen, nicht anklickbar), halbtransparent, kein Objekt im Dokument, also nicht im Export und nicht in der Stückliste; die Ansicht passt sich ein; Schließen räumt weg. Tests: tests/design/test_compare.py, tests/gui/test_compare_ui.py |

#### D. Teilen ohne Cloud

| Nr. | Feature | Kern | Aufwand | Status |
|---|---|---|---|---|
| D15 | Review-Datei | Export „Zum Ansehen senden“: eine einzige HTML-Datei (Modell eingebettet, Betrachter eingebettet, läuft offline in jedem Browser): drehen, messen, mit dem Rotstift draufschreiben und Notizen an Flächen hängen; „Speichern“ legt die Anmerkungen in dieselbe Datei. Zurück in MyCAD gezogen werden sie zu Rotstift-Karten (10.8) an den richtigen Flächen. Keine Cloud, kein Konto | L | erledigt 2026-12-07: „Zum Ansehen senden“ (DATEI, Werkzeugleiste neben Zum Veröffentlichen) schreibt „<Name> – Ansehen.html“: Modell als Dreiecke je Fläche (Weltlage, base64), Kanten, Eckpunkte, Farben; Betrachter in WebGL 1 ohne Bibliotheken, MyStyle-Tokens hell/dunkel/Kontrast, deutsch oder englisch wie der Browser: Drehen (Z oben), Verschieben, Zoomen zum Zeiger, Messen mit Fang an Ecken, Rotstift auf ein Blatt vor der Kamera, Notiz an der angeklickten Fläche, Strg+Z, Speichern (Chrome/Edge in dieselbe Datei, sonst Download). Zurück per Einfügen oder Ziehen ins Fenster (Init.py meldet *.html an): Tinte wird je Blickrichtung ein Rotstift-Scribble (Ordner Scribbles), Notizen Rotstift-Karten an ihrer Fläche, was keine Korrektur ist bleibt als Textkarte; ein Schritt rückgängig; fremde Datei geprüft (Kennung, Grenzen, endliche Zahlen, Text gekürzt), Durchsicht eines anderen Designs abgelehnt. Grenzen (ponytail): Inter nicht eingebettet (Systemschrift), Treffer per CPU-Strahl über alle Dreiecke, kein Pinch-Zoom. Nebenbei: eine Karte, deren Text keine Korrektur ist, zeigt ihn nur einmal. Tests: tests/design/test_review.py (JS-Kern in QJSEngine), tests/gui/test_review_ui.py |
| D16 | Veröffentlichen-Paket | Ein Klick → Ordner/ZIP für Printables/MakerWorld: je Teil ein 3MF in Druckrichtung (12.8), Stückliste mit Normteilen (12.7), Titelbilder im Studiolicht (Hell und Dunkel), Explosionsansicht und Montageschritte aus Komponenten und Joints als Bilder, Druckzeit/Gramm je Teil (A1), Konfigurationen als eigene Dateien | M | erledigt 2026-12-07: „Zum Veröffentlichen“ (DATEI, Werkzeugleiste neben Export für Laser) legt neben dem Design den Ordner „<Name> – zum Veröffentlichen“ und dasselbe als ZIP an (nie überschrieben, sonst „ 2“): je gedrucktem Körper ein 3MF in Druckrichtung, cover.png und cover_dark.png (1600 × 1200, Studiolicht, MyStyle-Hintergrund, offscreen, die Ansicht bleibt), exploded.png und step_NN.png (Wurzel zuerst, dann über die Joints, neues Teil blau, frühere grau), README.md mit Teile-Tabelle (Druckzeit, Gramm, Summe), Normteilen zum Kaufen und Montagereihenfolge, deutsch oder englisch wie die Oberfläche; jede Konfiguration (Notiz) als Unterordner je Option mit ihren 3MFs, die Notiz danach wie vorher. Grenzen (ponytail): eine Druckrichtung fürs ganze Design, Explosion radial um die erste Gruppe, Gelenkart in der Beschreibung mit englischem Namen. Fuzz-Tabelle 15 prüft das Paket nach jedem Lauf (3MF-Zahl, ZIP, Körper und Notiz unverändert). Tests: tests/design/test_publish.py, tests/gui/test_publish_ui.py |

#### E. Mehr als FDM

| Nr. | Feature | Kern | Aufwand | Status |
|---|---|---|---|---|
| E17 | Fertigungsart umschalten | Einstellung je Design: FDM (wie heute) · Harz · Laser · CNC. Die Druckansicht wird „Fertigungsansicht“ und prüft je Art. **Harz:** Hohlräume ohne Ablauf, dünne Wände. **CNC (3-Achs):** Innenecken kleiner als der Werkzeugradius, Hinterschnitte von oben, zu tiefe Taschen (Länge/Durchmesser); Reparatur per Klick: Innenradius oder Dogbone. **Laser:** Teil muss aus Platten bestehen; Kerf-Ausgleich beim DXF-Export; Fingerzinken an Plattenstößen eines Kastens; gestapelte und gesteckte Scheiben aus einem Körper (Ersatz für Autodesks eingestellten „Slicer for Fusion 360“), Teile flach aufs Blatt gelegt. Eine Art nach der anderen: CNC, dann Laser, dann Harz | M je Art | CNC erledigt 2026-12-03: Umschalter „3D-Druck · CNC“ oben in der Legende (je Design gespeichert), die Ansicht bleibt „Druckansicht“ und heißt beim Fräsen „Fräsansicht“ (statt alles in „Fertigungsansicht“ umzubenennen); prüft von oben unerreichbar, enger als der Fräser, tiefer als n × Ø, scharfe senkrechte Innenecken; „Runden“ (1,1 × Fräserradius) oder „Dogbones setzen“ als ein Abrunden-Schritt; Fräser und Schnitttiefe in den Einstellungen. Laser erledigt 2026-12-03: „Laser“ als dritte Art in der Legende (Laseransicht: Umriss grün, nicht flach rot, Platten je Dicke gezählt); Platte = Körper, dessen Kanten senkrecht durch die Dicke gehen (größte ebene Fläche, alle Ecken auf ihr oder einer parallelen Ebene); „Export für Laser“ (DATEI, DRUCKEN, Legende) legt die Platten flach in Reihen aufs Blatt, Umriss +½ Kerf, Löcher −½ Kerf, eine DXF je Dicke und Blatt, Kreise und Bögen bleiben echt; „Fingerzinken“ (ÄNDERN) an allen Stößen der gewählten Platten, ungerade Zahl je Kante, Ecken dreier Platten gehören einer; „Scheiben für den Laser“ (ÄNDERN) macht aus einem Körper einen neuen aus Platten, gestapelt oder gesteckt (Schlitz über die halbe Höhe je Kreuzung), höchstens 400; Kerf und Blattgröße in den Einstellungen (Laserschneiden). Harz erledigt 2026-12-04: „Harz“ als vierte Art (Harzansicht: geschlossene Hohlräume = innere Schalen, lila durch den Körper hindurch, dazu Überhang, Bauplattform und Wand unter der Grenze für Harz); „Ablauflöcher setzen“ je Körper in der Legende als Schritt „Ablauflöcher“ (zwei Löcher vom Boden des Hohlraums gegen die Druckrichtung hinaus, bei kleinem Hohlraum eins, Durchmesser im Panel, folgt dem Körper); kleinste Wand und Lochdurchmesser in den Einstellungen (Harzdruck). E17 damit fertig |

#### F. Zahnräder vollständig: erzeugen, koppeln, drehen sehen, rechnen

**Bestand (geprüft 2026-12-01):** „Gear“ (`spurGear` in Features.cpp) baut ein Stirnrad außen mit Evolventen-Flanken:
Modul, Zähne, Eingriffswinkel, Bohrung, Drehung, Profilverschiebung, Spiel (aus dem Druckerprofil); zwei Räder kämmen
im Abstand m·(z1+z2)/2. Grenzen: ohne Fußrundung, Unterschnitt unter 17 Zähnen (20°) nicht modelliert (`ponytail`).
**Kein Rad dreht ein anderes:** Joints kennen keine Kopplung, Animieren dreht nur das eine Gelenk.
**Schon im Baum, ungenutzt:** OndselSolver hat `ASMTGearJoint` (Radius I/J, also auch Innenrad und Riemen),
`ASMTRackPinionJoint` (Teilkreisradius), `ASMTScrewJoint` und Antriebe (`ASMTRotationalMotion`); MyCADs
`AssemblySolver.cpp` nutzt nur Fest, Dreh, Schiebe, Zylinder, Planar, Kugel. FreeCADs `fcgear` (Innenverzahnung,
Fußrundung) liegt unter `src/Mod/PartDesign/` als Referenz.

**Markt (Recherche 2026-12-01):** Fusion hat keinen eingebauten Zahnrad-Generator (seit Jahren gewünscht; Add-ins, teils
kostenpflichtig: Helical Gear Generator, JT Bevel Gears vom Juni 2026), Kopplung über Motion Link. Onshape koppelt über
Gear, Rack-and-Pinion und Screw Relation (Verhältnis von Hand, Lage ab „Null“ der Mates springt gern), Räder per
FeatureScript. FreeCAD hat Gears- und Belt-Joint im Assembly, Räder über das Add-on FCGear (Kegel, Schnecke, Zykloide,
Kronenrad, Zahnriemen). **Niemand verbindet Erzeugen, Koppeln, Rechnen und Drucken in einem Werkzeug.** Maker-Wissen
zum Drucken: gleiches Modul und gleicher Eingriffswinkel, Spiel ~0,15–0,2 mm, Nylon > PLA für Zähne, Pfeilverzahnung
ohne Axialschub beliebt, wenige Zähne nur mit Profilverschiebung.

**Christophers Idee (2026-12-01): Zahnräder wie Legosteine.** Räder aus einem Kasten ins 3D-Fenster ziehen, mit der
Maus hin und her schieben, sie rasten in andere ein; dreht man eins, drehen sich alle verbundenen in die richtige
Richtung. Ganz einfache Oberfläche nach MyStyle, zusammenbauen, wie man es gerade braucht. Daraus folgt: **Die Kopplung
kommt aus der Lage, nicht aus Gelenk-Dialogen.** Zwei Räder mit gleichem Modul, parallelen Achsen, Überlappung in der
Höhe und Achsabstand m·(z1+z2)/2 kämmen; zwei Räder auf derselben Achse, die sich berühren, sitzen fest aufeinander
(Stufe). Wer schiebt, koppelt; wer wegzieht, löst. Das gilt auch für Räder, die anders hineingekommen sind (Standardteil
Stirnrad, Code-Schritt). Ehrlich wie Lego: drei Räder im Dreieck klemmen, und das sagt MyCAD statt zu drehen.

**Reihenfolge in F:** F1 (Baukasten) → F2 → F6 → F3 (Zahnstange, Innen, GT2, Schräg/Pfeil zuerst; Kegel, Schnecke
danach) → F4 → F7 → F8 → F5. Ohne F1 bleibt alles andere stumm. Jeder neue Typ kommt als Stein in den Kasten.

| Nr. | Feature | Kern | Aufwand | Status |
|---|---|---|---|---|
| F1 | Zahnrad-Baukasten: schieben, einrasten, mitdrehen | Werkzeug „Zahnräder“ unter ERSTELLEN (Strg+K „Zahnräder“, „gear kit“). Panel: Modul (0,5 · 1 · 1,5 · 2), Dicke, Steine mit Zähnezahl (12, 16, 20, 24, 30, 36, 40, 48, 60), Drehen-Knopf mit U/min. **Stein ins 3D-Fenster ziehen** → das Rad liegt auf der Grundebene unter der Maus, eigene Komponente mit Körper (echtes Teil: druckbar, Werkstattblatt, Stückliste). **Im Fenster:** Mitte greifen schiebt, Rand greifen dreht (Mauszeiger und Ring zeigen es an). Kommt ein Rad an ein passendes heran, **rastet es ein**: Achsabstand genau, Zahn in Lücke gedreht, Kapsel „rastet ein · 1 : 2“. Auf die Mitte eines anderen gelegt → **gestapelt** auf derselben Achse, dreht fest mit. Ein Rad zurück auf das Panel ziehen legt es weg. **Drehen eines Rads dreht die ganze Kette** (gegenläufig je Eingriff, Verhältnis z1/z2, gestapelte gleich); Schleifen, die sich widersprechen, klemmen (rot, Text „klemmt“). Anders angelegte Stirnräder koppeln genauso; ein Drehgelenk, das ein Rad dreht, nimmt seine Kette mit (Animieren). Animieren mit U/min am Antrieb: an jedem Rad Kapsel mit U/min und ↻/↺. Logik in `DesignGears.py` (headless geprüft), Ziehen als Overlay im 3D-Fenster wie der Ziehpfeil. Fuzzer: Räder legen, schieben, drehen; Invarianten: gekoppelte Räder überlappen nie, Drehen hält die Eingriffe | M–L | erledigt 2026-12-01: wie beschrieben. Abweichungen: ein Rad lässt sich nur schieben, wenn es eine eigene Komponente hat (Baukasten-Räder); andere Stirnräder koppeln und drehen über ihren Drehwinkel. Ein frei abgelegtes Rad fällt auf die Grundebene (Z = 0), eingerastet nimmt es die Höhe des Partners an. Drehen im Gelenk-Dialog nimmt die Kette mit, solange die mitgenommenen Räder keine eigenen Gelenke haben (sonst setzt deren Gelenk sie zurück). Achsabstand mit Profilverschiebung genähert (`ponytail`). Tests: `test_gears.py` (13), `test_gear_kit_ui.py` (Maus: klicken, drehen, schieben, Rückgängig, stapeln, Drehen, zurücklegen, Ablegen), Fuzz-Tabelle 3 mit Rad legen, schieben, drehen |
| F2 | Getriebe-Assistent | Eingabe: Übersetzung („1:3,5“), Achsabstand oder Bauraum, Modul (oder „Last“, dann aus F7). Vorschlag ganzzahliger Zähnezahlen, die die Übersetzung am besten treffen, ohne Unterschnitt (sonst mit Profilverschiebung x = (17 − z)/17), auf den Achsabstand gebracht über Profilverschiebung; über ~1:6 zweistufig mit Zwischenwelle. Sitzt im Baukasten (F1): „1:3,5“ ins Panel tippen legt die Räder eingerastet hin, danach weiter von Hand schiebbar. Anzeige: wirkliche Übersetzung, Achsabstand, Überdeckungsgrad (Warnung unter 1,2), Unterschnitt, spitze Köpfe. Rechenkern header-only (`Gears.h`), im C-Check geprüft | M | erledigt 2026-12-01: im Baukasten-Panel (Übersetzung + „Räder legen“, Enter geht auch, Achsabstand wahlweise). Sucht 12 bis 80 Zähne, bei gleichem Fehler die kleinsten Räder; über 1 : 6 zwei Stufen (zweites Paar auf dem getriebenen Rad gestapelt); mit Achsabstand eine Stufe, die Lücke zum Achsabstand als Profilverschiebung halb und halb. Legt den Zug rechts neben die vorhandenen Räder, eingerastet. Abweichungen: Rechenkern in Python (`DesignGears.py`, headless geprüft) statt `Gears.h`, weil Baukasten und Fuzzer dort schon rechnen; Eingabe „Last“ kommt mit F7; Unterschnitt und spitze Köpfe zeigt erst F3 (heute verweigert der Zahnrad-Schritt spitze Köpfe mit Hinweis). Tests: `test_gears.py` Klasse Assistant (8), GUI „1:4“ und unlesbare Eingabe |
| F3 | Alle gängigen Verzahnungen | Weitere Typen neben dem Stirnrad: **Schrägrad** (Schrägungswinkel, links/rechts, Gegenrad gegenläufig) und **Pfeilrad** (zwei Schrägräder gespiegelt, druckbar ohne Axialschub), **Zahnstange**, **Innenzahnrad/Hohlrad**, **GT2/HTD-Riemenscheibe** (Zähne, Bordscheiben, Riemenlänge aus Achsabstand), **Kegelrad** (Achswinkel, Paar aus Übersetzung), **Schnecke und Schneckenrad** (Gangzahl, selbsthemmend ja/nein angezeigt). Dazu für alle: Fußrundung und echter Unterschnitt (Trochoide) statt `ponytail`, Kopfkantenfase für den Druck. Jeder Typ kennt seine Kopplung aus F1 | L (je Typ S–M) | teilweise 2026-12-01: **Zahnstange und Hohlrad** fertig (Schritt-Typen „Gear Rack“ und „Ring Gear“, Eigenschaft Rücken = Material hinter den Zähnen bzw. Kranz; Steine „Stange“ und „Hohlrad“ im Baukasten: eine angeklickte Stange legt sich mittig unter das letzte Rad, ein Hohlrad drumherum; Zahnseite schieben treibt das Rad, Rad im Hohlrad dreht gleichsinnig z1/z2; Einrasten mit Zahn in Lücke, Klemmen, Tempo in mm/s und Kraft in N an der Stange, Spiel in mm). Hohlrad ohne Profilverschiebung, braucht 6 Zähne mehr als sein Rad. **Schräg- und Pfeilverzahnung** fertig (Schrägungswinkel und Pfeil für Stirnrad, Hohlrad und Zahnstange; verdrillt über eine Hilfsspirale wie CadQuery twistExtrude, Zahnstange schräg gezogen; im Baukasten „Gerade · Schräg · Pfeil“, die Hand stellt das Einrasten: außen entgegengesetzt, innen und an der Stange gleich; Zahnlage auf gemeinsamer Höhe verglichen). Abweichung: Modul gilt quer (Stirnmodul), nicht normal. **GT2-Riemen** fertig (Typ „GT2 Pulley“ mit Bordscheiben, Rille als Kreis r 0,555 mm (`ponytail`); Stein „Scheibe“: die zweite bekommt gleich einen Riemen zur ersten, Stein „Riemen“ legt auf oder nimmt ab; Riemen als Eigenschaft Belt am Schritt, gleichsinnig mit dem Verhältnis der Teilkreise; Abstand rastet auf ganze Riemenzähne, das Panel nennt Länge und Zähne zum Bestellen; Riemen als Linie im 3D-Fenster). Abweichung: nur GT2 (6 mm), HTD nicht. **Kopffase** fertig (Eigenschaft Kopffase am Stirnrad: Köpfe oben und unten unter 45°, gegen den Elefantenfuß). **Unterschnitt bewusst nicht** (02.12.): beim Druck ist das Modell das fertige Teil, kein Werkzeug schneidet unter; es zählt nur, dass kämmende Räder sich nicht schneiden, und das prüfen Zahnprüfung und Fuzzer an den echten Körpern auch mit 12 Zähnen ohne Befund. **Kegelrad** fertig (Typ „Bevel Gear“ mit Teilkegelwinkel, ebene Schnitte zur Spitze hin verkleinert; Stein „Kegel“ legt ein Paar im rechten Winkel mit gemeinsamer Spitze, Kopplung über die Geschwindigkeit am Berührpunkt). Abweichung: gelegt wird nur 1 : 1,25 bis 1,25 : 1, weil sich bei ungleichen Rädern die genäherten Zähne überschneiden (1 : 2: 0,7 mm³, gemessen; auch Ersatzrad-Profil und kürzere Köpfe halfen nicht); Ausbau: Profil auf dem Rückenkegel oder sphärische Evolvente (`ponytail` in bevelGear). Kegelräder lassen sich drehen, nicht schieben. **Schnecke** fertig (Typ „Worm“: Trapezgewinde über eine Schraubenlinie, 1–6 Gänge; Stein „Schnecke“ legt Schnecke und Schrägrad mit dem Steigungswinkel quer zueinander, Zahn in Lücke über die kleinste Überschneidung der echten Körper; Ziehen entlang dreht sie; Verhältnis aus dem scheinbaren Vorschub des Gewindes; selbsthemmend unter 8° Steigungswinkel (gedruckte Flanken, `ponytail`): das Rad dreht die Schnecke dann nicht, das Panel sagt „Schnecke sperrt“). Abweichung: Rad ohne Kehle (gerades Schrägrad), Schnecke und Rad lassen sich nur drehen. **F3 damit vollständig.** |
| F4 | Planetengetriebe | Ein Schritt mit Sonne, Planeten, Hohlrad, Steg als Komponenten. Prüft die Bedingungen (z_Hohl = z_Sonne + 2·z_Planet, (z_Sonne + z_Hohl)/Planetenzahl ganzzahlig, Planeten berühren sich nicht) und schlägt die nächste passende Kombination vor; Übersetzung je festgehaltenem Glied (Hohlrad, Steg oder Sonne). Kopplungen automatisch (geschlossene Kette → OndselSolver). Variante Print-in-Place mit Pfeilverzahnung und Spiel aus dem Profil („Gear Bearing“, druckt in einem Stück und dreht) | M | erledigt 2026-12-02: Stein „Planet“ im Baukasten und Strg+K „Planetengetriebe 1:5“: Zähne nach Montagebedingung, Planeten berühren sich nicht, je Rad ≥ 12 Zähne; Sonne, Planeten eingerastet, Hohlrad festgehalten, Steg mit Zapfen darunter (neuer Typ „Planet Carrier“). Kinematik als lineares Gleichungssystem (Willis je Eingriff relativ zum Steg; kämmt ein Planet auch mit einer Zahnstange oder einem Rad neben der Stegachse, steht der Steg, „Halten“ als Eigenschaft, Knopf „Halten“ im Panel; unterbestimmt: Steg, dann Hohlrad gelten als fest), Planeten wandern beim Drehen mit dem Steg und bleiben Zahn in Lücke; Drehzahl, Moment und Spiel über dieses System. Mit Pfeil: Lager ohne Steg, das in einem Stück druckt (dreht dann wie ein Rad auf fester Achse: Hohlrad gegen die Sonne, die Planeten wandern dort nicht mit, `ponytail`). Fuzz-Tabelle 7 |
| F5 | Zykloidgetriebe | Kurvenscheibe (Zykloide aus Bolzenzahl, Exzentrizität, Bolzen-Ø), Bolzenring, Exzenterwelle, Abtriebsbolzen; Übersetzung = Bolzenzahl − 1, animierbar mit F1. In der Robotik-Maker-Szene beliebt (wenig Spiel, hohe Untersetzung) | M | erledigt 2026-12-02: Typen „Cycloid Disc“ (Standard-Parametrisierung der Kurve, n − 1 Höcker, Löcher für die Abtriebsbolzen mit Ø Bolzen + 2e, Bohrung fürs Exzenterlager) und „Pin Ring“ (Wand knapp außerhalb der Reichweite der versetzten Scheibe, Bolzen darin verankert); Stein „Zykloid“ legt beide passend; die Scheibe am Rand drehen ist die Kurbel: sie kreist um die Ringmitte und dreht 1 : (n − 1) zurück. Test und Fuzzer prüfen nach beliebigen Kurbelwinkeln, dass Scheibe und Bolzen sich nicht schneiden. Fuzz-Tabelle 10. Ergänzt 2026-12-08: Exzenterwelle (neuer Typ „Eccentric Shaft“: Nocken mit Spiel in der Bohrung der Scheibe, Welle ganz darin, oben und unten Stummel) und Abtriebsscheibe (ein Steg 0,5 mm unter der Scheibe, Bolzen durch ihre Löcher bis zur Oberkante, die Welle in seiner Mitte) liegen mit; die Welle ist die Kurbel, die Abtriebsscheibe dreht 1 : (n − 1) zurück, man kann jedes der drei drehen. Nocken und Welle gleiten direkt (`ponytail`: für Dauerlauf ein Kugellager in die Bohrung). Strg+K „Zykloidgetriebe 1:15“ / „cycloidal drive“. Test und Fuzzer prüfen nach jeder Drehung alle Paare aus Scheibe, Ring, Welle und Abtrieb auf Überschneidung |
| F6 | Drehverhalten sehen | Beim Animieren: Drehzahl am Antrieb eintippen („120 U/min“) → an jedem Rad Drehzahl und Drehrichtung (Pfeil an der Achse), mit Antriebsmoment auch Drehmoment je Welle (Wirkungsgrad je Stufe einstellbar). Zahnkollision beim Drehen über die vorhandene Kollisionsprüfung (L6) in feinen Schritten (ein Zahn = mehrere Prüfungen): klemmt es, steht der Zahn rot und die Animation hält dort. Verdrehflankenspiel in Grad am Abtrieb gemessen. Ehrlich: kinematisch und statisch, kein Dynamik-Löser (keine Trägheit, keine Reibungsverluste außer dem Wirkungsgrad) | M | erledigt 2026-12-01 im Baukasten: Drehzahl, Moment (N·m, Wirkungsgrad je Eingriff einstellbar, Standard 98 %) und ↻/↺ als Kapsel an jedem Rad; Spiel am Abtrieb (Rad mit den meisten Eingriffen, Antrieb festgehalten) im Panel. Abweichung: Die Zahnprüfung läuft vor dem Drehen statt während der Animation (die Kopplung hält die Phase exakt, also reicht eine Teilung in 8 Schritten an den echten Körpern; Booleans je Bild würden ruckeln); stoßen Zähne, dreht nichts, beide Räder bekommen einen roten Ring, das Panel nennt Räder und Winkel. Tests: `test_gears.py` Klasse Behaviour, GUI (Moment, Spiel), Fuzz prüft am Ende Momente und dass unveränderte Räder auch gedreht nicht stoßen |
| F7 | Hält der Zahn? | Zahnfußspannung nach Lewis (σ = F_t / (b · m · Y), Formfaktor Y aus der Zähnezahl) mit Werkstoffwerten für PLA, PETG, Nylon, POM, Stahl, Messing; Ampel nach Sicherheitsfaktor an jedem Rad; Vorschlag „Modul 1,5 oder Breite 12 mm hält“. Druckhinweis: Rad liegend drucken (Schichten quer zur Zahnfußbelastung schwächer, siehe A2). Später kann A2 ein Rad als Bauteil prüfen | S–M | erledigt 2026-12-01 im Baukasten: mit Drehmoment zeigt jedes Rad seine Sicherheit als Text (✓ hält ab 1,5×, ≈ knapp, ⚠ bricht unter 1×); das Panel nennt das schwächste Rad und was hilft (Dicke für 1,5× oder das nächste Modul). Werkstoff aus dem Filament der Druckschätzung (A1: PLA, PETG, ABS, ASA, Nylon, TPU) statt eigener Liste mit POM/Stahl/Messing; zulässige Spannungen sind Maker-Richtwerte für flach gedruckte Räder (`ponytail`). Schräge Zähne wie gerade gerechnet; Riemenscheiben ohne Zahnprüfung. Tests: `test_gears.py` Klasse Strength |
| F8 | Zahnräder überall bekannt | Werkstattblatt (12.5): Verzahnungstabelle (Modul, z, α, x, β, Teilkreis, Kopfkreis, Achsabstand, **Zahnweite W_k über k Zähne**). Nachmessen (C12): W_k mit dem Messschieber prüfen, die Abweichung geht ins Druckerprofil. Stückliste: Riemen mit Länge. Strg+K-Sätze (DE/EN): „Zahnrad 20 Zähne Modul 1“, „Übersetzung 1:4 auf 40 mm Achsabstand“, „Planetengetriebe 1:5“. Werte als Notiz-Parameter, Konfigurationen schalten Zähnezahlen um | S | teilweise 2026-12-02: Werkstattblatt mit Verzahnungstabelle je Zahnrad-Schritt (Modul, z, α, x, β/Pfeil, Teilkreis, Kopf- und Fußkreis, Zahnweite W_k über k Zähne mit Flankenspiel, Zahnstange Teilung und Länge, Riemenscheibe GT2-Maße); Stückliste zählt Riemen („GT2 belt closed 6 mm, N teeth (L mm)“). Dabei Absturz behoben: das exakte HLR von OCCT stürzte an Freiformflächen ab (Fuzz: Schrägrad, verrundet), solche Formen gehen jetzt übers Netz (PolyAlgo). Strg+K versteht „Zahnrad 20 Zähne Modul 1,5“, „Übersetzung 1:4“, „Untersetzung 4“ (DE/EN, öffnet den Baukasten und legt die Räder). Strg+K „Planetengetriebe 1:5“ legt das Getriebe (mit F4). Rest erledigt 2026-12-08: Nachmessen (C12) hat je Stirnrad mit geraden Zähnen eine Zeile W_k (gezeichnet = mit dem gelernten Ausgleich); der Mittelwert, um den sie gedruckt breiter herauskommt, wird `PrintGearSpan`, und Stirnräder, Zahnstangen, Hohlräder, Kegelräder und Schnecken zeichnen ihr Spiel um diesen Betrag / cos α größer (`ponytail`: eine Zahl für alle Module; dünner gedruckte Flanken nur bis Spiel 0). Konfigurationen: Zähnezahl als Notiz-Parameter (ZA = 20 | 30); ein eingerastetes Rad merkt sich Partner und Achsabstand (`Partner`), nach jedem Neuberechnen rastet es wieder ein, wenn der nötige Abstand sich geändert hat (von Hand verschoben bleibt es). Tests: `test_calibrate.py` (Zahnweite), `test_gears.py` Klasse Configurations |

### 4.3 Frühere Phasen (Archiv)

Die ursprünglichen Phasen 0–9 sind durch 4.1 und 4.2 ersetzt. Joints (Phase 9) stehen in L6, Versionen und Data Panel in 10.7.

## 5. Risiken & Gegenmaßnahmen

| Risiko | Gegenmaßnahme |
|---|---|
| Coin (Legacy-OpenGL) im Qt-Quick-Scene-Graph | Phase 2 zuerst. Plan B: QOpenGLWidget plus Overlay, das das Viewport-FBO für den Blur ausliest |
| Viel FreeCAD-Gui-Code hängt an `QMainWindow`/`View3DInventorViewer` | Adapter-Schicht, schrittweiser Ersatz. Alte Oberfläche bleibt bis Phase 8 als Debug-Modus startbar |
| Eigenes Datenmodell ist groß | Algorithmen aus PartDesign wiederverwenden, nur Orchestrierung neu. Früh mit Tests absichern |
| Topologische Benennung (Referenzen brechen nach Änderungen) | Konsequent `TopoShape`-Element-Maps nutzen, Regressionstests mit typischen Edit-Szenarien |
| Kein Upstream-Merge mehr möglich (Kopie statt Fork) | Commit in `UPSTREAM.md` festhalten. Wichtige Fixes (OCCT, Solver) gezielt per Diff nachziehen |
| Lizenzen: SF Pro / SF Symbols | Inter + eigenes Icon-Set (Abschnitt 2.5) |
| Neue Features brechen alte (Phase 10 ist groß) | Etappe 10.0 zuerst: Tests in CI, rot = kein Release |
| Ständiges Speichern bremst große Designs | Speichern erst nach 2 s Ruhe; Messung in `test_performance.py`, Grenze 200 ms |
| Handschrift wird falsch gelesen und tut das Falsche | Rotstift führt nie selbst aus: jede Korrektur ist eine Karte mit Vorschau |

---

## 6. Arbeitsweise

- Etappen in der Reihenfolge aus 4.2, Pakete abhaken in dieser Datei
- Je Paket: Tests zuerst schreiben, umsetzen, alle Tests grün, Commit auf `main`
- Entscheidungen, die Verhalten für Nutzer grundlegend ändern (Speichern in 10.7, Solver in L6), stimmen wir vorher ab
- Seit Phase 13: jede neue Funktion bekommt einen Ablauf-Test über die Oberfläche (echte Klicks mit `click_at`, Werte
  tippen, OK/Esc, danach später ändern und rückgängig), nicht nur einen Skript-Test des Ergebnisses; Handlungen, die
  ruckeln könnten, mit `timed()` messen (Kamerafahrten nie im gemessenen Schritt)

## Nach der GIF-/Bug-Runde vom 12.11.2026 · geprüft am echten Bildschirm (2026-11-13), nichts offen

- Geisterbild der Suchliste beim Tippen und Ein-Bild-Glitch der Timeline-Kapsel beim Hinzufügen: am Desktop (KDE,
  Wayland) mit dem Benutzer angeschaut, 5× „bohrung“ tippen und löschen, 8 Körper nacheinander; nichts zu sehen.
  Beides waren Artefakte der Aufnahme.
- Slicer-Auswahl: der Rand war echt. Die Liste eines Auswahlfelds entsteht vor dem Glas-Stil (als Menü, 2 px schwarzer
  Rand) und übernahm ihn nur zufällig; seit 2026-11-13 bekommt sie nach dem Neu-Polieren ein StyleChange. Geprüft am
  echten Bildschirm mit `test_screen_popup` (Gegenprobe ohne Fix findet die Ränder). Eine erste Prüfung desselben Tages
  hatte den Fehler übersehen: das Prüfskript hatte die Liste dabei selbst neu gestylt.


## Bug-Runde aus dem echten Arbeiten (2026-11-14)

Beim Bauen von „Monitor Light“ fielen Fehler im Zusammenspiel auf, die einzelne Tests nicht fanden. Behoben (je mit Test):
Skizze auf Körperfläche fängt am projizierten Rand (Hilfslinien, keine Profile); Linienmitte fängt mit Dreieck; Abrunden
fragt den Radius ab, eine ganz aufgebrauchte Kante (R5 + R5 an 10 mm) fällt weg statt die Skizze redundant zu machen;
Bedingungssymbole ohne Nummern; Browser ohne „neu berechnen“-Haken, oranger Punkt statt gelbem X; Zoom-Grenzen
0,1 mm bis 1 km (langes Scrollen ließ die Kamera bis 1e19 mm laufen); Enter bestätigt Dialoge auch mit Fokus in der
Werkzeugleiste; Skizze nur beim ersten Feature ausblenden; Extrude ins Material wird von selbst Cut; Strg+Y wiederholt;
Versatz einer projizierten Kante versetzt den ganzen Umriss; unlösbarer Maßwert lässt das Feld offen; Esc mit Auswahl
hebt nur die Auswahl auf; Bohrung mit gewählter Fläche nimmt nicht die letzte Skizze irgendwo anders; Extrude ohne
Auswahl extrudiert keine ausgeblendete Skizze ein zweites Mal; Enter gehört einer Eingabe in einem anderen Panel
(Umbenennen bei offenem Dialog); bei offener Rundung/Fase nimmt ein Klick Kanten dazu oder heraus, bei offenem
Extrude/Rotieren ein Klick weitere Profile dazu (wie Fusion).

Arbeitsablauf-Tests statt Einzeltests: `test_workflow` (Teil weiterbauen, Maß ändern, Undo, Speichern, Rundung/Fase,
Tastenkürzel) und `test_workflow_sketch` (Skizzieren auf Körperflächen). Durchgespielt ohne Befund: Bemaßung zur
projizierten Kante, Seitenfläche mit Join/Cut, Verschieben, Rotieren, Komponente mit projiziertem Rand, Profil zerfällt
nach dem Extrude (Ring wie Fusion), Grundkörper nachträglich höher, Projizieren von Hand, Look-At, Esc in Dialogen.

Offene Entscheidungen, mit dem Benutzer entschieden und umgesetzt (2026-11-16, je mit Test):
- Esc verlässt die Skizze nicht mehr, auch ohne Auswahl und Werkzeug (`LeaveSketchWithEscape` jetzt standardmäßig
  aus): wie Fusion nur über „Skizze fertig stellen“. Hilfe angepasst.
- Strg+C, Strg+X, Strg+V in der Skizze gehen an die Sketcher-Befehle (Filter in der Shell; in Eingabefeldern bleiben
  die Tasten beim Text). Die Kopie verliert ihre Bezüge auf Achsen, Ursprung und projizierte Kanten (sonst klebte sie
  am Original) und hängt wie in Fusion gleich zum Verschieben am Cursor; ein Klick setzt sie ab, Esc lässt sie liegen.
- Bohrung per Klick auf eine Fläche wie Fusion: mit gewählter ebener Körperfläche an der Klickstelle (ohne Klickpunkt
  in der Mitte), ohne Auswahl wartet sie auf einen Klick. Dafür entsteht eine verborgene Skizze mit einem Punkt, in der
  Timeline vor der Bohrung; Abbrechen nimmt beides zurück. Bohren an einer Skizze mit Punkten geht weiter.
  Seit 11.5 (2026-11-17) mit Maßen zu den zwei nächsten Kanten, Fangen und Reihen; verschieben über diese Maße.
- Ein Profil, das die Vorschau eines offenen Extrude/Rotieren zudeckt: ein Klick auf die Vorschau darüber nimmt es
  heraus (Punkt im Werkzeugkörper → nächstes gewähltes Profil, beim Rotieren über seinen Kreis um die Achse).
- Feature unter einer Skizze löschen: die Skizze hängt an dieselbe Fläche im Zustand davor (eine Rundung oder Fase am
  Rand ändert die Größe der Fläche, dann genügt dieselbe Ebene). Gibt es die Fläche davor nicht, bleibt die Skizze an
  ihrem Platz, bekommt eine Warnung in der Timeline („Fläche weg“, „Stimmt so“ bestätigt) und ein Hinweis sagt es.
- Werkzeug-Hinweise unter dem ViewCube erscheinen weiter nur bei aktivem Fenster. Die Tests (eigenes Home) schalten
  das in `harness.py` ab und sehen sie so auch am Desktop ohne Fokus.

Beim vollen Testlauf danach aufgefallen, schon vor dieser Runde rot (je mit bestehendem Test):
- Der automatische Cut (ed28bd4b) prüfte Körper aller Komponenten: ein Klotz in einer neuen Komponente auf der
  Grundplatte wurde zum Cut statt zum eigenen Körper (`test_joint`). Jetzt nur Körper der eigenen Komponente.
- Seit das Hauptmaß beim Öffnen gleich den Fokus hat (ea2e3c74), setzte ein Klick hinein nur den Cursor, und Tippen
  hängte an den alten Wert an („5.00 mm25“, `test_sketch_tools`). Der erste Klick in ein so fokussiertes Feld wählt
  jetzt alles.


## FreeCAD-Erbe: Fehler, Upstream-Fixes, Abhängigkeiten (Analyse 2026-11-18)

Anlass: Die Fehler aus dem Alltag vom 17.11. lagen fast alle im übernommenen FreeCAD-Code (Abhängigkeitskreis über
externe Kanten, verschachtelter Sequencer baut die Eingabesperre ab, zweiter OK-Klick während der Neuberechnung,
Dauer-Neuzeichnen durch ignorierte SoDepthBuffer-Felder). Deshalb einmal systematisch gesucht:

- **MyCAD-Code**: was `Mod/Design` tatsächlich von FreeCAD nutzt (`Part::TopoShape` mit Fillet/Chamfer/Boolean/Refine/
  ThickSolid/Draft/Loft/Helix/Defeaturing, Sketcher mit planegcs, `PartDesign::Hole`, Attacher, Materials, STEP-Import
  über `TopoShape.read`, STEP-Export über `ImportGui.export`, STL über `Mesh.export`), dazu Speichern, Eingabesperre,
  Zeiger-Umrechnung.
- **FreeCAD-Upstream**: alle 432 Commits von unserer Basis `e9b474306f` bis `51089c6` (17.11.2026), 133 davon in
  übernommenen Pfaden. Bei jedem unten genannten Fix ist geprüft, dass die fehlerhafte Stelle bei uns noch so steht.
- **FreeCAD-Issues**: alle 3.526 offenen, gefiltert auf Fehler in Bereichen, die MyCAD nutzt (~1.100); bestätigte,
  Abstürze, Regressionen und Performance einzeln gelesen.
- **Abhängigkeiten** im Container (Arch-Archiv vom 09.11.2026): OCCT 7.9.3, Coin 4.0.4, Qt/PySide 6.12.0. FreeCAD
  selbst baut inzwischen mit OCCT 8.0.1 und Coin 4.0.10.

Vorschlag zur Reihenfolge: U1 (Datenverlust), dann U2 und U3, dann die Upstream-Fixes aus U10–U16 (klein, je ein
Commit), dann U20 (OCCT 8) mit Messung, der Rest nach Bedarf. Wie in 4.5: je Punkt Test, Status hier, ein Commit.

**In MyCAD bestätigt (Code gelesen)**

| Nr. | Punkt | Abhilfe | Status |
|---|---|---|---|
| U1 | **Speichern kann die Design-Datei verlieren.** MyCAD schaltet Sicherungsdateien ab (`CreateBackupFiles=false`, `Shell.cpp`). Dann löscht `BackupPolicy::apply` zuerst die `.mycad` und benennt erst danach die temporäre Datei um (`App/BackupPolicy.cpp`). Endet MyCAD dazwischen (Absturz, kill, Strom weg), fehlt die Datei; übrig ist nur `<name>.mycad.<UUID>`. Bei Speichern alle 2 s ist das Fenster ständig offen. Ohne `fsync` vor dem Umbenennen kann die neue Datei nach Stromausfall leer sein. Upstream ähnlich FreeCAD#33493 (offen, dort mit Sicherung) | Ohne Löschen direkt umbenennen (`rename` ersetzt unter Linux atomar), vorher Datei und Ordner `fsync`. Test: Prozess zwischen Schreiben und Umbenennen beenden, danach muss die alte oder die neue Datei vollständig da sein | erledigt 2026-11-18: ohne Sicherung wird nichts mehr gelöscht, die temporäre Datei ersetzt die Design-Datei per rename (atomar), vorher fsync der Datei, danach des Ordners; beide Wege (Zeitstempel und Standard). `test_save_atomic` sieht dem Ordner per inotify zu: die Datei wird nie gelöscht, nur ersetzt |
| U2 | **Eingabesperre mit Lücken.** Während einer Neuberechnung (`ProgressBar::eventFilter`) sind Klicks, Tasten, Kontextmenü und `NativeGesture` gesperrt, Mausrad, Touch (`TouchBegin/Update`) und Qt-Gesten (`QEvent::Gesture`) aber nicht. Zoom macht bei MyCAD einen Strahl-Pick in eine Szene, die gerade umgebaut wird. Gleiche Fehlerklasse wie der Absturz vom 17.11. und FreeCAD#30179 (Rechtsklick während des Ladens → SIGSEGV), FreeCAD#31313 (Absturz in der Gesten-Navigation) | `test_reentrancy` um Mausrad und Trackpad-Gesten erweitern; wird er rot, die Ereignisse in die Sperre aufnehmen | erledigt 2026-11-18: Mausrad, TouchBegin/Update und Qt-Gesten sind in der Sperre (Ende und Abbruch einer Berührung kommen durch, sonst bliebe sie hängen); `test_reentrancy` dreht das Mausrad mitten in einer Rechnung |
| U3 | **Zeiger trifft bei gebrochener Skalierung daneben** (KDE/Wayland 125 %, 150 % …). `InputDevice::toDevicePixelPosition` spiegelt Y in logischen Pixeln und multipliziert erst danach, der Viewport ist aber in gerundeten Gerätepixeln angelegt. Picken, Fangen und Vorauswahl liegen ein bis mehrere Gerätepixel neben dem Cursor. FreeCAD#32898, Fix als PR #32899 (offen) | PR übernehmen (erst skalieren, dann spiegeln); Test mit `QT_SCALE_FACTOR=1.5`: Pick auf eine 1-px-Kante | erledigt 2026-11-18: PR #32899 übernommen (erst skalieren, dann spiegeln, gegen die Höhe, mit der QuarterWidget den Viewport anlegt); gtest `InputDevicePosition` mit 150 %: jede Position im Viewport, unterste Zeile auf Gerätezeile 0 |
| U4 | **Rundung, Fase, Schale stürzen bei unmöglichen Werten ab statt Fehler zu melden.** OCCT-Segfaults lassen sich nicht abfangen. FreeCAD#33698 (unmögliche Rundung → Absturz, auch mit OCCT 8.1-dev), #23818 (Fase an Kante neben Rundung), #25868 (Radius ändern), #29352/#22921 („alle Kanten“), #20085 (Rundung friert ein), #12522 (Rundung frisst Speicher) | Testdateien aus den Tickets in `test_fuzz` aufnehmen (Rundung/Fase/Schale mit zu großen Werten); wo es knallt, vor OCCT prüfen (Radius gegen Kantenlänge und Flächenbreite, Schalendicke gegen Höhe, vgl. #25050) und als erklärten Fehler (10.2) melden | geprüft 2026-11-18: kein Absturz, weder mit OCCT 7.9.3 noch mit 8.0.1 (U20). `test_impossible`: Rundung breiter als die Fläche, alle Kanten mit mehr als halber Dicke, Rundung schrittweise bis unmöglich, Fase neben Rundung, alle Kanten zu groß gefast, Schale dicker als das Teil. Jeder Fall meldet einen Fehler (bzw. rechnet), der Körper behält die letzte gelungene Form. Vorab-Prüfungen erst, wenn ein Fall abstürzt (Test bleibt als Wächter, auch für U20) |
| U5 | **Refine an Bohrungen und Taschen.** MyCAD ruft `makeElementRefine` an sechs Stellen und nutzt `PartDesign::Hole`. Offen upstream: „Removing splitter failed“ bei mehreren bzw. Gewindebohrungen (FreeCAD#15353, #17802), Refine bringt Wände zurück (#22737), Rundung scheitert auf verfeinerter Form (#16654) | In `test_fuzz` mehrere Bohrungen mit Gewinde nebeneinander; scheitert Refine, ohne Refine weiterrechnen und warnen statt den Schritt rot zu machen | geprüft 2026-11-18: sieben Gewindebohrungen M5 nebeneinander rechnen mit Refine sauber (`test_impossible`); kein Eingriff nötig |
| U6 | **Umlaute im STEP-Export.** OCCT schreibt Namen roh als UTF-8 statt `\X2\…\X0\`; „Gehäuse“ wird in anderen CAD-Programmen zu Zeichensalat oder die Datei lässt sich nicht öffnen. FreeCAD#33914, Fix nur in OCCT (PR Open-Cascade-SAS/OCCT#1742) | Bis OCCT es kann: Namen vor dem Export selbst nach ISO 10303-21 kodieren; Test: Körper „Gehäuse“ exportieren, Datei enthält nur ASCII | erledigt 2026-11-18: `DesignExport.write_step` schreibt nach dem Export reines ASCII (Nicht-ASCII als `\X2\…\X0\`, außerhalb der BMP `\X4\`); der Export-Befehl nutzt es (`test_export`: „Gehäuse“ kommt als `Geh\X2\00E4\X0\use` an, Datei bleibt lesbar) |
| U7 | **STEP-Rundreise mit Komponenten.** FreeCAD#25150: Export lässt die Placement weg (Teile in KiCad falsch gedreht/verschoben); #20889: Rundungen kommen im STEP falsch an (OCCT, hoch priorisiert) | Test: Komponente mit Versatz und Drehung plus Rundungen exportieren, wieder einfügen, Volumen und Lage vergleichen | erledigt 2026-11-18: bestätigt, der Export schrieb gar keine Lage (weder Komponente noch eigene). `write_step` exportiert Körper mit Lage als vorübergehende Kopie, deren Geometrie selbst in Weltlage steht (starr, Zylinder bleiben Zylinder), mit Name und Aussehen des Originals (`test_export`: Komponente verschoben und gedreht, mit Rundungen; Volumen und Lage stimmen) |
| U8 | **Wird MyCAD mit der Zeit langsamer?** FreeCAD#29376 (Rechner nach 5–30 min zäh, schlimmer im Sketcher mit projizierter Geometrie, auch KDE/Wayland) und #29636 (Verzögerung wächst über Stunden). Ein Teil davon dürfte das Dauer-Neuzeichnen sein, das MyCAD am 16.11. behoben hat (db6921d4) | Dauerlauf: `test_fuzz` 30 min in einem Prozess, Bildzeit und Speicher am Anfang und Ende messen; Grenze im Test festhalten | erledigt 2026-11-18: `test_endurance` (in der Suite 1 min, `ENDURANCE_MINUTES=30` für den Dauerlauf). Bildzeit bleibt gleich, MyCAD wird nicht langsamer. Speicher je geschlossenem Design 9,2 → 1,35 MB: mit heaptrack gefunden, dass MyCADs Körper-Shading seine Texturen (Umgebung, Fotoscans) je GL-Kontext hochlud und beim Schließen einer Ansicht nur den Eintrag vergaß, die Textur aber in der gemeinsamen GL-Gruppe liegen blieb (~6 MB); jetzt eine Textur je Gruppe, für alle Ansichten. Dazu hielt der Kontaktschatten die Szene jeder geschlossenen Ansicht fest (~1,8 MB). Rest 1,35 MB in Qts Framebuffern je Ansicht. Testgrenze 3 MB je Design |
| U9 | **Division im Maßfeld.** FreeCAD#33388 (Blocker, Regression): „10/2“ im Maßfeld ergibt „incompatible unit“, weil das Feld „10/2 mm“ liest. Betrifft „Maß am Maß eintippen“ (11.1). Fix upstream offen (PR #33728, #34068) | Test im Maßfeld: `10/2`, `10*2`, `(10+2)/2`, `10 mm/2`; wenn rot, Einheit erst nach der Rechnung anhängen | geprüft 2026-11-18: bei uns kein Fehler; Qt-Test `test_ArithmeticInLengthField` (`10/2`, `10*2`, `(10+2)/2`, `10 mm/2`, `10+2.5` im Längenfeld) grün, bleibt als Wächter |

**Upstream-Fixes nachziehen** (FreeCAD nach `e9b474306f`; Stelle bei uns unverändert geprüft; „M“ = Datei hat MyCAD
schon geändert, also von Hand einarbeiten statt `git apply`)

| Nr. | Commit | Was er behebt | Status |
|---|---|---|---|
| U10 | `ba8ded0` (`Gui/Application.cpp`, M, 2 Zeilen) | Cursor dreht nach dem Start unter Wayland lange, weil zwei Hilfs-Labels kurz als eigene Fenster aufgehen (`show()` statt `ensurePolished()`) | übernommen 2026-11-18 (a93f4ef2) |
| U11 | `920d147` (`Gui/NotificationArea.cpp`) | Hänger: eine Qt-Warnung beim Anzeigen einer Meldung (unter Wayland „This plugin does not support raise()“) läuft in dieselbe Sperre zurück | übernommen 2026-11-18 |
| U12 | `33adf61` (`Gui/SoDatumLabel.cpp`, M) | Geisterlinien an Maßen (Durchmesser an Bögen): das Feld wird nie verkleinert, alte Punkte bleiben stehen | übernommen 2026-11-18 (fcc178ad) |
| U13 | `44a651a` (`GestureNavigationStyle`), `ec5a304` (`Gui/Tree.cpp`, M) | Absturz der Gesten-Navigation, wenn ein verzögerter Klick einen Maß-Dialog öffnet (MyCAD bietet „Gesture“ an); Absturz bei wiedereintretendem `clearSelection` | übernommen 2026-11-18 (5c857225, ec5a304 per CRLF-angepasstem Patch) |
| U14 | Sketcher: `56062b6`, `c3fa28b`, `5b76ae4`, `02a1de6`, `8df06f6`, `95862d4` (meist M) | Null-Längen-Maße stabil (mit a0058bfb abgleichen); redundante Bedingungen gehen an den Entferner bzw. Benutzer statt still verworfen zu werden (vgl. FreeCAD#23189 „redundante Bedingung löschte alle Maße“); ungültiger Bedingungs-Index; Bearbeitung auf-/abbauen nur einmal; Polylinie verliert nach Rundung den letzten Punkt; Kegelschnitt teilen behält Hilfsgeometrie | übernommen 2026-11-18, alle sechs (56062b6 verträgt sich mit a0058bfb: dort Wert 0 im Dialog, hier welche Bemaßung bei deckungsgleichen Punkten); Unit-Test aus 95862d4 mit |
| U15 | `b91dff9`, `cd97347` (`PartDesign/App/FeatureHole.cpp`, `FeatureAddSub.cpp`) | Gewindebohrung mit einem vereinigten Werkzeug (35 % schneller, Vorschau 67 %, 22 % weniger Speicher; Neuberechnen 19 % langsamer, also messen); Vorschau ohne zweite Schnittberechnung (Vorschau 30 % schneller) | nicht nötig (2026-11-18): MyCADs Bohrung nutzt von `PartDesign::Hole` nur die Normtabellen, Werkzeug und Gewinde baut sie selbst |
| U16 | `219c993` (`Gui/Quarter/EventFilter.cpp`, M) | Mausbewegungen zusammenfassen: höchstens zwei Szenendurchläufe je Schub. Hilft großen Skizzen und Szenen (vgl. FreeCAD#27319, #32971) | übernommen 2026-11-18 (von Hand neben MyCADs Cursortasten-Ausnahme eingearbeitet); alle maus-lastigen GUI-Tests grün (Ziehen, Maße, Skizze, Scribble, Bohrung per Klick, große Skizze, Bildrate) |
| U17 | `b64d77b` (`Base/Reader.cpp`), `f5823b9` (`Part/App/Geometry.cpp`) | Sicherheit beim Öffnen fremder `.mycad`: XML-„Billion Laughs“ und Bezier-Kurve mit unsinniger Polzahl (Speicher) | übernommen 2026-11-18, beide (mit Unit-Test zu Reader) |
| U18 | `80df03c`, `0cafef1`, `636365f` | Hänger bei Kamerafahrt mit Dauer 0; hängender Zeiger aus `getUserParameterTemplatePath()`; fehlendes Include für PySide 6.12 (unser Stand) | übernommen 2026-11-18: 80df03c, 0cafef1; 636365f war schon in Phase 1 drin |
| U19 | PR FreeCAD#30919 (offen) | Lesen außerhalb des Speichers beim Öffnen einer Skizze (Achsenkreuz), gelegentliche Abstürze; FreeCAD#30914 | übernommen 2026-11-18 (der Teil, der noch fehlte): vor jedem Zieh-Schritt gleicht die Skizze die Bedingungen des Lösers neu ab, ein Referenzmaß kann sein Constraint-Objekt mitten im Ziehen ersetzen (Use-after-free). Den Achsenkreuz-Teil hatte MyCAD schon anders gelöst. Mausbewegung in 10.000 Elementen weiter 1,5 ms (`test_big_sketch_ui`); PR upstream noch offen |

Nicht übernehmen: Material-Fixes `9eb48c6`…`ede34e7` (Vergleich, Prüfung, Lizenzfelder, Fehlertexte; MyCAD holt
Materialien nur per UUID aus dem `MaterialManager`), PartDesign-DressUp/Body-Fixes `06f3dd6`, `a76e067`, `b8c7f16` (MyCAD rundet über `TopoShape`,
nicht über PartDesign-Bodies), `fffb6ee` (MyCAD ruft `ImportGui.export` direkt, Farben gehen nicht verloren).

**Abhängigkeiten**

| Nr. | Punkt | Abhilfe | Status |
|---|---|---|---|
| U20 | **OCCT 7.9.3 → 8.0.x.** Arch liefert kein OCCT 8; FreeCAD baut damit, unser Code hat die Versionsweichen schon (`OCC_VERSION_HEX >= 0x080000`). OCCT 8.0 behebt u. a. Abstürze in `ChFi3d` (Rundung/Fase an Ecken nach Booleans, an Ellipsen), Hänger in `MakeFillet::Add`, Segfault bei Fuse an Lofts, Absturz in `PipeShell`, Schalen-Regression, Absturz in `UnifySameDomain` (= Refine), STEP-Import-Abstürze und -Hänger; Booleans, B-Splines und STEP sind schneller. Risiken: Dateien mit unendlicher Geometrie lassen sich nach 8.0.1 nicht mehr öffnen (FreeCAD#33058, OCCT#1560); STEP-Import mit Torus-Buckeln bleibt (FreeCAD#34326, OCCT#1652) | OCCT 8.0.1 (oder 8.0.2) im Container selbst bauen, dazu `install.sh`/AppImage. Vorher alle Testdateien und eigene Designs laden, volle Testsuite und `test_performance` vorher/nachher | erledigt 2026-11-18: OCCT 8.0.1 im Container aus den Quellen (ohne Draw). Einzige Code-Änderung: `TopTools_ListIteratorOfListOfShape` → `TopTools_ListOfShape::Iterator` (geht mit 7.9 und 8). Gemessen gleiche Arbeit vorher/nachher: Booleans 0,99 → 0,87 s, STEP hin und zurück 1,03 → 0,89 s, Rundung 11 → 8 ms, B-Spline-Loft 80 → 76 ms; alle Design-Tests 72,8 → 43,0 s. Volle Suite grün, `test_impossible` stürzt auch mit 8.0.1 nicht ab. Image 4,1 statt 4,6 GB; das alte bleibt als `mycad-dev:occt7` |
| U21 | **Coin 4.0.4 → 4.0.10.** 4.0.6 „EGL und GLX unter Wayland korrigiert“, 4.0.8 Umgehung für einen Intel-Treiberfehler bei der GL-Versionsprüfung (der Container nutzt die Intel-iGPU), 4.0.10 robusterer Parser. Arch hängt bei 4.0.4, FreeCAD bündelt 4.0.10 | Mit U20 zusammen im Container bauen; Pivy dagegen prüfen | erledigt 2026-11-18: Coin 4.0.10 und Pivy 0.6.11 im Container aus den Quellen. Pivy braucht für das SWIG in Arch einen kleinen Header, der Python-2-Namen (PyInt_*, PyString_*) auf Python 3 abbildet. Dazu heaptrack im Image (für U8) |

**Weitere offene FreeCAD-Fehler im Blick** (MyCAD nutzt den Bereich, aber noch nicht als Fehler gesehen; erst handeln,
wenn es im Alltag auftaucht, dann Test aus dem Ticket):

- Skizzen-Löser: Freiheitsgrade falsch gezählt (FreeCAD#15850, #8324, #11899; daran hängt der orange Punkt); Kippen
  beim Bemaßen (#10890, #23221, #33872 „Rechteck mit Rahmen“); DogLeg scheitert beim Ziehen Bogen + Linie (#32859);
  gedrehtes Rechteck mit Formel nicht lösbar (#33575) und Winkel per Formel löscht Bedingungen (#33453), beides
  wichtig für Parameter aus der Notiz (10.4); Bedingungsnamen mit Leerzeichen (#5750); große Ellipse (#30691).
- Gewinde/Helix: langsam bis Absturz bei vielen Gängen (#18367, #29949), Refine stört Gewinde (#17846).
- STEP-Import aus dem Netz: Speicher-DoS mit präparierten Dateien (#31724); importierte Teile langsam beim Drehen
  (#26148).
- Darstellung: große Koordinaten wackeln (float in Coin, #6036; betrifft DXF mit Landeskoordinaten);
  Kopieren/Einfügen unter Wayland (#15198; die Sketcher-Zwischenablage läuft über `QClipboard`).

**Zurückmelden (freiwillig):** Eigene Fixes, die FreeCAD noch fehlen und dort offene Tickets betreffen könnten:
Sequencer-Sperre bei verschachtelten Fortschritten (cf7c4f78), doppelter OK-Klick im TaskView (4d25e896),
Dauer-Neuzeichnen offener Skizzen (db6921d4, vermutlich Teil von FreeCAD#29376), Zoom-Grenzen (a3c24152, vgl. #29619).

## Hakeliges im Alltag (2026-11-18)

Was sich bei der Arbeit mit MyCAD umständlich oder träge anfühlt, gesammelt aus Rückmeldungen des Benutzers und aus
Messungen. Nichts davon ist umgesetzt; je Punkt wie in 4.5: Test, Status hier, ein Commit.

| Nr. | Punkt | Abhilfe | Status |
|---|---|---|---|
| H1 | **Druckansicht zeigt nicht, dass sie an ist** (Rückmeldung Benutzer). Ein Klick auf „Print View“ oben in der Leiste schaltet sie ein, der Knopf sieht danach aber aus wie vorher. Dass man noch einmal klicken muss, um sie zu verlassen, steht nur im Tooltip. Ursache: `Design_PrintView` ist ein einfacher Befehl ohne Umschaltzustand (`Commands.cpp`), die Leiste zeigt gedrückte Knöpfe aber schon an, wenn die Aktion umschaltbar ist (`Shell.cpp`, `setCheckable`/`setChecked`), so wie „Construction“ in der Sketch Palette | 1) Knopf bleibt gedrückt, solange die Druckansicht an ist (umschaltbare Aktion, Zustand folgt `DesignGui::printView()`, auch wenn sie anders verlassen wird). 2) In der Legende der Druckansicht unten rechts (`PrintLegend`, dort stehen schon „Choose Bottom Face“ und „Print“) ein Knopf „Druckansicht verlassen“, wie „Finish Sketch“ in der Sketch Palette. Test: Klick → Knopf gedrückt und Legende mit Verlassen-Knopf; Verlassen-Knopf → Ansicht aus, Knopf nicht mehr gedrückt | erledigt 2026-11-18: „Print View“ ist eine umschaltbare Aktion, der Knopf bleibt gedrückt, solange die Ansicht an ist (Zustand folgt `setPrintView`, auch wenn sie anders verlassen wird); die Legende hat „Exit Print View“ (`test_print_view_toggle`). Hilfe EN/DE, Wiki |
| H2 | **Blinkender Textcursor zeichnet die 3D-Ansicht neu.** Gemessen (2026-11-18, WSL/Xvfb): Hat ein Feld in einem Glas-Panel den Fokus (Maß im Extrude-Dialog, Notiz), wird die Ansicht 2× pro Sekunde neu gezeichnet, im Takt des Cursors (6 Bilder in 3 s Ruhe; ohne Fokus 0). Die Panels liegen über der 3D-Ansicht, jedes Neuzeichnen eines Panels zieht die ganze Ansicht samt Weichzeichner mit. Kostet Akku und macht große Modelle zäh, solange ein Feld offen ist. Dieselbe Ursache steckt hinter den Hinweisen „MyCAD kam 10 s lang nicht zur Ruhe“ in `test_intent`, `test_notes`, `test_note_config_ui` und `test_lost_profile` | Nur den Bereich des Feldes neu zeichnen, ohne die 3D-Szene neu zu rendern (gemerktes Bild der Ansicht als Hintergrund), oder den Cursor in Glas-Panels nicht blinken lassen. Test: Feld fokussiert, 3 s Ruhe, höchstens 1 Bild. Dazu „kam nicht zur Ruhe“ in der Testumgebung zum Fehler machen (Ausnahme per `# log-ok`, z. B. Gelenk-Animation) | erledigt 2026-11-18: der Textcursor blinkt in MyCAD nicht mehr (FreeCAD-Einstellung `EnableCursorBlinking`, einmalig aus; wer will, schaltet sie wieder ein): 0 Bilder in 3 s Ruhe mit offener Notiz (`test_cursor_calm`). „kam nicht zur Ruhe“ ist im Harness ein Fehler, außer der Test erlaubt es mit `# log-ok: nicht zur Ruhe` |
| H3 | **Eine Änderung zeichnet die Ansicht 7-mal neu.** Gemessen an 20 Körpern mit Rundungen: Maß ändern → 4 Neuzeichnungen in den ersten 0,8 s, das automatische Speichern 2,7 s später → noch 3. Die Pausen sind alle Zeichnen, keine blockierende Arbeit: Speichern ~100 ms, Versions-Snapshot 9 ms (Testumgebung, rund 3- bis 4-mal langsamer als der Desktop). Auf echter GPU sind kleine Modelle schnell, mit großen wächst jedes überflüssige Bild mit. Das automatische Speichern wartet nur auf losgelassene Maustasten; Drehen per Trackpad oder Zoomen mit dem Mausrad kann es mitten in der Bewegung treffen. Bei einer großen Skizze (10.000 Elemente) dauert das Speichern selbst 1,2 s in der Testumgebung, also spürbar bei jedem Speichern. Die Testumgebung schaltet „Immer gespeichert“ ab (`harness.py`), kein Test sieht diese Effekte | Herausfinden, wer die einzelnen Bilder anstößt (Form neu, Kontaktschatten nach 400 ms, Timeline-Neuaufbau nach 50 ms, Titel/„Gesichert“ nach dem Speichern, Vorschaubild) und zu einem Bild zusammenfassen. Speichern nicht während Trackpad-Gesten, Mausrad oder Tippen. Test: Maß ändern, Bilder bis zur Ruhe zählen; ein Test mit „Immer gespeichert“ an | erledigt 2026-11-18: gemessen an 20 Körpern, Maß ändern mit „Immer gespeichert“ bis zur Ruhe: 7 → 4 bis 6 Bilder (H2 kein Cursor-Blinken, H5 keine Takte; die Spanne je nachdem, wie die Schritte zeitlich zusammenfallen). Sie zeigen je etwas Neues: Form (sofort), Timeline und Kontaktschatten (400 ms später), Speichern samt „Gesichert“ (nach 2 s). Zusammenlegen hieße den Schatten bei jeder Änderung sofort zu rechnen, teurer als ein Bild. `test_change_frames` meldet mehr als 7. Speichern wartet auf 1 s Ruhe nach Mausrad, Gesten und Tippen (`test_saved_state`). Idee für später, falls große Modelle zäh werden: das 3D-Bild zwischenspeichern, damit Panel-Änderungen die Szene nicht neu rendern |
| H4 | **DXF-Texte gehen beim Einfügen still verloren.** Der Importer legt Texte nur über das Draft-Modul an, das MyCAD nicht hat (`ImpExpDxf.cpp`, Log: `Unable to locate "Draft" module` in `test_dxf_import`, `test_import`). Beschriftungen von Platinen oder Laserteilen fehlen, ohne Hinweis. Der Sketcher kann Text | Texte als Skizzentext übernehmen (Schrift, Höhe, Drehung), oder wenigstens im DXF-Dialog sagen „N Texte nicht übernommen“. Test: DXF mit Text-Ebene | erledigt 2026-11-18: DXF-Texte (TEXT, MTEXT samt Vorlauf, Formatcodes entfernt) kommen als Hilfstext in die Skizze, an Einfügepunkt, Höhe und Drehung, im gewählten Maßstab, in der Schrift des Text-Werkzeugs (Inter, sonst eine Sans). Hilfsgeometrie, damit Beschriftung kein Profil wird (sonst Buchstaben-Löcher in der Platte); sichtbar beim Bearbeiten der Skizze. Der Einfüge-Dialog nennt sie; ohne Schrift sagt er, dass sie fehlen (`test_dxf_import`) |
| H5 | **Panels ziehen mit bis zu 250 ms Verzögerung nach** (aus dem Code, nicht gemessen): Inspector bei Start/Ende eines Werkzeugs (`Shell.cpp`, Polling, weil `ControlSingleton` kein Signal hat), Legende der Druckansicht bei Fenstergröße und Panels (`ViewProviders.cpp`), Messkarte beim Öffnen eines Werkzeugs (`Commands.cpp`). Sichtbar als kurzes Springen nach dem Öffnen eines Werkzeugs | Signal beim Öffnen/Schließen eines Task-Dialogs (z. B. aus `TaskView`) und `QEvent::Resize` statt Takt; danach die drei Takte entfernen | erledigt 2026-11-18: `ControlSingleton::dialogChanged` (beim Öffnen und Schließen eines Task-Dialogs). Inspector, Messkarte und Druck-Legende folgen dem Signal; die Legende dazu der Größe der Ansicht (`CameraFollow`) und Änderungen der Szene (eine Notiz, die später erscheint). Alle drei Takte entfernt (`test_dialog_signal`: Inspector 60 ms nach dem Öffnen da, nach dem Schließen weg) |

## Scribble mit dem Grafiktablett (2026-11-18)

Erster Versuch des Benutzers mit dem Grafiktablett (Design „ConceptKey 0.1“, 222 Striche). Die echten Striche liefen
durch dieselben Funktionen wie in MyCAD: Das Lesemodell liest auch verbundene Schrift sicher („Hallo“ 1,00, „das ist
ein“ 0,96), die Fehler lagen beim Aufräumen davor und danach.

| Nr. | Punkt | Abhilfe | Status |
|---|---|---|---|
| S1 | **Große Schrift wird nie aufgeräumt.** Mit dem Tablet schreibt man auf dem Bildschirm 100–230 px hoch, `looksLikeWriting` ließ nur bis 60 px (höchster Strich 150 px) durch; kleine Wörter in derselben Runde blieben mit roh | Mit Lesemodell zählt ein sicher gelesenes Wort ab 3 Zeichen als Schrift, egal wie groß; 1–2 Zeichen weiter nur schriftgroß (große Zeichnungen bleiben) | erledigt 2026-11-18 (`test_handwriting`: Tablet-Ereignisse mit Druck, x-Höhe 70 px) |
| S2 | **Gleiche Größe nur bis zur nächsten Pause.** Aufgeräumt wird je Schreibrunde (1 s Pause); wer zwischen Wörtern absetzt, bekommt je Wort eine eigene Größe und Grundlinie | `ScribbleTidy::follow`: eine neue Runde übernimmt x-Höhe, Grundlinie und Wortabstand der gelesenen Zeile, an die sie rechts anschließt, bzw. den linken Rand der Zeile darüber | erledigt 2026-11-18 (`scribble_tidy_check`, `test_handwriting`) |
| S3 | **Wörter landen übereinander.** Eine Gruppe weit rechts auf gleicher Höhe ist eine eigene Zeile und wurde an den gemeinsamen linken Rand geschoben („Test“ auf „Das ist ein“) | Zeilen auf gleicher Höhe bleiben, wo sie stehen | erledigt 2026-11-18 (`scribble_tidy_check`) |
| S4 | Kurzes Umranden mit „Fill“ legte eine unsichtbare Füllfläche aus 2 Punkten an | wird verworfen | erledigt 2026-11-18 |
| S5 | **Enge Wortabstände werden nicht angeglichen** („istder“, „derPlan“): Wörter trennt nur eine Lücke ab 0,6 x-Höhe | Wortgrenzen aus dem Lesemodell nehmen (Leerzeichen mit x-Lage in `ScribbleRead::Line::chars`), dann wie andere Wörter auf den gemeinsamen Abstand. Test: eng geschriebene Zeile, nachher gleiche Lücken | erledigt 2026-11-19, anders als gedacht: gemessen liest das Modell in eng geschriebener Schrift selbst kein Leerzeichen („WelleFormRahmen“), und wo es eins liest, trennte das Aufräumen schon nach der Lücke. Es liest aber den Großbuchstaben: ein großer nach zwei kleinen („derPlan“) beginnt ein Wort, dazu sichere Leerzeichen (`ScribbleRead::words` → `ScribbleTidy::Options::word`); vorher klebten die Wörter mit 0 mm aneinander, nachher gemeinsamer Abstand (`scribble_read_check`). Zwei kleine Wörter eng („istder“) bleiben eins, das ginge nur mit einer Wortliste; erst, wenn es an echten Tablet-Strichen stört. Ergänzt 2026-11-19 an echter Tablett-Schrift (`tests/projects/Scribble Test.mycad`, 168 Striche): Lücken im Wort sind dort oft so groß wie zwischen Wörtern, das Aufräumen nach Lücken zerriss Wörter („D as l'st“) und klebte andere zusammen. Ist eine Zeile gelesen, entscheidet jetzt nur die Schrifterkennung über Wortgrenzen (`scribble_tidy_check`). Bleibt: wo sie falsch liest („hferlss“ für „hier los“), stimmen auch die Wortgrenzen nicht; i-Punkt und hohe Striche der letzten Zeile landen als eigene Zeile |
| S6 | **Schönere Buchstaben** (Wunsch des Benutzers). Das Aufräumen lässt die Buchstabenformen bewusst die eigenen (glättet nur Zittern, gerade, gleiche Größe/Schräge/Abstände, gleichmäßige Strichstärke); der Benutzer hatte erwartet, dass die Schrift selbst schöner wird | Zwei Wege, erst Prototyp mit Bildern, dann entscheidet der Benutzer: **a) eigene Schrift, sauberer:** stärker glätten, Häkchen an Strichanfängen und -enden weg, Rundungen runder; bleibt erkennbar die eigene Hand. **b) neu gesetzt:** der gelesene Text wird in einer Handschrift-Schriftart neu geschrieben (wie das Text-Werkzeug, `typedStrokes`); immer schön, aber nicht mehr die eigene Schrift, und ein Lesefehler steht danach sauber da. Bei beiden: Strg+Z holt die rohe Schrift zurück, Schalter in Einstellungen > Stift & Handschrift | geprüft 2026-11-19 an echter Schrift (`tests/projects/Scribble Test.mycad`), beide Wege tragen nicht: a) Häkchen an Strichenden entfernen trifft echte Buchstabenteile („das“ → „dw“, „wie“ → „Ule“, „s“ → „r“), schon stärkeres Glätten allein (0,2 x-Höhe) frisst die engen Bögen der 3-mm-Buchstaben („was“ → „u wu“); b) neu setzen scheitert am Lesen (die Erkennung liest bei dieser Schrift z. B. „hferlss“ für „hier los“, sauber gesetzt stünde das falsche Wort da). Danach (Wunsch des Benutzers): jeder Schritt der Schönschrift einzeln schaltbar, Glätten mit Regler für die Stärke (Einstellungen › Navigation › Stift & Handschrift). Gemessen, was Lesbarkeit kostet (Zeichenfehler der Erkennung, roh 18 %, aufgeräumt 25 %): am meisten das Glätten (3–4 Punkte), Geraderücken, Größe, Schräge je 1–4, Wortabstände 1–2, Strichstärke nichts. Glatter (0,20) gefällt dem Benutzer, kostet 4 Punkte mehr; Standard bleibt 0,10 |
| S7 | **Druck kommt nicht an** (Benutzer, CachyOS/KDE, Huion H640P, 2026-11-18): leicht oder fest geschrieben, der Strich war immer gleich dick | Zwei mögliche Ursachen, erst messen: a) das Tablett meldet keinen Druck an Qt (Treiber/`hid-uclogic`, Gerät ohne Fähigkeit Pressure) oder die Striche kommen als Maus an (dann fest 0,6, `Scribble.cpp` Maus-Zweig); b) die Schönschrift gleicht die Breite nach der Pause zu 80 % an (`ScribbleTidy` `o.width`), dann ist es nur nach dem Aufräumen gleich dick. Fragen an den Benutzer: dick/dünn schon beim Schreiben (vor der Pause)? Druck in Krita o. ä. auf demselben Rechner? Dann: einmalig Gerät und Druckbereich der ersten Tablet-Ereignisse ins Log | erledigt 2026-11-19: gemessen an echter Schrift (`tests/projects`, aus den Strichbreiten zurückgerechnet): Druck kommt an, liegt beim Schreiben aber fast immer bei 0,8 bis 1,0 (Median 0,92), mit dem Fineliner 89 bis 100 % Breite. Eigene Druckkurve fürs Tablett (Druck hoch drei, `penFeel` in Scribble.cpp; Maus unverändert). Nach dem Aufräumen gleicht die Schönschrift die Breite weiter zu 80 % an (gewollt: gleichmäßigere Strichstärke) |

## Grafiktablett: eigene Seite in den Einstellungen (Wunsch 2026-11-18)

Der Benutzer arbeitet mit einem Huion H640P: sechs Tasten am Zeichenbrett, zwei am Stift. Heute hängt deren Belegung an
KDE (Tasten → Tastenkürzel E, V, L, Tab; Seitentaste → Maustaste), MyCAD sieht nur das Ergebnis.

| Nr. | Punkt | Umsetzung | Status |
|---|---|---|---|
| T1 | **Seite „Grafiktablett“ in den Einstellungen**: Modell aus einer Liste wählen, darunter ein Belegungsvorschlag für jede Taste, den man ändern kann | **Modell:** Aufklappliste mit den gängigsten Modellen (Huion H640P, H430P, H950P, H1060P, Inspiroy Dial/Keydial; Wacom Intuos S/M, One; XP-Pen Deco 01/Mini7, Star G640 …) und „Anderes“; ein angeschlossenes Tablett wird am Gerätenamen erkannt und vorgewählt. **Belegung:** je Taste eine Zeile (Zeichenbrett 1–6 bei der H640P, Stift unten/oben, je nach Modell mehr oder weniger) mit Aufklappliste der Aktionen fürs Scribble: Radierer (an/aus oder solange gedrückt), Auswählen, Rückgängig, Wiederholen, Stift/Fineliner/Marker, nächste Farbe, Nur das Blatt, Gerade aufs Blatt, Ansicht drehen/verschieben, Nichts. Vorschlag H640P: Zeichenbrett Rückgängig, Radierer, Auswählen, Nur das Blatt, Wiederholen, Senkrecht ansehen; Stift unten Ansicht drehen, oben Radierer solange gedrückt. „Vorschlag wiederherstellen“. Eine Taste drücken hebt ihre Zeile hervor (so findet man, welche welche ist). **Technik:** libinput wie bei den Touchpad-Gesten (`Settings.cpp`): `LIBINPUT_EVENT_TABLET_PAD_BUTTON` und `…_TABLET_TOOL_BUTTON`, Gerätename für die Erkennung. Belegt KDE dieselben Tasten noch mit Kürzeln, löst eine Taste doppelt aus: die Seite sagt das und wie man es in KDE ausschaltet, oder MyCAD überhört das Kürzel direkt nach einer selbst gelesenen Taste. **Vorher:** Prototyp der Seite mit Bildern (MyStyle, hell und dunkel), Benutzer entscheidet. **Tests:** Zuordnung Modell → Tasten → Aktionen ohne FreeCAD; GUI-Test der Seite (Modell wählen → Vorschlag, ändern bleibt nach Neustart); am echten H640P von Hand | Prototyp steht (2026-11-19, claude.ai-Canvas „Grafiktablett-Einstellungen“, hell, dunkel und Modell nicht in der Liste: Tasten lernen per Druck); Benutzer entscheidet. Die H640P hat 6 Tasten am Tablett (Benutzer), Vorschlag für 5 und 6: Wiederholen, Senkrecht ansehen; gegen MyStyle § 14 geprüft (Fenster wie `QFrame#Window` ohne Glas, Radien und Schrift aus Tokens). Entschieden (2026-11-19): Seite wie im Prototyp; MyCAD überhört das KDE-Kürzel direkt nach einer selbst gelesenen Taste (die Seite erklärt das, KDE-Belegung bleibt für andere Programme). Umgesetzt 2026-11-19 (bb7e88ba, 24bfd320): Seite Einstellungen › Tablett, Tasten am Tablett per libinput (Zugriff per pkexec-Regel nur für Tablett-Tasten), Stift-Tasten über Qt, KDE-Kürzel 150 ms nach einer selbst gelesenen Taste überhört; `tablet_keys_check`, `test_tablet_settings` (CI) grün. Am echten H640P offen: kommt die selbst gelesene Taste vor dem KDE-Kürzel an, und meldet Qt die untere Stift-Taste als Mitte? |
