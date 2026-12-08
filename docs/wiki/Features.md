# Features

Everything MyCAD can do, on one page. Every tool also has an article in the built-in help (**Help** at the bottom left, **F1** over a tool,
or search for it with Ctrl+K).

![What MyCAD can do](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/start_overview.gif)

---

## Interface

- **Liquid Glass**: toolbar, browser, window buttons and panels float as glass above the model. A slider in Settings goes
  from Ultra Clear to Tinted.
- **Light, Dark, Automatic**; Increase Contrast, Reduce Transparency, Reduce Motion.
- **English or German**, with the terms of the German Fusion 360.
- **Start page** with recent designs and your projects folder, large previews and search; right-click a design to
  rename or delete it.

  ![Start page](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/file_start_page.gif)

- **New from Template** on the start page: box with lid, wall bracket, PCB enclosure, spacer, cable clip. The sizes
  stand in a note, one per line; change a number, press Enter, and the design follows.

  ![Templates](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/start_templates.gif)

- **Compact toolbar** with the tools you use most; a heading such as **CREATE ▾** opens the whole group as a grid with
  names. **Tools at the selection:** click a face, an edge or a profile and the tools that fit float right above it.

- **Browser** with eye icons to show and hide, rename in place (F2), the design name renames the file too, and
  **Saved** at the bottom when everything is on disk.

  ![The browser](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/browser.gif)

- **Command search** with **Ctrl+K**: finds commands, bodies and sketches; forgives typos; understands English, German
  and words from other CAD programs (*pad*, *pocket*, *push pull*). The ones you used last are at the top.
- **Intent instead of a command:** Ctrl+K understands *4 holes M3 in the corners, 5 mm from the edge* (also in German,
  or with Ø3.4); the first hit says what it understood, Enter opens the holes with their preview. Also *edges 2 mm
  fillet* (selected edges), *all edges 1 mm chamfer*, *6 holes M4 on a 40 mm circle* (bolt circle) and *5 holes M3 in
  a row, 10 mm apart*; every sentence works in English and German (*6 Löcher M4 auf Lochkreis 40*). Bodies and moves
  by sentence too: *Box 40 x 30 x 10*, *Cylinder Ø20 x 30*, *Shell 2 mm*, *10 mm up*.
- **Ask the model** in Ctrl+K: *Why is this red?* names and selects the step that does not compute, *What depends on
  this?* selects everything that uses the selected sketch or step.

  ![Search](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/search.gif)

- **Built-in help** with 106 articles, a clip for each, search, an overview and two tutorials; **F1** opens the article
  for the tool under the mouse.

  ![Help and F1](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/help.gif)

- **Coming from Fusion?** A help page maps its terms and keys; Ctrl+K knows Fusion's words (*offset face*, *change
  parameters*).

  ![Switching from Fusion](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/start_from_fusion.gif)

## Sketching

- Draw: line, polyline, rectangle, circle, arc, slot, polygon, B-spline, conic, point, text; project model edges into the
  sketch.
- Modify: fillet, trim, extend, split, offset, mirror, pattern, move, scale.
- One **Dimension** tool that works out from the selection what to measure, typed right on the dimension (Tab jumps to
  the next one, no window); constraints coincident, horizontal,
  vertical, parallel, perpendicular, tangent, equal, symmetric, fix.

  ![Dimension](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/sketch_dimension.gif)

