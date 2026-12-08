// SPDX-License-Identifier: LGPL-2.1-or-later

#include <App/Application.h>
#include <App/Document.h>
#include <App/VarSet.h>
#include <algorithm>
#include <cstring>
#include <App/DocumentObjectGroup.h>
#include <App/DocumentObjectPy.h>
#include <App/DocumentPy.h>
#include <App/Part.h>
#include <Base/Console.h>
#include <Base/Interpreter.h>
#include <Base/PyObjectBase.h>
#include <Base/PlacementPy.h>
#include <Base/VectorPy.h>
#include <Mod/Part/App/TopoShapePy.h>
#include <Mod/Sketcher/App/SketchObject.h>
#include <CXX/Extensions.hxx>

#include "Features.h"

namespace Design
{
/// Die Timeline-Verdrahtung, die sonst nur die Werkzeuge der Oberfläche machen, für Skripte und Headless-Tests
class Module: public Py::ExtensionModule<Module>
{
public:
    Module()
        : Py::ExtensionModule<Module>("Design")
    {
        add_varargs_method("root", &Module::root, "root(doc): root component, created if missing");
        add_varargs_method("newComponent", &Module::newComponent, "newComponent(parent): empty component in parent");
        add_varargs_method("newSketch", &Module::newSketch, "newSketch(component): sketch with profiles, in the timeline");
        add_varargs_method("newBody", &Module::newBody, "newBody(feature[, component]): body created by feature");
        add_varargs_method("addToTimeline", &Module::addToTimeline, "addToTimeline(obj): insert at the rollback marker");
        add_varargs_method("removeFromTimeline", &Module::removeFromTimeline, "removeFromTimeline(obj): delete and rewire");
        add_varargs_method("timeline", &Module::timeline, "timeline(doc): sketches and features in order");
        add_varargs_method("attachToBodies", &Module::attachToBodies, "attachToBodies(feature, [bodies]): feature changes bodies");
        add_varargs_method("rollbackMarker", &Module::rollbackMarker, "rollbackMarker(doc): active entries, -1 = all");
        add_varargs_method("setRollbackMarker", &Module::setRollbackMarker, "setRollbackMarker(doc, n): roll back");
        add_varargs_method("stateAtMarker", &Module::stateAtMarker, "stateAtMarker(body): its last step before the rollback marker");
        add_varargs_method("componentOf", &Module::componentOf, "componentOf(obj): component containing obj");
        add_varargs_method("moveInTimeline", &Module::moveInTimeline,
                           "moveInTimeline(obj, index): move; raises ValueError naming the dependency when not allowed");
        add_varargs_method("setTimelineGroup", &Module::setTimelineGroup,
                           "setTimelineGroup([objs], name): group consecutive entries ('' ungroups); False if not consecutive");
        add_varargs_method("timelineGroup", &Module::timelineGroup, "timelineGroup(obj): name of its group or ''");
        add_varargs_method("mass", &Module::mass, "mass(body): mass in kg from volume and the density of ShapeMaterial");
        add_varargs_method("gearFrame", &Module::gearFrame,
                           "gearFrame(primitive): world placement of a gear, origin at the bottom centre, Z the axis, X the first tooth");
        add_varargs_method("printCompensation", &Module::printCompensation,
                           "printCompensation(diameter, hole): how much larger to draw it so it prints true (printer profile)");
        add_varargs_method("printGearSpan", &Module::printGearSpan,
                           "printGearSpan(): how much wider the span over gear teeth prints (printer profile, mm)");
        add_varargs_method("physicalMaterialFor", &Module::physicalMaterialFor,
                           "physicalMaterialFor(appearance, group): UUID of the matching material card or ''");
        add_varargs_method("setPhysicalMaterial", &Module::setPhysicalMaterial,
                           "setPhysicalMaterial(body, uuid[, chosen=True]): set ShapeMaterial; False if unknown");
        add_varargs_method("physicalMaterials", &Module::physicalMaterials, "physicalMaterials(): [(name, uuid)]");
        add_varargs_method("collisions", &Module::collisions,
                           "collisions(component): [(body inside, body outside)] that overlap");
        add_varargs_method("drivingDimensions", &Module::drivingDimensions,
                           "drivingDimensions(body, 'FaceN'): [{owner, path, label, value, angle, expression, anchor}]");
        add_varargs_method("setDrivingDimension", &Module::setDrivingDimension,
                           "setDrivingDimension(owner, path, value): set and recompute; ValueError explains why not");
        add_varargs_method("syncNoteParameters", &Module::syncNoteParameters,
                           "syncNoteParameters(note): lines 'Name = expression' become parameters");
        add_varargs_method("parameterSet", &Module::parameterSet, "parameterSet(doc[, create=True]): the Parameters VarSet");
        add_varargs_method("readCorrection", &Module::readCorrection,
                           "readCorrection(doc, text, at, view): dict with kind, body, element, alternatives, text, error");
        add_varargs_method("applyArrow", &Module::applyArrow,
                           "applyArrow(doc, tail, tip, view): press-pull the face under tail by the arrow length (12.12)");
        add_varargs_method("applyCorrection", &Module::applyCorrection,
                           "applyCorrection(doc, text, at, view[, element]): new feature (ValueError if not possible)");
        add_varargs_method("printCheck", &Module::printCheck,
                           "printCheck(body[, up, angle, wall]): dict of overhang, bed and thin areas (mm²) and triangles");
        add_varargs_method("printFixes", &Module::printFixes,
                           "printFixes(doc): [(feature name, label, property, value)] that make the design print better");
        add_varargs_method("elementName", &Module::elementName,
                           "elementName(shape, element): name of the element in shape that matches element ('' if none)");
        add_varargs_method("faceBefore", &Module::faceBefore,
                           "faceBefore(shape, face): the same face in shape, or the most overlapping one in its plane");
        add_varargs_method("deletionImpact", &Module::deletionImpact,
                           "deletionImpact(obj): dict along/sketches/broken with the names of what deleting obj affects");
        add_varargs_method("referenceIssues", &Module::referenceIssues,
                           "referenceIssues(doc): [(object name, property, element, text, is warning)] not certainly assigned");
        add_varargs_method("partsList", &Module::partsList, "partsList(doc): {part name: count}, patterned and mirrored copies included");
        add_varargs_method("problems", &Module::problems, "problems(doc): [(object, text)] what does not compute, then warnings");
        add_varargs_method("dependents", &Module::dependents, "dependents(obj): steps, sketches and bodies that use obj");
        add_varargs_method("completeDimensions", &Module::completeDimensions,
                           "completeDimensions(sketch): (dimensions added, degrees of freedom left)");
        add_varargs_method("quickMeasure", &Module::quickMeasure,
                           "quickMeasure(shape[, shape]): dict of distance, angle, diameter (missing ones absent) and anchor");
        add_varargs_method("printUp", &Module::printUp, "printUp(doc): print direction of the design (up)");
        add_varargs_method("partName", &Module::partName, "partName(primitive): standard part for the parts list or empty");
        add_varargs_method("setPrintUp", &Module::setPrintUp, "setPrintUp(doc, vector): print direction (up)");
        add_varargs_method("process", &Module::process, "process(doc): how the design is made, 'FDM', 'CNC' or 'Laser' (E17)");
        add_varargs_method("setProcess", &Module::setProcess, "setProcess(doc, name): 'FDM', 'CNC' or 'Laser'");
        add_varargs_method("plate", &Module::plate,
                           "plate(solid): (largest flat face, thickness) if it can be cut from one plate, else None");
        add_varargs_method("laserCheck", &Module::laserCheck,
                           "laserCheck(body): dict of plates (thickness of each solid that is a plate) and flat (all are)");
        add_varargs_method("millCheck", &Module::millCheck,
                           "millCheck(body[, up, tool, depth ratio]): dict of unreachable, narrow, deep areas (mm²) and "
                           "corners (names of sharp inner edges along up)");
        add_varargs_method("millCorners", &Module::millCorners,
                           "millCorners(body[, dogbone]): fillet (or dogbone) on the sharp inner corners, None if there are none");
        add_varargs_method("resinCheck", &Module::resinCheck,
                           "resinCheck(body): dict of hollows (closed, without a drain), overhang and thin areas (mm²) "
                           "with the limits for resin");
        add_varargs_method("drainHollows", &Module::drainHollows,
                           "drainHollows(body): drain holes into every closed hollow, None if there is none");
        add_varargs_method("holdCheck", &Module::holdCheck,
                           "holdCheck(body, load faces, force (N, vector), fixed faces[, up, cells]): dict of safety (with "
                           "up, default the print direction), across (layers limit it), where, sag (mm), voxel (mm), cells");
        add_varargs_method("holdCase", &Module::holdCase, "holdCase(body): (amount, direction, load faces, fixed faces)");
        add_varargs_method("setHoldCase", &Module::setHoldCase, "setHoldCase(body, amount, direction, load faces, fixed faces)");
        add_varargs_method("holdForce", &Module::holdForce, "holdForce(text): force in N from '5 kg', '50 N', …; 0 if unreadable");
        add_varargs_method("holdScrewHoles", &Module::holdScrewHoles, "holdScrewHoles(body): names of screw holes (bores up to r 4.5)");
        add_varargs_method("suggestPrintUp", &Module::suggestPrintUp,
                           "suggestPrintUp(doc): print direction with little support and height that fits the bed");
        add_varargs_method("printSize", &Module::printSize, "printSize(body): (width, depth, height) in print direction");
        add_varargs_method("fitsPrintBed", &Module::fitsPrintBed, "fitsPrintBed(size): fits on the print bed of the settings");
        add_varargs_method("tooBigToPrint", &Module::tooBigToPrint, "tooBigToPrint(doc): first visible body larger than the bed, or None");
        add_varargs_method("printSplitPlane", &Module::printSplitPlane,
                           "printSplitPlane(body): placement of the plane that halves the body where it is too big for the bed");
        add_varargs_method("fingerJoints", &Module::fingerJoints,
                           "fingerJoints(bodies): finger joints where these plates meet at their edges (E17)");
        add_varargs_method("fastenerAt", &Module::fastenerAt,
                           "fastenerAt(body, point, direction): screw from the top body into the next one below");
        add_varargs_method("stableRef", &Module::stableRef,
                           "stableRef(obj, element): (obj, element) with a body replaced by its timeline state");
        add_varargs_method("folder", &Module::folder, "folder(component, label): its folder (Joints …), created if missing");
        initialize("MyCAD Design: components, bodies and timeline features");
    }

private:
    static App::Document* doc(const Py::Tuple& args, size_t i = 0)
    {
        if (args.size() <= i || !PyObject_TypeCheck(args[i].ptr(), &App::DocumentPy::Type)) {
            throw Py::TypeError("expected a document");
        }
        return static_cast<App::DocumentPy*>(args[i].ptr())->getDocumentPtr();
    }
    template<class T = App::DocumentObject>
    static T* obj(const Py::Object& o)
    {
        T* result = nullptr;
        if (PyObject_TypeCheck(o.ptr(), &App::DocumentObjectPy::Type)) {
            result = freecad_cast<T*>(static_cast<App::DocumentObjectPy*>(o.ptr())->getDocumentObjectPtr());
        }
        if (!result) {
            throw Py::TypeError("expected a " + std::string(T::getClassTypeId().getName()));
        }
        return result;
    }
    static Py::Object py(App::DocumentObject* o)
    {
        return o ? Py::asObject(o->getPyObject()) : Py::None();
    }

