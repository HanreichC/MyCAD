# 3D Printing

MyCAD is made for people who print. Everything that matters is built in, from the play between parts to your slicer.

## Print View

**Print View** (INSPECT section) shows on the model what your printer will struggle with. Patterns, not just colors, so
it reads without color vision too:

| Pattern | Meaning |
|---|---|
| hatched red | overhang flatter than the overhang angle (45° by default): needs supports |
| dotted green | lies on the print bed |
| cross-hatched yellow | wall thinner than the minimum wall (0.8 mm by default) |

- **Choose Bottom Face:** click the face that should lie on the bed, then **Choose Bottom Face** in the legend. The print
  direction is saved with the design and used by **Print**.
- **Make printable:** the legend lists what one setting would fix, with **Apply** (or **Apply All**; Ctrl+Z undoes):
  - a hole across the print direction becomes a **teardrop** with a 45° tip (no supports inside the hole),
  - a fillet **chamfers its bottom edges** at 45° and stays round on top,
  - a shell or thin-wall extrude that is too thin grows to the **minimum wall**.
  The same options are in the Hole and Fillet panels (Teardrop for printing, Chamfer bottom edges for printing).
- Overhang angle and minimum wall are in **Settings**.
- The **Print View** button stays pressed while it is on; **Exit Print View** in the legend (or another click on the
  button) hides it.

  ![Print View](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_PrintView.gif)

## Milled instead of printed

Switch the legend from **3D Print** to **CNC** (saved with the design) and the Print View becomes the **Milling View**
for a 3-axis mill that works from above. The face on the table is the bottom face you chose.

| Pattern | Meaning |
|---|---|
| hatched red | the tool cannot reach it from above: undercuts, holes across |
| cross-hatched yellow | narrower than the tool (Ø6 mm by default): narrow slots, small holes |
| striped purple | deeper than the tool cuts (4 × its diameter by default) |
| orange line | sharp inner corner: a round tool leaves its radius there |
| dotted green | lies on the table |

- **Make machinable** in the legend lists each body with sharp inner corners. **Round** rounds them a little more than
  the tool radius (6 mm tool: R 3.3); **Add Dogbones** cuts a round relief into each corner instead, so a square part
  still fits into the pocket. Both are one Fillet step (**Dogbone for milling** in its panel); Ctrl+Z takes it back.
- Tool diameter and cutting depth are in **Settings › CNC Milling**.

## Cut by laser

Switch the legend to **Laser** (saved with the design) and the Print View becomes the **Laser View**.

| Pattern | Meaning |
|---|---|
| dotted green | the outline the laser cuts |
| hatched red | not cut from one flat plate: a pocket, a chamfer, a step |

A plate is a body whose edges go straight through its whole thickness, like an extrusion; it may stand or lie. Under
**Plates** the legend counts them by thickness (5 × 3 mm) and names the bodies that are not flat.

- **Finger Joints** (MODIFY): select plates that meet at their edges, like the bottom and walls of a box (they may
  overlap at the corners or stand on each other), or select nothing to use all visible plates. Each edge gets an odd
  number of fingers about **Finger width** wide, every other one belongs to the other plate; a corner where three
  plates meet goes to one of them. No material is lost or doubled.
- **Slice for Laser** (MODIFY): select one body. A new body with the slices appears and the body is hidden.
  **Stacked** cuts horizontal layers of the sheet **Thickness** over the whole height, to glue on top of each other;
  **Interlocked** cuts upright slices across and along, **Spacing** apart, each with a slot half its height at every
  crossing, so they slot together like a waffle. The slices follow the body when it changes.
- **Export for Laser** (FILE, PRINT, or the legend): every plate lies flat on the sheet, the long side across, packed in
  rows. Outlines grow by half the kerf and holes shrink by it, so parts come out to size. One DXF per sheet thickness
  (box-3mm.dxf) and per sheet (box-3mm-2.dxf); circles and arcs stay real circles and arcs, on the layer CUT.
- Kerf (0.15 mm) and sheet size (600 × 400 mm) are in **Settings › Laser Cutting**.

## Printed in resin

Switch the legend to **Resin** (saved with the design) and the Print View becomes the **Resin View**.

| Pattern | Meaning |
|---|---|
| striped purple, seen through the body | a closed hollow: the resin stays inside, the suction can tear the print off |
| hatched red | overhang that needs supports |
| cross-hatched yellow | wall thinner than the limit for resin (0.6 mm by default) |
| dotted green | lies on the build plate |

- **Drain the resin** in the legend lists each body with a closed hollow. **Add Drain Holes** drills two holes (one in a
  small hollow) from the floor of the hollow straight down, against the print direction, through the bottom. It is one
  **Drain Holes** step with its **Diameter** in the panel, and it follows the body; Ctrl+Z takes it back.
- **Shell** without an open face makes a part hollow to save resin; drain it afterwards.
- Minimum wall and drain hole diameter are in **Settings › Resin Printing**.

## Lay it down, cut it up

- **Suggest Orientation** (legend, or PRINT): tries every flat face and each axis as the bottom and takes the lay with
  the least support material and the lowest height that fits your bed. Ctrl+Z puts it back.
- **Bed size** (Settings › 3D Printing, 220 × 220 × 250 by default): a design larger than the bed in its lay shows up in
  red in the legend, with its size.