- **Sketch Palette:** Look At, Slice (cut away what's in front of the sketch), Grid, Snap, Construction, Finish Sketch.
- **What's missing:** the palette says how many dimensions the sketch still needs; one click adds them by intent
  (symmetric when centered on the origin, then sizes, then the distance to the origin). Show What Can Move selects
  what is still free.

  ![Sketch Palette](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/sketch_palette.gif)

- **Pen in the sketch:** with a pen tablet, strokes become sketch lines, circles and rectangles; scratch over lines to
  delete them, a tick finishes the sketch.
- Every closed region is its own profile: two circles inside each other, click the ring, extrude, and you have a tube.

  ![Sketching basics](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/sketch_basics.gif)

## Solids

**Create:** Extrude · Revolve · Sweep · Loft · Rib · Web · Emboss · Box · Cylinder · Sphere · Torus · Coil ·
**Standard Part** · **Gear** · **Gears** · **Hinge** · **Living Hinge** · **Flexure** · **Snap Hook** · **Snap Recess** · **Kerf Bend** · Hole · **Screw Here** · Thread · Pattern ·
Mirror · **Stamp** · **Photo to Sketch** · **Code Step**

**Modify:** Press Pull · **Fit** · **Remove Face** · Replace Face · Split Face · Fillet · Chamfer · Shell · Draft ·
Combine · Split Body · Move · Align · Scale

**Construct:** Offset Plane · Plane at Angle · Midplane · Plane · Axis · Point

**Inspect:** Measure · **Size Comparison** · Section Analysis · **Will It Hold?** · **Check References**

**Print:** **Print View** · **Will It Hold?** · Suggest Orientation · Choose Bottom Face · Split for Printing · Fit · **Printer Test** ·
Export · Print

Worth knowing:

- **Extrude:** one side, symmetric, two sides, up to an object, through all; with a taper angle and as a thin wall.
  Click a flat face of a body and extrude it, like Press Pull.

  ![Extrude](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Extrude.gif)

- **Hole by click:** snaps to the middle of the face or the centre of a round face, otherwise to 0.5 mm, and is
  dimensioned to the two nearest edges; more clicks while the panel is open add more holes, the same edge distance
  snaps and binds them into a row.
- **Gridfinity Bin from Photo** (CREATE): tools photographed on paper (several at once) become a Gridfinity bin with a
  pocket, play and a finger notch for each; 42 mm grid, 7 mm units, standard stepped feet, optional magnet holes;
  sizes in a note.
- **Photo to Sketch** (Import a PNG or JPG, or Ctrl+K): a flat part photographed on plain paper becomes a sketch to
  scale, outline and holes (round ones as circles). On a whole A4 sheet the photo may be taken at an angle: it is
  straightened and needs no input; on grid paper the squares set the scale, otherwise you type its real width.
- **Connect Phone** (FILE): a QR code opens a small page on the phone, only in your own Wi-Fi and only with the
  one-time key in the code. **Take Photo** sends the photo straight into Photo to Sketch; **Place on the Table** stands
  the design at 1:1 in AR (iPhone: AR Quick Look, Android: Scene Viewer), always as it is right now. Closing the
  window ends the connection and deletes the photos.
- **Check References** (Ctrl+K, or the menu of a step with a warning): every uncertain reference in one list.
- **Web** from lines, arcs and splines from wall to wall; a circle becomes a ring wall on the floor (e.g. around a
  screw post).
- **Cuts across components:** an extrude cut goes through bodies of other components too, wherever they sit.
- **Holes by standard:** ISO metric, ISO metric fine, UNC, UNF; clearance hole (fine/medium/coarse) or tapped hole;
  counterbore or countersink matching the screw (ISO 4762 socket head, ISO 10642 countersunk, ISO 7380 button head);
  threads can be modeled for real, with a 45° chamfer at the free ends of a bolt.

  ![Hole](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Hole.gif)

- **Thread:** real, printable ISO thread outside or inside; size picked automatically; clearance for 3D printing;
  left-handed.

  ![Thread](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Thread.gif)

- **Fillet** with a variable radius; **Chamfer** with equal distance, two distances or distance and angle.

  ![Fillet](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Fillet.gif)

  ![Chamfer](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Chamfer.gif)

- **Pattern** rectangular, circular or along a path; directions and axes from edges, faces and axes.

  ![Pattern](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Pattern.gif)

- **Mirror, Pattern, Move** work with any plane, face, edge or axis.
- **Stamp**: save a timeline group (a screw boss with its fillet, a vent grille) as a stamp, then click any flat face, also in another design, to put it there as ordinary steps in a new group.

  ![Mirror](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Mirror.gif)

  ![Move](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Move.gif)

- **Standard Part:** screws (ISO 4762, 10642, 7380), hex nuts, washers, heat-set inserts, ball bearings (608 and more),
  magnets and aluminum profiles (2020, 2040, 3030) as real bodies with their standard sizes.

  ![Standard Part](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_StandardPart.gif)

- **Parts List** counts every standard part (copies from Pattern and Mirror too) and every GT2 belt with its length, and copies it as a table.

  ![Parts List](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_PartsList.gif)

- **Gear:** spur gears with real involute teeth; same module and the right distance, and two gears mesh. Backlash from
  your printer profile, profile shift for small gears.

  ![Gear](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Gear.gif)

- **Gears:** a gear kit like building bricks. Drag gears from the panel into the view (or click them), grab one in the
  middle to push it around: near a gear with the same module it snaps in, tooth in gap, and shows the ratio. Dropped
  on the middle of another it sits on the same axle and turns with it. Grab a gear at the rim to turn it and the whole
  train turns along; Turn with a speed shows the rpm and direction of every gear. A loop that turns against itself
  (three gears in a triangle) jams and says so. Every gear is a real part in its own component. Gears from Gear or a
  Code Step couple the same way when they sit at the right distance. Type a ratio like 1:3.5 and the gears that hit it
  lie there, snapped in (two stages past 1 : 6, or on a given centre distance with profile shift). Racks and ring
  gears are bricks too: push a rack on its toothed side and its gear turns, a gear in a ring turns the same way. Teeth
  can be straight, helical or chevron (herringbone); snapping sets the hand: opposite between two gears, the same for a
  ring or rack. GT2 pulleys get a belt to the previous one; dragging snaps the distance to whole belt teeth and the
  panel names the belt to order. Planet lays a planetary gearbox for the ratio (sun, planets, held ring, carrier with
  pins); turning the sun makes the planets travel round with the carrier, Hold fixes or frees a part, and in chevron it
  is a gear bearing that prints in one piece. Bevel lays a right-angle pair (1 : 1 up to 1 : 1.25), Worm a worm and its
  wheel (a single-start worm locks itself: the wheel cannot turn it back), Cycloid a pin ring, its disc, the eccentric shaft and
  the output disc (turn the shaft: the disc circles round and the output turns back 1 : pins − 1). With a
  torque at the drive every gear shows speed and torque; the panel names the play at the output, and before it turns
  MyCAD checks the real bodies over one tooth for teeth that collide.

- **Hinge:** prints in one piece, flat on the bed, and moves right away; the play comes from your Printer Test.

  ![Hinge](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Hinge.gif)

- **Snap Hook** with a strain check (a warning with a beam length that holds), and **Snap Recess** cuts the matching
  window into the part it clicks into, with play, following the hook.

  ![Snap Hook](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_SnapHook.gif)

- **Living Hinge** (a thin film between two leaves, folds up to 180°) and **Flexure** (an upright blade between two
  blocks, swings a few degrees without a pin): both check the strain for the filament in Settings › 3D Printing and
  offer a bend length that holds.
- **Kerf Bend** for the laser: rows of slits through a plate, centred on the face you pick, as long as the outer arc
  of the bend (angle × (inner radius + plate thickness)).

- **Code Step:** a timeline step from a few lines of Python (`box`, `cylinder`, `union`, `cut` …), sizes from your notes.
  Code never runs by itself: you read it and click **Run**.

  ![Code Step](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_CodeStep.gif)

## Timeline

- Every step goes into the **timeline** at the bottom. Roll back, change a step, everything after it follows.

  ![Timeline and changes](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/start_timeline.gif)

- Hover a step and the body it changes lights up; select a body and the steps of all other bodies fade.
- **Reorder** steps by dragging (MyCAD tells you when a step needs another one).
- **Group** steps (Ctrl+click, Group Selected Steps); fold groups away, rename them.
- **Errors explain themselves**: a red badge on the step, plain words about what's wrong, and a **suggestion that
  works** ("radius 2.4 mm still fits"), applied with one click. Edges that may no longer be the ones you picked after a
  change are marked orange: **Show Affected Edges** or **Looks Right**.
- **A red step never stops the rest** (like Fusion): the body goes on without it, and the steps after it compute
  normally. Fix it or delete it when you are ready.

## Sizes and parameters

- **Numbers the way you write them:** `12,5` or `12.5`, units (`1 in`), calculations (`2 * 7,5`) and parameter names in
  every size field, sketch dimensions included.

  ![Typing numbers](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/numbers.gif)

- **Double-click a face, change a number:** double-click a face with no tool active and the sizes that make it appear on the model:
  extrusion length, the sketch dimension behind a side face, hole diameter, fillet radius. Type, Enter, done. Ctrl+Z works.

  ![Change a size on the model](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/start_dimensions.gif)

- **Change Parameters:** named values and formulas (`Width = 40 mm`, `Height = Width / 4`) for every size field.

  ![Change Parameters](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Parameters.gif)

- **A note is your parameter list:** `Wall = 2 mm` in a note creates the parameter; formulas show their value
  (`Width = Wall * 20 → 40.00 mm`); change the size on the model and the note changes too.
- **Configurations in the note:** `Size: S | M | L`, values one per size (`Width = 40 mm | 60 mm | 80 mm`); the sizes
  are buttons on the note and switch the part with one click.
- **Notes calculate:** `120 / 4 =` gives `30`, with units (`10 mm + 1 in = 35.40 mm`) and parameter names.
- **Rules in the note:** `Rule: Wall >= 1.6 mm`, `fits in 180 x 180 x 100`, `only M3, M4`, `Mass <= 120 g`,
  `Filament <= 50 g`, `Print time <= 2 h`, `Hole >= 3 mm`, `Overhang <= 50°`, `stands up to 15°` (German too:
  `Regel: Wand ≥ 1,6 mm`). Checked after every change, `→ ok` or `⚠` with what doesn't fit; *Why is this red?* lists them.
- **Goals in the note:** `Goal: Mass = 80 g by Wall` (`Ziel: Masse = 80 g mit Wand`) finds the value of a parameter
  so mass, filament, print time, volume, height, width, depth or tip angle hit the target, and writes it into the
  parameter line.
- **Does it tip over?** in Ctrl+K: stands or not, and how far it can lean, from the center of mass and what it
  stands on.
- **Variants:** a parameter (or the sizes of a configuration) in 4–6 steps side by side, each a picture with print
  time, grams, mass and the Print View check; click one to take it. Ctrl+K `Variants of Wall 1 to 3`.

  ![Note](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Note.gif)

## Ideas and handwriting

- **Scribble:** a drawing sheet with pen pressure; pencil, fineliner, marker, eraser; shapes (line, arrow, rectangle,
  triangle, hexagon, circle, ellipse), fill, text, select and move.

  ![Scribble](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Scribble.gif)

- Straight lines, arcs, circles, ellipses, triangles and rectangles when you hold still; handwriting tidies itself up.
- **Reads handwriting** offline: find text on a sheet, CAD notation (o12 → Ø12, 2x45 → 2×45°).
- **Move Sheet** onto any face or upright along a stroke: sketch in 3D.
- **Convert to Sketch:** strokes become a real sketch; a written `Ø12` next to a circle becomes its dimension.
- **Red Pen:** write corrections right on the model, such as `R2`, `C2`, `2×45°`, `+5`, `−5`, `M5`, `Ø8`, `H7`,
  `print`, `3×`, a size, `remove`, or a line through a face. Each one becomes a card with Show, Apply and Discard.
- **Send for Review** (FILE): one HTML file with the model and a viewer for any browser, offline, no MyCAD needed.
  Turn, measure, write with the red pen, pin notes to faces, save into the same file. Dragged back into MyCAD, the
  ink becomes a red pen scribble and every note a card at its face; notes that are no correction stay as text cards.

  ![Red Pen](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_RedPen.gif)

## 3D printing

- **Print View:** overhangs (hatched red), faces on the bed (dotted green), walls that are too thin (cross-hatched
  yellow); **Choose Bottom Face** sets the print direction. Overhang angle and minimum wall in Settings.
- **CNC milling:** switch the legend to **CNC** for the Milling View (3-axis from above): out of reach (hatched red),
  narrower than the tool (cross-hatched yellow), deeper than it cuts (striped purple), sharp inner corners (orange
  lines). **Round** or **Add Dogbones** fixes the corners; tool diameter and cutting depth in Settings › CNC Milling.
- **Laser cutting:** switch the legend to **Laser** for the Laser View: the outline the laser cuts (dotted green), bodies
  that are not one flat plate (hatched red), plates counted by thickness. **Finger Joints** (MODIFY) interlocks the
  walls of a box, **Slice for Laser** (MODIFY) cuts a body into stacked layers or interlocked slices, **Export for
  Laser** (FILE, PRINT) lays the plates flat on the sheet as DXF, widened by half the kerf.
- **Resin printing:** switch the legend to **Resin** for the Resin View: closed hollows (striped purple, seen through
  the body), overhangs, walls thinner than the resin limit. **Add Drain Holes** drills two holes from each hollow down
  through the bottom; wall limit and hole diameter in Settings › Resin Printing.

  ![Print View](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_PrintView.gif)

- **Print:** opens the design as a colored 3MF in your slicer: **OrcaSlicer, Bambu Studio, PrusaSlicer, UltiMaker
  Cura**, installed as a program, **Flatpak** or AppImage. Remembers your choice.

  ![Print](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Print.gif)

- **Fit:** a hole and its pin to ISO 286 (H7/g6, H7/h6, H7/k6, H7/p6, H8/f7) or with print play (tight/normal/loose,
  adjustable). The play shows in the panel.

  ![Fit](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Fit.gif)

- **Screw Here:** one click joins two parts: clearance hole with counterbore at the top, tapped hole, heat-set insert or
  nut trap at the bottom; the screw length is picked from the standard.

  ![Screw Here](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Fastener.gif)

- **Will It Hold?** (INSPECT, PRINT): type the load (5 kg, 50 N; no unit means kg), choose Down, Push or Pull, click
  the load face and the held faces (**Use Screw Holes** takes them all). The part turns into a traffic light by safety:
  green grid from 2×, yellow cross-hatch from 1×, red stripes below, a red dot at the weakest spot, and a sentence
  instead of MPa. Walls count fully, the inside with its infill; across the layers only part of the strength counts
  (per filament in Settings › 3D Printing, PLA 50 %). If another lay on the bed holds better, **Print That Way** turns
  it. OK keeps the load with the body. A linear-elastic estimate in small cubes (about ±20 %), not a proof.
- **Suggest Orientation** finds the lay with the least support and the lowest height; your **bed size** is checked,
  a part that is too big says so in red, and a part with a load only takes lays in which it holds.
- **Split for Printing** cuts a part that is too big into as many equal pieces as needed, with pins or a dovetail that
  join them again, with the play your printer needs.
- **Printer Test:** a fit plate with eight holes, a pin, overhangs from 30 to 70° and walls from 0.4 to 1.2 mm. Print
  it once, click in Settings what fit; fits, printable threads, hinges and the Print View use your numbers from then on.

  ![Printer Test](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_PrinterTest.gif)

- **Threads for printing:** the play is added automatically, with a warning when the pitch is too fine.
- **Export** as 3MF (colors, per face too, names), STL, STEP (with colors), DXF (sketches); resolution coarse/normal/fine.
- **Print time and grams** below the browser (≈ 2 h 14 min · 38 g), following every change; hovering a timeline step
  shows what it costs to print. Filament and infill in Settings › 3D Printing, Match Your Slicer… scales it to your
  slicer once.
- **Measure the Print** (PRINT): type or send from a USB caliper the diameters you measure on the printed part (same
  IDs as the workshop sheet). MyCAD fits a line through holes and shafts and draws print fits, printable threads and
  heat-set insert holes so they come out true; ISO fits stay as they are. Spur gears add a row for the span W_k over
  a few teeth: what it prints too thick, every gear, rack, ring gear and worm is drawn thinner.
- **Workshop Sheet** (FILE): one sheet per body as PDF or DXF, three views with hidden edges, an isometric view, the
  main dimensions, a table of every hole with its position, thread, counterbore and fit (from the Hole, Screw Here,
  Thread and Fit steps), gear data with the span over k teeth for gears, and a title block with name, material, mass,
  date and version. A4 or A3, standard scale.
- **Publish Package** (FILE): one folder and ZIP next to the design for Printables or MakerWorld: a 3MF per part in
  print direction, cover pictures in studio light (light and dark, 1600 × 1200), an exploded view and one picture per
  assembly step from components and joints, and a README with print time and grams per part, standard parts to buy and
  the assembly order. Each configuration option gets its own subfolder with its 3MFs.

  ![Export](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Export.gif)

## Saving and versions

- **Always saved:** after every step, as soon as MyCAD rests for 2 seconds. New designs get their own folder in the
  projects folder. Closing never asks. If something crashes, at most 2 seconds are missing.
- **Save Version** (Ctrl+S) gives the current state a name.
- **Versions:** every state is kept, the way Time Machine keeps backups. View with preview, **compare** (a ghost over the
  model: added in green, removed in red, plus the changed steps) and **restore** (never deletes anything).

  ![Versions and variants](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Versions.gif)

- **Variants:** try a "what if" as a copy, switch in the browser, compare, make it the main design.

## Assemblies

- **Components** with their own bodies, sketches and origin, all in one file.

  ![New Component](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_NewComponent.gif)

- **Joints:** Rigid, Revolute, Slider, Cylindrical, Pin-Slot, Planar, Ball; angle and travel with limits.

  ![Joint](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Joint.gif)

- **Chains:** a part joined to a moving part moves along.
- **Closed loops** (a four-bar linkage, say) solved together; the first joint drives, the others follow.
- **Build Linkage:** a sketch of lines (links) meeting at pivots, the frame fixed, becomes printable links with pins,
  caps and play, one layer per link, with the joints; the shortest link at the frame is the crank. **Trace Path** (in the
  sketch) draws the paths of the pivots as construction curves.
- **Animate** with **collision** reporting.

## Inspect

- **Measure:** distances, angles, areas, volumes; for a whole body also **mass, material and center of mass**.
- **Measure without the tool:** select two faces, edges or points and a small card shows their distance, or their angle
  if they touch; a cylinder or circle alone shows its diameter. Click the value to turn it into a parameter.

  ![Measure](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Measure.gif)

- **Size Comparison** (next to Measure): a hand, an AA battery, a phone, a 1 euro coin, a credit card or a folding
  rule at real size next to the model, only in the view (not exported, not in the parts list).
- **Appearance** sets the matching **physical material** (density) too; your own choice stays.
- **Section Analysis**, **Print View**, **Will It Hold?** (see 3D printing).

  ![Section Analysis](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Section.gif)

## Appearance and materials

- 119 materials (metals, anodized, coatings, plastics, PLA with print layers, rubber, glass, wood, stone, leather,
  carbon …), many as real photo scans with relief and end grain.
- Studio lighting (every face its own shade) or a soft room; reflections, clear coat, each one can be
  turned off.
- Drag a material sphere onto a body; color single faces.

  ![Appearance](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Appearance.gif)

## Controls

- 12 navigation styles (Fusion 360, SolidWorks, Blender, Touchpad and more); keys as mouse buttons. The view orbits
  around the point under the cursor, like Fusion and Onshape.

  ![Moving around](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/start_navigation.gif)

- Pen tablets with pressure and hover on Wayland; the side buttons navigate. **SpaceMouse** via spacenavd.
- Shortcuts: see [Controls and Settings](Controls-and-Settings).

  ![Keyboard shortcuts](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/start_shortcuts.gif)

## Files

- Own format `.mycad` (a ZIP with a preview image, the same content as FreeCAD's `.FCStd`); `.FCStd` opens too.
- Import: STEP (one body per solid), DXF and SVG into a sketch, and your earlier designs as parts (your own parts
  library).
- **Remix an STL:** STL, 3MF and OBJ become bodies with real flat faces and round holes you can measure, sketch on,
  fit and cut.

  ![Insert](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Import.gif)