    Py::Object root(const Py::Tuple& args)
    {
        return py(Design::root(doc(args), true));
    }
    Py::Object newComponent(const Py::Tuple& args)
    {
        return py(Design::newComponent(obj<App::Part>(args[0])));
    }
    Py::Object newSketch(const Py::Tuple& args)
    {
        return py(Design::newSketch(obj<App::Part>(args[0])));
    }
    Py::Object newBody(const Py::Tuple& args)
    {
        App::Part* component = args.size() > 1 && !args[1].isNone() ? obj<App::Part>(args[1]) : nullptr;
        return py(Design::newBody(obj<Feature>(args[0]), component));
    }
    Py::Object addToTimeline(const Py::Tuple& args)
    {
        Design::addToTimeline(obj(args[0]));
        return Py::None();
    }
    Py::Object removeFromTimeline(const Py::Tuple& args)
    {
        Design::removeFromTimeline(obj(args[0]));
        return Py::None();
    }
    Py::Object timeline(const Py::Tuple& args)
    {
        Py::List list;
        for (auto o : Design::timeline(doc(args))) {
            list.append(py(o));
        }
        return list;
    }
    Py::Object attachToBodies(const Py::Tuple& args)
    {
        std::vector<Body*> bodies;
        for (const auto& item : Py::Sequence(args[1])) {
            bodies.push_back(obj<Body>(item));
        }
        Design::attachToBodies(obj<Feature>(args[0]), bodies);
        return Py::None();
    }
    Py::Object rollbackMarker(const Py::Tuple& args)
    {
        return Py::Long(Design::rollbackMarker(doc(args)));
    }
    Py::Object setRollbackMarker(const Py::Tuple& args)
    {
        Design::setRollbackMarker(doc(args), static_cast<int>(Py::Long(args[1])));
        return Py::None();
    }
    Py::Object stateAtMarker(const Py::Tuple& args)
    {
        App::DocumentObject* f = Design::stateAtMarker(obj<Body>(args[0]));
        return f ? py(f) : Py::Object();
    }
    Py::Object componentOf(const Py::Tuple& args)
    {
        return py(Design::componentOf(obj(args[0])));
    }
    Py::Object moveInTimeline(const Py::Tuple& args)
    {
        std::string error;
        if (!Design::moveInTimeline(obj(args[0]), static_cast<int>(Py::Long(args[1])), error)) {
            throw Py::ValueError(error);
        }
        return Py::None();
    }
    Py::Object setTimelineGroup(const Py::Tuple& args)
    {
        std::vector<App::DocumentObject*> objs;
        for (const auto& item : Py::Sequence(args[0])) {
            objs.push_back(obj(item));
        }
        return Py::Boolean(Design::setTimelineGroup(objs, Py::String(args[1]).as_std_string()));
    }
    Py::Object timelineGroup(const Py::Tuple& args)
    {
        return Py::String(Design::timelineGroup(obj(args[0])));
    }
    Py::Object mass(const Py::Tuple& args)
    {
        return Py::Float(Design::mass(obj<Part::Feature>(args[0])));
    }
    Py::Object gearFrame(const Py::Tuple& args)
    {
        return Py::asObject(new Base::PlacementPy(Design::gearFrame(obj<Primitive>(args[0]))));
    }
    Py::Object printGearSpan(const Py::Tuple&)
    {
        return Py::Float(Design::printGearSpan());
    }
    Py::Object printCompensation(const Py::Tuple& args)
    {
        return Py::Float(Design::printCompensation(double(Py::Float(args[0])), bool(Py::Boolean(args[1]))));
    }
    Py::Object physicalMaterialFor(const Py::Tuple& args)
    {
        return Py::String(Design::physicalMaterialFor(Py::String(args[0]).as_std_string(),
                                                      Py::String(args[1]).as_std_string()));
    }
    Py::Object setPhysicalMaterial(const Py::Tuple& args)
    {
        const bool chosen = args.size() < 3 || bool(Py::Boolean(args[2]));
        return Py::Boolean(
            Design::setPhysicalMaterial(obj<Part::Feature>(args[0]), Py::String(args[1]).as_std_string(), chosen));
    }
    Py::Object physicalMaterials(const Py::Tuple&)
    {
        Py::List list;
        for (const auto& m : Design::physicalMaterials()) {
            list.append(Py::TupleN(Py::String(m.name), Py::String(m.uuid)));
        }
        return list;
    }
    Py::Object collisions(const Py::Tuple& args)
    {
        Py::List list;
        for (const auto& [a, b] : Design::collisions(obj<App::Part>(args[0]))) {
            list.append(Py::TupleN(py(a), py(b)));
        }
        return list;
    }
    Py::Object drivingDimensions(const Py::Tuple& args)
    {
        Py::List list;
        for (const auto& d : Design::drivingDimensions(obj<Body>(args[0]), Py::String(args[1]).as_std_string())) {
            Py::Dict item;
            item["owner"] = py(d.owner);
            item["path"] = Py::String(d.path);
            item["label"] = Py::String(d.label);
            item["value"] = Py::Float(d.value);
            item["angle"] = Py::Boolean(d.angle);
            item["expression"] = Py::String(d.expression);
            item["anchor"] = Py::TupleN(Py::Float(d.anchor.x), Py::Float(d.anchor.y), Py::Float(d.anchor.z));
            list.append(item);
        }
        return list;
    }
    Py::Object setDrivingDimension(const Py::Tuple& args)
    {
        std::string error;
        if (!Design::setDrivingDimension(obj(args[0]), Py::String(args[1]).as_std_string(),
                                         double(Py::Float(args[2])), error)) {
            throw Py::ValueError(error);
        }
        return Py::None();
    }
    Py::Object syncNoteParameters(const Py::Tuple& args)
    {
        Design::syncNoteParameters(obj<Note>(args[0]));
        return Py::None();
    }
    Py::Object parameterSet(const Py::Tuple& args)
    {
        return py(Design::parameterSet(doc(args), args.size() < 2 || bool(Py::Boolean(args[1]))));
    }
    static Base::Vector3d vector(const Py::Object& o)
    {
        if (!PyObject_TypeCheck(o.ptr(), &Base::VectorPy::Type)) {
            throw Py::TypeError("expected a vector");
        }
        return *static_cast<Base::VectorPy*>(o.ptr())->getVectorPtr();
    }
    static Design::Correction correction(const Py::Tuple& args)
    {
        Design::Correction c = Design::readCorrection(doc(args), Py::String(args[1]).as_std_string(), vector(args[2]),
                                                      vector(args[3]));
        if (args.size() > 4) {  // Wahl bei Mehrdeutigkeit
            c.element = Py::String(args[4]).as_std_string();
        }
        return c;
    }
    Py::Object readCorrection(const Py::Tuple& args)
    {
        const Design::Correction c = correction(args);
        static const char* kinds[] = {"None", "Thread", "Diameter", "Fillet", "Chamfer", "Pattern", "Offset", "Fit", "Value", "Remove"};
        Py::Dict d;
        d["kind"] = Py::String(kinds[int(c.command.kind)]);
        d["body"] = py(c.body);
        d["element"] = Py::String(c.element);
        Py::List alternatives;
        for (const auto& a : c.alternatives) {
            alternatives.append(Py::String(a));
        }
        d["alternatives"] = alternatives;
        d["text"] = Py::String(Design::describeCorrection(c));
        d["error"] = Py::String(c.error);
        return d;
    }
    Py::Object applyArrow(const Py::Tuple& args)
    {
        std::string error;
        App::DocumentObject* result =
            Design::applyCorrection(Design::readArrow(doc(args), vector(args[1]), vector(args[2]), vector(args[3])), error);
        if (!result) {
            throw Py::ValueError(error);
        }
        return py(result);
    }
    Py::Object applyCorrection(const Py::Tuple& args)
    {
        std::string error;
        App::DocumentObject* result = Design::applyCorrection(correction(args), error);
        if (!result) {
            throw Py::ValueError(error);
        }
        return py(result);
    }
    Py::Object printCheck(const Py::Tuple& args)
    {
        auto body = obj<Body>(args[0]);
        Design::PrintCheckResult r;
        if (args.size() > 1) {  // eigene Richtung und Grenzen (Koordinaten des Körpers)
            r = Design::printCheck(body->Shape.getShape(), vector(args[1]),
                                   args.size() > 2 ? PyFloat_AsDouble(args[2].ptr()) : 45.0,
                                   args.size() > 3 ? PyFloat_AsDouble(args[3].ptr()) : 0.8);
        }
        else {
            r = Design::printCheck(body);
        }
        Py::Dict d;
        d["overhang"] = Py::Float(r.overhangArea);
        d["bed"] = Py::Float(r.bedArea);
        d["thin"] = Py::Float(r.thinArea);
        return d;
    }
    Py::Object printFixes(const Py::Tuple& args)
    {
        Py::List out;
        for (const auto& f : Design::printFixes(doc(args))) {
            out.append(Py::TupleN(Py::String(f.feature->getNameInDocument()), Py::String(f.label), Py::String(f.property),
                                  Py::Float(f.value)));
        }
        return out;
    }
    static TopoDS_Shape shapeArg(const Py::Object& o)
    {
        if (!PyObject_TypeCheck(o.ptr(), &Part::TopoShapePy::Type)) {
            throw Py::TypeError("expected a Part shape");
        }
        return static_cast<Part::TopoShapePy*>(o.ptr())->getTopoShapePtr()->getShape();
    }
    Py::Object elementName(const Py::Tuple& args)
    {
        return Py::String(Design::elementName(shapeArg(args[0]), shapeArg(args[1])));
    }
    Py::Object plate(const Py::Tuple& args)
    {
        TopoDS_Face face;
        double thickness = 0;
        if (!Design::plateOf(shapeArg(args[0]), face, thickness)) {
            return Py::None();
        }
        return Py::TupleN(Py::asObject(Part::TopoShape(face).getPyObject()), Py::Float(thickness));
    }
    Py::Object laserCheck(const Py::Tuple& args)
    {
        const Design::LaserCheckResult r = Design::laserCheck(obj<Body>(args[0])->Shape.getShape());
        Py::List plates;
        for (const double t : r.thicknesses) {
            plates.append(Py::Float(t));
        }
        Py::Dict d;
        d["plates"] = plates;
        d["flat"] = Py::Boolean(r.notFlat.empty());
        return d;
    }
    Py::Object faceBefore(const Py::Tuple& args)
    {
        return Py::String(Design::sameFaceBefore(shapeArg(args[0]), shapeArg(args[1])));
    }
    Py::Object deletionImpact(const Py::Tuple& args)
    {
        if (!PyObject_TypeCheck(args[0].ptr(), &App::DocumentObjectPy::Type)) {
            throw Py::TypeError("expected a document object");
        }
        const auto impact = Design::deletionImpact(static_cast<App::DocumentObjectPy*>(args[0].ptr())->getDocumentObjectPtr());
        const auto names = [](const std::vector<App::DocumentObject*>& list) {
            Py::List out;
            for (auto o : list) {
                out.append(Py::String(o->getNameInDocument()));
            }
            return out;
        };
        Py::Dict d;
        d["along"] = names(impact.bodies);
        d["sketches"] = names(impact.sketches);
        d["broken"] = names(impact.broken);
        return d;
    }
    Py::Object referenceIssues(const Py::Tuple& args)
    {
        Py::List out;
        for (const auto& i : Design::referenceIssues(doc(args))) {
            out.append(Py::TupleN(Py::String(i.object->getNameInDocument()), Py::String(i.property), Py::String(i.element),
                                  Py::String(i.text), Py::Boolean(i.warning)));
        }
        return out;
    }
    Py::Object partsList(const Py::Tuple& args)
    {
        Py::Dict out;
        for (const auto& [name, n] : Design::partsList(doc(args))) {
            out[name] = Py::Long(n);
        }
        return out;
    }
    Py::Object problems(const Py::Tuple& args)
    {
        Py::List out;
        for (const auto& [object, text] : Design::problems(doc(args))) {
            out.append(Py::TupleN(py(object), Py::String(text)));
        }
        return out;
    }
    Py::Object dependents(const Py::Tuple& args)
    {
        Py::List out;
        for (App::DocumentObject* o : Design::dependents(obj<App::DocumentObject>(args[0]))) {
            out.append(py(o));
        }
        return out;
    }
    Py::Object completeDimensions(const Py::Tuple& args)
    {
        auto sketch = obj<Sketcher::SketchObject>(args[0]);
        int dof = 0;
        const int added = Design::completeDimensions(sketch, dof);
        return Py::TupleN(Py::Long(added), Py::Long(dof));
    }
    Py::Object quickMeasure(const Py::Tuple& args)
    {
        std::vector<TopoDS_Shape> shapes;
        for (const auto& a : args) {
            if (!PyObject_TypeCheck(a.ptr(), &Part::TopoShapePy::Type)) {
                throw Py::TypeError("quickMeasure expects Part shapes");
            }
            shapes.push_back(static_cast<Part::TopoShapePy*>(a.ptr())->getTopoShapePtr()->getShape());
        }
        const Design::QuickMeasure m = Design::quickMeasure(shapes);
        Py::Dict d;
        for (const auto& [key, value] : {std::pair {"distance", m.distance}, {"angle", m.angle}, {"diameter", m.diameter}}) {
            if (value >= 0) {
                d[key] = Py::Float(value);
            }
        }
        d["anchor"] = Py::asObject(new Base::VectorPy(m.anchor));
        return d;
    }
    Py::Object partName(const Py::Tuple& args)
    {
        return Py::String(obj<Primitive>(args[0])->partName());
    }
    Py::Object printUp(const Py::Tuple& args)
    {
        return Py::asObject(new Base::VectorPy(Design::printUp(doc(args))));
    }
    Py::Object setPrintUp(const Py::Tuple& args)
    {
        Design::setPrintUp(doc(args), vector(args[1]));
        return Py::None();
    }
    Py::Object process(const Py::Tuple& args)
    {
        return Py::String(Design::process(doc(args)));
    }
    Py::Object setProcess(const Py::Tuple& args)
    {
        Design::setProcess(doc(args), Py::String(args[1]).as_std_string());
        return Py::None();
    }
    Py::Object millCheck(const Py::Tuple& args)
    {
        auto body = obj<Body>(args[0]);
        const Design::MillCheckResult r = args.size() > 1
            ? Design::millCheck(body->Shape.getShape(), vector(args[1]), args.size() > 2 ? PyFloat_AsDouble(args[2].ptr()) : 6.0,
                                args.size() > 3 ? PyFloat_AsDouble(args[3].ptr()) : 4.0)
            : Design::millCheck(body);
        Py::Dict d;
        d["unreachable"] = Py::Float(r.unreachableArea);
        d["narrow"] = Py::Float(r.narrowArea);
        d["deep"] = Py::Float(r.deepArea);
        Py::List corners;
        for (const auto& name : r.cornerEdges) {
            corners.append(Py::String(name));
        }
        d["corners"] = corners;
        return d;
    }
    Py::Object millCorners(const Py::Tuple& args)
    {
        try {
            App::DocumentObject* f = Design::millCorners(obj<Body>(args[0]), args.size() > 1 && PyObject_IsTrue(args[1].ptr()));
            return f ? py(f) : Py::Object();
        }
        catch (const Base::ValueError& e) {
            throw Py::ValueError(e.what());
        }
    }
    Py::Object resinCheck(const Py::Tuple& args)
    {
        const Design::ResinCheckResult r = Design::resinCheck(obj<Body>(args[0]));
        Py::Dict d;
        d["hollows"] = Py::Long(r.hollows);
        d["overhang"] = Py::Float(r.print.overhangArea);
        d["thin"] = Py::Float(r.print.thinArea);
        return d;
    }
    Py::Object drainHollows(const Py::Tuple& args)
    {
        App::DocumentObject* f = Design::drainHollows(obj<Body>(args[0]));
        return f ? py(f) : Py::Object();
    }
    static std::vector<std::string> names(const Py::Object& o)
    {
        std::vector<std::string> out;
        for (const auto& item : Py::Sequence(o)) {
            out.push_back(Py::String(item).as_std_string());
        }
        return out;
    }
    static Py::List pyNames(const std::vector<std::string>& list)
    {
        Py::List out;
        for (const auto& n : list) {
            out.append(Py::String(n));
        }
        return out;
    }
    Py::Object holdCheck(const Py::Tuple& args)
    {
        auto body = obj<Body>(args[0]);
        const Base::Rotation toBody = Design::componentOf(body)->globalPlacement().getRotation().inverse();
        Base::Vector3d up = args.size() > 4 && !args[4].isNone() ? vector(args[4]) : Design::printUp(body->getDocument());
        toBody.multVec(up, up);
        Part::TopoShape shape = body->Shape.getShape();
        const Design::HoldResult r = Design::holdCheck(shape, names(args[1]), vector(args[2]), names(args[3]),
                                                       Design::holdMaterial(), args.size() > 5 ? int(Py::Long(args[5])) : 40000);
        if (!r.error.empty()) {
            throw Py::ValueError(r.error);
        }
        Base::Vector3d where;
        bool across = false;
        Py::Dict d;
        d["safety"] = Py::Float(Design::holdSafety(r, up, 1, &where, &across));
        d["across"] = Py::Boolean(across);
        d["where"] = Py::asObject(new Base::VectorPy(where));
        d["sag"] = Py::Float(r.sag);
        d["voxel"] = Py::Float(r.voxel);
        d["cells"] = Py::Long(r.cells);
        d["converged"] = Py::Boolean(r.converged);
        std::vector<Base::Vector3f> holds, tight, breaks;
        Design::holdColors(r, up, 1, holds, tight, breaks);
        d["colors"] = Py::TupleN(Py::Long(long(holds.size() / 3)), Py::Long(long(tight.size() / 3)), Py::Long(long(breaks.size() / 3)));
        return d;
    }
    Py::Object holdCase(const Py::Tuple& args)
    {
        const Design::HoldCase c = Design::holdCase(obj<Body>(args[0]));
        return Py::TupleN(Py::String(c.amount), Py::Long(c.direction), pyNames(c.load), pyNames(c.fixed));
    }
    Py::Object setHoldCase(const Py::Tuple& args)
    {
        Design::HoldCase c;
        c.amount = Py::String(args[1]).as_std_string();
        c.direction = int(Py::Long(args[2]));
        c.load = names(args[3]);
        c.fixed = names(args[4]);
        Design::setHoldCase(obj<Body>(args[0]), c);
        return Py::None();
    }
    Py::Object holdForce(const Py::Tuple& args)
    {
        return Py::Float(Design::holdForce(Py::String(args[0]).as_std_string()));
    }
    Py::Object holdScrewHoles(const Py::Tuple& args)
    {
        return pyNames(Design::holdScrewHoles(obj<Body>(args[0])->Shape.getShape()));
    }
    Py::Object suggestPrintUp(const Py::Tuple& args)
    {
        return Py::asObject(new Base::VectorPy(Design::suggestPrintUp(doc(args))));
    }
    Py::Object printSize(const Py::Tuple& args)
    {
        return Py::asObject(new Base::VectorPy(Design::printSize(obj<Body>(args[0]))));
    }
    Py::Object fitsPrintBed(const Py::Tuple& args)
    {
        return Py::Boolean(Design::fitsPrintBed(vector(args[0])));
    }
    Py::Object tooBigToPrint(const Py::Tuple& args)
    {
        Design::Body* body = Design::tooBigToPrint(doc(args));
        return body ? py(body) : Py::None();
    }
    Py::Object printSplitPlane(const Py::Tuple& args)
    {
        return Py::asObject(new Base::PlacementPy(Design::printSplitPlane(obj<Body>(args[0]))));
    }
    Py::Object fastenerAt(const Py::Tuple& args)
    {
        const auto vec = [](const Py::Object& o) {
            if (!PyObject_TypeCheck(o.ptr(), &Base::VectorPy::Type)) {
                throw Py::TypeError("expected a vector");
            }
            return *static_cast<Base::VectorPy*>(o.ptr())->getVectorPtr();
        };
        try {
            return py(Design::makeFastener(obj<Body>(args[0]), vec(args[1]), vec(args[2])));
        }
        catch (const Base::ValueError& e) {
            throw Py::ValueError(e.what());
        }
    }
    Py::Object fingerJoints(const Py::Tuple& args)
    {
        std::vector<Body*> bodies;
        for (const auto& item : Py::Sequence(args[0])) {
            bodies.push_back(obj<Body>(item));
        }
        try {
            return py(Design::makeFingerJoints(bodies));
        }
        catch (const Base::ValueError& e) {
            throw Py::ValueError(e.what());
        }
    }
    Py::Object stableRef(const Py::Tuple& args)
    {
        App::DocumentObject* o = obj(args[0]);
        std::string element = Py::String(args[1]).as_std_string();
        Design::stableRef(o, element);
        return Py::TupleN(py(o), Py::String(element));
    }
    Py::Object folder(const Py::Tuple& args)
    {
        return py(Design::folder(obj<App::Part>(args[0]), Py::String(args[1]).as_std_string().c_str()));
    }
};
}  // namespace Design