- **Split for Printing** (**Split** in the legend, or PRINT): cuts the part across the direction that is too long into as
  many equal pieces as needed. **Pins** grow on one side of each cut, the other side gets holes with your print
  clearance; **Dovetail** instead slides together and cannot pull apart (Connector in the step's panel).

## Print

**Print** (FILE section, or in the legend) opens the visible (or selected) bodies in your slicer: as a 3MF with names and
colors, the chosen bottom face down.

![Print](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Print.gif)

MyCAD finds:

| Slicer | as a program | Flatpak | AppImage in `~/Applications` |
|---|---|---|---|
| OrcaSlicer | `orca-slicer` | `io.github.softfever.OrcaSlicer` | `OrcaSlicer*.AppImage` |
| Bambu Studio | `bambu-studio` | `com.bambulab.BambuStudio` | `Bambu_Studio*.AppImage` |
| PrusaSlicer | `prusa-slicer` | `com.prusa3d.PrusaSlicer` | `PrusaSlicer*.AppImage` |
| UltiMaker Cura | `cura`, `UltiMaker-Cura` | `com.ultimaker.cura` | `UltiMaker-Cura*.AppImage` |

- With more than one installed, MyCAD asks once and remembers your choice.
- **Flatpak:** the file is handed to the slicer through the document portal
  (`flatpak run --file-forwarding … @@ file @@`), so it can see it inside its sandbox.
- The slicer starts without MyCAD's own library paths and in your desktop's language.
- With no slicer installed, **Print** offers to save a 3MF file instead.
- How fine curves get is set by **Export resolution** (coarse/normal/fine) in Settings.

## Fit

Select a hole and its pin (or flat faces), **Fit** (MODIFY section):

- **3D print tight / normal / loose:** the hole gets wider by the play on each side (0.1 / 0.2 / 0.3 mm by default,
  adjustable under Settings → 3D print clearance). Without a hole, the pin gets thinner; flat faces move back.
- **ISO 286:** H7/g6 (sliding), H7/h6 (close sliding), H7/k6 (transition), H7/p6 (press fit), H8/f7 (running).
  Both faces move to the middle of their tolerance field; the play shows in the panel, e.g. `+7 … +41 µm`.
- The hole and the pin may be in two different bodies.

  ![Fit](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Fit.gif)

## Measure your printer: Printer Test

**Printer Test** (PRINT, or Settings › 3D Printing › Make Test Piece) opens a new design with three parts: a fit plate
with holes 1 to 8 (each 0.05 mm more play per side), a pin, and a plate with overhangs from 30 to 70° and walls from 0.4
to 1.2 mm. Print them with your usual settings, push the pin into the holes and look at the overhangs and walls. Then
click in Settings › 3D Printing the first hole the pin slides into, the last clean overhang and the thinnest whole wall.
Fit, printable threads, gears, hinges, snap recesses and the Print View use these numbers from then on.

![Printer Test](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_PrinterTest.gif)

## Parts that print and move

- **Hinge** (CREATE): prints in one piece, flat on the bed, and moves as soon as it comes off: two leaves, knuckles in
  turn and a pin with play all around.
- **Snap Hook** (CREATE): a flexing beam with a catch. MyCAD checks the bending and offers a beam length that holds.
  **Snap Recess** cuts the matching window into the part over the catch, with play, and follows the hook. Print the
  beam lying down.
- **Living Hinge** and **Flexure** (CREATE): a thin film that folds or an upright blade that swings, checked against
  the filament in Settings › 3D Printing (PP and TPU fold flat, PLA only on a long, gentle film).
- **Gear** (CREATE): involute spur gears with backlash from your printer profile.
- **Standard Part** and **Parts List**: screws, nuts, heat-set inserts, bearings and magnets as bodies, then a list of
  what to buy.

| | |
|---|---|
| **Hinge**<br>![Hinge](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Hinge.gif) | **Snap Hook and Snap Recess**<br>![Snap Hook](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_SnapHook.gif) |
| **Gear**<br>![Gear](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Gear.gif) | **Parts List**<br>![Parts List](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_PartsList.gif) |

## Screw Here

Click the top face of the upper part (or the edge of a round hole), **Screw Here** (arrow ▾ next to Hole). The lower part
is the next body behind that point, even in another component.

- **Screw:** ISO 4762 (socket head, sunk), ISO 10642 (countersunk, flush), ISO 7380 (button head); M2 to M12.
- **Bottom:** Tapped hole, **Heat-set insert** (a hole for brass inserts, e.g. M3: Ø4 × 5.7 mm) or **Nut trap** (a
  hexagon pocket on the underside).
- **Length:** the shortest standard length that holds; pick one that's too short by hand and MyCAD suggests a longer one.

  ![Screw Here](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Fastener.gif)

## Threads for printing

On **Thread**, tick "Clearance for 3D printing": the play is added automatically (at most a quarter of the pitch), and
below 1 mm pitch (smaller than M8) MyCAD warns that it prints poorly with a 0.4 mm nozzle.

![Thread](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Thread.gif)

## Export

**Export** as **3MF** (one object per body, with name and color, faces you colored on their own keep their color), **STL**, **STEP** (with colors and structure) and
**DXF** (sketches, e.g. for laser cutters and CNC).

![Export](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Export.gif)
