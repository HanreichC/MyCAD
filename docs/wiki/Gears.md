# Gears

MyCAD has two ways to make gears. **Gear** (CREATE) makes one gear as a step you set by numbers. **Gears**, the gear
kit (CREATE), lets you build whole trains like building bricks: drag gears into the view, push them around, they snap
in, and turning one turns them all. Both make real bodies with involute teeth, ready to print.

![Gears](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_GearKit.gif)

---

## The gear kit

1. **CREATE › Gears** opens the panel. Choose the **Module** (the size of the teeth) and the **Thickness**.
2. Drag a gear from the panel into the view, or click it: a clicked gear snaps onto the gear you laid last.
3. Grab a gear **in the middle** to move it. Near a gear with the same module it snaps in: right distance, a tooth in a
   gap. The capsule shows the ratio, for example *Snaps in · 1 : 2*.
4. Drop a gear **on the middle** of another and it sits on top, on the same axle: that is a second stage.
5. Grab a gear **at the rim** to turn it. The whole train turns along, every gear the right way round and at the right
   speed.
6. Drag a gear back onto the panel to put it away. Close keeps everything.

Every gear is a real part in its own component with an axle hole. Print it, put it on the workshop sheet, or change it
later in its Gear step. Gears made with Gear or a Code Step couple the same way when they sit at the right distance;
they turn along, but only kit gears can be pushed around.

**Ratio.** Type a ratio like `1:3.5` and click **Lay Gears**: MyCAD picks the tooth counts that hit it best (two stages
past 1 : 6) and lays them snapped in. With a **Centre distance** it picks gears for that distance and makes up the rest
with profile shift.

**Turn.** Type a speed in rpm and click **Turn**: every gear shows its speed and direction. Give a torque at the drive
and every gear also shows its torque (less the efficiency per mesh, about 98 % for spur gears). Before it turns, MyCAD
checks the real bodies over one tooth: teeth that collide get a red ring. Three gears that all mesh with each other
jam, as real ones do, and MyCAD says so in red.

**Play.** The panel shows the play at the output: how far the last gear can wiggle while the drive is held. It comes
from the backlash of each mesh and grows with the ratio.

## Every kind of gear

| Brick | What it lays | Good to know |
|---|---|---|
| **Spur gear** (12 to 60 teeth) | an involute spur gear | from 17 teeth (20° pressure angle) the teeth are full; smaller gears get profile shift |
| **Rack** | a straight rack under the last gear | push it along its teeth and the gear turns; grab it at the back to move it |
| **Ring** | a ring gear around the last gear | at least 6 teeth more than the gear inside; that gear turns the same way as the ring |
| **Pulley** | a GT2 pulley for 6 mm belts | a second pulley gets a belt; dragging snaps the distance to whole belt teeth and the panel names the belt to order |
| **Planet** | sun, planets, held ring and a carrier with pins | **Hold** fixes the part you touched last; with Chevron it becomes a gear bearing that prints in one piece |
| **Bevel** | a right-angle bevel pair | 1 : 1 up to 1 : 1.25; the pair stays where it was laid, you can turn it |
| **Worm** | a worm and its helical wheel (default 1 : 20) | a single-start printed worm locks itself: the wheel cannot turn it back, and MyCAD says so |
| **Cycloid** | pin ring, disc, eccentric shaft and output disc (default 1 : 10) | turn the shaft: the disc circles round and the output turns back at 1 : pins − 1 |

**Teeth.** New gears are straight, helical (20°) or chevron (herringbone: slanted up to the middle and back, no axial
push, popular for printing). Helical gears only snap to helical ones; the kit sets the hand itself: opposite between two
gears, the same for a ring or rack.

## One gear by numbers

**CREATE › Gear** makes one gear: Module, Teeth, Height, Bore, Pressure angle, Rotation. For a second gear that meshes:
the same module, Position X = module × (teeth 1 + teeth 2) / 2, and turn it by half a tooth: Rotation = 180° + 180° /
teeth 2. The **Type** can be Spur Gear, Gear Rack or Ring Gear; the other bricks of the kit
(bevel, worm, cycloid, pulley, carrier) keep a Gear step of their own, where you change them later.

- **Helix angle** (under 45°) slants the teeth: quieter and stronger. Two gears that mesh outside need opposite angles,
  a gear and its ring or rack the same. **Herringbone** slants up to the middle and back.
- **Tip chamfer** (about 0.2 × module) chamfers the tooth tips at top and bottom, so the squashed first layer does not
  jam the mesh.
- **Backlash** makes the teeth thinner on the pitch circle. A new gear takes the normal clearance from Settings › 3D
  Printing, so two gears at the right distance turn freely.
- **Profile shift** moves the teeth outward by x times the module: small gears get stronger teeth without undercut.
  Give the mating gear the opposite shift to keep the distance.

![Gear](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Gear.gif)

## Does the tooth hold?

With a torque at the drive, every gear shows a safety factor: ✓ holds, ≈ tight, ⚠ breaks. It is the tooth root
stress after Lewis with the filament from Settings › Print estimate, an estimate good enough to see which gear gives
first. The panel names the weakest gear and what makes it hold: a thicker gear or the next module. Print gears flat;
standing up they hold less than half.

For the whole part, not just the teeth, use **Will It Hold?** (INSPECT or PRINT), see [Features](Features).

## Printing and checking

- **Workshop Sheet** (FILE) lists module, teeth and the span over k teeth (W_k) for every gear, to check the print
  with a caliper.
- **Measure the Print** (PRINT) has a row for that span. Measure it once and every gear, rack, ring gear and worm is
  drawn with the flank thickness your printer needs.
- **Printer Test** sets the play your printer needs for fits; gears take their backlash from the same settings.

## Ctrl+K and notes

Ctrl+K understands gears: *gear 20 teeth module 1.5* lays one, *ratio 1:4* lays the gears for it, *planetary 1:5* and
*cycloidal drive 1:15* lay those (in German *Zahnrad 20 Zähne*, *Übersetzung 1:4*, *Planetengetriebe 1:5*,
*Zykloidgetriebe 1:15*).

Slow and fast in one design: write the tooth counts in a note (`Speed: Slow | Fast`, `ZA = 20 | 30`) and type `ZA`
into the Teeth of a gear in its Gear step. Switching the configuration changes the teeth, and gears that had snapped
together snap together again at the new distance. See [Notes and Parameters](Notes-and-Parameters).

## Limits

- Kinematic and static: no inertia, no friction beyond the efficiency per mesh.
- Bevel pairs from 1 : 1 to 1 : 1.25, at a right angle.
- The tooth check is an estimate (Lewis), not a proof.