PyMOD_INIT_FUNC(Design)
{
    try {
        Base::Interpreter().runString("import Part");
        Base::Interpreter().runString("import Sketcher");
        Base::Interpreter().runString("import PartDesign");  // Design::Midplane erbt von PartDesign::Plane
    }
    catch (const Base::Exception& e) {
        PyErr_SetString(PyExc_ImportError, e.what());
        PyMOD_Return(nullptr);
    }
    PyObject* mod = Base::Interpreter().addModule(new Design::Module);

    // Externe Kanten an einem Body erzeugten einen Abhängigkeitskreis (Skizze -> Body -> späteres Feature -> Skizze):
    // das Dokument rechnete dann nie fertig, alles wurde langsam und Profile fehlten
    Sketcher::SketchObject::externalRefHook = [](const Sketcher::SketchObject* sketch, App::DocumentObject*& obj,
                                                 std::string& element) { Design::sketchRef(sketch, obj, element); };

    // Idee 3: ändert sich ein Parameter anderswo (Maß am Modell, Parameter-Dialog), zieht die Notiz nach
    App::GetApplication().signalChangedObject.connect([](const App::DocumentObject& obj, const App::Property& prop) {
        if (obj.isDerivedFrom<App::VarSet>() && std::strcmp(obj.Label.getValue(), "Parameters") == 0 && prop.getName()) {
            Design::parameterChanged(const_cast<App::DocumentObject*>(&obj), prop.getName());
        }
        // Phase 11.8: Komponente bewegt -> Schritte über Komponentengrenzen neu rechnen; sie hängen nicht an deren Lage,
        // ihr Werkzeug muss aber in die neue Lage der anderen Komponente
        App::Document* doc = obj.getDocument();
        if (!obj.isDerivedFrom<App::Part>() || &prop != &static_cast<const App::Part&>(obj).Placement || !doc
            || doc->testStatus(App::Document::Restoring)) {
            return;
        }
        for (auto o : doc->getObjectsOfType(Design::Feature::getClassTypeId())) {
            bool across = false;
            for (const char* name : {"Bodies", "ToolBodies"}) {
                if (auto list = freecad_cast<App::PropertyLinkList*>(o->getPropertyByName(name))) {
                    for (auto b : list->getValues()) {
                        across = across || (b && Design::componentOf(b) != Design::componentOf(o));
                    }
                }
            }
            if (across) {
                o->touch();
            }
        }
    });

    App::GetApplication().signalRecomputed.connect([](const App::Document& doc) {
        Design::refreshNoteValues(const_cast<App::Document*>(&doc));
        // F8: eingerastete Räder rasten nach anderen Zähnezahlen (Konfiguration) wieder ein; Python nur, wenn eins da ist
        const auto partner = [](App::DocumentObject* o) {
            auto p = freecad_cast<App::PropertyString*>(o->getPropertyByName("Partner"));
            return p && *p->getValue();
        };
        if (std::ranges::any_of(doc.getObjects(), partner)) {
            try {
                Base::PyGILStateLocker lock;
                Base::Interpreter().runString(("import FreeCAD, DesignGears\nDesignGears.resnap(FreeCAD.getDocument('"
                                               + std::string(doc.getName()) + "'))").c_str());
            }
            catch (const Base::Exception& e) {
                e.reportException();
            }
        }
    });
    App::GetApplication().signalFinishRestoreDocument.connect([](const App::Document& doc) {
        Design::restoreParameterUnits(const_cast<App::Document*>(&doc));
    });

    Design::Body::init();
    Design::Profiles::init();
    Design::Feature::init();
    Design::Extrude::init();
    Design::Revolve::init();
    Design::DressUp::init();
    Design::Fillet::init();
    Design::Chamfer::init();
    Design::Shell::init();
    Design::Combine::init();
    Design::Move::init();
    Design::Mirror::init();
    Design::Pattern::init();
    Design::Hole::init();
    Design::PressPull::init();
    Design::RemoveFace::init();
    Design::Import::init();
    Design::CodeStep::init();
    Design::Sweep::init();
    Design::Loft::init();
    Design::Primitive::init();
    Design::Draft::init();
    Design::Scale::init();
    Design::Split::init();
    Design::Thread::init();
    Design::Fitting::init();
    Design::Fastener::init();
    Design::FingerJoint::init();
    Design::Slices::init();
    Design::DrainHoles::init();
    Design::Rib::init();
    Design::ReplaceFace::init();
    Design::SplitFace::init();
    Design::Emboss::init();
    Design::Joint::init();
    Design::Midplane::init();
    Design::Note::init();
    Design::Scribble::init();

    PyMOD_Return(mod);
}
