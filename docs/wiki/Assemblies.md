# Assemblies

A step-by-step example is in the [Tutorial: an assembly with joints](Tutorial-Assembly).

## Components

**New Component** (ASSEMBLE section) creates a component with its own origin, bodies and sketches. What you build goes
into the active component. Everything stays in one file. The design itself (the root) never moves.

![New Component](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_NewComponent.gif)

## Joints

**Joint** (key **J**): first an element on the component that moves (face, edge, hole, point), then the place it should go
to. Two flat faces lie on each other; **Flip** turns that around.

| Type | Motion | Values |
|---|---|---|
| Rigid | none | angle and offset as a fixed position |
| Revolute | around the axis | Angle |
| Slider | along the axis | Offset |
| Cylindrical | turn and slide | Angle, Offset |
| Pin-Slot | turn and slide in the slot | Angle, Offset |
| Planar | slide and turn in the plane | Offset, Offset 2, Angle |
| Ball | turn in every direction | three angles (yaw, pitch, roll) |

- **Keep angle and distance within limits:** minimum and maximum for angle and travel.
- **Animate:** the joint swings between its limits.
- **Show collisions:** reports which parts touch while it moves.

  ![Joint](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Joint.gif)

## Chains

A part joined to a moving part moves along.

## Closed loops

When a component gets a **second joint** (the last link of a four-bar linkage back to the frame, say), the chain is
closed. Then a solver (OndselSolver, as in FreeCAD's Assembly workbench) works out all joints of the chain together:

- The **first joint** of the chain drives with its angle or travel, **rigid** joints stay rigid, and the others follow.
- Before closing the chain, turn the parts roughly the way it should sit. That picks the way it folds. A fully stretched
  chain is folded by MyCAD itself.
- **Limits** of the following joints are checked: if the mechanism would have to go past them, the joint says so.
- If joints contradict each other (two fixed positions for the same part), the joint shows an error.
- Every joint type works in closed loops, Pin-Slot included.

## Linkages from a sketch

Draw the mechanism as a stick figure: lines that meet at their ends. Each line is a link, each meeting point a pivot.
Draw the frame as one line between the two fixed pivots and fix it with **Block**; construction lines are helpers and
do not count.

- **Trace Path** (sketch toolbar, UTILITIES) turns the crank once round and draws the path of every moving pivot as a
  construction curve, or only of the points you clicked. The message says whether the crank turns all the way round or
  only part of the way. Running it again replaces the curves.
- **Build Linkage** (ASSEMBLE): select the sketch, click it. Each link becomes a component with a body of the chosen
  **Width** and **Thickness**; at each pivot one link carries a pin with a cap, the other a hole with the
  **Clearance** (from your Printer Test, loose fit). Each link has its own layer. MyCAD turns the crank once and
  stacks the links so that no link ever sweeps over a pin or cap of another, leaving a layer empty where it has to, so
  the linkage prints in one piece (upper links need supports where nothing lies below them). The joints land in the Joints folder: the shortest link at the frame is the crank and drives,
  the rest follows as a closed loop. Ctrl+Z takes it all back in one step.
- Limits for now: at most two links per pivot; one layer per link makes long chains thick; changes to the sketch later
  do not change the linkage, build it again. If no stacking order works, it says so: narrower links help.

## Measure and material

**Measure** shows volume, **mass**, **material** and **center of mass** for a whole body. The material comes from the
**Appearance** (wood → wood, brushed aluminum → aluminum); choose it yourself under Appearance → Physical material and
it stays.

You often don't need the tool at all: select two faces, edges or points (Ctrl+click) and their **distance** shows in a
small card right below them, or their **angle** if they touch; a cylinder or circle alone shows its **diameter**. Click
the value and the Parameters window opens with it filled in: type a name, Enter.

![Measure](https://raw.githubusercontent.com/HanreichC/MyCAD/main/src/Gui/Shell/help/images/Design_Measure.gif)
