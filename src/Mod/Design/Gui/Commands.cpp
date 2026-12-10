// SPDX-License-Identifier: LGPL-2.1-or-later

#include <iomanip>
#include <sstream>

#include <App/Datums.h>
#include <App/Document.h>
#include <App/DocumentObjectGroup.h>
#include <App/Origin.h>
#include <App/Part.h>
#include <Gui/Application.h>
#include <Gui/Action.h>
#include <Gui/Command.h>
#include <Gui/Control.h>
#include <Gui/Document.h>
#include <Gui/QuantitySpinBox.h>
#include <Gui/TaskView/TaskDialog.h>
#include <Base/Console.h>
#include <Base/Interpreter.h>
#include <Gui/ActiveObjectList.h>
#include <Gui/MainWindow.h>
#include <Gui/WaitCursor.h>
#include <Gui/MDIView.h>
#include <Gui/Selection/Selection.h>
#include <Gui/ViewProviderCoordinateSystem.h>
#include <Gui/ViewProviderGeometryObject.h>
#include <Mod/Design/App/Features.h>
#include <Mod/Sketcher/App/Constraint.h>
#include <Mod/Sketcher/App/SketchObject.h>
#include <Mod/Sketcher/Gui/FontProvider.h>
#include <Base/BoundBox.h>
#include <Standard_Failure.hxx>
#include <Mod/Part/App/Geometry.h>
#include <Mod/Part/App/AttachExtension.h>
#include <Mod/Part/App/Attacher.h>
#include <Gui/View3DInventor.h>
#include <Gui/View3DInventorViewer.h>
#include <BRepAdaptor_Curve.hxx>
#include <BRepBndLib.hxx>
#include <BRepExtrema_DistShapeShape.hxx>
#include <BRepBuilderAPI_Copy.hxx>
#include <BRepBuilderAPI_MakeVertex.hxx>
#include <TopoDS_Iterator.hxx>
#include <Bnd_Box.hxx>
#include <TopExp_Explorer.hxx>
#include <Mod/Part/App/Part2DObject.h>
#include <TopTools_ListOfShape.hxx>
#include <TopTools_IndexedDataMapOfShapeListOfShape.hxx>
#include <TopoDS_Vertex.hxx>
#include <gp_Pln.hxx>
#include <QCheckBox>
#include <QScrollArea>
#include <QComboBox>
#include <QInputDialog>
#include <QListWidget>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <Mod/Part/App/TopoShapePy.h>
#include <QStandardPaths>
#include <QLabel>
#include <cstring>
#include <App/ObjectIdentifier.h>
#include <App/Expression.h>
#include <App/ExpressionParser.h>
#include <Mod/Design/App/DxfCleanup.h>
#include <Mod/Design/App/NoteParameters.h>
#include <QImage>
#include <Mod/Design/App/PhotoContour.h>
#include <QDialogButtonBox>
#include <QDialog>
#include <QLineEdit>
#include <QHeaderView>
#include <QTableWidget>
#include <App/Material.h>
#include <QToolButton>
#include <QAbstractButton>
#include <QApplication>
#include <QDrag>
#include <QDropEvent>
#include <QMenu>
#include <QMimeData>
#include <QMouseEvent>
#include <QPointer>
#include <Inventor/SoPickedPoint.h>
#include <Inventor/SoRenderManager.h>
#include <Inventor/nodes/SoCamera.h>
#include <QDoubleSpinBox>
#include <QGraphicsItem>
#include <QGraphicsProxyWidget>
#include <QGraphicsScene>
#include <QGraphicsSceneHoverEvent>
#include <QGraphicsSceneMouseEvent>
#include <QHBoxLayout>
#include <App/Application.h>
#include <App/GeoFeature.h>
#include <Mod/Part/App/PartFeature.h>
#include <array>
#include <map>
#include <QPushButton>
#include <QGridLayout>
#include <QVBoxLayout>
#include <BRep_Tool.hxx>
#include <BRepGProp_Face.hxx>
#include <GeomAPI_ProjectPointOnSurf.hxx>
#include <TopExp.hxx>
#include <TopoDS.hxx>
#include <GeomConvert.hxx>
#include <Geom_BezierCurve.hxx>
#include <Geom_Ellipse.hxx>
#include <gp_Ax2.hxx>
#include <Geom_TrimmedCurve.hxx>
#include <TColgp_Array1OfPnt.hxx>
#include <QPaintDevice>
#include <QPaintEngine>
#include <QPainter>
#include <QPainterPath>
#include <QRegularExpression>
#include <set>
#include <QSvgRenderer>
#include <QXmlStreamReader>

#include "ScribbleShapes.h"
#include "ViewProviders.h"

#include <BRepAdaptor_Surface.hxx>
#include <BRepAlgoAPI_Common.hxx>
#include <BRepGProp.hxx>
#include <GProp_GProps.hxx>
#include <TopExp.hxx>
#include <TopTools_IndexedMapOfShape.hxx>
#include <TopoDS.hxx>
#include <TopoDS_Edge.hxx>

#include <QClipboard>
#include <QDesktopServices>
#include <QDir>
#include <QFileDialog>
#include <QFileInfo>
#include <QDateTime>
#include <QLocale>
#include <QFormLayout>
#include <QMessageBox>
#include <QTimer>

#include <functional>
#include <memory>
#include <Gui/Shell/GlassPanel.h>
#include <Gui/Shell/Shell.h>
#include <Gui/Shell/Theme.h>

using Gui::Shell::T;

namespace
{

/// Aktive Komponente (Doppelklick im Browser), sonst die Root-Komponente
App::Part* activeContainer(App::Document* doc)
{
    if (auto gdoc = Gui::Application::Instance->getDocument(doc)) {
        if (auto view = gdoc->getActiveView()) {
            auto part = view->getActiveObject<App::Part*>(PARTKEY);
            if (part && Design::isComponent(part)) {
                return part;
            }
        }
    }
    return Design::root(doc, true);
}

Gui::ViewProviderCoordinateSystem* originView(App::Part* root)
{
    return freecad_cast<Gui::ViewProviderCoordinateSystem*>(
        Gui::Application::Instance->getViewProvider(root->getOrigin())
    );
}

using Design::elementName;
using Design::stableRef;

/// Ursprungsebene oder Konstruktionsebene (Offset Plane)
bool isPlane(const App::DocumentObject* obj)
{
    static const Base::Type datum = Base::Type::fromName("Part::Datum");
    return obj && (obj->isDerivedFrom<App::Plane>() || (!datum.isBad() && obj->getTypeId().isDerivedFrom(datum)));
}

bool isPlanarFace(App::DocumentObject* obj, const std::string& element)
{
    auto feature = freecad_cast<Part::Feature*>(obj);
    if (!feature || element.rfind("Face", 0) != 0) {
        return false;
    }
    const Part::TopoShape face = feature->Shape.getShape().getSubTopoShape(element.c_str(), true);
    return !face.isNull() && BRepAdaptor_Surface(TopoDS::Face(face.getShape())).GetType() == GeomAbs_Plane;
}

/// Neue, nicht angehängte Skizze mit Profiles-Begleiter in der Komponente root (ohne Transaktion)
Sketcher::SketchObject* newSketch(App::Part* root)
{
    return static_cast<Sketcher::SketchObject*>(Design::newSketch(root));
}

/// Neue Skizze mit Profiles-Begleiter in der Komponente der Ebene bzw. des Körpers (ohne Transaktion)
Sketcher::SketchObject* addSketch(App::DocumentObject* support, const std::string& element)
{
    Sketcher::SketchObject* sketch = newSketch(Design::componentOf(support));
    sketch->AttachmentSupport.setValue(support, std::vector<std::string> {element});
    sketch->MapMode.setValue("FlatFace");
    return sketch;
}

void createSketch(App::DocumentObject* support, std::string element)
{
    // Skizze auf einer Körperfläche an den Timeline-Zustand hängen (das Feature, das den Body gerade
    // erzeugt hat), nicht an den Body: sonst entsteht ein Kreis, sobald ein Feature aus dieser Skizze
    // denselben Body verändert. So bezieht sich die Skizze wie in Fusion auf den Körper zu diesem Zeitpunkt.
    stableRef(support, element);

    App::Document* doc = support->getDocument();
    doc->openTransaction("Create Sketch");
    Sketcher::SketchObject* sketch = addSketch(support, element);
    doc->recompute();
    // Körperfläche: ihren Rand wie in Fusion projizieren, als Hilfslinien zum Fangen (bilden keine Profile).
    // Erst nach dem Recompute: die Projektion braucht die Lage der Skizze.
    if (!element.empty()) {
        sketch->addExternal(support, element.c_str(), /*defining*/ false);
        doc->recompute();
    }
    doc->commitTransaction();

    Gui::Document* gdoc = Gui::Application::Instance->getDocument(doc);
    gdoc->setEdit(gdoc->getViewProvider(sketch));
}

/// Wartet nach "Create Sketch" auf einen Klick auf eine Ursprungsebene oder eine ebene Körperfläche.
/// Solange sind die Ursprungsebenen eingeblendet, wie in Fusion. Esc bricht ab.
/// Mit eigenem picked (Bohrung) nur ebene Körperflächen, ohne eingeblendete Ebenen.
class PlanePicker: public QObject, public Gui::SelectionObserver
{
public:
    /// Gewählte Ebene oder Fläche: Objekt, Element ("FaceN", bei Ebenen leer) und Klickpunkt (global)
    using Picked = std::function<void(App::DocumentObject*, const std::string&, const Base::Vector3d&)>;

    PlanePicker(App::Part* root, Picked picked, bool planes)
        : root(root)
        , picked(std::move(picked))
        , planes(planes)
    {
        if (auto view = planes ? originView(root) : nullptr) {
            view->setTemporaryVisibility(Gui::DatumElement::Planes);
        }
        Gui::Selection().clearSelection();
        if (planes) {
            Gui::getMainWindow()->showMessage(T("Select a plane or a planar face for the sketch"));
        }
        qApp->installEventFilter(this);
    }

    ~PlanePicker() override
    {
        if (root.expired() || !planes) {
            return;
        }
        if (auto view = originView(root.get<App::Part>())) {
            view->resetTemporaryVisibility();
        }
    }

    static void start(App::Part* root)
    {
        start(root, [](App::DocumentObject* obj, const std::string& element, const Base::Vector3d&) {
            createSketch(obj, isPlane(obj) ? std::string() : element);
        }, true);
    }
    static void start(App::Part* root, Picked picked, bool planes)
    {
        active.reset();  // erst den alten abbauen, sonst blendet sein Destruktor die Ebenen des neuen wieder aus
        active = std::make_unique<PlanePicker>(root, std::move(picked), planes);
    }
    static void stop()
    {
        active.reset();
    }

private:
    bool eventFilter(QObject*, QEvent* event) override
    {
        if (event->type() == QEvent::KeyPress && static_cast<QKeyEvent*>(event)->key() == Qt::Key_Escape) {
            QTimer::singleShot(0, &stop);  // nicht mitten im eigenen Filter löschen
        }
        return false;
    }

    void onSelectionChanged(const Gui::SelectionChanges& msg) override
    {
        if (msg.Type != Gui::SelectionChanges::AddSelection) {
            return;
        }
        if (Gui::Control().activeDialog()) {  // ein anderes Werkzeug läuft (Abrunden …): dessen Klick, nicht unserer
            QTimer::singleShot(0, &stop);
            return;
        }
        App::DocumentObject* leaf = msg.Object.getSubObject();
        const std::string element = msg.Object.getOldElementName();
        if (!leaf || !((planes && isPlane(leaf)) || isPlanarFace(leaf, element))) {
            return;
        }
        App::DocumentObjectT target(leaf);
        const Base::Vector3d point(msg.x, msg.y, msg.z);
        // Nicht mitten im Selektions-Callback Objekte anlegen und den Edit-Modus starten
        QTimer::singleShot(0, [target, element, point] {
            if (!active) {  // inzwischen abgebrochen oder schon aus einer Vorauswahl skizziert
                return;
            }
            const Picked pick = active->picked;
            stop();
            Gui::Selection().clearSelection();
            if (auto obj = target.getObject()) {
                pick(obj, element, point);
            }
        });
    }

    App::DocumentObjectWeakPtrT root;
    Picked picked;
    bool planes;
    static inline std::unique_ptr<PlanePicker> active;
};

/// Kleiner Befehl mit Funktion statt eigener Klasse je Werkzeug
class DesignCommand: public Gui::Command
{
public:
    DesignCommand(const char* name, const char* text, const char* tip, const char* pixmap, const char* accel,
                  std::function<void(App::Document*)> run)
        : Command(name)
        , run(std::move(run))
    {
        sAppModule = "Design";
        sGroup = "Design";
        sMenuText = text;
        sToolTipText = tip;
        sWhatsThis = name;
        sStatusTip = tip;
        sPixmap = pixmap;
        sAccel = accel;
        eType = NoTransaction;  // Transaktion verwaltet der Werkzeug-Dialog selbst (Abbrechen = alles zurück)
    }
    const char* className() const override
    {
        return "DesignCommand";
    }

protected:
    void activated(int) override
    {
        run(getDocument());
    }
    bool isActive() override
    {
        return hasActiveDocument() && !Gui::Control().activeDialog();
    }

private:
    std::function<void(App::Document*)> run;
};

void toolHint(const QString& tool, const QString& text);

/// Skizze, die gerade bearbeitet wird (oder keine)
Sketcher::SketchObject* editedSketch()
{
    Gui::Document* gdoc = Gui::Application::Instance->activeDocument();
    auto vp = gdoc ? dynamic_cast<Gui::ViewProviderDocumentObject*>(gdoc->getInEdit()) : nullptr;
    return vp ? freecad_cast<Sketcher::SketchObject*>(vp->getObject()) : nullptr;
}

/// Phase 11.6 "Was fehlt noch?" in der Sketch Palette: die Zeile sagt, wie viele Maße fehlen ("Fully defined", wenn
/// nichts), ein Klick ergänzt sie nach Absicht (Design::completeDimensions), in einer Transaktion.
class SketchCompleteCommand: public DesignCommand
{
public:
    SketchCompleteCommand()
        : DesignCommand("Design_SketchComplete", "Complete Dimensions",
                        "Complete Dimensions: add the dimensions the sketch still needs", "Sketcher_Dimension", "",
                        [](App::Document*) { complete(); })
    {}

private:
    static void complete()
    {
        Sketcher::SketchObject* sketch = editedSketch();
        if (!sketch) {
            return;
        }
        App::Document* doc = sketch->getDocument();
        doc->openTransaction("Complete Dimensions");
        int dof = 0;
        const int added = Design::completeDimensions(sketch, dof);
        doc->commitTransaction();
        sketch->touch();
        doc->recompute();
        toolHint(T("Complete Dimensions"), dof == 0 ? T("Added %1 dimensions. The sketch is fully defined.").arg(added)
                                                    : T("Added %1 dimensions. Still free: %2 (e.g. construction lines).")
                                                          .arg(added)
                                                          .arg(dof));
    }

protected:
    bool isActive() override
    {
        Sketcher::SketchObject* sketch = editedSketch();
        const int dof = sketch ? sketch->getLastDoF() : 0;
        if (QAction* action = getAction() ? getAction()->action() : nullptr) {
            // Text der Zeile in der Palette (Shell liest paletteText, wenn sich die Aktion ändert)
            const QString text = dof == 1 ? T("1 dimension missing")
                                 : dof > 1 ? T("%1 dimensions missing").arg(dof)
                                           : T("Fully defined");
            if (action->property("paletteText").toString() != text) {
                action->setProperty("paletteText", text);
                action->setToolTip(text + QStringLiteral(". ") + (dof > 0 ? T("Click to add the missing dimensions: symmetric when centered, then "
                                               "sizes, then the distance to the origin")
                                           : T("Nothing missing: every element has its size and place")));
            }
        }
        return sketch && dof > 0;
    }
};

/// Neues Post-it. Auch mitten in der Skizze (man rechnet oft beim Zeichnen), aber nicht in einem Werkzeug-Dialog:
/// dessen Abbrechen nähme das neue Post-it mit zurück.
class NoteCommand: public DesignCommand
{
public:
    NoteCommand()
        : DesignCommand("Design_Note", "Note", "Note: stays on screen, also in sketches. A line ending in = is calculated",
                        "TextDocument", "", run)
    {}

protected:
    bool isActive() override
    {
        if (!hasActiveDocument()) {
            return false;
        }
        auto edit = dynamic_cast<Gui::ViewProviderDocumentObject*>(getActiveGuiDocument()->getInEdit());
        return !Gui::Control().activeDialog() || (edit && edit->getObject()->isDerivedFrom<Sketcher::SketchObject>());
    }

private:
    static void run(App::Document* doc)
    {
        const bool own = !doc->hasPendingTransaction();
        if (own) {
            doc->openTransaction("New Note");
        }
        // leicht versetzt, damit ein neues Post-it das vorige nicht genau verdeckt
        const int shift = 24 * (int(doc->getObjectsOfType(Design::Note::getClassTypeId()).size()) % 6);
        auto note = static_cast<Design::Note*>(doc->addObject("Design::Note", "Note"));
        Design::folder(Design::root(doc, true), "Notes")->addObject(note);
        note->OffsetX.setValue(note->OffsetX.getValue() + shift);
        note->OffsetY.setValue(note->OffsetY.getValue() + shift);
        if (own) {
            doc->recompute();
            doc->commitTransaction();
        }
        else {
            note->purgeTouched();  // in der Skizze kein Neuberechnen: kein "veraltet"-Abzeichen im Browser
        }
    }
};

/// Neues Scribble in der aktiven Komponente, im Ordner "Scribbles" (ohne Transaktion)
App::DocumentObject* newScribble(App::Document* doc)
{
    App::Part* root = activeContainer(doc);
    auto scribble = doc->addObject("Design::Scribble", "Scribble");
    App::DocumentObjectGroup* folder = Design::folder(root, "Scribbles");
    folder->addObject(scribble);
    // im Browser zwischen Skizzen und Notizen: ein neuer Ordner käme sonst hinter einen schon vorhandenen "Notes"
    auto items = root->Group.getValues();
    const auto notes = std::find_if(items.begin(), items.end(), [](App::DocumentObject* obj) {
        std::string name = obj->getNameInDocument();
        name.erase(name.find_last_not_of("0123456789") + 1);
        return obj->isDerivedFrom<App::DocumentObjectGroup>() && name == "Notes";
    });
    const auto mine = std::find(items.begin(), items.end(), folder);
    if (notes < mine && mine != items.end()) {
        items.erase(mine);
        items.insert(notes, folder);
        root->Group.setValues(items);
    }
    return scribble;
}

/// Neues Scribble in der aktiven Komponente; das Zeichenblatt öffnet sich gleich (XY-Ebene, Kamera gerade darauf)
class ScribbleCommand: public DesignCommand
{
public:
    ScribbleCommand()
        : DesignCommand("Design_Scribble", "Scribble",
                        "Scribble: draw freely with a pen tablet or the mouse. Hold still at the end of a stroke to "
                        "straighten it",
                        nullptr, "", run)
    {}

protected:
    bool isActive() override
    {
        return hasActiveDocument() && !Gui::Control().activeDialog() && !getActiveGuiDocument()->getInEdit();
    }

private:
    static void run(App::Document* doc)
    {
        doc->openTransaction("New Scribble");
        auto scribble = newScribble(doc);
        doc->recompute();
        doc->commitTransaction();
        Gui::Document* gdoc = Gui::Application::Instance->getDocument(doc);
        gdoc->setEdit(gdoc->getViewProvider(scribble));
    }
};

/// Idee 1: Rotstift. Ein Korrektur-Scribble mit Transparentpapier, das Blatt quer zur Blickrichtung vor dem Modell,
/// roter Fineliner: aufs Modell schreiben (R2 an eine Kante, M5 auf eine Fläche …), dann "Korrekturen ausführen"
/// Hinweis wie MyCADs übrige Meldungen: Benachrichtigung unter dem ViewCube, verschwindet von selbst
void notify(const QString& text)
{
    Base::Console().send<Base::LogStyle::Notification, Base::IntendedRecipient::User, Base::ContentType::Translated>(
        "MyCAD", "{}", text.toStdString());
}

/// Hinweis eines Werkzeugs ("Skalieren: Wähle erst …") unter dem ViewCube statt als Fenster, das man wegklicken muss
/// (MyStyle: keine Meldungsfenster nur zur Information; echte Fehler bleiben Fenster)
void toolHint(const QString& tool, const QString& text)
{
    notify(tool + QStringLiteral(": ") + text);
}

void startRedPen(App::Document* doc)
{
    auto view = qobject_cast<Gui::View3DInventor*>(Gui::getMainWindow()->activeWindow());
    if (!view) {
        return;
    }
    Gui::View3DInventorViewer* viewer = view->getViewer();
    const SbRotation orientation = viewer->getCameraOrientation();
    float q[4];
    orientation.getValue(q[0], q[1], q[2], q[3]);
    const Base::Rotation rotation(q[0], q[1], q[2], q[3]);
    const Base::Vector3d toEye = rotation.multVec(Base::Vector3d(0, 0, 1));
    Base::BoundBox3d box;
    for (auto obj : doc->getObjectsOfType(Design::Body::getClassTypeId())) {
        auto body = static_cast<Design::Body*>(obj);
        if (body->Visibility.getValue() && !body->Shape.getShape().isNull()) {
            Part::TopoShape shape = body->Shape.getShape();
            shape.setPlacement(Design::componentOf(body)->globalPlacement());
            box.Add(shape.getBoundBox());
        }
    }
    const Base::Vector3d center = box.IsValid() ? box.GetCenter() : Base::Vector3d();
    const double ahead = box.IsValid() ? box.CalcDiagonalLength() / 2 + 1 : 0;  // vor dem Modell, damit die Tinte vorn liegt
    doc->openTransaction("Red Pen");
    auto scribble = static_cast<Design::Scribble*>(newScribble(doc));
    scribble->Label.setValue(T("Corrections").toStdString());
    scribble->Sheet.setValue(Base::Placement(center + toEye * ahead, rotation));
    scribble->Tracing.setValue(true);
    scribble->OnModel.setValue(true);  // die Tinte zeigt sich auf dem Modell, nicht auf dem Blatt davor
    doc->recompute();
    doc->commitTransaction();
    DesignGui::ViewProviderScribble::setTool(DesignGui::ViewProviderScribble::Tool::Pen);
    DesignGui::ViewProviderScribble::setColor(Base::Color(0xFF383CFFu));
    Gui::Document* gdoc = Gui::Application::Instance->getDocument(doc);
    gdoc->setEdit(gdoc->getViewProvider(scribble));
}

}  // namespace

/// Gelesene Zeilen des Scribbles als Rotstift-Korrekturen: Tinte zielt entlang der Blatt-Normale aufs Modell
std::vector<Design::Correction> DesignGui::correctionsOf(Design::Scribble* scribble)
{
    App::Document* doc = scribble->getDocument();
    const auto strokes = scribble->strokes();
    const Base::Matrix4D toSheet = scribble->Sheet.getValue().inverse().toMatrix();
    // Durchgestrichen: ein gerader, eher waagerechter Freihand-Strich auf diesem Blatt, allein (eine geschriebene 1 steht
    // senkrecht, ein Minus gehört zu einer Zeile mit Zahl) heißt "weg". Die Erkennung liest so einen Strich meist gar nicht.
    const auto straightAcross = [&](size_t i) {
        const auto& s = strokes[i];
        if (s.kind != Design::Scribble::Free || s.tool == Design::Scribble::Marker || s.points.size() < 2) {
            return false;
        }
        double path = 0;
        for (size_t k = 1; k < s.points.size(); ++k) {
            path += (s.points[k] - s.points[k - 1]).Length();
        }
        const Base::Vector3d a = toSheet * s.points.front(), b = toSheet * s.points.back();
        return std::abs(a.z) < 1e-3 && std::abs(b.z) < 1e-3 && path > 1e-6 && (b - a).Length() > 0.95 * path
            && std::abs(b.x - a.x) > std::abs(b.y - a.y);
    };
    auto lines = DesignGui::readScribble(scribble);
    std::set<size_t> written;  // Striche, die zu einer gelesenen Zeile mit mehr als einem Strich gehören
    for (const auto& line : lines) {
        if (line.strokes.size() > 1) {
            written.insert(line.strokes.begin(), line.strokes.end());
        }
    }
    std::erase_if(lines, [&](const ScribbleRead::Line& line) { return line.strokes.size() == 1 && straightAcross(line.strokes.front()); });
    for (size_t i = 0; i < strokes.size(); ++i) {
        if (!written.count(i) && straightAcross(i)) {
            ScribbleRead::Line strike;
            strike.text = QStringLiteral("weg");
            strike.strokes = {i};
            lines.push_back(strike);
        }
    }
    // 12.12 Pfeil von einer Fläche (gezeichnet oder mit dem Pfeil-Werkzeug): Press Pull um die Pfeillänge. Was die
    // Handschrift aus so einem Strich liest, zählt nicht
    std::vector<Design::Correction> corrections;
    std::set<size_t> arrows;
    for (size_t i = 0; i < strokes.size(); ++i) {
        const auto& s = strokes[i];
        if (written.count(i) || s.points.size() < 2) {
            continue;
        }
        int tip = -1;  // Freihand oder das Pfeil-Werkzeug (offenes Vieleck: Schaft, Spitze, Widerhaken)
        if (s.kind == Design::Scribble::Free || s.kind == Design::Scribble::Polygon) {
            std::vector<ScribbleShapes::P> flat;
            for (const auto& p : s.points) {
                const Base::Vector3d q = toSheet * p;
                flat.push_back({q.x, q.y});
            }
            tip = ScribbleShapes::arrowTip(flat);
        }
        if (tip > 0 && size_t(tip) < s.points.size()) {
            const Design::Correction c = Design::readArrow(doc, s.points.front(), s.points[size_t(tip)], -s.normal);
            if (c.command.kind == RedPen::Kind::Offset && !c.body) {
                continue;
            }
            if (c.command.kind != RedPen::Kind::None) {
                corrections.push_back(c);
                arrows.insert(i);
            }
        }
    }
    std::erase_if(lines, [&](const ScribbleRead::Line& line) {
        return std::ranges::any_of(line.strokes, [&](size_t i) { return arrows.count(i) > 0; });
    });
    for (ScribbleRead::Line& line : lines) {
        if (line.text != QLatin1String("weg") || line.strokes.size() != 1 || !straightAcross(line.strokes.front())) {
            ScribbleRead::correct(line);
        }
        Base::Vector3d center, normal;
        size_t count = 0;
        for (size_t i : line.strokes) {
            for (const auto& p : strokes[i].points) {
                center += p;
                ++count;
            }
            normal = strokes[i].normal;
        }
        if (!count) {
            continue;
        }
        Design::Correction c = Design::readCorrection(doc, line.text.toStdString(), center / double(count), -normal);
        if (c.command.kind != RedPen::Kind::None) {  // Notizen und Skizzen auf dem Blatt bleiben einfach Tinte
            corrections.push_back(c);
        }
    }
    return corrections;
}

namespace
{
void readCorrections(DesignGui::ViewProviderScribble* vp)
{
    auto scribble = static_cast<Design::Scribble*>(vp->getObject());
    const auto corrections = DesignGui::correctionsOf(scribble);
    if (corrections.empty()) {  // nur ein Hinweis, kein Meldungsfenster (MyStyle: keine Alerts nur zur Information)
        notify(T("No corrections found. Write for example R2 next to an edge, M5 on a face or +5 on a face."));
        return;
    }
    DesignGui::showCorrections(scribble->getDocument(), corrections);
}

/// Befehl im offenen Scribble (Toolbar und Palette des Zeichenmodus)
class ScribbleTool: public DesignCommand
{
public:
    ScribbleTool(const char* name, const char* text, const char* tip, std::function<void(DesignGui::ViewProviderScribble*)> act)
        : DesignCommand(name, text, tip, nullptr, "", [act](App::Document*) {
            if (auto vp = DesignGui::ViewProviderScribble::editing()) {
                act(vp);
            }
        })
    {}

protected:
    bool isActive() override
    {
        return DesignGui::ViewProviderScribble::editing() != nullptr;
    }
};

}  // namespace

/// Geometrie eines Strichs in Skizzen-Koordinaten (z = 0): Linie, Rechteck und Vieleck als Linien, Kreis, Bogen und
/// Ellipse als solche, Freihand vereinfacht und an Knicken geteilt (gerade Stücke Linien, gebogene Splines).
/// kind wie Design::Scribble::Kind (= ScribbleShapes::Kind); Scribble -> Skizze und der Stift in der Skizze
void DesignGui::strokeGeometry(int kind, const std::vector<Base::Vector3d>& pts,
                               std::vector<std::unique_ptr<Part::Geometry>>& geos)
{
    const auto segment = [&geos](const Base::Vector3d& a, const Base::Vector3d& b) {
        if ((b - a).Length() > 1e-6) {
            auto line = std::make_unique<Part::GeomLineSegment>();
            line->setPoints(a, b);
            geos.push_back(std::move(line));
        }
    };
    if (kind == Design::Scribble::Line || kind == Design::Scribble::Rectangle || kind == Design::Scribble::Polygon
        || pts.size() == 2) {
        for (size_t i = 1; i < pts.size(); ++i) {
            segment(pts[i - 1], pts[i]);
        }
    }
    else if (kind == Design::Scribble::Circle) {
        Base::Vector3d center;
        for (size_t i = 0; i + 1 < pts.size(); ++i) {  // der letzte Punkt wiederholt den ersten
            center += pts[i] / double(pts.size() - 1);
        }
        auto circle = std::make_unique<Part::GeomCircle>();
        circle->setCenter(center);
        circle->setRadius((pts.front() - center).Length());
        geos.push_back(std::move(circle));
    }
    else if (kind == Design::Scribble::Arc && pts.size() > 2) {
        // Kreis durch Anfang, Mitte und Ende; die Skizze will Bögen gegen den Uhrzeigersinn
        const Base::Vector3d a = pts.front(), m = pts[pts.size() / 2], b = pts.back();
        const double d = 2 * (a.x * (m.y - b.y) + m.x * (b.y - a.y) + b.x * (a.y - m.y));
        if (std::abs(d) > 1e-9) {
            const auto sq = [](const Base::Vector3d& p) { return p.x * p.x + p.y * p.y; };
            const Base::Vector3d c((sq(a) * (m.y - b.y) + sq(m) * (b.y - a.y) + sq(b) * (a.y - m.y)) / d,
                                   (sq(a) * (b.x - m.x) + sq(m) * (a.x - b.x) + sq(b) * (m.x - a.x)) / d, 0);
            const auto angle = [&c](const Base::Vector3d& p) { return std::atan2(p.y - c.y, p.x - c.x); };
            double t0 = angle(a), t1 = angle(b);
            const auto ccw = [](double from, double to) { return std::fmod(to - from + 4 * M_PI, 2 * M_PI); };
            if (ccw(t0, angle(m)) > ccw(t0, t1)) {
                std::swap(t0, t1);  // die Mitte liegt nicht gegen den Uhrzeigersinn zwischen den Enden
            }
            auto arc = std::make_unique<Part::GeomArcOfCircle>();
            arc->setCenter(c);
            arc->setRadius((a - c).Length());
            arc->setRange(t0, t0 + ccw(t0, t1), true);
            geos.push_back(std::move(arc));
        }
    }
    else if (kind == Design::Scribble::Ellipse && pts.size() == 97) {
        Base::Vector3d center;
        for (size_t i = 0; i + 1 < pts.size(); ++i) {
            center += pts[i] / double(pts.size() - 1);
        }
        Base::Vector3d major = pts[0] - center, minor = pts[24] - center;  // Halbachsen (Features.h, Kind::Ellipse)
        if (major.Length() < minor.Length()) {
            std::swap(major, minor);
        }
        if (minor.Length() > 1e-6) {
            Handle(Geom_Ellipse) e = new Geom_Ellipse(
                gp_Ax2(gp_Pnt(center.x, center.y, 0), gp_Dir(0, 0, 1), gp_Dir(major.x, major.y, 0)), major.Length(),
                minor.Length());
            geos.push_back(std::make_unique<Part::GeomEllipse>(e));
        }
    }
    else {
        // Freihand: vereinfacht und an Knicken geteilt. Gerade Stücke werden Linien, gebogene ein Spline durch ihre
        // wenigen Punkte; ein Spline über alle Punkte schösse mit seinen Polen weit über jede Ecke hinaus
        Base::BoundBox3d box;
        std::vector<ScribbleShapes::P> flat2d;
        for (const auto& p : pts) {
            box.Add(p);
            flat2d.push_back({p.x, p.y});
        }
        for (const auto& piece : ScribbleShapes::pieces(flat2d, std::max(1e-3, 0.01 * box.CalcDiagonalLength()))) {
            if (piece.size() == 2) {
                segment(Base::Vector3d(piece[0].x, piece[0].y, 0), Base::Vector3d(piece[1].x, piece[1].y, 0));
                continue;
            }
            std::vector<gp_Pnt> through;
            for (const auto& q : piece) {
                through.emplace_back(q.x, q.y, 0);
            }
            auto spline = std::make_unique<Part::GeomBSplineCurve>();
            try {
                spline->interpolate(through);
                geos.push_back(std::move(spline));
            }
            catch (const Standard_Failure&) {
            }
            catch (const Base::Exception&) {
            }
        }
    }
}

/// Bedingungen für Strich-Geometrie: achsparallele Linien waagerecht/senkrecht, aufeinanderliegende Enden koinzident
std::vector<std::unique_ptr<Sketcher::Constraint>> DesignGui::strokeConstraints(
    const std::vector<std::unique_ptr<Part::Geometry>>& geos)
{
    std::vector<std::unique_ptr<Sketcher::Constraint>> constraints;
    struct End
    {
        int geo;
        Sketcher::PointPos pos;
        Base::Vector3d p;
    };
    std::vector<End> ends;
    for (int i = 0; i < int(geos.size()); ++i) {
        if (auto curve = dynamic_cast<Part::GeomBoundedCurve*>(geos[i].get())) {
            ends.push_back({i, Sketcher::PointPos::start, curve->getStartPoint()});
            ends.push_back({i, Sketcher::PointPos::end, curve->getEndPoint()});
        }
        if (auto line = dynamic_cast<Part::GeomLineSegment*>(geos[i].get())) {
            const Base::Vector3d d = line->getEndPoint() - line->getStartPoint();
            if (std::abs(d.y) < 1e-7 || std::abs(d.x) < 1e-7) {
                auto c = std::make_unique<Sketcher::Constraint>();
                c->Type = std::abs(d.y) < 1e-7 ? Sketcher::Horizontal : Sketcher::Vertical;
                c->First = i;
                constraints.push_back(std::move(c));
            }
        }
    }
    std::vector<bool> joined(ends.size(), false);  // jeder Punkt nur an den ersten, der auf ihm liegt
    for (size_t a = 0; a < ends.size(); ++a) {
        for (size_t b = a + 1; b < ends.size(); ++b) {
            if (joined[b] || ends[a].geo == ends[b].geo || (ends[a].p - ends[b].p).Length() > 1e-4) {
                continue;
            }
            joined[b] = true;
            auto c = std::make_unique<Sketcher::Constraint>();
            c->Type = Sketcher::Coincident;
            c->First = ends[a].geo;
            c->FirstPos = ends[a].pos;
            c->Second = ends[b].geo;
            c->SecondPos = ends[b].pos;
            constraints.push_back(std::move(c));
        }
    }

    return constraints;
}

namespace
{

/// Striche auf dem aktuellen Blatt werden eine Skizze: Linien, Rechtecke und Vielecke zu Linien, Kreise zu Kreisen,
/// Ellipsen zu Ellipsen, Freihand zu B-Splines; Füllflächen bleiben im Scribble. Enden, die aufeinanderliegen (eingerastet), werden koinzident, achsparallele Linien waagerecht/senkrecht.
/// Danach ist das Scribble ausgeblendet und die Skizze offen, zum Bemaßen.
void scribbleToSketch(DesignGui::ViewProviderScribble* vp)
{
    auto scribble = static_cast<Design::Scribble*>(vp->getObject());
    App::Document* doc = scribble->getDocument();
    const Base::Placement sheet = scribble->Sheet.getValue();
    const Base::Placement toSheet = sheet.inverse();
    std::vector<std::unique_ptr<Part::Geometry>> geos;
    const auto strokes = scribble->strokes();

    // Maße aus der Handschrift: "Ø12" oder "R5" an einem Kreis, "40" an einer Linie werden Bemaßungen statt Geometrie
    struct Dimension
    {
        QChar kind;  ///< Ø, R oder 0 (nur eine Zahl)
        double value;
        Base::Vector3d center;
        double height;  ///< Schrifthöhe, so weit darf das Maß von seiner Geometrie weg sein (mal 4)
    };
    std::vector<Dimension> dimensions;
    std::set<size_t> written;  // Striche der Maße
    static const QRegularExpression number(QString::fromUtf8("^([ØR]?)\\s*(\\d+(?:[.,]\\d+)?)\\s*(?:mm)?$"));
    for (const ScribbleRead::Line& line : DesignGui::readScribble(scribble)) {
        const QRegularExpressionMatch m = number.match(line.text);
        if (!m.hasMatch()) {
            continue;
        }
        Base::BoundBox3d box;
        for (size_t i : line.strokes) {
            for (const auto& p : strokes[i].points) {
                box.Add(toSheet.toMatrix() * p);
            }
        }
        const QString kind = m.captured(1);
        dimensions.push_back({kind.isEmpty() ? QChar() : kind.front(), m.captured(2).replace(QLatin1Char(','), QLatin1Char('.')).toDouble(),
                              box.GetCenter(), box.LengthY()});
        written.insert(line.strokes.begin(), line.strokes.end());
    }

    for (size_t si = 0; si < strokes.size(); ++si) {
        const auto& s = strokes[si];
        if (s.kind == Design::Scribble::Fill || written.count(si)) {
            continue;
        }
        std::vector<Base::Vector3d> pts;
        bool flat = true;
        for (const auto& p : s.points) {
            Base::Vector3d q = toSheet.toMatrix() * p;
            flat = flat && std::abs(q.z) < 1e-3;
            q.z = 0;
            pts.push_back(q);
        }
        if (!flat || pts.size() < 2) {
            continue;  // liegt auf einem anderen Blatt (3D) oder ist nur ein Tupfer
        }
        DesignGui::strokeGeometry(s.kind, pts, geos);
    }
    if (geos.empty()) {
        toolHint(T("Convert to Sketch"),
                                 T("There are no strokes on this sheet. Only strokes on the current sheet become a "
                                   "sketch."));
        return;
    }

    std::vector<std::unique_ptr<Sketcher::Constraint>> constraints = DesignGui::strokeConstraints(geos);
    // jedes Maß an die nächste passende Geometrie, jede Geometrie höchstens ein Maß: Ø und R nur an Kreise, eine Zahl
    // allein an einen Kreis (Durchmesser) oder eine Linie (Länge). Text im Kreis zählt als am Kreis.
    std::set<int> dimensioned;
    for (const Dimension& dim : dimensions) {
        int best = -1;
        double bestDist = 4 * dim.height;
        for (int i = 0; i < int(geos.size()); ++i) {
            double dist = INFINITY;
            if (auto circle = dynamic_cast<Part::GeomCircle*>(geos[i].get())) {
                dist = std::max(0.0, (dim.center - circle->getCenter()).Length() - circle->getRadius());
            }
            else if (auto line = dynamic_cast<Part::GeomLineSegment*>(geos[i].get()); line && dim.kind.isNull()) {
                dist = dim.center.DistanceToLineSegment(line->getStartPoint(), line->getEndPoint()).Length();
            }
            if (dist < bestDist && !dimensioned.count(i) && dim.value > 0) {
                bestDist = dist;
                best = i;
            }
        }
        if (best < 0) {
            continue;
        }
        dimensioned.insert(best);
        const bool circle = dynamic_cast<Part::GeomCircle*>(geos[best].get());
        auto c = std::make_unique<Sketcher::Constraint>();
        c->Type = dim.kind == QLatin1Char('R') ? Sketcher::Radius : circle ? Sketcher::Diameter : Sketcher::Distance;
        c->First = best;
        c->setValue(dim.value);
        constraints.push_back(std::move(c));
    }
    doc->openTransaction("Convert to Sketch");
    Sketcher::SketchObject* sketch = newSketch(Design::componentOf(scribble));
    sketch->Placement.setValue(sheet);
    std::vector<Part::Geometry*> geoList;
    for (const auto& g : geos) {
        geoList.push_back(g.get());
    }
    sketch->addGeometry(geoList);  // kopiert
    std::vector<Sketcher::Constraint*> constraintList;
    for (const auto& c : constraints) {
        constraintList.push_back(c.get());
    }
    sketch->addConstraints(constraintList);  // kopiert
    scribble->Visibility.setValue(false);
    doc->recompute();
    doc->commitTransaction();

    Gui::Document* gdoc = Gui::Application::Instance->getDocument(doc);
    gdoc->resetEdit();
    const App::DocumentObjectT target(sketch);
    QTimer::singleShot(0, [target] {
        App::DocumentObject* obj = target.getObject();
        if (Gui::Document* g = obj ? Gui::Application::Instance->getDocument(obj->getDocument()) : nullptr) {
            g->setEdit(g->getViewProvider(obj));
        }
    });
}

void createSketchCommand(App::Document* doc)
{
    App::Part* root = activeContainer(doc);
    PlanePicker::stop();  // ein noch wartender Aufruf skizziert sonst ein zweites Mal
    // Bereits etwas Passendes ausgewählt? Dann sofort darauf skizzieren.
    auto selection = Gui::Selection().getSelectionEx();
    for (auto& sel : selection) {
        App::DocumentObject* obj = sel.getObject();
        const auto& subs = sel.getSubNames();
        if (isPlane(obj) && subs.empty()) {
            createSketch(obj, std::string());
            return;
        }
        if (obj && subs.size() == 1 && isPlanarFace(obj, subs.front())) {
            createSketch(obj, subs.front());
            return;
        }
    }
    PlanePicker::start(root);
}

void startEditing(App::DocumentObject* feature, bool createMode, Design::Body* target)
{
    Gui::Selection().clearSelection();
    Gui::Document* gdoc = Gui::Application::Instance->getDocument(feature->getDocument());
    auto vp = static_cast<DesignGui::ViewProviderFeature*>(gdoc->getViewProvider(feature));
    vp->createMode = createMode;
    vp->defaultTarget = target;
    gdoc->setEdit(vp);
}

/// Extrude, Revolve: Profile aus der Auswahl (Profilflächen oder ganze Skizze)
/// setup: zusätzliche Eingaben aus der Auswahl übernehmen (Sweep: Pfad); false = abbrechen
void startProfileFeature(App::Document* doc, const char* type, const char* name,
                         const std::function<bool(Design::Feature*)>& setup = {})
{
    Design::Profiles* profiles = nullptr;
    std::vector<std::string> faces;
    auto selection = Gui::Selection().getSelectionEx();
    for (auto& sel : selection) {
        App::DocumentObject* obj = sel.getObject();
        if (auto p = freecad_cast<Design::Profiles*>(obj)) {
            profiles = p;
            for (const auto& sub : sel.getSubNames()) {
                if (sub.rfind("Face", 0) == 0) {
                    faces.push_back(sub);
                }
            }
        }
        else if (obj && obj->isDerivedFrom<Sketcher::SketchObject>()
                 && std::ranges::none_of(sel.getSubNames(), [](const std::string& s) { return s.rfind("Edge", 0) == 0; })) {
            profiles = Design::Profiles::forSketch(obj);  // Skizze mit gewählten Kanten ist ein Pfad (Sweep)
        }
    }
    // Nichts gewählt: hat die zuletzt erstellte, sichtbare Skizze genau ein Profil, nimm es (wie Fusion). Nicht bei einer
    // anderen Auswahl und nicht, wenn die Skizze nach dem Extrude ausgeblendet ist: sonst extrudierte ein zweiter Klick
    // auf Extrude dasselbe Profil noch einmal
    if (!profiles && selection.empty()) {
        auto all = doc->getObjectsOfType(Design::Profiles::getClassTypeId());
        if (!all.empty()) {
            auto last = static_cast<Design::Profiles*>(all.back());
            if (last->Visibility.getValue() && last->Shape.getShape().countSubShapes(TopAbs_FACE) == 1) {
                profiles = last;
            }
        }
    }
    if (!profiles) {
        toolHint(T(name),
                                 T("Select one or more profiles (closed areas of a sketch) first."));
        return;
    }
    // Ganze Skizze bzw. das einzige Profil: die jetzigen Profile fest übernehmen (wie Fusion), sonst
    // würden später in dieselbe Skizze gezeichnete Formen von diesem Feature mit extrudiert
    if (faces.empty()) {
        const int count = profiles->Shape.getShape().countSubShapes(TopAbs_FACE);
        for (int i = 1; i <= count; ++i) {
            faces.push_back("Face" + std::to_string(i));
        }
    }

    doc->openTransaction(name);
    auto feature = static_cast<Design::Feature*>(doc->addObject(type, name));
    Design::componentOf(profiles->Sketch.getValue())->addObject(feature);
    Design::addToTimeline(feature);
    static_cast<App::PropertyLinkSub*>(feature->getPropertyByName("Profile"))->setValue(profiles, faces);
    if (setup && !setup(feature)) {
        doc->abortTransaction();
        return;
    }

    // Skizze auf einer Körperfläche: standardmäßig mit diesem Körper vereinen. Nicht, wenn er ausgeblendet ist: das
    // Ergebnis verschwände unsichtbar in ihm (Extrude "tat nichts"); wie beim Auto-Cut zählen ausgeblendete Körper nicht
    Design::Body* target = nullptr;
    if (auto sketch = freecad_cast<Part::Part2DObject*>(profiles->Sketch.getValue())) {
        const auto& support = sketch->AttachmentSupport.getValues();
        const auto& subs = sketch->AttachmentSupport.getSubValues();
        auto base = support.empty() ? nullptr : freecad_cast<Design::Feature*>(support.front());
        if (base && !subs.empty()) {
            const TopoDS_Shape face = base->Shape.getShape().getSubShape(subs.front().c_str(), true);
            for (auto obj : base->Bodies.getValues()) {
                if (obj->Visibility.getValue() && !elementName(base->shapeFor(obj).getShape(), face).empty()) {
                    target = freecad_cast<Design::Body*>(obj);
                }
            }
        }
    }
    startEditing(feature, true, target);
}

/// Sweep: Pfad aus gewählten Skizzen- oder Körperkanten
bool setSweepPath(Design::Feature* feature)
{
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        std::vector<std::string> edges;
        for (const auto& sub : sel.getSubNames()) {
            if (sub.rfind("Edge", 0) == 0) {
                edges.push_back(sub);
            }
        }
        App::DocumentObject* obj = sel.getObject();
        if (edges.empty() || obj->isDerivedFrom<Design::Profiles>()) {
            continue;
        }
        if (freecad_cast<Design::Body*>(obj)) {  // Körperkanten über den Timeline-Zustand (sonst Kreis)
            for (auto& edge : edges) {
                App::DocumentObject* ref = obj;
                stableRef(ref, edge);
                if (ref != obj && edge == edges.front()) {
                    obj = ref;
                }
            }
        }
        static_cast<Design::Sweep*>(feature)->Path.setValue(obj, edges);
        return true;
    }
    toolHint(T("Sweep"),
                             T("Select a profile and the path (sketch lines or body edges)."));
    return false;
}

/// Skizzen duplizieren: genaue Kopie (Geometrie, Maße, Anhängung) mit eigenem Profil-Begleiter, in Timeline und Ordner
/// wie eine neue Skizze, sichtbar und gewählt
void duplicateSketches(App::Document* doc)
{
    std::vector<App::DocumentObject*> sketches;
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        App::DocumentObject* obj = sel.getObject();
        if (auto profiles = freecad_cast<Design::Profiles*>(obj)) {
            obj = profiles->Sketch.getValue();
        }
        if (obj && obj->isDerivedFrom<Sketcher::SketchObject>() && std::ranges::find(sketches, obj) == sketches.end()) {
            sketches.push_back(obj);
        }
    }
    if (sketches.empty()) {
        toolHint(T("Duplicate"), T("Select one or more sketches first."));
        return;
    }
    doc->openTransaction("Duplicate");
    Gui::Selection().clearSelection();
    for (auto sketch : sketches) {
        const auto copies = doc->copyObject({sketch});  // Bezüge nach außen (Anhängung, Projektionen) bleiben
        if (copies.empty()) {
            continue;
        }
        App::DocumentObject* copy = copies.front();
        App::Part* component = Design::componentOf(sketch);
        Design::folder(component, "Sketches")->addObject(copy);
        Design::addToTimeline(copy);
        auto profiles = static_cast<Design::Profiles*>(doc->addObject("Design::Profiles", "Profiles"));
        component->addObject(profiles);
        profiles->Sketch.setValue(copy);
        copy->Label.setValue(T("%1 (copy)").arg(QString::fromUtf8(sketch->Label.getValue())).toStdString());
        copy->Visibility.setValue(true);
        Gui::Selection().addSelection(doc->getName(), copy->getNameInDocument());
    }
    doc->recompute();
    doc->commitTransaction();
}

/// Loft: zwei oder mehr Profile aus verschiedenen Skizzen, in Auswahlreihenfolge
void startLoft(App::Document* doc)
{
    std::vector<App::DocumentObject*> objs;
    std::vector<std::string> subs;
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        auto profiles = freecad_cast<Design::Profiles*>(sel.getObject());
        if (!profiles && sel.getObject()->isDerivedFrom<Sketcher::SketchObject>()) {
            profiles = Design::Profiles::forSketch(sel.getObject());
        }
        if (!profiles) {
            continue;
        }
        const auto& names = sel.getSubNames();
        if (names.empty()) {
            objs.push_back(profiles);
            subs.emplace_back("Face1");
        }
        for (const auto& name : names) {
            objs.push_back(profiles);
            subs.push_back(name);
        }
    }
    if (objs.size() < 2) {
        toolHint(T("Loft"),
                                 T("Select two or more profiles from different sketches, in order."));
        return;
    }
    doc->openTransaction("Loft");
    auto feature = static_cast<Design::Loft*>(doc->addObject("Design::Loft", "Loft"));
    Design::componentOf(objs.front())->addObject(feature);
    Design::addToTimeline(feature);
    feature->Sections.setValues(objs, subs);
    startEditing(feature, true, nullptr);
}

/// Grundkörper auf der gewählten Ebene oder Fläche (sonst XY); auf einer Körperfläche standardmäßig Join
/// 12.7: zum gewählten Schnapphaken (oder seinem Körper) das passende Fenster ins Gegenstück schneiden, das über der
/// Rastnase liegt. Maße und Lage hängen per Ausdruck am Haken: ändert er sich, zieht das Fenster nach.
void startSnapRecess(App::Document* doc)
{
    Design::Primitive* hook = nullptr;
    for (auto obj : Gui::Selection().getObjectsOfType(App::DocumentObject::getClassTypeId(), doc->getName())) {
        for (auto p : doc->getObjectsOfType(Design::Primitive::getClassTypeId())) {
            auto prim = static_cast<Design::Primitive*>(p);
            const auto& bodies = prim->Bodies.getValues();
            if (std::string(prim->Type.getValueAsString()) == "Snap Hook"
                && (prim == obj || std::ranges::find(bodies, obj) != bodies.end())) {
                hook = prim;
            }
        }
    }
    if (!hook) {
        toolHint(T("Snap Recess"), T("Select a snap hook first."));
        return;
    }
    doc->openTransaction("Snap Recess");
    auto f = static_cast<Design::Primitive*>(doc->addObject("Design::Primitive", "Primitive"));
    Design::componentOf(hook)->addObject(f);
    Design::addToTimeline(f);
    f->Type.setValue("Snap Hook Recess");
    f->Plane.setValue(hook->Plane.getValue(), hook->Plane.getSubValues());
    for (const char* name : {"Length", "Width", "Thickness", "Undercut", "PositionX", "PositionY", "Rotation"}) {
        App::Property* from = hook->getPropertyByName(name);
        App::Property* to = f->getPropertyByName(name);
        to->Paste(*from);  // gleich richtig liegen, der Ausdruck hält es dann so
        f->setExpression(App::ObjectIdentifier(*to), std::shared_ptr<App::Expression>(App::Expression::parse(
                                                         f, std::string(hook->getNameInDocument()) + "." + name).release()));
    }
    // Gegenstück: ein anderer sichtbarer Körper, in den das Fenster ragt
    Part::TopoShape window;
    std::string error;
    Design::Body* target = nullptr;
    const auto& own = hook->Bodies.getValues();
    if (f->makeTool(window, error)) {
        for (auto obj : doc->getObjectsOfType(Design::Body::getClassTypeId())) {
            auto body = static_cast<Design::Body*>(obj);
            if (body->Visibility.getValue() && std::ranges::find(own, obj) == own.end()
                && Design::componentOf(body) == Design::componentOf(hook) && !body->Shape.getShape().isNull()) {
                GProp_GProps props;
                BRepGProp::VolumeProperties(BRepAlgoAPI_Common(body->Shape.getShape().getShape(), window.getShape()).Shape(), props);
                if (props.Mass() > 1e-6) {
                    target = body;
                    break;
                }
            }
        }
    }
    if (target) {
        f->Operation.setValue(2L);  // Cut
        Design::attachToBodies(f, {target});
    }
    else {
        Design::newBody(f);  // kein Gegenstück an der Stelle: das Fenster als eigener Körper, Operation später wählbar
    }
    doc->recompute();
    doc->commitTransaction();
    if (!target) {
        toolHint(T("Snap Recess"), T("No part over the hook yet: the recess is its own body. Set it to Cut on the mating part."));
    }
}

/// setup (12.9, Grundkörper per Satz): Maße setzen, bevor das Panel aufgeht
void startPrimitive(App::Document* doc, long type, const std::function<void(Design::Primitive*)>& setup = {})
{
    App::DocumentObject* plane = nullptr;
    std::string element;
    Design::Body* target = nullptr;
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        App::DocumentObject* obj = sel.getObject();
        const auto& names = sel.getSubNames();
        if (isPlane(obj) && names.empty()) {
            plane = obj;
        }
        else if (names.size() == 1 && isPlanarFace(obj, names.front())) {
            target = freecad_cast<Design::Body*>(obj);
            plane = obj;
            element = names.front();
            stableRef(plane, element);
        }
    }
    doc->openTransaction("Primitive");
    auto feature = static_cast<Design::Primitive*>(doc->addObject("Design::Primitive", "Primitive"));
    App::Part* comp = plane ? Design::componentOf(plane) : activeContainer(doc);
    comp->addObject(feature);
    Design::addToTimeline(feature);
    feature->Type.setValue(type);
    if (type == 15) {
        feature->Height.setValue(6.0);  // Zahnrad: übliche Dicke statt der 20 mm des Quaders
        // gedruckte Zahnräder brauchen Spiel zwischen den Zähnen: das normale Spiel aus dem Druckerprofil
        feature->Backlash.setValue(App::GetApplication()
                                       .GetParameterGroupByPath("User parameter:BaseApp/Preferences/MyCAD")
                                       ->GetFloat("PrintFitNormal", 0.2));
    }
    else if (type == 16) {  // Scharnier: 40 mm lang, Blätter 15 breit, 6 dick
        feature->Length.setValue(40.0);
        feature->Width.setValue(15.0);
        feature->Radius.setValue(3.0);
    }
    else if (type == 17) {  // Schnapphaken: 12 mm Balken, 8 breit
        feature->Length.setValue(12.0);
        feature->Width.setValue(8.0);
    }
    else if (type == 27) {  // B9 Filmscharnier: Blätter 30 × 15 × 2, Film 0,5 dick und 3 lang, klappt um 180°
        feature->Length.setValue(30.0);
        feature->Width.setValue(15.0);
        feature->Height.setValue(2.0);
        feature->Thickness.setValue(0.5);
    }
    else if (type == 28) {  // B9 Festkörpergelenk: Blöcke 6 × 10 × 8, Blatt 0,8 dick (zwei Bahnen) und 10 lang, ±15°
        feature->Length.setValue(6.0);
        feature->Width.setValue(10.0);
        feature->Height.setValue(8.0);
        feature->Thickness.setValue(0.8);
        feature->BendLength.setValue(10.0);
        feature->BendAngle.setValue(15.0);
    }
    else if (type == 29) {  // B9 Biegeschnitte: 3 mm Platte, 60 breit, 90° um 10 mm innen, Reihen alle 2 mm; schneidet
        feature->Width.setValue(60.0);
        feature->Height.setValue(3.0);
        feature->Radius.setValue(10.0);
        feature->BendAngle.setValue(90.0);
        feature->Operation.setValue(2L);  // Cut
    }
    if (plane) {
        feature->Plane.setValue(plane, std::vector<std::string> {element});
    }
    if (setup) {
        setup(feature);
    }
    startEditing(feature, true, target);
}

/// 12.10 Code-Schritt: neuer Körper aus Python-Code, mit einem Beispiel zum Anpassen; läuft erst nach "Run" im Panel
void startCodeStep(App::Document* doc)
{
    doc->openTransaction("Code Step");
    auto feature = static_cast<Design::CodeStep*>(doc->addObject("Design::CodeStep", "Code"));
    activeContainer(doc)->addObject(feature);
    Design::addToTimeline(feature);
    try {
        Base::PyGILStateLocker lock;
        feature->Code.setValue(Base::Interpreter().runStringWithKey("import DesignCode\n_r = DesignCode.EXAMPLE", "_r"));
    }
    catch (const Base::Exception& e) {
        e.reportException();
    }
    startEditing(feature, true, nullptr);
}

/// Fillet, Chamfer: Kanten oder Flächen eines Bodies aus der Auswahl
/// size > 0: Radius bzw. Fasenabstand vorgeben (11.10, "Kanten 2 mm abrunden"); all: jede Kante des gewählten oder
/// einzigen sichtbaren Körpers statt der gewählten Kanten
void startDressUp(App::Document* doc, const char* type, const char* name, bool bodyAlone = false, double size = 0,
                  bool all = false)
{
    Design::Body* body = nullptr;
    std::vector<std::string> edges;
    auto selection = Gui::Selection().getSelectionEx();
    for (auto& sel : selection) {
        auto b = freecad_cast<Design::Body*>(sel.getObject());
        if (!b || (body && b != body)) {
            continue;
        }
        body = b;
        for (const auto& sub : sel.getSubNames()) {
            if (sub.rfind("Edge", 0) == 0 || sub.rfind("Face", 0) == 0) {
                edges.push_back(sub);
            }
        }
    }
    // mit Wert (Satz in Strg+K): ohne Auswahl der einzige sichtbare Körper; Rundung/Fase dann an allen Kanten, Wand
    // (bodyAlone) ohne offene Fläche, also hohl
    if (all || (size > 0 && edges.empty())) {
        if (!body) {  // nichts gewählt: der einzige sichtbare Körper
            std::vector<Design::Body*> shown;
            for (auto obj : doc->getObjectsOfType(Design::Body::getClassTypeId())) {
                if (obj->Visibility.getValue()) {
                    shown.push_back(static_cast<Design::Body*>(obj));
                }
            }
            body = shown.size() == 1 ? shown.front() : nullptr;
        }
        edges.clear();
        const int count = body && !bodyAlone ? body->Shape.getShape().countSubShapes(TopAbs_EDGE) : 0;
        for (int i = 1; i <= count; ++i) {
            edges.push_back("Edge" + std::to_string(i));
        }
    }
    if (!body || (edges.empty() && !bodyAlone) || !Design::stateAtMarker(body)) {
        toolHint(T(name),
                                 T("Select edges (or faces) of a body first."));
        return;
    }

    doc->openTransaction(name);
    auto feature = static_cast<Design::DressUp*>(doc->addObject(type, name));
    Design::componentOf(body)->addObject(feature);
    Design::addToTimeline(feature);
    feature->Edges.setValues(edges);
    if (size > 0) {
        feature->Size.setValue(size);
    }
    Design::attachToBodies(feature, {body});
    doc->recompute();
    startEditing(feature, false, nullptr);
}

/// Idee 4: Passung. Flächen aus einem oder zwei Bodies (Bohrung und Welle, oder ebene Flächen beim 3D-Druck)
void startFit(App::Document* doc)
{
    std::vector<Design::Body*> bodies;
    std::vector<std::string> faces;
    std::vector<long> owners;
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        auto b = freecad_cast<Design::Body*>(sel.getObject());
        if (!b || !Design::stateAtMarker(b)) {
            continue;
        }
        for (const auto& sub : sel.getSubNames()) {
            auto it = std::ranges::find(bodies, b);
            if (sub.rfind("Face", 0) != 0 || (it == bodies.end() && bodies.size() == 2)) {
                continue;
            }
            if (it == bodies.end()) {
                bodies.push_back(b);
                it = bodies.end() - 1;
            }
            faces.push_back(sub);
            owners.push_back(it - bodies.begin());
        }
    }
    if (faces.empty()) {
        toolHint(T("Fit"),
                                 T("Select the faces that fit together, e.g. a hole and its pin."));
        return;
    }
    doc->openTransaction("Fit");
    auto fit = static_cast<Design::Fitting*>(doc->addObject("Design::Fitting", "Fit"));
    Design::componentOf(bodies.front())->addObject(fit);
    Design::addToTimeline(fit);
    fit->Edges.setValues(faces);
    fit->ElementBodies.setValues(owners);
    Design::attachToBodies(fit, bodies);
    doc->recompute();
    startEditing(fit, false, nullptr);
}

/// Idee 4: Schraube hier. Ein Klick auf die Oberseite (oder die Kante einer runden Bohrung darin): von dort in das
/// Teil darunter. Rechnet in den Koordinaten der Komponente und gibt global weiter.
void startFastener(App::Document* doc)
{
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        auto b = freecad_cast<Design::Body*>(sel.getObject());
        if (!b || sel.getSubNames().empty() || !Design::stateAtMarker(b)) {
            continue;
        }
        const std::string sub = sel.getSubNames().front();
        const Part::TopoShape shape = b->Shape.getShape();
        const TopoDS_Shape element = shape.getSubShape(sub.c_str(), true);
        const Base::Placement toGlobal = Design::componentOf(b)->globalPlacement();
        // Fläche und Punkt darauf: geklickter Punkt, bei einer Kreiskante deren Mitte auf der ebenen Nachbarfläche
        TopoDS_Face face;
        gp_Pnt point;
        if (!element.IsNull() && element.ShapeType() == TopAbs_FACE && !sel.getPickedPoints().empty()) {
            face = TopoDS::Face(element);
            Base::Vector3d p = sel.getPickedPoints().front();
            toGlobal.inverse().multVec(p, p);
            point = gp_Pnt(p.x, p.y, p.z);
        }
        else if (!element.IsNull() && element.ShapeType() == TopAbs_EDGE) {
            BRepAdaptor_Curve curve(TopoDS::Edge(element));
            if (curve.GetType() == GeomAbs_Circle) {
                point = curve.Circle().Location();
                TopTools_IndexedDataMapOfShapeListOfShape owners;
                TopExp::MapShapesAndAncestors(shape.getShape(), TopAbs_EDGE, TopAbs_FACE, owners);
                const int i = owners.FindIndex(element);
                for (TopTools_ListOfShape::Iterator it(i ? owners(i) : TopTools_ListOfShape()); it.More(); it.Next()) {
                    if (BRepAdaptor_Surface(TopoDS::Face(it.Value())).GetType() == GeomAbs_Plane) {
                        face = TopoDS::Face(it.Value());
                    }
                }
            }
        }
        if (face.IsNull() || BRepAdaptor_Surface(face).GetType() != GeomAbs_Plane) {
            continue;
        }
        GeomAPI_ProjectPointOnSurf project(point, BRep_Tool::Surface(face));
        double u = 0, v = 0;
        project.LowerDistanceParameters(u, v);
        gp_Pnt onFace;
        gp_Vec normal;
        BRepGProp_Face(face).Normal(u, v, onFace, normal);  // zeigt aus dem Körper heraus
        Base::Vector3d p(point.X(), point.Y(), point.Z()), d(-normal.X(), -normal.Y(), -normal.Z());
        toGlobal.multVec(p, p);
        toGlobal.getRotation().multVec(d, d);
        doc->openTransaction("Screw Here");
        try {
            startEditing(Design::makeFastener(b, p, d), false, nullptr);
        }
        catch (const Base::ValueError& e) {
            doc->abortTransaction();
            toolHint(T("Screw Here"), T(e.what()));
        }
        return;
    }
    toolHint(T("Screw Here"),
                             T("Click the flat top face where the screw goes in, or the edge of a round hole in it."));
}

/// Extrude: Skizzenprofile, oder wie in Fusion eine ebene Körperfläche (zieht sie wie Press Pull heraus)
void startExtrude(App::Document* doc)
{
    bool profile = false, faceOfBody = false, otherPartOfBody = false;
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        App::DocumentObject* obj = sel.getObject();
        profile = profile || obj->isDerivedFrom<Design::Profiles>() || obj->isDerivedFrom<Sketcher::SketchObject>();
        if (obj->isDerivedFrom<Design::Body>()) {
            const auto& subs = sel.getSubNames();
            const bool flat = !subs.empty() && std::ranges::all_of(subs, [obj](const std::string& s) { return isPlanarFace(obj, s); });
            faceOfBody = faceOfBody || flat;
            otherPartOfBody = otherPartOfBody || !flat;
        }
    }
    if (!profile && faceOfBody && !otherPartOfBody) {
        startDressUp(doc, "Design::PressPull", "PressPull");
    }
    else if (!profile && otherPartOfBody) {
        toolHint(T("Extrude"), T("Click a flat face of the body to extrude it."));
    }
    else {
        startProfileFeature(doc, "Design::Extrude", "Extrude");
    }
}

/// Gewählte Bodies in Auswahlreihenfolge (ohne Doppelte)
std::vector<Design::Body*> selectedBodies()
{
    std::vector<Design::Body*> bodies;
    auto selection = Gui::Selection().getSelectionEx();
    for (auto& sel : selection) {
        auto b = freecad_cast<Design::Body*>(sel.getObject());
        if (b && Design::stateAtMarker(b) && std::ranges::find(bodies, b) == bodies.end()) {
            bodies.push_back(b);
        }
    }
    return bodies;
}

/// Neuer Schritt in der Komponente von near. Körper anderer Komponenten darf er trotzdem ändern (11.8): Feature::applyTool
/// bringt das Werkzeug in deren Koordinaten, die Verweise darauf sind global bzw. versteckt
Design::Feature* addFeature(App::Document* doc, const char* type, const char* name, App::DocumentObject* near)
{
    doc->openTransaction(name);
    auto feature = static_cast<Design::Feature*>(doc->addObject(type, name));
    Design::componentOf(near)->addObject(feature);  // in die Komponente der Eingaben
    Design::addToTimeline(feature);
    return feature;
}

/// Feature verändert die Bodies (Basis = Zustand am Rollback-Marker)
void modifyBodies(Design::Feature* feature, const std::vector<Design::Body*>& bodies)
{
    Design::attachToBodies(feature, bodies);
}

void startCombine(App::Document* doc)
{
    const auto bodies = selectedBodies();
    if (bodies.size() < 2) {
        toolHint(T("Combine"),
                                 T("Select the target body first, then one or more tool bodies."));
        return;
    }
    auto feature = static_cast<Design::Combine*>(addFeature(doc, "Design::Combine", "Combine", bodies.front()));
    std::vector<App::DocumentObject*> tools, states;
    for (size_t i = 1; i < bodies.size(); ++i) {
        tools.push_back(bodies[i]);
        states.push_back(Design::stateAtMarker(bodies[i]));
    }
    feature->ToolBodies.setValues(tools);
    feature->ToolFeatures.setValues(states);
    modifyBodies(feature, {bodies.front()});
    doc->recompute();
    startEditing(feature, false, nullptr);
}

/// Komponente verschieben/drehen: ändert direkt ihre Lage (wie das Verschieben von Komponenten in Fusion)
/// Komponente oder Skizze verschieben/drehen. Eine Skizze bewegt sich in ihrer Ebene (X/Y der Skizze, Z entlang der
/// Normalen, Drehung um die Normale); hängt sie an einer Fläche, ändert sich nur der Versatz dazu, sie bleibt daran.
/// Was auf der Skizze aufbaut, geht mit. Vorher tat "Verschieben" an einer Skizze nichts (nur ein Hinweis).
class TaskPlaceComponent: public Gui::TaskView::TaskDialog
{
public:
    explicit TaskPlaceComponent(App::GeoFeature* object)
        : object(object)
        , attach(object->getExtensionByType<Part::AttachExtension>(true))
        , local(freecad_cast<Part::Part2DObject*>(object) != nullptr)
    {
        attached = attach && !attach->AttachmentSupport.getValues().empty();
        start = attached ? attach->AttachmentOffset.getValue() : object->Placement.getValue();
        auto w = new QWidget;
        w->setWindowTitle(local ? T("Move Sketch") : T("Move Component"));
        auto form = new QFormLayout(w);
        auto box = [](const Base::Unit& unit) {
            auto b = new Gui::QuantitySpinBox;
            b->setUnit(unit);
            b->setRange(-1e7, 1e7);
            b->setValue(Base::Quantity(0, unit));
            return b;
        };
        x = box(Base::Unit::Length);
        y = box(Base::Unit::Length);
        z = box(Base::Unit::Length);
        angle = box(Base::Unit::Angle);
        form->addRow(T("X distance"), x);
        form->addRow(T("Y distance"), y);
        form->addRow(local ? T("Distance from plane") : T("Z distance"), z);
        form->addRow(local ? T("Rotate in plane") : T("Rotate around Z"), angle);
        addTaskBox(w, false);
        for (auto b : {x, y, z, angle}) {
            QObject::connect(b, qOverload<double>(&Gui::QuantitySpinBox::valueChanged), [this] { apply(); });
        }
    }
    QDialogButtonBox::StandardButtons getStandardButtons() const override
    {
        return QDialogButtonBox::Ok | QDialogButtonBox::Cancel;
    }
    bool accept() override
    {
        object->getDocument()->commitTransaction();
        return true;
    }
    bool reject() override
    {
        App::Document* doc = object->getDocument();
        doc->abortTransaction();
        doc->recompute();
        return true;
    }

private:
    void apply()
    {
        const Base::Placement move(
            Base::Vector3d(x->value().getValue(), y->value().getValue(), z->value().getValue()),
            Base::Rotation(Base::Vector3d(0, 0, 1), angle->value().getValue() * M_PI / 180.0)
        );
        // Skizze: in ihren eigenen Koordinaten (rechts multipliziert), Komponente: im Raum (links)
        const Base::Placement moved = local ? start * move : move * start;
        if (attached) {
            attach->AttachmentOffset.setValue(moved);
        }
        else {
            object->Placement.setValue(moved);
        }
        object->getDocument()->recompute();
    }
    App::GeoFeature* object;
    Part::AttachExtension* attach;
    bool local;
    bool attached = false;
    Base::Placement start;
    Gui::QuantitySpinBox *x, *y, *z, *angle;
};

void startNewComponent(App::Document* doc)
{
    // Die neue Komponente ist gleich aktiv (die nächste Skizze landet darin). Eine weitere neue kommt daneben statt
    // hinein; verschachtelt wird nur in eine per Doppelklick aktivierte Komponente.
    static std::string autoActive, autoParent;  // getFullName() der zuletzt selbst aktivierten und ihres Elternteils
    App::Part* parent = activeContainer(doc);
    if (parent->getFullName() == autoActive) {
        if (auto p = freecad_cast<App::Part*>(doc->getObject(autoParent.substr(autoParent.find('#') + 1).c_str()))) {
            parent = p;
        }
    }
    doc->openTransaction("New Component");
    App::Part* part = Design::newComponent(parent);
    doc->recompute();
    doc->commitTransaction();
    if (auto view = Gui::Application::Instance->getDocument(doc)->getActiveView()) {
        view->setActiveObject(part, PARTKEY);
        autoActive = part->getFullName();
        autoParent = parent->getFullName();
    }
}

/// Bezugspunkt und -richtung eines Elements: Ebene/ebene Fläche (Mitte + Normale), Zylinderfläche (Achse),
/// gerade Kante (Mitte + Richtung), Kreiskante (Mittelpunkt + Achse), Punkt

/// Align wie in Fusion: erst ein Element des zu bewegenden Bodies, dann das Ziel. Flächen liegen danach bündig
/// aufeinander, Kanten/Achsen fluchten, Punkte fallen zusammen. Feinjustieren im Move-Dialog.
/// Der Schritt merkt sich beide Bezüge und richtet bei jeder Neuberechnung neu aus (Aufräumliste B6).
void startAlign(App::Document* doc)
{
    std::vector<std::pair<App::DocumentObject*, std::string>> refs;
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        const auto& names = sel.getSubNames();
        if (names.empty()) {
            refs.emplace_back(sel.getObject(), std::string());
        }
        for (const auto& name : names) {
            refs.emplace_back(sel.getObject(), name);
        }
    }
    auto body = refs.size() == 2 ? freecad_cast<Design::Body*>(refs[0].first) : nullptr;
    Design::Frame from, to;
    if (!body || refs[1].first == body || !Design::frameOf(refs[0].first, refs[0].second, from)
        || !Design::frameOf(refs[1].first, refs[1].second, to)) {
        toolHint(T("Align"),
                                 T("Select a face, edge or point of the body to move, "
                                   "then the face, edge, point or plane to align it to."));
        return;
    }
    auto feature = static_cast<Design::Move*>(addFeature(doc, "Design::Move", "Align", body));
    feature->Label.setValue("Align");
    feature->Alignment.setValue(Design::alignment(from, to));
    // Bezüge merken: der Schritt rechnet die Ausrichtung bei jeder Neuberechnung aus ihnen (folgt Änderungen)
    feature->AlignFrom.setValue(refs[0].second);
    feature->AlignTo.setValue(refs[1].first, std::vector<std::string> {refs[1].second});
    modifyBodies(feature, {body});
    doc->recompute();
    startEditing(feature, false, nullptr);
}

/// Split Body: den Body und die Ebene oder Fläche, an der geteilt wird (beliebige Reihenfolge); jedes weitere Teil wird ein Body
bool finishSplit(App::Document* doc, Design::Split* feature, Design::Body* body);
void styleDatum(App::DocumentObject* datum);

void startSplit(App::Document* doc)
{
    Design::Body* body = nullptr;
    App::DocumentObject* tool = nullptr;
    std::string element;
    auto selection = Gui::Selection().getSelectionEx();
    for (auto& sel : selection) {
        App::DocumentObject* obj = sel.getObject();
        const auto& names = sel.getSubNames();
        // ein Klick auf den Body in der Ansicht wählt eine Fläche: als Erstes gewählt (Werkzeug danach) oder nach dem
        // Werkzeug zählt er als der Body
        const bool first = &sel == &selection.front() && selection.size() > 1;
        if (!body && freecad_cast<Design::Body*>(obj) && (names.empty() || first || tool)) {
            body = static_cast<Design::Body*>(obj);
        }
        else if (!tool && (isPlane(obj) || (names.size() == 1 && names.front().rfind("Face", 0) == 0))) {
            tool = obj;
            element = names.empty() ? std::string() : names.front();
            stableRef(tool, element);
        }
    }
    if (!body || !tool || tool == body) {
        toolHint(T("Split Body"),
                                 T("Select the body to split and a plane or face to split it with."));
        return;
    }
    auto feature = static_cast<Design::Split*>(addFeature(doc, "Design::Split", "Split", body));
    feature->Tool.setValue(tool, std::vector<std::string> {element});
    finishSplit(doc, feature, body);
}

/// 12.8: ein Teil, das nicht aufs Druckbett passt (gewählt oder das erste zu große), quer zu seiner am weitesten zu
/// großen Richtung in so viele gleich lange Stücke teilen, wie nötig sind, mit Stiften. Je Schnitt ein Schritt (Strg+Z
/// nimmt einen zurück); geschnitten wird, bis jedes Stück passt (höchstens 12 Schnitte)
void splitForPrinting(App::Document* doc)
{
    Design::Body* body = nullptr;
    for (auto obj : selectedBodies()) {
        body = obj;
        break;
    }
    if (!body) {
        body = Design::tooBigToPrint(doc);
    }
    if (!body) {
        toolHint(T("Split for Printing"), T("Every body fits the print bed."));
        return;
    }
    for (int cut = 0; body && cut < 12; ++cut) {
        auto feature = static_cast<Design::Split*>(addFeature(doc, "Design::Split", "Split", body));
        App::DocumentObject* plane = doc->addObject("PartDesign::Plane", "Plane");
        App::Part* component = Design::componentOf(body);
        Design::folder(component, "Construction")->addObject(plane);
        static_cast<App::PropertyPlacement*>(plane->getPropertyByName("Placement"))
            ->setValue(component->globalPlacement().inverse() * Design::printSplitPlane(body));
        styleDatum(plane);
        plane->Visibility.setValue(false);
        feature->Tool.setValue(plane);
        feature->Connector.setValue(1L);
        if (!finishSplit(doc, feature, body)) {
            return;
        }
        body = nullptr;  // ein Stück dieses Schnitts, das noch nicht passt, kommt als nächstes dran
        for (auto piece : feature->Bodies.getValues()) {
            if (!Design::fitsPrintBed(Design::printSize(static_cast<Design::Body*>(piece)))) {
                body = static_cast<Design::Body*>(piece);
                break;
            }
        }
    }
}

/// Aussehen vom Nutzer gewählt: ein anderes Körper-Material in den Einstellungen färbt nur Körper im Standard-Look um,
/// auch wenn diese Wahl zufällig genauso aussieht (Shell::setBodyMaterial)
void markAppearanceChosen(App::DocumentObject* obj)
{
    auto flag = freecad_cast<App::PropertyBool*>(obj->getPropertyByName("AppearanceChosen"));
    if (!flag) {
        flag = static_cast<App::PropertyBool*>(obj->addDynamicProperty(
            "App::PropertyBool", "AppearanceChosen", "Design", "Appearance picked by the user", App::Prop_Hidden));
    }
    flag->setValue(true);
}

/// Ein Stück eines geteilten Körpers sieht aus wie der Körper und ist aus demselben Werkstoff, wie in Fusion. Vorher bekam
/// es das Standard-Material (Nussbaum geteilt: ein Stück Nussbaum, eins Stahl; Christopher 27.11.). Einzeln gefärbte
/// Flächen gehen nicht mit: die Flächen des Stücks sind andere, es bekommt das Material des Körpers
void copyLook(const Design::Body* from, Design::Body* to)
{
    auto src = freecad_cast<Gui::ViewProviderGeometryObject*>(Gui::Application::Instance->getViewProvider(from));
    auto dst = freecad_cast<Gui::ViewProviderGeometryObject*>(Gui::Application::Instance->getViewProvider(to));
    if (src && dst && src->ShapeAppearance.getSize() > 0) {
        auto srcBody = dynamic_cast<DesignGui::ViewProviderBody*>(src);
        auto dstBody = dynamic_cast<DesignGui::ViewProviderBody*>(dst);
        if (srcBody && dstBody && src->ShapeAppearance.getSize() > 1) {
            dstBody->takeFaceMaterials(*srcBody);  // Material je Fläche: die Stücke bekommen es auf ihren Teil der Flächen
        }
        else {
            dst->ShapeAppearance.setValue(src->ShapeAppearance[0]);
        }
        dst->Transparency.setValue(src->Transparency.getValue());
    }
    if (auto chosen = freecad_cast<App::PropertyBool*>(from->getPropertyByName("AppearanceChosen")); chosen && chosen->getValue()) {
        markAppearanceChosen(to);
    }
    const QString uuid = from->ShapeMaterial.getValue().getUUID();
    if (!uuid.isEmpty()) {
        Design::setPhysicalMaterial(to, uuid.toStdString(), Design::physicalMaterialChosen(from));
    }
}

bool finishSplit(App::Document* doc, Design::Split* feature, Design::Body* body)
{
    modifyBodies(feature, {body});
    doc->recompute();
    // je weiteres Teil ein neuer Body
    auto bodies = feature->Bodies.getValues();
    for (long i = 1; i < feature->Pieces.getValue(); ++i) {
        auto piece = static_cast<Design::Body*>(doc->addObject("Design::Body", "Body"));
        piece->Label.setValue(std::string(body->Label.getValue()) + " (" + std::to_string(i + 1) + ")");
        Design::folder(Design::componentOf(body), "Bodies")->addObject(piece);
        piece->Tip.setValue(feature);
        copyLook(body, piece);
        bodies.push_back(piece);
    }
    feature->Bodies.setValues(bodies);
    doc->recompute();
    if (feature->isError()) {
        QMessageBox::warning(Gui::getMainWindow(), T("Split Body"),
                             T(feature->getStatusString()));
        doc->abortTransaction();
        doc->recompute();
        return false;
    }
    doc->commitTransaction();
    Gui::Selection().clearSelection();
    return true;
}

/// Rib: einen Body und Skizzenlinien wählen
void startRib(App::Document* doc, long mode = 0)
{
    Design::Body* body = nullptr;
    App::DocumentObject* sketch = nullptr;
    std::vector<std::string> lines;
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        App::DocumentObject* obj = sel.getObject();
        if (auto b = freecad_cast<Design::Body*>(obj)) {
            body = b;
        }
        else if (obj->isDerivedFrom<Sketcher::SketchObject>()) {
            sketch = obj;
            for (const auto& sub : sel.getSubNames()) {
                if (sub.rfind("Edge", 0) == 0) {
                    lines.push_back(sub);
                }
            }
        }
    }
    if (!body || !sketch || !Design::stateAtMarker(body)) {
        toolHint(T(mode ? "Web" : "Rib"),
                                 mode ? T("Select the body and the sketch lines of the web (or the whole sketch).")
                                      : T("Select the body and the sketch lines of the rib (or the whole sketch)."));
        return;
    }
    auto feature = static_cast<Design::Rib*>(addFeature(doc, "Design::Rib", mode ? "Web" : "Rib", body));
    feature->Mode.setValue(mode);
    feature->Curves.setValue(sketch, lines);
    modifyBodies(feature, {body});
    doc->recompute();
    startEditing(feature, false, nullptr);
}

/// Flächen eines Bodies + Bezug (zuletzt gewählt): Replace Face (Ziel), Split Face (Werkzeug).
/// Ohne Einstellungen: wird sofort berechnet, Fehler zeigt eine Meldung.
void startFaceTool(App::Document* doc, const char* type, const char* name, const char* refProperty, const char* hint)
{
    std::vector<std::pair<App::DocumentObject*, std::string>> refs;
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        const auto& names = sel.getSubNames();
        if (names.empty()) {
            refs.emplace_back(sel.getObject(), std::string());
        }
        for (const auto& n : names) {
            refs.emplace_back(sel.getObject(), n);
        }
    }
    auto body = refs.size() >= 2 ? freecad_cast<Design::Body*>(refs.front().first) : nullptr;
    std::vector<std::string> faces;
    for (size_t i = 0; body && i + 1 < refs.size(); ++i) {
        if (refs[i].first == body && refs[i].second.rfind("Face", 0) == 0) {
            faces.push_back(refs[i].second);
        }
    }
    if (!body || faces.empty() || !Design::stateAtMarker(body)) {
        toolHint(T(name), T(hint));
        return;
    }
    App::DocumentObject* ref = refs.back().first;
    std::string refSub = refs.back().second;
    stableRef(ref, refSub);
    doc->openTransaction(name);
    auto feature = static_cast<Design::DressUp*>(doc->addObject(type, name));
    Design::componentOf(body)->addObject(feature);
    Design::addToTimeline(feature);
    feature->Edges.setValues(faces);
    static_cast<App::PropertyLinkSub*>(feature->getPropertyByName(refProperty))
        ->setValue(ref, refSub.empty() ? std::vector<std::string>() : std::vector<std::string> {refSub});
    Design::attachToBodies(feature, {body});
    doc->recompute();
    if (feature->isError()) {
        QMessageBox::warning(Gui::getMainWindow(), T(name), T(feature->getStatusString()));
        doc->abortTransaction();
        doc->recompute();
        return;
    }
    doc->commitTransaction();
    Gui::Selection().clearSelection();
}

/// Emboss: Profile (Skizzenflächen oder Text) und die Fläche des Bodies, auf die geprägt wird
void startEmboss(App::Document* doc)
{
    Design::Profiles* profiles = nullptr;
    std::vector<std::string> areas;
    Design::Body* body = nullptr;
    std::vector<std::string> faces;
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        App::DocumentObject* obj = sel.getObject();
        if (auto p = freecad_cast<Design::Profiles*>(obj)) {
            profiles = p;
            for (const auto& n : sel.getSubNames()) {
                areas.push_back(n);
            }
        }
        else if (obj->isDerivedFrom<Sketcher::SketchObject>()) {
            profiles = Design::Profiles::forSketch(obj);
        }
        else if (auto b = freecad_cast<Design::Body*>(obj)) {
            body = b;
            for (const auto& n : sel.getSubNames()) {
                if (n.rfind("Face", 0) == 0) {
                    faces.push_back(n);
                }
            }
        }
    }
    if (!profiles || !body || faces.empty() || !Design::stateAtMarker(body)) {
        toolHint(T("Emboss"),
                                 T("Select the profiles or text of a sketch and the face to emboss on."));
        return;
    }
    doc->openTransaction("Emboss");
    auto feature = static_cast<Design::Emboss*>(doc->addObject("Design::Emboss", "Emboss"));
    Design::componentOf(body)->addObject(feature);
    Design::addToTimeline(feature);
    feature->Profile.setValue(profiles, areas);
    feature->Edges.setValues(faces);
    Design::attachToBodies(feature, {body});
    doc->recompute();
    startEditing(feature, false, nullptr);
}

/// Joint wie in Fusion: zuerst ein Element der Komponente, die sich bewegen soll (Fläche, Kante, Bohrung, Punkt),
/// dann die Gegenstelle an einer anderen Komponente oder in der Wurzel
void startJoint(App::Document* doc)
{
    std::vector<std::pair<App::DocumentObject*, std::string>> refs;
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        const auto& names = sel.getSubNames();
        if (names.empty()) {
            refs.emplace_back(sel.getObject(), std::string());
        }
        for (const auto& n : names) {
            refs.emplace_back(sel.getObject(), n);
        }
    }
    App::Part* root = Design::root(doc, true);
    App::Part* moving = refs.size() == 2 ? Design::componentOf(refs[0].first) : nullptr;
    QString problem;
    if (!moving) {
        problem = T("Select a face, edge, hole or point on the component to move, then the place to join it to.");
    }
    else if (moving == root) {
        problem = T("The first selection must belong to a component (the design itself stays in place).");
    }
    else if (Design::componentOf(refs[1].first) == moving) {
        problem = T("The second selection must be on another component.");
    }
    if (!problem.isEmpty()) {
        toolHint(T("Joint"), problem);
        return;
    }
    // Bezug auf den Körper im Zustand von jetzt (wie Skizzen): sonst verschob eine spätere Bohrung in der Fläche deren
    // Mitte und damit die Komponente, und die Bohrung wanderte mit (Schraube durch Deckel und Gehäuse, 13.3)
    for (auto& [obj, element] : refs) {
        Design::stableRef(obj, element);
    }
    doc->openTransaction("Joint");
    auto joint = static_cast<Design::Joint*>(doc->addObject("Design::Joint", "Joint"));
    Design::folder(root, "Joints")->addObject(joint);
    joint->Moving.setValue(moving);
    auto sub = [](const std::string& s) { return s.empty() ? std::vector<std::string>() : std::vector<std::string> {s}; };
    joint->Origin1.setValue(refs[0].first, sub(refs[0].second));
    joint->Origin2.setValue(refs[1].first, sub(refs[1].second));
    doc->recompute();
    // die Lage folgt dem ersten Joint der Komponente; ein zweiter schließt eine Kette (der Solver rechnet sie zusammen)
    if (!moving->getExpression(App::ObjectIdentifier(moving->Placement)).expression) {
        moving->setExpression(App::ObjectIdentifier(moving->Placement),
                              std::shared_ptr<App::Expression>(
                                  App::Expression::parse(moving, std::string(joint->getNameInDocument()) + ".Result").release()));
    }
    doc->recompute();
    Gui::Selection().clearSelection();
    Gui::Document* gdoc = Gui::Application::Instance->getDocument(doc);
    auto vp = static_cast<DesignGui::ViewProviderJoint*>(gdoc->getViewProvider(joint));
    vp->createMode = true;
    gdoc->setEdit(vp);
}

/// Scale: gewählte Bodies
void startScale(App::Document* doc)
{
    const auto bodies = selectedBodies();
    if (bodies.empty()) {
        toolHint(T("Scale"),
                                 T("Select one or more bodies first."));
        return;
    }
    auto feature = addFeature(doc, "Design::Scale", "Scale", bodies.front());
    modifyBodies(feature, bodies);
    doc->recompute();
    startEditing(feature, false, nullptr);
}

void startMove(App::Document* doc)
{
    // Komponente gewählt: ganze Komponente verschieben (Teile nebeneinander anordnen)
    for (auto obj : Gui::Selection().getObjectsOfType(App::Part::getClassTypeId())) {
        if (Design::isComponent(obj) && obj != Design::root(doc, false)) {
            Gui::Selection().clearSelection();
            doc->openTransaction("Move Component");
            Gui::Control().showDialog(new TaskPlaceComponent(static_cast<App::Part*>(obj)));
            return;
        }
    }
    const auto bodies = selectedBodies();
    if (bodies.empty()) {
        // Skizze gewählt (Browser, Timeline): in ihrer Ebene verschieben
        for (auto obj : Gui::Selection().getObjectsOfType(Sketcher::SketchObject::getClassTypeId())) {
            Gui::Selection().clearSelection();
            doc->openTransaction("Move Sketch");
            Gui::Control().showDialog(new TaskPlaceComponent(static_cast<App::GeoFeature*>(obj)));
            return;
        }
        toolHint(T("Move"),
                                 T("Select one or more bodies, a sketch or a component first."));
        return;
    }
    auto feature = addFeature(doc, "Design::Move", "Move", bodies.front());
    modifyBodies(feature, bodies);
    doc->recompute();
    startEditing(feature, false, nullptr);
}

void startMirror(App::Document* doc)
{
    const auto bodies = selectedBodies();
    if (bodies.empty()) {
        toolHint(T("Mirror"),
                                 T("Select one or more bodies first."));
        return;
    }
    auto feature = static_cast<Design::Mirror*>(addFeature(doc, "Design::Mirror", "Mirror", bodies.front()));
    std::vector<App::DocumentObject*> sources, states, created;
    for (auto b : bodies) {
        sources.push_back(b);
        states.push_back(Design::stateAtMarker(b));
        auto copy = static_cast<Design::Body*>(doc->addObject("Design::Body", "Body"));
        copy->Label.setValue(std::string(b->Label.getValue()) + " Mirror");
        copyLook(b, copy);  // die Kopie sieht aus wie das Original (war Standardgrau)
        Design::folder(Design::componentOf(b), "Bodies")->addObject(copy);
        copy->Tip.setValue(feature);
        created.push_back(copy);
    }
    feature->SourceBodies.setValues(sources);
    feature->SourceFeatures.setValues(states);
    feature->Bodies.setValues(created);
    doc->recompute();
    startEditing(feature, false, nullptr);
}

/// Strg+C / Strg+X / Strg+V an Körpern wie in Fusion (Christopher 27.11.): kopiert bzw. ausgeschnitten werden die
/// gewählten Körper, eingefügt ihre Form als feste Körper (je Körper ein Schritt "Eingefügt", Aussehen und Werkstoff wie
/// das Original), danach gleich Verschieben, eine Kopie läge sonst genau auf dem Original. FreeCADs Kopieren fragte nach
/// Abhängigkeiten, kopierte Skizzen, Schritte und Körper, an denen der Körper hing, und ließ die Kopie aus der Zeitleiste;
/// Ausschneiden tat nichts. Ohne gewählte Körper das gewohnte Kopieren. Gemerkt wird alles beim Kopieren: nach dem
/// Ausschneiden gibt es den Körper nicht mehr.
struct CopiedBody
{
    Part::TopoShape shape;
    std::string label;
    std::vector<App::Material> look;
    long transparency = 0;
    bool lookChosen = false;
    std::string material;  ///< Werkstoff (UUID)
    bool materialChosen = false;
};
std::vector<CopiedBody> copiedBodies;
bool copiedByCut = false;

bool copyBodies()
{
    copiedBodies.clear();
    for (auto b : selectedBodies()) {
        CopiedBody c {b->Shape.getShape(), b->Label.getValue()};
        if (auto vp = freecad_cast<Gui::ViewProviderGeometryObject*>(Gui::Application::Instance->getViewProvider(b))) {
            c.look = vp->ShapeAppearance.getValues();
            c.transparency = vp->Transparency.getValue();
        }
        auto chosen = freecad_cast<App::PropertyBool*>(b->getPropertyByName("AppearanceChosen"));
        c.lookChosen = chosen && chosen->getValue();
        c.material = b->ShapeMaterial.getValue().getUUID().toStdString();
        c.materialChosen = Design::physicalMaterialChosen(b);
        copiedBodies.push_back(std::move(c));
    }
    copiedByCut = false;
    return !copiedBodies.empty();
}

void copyCommand(App::Document*)
{
    if (!copyBodies()) {
        Gui::Application::Instance->commandManager().runCommandByName("Std_Copy");
    }
}

void deleteSelected(App::Document* doc);

void cutCommand(App::Document* doc)
{
    if (!copyBodies()) {
        Gui::Application::Instance->commandManager().runCommandByName("Std_Cut");
        return;
    }
    copiedByCut = true;
    deleteSelected(doc);  // wie Entf: hängt etwas daran, sagt die Rückfrage was
}

void pasteBodies(App::Document* doc)
{
    if (copiedBodies.empty()) {
        Gui::Application::Instance->commandManager().runCommandByName("Std_Paste");
        return;
    }
    App::Part* comp = activeContainer(doc);
    doc->openTransaction("Paste");
    std::vector<std::pair<Design::Body*, const CopiedBody*>> pasted;
    for (const auto& c : copiedBodies) {
        // eigene Kopie der Form: teilten sich Original und Kopie die Flächen, hielte MyCAD Flächen der Kopie für die des
        // Originals (Skizze auf einer Fläche, Ziel eines Extrudes)
        const Part::TopoShape shape(BRepBuilderAPI_Copy(c.shape.getShape()).Shape());
        const auto pieces = Design::Import::pieces(shape);
        if (pieces.empty()) {
            continue;
        }
        const QString label = QString::fromUtf8(c.label.c_str());
        auto feature = static_cast<Design::Import*>(doc->addObject("Design::Import", "Import"));
        feature->Label.setValue(T("Pasted %1").arg(label).toStdString());
        feature->Imported.setValue(shape);
        comp->addObject(feature);
        Design::addToTimeline(feature);
        std::vector<App::DocumentObject*> bodies;
        for (size_t i = 0; i < pieces.size(); ++i) {
            auto body = static_cast<Design::Body*>(doc->addObject("Design::Body", "Body"));
            const QString name = copiedByCut ? label : T("%1 Copy").arg(label);  // ausgeschnitten: derselbe Körper
            body->Label.setValue((i == 0 ? name : name + QStringLiteral(" %1").arg(i + 1)).toStdString());
            Design::folder(comp, "Bodies")->addObject(body);
            body->Tip.setValue(feature);
            bodies.push_back(body);
            pasted.emplace_back(body, &c);
        }
        feature->Bodies.setValues(bodies);
    }
    doc->recompute();
    for (const auto& [body, c] : pasted) {  // Aussehen erst jetzt: Material je Fläche braucht die Flächen
        auto vp = freecad_cast<Gui::ViewProviderGeometryObject*>(Gui::Application::Instance->getViewProvider(body));
        if (vp && !c->look.empty()) {
            const bool perFace = c->look.size() > 1 && c->look.size() == body->Shape.getShape().countSubShapes(TopAbs_FACE);
            perFace ? vp->ShapeAppearance.setValues(c->look) : vp->ShapeAppearance.setValue(c->look.front());
            vp->Transparency.setValue(c->transparency);
        }
        if (c->lookChosen) {
            markAppearanceChosen(body);
        }
        if (!c->material.empty()) {
            Design::setPhysicalMaterial(body, c->material, c->materialChosen);
        }
    }
    doc->commitTransaction();
    copiedByCut = false;  // ein zweites Einfügen ist eine Kopie
    Gui::Selection().clearSelection();
    for (const auto& [body, c] : pasted) {
        Gui::Selection().addSelection(doc->getName(), body->getNameInDocument());
    }
    if (!pasted.empty()) {
        startMove(doc);
    }
}

/// Features und Skizzen aus der Timeline löschen (Kette wird neu verbunden), Bodies samt ihrer Schritte, alles andere
/// wie gewohnt
void deleteSelected(App::Document* doc)
{
    std::vector<App::DocumentObjectT> items;
    for (auto obj : Gui::Selection().getObjectsOfType(App::DocumentObject::getClassTypeId())) {
        if (obj->isDerivedFrom<Design::Feature>() || obj->isDerivedFrom<Sketcher::SketchObject>()
            || obj->isDerivedFrom<Design::Body>()) {
            items.emplace_back(obj);
        }
    }
    if (items.empty()) {
        Gui::Application::Instance->commandManager().runCommandByName("Std_Delete");
        return;
    }
    // Phase 11.2: hängt außer dem Gewählten etwas daran, vorher sagen was, wie SolidWorks (Rückgängig ginge, aber
    // man soll es nicht erst hinterher merken). Ohne Folgen wird still gelöscht wie bisher.
    Design::DeletionImpact impact;
    std::vector<App::DocumentObject*> chosen;
    for (const auto& item : items) {
        if (auto obj = item.getObject()) {
            chosen.push_back(obj);
        }
    }
    for (auto obj : chosen) {
        const auto one = Design::deletionImpact(obj);
        for (auto [from, to] : {std::pair {&one.bodies, &impact.bodies}, std::pair {&one.sketches, &impact.sketches},
                                std::pair {&one.broken, &impact.broken}}) {
            for (auto o : *from) {
                if (std::ranges::find(chosen, o) == chosen.end() && std::ranges::find(*to, o) == to->end()) {
                    to->push_back(o);
                }
            }
        }
    }
    if (!impact.empty()) {
        const auto names = [](const std::vector<App::DocumentObject*>& list) {
            QStringList out;
            for (auto o : list) {
                out << QString::fromUtf8(o->Label.getValue());
            }
            return out.join(QStringLiteral(", "));
        };
        QStringList lines;
        if (!impact.bodies.empty()) {
            lines << T("Goes along: %1").arg(names(impact.bodies));
        }
        if (!impact.sketches.empty()) {
            lines << T("Loses the face it lies on and stays where it is: %1").arg(names(impact.sketches));
        }
        if (!impact.broken.empty()) {
            lines << T("Loses its input and shows an error: %1").arg(names(impact.broken));
        }
        QMessageBox box(Gui::getMainWindow());
        box.setObjectName(QStringLiteral("DeleteImpact"));
        box.setWindowTitle(T("Delete %1?").arg(names(chosen)));
        box.setText(lines.join(QLatin1Char('\n')));
        QPushButton* remove = box.addButton(T("Delete"), QMessageBox::DestructiveRole);
        box.setDefaultButton(box.addButton(QMessageBox::Cancel));
        box.exec();
        if (box.clickedButton() != remove) {
            return;
        }
    }
    Gui::Selection().clearSelection();
    doc->openTransaction("Delete");
    for (const auto& item : items) {
        if (auto obj = item.getObject()) {
            Design::removeFromTimeline(obj);
        }
    }
    doc->recompute();
    doc->commitTransaction();
}

/// SVG-Pfade beim Rendern mitschneiden: Qt kennt alle SVG-Formen, Transformationen und Bögen
class PathRecorder: public QPaintEngine
{
public:
    PathRecorder()
        : QPaintEngine(QPaintEngine::AllFeatures)
    {}
    bool begin(QPaintDevice*) override
    {
        return true;
    }
    bool end() override
    {
        return true;
    }
    void updateState(const QPaintEngineState& state) override
    {
        if (state.state() & QPaintEngine::DirtyTransform) {
            transform = state.transform();
        }
    }
    void drawPath(const QPainterPath& path) override
    {
        paths.push_back(transform.map(path));
    }
    void drawPolygon(const QPointF* points, int count, PolygonDrawMode mode) override
    {
        QPainterPath path;
        path.addPolygon(QPolygonF(QList<QPointF>(points, points + count)));
        if (mode != PolylineMode) {
            path.closeSubpath();
        }
        drawPath(path);
    }
    void drawLines(const QLineF* lines, int count) override
    {
        for (int i = 0; i < count; ++i) {
            QPainterPath path(lines[i].p1());
            path.lineTo(lines[i].p2());
            drawPath(path);
        }
    }
    void drawPixmap(const QRectF&, const QPixmap&, const QRectF&) override
    {}
    Type type() const override
    {
        return User;
    }

    QTransform transform;
    std::vector<QPainterPath> paths;
};

class PathDevice: public QPaintDevice
{
public:
    explicit PathDevice(QSize size)
        : size(size)
    {}
    QPaintEngine* paintEngine() const override
    {
        return &engine;
    }
    mutable PathRecorder engine;

protected:
    int metric(PaintDeviceMetric metric) const override
    {
        switch (metric) {
            case PdmWidth:
                return size.width();
            case PdmHeight:
                return size.height();
            case PdmDpiX:
            case PdmDpiY:
            case PdmPhysicalDpiX:
            case PdmPhysicalDpiY:
                return 96;
            case PdmDepth:
                return 32;
            case PdmDevicePixelRatio:
                return 1;
            case PdmDevicePixelRatioScaled:
                return int(devicePixelRatioFScale());
            default:
                return 0;
        }
    }

private:
    QSize size;
};

using Geometries = std::vector<std::unique_ptr<Part::Geometry>>;

Geometries svgGeometry(const QString& file, std::string& error)
{
    QSvgRenderer renderer(file);
    if (!renderer.isValid()) {
        error = "This is not a valid SVG file.";
        return {};
    }
    PathDevice device(renderer.defaultSize());
    QPainter painter(&device);
    renderer.render(&painter);
    painter.end();

    // Qt rechnet absolute Einheiten (mm, in, pt) mit 90 dpi in Pixel um; Pixel ohne Einheit sind CSS-Pixel (96 dpi)
    double scale = 25.4 / 96;
    QFile in(file);
    if (in.open(QIODevice::ReadOnly)) {
        QXmlStreamReader xml(&in);
        while (xml.readNextStartElement()) {
            static const QRegularExpression absolute(QStringLiteral("\\d\\s*(mm|cm|in|pt|pc)\\s*$"));
            if (absolute.matchView(xml.attributes().value(QStringLiteral("width"))).hasMatch()) {
                scale = 25.4 / 90;
            }
            break;  // nur das <svg>-Element
        }
    }
    auto point = [scale](const QPointF& p) {
        return Base::Vector3d(p.x() * scale, -p.y() * scale, 0);  // SVG zeigt mit y nach unten
    };

    Geometries result;
    for (const QPainterPath& path : device.engine.paths) {
        Base::Vector3d current;
        for (int i = 0; i < path.elementCount(); ++i) {
            const QPainterPath::Element e = path.elementAt(i);
            const Base::Vector3d p = point(e);
            if (e.isMoveTo()) {
                current = p;
            }
            else if (e.isLineTo()) {
                if (Base::DistanceP2(current, p) > 1e-12) {
                    auto line = std::make_unique<Part::GeomLineSegment>();
                    line->setPoints(current, p);
                    result.push_back(std::move(line));
                }
                current = p;
            }
            else if (e.isCurveTo() && i + 2 < path.elementCount()) {
                TColgp_Array1OfPnt poles(1, 4);
                const Base::Vector3d c2 = point(path.elementAt(i + 1)), end = point(path.elementAt(i + 2));
                int k = 1;
                for (const auto& v : {current, p, c2, end}) {
                    poles.SetValue(k++, gp_Pnt(v.x, v.y, v.z));
                }
                Handle(Geom_BezierCurve) bezier = new Geom_BezierCurve(poles);
                result.push_back(std::make_unique<Part::GeomBSplineCurve>(GeomConvert::CurveToBSplineCurve(bezier)));
                current = end;
                i += 2;
            }
        }
    }
    if (result.empty()) {
        error = "The SVG file contains no paths.";
    }
    return result;
}

/// Skizzentaugliche Geometrie einer Kante (Linie, Kreis, Bogen, Ellipse, B-Spline; alles andere als B-Spline)
std::unique_ptr<Part::Geometry> sketchGeometry(const TopoDS_Edge& edge)
{
    auto geo = Part::Geometry::fromShape(edge, true);
    static const Base::Type supported[] = {Part::GeomLineSegment::getClassTypeId(), Part::GeomCircle::getClassTypeId(),
                                           Part::GeomArcOfCircle::getClassTypeId(), Part::GeomEllipse::getClassTypeId(),
                                           Part::GeomArcOfEllipse::getClassTypeId(),
                                           Part::GeomBSplineCurve::getClassTypeId()};
    if (geo && std::ranges::find(supported, geo->getTypeId()) != std::end(supported)) {
        return geo;
    }
    double first {}, last {};
    Handle(Geom_Curve) curve = BRep_Tool::Curve(edge, first, last);
    if (curve.IsNull()) {
        return nullptr;
    }
    return std::make_unique<Part::GeomBSplineCurve>(
        GeomConvert::CurveToBSplineCurve(new Geom_TrimmedCurve(curve, first, last))
    );
}

/// layers: je Geometrie die Ebene (Layer) aus der DXF-Datei, leer ohne Ebene
Geometries dxfGeometry(const std::string& file, std::string& error, std::vector<std::string>& layers)
{
    // FreeCADs DXF-Leser legt Part-Objekte an: in ein unsichtbares Hilfsdokument lesen und die Kanten übernehmen
    App::Document* tmp = App::GetApplication().newDocument("MyCADImport", "MyCADImport", {false, true});
    const std::string name = tmp->getName();
    // eigene Optionen: Ebenen ohne das (fehlende) Draft-Modul, nur als OriginalLayer je Objekt für die Ebenen-Wahl;
    // Farben bräuchten Draft
    const char* options = "User parameter:BaseApp/Preferences/Mod/Design/DXF";
    auto grp = App::GetApplication().GetParameterGroupByPath(options);
    grp->SetBool("dxfUseDraftVisGroups", true);
    grp->SetBool("dxfGetOriginalColors", false);
    grp->SetBool("dxfImportPoints", false);
    try {
        const QString hex = QString::fromLatin1(QByteArray::fromStdString(file).toHex());
        Base::Interpreter().runString(("import Import\nImport.readDXF(bytes.fromhex('" + hex.toStdString()
                                       + "').decode(), '" + name + "', True, '" + options + "')")
                                          .c_str());
    }
    catch (const Base::Exception& e) {
        error = e.what();
    }
    Geometries result;
    for (auto obj : tmp->getObjectsOfType(Part::Feature::getClassTypeId())) {
        if (!obj->getInList().empty()) {
            continue;  // Teil eines Compounds: kommt über das Compound
        }
        auto layer = freecad_cast<App::PropertyString*>(obj->getPropertyByName("OriginalLayer"));
        for (const auto& edge : static_cast<Part::Feature*>(obj)->Shape.getShape().getSubTopoShapes(TopAbs_EDGE)) {
            if (auto geo = sketchGeometry(TopoDS::Edge(edge.getShape()))) {
                result.push_back(std::move(geo));
                layers.emplace_back(layer ? layer->getValue() : "");
            }
        }
    }
    App::GetApplication().closeDocument(name.c_str());
    if (result.empty() && error.empty()) {
        error = "The DXF file contains no supported geometry.";
    }
    return result;
}

/// Ein Element für die Bereinigung (Art, Lage, Größe)
DxfCleanup::Piece cleanupPiece(const Part::Geometry* geo)
{
    DxfCleanup::Piece p;
    if (auto line = freecad_cast<const Part::GeomLineSegment*>(geo)) {
        const Base::Vector3d s = line->getStartPoint(), e = line->getEndPoint();
        p.kind = DxfCleanup::Piece::Kind::Line;
        p.a = {s.x, s.y};
        p.b = {e.x, e.y};
    }
    else if (auto arc = freecad_cast<const Part::GeomArcOfCircle*>(geo)) {
        p.kind = DxfCleanup::Piece::Kind::Arc;
        p.a = {arc->getCenter().x, arc->getCenter().y};
        p.r = arc->getRadius();
        arc->getRange(p.start, p.end, true);
    }
    else if (auto circle = freecad_cast<const Part::GeomCircle*>(geo)) {
        p.kind = DxfCleanup::Piece::Kind::Circle;
        p.a = {circle->getCenter().x, circle->getCenter().y};
        p.r = circle->getRadius();
    }
    else {
        p.size = Part::TopoShape(geo->toShape()).getBoundBox().CalcDiagonalLength();
    }
    return p;
}

/// DXF einfügen wie in Fusion mit Rückfrage: Größe (falsche Einheit fällt hier auf), Ebenen, Winzlinge und Doppelte.
/// Behält in geos nur, was übernommen wird, skaliert es; false = abgebrochen
/// H4: ein Text einer DXF-Datei: Inhalt, Einfügepunkt (links unten), Höhe, Drehung in Grad
struct DxfText
{
    QString text;
    Base::Vector3d at;
    double height = 0;
    double angle = 0;
};

/// H4: Texte einer DXF-Datei (TEXT, MTEXT; Gruppencodes 1/3 Inhalt, 10/20 Punkt, 40 Höhe, 50 Drehung). FreeCADs
/// Leser legt Texte nur über das Draft-Modul an, das MyCAD nicht hat; ohne diesen Blick gingen sie still verloren.
std::vector<DxfText> dxfTexts(const QString& file)
{
    std::vector<DxfText> texts;
    QFile f(file);
    if (!f.open(QIODevice::ReadOnly | QIODevice::Text)) {
        return texts;
    }
    QString kind;
    DxfText cur;
    const auto flush = [&] {
        if ((kind == QLatin1String("TEXT") || kind == QLatin1String("MTEXT")) && !cur.text.isEmpty()) {
            // MTEXT-Formate (\fArial|b0; \P {…}) weg
            cur.text.replace(QRegularExpression(QStringLiteral("\\\\[A-Za-z][^;]*;|[{}]|\\\\P")), QStringLiteral(" "));
            cur.text = cur.text.simplified();
            if (!cur.text.isEmpty()) {
                texts.push_back(cur);
            }
        }
        cur = DxfText();
    };
    while (!f.atEnd()) {
        const QString code = QString::fromUtf8(f.readLine()).trimmed();
        const QString value = QString::fromUtf8(f.readLine()).trimmed();
        if (code == QLatin1String("0")) {
            flush();
            kind = value;
        }
        else if (code == QLatin1String("1") || code == QLatin1String("3")) {
            cur.text += value;  // 3: Vorlauf langer MTEXTe, 1: der Rest
        }
        else if (code == QLatin1String("10")) {
            cur.at.x = value.toDouble();
        }
        else if (code == QLatin1String("20")) {
            cur.at.y = value.toDouble();
        }
        else if (code == QLatin1String("40")) {
            cur.height = value.toDouble();
        }
        else if (code == QLatin1String("50")) {
            cur.angle = value.toDouble();
        }
    }
    flush();
    return texts;
}

/// Schrift für übernommene Texte: wie das Text-Werkzeug der Skizze Inter, sonst eine schlichte Sans; leer ohne Schrift
std::string dxfTextFont()
{
    const QMap<QString, QString> fonts = SketcherGui::findAvailableFontFiles();
    for (const char* want : {"Inter-Regular", "Inter", "DejaVuSans", "NotoSans-Regular"}) {
        for (auto it = fonts.begin(); it != fonts.end(); ++it) {
            if (it.key().compare(QString::fromUtf8(want), Qt::CaseInsensitive) == 0) {
                return it.value().toStdString();
            }
        }
    }
    for (auto it = fonts.begin(); it != fonts.end(); ++it) {
        if (it.key().endsWith(QLatin1String("Sans"), Qt::CaseInsensitive)) {
            return it.value().toStdString();
        }
    }
    return fonts.isEmpty() ? std::string() : fonts.first().toStdString();
}

/// Texte als Skizzentext wie das Text-Werkzeug: Griff-Linie vom Einfügepunkt quer zur Grundlinie, so lang wie die
/// Texthöhe, dazu die Text-Bedingung. Als Hilfsgeometrie: Beschriftung soll sichtbar sein, aber kein Profil werden
/// (Buchstaben-Löcher in der Platte)
void addDxfTexts(Sketcher::SketchObject* sketch, const std::vector<DxfText>& texts, const std::string& font)
{
    const auto hex = [](const QString& s) { return QString::fromLatin1(s.toUtf8().toHex()).toStdString(); };
    for (const DxfText& t : texts) {
        if (t.height <= 0) {
            continue;
        }
        const double r = t.angle * M_PI / 180;
        const Base::Vector3d up(-std::sin(r) * t.height, std::cos(r) * t.height, 0);
        std::ostringstream py;
        py << std::setprecision(17) << "import FreeCAD as App, Part, Sketcher\n"
           << "sk = App.getDocument('" << sketch->getDocument()->getName() << "').getObject('" << sketch->getNameInDocument() << "')\n"
           << "t = bytes.fromhex('" << hex(t.text) << "').decode()\n"
           << "f = bytes.fromhex('" << hex(QString::fromStdString(font)) << "').decode()\n"
           << "h = sk.addGeometry(Part.LineSegment(App.Vector(" << t.at.x << ", " << t.at.y << ", 0), App.Vector("
           << t.at.x + up.x << ", " << t.at.y + up.y << ", 0)), True)\n"
           << "sk.addConstraint(Sketcher.Constraint('Text', [h, 0], t, f, True))\n"
           << "sk.setTextAndFont(len(sk.Constraints) - 1, t, f, True, True)\n";
        try {
            Base::Interpreter().runString(py.str().c_str());
        }
        catch (const Base::Exception& e) {
            Base::Console().warning("DXF text not inserted: %s\n", e.what());
        }
    }
}

bool reviewDxf(Geometries& geos, const std::vector<std::string>& layers, const QString& name,
               std::vector<DxfText>* texts = nullptr, bool canInsertTexts = false)
{
    std::vector<DxfCleanup::Piece> pieces;
    std::vector<Base::BoundBox3d> boxes;
    for (const auto& g : geos) {
        pieces.push_back(cleanupPiece(g.get()));
        boxes.push_back(Part::TopoShape(g->toShape()).getBoundBox());
    }
    std::map<std::string, int> perLayer;
    for (const auto& l : layers) {
        ++perLayer[l];
    }
    constexpr double tolerance = 0.001;  // 1 µm: kleiner zeichnet und druckt nichts

    QDialog dlg(Gui::getMainWindow());
    dlg.setWindowTitle(T("Insert DXF"));
    dlg.setMinimumWidth(440);  // Zusammenfassung mit Größe in einer Zeile
    auto lay = new QVBoxLayout(&dlg);
    auto summary = new QLabel;
    summary->setWordWrap(true);
    lay->addWidget(summary);
    if (texts && !texts->empty()) {
        QStringList shown;
        for (size_t i = 0; i < texts->size() && i < 3; ++i) {
            shown << QStringLiteral("„%1“").arg((*texts)[i].text);
        }
        if (texts->size() > 3) {
            shown << QStringLiteral("…");
        }
        const QString what = canInsertTexts ? T("%1 texts become construction text in the sketch: %2")
                                            : T("%1 texts are not inserted, only the drawing: %2");
        auto note = new QLabel(what.arg(texts->size()).arg(shown.join(QStringLiteral(", "))));
        note->setObjectName(QStringLiteral("DxfTexts"));
        note->setWordWrap(true);
        lay->addWidget(note);
    }
    auto scaleRow = new QHBoxLayout;
    scaleRow->addWidget(new QLabel(T("Drawn in")));
    auto scale = new QComboBox;
    scale->setAccessibleName(T("Drawn in"));
    const std::array<std::pair<QString, double>, 4> scales {std::pair {T("Units of the file"), 1.0},
                                                            std::pair {T("Inches"), 25.4},
                                                            std::pair {T("Centimeters"), 10.0},
                                                            std::pair {T("Meters"), 1000.0}};
    for (const auto& [text, factor] : scales) {
        scale->addItem(text, factor);
    }
    scaleRow->addWidget(scale, 1);
    lay->addLayout(scaleRow);
    std::vector<std::pair<QCheckBox*, std::string>> layerBoxes;  // je Ebene ein Haken wie die Optionen unten
    if (perLayer.size() > 1) {
        lay->addWidget(new QLabel(T("Layers")));
        auto inner = new QWidget;
        inner->setAccessibleName(T("Layers"));
        auto column = new QVBoxLayout(inner);
        column->setContentsMargins(0, 0, 0, 0);
        for (const auto& [layer, count] : perLayer) {
            auto box = new QCheckBox(T("%1 (%2)").arg(layer.empty() ? T("No layer") : QString::fromStdString(layer)).arg(count));
            box->setChecked(true);
            column->addWidget(box);
            layerBoxes.emplace_back(box, layer);
        }
        if (perLayer.size() > 6) {  // viele Ebenen: scrollen statt eines hohen Dialogs
            auto scroll = new QScrollArea;
            scroll->setWidget(inner);
            scroll->setWidgetResizable(true);
            scroll->setFrameShape(QFrame::NoFrame);
            scroll->setMaximumHeight(6 * inner->sizeHint().height() / int(perLayer.size()));
            lay->addWidget(scroll);
        }
        else {
            lay->addWidget(inner);
        }
    }
    lay->addSpacing(6);
    auto cleanupTitle = new QLabel(T("Clean up"));
    lay->addWidget(cleanupTitle);
    auto tiny = new QCheckBox;
    auto duplicates = new QCheckBox;
    for (auto option : {tiny, duplicates}) {
        option->setChecked(true);
        lay->addWidget(option);
    }
    auto buttons = new QDialogButtonBox(QDialogButtonBox::Cancel | QDialogButtonBox::Ok);
    buttons->button(QDialogButtonBox::Ok)->setText(T("Insert"));
    lay->addWidget(buttons);
    QObject::connect(buttons, &QDialogButtonBox::accepted, &dlg, &QDialog::accept);
    QObject::connect(buttons, &QDialogButtonBox::rejected, &dlg, &QDialog::reject);

    // gewählte Ebenen → Elemente; Zähler und Größe folgen der Wahl
    std::vector<bool> keep;
    const auto update = [&] {
        std::set<std::string> chosen;
        for (const auto& [box, layer] : layerBoxes) {
            if (box->isChecked()) {
                chosen.insert(layer);
            }
        }
        std::vector<DxfCleanup::Piece> inLayers;
        std::vector<size_t> index;
        for (size_t i = 0; i < pieces.size(); ++i) {
            if (layerBoxes.empty() || chosen.contains(layers[i])) {
                inLayers.push_back(pieces[i]);
                index.push_back(i);
            }
        }
        const auto all = DxfCleanup::cleanup(inLayers, tolerance, true, true);
        const auto chosenResult = DxfCleanup::cleanup(inLayers, tolerance, tiny->isChecked(), duplicates->isChecked());
        keep.assign(pieces.size(), false);
        int count = 0;
        Base::BoundBox3d box;  // Größe dessen, was eingefügt wird
        for (size_t k = 0; k < index.size(); ++k) {
            keep[index[k]] = chosenResult.keep[k];
            if (chosenResult.keep[k]) {
                ++count;
                box.Add(boxes[index[k]]);
            }
        }
        tiny->setText(T("Remove %1 tiny pieces (under 0.001 mm)").arg(all.tiny));
        tiny->setVisible(all.tiny > 0);
        duplicates->setText(T("Merge %1 duplicates (drawn twice)").arg(all.duplicates));
        duplicates->setVisible(all.duplicates > 0);
        cleanupTitle->setVisible(all.tiny > 0 || all.duplicates > 0);
        const double f = scale->currentData().toDouble();
        const QString size = box.IsValid()
            ? T("%1 × %2 mm").arg(QLocale().toString(box.LengthX() * f, 'f', 1), QLocale().toString(box.LengthY() * f, 'f', 1))
            : QString();
        summary->setText(T("“%1”: %2 elements, %3").arg(name).arg(count).arg(size));
        buttons->button(QDialogButtonBox::Ok)->setEnabled(count > 0);
    };
    update();
    QObject::connect(scale, &QComboBox::currentIndexChanged, &dlg, [&] { update(); });
    QObject::connect(tiny, &QCheckBox::toggled, &dlg, [&] { update(); });
    QObject::connect(duplicates, &QCheckBox::toggled, &dlg, [&] { update(); });
    for (const auto& [box, layer] : layerBoxes) {
        QObject::connect(box, &QCheckBox::toggled, &dlg, [&] { update(); });
    }
    if (dlg.exec() != QDialog::Accepted) {
        return false;
    }
    const double f = scale->currentData().toDouble();
    if (texts) {
        for (DxfText& t : *texts) {  // Texte im selben Maßstab wie die Zeichnung
            t.at *= f;
            t.height *= f;
        }
    }
    Geometries kept;
    for (size_t i = 0; i < geos.size(); ++i) {
        if (keep[i]) {
            if (f != 1.0) {
                geos[i]->scale(Base::Vector3d(), f);
            }
            kept.push_back(std::move(geos[i]));
        }
    }
    geos = std::move(kept);
    return true;
}

/// STEP: Timeline-Eintrag "Import" mit je einem Body pro Solid; DXF/SVG: Skizze auf der XY-Ebene
/// Phase 11.9: Maßstab erfragen und nachzeichnen. Auf Rasterpapier nur die Kästchengröße (meist 5 mm), sonst die Breite
/// all (B7): alle Teile auf dem Foto statt nur des größten; Rückgabe: die Skizze oder nullptr
App::DocumentObject* askAndTrace(const QString& file, bool all = false)
{
    if (DesignGui::photoSheet(file.toStdString())) {  // ganzes A4-Blatt im Bild: Maßstab und Perspektive von selbst
        return DesignGui::photoToSketch(file.toStdString(), 0, 0, all);
    }
    bool ok = false;
    if (DesignGui::photoGrid(file.toStdString()) > 0) {
        const double square = QInputDialog::getDouble(Gui::getMainWindow(), T("Photo to Sketch"),
                                                      T("Grid paper found. How big is one square (mm)?"), 5, 0.5, 100, 1, &ok);
        return ok ? DesignGui::photoToSketch(file.toStdString(), 0, square, all) : nullptr;
    }
    const double width = QInputDialog::getDouble(Gui::getMainWindow(), T("Photo to Sketch"),
                                                 all ? T("How wide are the tools together, left to right in the photo (mm)?")
                                                     : T("How wide is the part, left to right in the photo (mm)?"),
                                                 100, 1, 10000, 1, &ok);
    return ok ? DesignGui::photoToSketch(file.toStdString(), width, 0, all) : nullptr;
}

/// 12.1: STL, 3MF oder OBJ als Körper (DesignMesh: Ebenen als eine Fläche, Bohrungen als echte Zylinder). Fehler als
/// übersetzter Satz; der Weg über eine BREP-Datei spart die Python-Bindung von Part hier
Part::TopoShape meshBody(const QString& file)
{
    const auto py = [](const QString& s) { return "bytes.fromhex('" + QString::fromLatin1(s.toUtf8().toHex()).toStdString() + "').decode()"; };
    const QString brep = QDir::temp().filePath(QStringLiteral("mycad-mesh-%1.brep").arg(QCoreApplication::applicationPid()));
    std::string error;
    {
        struct Busy  // Warte-Cursor, auch wenn Python eine Ausnahme wirft
        {
            Busy()
            {
                QApplication::setOverrideCursor(Qt::WaitCursor);
            }
            ~Busy()
            {
                QApplication::restoreOverrideCursor();
            }
        } busy;
        Base::PyGILStateLocker lock;
        error = Base::Interpreter().runStringWithKey(("import DesignMesh\n_r = ''\ntry:\n    DesignMesh.solid(DesignMesh.read("
                                                      + py(file) + ")).exportBrep(" + py(brep)
                                                      + ")\nexcept DesignMesh.MeshError as e:\n    _r = e.key()\n")
                                                         .c_str(),
                                                     "_r");
    }
    if (!error.empty()) {
        const QStringList parts = QString::fromStdString(error).split(QChar(0x1f));
        QString text = T(parts.first().toUtf8().constData());
        for (int i = 1; i < parts.size(); ++i) {
            text = text.arg(parts[i]);
        }
        throw Base::RuntimeError(text.toStdString());
    }
    Part::TopoShape shape;
    shape.read(brep.toUtf8().constData());
    QFile::remove(brep);
    return shape;
}

/// Fehlertext aus Python ohne „ValueError: …“ davor, übersetzt (die Module melden englisch)
QString pythonMessage(const Base::Exception& e)
{
    const QString text = QString::fromUtf8(e.what()).trimmed();
    const int at = text.lastIndexOf(QLatin1String("Error: "));
    return T((at >= 0 ? text.mid(at + 7) : text).toUtf8().constData());
}

/// D15 Review-Datei: Anmerkungen ins Design (DesignReview.insert), Ergebnis als Hinweis, Fehler als Fenster
void insertReview(App::Document* doc, const QString& file)
{
    const auto hex = [](const QString& s) { return QString::fromLatin1(s.toUtf8().toHex()).toStdString(); };
    try {
        Base::PyGILStateLocker lock;
        const QString result = QString::fromStdString(Base::Interpreter().runStringWithKey(
            ("import DesignReview\n_r = DesignReview.insert(bytes.fromhex('" + hex(file) + "').decode(), '"
             + doc->getName() + "')\n_r = '%d|%d' % (_r['notes'], _r['strokes'])")
                .c_str(),
            "_r"));
        const int notes = result.section(QLatin1Char('|'), 0, 0).toInt(), strokes = result.section(QLatin1Char('|'), 1).toInt();
        if (!notes && !strokes) {
            toolHint(T("Review"), T("This review has no notes yet."));
        }
        else {
            toolHint(T("Review"), T("%1 notes and %2 red pen strokes from the review. The cards show what MyCAD can do with them.")
                                      .arg(notes)
                                      .arg(strokes));
        }
    }
    catch (const Base::Exception& e) {
        QMessageBox::warning(Gui::getMainWindow(), T("Review"), pythonMessage(e));
    }
}

void importFile(App::Document* doc)
{
    // startet im zuletzt benutzten Ordner, sonst im Projektordner wie Öffnen und Speichern
    ParameterGrp::handle params = App::GetApplication().GetParameterGroupByPath("User parameter:BaseApp/Preferences/MyCAD");
    const QString file = QFileDialog::getOpenFileName(
        Gui::getMainWindow(), T("Insert"),
        QString::fromStdString(params->GetASCII("InsertFolder", Gui::Shell::projectsFolder().toStdString().c_str())),
        T("CAD files, meshes and photos (*.mycad *.FCStd *.step *.stp *.stl *.3mf *.obj *.dxf *.svg *.png *.jpg *.jpeg *.bmp *.webp *.html);;"
          "MyCAD design (*.mycad *.FCStd);;STEP (*.step *.stp);;Mesh (*.stl *.3mf *.obj);;DXF (*.dxf);;SVG (*.svg);;"
          "Photo to Sketch (*.png *.jpg *.jpeg *.bmp *.webp);;Review with notes (*.html)")
    );
    if (file.isEmpty()) {
        return;
    }
    params->SetASCII("InsertFolder", QFileInfo(file).absolutePath().toStdString());
    const QString stem = QFileInfo(file).completeBaseName();
    const QString suffix = QFileInfo(file).suffix().toLower();
    // D15: eine zurückgeschickte Review-Datei bringt Rotstift und Notizen als Karten (ebenso ins Fenster gezogen)
    if (suffix == QLatin1String("html") || suffix == QLatin1String("htm")) {
        insertReview(doc, file);
        return;
    }
    // Phase 11.9: ein Foto wird zur Skizze nachgezeichnet (Breite fragen, Maßstab daraus)
    if (QStringList {QStringLiteral("png"), QStringLiteral("jpg"), QStringLiteral("jpeg"), QStringLiteral("bmp"),
                     QStringLiteral("webp")}
            .contains(suffix)) {
        askAndTrace(file);
        return;
    }
    App::Part* comp = activeContainer(doc);
    std::string error;
    // 12.7 Teile-Bibliothek: ein früheres Design liefert seine sichtbaren Körper als Teile (je Körper ein Schritt)
    if (suffix == QLatin1String("mycad") || suffix == QLatin1String("fcstd")) {
        if (QFileInfo(file) == QFileInfo(QString::fromUtf8(doc->FileName.getValue()))) {
            QMessageBox::warning(Gui::getMainWindow(), T("Insert"), T("This is the design you are working on."));
            return;
        }
        QString listing;
        try {
            Base::PyGILStateLocker lock;
            const auto hex = [](const QString& s) { return QString::fromLatin1(s.toUtf8().toHex()).toStdString(); };
            listing = QString::fromStdString(Base::Interpreter().runStringWithKey(
                ("import DesignExport\n_r = DesignExport.design_bodies_to_brep(bytes.fromhex('" + hex(file)
                 + "').decode(), bytes.fromhex('" + hex(QDir::tempPath()) + "').decode())")
                    .c_str(),
                "_r"));
        }
        catch (const Base::Exception& e) {
            QMessageBox::warning(Gui::getMainWindow(), T("Insert"), QString::fromUtf8(e.what()));
            return;
        }
        if (listing.isEmpty()) {
            QMessageBox::warning(Gui::getMainWindow(), T("Insert"), T("This design has no visible body."));
            return;
        }
        doc->openTransaction("Insert");
        for (const QString& line : listing.split(QLatin1Char('\n'))) {
            const QString name = line.section(QLatin1Char('\t'), 0, 0), brep = line.section(QLatin1Char('\t'), 1);
            Part::TopoShape shape;
            shape.read(brep.toUtf8().constData());
            QFile::remove(brep);
            auto feature = static_cast<Design::Import*>(doc->addObject("Design::Import", "Import"));
            feature->Label.setValue(T("Inserted %1").arg(name).toStdString());
            feature->SourceFile.setValue(file.toStdString());
            feature->Imported.setValue(shape);
            comp->addObject(feature);
            Design::addToTimeline(feature);
            // je Volumen ein Körper (ein Scharnier sind zwei), wie beim STEP
            const auto pieces = Design::Import::pieces(shape);
            std::vector<App::DocumentObject*> bodies;
            for (size_t i = 0; i < pieces.size(); ++i) {
                auto body = static_cast<Design::Body*>(doc->addObject("Design::Body", "Body"));
                body->Label.setValue(pieces.size() == 1 ? name.toStdString() : name.toStdString() + " " + std::to_string(i + 1));
                Design::folder(comp, "Bodies")->addObject(body);
                body->Tip.setValue(feature);
                bodies.push_back(body);
            }
            feature->Bodies.setValues(bodies);
        }
        doc->recompute();
        doc->commitTransaction();
        Gui::Application::Instance->commandManager().runCommandByName("Std_ViewFitAll");
        return;
    }
    try {
        const bool mesh = QStringList {QStringLiteral("stl"), QStringLiteral("3mf"), QStringLiteral("obj")}.contains(suffix);
        if (suffix == QLatin1String("step") || suffix == QLatin1String("stp") || mesh) {
            Part::TopoShape shape;
            if (mesh) {
                shape = meshBody(file);
            }
            else {
                shape.read(file.toUtf8().constData());
            }
            const auto pieces = Design::Import::pieces(shape);
            if (pieces.empty()) {
                throw Base::RuntimeError("The STEP file contains no geometry.");
            }
            doc->openTransaction("Insert");
            auto feature = static_cast<Design::Import*>(doc->addObject("Design::Import", "Import"));
            // der Körper trägt den Dateinamen; gleiche Namen machte FreeCAD zu "Teil001"
            feature->Label.setValue(T("Inserted %1").arg(stem).toStdString());
            feature->SourceFile.setValue(file.toStdString());
            feature->Imported.setValue(shape);
            comp->addObject(feature);
            Design::addToTimeline(feature);
            std::vector<App::DocumentObject*> bodies;
            for (size_t i = 0; i < pieces.size(); ++i) {
                auto body = static_cast<Design::Body*>(doc->addObject("Design::Body", "Body"));
                body->Label.setValue(
                    pieces.size() == 1 ? stem.toStdString() : stem.toStdString() + " " + std::to_string(i + 1)
                );
                Design::folder(comp, "Bodies")->addObject(body);
                body->Tip.setValue(feature);
                bodies.push_back(body);
            }
            feature->Bodies.setValues(bodies);
        }
        else {
            std::vector<std::string> layers;
            Geometries geos = suffix == QLatin1String("svg") ? svgGeometry(file, error)
                                                             : dxfGeometry(file.toStdString(), error, layers);
            if (geos.empty()) {
                throw Base::RuntimeError(error);
            }
            std::vector<DxfText> texts = suffix == QLatin1String("dxf") ? dxfTexts(file) : std::vector<DxfText>();
            const std::string font = texts.empty() ? std::string() : dxfTextFont();
            if (suffix == QLatin1String("dxf") && !reviewDxf(geos, layers, QFileInfo(file).fileName(), &texts, !font.empty())) {
                return;
            }
            doc->openTransaction("Insert");
            Sketcher::SketchObject* sketch = addSketch(comp->getOrigin()->getXY(), std::string());
            sketch->Label.setValue(stem.toStdString());
            std::vector<Part::Geometry*> raw;
            for (const auto& g : geos) {
                raw.push_back(g.get());
            }
            sketch->addGeometry(raw);
            if (!font.empty()) {
                addDxfTexts(sketch, texts, font);
            }
        }
        doc->recompute();
        doc->commitTransaction();
        Gui::Application::Instance->commandManager().runCommandByName("Std_ViewFitAll");
    }
    catch (const Base::Exception& e) {
        doc->abortTransaction();
        QMessageBox::warning(Gui::getMainWindow(), T("Insert"), QString::fromUtf8(e.what()));
    }
    catch (const Standard_Failure& e) {
        doc->abortTransaction();
        QMessageBox::warning(Gui::getMainWindow(), T("Insert"), QString::fromUtf8(e.GetMessageString()));
    }
}

/// Gewählte Bodies exportieren, ohne Auswahl alle sichtbaren. 3MF/STL über Mesh, STEP über Import.
/// DXF: gewählte Skizzen, ohne Auswahl alle sichtbaren; jede flach in ihrer eigenen Ebene, eine Ebene (Layer) je Skizze.
void exportBodies(App::Document* doc);

namespace
{
/// Python-Zeichenkette (Pfad, Name)
std::string pyString(QString s)
{
    s.replace(QLatin1Char('\\'), QStringLiteral("\\\\")).replace(QLatin1Char('\''), QStringLiteral("\\'"));
    return "'" + s.toStdString() + "'";
}

/// DesignVersions aufrufen; Ergebnis als JSON (leer bei Fehler, der dann als Hinweis erscheint)
QJsonValue versionsCall(const std::string& expr, const QString& title)
{
    try {
        Base::PyGILStateLocker lock;
        // ValueError ist die Meldung an den Nutzer (Konvention der Design-Module): als Hinweis, ohne Traceback im Log;
        // der bleibt echten Fehlern vorbehalten (GUI-Fuzz 10.12.: Gestänge bauen auf einer Skizze ohne Glieder).
        // „!“ davor, das kein JSON beginnt
        const std::string r = Base::Interpreter().runStringWithKey(
            ("import DesignVersions, FreeCAD as App, json, base64\ntry:\n    _r = json.dumps(" + expr
             + ")\nexcept ValueError as e:\n    _r = '!' + str(e)\n").c_str(), "_r");
        if (r.starts_with('!')) {
            toolHint(title, T(r.c_str() + 1));
            return {};
        }
        return QJsonDocument::fromJson(QByteArray::fromStdString("[" + r + "]")).array().first();
    }
    catch (const Base::Exception& e) {
        QString text = QString::fromUtf8(e.what()).trimmed();
        const int at = text.lastIndexOf(QLatin1String("Error: "));
        toolHint(title, at >= 0 ? T(text.mid(at + 7).toUtf8().constData()) : text);
        return {};
    }
}

/// Vergleich mit einer anderen Datei des Designs als Geisterbild
void compareWith(App::Document* doc, const QString& path, const QString& title)
{
    try {
        Base::PyGILStateLocker lock;
        Py::Module mod(PyImport_ImportModule("DesignVersions"), true);
        Py::Dict d(mod.callMemberFunction("compare", Py::TupleN(Py::asObject(doc->getPyObject()), Py::String(path.toStdString()))));
        const auto shape = [&d](const char* key) {
            Py::Object o = d[key];
            return PyObject_TypeCheck(o.ptr(), &Part::TopoShapePy::Type)
                ? *static_cast<Part::TopoShapePy*>(o.ptr())->getTopoShapePtr()
                : Part::TopoShape();
        };
        QStringList steps;
        Py::Dict features(d["features"]);
        const std::pair<const char*, QString> kinds[] = {
            {"added", T("New step: %1")}, {"removed", T("Removed step: %1")}, {"changed", T("Changed step: %1")}};
        for (const auto& [key, text] : kinds) {
            for (const auto& label : Py::List(features[key])) {
                steps << text.arg(QString::fromStdString(Py::String(label).as_std_string()));
            }
        }
        if (steps.isEmpty()) {
            steps << T("No steps changed");
        }
        DesignGui::showComparison(title, shape("added"), shape("removed"), steps);
    }
    catch (const Py::Exception&) {
        Base::PyException e;
        toolHint(T("Compare"), QString::fromUtf8(e.what()));
    }
}
}  // namespace

/// Idee 7: Versionen und Varianten des Designs. Versionen entstehen beim immer laufenden Speichern; Öffnen zeigt eine
/// Kopie, Wiederherstellen legt eine neue Version an und löscht nie. Varianten: "Was wäre wenn", wechseln, übernehmen.
void showVersions(App::Document* doc)
{
    if (!*doc->FileName.getValue() && !Gui::Shell::saveQuietly(doc)) {
        return;
    }
    const QString path = QString::fromUtf8(doc->FileName.getValue());
    const std::string pdoc = "App.getDocument('" + std::string(doc->getName()) + "')";
    QDialog dlg(Gui::getMainWindow());
    dlg.setWindowTitle(T("Versions"));
    dlg.setMinimumSize(560, 520);
    auto lay = new QVBoxLayout(&dlg);
    lay->setContentsMargins(24, 20, 24, 20);
    auto list = new QListWidget;
    list->setAccessibleName(T("Versions"));
    list->setIconSize(QSize(64, 48));
    lay->addWidget(list, 2);
    const QJsonArray versions = versionsCall(
        "[dict(v, thumb=base64.b64encode(DesignVersions.thumbnail(v['path']) or b'').decode()) for v in "
        "DesignVersions.versions(" + pyString(path) + ")]", T("Versions")).toArray();
    for (const QJsonValue& v : versions) {
        const QJsonObject o = v.toObject();
        const QDateTime when = QDateTime::fromSecsSinceEpoch(qint64(o[QStringLiteral("time")].toDouble()));
        const QString day = when.date() == QDate::currentDate() ? T("Today") : QLocale().toString(when.date(), QLocale::ShortFormat);
        QString text = day + QStringLiteral(" ") + QLocale().toString(when.time(), QLocale::ShortFormat);
        if (!o[QStringLiteral("title")].toString().isEmpty()) {
            text += QStringLiteral("  ·  ") + o[QStringLiteral("title")].toString();
        }
        auto item = new QListWidgetItem(text);
        QPixmap thumb;
        if (thumb.loadFromData(QByteArray::fromBase64(o[QStringLiteral("thumb")].toString().toLatin1()))) {
            item->setIcon(QIcon(thumb));
        }
        item->setData(Qt::UserRole, o[QStringLiteral("path")].toString());
        list->addItem(item);
    }
    auto row = new QHBoxLayout;
    auto open = new QPushButton(T("Open Copy"));
    auto compare = new QPushButton(T("Compare"));
    auto restore = new QPushButton(T("Restore"));
    for (auto b : {open, compare, restore}) {
        b->setAutoDefault(false);
        b->setEnabled(false);
        row->addWidget(b);
    }
    lay->addLayout(row);
    // nach der Auswahl, nicht der aktuellen Zeile: der Fokus setzt Zeile 0 aktuell, ohne sie zu markieren
    QObject::connect(list, &QListWidget::itemSelectionChanged, &dlg, [=] {
        for (auto b : {open, compare, restore}) {
            b->setEnabled(!list->selectedItems().isEmpty());
        }
    });
    const auto chosen = [list] { return list->currentItem() ? list->currentItem()->data(Qt::UserRole).toString() : QString(); };
    QObject::connect(open, &QPushButton::clicked, &dlg, [&, chosen] {
        // Kopie zum Ansehen: die Version selbst bleibt, wie sie ist
        versionsCall("(lambda p: (lambda c: (__import__('shutil').copy2(p, c), App.openDocument(c).Name)[1])("
                     "__import__('os').path.join(__import__('tempfile').mkdtemp(), __import__('os').path.basename(p))))("
                         + pyString(chosen()) + ")",
                     T("Versions"));
        dlg.accept();
    });
    QObject::connect(compare, &QPushButton::clicked, &dlg, [&, chosen] {
        const QString title = T("Compared with %1").arg(list->currentItem()->text());
        dlg.accept();
        compareWith(doc, chosen(), title);
    });
    QObject::connect(restore, &QPushButton::clicked, &dlg, [&, chosen] {
        versionsCall("DesignVersions.restore(" + pdoc + ", " + pyString(chosen()) + ").Name", T("Restore"));
        dlg.accept();
    });

    // Varianten
    lay->addWidget(Gui::Shell::sectionLabel(T("Variants")));
    auto variants = new QListWidget;
    variants->setAccessibleName(T("Variants"));
    const bool isVariant = versionsCall("DesignVersions.is_variant(" + pyString(path) + ")", T("Variants")).toBool();
    const QString main = versionsCall("DesignVersions.main_of(" + pyString(path) + ")", T("Variants")).toString();
    auto mainItem = new QListWidgetItem(T("Main design") + (isVariant ? QString() : QStringLiteral("  ·  ") + T("open")));
    mainItem->setData(Qt::UserRole, main);
    variants->addItem(mainItem);
    for (const QJsonValue& v : versionsCall("DesignVersions.variants(" + pyString(path) + ")", T("Variants")).toArray()) {
        const QJsonObject o = v.toObject();
        const bool current = QFileInfo(o[QStringLiteral("path")].toString()) == QFileInfo(path);
        auto item = new QListWidgetItem(o[QStringLiteral("name")].toString() + (current ? QStringLiteral("  ·  ") + T("open") : QString()));
        item->setData(Qt::UserRole, o[QStringLiteral("path")].toString());
        variants->addItem(item);
    }
    lay->addWidget(variants, 1);
    auto vrow = new QHBoxLayout;
    auto create = new QPushButton(T("New Variant…"));
    auto switchTo = new QPushButton(T("Switch To"));
    auto compareVariant = new QPushButton(T("Compare"));
    auto adopt = new QPushButton(T("Make Main Design"));
    adopt->setEnabled(isVariant);
    adopt->setToolTip(T("The open variant becomes the main design; the old main design is kept as a version"));
    for (auto b : {create, switchTo, compareVariant, adopt}) {
        b->setAutoDefault(false);
        vrow->addWidget(b);
    }
    lay->addLayout(vrow);
    const auto variantPath = [variants] {
        return variants->currentItem() ? variants->currentItem()->data(Qt::UserRole).toString() : QString();
    };
    // Wechseln und Vergleichen nur mit einer anderen als der geöffneten Variante
    for (auto b : {switchTo, compareVariant}) {
        b->setEnabled(false);
    }
    QObject::connect(variants, &QListWidget::itemSelectionChanged, &dlg, [=] {
        const bool other = !variants->selectedItems().isEmpty() && QFileInfo(variantPath()) != QFileInfo(path);
        for (auto b : {switchTo, compareVariant}) {
            b->setEnabled(other);
        }
    });
    QObject::connect(create, &QPushButton::clicked, &dlg, [&] {
        bool ok = false;
        const QString name = QInputDialog::getText(&dlg, T("New Variant"), T("What do you want to try?"), QLineEdit::Normal,
                                                   QString(), &ok);
        if (ok && !name.trimmed().isEmpty()) {
            const QJsonValue made = versionsCall("DesignVersions.make_variant(" + pdoc + ", " + pyString(name.trimmed()) + ")",
                                                 T("New Variant"));
            if (made.isString()) {
                versionsCall("DesignVersions.switch(" + pdoc + ", " + pyString(made.toString()) + ").Name", T("Variants"));
                dlg.accept();
            }
        }
    });
    QObject::connect(switchTo, &QPushButton::clicked, &dlg, [&, variantPath] {
        if (!variantPath().isEmpty() && QFileInfo(variantPath()) != QFileInfo(path)) {
            versionsCall("DesignVersions.switch(" + pdoc + ", " + pyString(variantPath()) + ").Name", T("Variants"));
            dlg.accept();
        }
    });
    QObject::connect(compareVariant, &QPushButton::clicked, &dlg, [&, variantPath] {
        if (!variantPath().isEmpty() && QFileInfo(variantPath()) != QFileInfo(path)) {
            const QString title = T("Compared with %1").arg(variants->currentItem()->text());
            dlg.accept();
            compareWith(doc, variantPath(), title);
        }
    });
    QObject::connect(adopt, &QPushButton::clicked, &dlg, [&] {
        versionsCall("DesignVersions.adopt(" + pdoc + ").Name", T("Variants"));
        dlg.accept();
    });

    auto buttons = new QDialogButtonBox(QDialogButtonBox::Close);
    QObject::connect(buttons, &QDialogButtonBox::rejected, &dlg, &QDialog::reject);
    lay->addWidget(buttons);
    dlg.exec();
}

/// Idee 5: die gewählte ebene Fläche liegt beim Drucken auf dem Bett (Druckrichtung = ihre Normale nach innen)
void choosePrintBottom(App::Document* doc)
{
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        auto b = freecad_cast<Design::Body*>(sel.getObject());
        if (!b || sel.getSubNames().empty() || !isPlanarFace(b, sel.getSubNames().front())) {
            continue;
        }
        const TopoDS_Face face = TopoDS::Face(b->Shape.getShape().getSubShape(sel.getSubNames().front().c_str()));
        BRepAdaptor_Surface surface(face);
        gp_Dir n = surface.Plane().Axis().Direction();
        if (face.Orientation() == TopAbs_REVERSED) {
            n.Reverse();  // aus dem Körper heraus
        }
        Base::Vector3d up(-n.X(), -n.Y(), -n.Z());
        Design::componentOf(b)->globalPlacement().getRotation().multVec(up, up);
        doc->openTransaction("Print Direction");
        Design::setPrintUp(doc, up);
        doc->commitTransaction();
        Gui::Selection().clearSelection();
        DesignGui::setPrintView(true);
        return;
    }
    toolHint(T("Choose Bottom Face"), T("Click the flat face that should lie on the print bed."));
}

/// 12.8: die Lage mit wenig Stützmaterial und geringer Höhe, die aufs Bett passt (Design::suggestPrintUp)
void suggestPrintBottom(App::Document* doc)
{
    const Base::Vector3d up = Design::suggestPrintUp(doc);
    doc->openTransaction("Print Direction");
    Design::setPrintUp(doc, up);
    doc->recompute();  // Tropfenformen und gefaste Unterkanten folgen der Druckrichtung
    doc->commitTransaction();
    DesignGui::setPrintView(true);
}

/// Idee 5: Drucken. Sichtbare (oder gewählte) Körper als 3MF mit Druckrichtung nach oben im Slicer öffnen; welcher
/// Slicer, merkt sich MyCAD. Ohne Slicer: Export.
void printBodies(App::Document* doc)
{
    const auto chosen = selectedBodies();
    std::vector<App::DocumentObject*> bodies(chosen.begin(), chosen.end());
    if (bodies.empty()) {
        for (auto obj : doc->getObjectsOfType(Design::Body::getClassTypeId())) {
            if (obj->Visibility.getValue() && !static_cast<Design::Body*>(obj)->Shape.getShape().isNull()) {
                bodies.push_back(obj);
            }
        }
    }
    if (bodies.empty()) {
        toolHint(T("Print"), T("There is no body to print."));
        return;
    }
    ParameterGrp::handle params = App::GetApplication().GetParameterGroupByPath("User parameter:BaseApp/Preferences/MyCAD");
    // Flatpak (12.6): Programme des Rechners starten ginge nur am Sandkasten vorbei. Stattdessen öffnet das System das
    // 3MF über das Portal und fragt einmal, mit welchem Slicer (auch Flatpak-Slicer)
    const bool sandboxed = QFile::exists(QStringLiteral("/.flatpak-info"));
    QStringList names;
    try {
        Base::PyGILStateLocker lock;
        const std::string found = sandboxed ? std::string() : Base::Interpreter().runStringWithKey(
            "import DesignExport\n_r = '\\n'.join(n for n, c in DesignExport.find_slicers())", "_r");
        names = QString::fromStdString(found).split(QLatin1Char('\n'), Qt::SkipEmptyParts);
    }
    catch (const Base::Exception& e) {
        Base::Console().error("Print: %s\n", e.what());
    }
    if (names.isEmpty() && !sandboxed) {
        toolHint(T("Print"),
                                 T("No slicer found (OrcaSlicer, Bambu Studio, PrusaSlicer or Cura). Save a 3MF file and open it "
                                   "in your slicer."));
        exportBodies(doc);
        return;
    }
    QString slicer = QString::fromStdString(params->GetASCII("Slicer", ""));
    if (!sandboxed && !names.contains(slicer)) {
        bool ok = names.size() == 1;
        slicer = ok ? names.front()
                    : QInputDialog::getItem(Gui::getMainWindow(), T("Print"), T("Open in which slicer?"), names, 0, false, &ok);
        if (!ok) {
            return;
        }
        params->SetASCII("Slicer", slicer.toStdString());
    }
    static const char* qualities[] = {"coarse", "normal", "fine"};
    const long quality = std::clamp<long>(params->GetInt("ExportQuality", 1), 0, 2);
    QString folder = QStandardPaths::writableLocation(QStandardPaths::GenericCacheLocation) + QStringLiteral("/MyCAD/print");
    QDir().mkpath(folder);
    folder.replace(QLatin1Char('\\'), QStringLiteral("\\\\")).replace(QLatin1Char('\''), QStringLiteral("\\'"));
    QString name = slicer;
    name.replace(QLatin1Char('\''), QStringLiteral("\\'"));
    std::string objs = "[";
    for (auto o : bodies) {
        objs += "App.getDocument('" + std::string(doc->getName()) + "').getObject('" + o->getNameInDocument() + "'),";
    }
    objs += "]";
    try {
        Base::PyGILStateLocker lock;
        const std::string command = sandboxed ? "None" : "dict(DesignExport.find_slicers())['" + name.toStdString() + "']";
        const std::string path = Base::Interpreter().runStringWithKey(
            ("import DesignExport, Design, FreeCAD as App\n_r = DesignExport.open_in_slicer(" + objs + ", '"
             + folder.toStdString() + "', " + command + ", up=Design.printUp(App.getDocument('" + doc->getName()
             + "')), quality='" + qualities[quality] + "')")
                .c_str(),
            "_r");
        if (sandboxed) {
            QDesktopServices::openUrl(QUrl::fromLocalFile(QString::fromStdString(path)));
        }
    }
    catch (const Base::Exception& e) {
        QMessageBox::warning(Gui::getMainWindow(), T("Print"), T("The slicer could not be started: %1").arg(QString::fromUtf8(e.what())));
    }
}

void exportBodies(App::Document* doc)
{
    std::vector<App::DocumentObject*> bodies;
    for (auto b : selectedBodies()) {
        bodies.push_back(b);
    }
    std::vector<App::DocumentObject*> sketches;
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        auto obj = sel.getObject();
        if (obj && obj->isDerivedFrom<Sketcher::SketchObject>() && std::ranges::find(sketches, obj) == sketches.end()) {
            sketches.push_back(obj);
        }
    }
    const bool onlySketches = bodies.empty() && !sketches.empty();
    if (bodies.empty()) {
        for (auto obj : doc->getObjectsOfType(Design::Body::getClassTypeId())) {
            if (obj->Visibility.getValue() && !static_cast<Design::Body*>(obj)->Shape.getShape().isNull()) {
                bodies.push_back(obj);
            }
        }
    }
    if (sketches.empty()) {
        for (auto obj : doc->getObjectsOfType(Sketcher::SketchObject::getClassTypeId())) {
            if (obj->Visibility.getValue()) {
                sketches.push_back(obj);
            }
        }
    }
    if (bodies.empty() && sketches.empty()) {
        toolHint(T("Export"), T("There is no body to export."));
        return;
    }

    // Die eingetippte Endung bestimmt das Format; nur ohne Endung kommt die des gewählten Filters dazu.
    // Nur Skizzen gewählt: DXF vorauswählen
    const QString start = QDir::home().filePath(QString::fromUtf8(doc->Label.getValue()));
    const QStringList filters = T("3MF for 3D printing (*.3mf);;STL (*.stl);;STEP (*.step *.stp);;DXF sketches (*.dxf)")
                                    .split(QStringLiteral(";;"));
    QString filter = onlySketches ? filters.last() : filters.first();
    QString file = QFileDialog::getSaveFileName(
        Gui::getMainWindow(), T("Export"), start, filters.join(QStringLiteral(";;")), &filter
    );
    if (file.isEmpty()) {
        return;
    }
    static const QStringList known = {QStringLiteral("3mf"), QStringLiteral("stl"), QStringLiteral("step"),
                                      QStringLiteral("stp"), QStringLiteral("dxf")};
    if (!known.contains(QFileInfo(file).suffix().toLower())) {
        file += filter.startsWith(QLatin1String("STL")) ? QStringLiteral(".stl")
            : filter.startsWith(QLatin1String("STEP")) ? QStringLiteral(".step")
            : filter.startsWith(QLatin1String("DXF"))  ? QStringLiteral(".dxf")
                                                        : QStringLiteral(".3mf");
    }
    const QString suffix = QFileInfo(file).suffix().toLower();
    const bool dxf = suffix == QLatin1String("dxf");
    const auto& objects = dxf ? sketches : bodies;
    if (objects.empty()) {
        toolHint(T("Export"), dxf ? T("There is no sketch to export.") : T("There is no body to export.")
        );
        return;
    }

    // Pfad als Python-String: nur Backslash und Apostroph escapen
    QString path = file;
    path.replace(QLatin1Char('\\'), QStringLiteral("\\\\")).replace(QLatin1Char('\''), QStringLiteral("\\'"));
    std::string objs = "[";
    for (auto o : objects) {
        objs += "App.getDocument('" + std::string(doc->getName()) + "').getObject('" + o->getNameInDocument() + "'),";
    }
    objs += "]";
    // 3MF: eigener Writer mit Farbe und Name je Body; STL in derselben Auflösung; STEP mit Farben und Struktur
    static const char* qualities[] = {"coarse", "normal", "fine"};
    static const double tolerances[] = {0.1, 0.02, 0.005};  // wie DesignExport.QUALITY
    const long quality = std::clamp<long>(App::GetApplication()
                                              .GetParameterGroupByPath("User parameter:BaseApp/Preferences/MyCAD")
                                              ->GetInt("ExportQuality", 1),
                                          0, 2);
    const std::string target = "'" + path.toStdString() + "'";
    std::string code;
    if (dxf) {
        code = "import Import\nImport.writeDXFObject(" + objs + ", " + target + ")";
    }
    else if (suffix == QLatin1String("step") || suffix == QLatin1String("stp")) {
        code = "import DesignExport\nDesignExport.write_step(" + target + ", " + objs + ")";  // U6: Namen als ASCII
    }
    else if (suffix == QLatin1String("3mf")) {
        code = "import DesignExport\nDesignExport.write_3mf(" + target + ", " + objs + ", '" + qualities[quality] + "')";
    }
    else {
        code = "import Mesh\nMesh.export(" + objs + ", " + target + ", tolerance=" + std::to_string(tolerances[quality]) + ")";
    }
    try {
        {
            Gui::Shell::BusyScope busy(T("Exporting …"));  // STEP/3MF großer Modelle: Sekunden
            Base::Interpreter().runString(("import FreeCAD as App\n" + code).c_str());
        }
        // als Hinweis unter dem ViewCube (Benachrichtigung): die Statusleiste ist in MyCAD ausgeblendet
        const QString done = objects.size() == 1
            ? (dxf ? T("Exported 1 sketch to %1") : T("Exported 1 body to %1")).arg(file)
            : (dxf ? T("Exported %1 sketches to %2") : T("Exported %1 bodies to %2")).arg(objects.size()).arg(file);
        notify(done);
    }
    catch (const Base::Exception& e) {
        QMessageBox::warning(Gui::getMainWindow(), T("Export"), QString::fromUtf8(e.what()));
    }
}

/// Body, auf dessen Fläche eine Skizze liegt (über den Timeline-Zustand), sonst nullptr
Design::Body* bodyUnderSketch(App::DocumentObject* obj)
{
    auto sketch = freecad_cast<Part::Part2DObject*>(obj);
    if (!sketch) {
        return nullptr;
    }
    const auto& support = sketch->AttachmentSupport.getValues();
    const auto& subs = sketch->AttachmentSupport.getSubValues();
    auto base = support.empty() ? nullptr : freecad_cast<Design::Feature*>(support.front());
    if (!base || subs.empty()) {
        return nullptr;
    }
    const TopoDS_Shape face = base->Shape.getShape().getSubShape(subs.front().c_str(), true);
    for (auto b : base->Bodies.getValues()) {
        if (!elementName(base->shapeFor(b).getShape(), face).empty()) {
            return freecad_cast<Design::Body*>(b);
        }
    }
    return nullptr;
}

/// Maßstab der Ansicht an einer Stelle der Skizze: wohin 1 mm in x und in y der Skizze auf dem Bildschirm führt. Schräg
/// gesehen ist er je Richtung anders. Leer (alles 0) ohne Ansicht.
struct ViewScale
{
    double xu = 0, xv = 0, yu = 0, yv = 0;
    /// Pixel je mm entlang d (Skizze, 2D)
    double along(const Base::Vector3d& d) const
    {
        const double len = std::hypot(d.x, d.y);
        return len > 0 ? std::hypot(d.x * xu + d.y * yu, d.x * xv + d.y * yv) / len : std::max(std::hypot(xu, xv), std::hypot(yu, yv));
    }
};

/// Phase 11.5: Lage einer Bohrung auf der Fläche fangen und bemaßen wie Fusion. p (Skizze, 2D) liegt danach
/// - auf der Mitte eines Kreises/Bogens der Fläche, wenn der Klick weniger als SnapPx davon weg war (deckungsgleich), sonst
/// - mit Abständen zu den zwei nächsten nicht parallelen Kanten: je Kante auf der Mitte der Fläche quer zu ihr, wenn der
///   Klick nah dran war, sonst gerundet auf ein Raster, das zum Zoom passt (0,1 … 10 mm, ein Schritt mindestens 6 px;
///   grid ist das Raster ohne Ansicht, 0 = nicht runden). Beide Abstände werden Maße, der Punkt ist voll bestimmt.
/// scale: Maßstab der Ansicht an der Klickstelle (leer ohne Ansicht: nur runden).
void dimensionHolePoint(Sketcher::SketchObject* sketch, int point, Base::Vector3d& p, const ViewScale& scale, double grid = 0.5)
{
    constexpr double SnapPx = 12;
    const auto snaps = [&](double mm, const Base::Vector3d& dir) {
        const double px = scale.along(dir);
        return px > 0 && std::abs(mm) * px < SnapPx;
    };
    struct Line
    {
        int geo;
        Base::Vector3d a, n;  ///< Punkt auf der Kante, Normale in der Skizze
    };
    std::vector<Line> lines;
    std::vector<Base::Vector3d> corners;
    const auto& ext = sketch->getExternalGeometry();  // 0 und 1 sind die Achsen der Skizze
    for (size_t i = 2; i < ext.size(); ++i) {
        const int geo = -static_cast<int>(i) - 1;
        Base::Vector3d centre;
        bool round = false;
        if (auto circle = dynamic_cast<const Part::GeomCircle*>(ext[i])) {
            centre = circle->getCenter();
            round = true;
        }
        else if (auto arc = dynamic_cast<const Part::GeomArcOfCircle*>(ext[i])) {
            centre = arc->getCenter();
            round = true;
        }
        if (round) {
            centre.z = 0;
            if (snaps((centre - p).Length(), centre - p)) {
                p = centre;
                auto c = std::make_unique<Sketcher::Constraint>();
                c->Type = Sketcher::Coincident;
                c->First = point;
                c->FirstPos = Sketcher::PointPos::start;
                c->Second = geo;
                c->SecondPos = Sketcher::PointPos::mid;
                sketch->setGeometry(point, std::make_unique<Part::GeomPoint>(p).get());
                sketch->addConstraint(std::move(c));
                return;
            }
            continue;
        }
        auto seg = dynamic_cast<const Part::GeomLineSegment*>(ext[i]);
        if (!seg) {
            continue;
        }
        Base::Vector3d a = seg->getStartPoint(), b = seg->getEndPoint();
        a.z = b.z = 0;
        if ((b - a).Length() < 1e-9) {
            continue;
        }
        Base::Vector3d d = (b - a).Normalize();
        lines.push_back({geo, a, Base::Vector3d(-d.y, d.x, 0)});
        corners.push_back(a);
        corners.push_back(b);
    }
    const auto distance = [&p](const Line& l) { return (p - l.a) * l.n; };
    const Line* first = nullptr;
    const Line* second = nullptr;
    for (const auto& l : lines) {
        if (!first || std::abs(distance(l)) < std::abs(distance(*first))) {
            first = &l;
        }
    }
    for (const auto& l : lines) {
        if (first && std::abs((l.n % first->n).z) > 0.1 && (!second || std::abs(distance(l)) < std::abs(distance(*second)))) {
            second = &l;
        }
    }
    std::vector<std::pair<const Line*, double>> dims;
    for (const Line* l : {first, second}) {
        if (!l) {
            continue;
        }
        const double s = distance(*l);
        double across = 0;  // Breite der Fläche quer zur Kante, auf der Seite des Klicks
        for (const auto& c : corners) {
            const double t = (c - l->a) * l->n;
            if (t * s > 0 && std::abs(t) > std::abs(across)) {
                across = t;
            }
        }
        double step = grid;
        if (const double px = scale.along(l->n); grid > 0 && px > 0) {
            for (double g : {0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0}) {
                step = g;
                if (g * px >= 6) {
                    break;
                }
            }
        }
        double want = step > 0 ? std::round(s / step) * step : s;
        if (across != 0 && snaps(s - across / 2, l->n)) {
            want = across / 2;
        }
        // gleicher Randabstand wie eine Bohrung davor (weitere Klicks, 11.5): genau den, dann bindet ihn die Reihe
        for (const Sketcher::Constraint* other : sketch->Constraints.getValues()) {
            if (other->Type == Sketcher::Distance && other->Second == l->geo && other->First != point
                && snaps(std::abs(s) - other->getValue(), l->n)) {
                want = s < 0 ? -other->getValue() : other->getValue();
            }
        }
        if (std::abs(want) < 1e-9) {
            want = s;  // auf der Kante geklickt: so lassen, ein Maß 0 hält den Punkt nicht auf der Seite
        }
        dims.emplace_back(l, want);
    }
    // Punkt auf die gewünschten Abstände schieben: (p - a)·n = want je Kante, zwei Kanten = 2×2-Gleichungssystem
    if (dims.size() == 2) {
        const auto& [l1, w1] = dims[0];
        const auto& [l2, w2] = dims[1];
        const double r1 = w1 + l1->a * l1->n, r2 = w2 + l2->a * l2->n;
        const double det = l1->n.x * l2->n.y - l1->n.y * l2->n.x;
        p = Base::Vector3d((r1 * l2->n.y - r2 * l1->n.y) / det, (l1->n.x * r2 - l2->n.x * r1) / det, 0);
    }
    else if (dims.size() == 1) {
        p += dims[0].first->n * (dims[0].second - distance(*dims[0].first));
    }
    sketch->setGeometry(point, std::make_unique<Part::GeomPoint>(p).get());
    for (const auto& [l, value] : dims) {
        // gleicher Abstand zur selben Kante wie eine frühere Bohrung: an deren Maß binden, die Reihe bleibt zusammen
        int same = -1;
        const auto& existing = sketch->Constraints.getValues();
        for (size_t k = 0; k < existing.size() && same < 0; ++k) {
            const Sketcher::Constraint* other = existing[k];
            if (other->Type == Sketcher::Distance && other->Second == l->geo && other->First != point
                && std::abs(other->getValue() - std::abs(value)) < 1e-9) {
                same = static_cast<int>(k);
            }
        }
        auto c = std::make_unique<Sketcher::Constraint>();
        c->Type = Sketcher::Distance;
        c->First = point;
        c->FirstPos = Sketcher::PointPos::start;
        c->Second = l->geo;
        c->setValue(std::abs(value));
        const int index = sketch->addConstraint(std::move(c));
        if (same >= 0) {
            std::string name = sketch->Constraints.getValues()[same]->Name;
            if (name.empty()) {
                name = "Row" + std::to_string(same + 1);
                sketch->renameConstraint(same, name);
            }
            sketch->setExpression(sketch->Constraints.createPath(index),
                                  std::shared_ptr<App::Expression>(App::Expression::parse(sketch, "Constraints." + name)));
        }
    }
}

/// Maßstab der Ansicht an p (Skizze, 2D), in x und y der Skizze; leer ohne 3D-Ansicht
ViewScale viewScaleAt(Design::Body* body, Sketcher::SketchObject* sketch, const Base::Vector3d& p)
{
    auto gdoc = Gui::Application::Instance->getDocument(body->getDocument());
    auto view = gdoc ? dynamic_cast<Gui::View3DInventor*>(gdoc->getActiveView()) : nullptr;
    if (!view) {
        return {};
    }
    const Base::Placement toGlobal = Design::componentOf(body)->globalPlacement() * sketch->Placement.getValue();
    const auto screen = [&](double x, double y) {
        Base::Vector3d g;
        toGlobal.multVec(Base::Vector3d(x, y, 0), g);
        return view->getViewer()->getPointOnViewport(SbVec3f(float(g.x), float(g.y), float(g.z)));
    };
    // 10 mm statt 1 mm: der Bildschirm rundet auf ganze Pixel, weit herausgezoomt wäre 1 mm sonst 0 px
    const SbVec2s o = screen(p.x, p.y), x = screen(p.x + 10, p.y), y = screen(p.x, p.y + 10);
    return {(x[0] - o[0]) / 10.0, (x[1] - o[1]) / 10.0, (y[0] - o[0]) / 10.0, (y[1] - o[1]) / 10.0};
}

/// Phase 11.5: Solange der Dialog der eben angeklickten Bohrung offen ist, macht jeder weitere Klick auf dieselbe Fläche
/// (Ebene der Skizze) dort eine weitere Bohrung derselben Art: ein Punkt mehr in ihrer Skizze, gefangen und bemaßt wie
/// der erste. Gleicher Randabstand wie eine frühere Bohrung bindet das Maß an deren (eine Reihe). Abbrechen nimmt alle.
class MoreHoles: public Gui::SelectionObserver
{
public:
    static MoreHoles& instance()
    {
        static MoreHoles holes;
        return holes;
    }
    void start(Design::Body* body, Sketcher::SketchObject* sketch)
    {
        this->body = App::DocumentObjectT(body);
        this->sketch = App::DocumentObjectT(sketch);
        dialog = Gui::Control().activeDialog();
    }

private:
    void onSelectionChanged(const Gui::SelectionChanges& msg) override
    {
        if (!dialog || msg.Type != Gui::SelectionChanges::AddSelection) {
            return;
        }
        if (Gui::Control().activeDialog() != dialog) {
            dialog = nullptr;  // Dialog zu: fertig
            return;
        }
        auto b = freecad_cast<Design::Body*>(body.getObject());
        auto sk = freecad_cast<Sketcher::SketchObject*>(sketch.getObject());
        if (!b || !sk || msg.pObjectName != std::string(b->getNameInDocument())) {
            return;
        }
        const Base::Vector3d picked(msg.x, msg.y, msg.z);
        QTimer::singleShot(0, [this, picked] { add(picked); });
    }

    void add(const Base::Vector3d& picked)
    {
        auto b = freecad_cast<Design::Body*>(body.getObject());
        auto sk = freecad_cast<Sketcher::SketchObject*>(sketch.getObject());
        if (!b || !sk || Gui::Control().activeDialog() != dialog) {
            return;
        }
        Base::Vector3d p;
        (Design::componentOf(b)->globalPlacement() * sk->Placement.getValue()).inverse().multVec(picked, p);
        if (std::abs(p.z) > 1e-2) {
            return;  // andere Fläche des Körpers: kein Teil dieser Bohrung
        }
        p.z = 0;
        const Part::GeomPoint centre(p);
        const int point = sk->addGeometry(&centre);
        dimensionHolePoint(sk, point, p, viewScaleAt(b, sk, p));
        Gui::Selection().clearSelection();
        sk->getDocument()->recompute();
    }

    App::DocumentObjectT body, sketch;
    Gui::TaskView::TaskDialog* dialog = nullptr;  ///< nur vergleichen, nie benutzen
};

/// Bohrung auf einer ebenen Körperfläche wie in Fusion: eine verborgene Skizze auf der Fläche mit einem Punkt an der
/// Klickstelle (der Rand der Fläche ist projiziert), daraus die Bohrung. Der Punkt fängt und bekommt Maße zu den Kanten
/// (dimensionHolePoint). Liegt point nicht auf der Fläche (Auswahl per Skript ohne Klickpunkt), in ihrer Mitte. Alles
/// in der Transaktion der Bohrung: Abbrechen nimmt auch die Skizze zurück. Lage ändern = Maße in der Skizze ändern.
/// cornerOffset >= 0 (11.10, "in die Ecken"): statt des Klickpunkts vier Bohrungen in die Ecken der Fläche, so weit vom
/// Rand, genau (ohne Raster), ihre Randabstände als Reihe gebunden. setup stellt die Bohrung vor dem Dialog ein.
/// layout (11.10, Bohrmuster): legt die Punkte selbst an; bekommt die Skizze (Punkt 0 gibt es schon) und das Rechteck um
/// den Rand der Fläche (Skizzen-Koordinaten)
using HoleLayout = std::function<void(Sketcher::SketchObject*, const Base::BoundBox3d&)>;

void holeOnFace(Design::Body* body, std::string face, const Base::Vector3d& point, double cornerOffset = -1,
                const std::function<void(Design::Hole*)>& setup = {}, const HoleLayout& layout = {})
{
    const TopoDS_Shape shape = body->Shape.getShape().getSubShape(face.c_str(), true);
    if (shape.IsNull()) {
        return;
    }
    Base::Vector3d at;  // in Koordinaten der Komponente, wie die Formen
    Design::componentOf(body)->globalPlacement().inverse().multVec(point, at);
    BRepExtrema_DistShapeShape onFace(BRepBuilderAPI_MakeVertex(gp_Pnt(at.x, at.y, at.z)), shape);
    if (!onFace.IsDone() || onFace.Value() > 1e-2) {  // Klickpunkt aus Coin: float-genau
        GProp_GProps props;
        BRepGProp::SurfaceProperties(shape, props);
        at = Base::Vector3d(props.CentreOfMass().X(), props.CentreOfMass().Y(), props.CentreOfMass().Z());
    }
    App::Document* doc = body->getDocument();
    App::DocumentObject* support = body;
    stableRef(support, face);
    auto feature = static_cast<Design::Hole*>(addFeature(doc, "Design::Hole", "Hole", body));
    Sketcher::SketchObject* sketch = addSketch(support, face);
    doc->recompute();  // Lage der Skizze auf der Fläche
    sketch->addExternal(support, face.c_str(), /*defining*/ false);
    Base::Vector3d onSketch;
    sketch->Placement.getValue().inverse().multVec(at, onSketch);
    const Part::GeomPoint centre(Base::Vector3d(onSketch.x, onSketch.y, 0));
    sketch->addGeometry(&centre);
    if (sketch->getExternalGeometry().size() <= 2) {
        doc->recompute();  // Projektion des Rands
    }
    Base::Vector3d p(onSketch.x, onSketch.y, 0);
    // Rechteck um den Rand der Fläche (Linien und Kreise), für Ecken und Muster
    Base::BoundBox3d box;
    const auto& ext = sketch->getExternalGeometry();
    for (size_t i = 2; i < ext.size(); ++i) {
        if (auto seg = dynamic_cast<const Part::GeomLineSegment*>(ext[i])) {
            box.Add(seg->getStartPoint());
            box.Add(seg->getEndPoint());
        }
        else if (auto circle = dynamic_cast<const Part::GeomCircle*>(ext[i])) {
            const Base::Vector3d c = circle->getCenter();
            const double r = circle->getRadius();
            box.Add(Base::Vector3d(c.x - r, c.y - r, 0));
            box.Add(Base::Vector3d(c.x + r, c.y + r, 0));
        }
    }
    if (!box.IsValid()) {
        box.Add(p);
    }
    if (layout) {
        layout(sketch, box);
    }
    else if (cornerOffset < 0) {
        dimensionHolePoint(sketch, 0, p, viewScaleAt(body, sketch, p));
    }
    else {  // Ecken des Rands (Rechteck um die projizierten Kanten), nach innen versetzt
        const double o = cornerOffset;
        const Base::Vector3d corners[] = {Base::Vector3d(box.MinX + o, box.MinY + o, 0), Base::Vector3d(box.MaxX - o, box.MinY + o, 0),
                                          Base::Vector3d(box.MaxX - o, box.MaxY - o, 0), Base::Vector3d(box.MinX + o, box.MaxY - o, 0)};
        for (int k = 0; k < 4; ++k) {
            Base::Vector3d c = corners[k];
            const Part::GeomPoint at(c);
            const int index = k == 0 ? 0 : sketch->addGeometry(&at);
            if (k == 0) {
                sketch->setGeometry(0, &at);
            }
            dimensionHolePoint(sketch, index, c, {}, 0);
        }
    }
    sketch->Visibility.setValue(false);
    const auto items = Design::timeline(doc);  // Skizze vor die Bohrung, die sie braucht
    std::string error;
    Design::moveInTimeline(sketch, static_cast<int>(std::ranges::find(items, feature) - items.begin()), error);
    feature->Sketch.setValue(sketch);
    modifyBodies(feature, {body});
    if (setup) {
        setup(feature);
    }
    doc->recompute();
    startEditing(feature, false, nullptr);
    MoreHoles::instance().start(body, sketch);  // weitere Klicks: weitere Bohrungen
}

/// Hat die Skizze einzelne Punkte (die Mitten der Bohrungen)?
bool hasPoints(App::DocumentObject* sketch)
{
    auto feature = freecad_cast<Part::Feature*>(sketch);
    for (TopoDS_Iterator it(feature ? feature->Shape.getShape().getShape() : TopoDS_Shape()); it.More(); it.Next()) {
        if (it.Value().ShapeType() == TopAbs_VERTEX) {
            return true;
        }
    }
    return false;
}

void startHole(App::Document* doc)
{
    PlanePicker::stop();
    App::DocumentObject* sketch = nullptr;
    for (auto obj : Gui::Selection().getObjectsOfType(Sketcher::SketchObject::getClassTypeId())) {
        sketch = obj;
    }
    // Eine gewählte Körperfläche ohne Skizze: Bohrung dort, wo die Fläche angeklickt wurde (wie Fusion), nicht die
    // zuletzt erstellte Skizze irgendwo anders (die Bohrung landete sonst z. B. oben, obwohl die Seite gewählt war)
    auto selection = Gui::Selection().getSelectionEx();
    for (auto& sel : selection) {
        auto body = freecad_cast<Design::Body*>(sel.getObject());
        if (sketch || !body || sel.getSubNames().empty()) {
            continue;
        }
        if (!isPlanarFace(body, sel.getSubNames().front())) {
            toolHint(T("Hole"), T("Click a flat face of a body where the hole goes."));
            return;
        }
        const auto& points = sel.getPickedPoints();
        holeOnFace(body, sel.getSubNames().front(), points.empty() ? Base::Vector3d() : points.front());
        return;
    }
    if (!sketch) {  // sonst die zuletzt erstellte Skizze, wenn sie Punkte hat und noch keine Bohrung sie nutzt (sonst
                    // landete die nächste Bohrung per Klick auf der verborgenen Skizze der letzten)
        auto sketches = doc->getObjectsOfType(Sketcher::SketchObject::getClassTypeId());
        const auto used = [](App::DocumentObject* s) {
            return std::ranges::any_of(s->getInList(), [](auto o) { return o->template isDerivedFrom<Design::Hole>(); });
        };
        sketch = sketches.empty() || !hasPoints(sketches.back()) || used(sketches.back()) ? nullptr : sketches.back();
    }
    if (!sketch) {  // wie Fusion: auf einen Klick auf eine Fläche warten, dort entsteht die Bohrung
        PlanePicker::start(activeContainer(doc), [](App::DocumentObject* obj, const std::string& face, const Base::Vector3d& point) {
            if (auto body = freecad_cast<Design::Body*>(obj)) {
                holeOnFace(body, face, point);
            }
            else {
                toolHint(T("Hole"), T("Click a flat face of a body where the hole goes."));
            }
        }, false);
        toolHint(T("Hole"), T("Click a flat face of a body where the hole goes."));
        return;
    }
    Design::Body* target = bodyUnderSketch(sketch);
    if (!target) {
        toolHint(T("Hole"),
                                 T("Create a sketch on a face of a body and place points where the holes go."));
        return;
    }
    auto feature = static_cast<Design::Hole*>(addFeature(doc, "Design::Hole", "Hole", target));
    feature->Sketch.setValue(sketch);
    modifyBodies(feature, {target});
    doc->recompute();
    startEditing(feature, false, nullptr);
}

void startPattern(App::Document* doc)
{
    Design::Feature* source = nullptr;
    for (auto obj : Gui::Selection().getObjectsOfType(Design::Feature::getClassTypeId())) {
        Part::TopoShape tool;
        std::string error;
        if (static_cast<Design::Feature*>(obj)->makeTool(tool, error)) {
            source = static_cast<Design::Feature*>(obj);
        }
    }
    if (!source) {
        // Körper-Muster: Kopien der gewählten Bodies, je Quelle ein neuer Body (wie Mirror)
        const auto selected = selectedBodies();
        if (!selected.empty()) {
            auto feature = static_cast<Design::Pattern*>(addFeature(doc, "Design::Pattern", "Pattern", selected.front()));
            std::vector<App::DocumentObject*> sources, states, created;
            for (auto b : selected) {
                sources.push_back(b);
                states.push_back(Design::stateAtMarker(b));
                auto copy = static_cast<Design::Body*>(doc->addObject("Design::Body", "Body"));
                copy->Label.setValue(std::string(b->Label.getValue()) + " Pattern");
                copyLook(b, copy);  // die Kopie sieht aus wie das Original (war Standardgrau)
                Design::folder(Design::componentOf(b), "Bodies")->addObject(copy);
                copy->Tip.setValue(feature);
                created.push_back(copy);
            }
            feature->SourceBodies.setValues(sources);
            feature->SourceFeatures.setValues(states);
            feature->Bodies.setValues(created);
            feature->Operation.setValue(0L);
            doc->recompute();
            startEditing(feature, false, nullptr);
            return;
        }
        toolHint(T("Pattern"),
                                 T("Select bodies, or an Extrude, Revolve or Hole in the timeline first."));
        return;
    }
    std::vector<Design::Body*> bodies;
    for (auto b : source->Bodies.getValues()) {
        if (auto body = freecad_cast<Design::Body*>(b)) {
            bodies.push_back(body);
        }
    }
    auto feature = static_cast<Design::Pattern*>(addFeature(doc, "Design::Pattern", "Pattern", source));
    feature->Source.setValue(source);
    feature->Operation.setValue(source->op() == Design::Feature::Op::NewBody ? 1L : source->Operation.getValue());
    modifyBodies(feature, bodies);
    doc->recompute();
    startEditing(feature, false, nullptr);
}

/// Konstruktionsebene im Abstand zu einer Ebene oder ebenen Fläche
class TaskOffsetPlane: public Gui::TaskView::TaskDialog
{
public:
    /// d: Startabstand (neu 10 mm, Nachbearbeiten: der bisherige)
    explicit TaskOffsetPlane(App::DocumentObject* plane, double d = 10.0)
        : plane(plane)
    {
        auto w = new QWidget;
        w->setWindowTitle(T("Offset Plane"));
        auto form = new QFormLayout(w);
        auto distance = new Gui::QuantitySpinBox;
        distance->setUnit(Base::Unit::Length);
        distance->setRange(-1e7, 1e7);
        distance->setValue(Base::Quantity(d, Base::Unit::Length));
        form->addRow(T("Distance"), distance);
        addTaskBox(w, false);
        QObject::connect(distance, qOverload<double>(&Gui::QuantitySpinBox::valueChanged), [this](double d) {
            setOffset(d);
        });
        setOffset(d);
    }
    QDialogButtonBox::StandardButtons getStandardButtons() const override
    {
        return QDialogButtonBox::Ok | QDialogButtonBox::Cancel;
    }
    bool accept() override
    {
        plane->getDocument()->commitTransaction();
        return true;
    }
    bool reject() override
    {
        App::Document* doc = plane->getDocument();
        doc->abortTransaction();
        doc->recompute();
        return true;
    }

private:
    void setOffset(double d)
    {
        // nur den Abstand: die Verschiebung in der Ebene (mittig über der Fläche, styleDatum) bleibt
        auto offset = static_cast<App::PropertyPlacement*>(plane->getPropertyByName("AttachmentOffset"));
        const Base::Vector3d p = offset->getValue().getPosition();
        offset->setValue(Base::Placement(Base::Vector3d(p.x, p.y, d), Base::Rotation()));
        plane->getDocument()->recompute();
    }
    App::DocumentObject* plane;
};

/// Konstruktionselemente dezent statt FreeCAD-Gelb. Ebenen so groß wie der Körper, an dem sie hängen, und mittig über
/// den gewählten Elementen (Fläche, Punkte, …) statt am Ursprung der Fläche; halbtransparent nur Ebenen, Achsen und
/// Punkte deckend (sonst kaum zu sehen)
void styleDatum(App::DocumentObject* datum)
{
    auto length = freecad_cast<App::PropertyLength*>(datum->getPropertyByName("Length"));
    auto width = freecad_cast<App::PropertyLength*>(datum->getPropertyByName("Width"));
    auto resize = freecad_cast<App::PropertyEnumeration*>(datum->getPropertyByName("ResizeMode"));
    auto attach = datum->getExtensionByType<Part::AttachExtension>(true);
    const bool plane = length && width && resize && attach;  // Achsen haben keine Breite
    if (plane) {
        Base::BoundBox3d body, picked;
        const auto& objs = attach->AttachmentSupport.getValues();
        const auto& subs = attach->AttachmentSupport.getSubValues();
        for (size_t i = 0; i < objs.size() && i < subs.size(); ++i) {
            if (objs[i]->isDerivedFrom<Part::Feature>()) {  // Ursprungsebenen und -achsen sind unendlich
                const auto opts = Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform;
                body.Add(Part::Feature::getTopoShape(objs[i], opts).getBoundBox());
                if (!subs[i].empty()) {
                    picked.Add(Part::Feature::getTopoShape(objs[i], opts | Part::ShapeOption::NeedSubElement,
                                                           subs[i].c_str())
                                   .getBoundBox());
                }
            }
        }
        if (!body.IsValid()) {
            for (auto b : datum->getDocument()->getObjectsOfType(Design::Body::getClassTypeId())) {
                body.Add(static_cast<Design::Body*>(b)->Shape.getShape().getBoundBox());
            }
        }
        const double size = body.IsValid() ? std::max({body.LengthX(), body.LengthY(), body.LengthZ()}) * 1.2 : 60.0;
        resize->setValue("Manual");
        length->setValue(size);
        width->setValue(size);
        datum->recomputeFeature();
        if (picked.IsValid()) {  // Mitte der Auswahl in die Ebene projiziert, als Verschiebung in der Ebene
            Base::Vector3d c;
            static_cast<App::GeoFeature*>(datum)->Placement.getValue().inverse().multVec(picked.GetCenter(), c);
            const Base::Placement offset = attach->AttachmentOffset.getValue();
            attach->AttachmentOffset.setValue(offset * Base::Placement(Base::Vector3d(c.x, c.y, 0), Base::Rotation()));
        }
    }
    if (auto vp = freecad_cast<Gui::ViewProviderGeometryObject*>(Gui::Application::Instance->getViewProvider(datum))) {
        vp->ShapeAppearance.setDiffuseColor(0.45F, 0.62F, 1.0F);
        vp->Transparency.setValue(plane ? 80 : 0);
    }
}

/// Gewählte Elemente als Bezüge (Body-Elemente über den Timeline-Zustand)
void selectedRefs(std::vector<App::DocumentObject*>& objs, std::vector<std::string>& subs)
{
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        std::vector<std::string> names = sel.getSubNames();
        if (names.empty()) {
            names.emplace_back();
        }
        for (auto name : names) {
            App::DocumentObject* obj = sel.getObject();
            stableRef(obj, name);
            objs.push_back(obj);
            subs.push_back(name);
        }
    }
}

/// Konstruktionsebene, -achse oder -punkt aus der Auswahl; FreeCADs Attacher wählt die passende Befestigung
/// (drei Punkte, Fläche + Punkt, Kante + Punkt, Zylinderfläche, zwei Punkte, zwei Ebenen, Kreiskante, …)
void startConstruct(App::Document* doc, const char* type, const char* name, const char* hint)
{
    std::vector<App::DocumentObject*> objs;
    std::vector<std::string> subs;
    selectedRefs(objs, subs);
    if (objs.empty()) {
        toolHint(T(name), T(hint));
        return;
    }
    // Achse einer Zylinder- oder Kegelfläche über eine ihrer Kreiskanten (AxisOfCurvature, auch für Teilflächen
    // wie Rundungen); FreeCAD nähme sonst die Trägheitsachse, die es bei rotationssymmetrischen Flächen nicht gibt
    auto feature = freecad_cast<Part::Feature*>(objs.front());
    if (objs.size() == 1 && feature && std::strcmp(type, "PartDesign::Line") == 0 && subs[0].rfind("Face", 0) == 0) {
        const TopoDS_Shape face = feature->Shape.getShape().getSubShape(subs[0].c_str(), true);
        const auto kind = face.IsNull() ? GeomAbs_OtherSurface : BRepAdaptor_Surface(TopoDS::Face(face)).GetType();
        for (TopExp_Explorer e(face, TopAbs_EDGE); (kind == GeomAbs_Cylinder || kind == GeomAbs_Cone) && e.More(); e.Next()) {
            const std::string edge = elementName(feature->Shape.getShape().getShape(), e.Current());
            if (BRepAdaptor_Curve(TopoDS::Edge(e.Current())).GetType() == GeomAbs_Circle && !edge.empty()) {
                subs[0] = edge;
                break;
            }
        }
    }
    doc->openTransaction(name);
    App::DocumentObject* datum = doc->addObject(type, name);
    auto attach = datum ? datum->getExtensionByType<Part::AttachExtension>() : nullptr;
    if (!attach) {
        doc->abortTransaction();
        return;
    }
    attach->AttachmentSupport.setValues(objs, subs);
    attach->attacher().setReferences(attach->AttachmentSupport);
    Attacher::SuggestResult suggestion;
    attach->attacher().suggestMapModes(suggestion);
    if (suggestion.message != Attacher::SuggestResult::srOK) {
        doc->abortTransaction();
        toolHint(T(name),
                                 T("This selection does not define a %1. %2")
                                     .arg(T(name), T(hint)));
        return;
    }
    attach->MapMode.setValue(Attacher::AttachEngine::getModeName(suggestion.bestFitMode).c_str());
    Design::folder(Design::componentOf(objs.front()), "Construction")->addObject(datum);
    styleDatum(datum);
    doc->recompute();
    if (!datum->isValid()) {  // passender Modus, aber nicht berechenbar (z. B. Trägheitsachse einer Kugel): nichts Kaputtes anlegen
        doc->abortTransaction();
        toolHint(T(name),
                                 T("This selection does not define a %1. %2").arg(T(name), T(hint)));
        return;
    }
    doc->commitTransaction();
    Gui::Selection().clearSelection();
}

/// Ebene genau zwischen zwei parallelen Ebenen oder ebenen Flächen; bleibt in der Mitte, wenn sich eine verschiebt
/// (Design::Midplane rechnet ihre Lage aus beiden)
void startMidplane(App::Document* doc)
{
    std::vector<App::DocumentObject*> objs;
    std::vector<std::string> subs;
    selectedRefs(objs, subs);
    auto planeOf = [&](size_t i, gp_Pln& pln) {
        const Part::TopoShape s = Part::Feature::getTopoShape(objs[i], Part::ShapeOption::ResolveLink
                                                                       | Part::ShapeOption::Transform | Part::ShapeOption::NeedSubElement,
                                                               subs[i].empty() ? nullptr : subs[i].c_str());
        TopExp_Explorer face(s.getShape(), TopAbs_FACE);
        if (!face.More()) {
            return false;
        }
        BRepAdaptor_Surface surface(TopoDS::Face(face.Current()));
        if (surface.GetType() != GeomAbs_Plane) {
            return false;
        }
        pln = surface.Plane();
        return true;
    };
    gp_Pln a, b;
    if (objs.size() != 2 || !planeOf(0, a) || !planeOf(1, b) || !a.Axis().IsParallel(b.Axis(), 1e-6)) {
        toolHint(T("Midplane"),
                                 T("Select two parallel planes or planar faces."));
        return;
    }
    doc->openTransaction("Midplane");
    auto plane = static_cast<Design::Midplane*>(doc->addObject("Design::Midplane", "Midplane"));
    plane->Faces.setValues(objs, subs);
    Design::folder(Design::componentOf(objs.front()), "Construction")->addObject(plane);
    styleDatum(plane);
    doc->recompute();
    doc->commitTransaction();
    Gui::Selection().clearSelection();
}

/// Messen wie in Fusion: Werte der aktuellen Auswahl, live aktualisiert
class TaskMeasure: public Gui::TaskView::TaskDialog, public Gui::SelectionObserver
{
public:
    TaskMeasure()
    {
        auto w = new QWidget;
        w->setWindowTitle(T("Measure"));
        auto lay = new QVBoxLayout(w);
        result = new QLabel;
        result->setTextInteractionFlags(Qt::TextSelectableByMouse);
        result->setWordWrap(true);
        lay->addWidget(result);
        addTaskBox(w, false);
        update();
    }
    QDialogButtonBox::StandardButtons getStandardButtons() const override
    {
        return QDialogButtonBox::Close;
    }
    bool accept() override
    {
        return true;
    }
    bool reject() override
    {
        return true;
    }

private:
    void onSelectionChanged(const Gui::SelectionChanges& msg) override
    {
        if (msg.Type == Gui::SelectionChanges::AddSelection || msg.Type == Gui::SelectionChanges::RmvSelection
            || msg.Type == Gui::SelectionChanges::SetSelection || msg.Type == Gui::SelectionChanges::ClrSelection) {
            QTimer::singleShot(0, result, [this] { update(); });
        }
    }
    static QString length(double v)
    {
        return QString::fromStdString(Base::Quantity(v, Base::Unit::Length).getUserString());
    }
    void update()
    {
        std::vector<TopoDS_Shape> shapes;
        const Part::Feature* whole = nullptr;  // genau ein ganzer Körper gewählt: Masse anzeigen
        const auto selection = Gui::Selection().getSelectionEx();
        for (auto& sel : selection) {
            std::vector<std::string> names = sel.getSubNames();
            if (names.empty()) {
                names.emplace_back();
                if (selection.size() == 1) {
                    whole = freecad_cast<const Part::Feature*>(sel.getObject());
                }
            }
            for (const auto& name : names) {
                const Part::TopoShape s = Part::Feature::getTopoShape(
                    sel.getObject(), Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform
                                         | Part::ShapeOption::NeedSubElement,
                    name.empty() ? nullptr : name.c_str());
                if (!s.isNull()) {
                    shapes.push_back(s.getShape());
                }
            }
        }
        QStringList rows;
        auto row = [&rows](const QString& label, const QString& value) {
            rows << QStringLiteral("<tr><td style='color:gray; padding-right:12px'>%1</td><td style='white-space:nowrap'><b>%2</b></td></tr>")
                        .arg(label, value);
        };
        if (shapes.size() == 1) {
            const TopoDS_Shape& s = shapes.front();
            GProp_GProps p;
            switch (s.ShapeType()) {
                case TopAbs_VERTEX: {
                    const gp_Pnt v = BRep_Tool::Pnt(TopoDS::Vertex(s));
                    row(QStringLiteral("X"), length(v.X()));
                    row(QStringLiteral("Y"), length(v.Y()));
                    row(QStringLiteral("Z"), length(v.Z()));
                    break;
                }
                case TopAbs_EDGE: {
                    BRepGProp::LinearProperties(s, p);
                    row(T("Length"), length(p.Mass()));
                    BRepAdaptor_Curve curve(TopoDS::Edge(s));
                    if (curve.GetType() == GeomAbs_Circle) {
                        row(T("Radius"), length(curve.Circle().Radius()));
                        row(T("Diameter"), length(2 * curve.Circle().Radius()));
                    }
                    break;
                }
                case TopAbs_FACE: {
                    BRepGProp::SurfaceProperties(s, p);
                    row(T("Area"), QStringLiteral("%1 mm²").arg(p.Mass(), 0, 'f', 2));
                    BRepAdaptor_Surface surface(TopoDS::Face(s));
                    if (surface.GetType() == GeomAbs_Cylinder) {
                        row(T("Radius"), length(surface.Cylinder().Radius()));
                        row(T("Diameter"), length(2 * surface.Cylinder().Radius()));
                    }
                    break;
                }
                default: {
                    BRepGProp::VolumeProperties(s, p);
                    row(T("Volume"), QStringLiteral("%1 mm³").arg(p.Mass(), 0, 'f', 2));
                    if (const double kg = whole ? Design::mass(whole) : 0; kg > 0) {
                        row(T("Mass"), kg < 1 ? QStringLiteral("%1 g").arg(kg * 1000, 0, 'f', 1)
                                              : QStringLiteral("%1 kg").arg(kg, 0, 'f', 3));
                        // Anzeigename wie in der Auswahl des Aussehens-Panels statt des Kartennamens ("Steel-Generic")
                        QString name = whole->ShapeMaterial.getValue().getName();
                        for (const auto& m : Design::physicalMaterials()) {
                            if (whole->ShapeMaterial.getValue().getUUID() == QLatin1String(m.uuid)) {
                                name = QString::fromLatin1(m.name);
                            }
                        }
                        row(T("Material"), T(name.toStdString().c_str()));
                    }
                    const gp_Pnt c = p.CentreOfMass();
                    row(T("Center of mass"), QStringLiteral("%1, %2, %3").arg(length(c.X()), length(c.Y()), length(c.Z())));
                    GProp_GProps area;
                    BRepGProp::SurfaceProperties(s, area);
                    row(T("Area"), QStringLiteral("%1 mm²").arg(area.Mass(), 0, 'f', 2));
                    Bnd_Box box;
                    BRepBndLib::AddOptimal(s, box, false, false);  // ohne Toleranzzugabe: 80 × 40 statt 80,06 × 40,06
                    if (!box.IsVoid()) {
                        double x0, y0, z0, x1, y1, z1;
                        box.Get(x0, y0, z0, x1, y1, z1);
                        row(T("Size"), QStringLiteral("%1 × %2 × %3")
                                                        .arg(length(x1 - x0), length(y1 - y0), length(z1 - z0)));
                    }
                    break;
                }
            }
        }
        else if (shapes.size() == 2) {
            const Design::QuickMeasure m = Design::quickMeasure(shapes);
            if (m.distance >= 0) {
                row(T("Distance"), length(m.distance));
            }
            if (m.angle >= 0) {
                row(T("Angle"), QStringLiteral("%1°").arg(m.angle, 0, 'f', 2));
            }
        }
        result->setText(!rows.isEmpty() ? QStringLiteral("<table>%1</table>").arg(rows.join(QString()))
                        : shapes.size() > 2 ? T("Select one or two items: one shows its sizes, two their distance and angle.")
                                            : T("Select a point, edge, face or body. "
                                                "Select two to measure distance and angle."));
    }
    QLabel* result;
};

/// Phase 11.11 Bezüge, die sich selbst prüfen: alles, was nicht sicher zugeordnet ist (Design::referenceIssues), in
/// einer Liste. Je Zeile Zeigen (wählt den Schritt und die betroffenen Elemente), Bearbeiten (Dialog zum neu Wählen)
/// und bei Warnungen Sieht richtig aus (bestätigen). Leer: "Alle Bezüge sind sicher".
class TaskReferences: public Gui::TaskView::TaskDialog
{
public:
    explicit TaskReferences(App::Document* doc)
        : doc(doc)
    {
        box = new QWidget;
        box->setWindowTitle(T("Check References"));
        box->setObjectName(QStringLiteral("References"));
        new QVBoxLayout(box);
        addTaskBox(box, false);
        refresh();
    }
    QDialogButtonBox::StandardButtons getStandardButtons() const override
    {
        return QDialogButtonBox::Close;
    }
    bool accept() override
    {
        return true;
    }
    bool reject() override
    {
        return true;
    }

private:
    void refresh()
    {
        for (QWidget* w : box->findChildren<QWidget*>(QString(), Qt::FindDirectChildrenOnly)) {
            w->deleteLater();
        }
        auto lay = static_cast<QVBoxLayout*>(box->layout());
        const auto issues = Design::referenceIssues(doc);
        if (issues.empty()) {
            auto ok = new QLabel(T("All references are certain: every step finds the edges and faces it was made with."));
            ok->setWordWrap(true);
            lay->addWidget(ok);
            return;
        }
        for (const auto& issue : issues) {
            auto row = new QWidget;
            row->setObjectName(QStringLiteral("ReferenceIssue"));
            auto rowLay = new QVBoxLayout(row);
            rowLay->setContentsMargins(0, 4, 0, 8);
            QString text = issue.warning ? T(issue.text.c_str()) : T("Lost reference: %1").arg(QString::fromStdString(issue.element));
            auto label = new QLabel(QStringLiteral("<b>%1</b><br>%2").arg(QString::fromUtf8(issue.object->Label.getValue()).toHtmlEscaped(),
                                                                       text.toHtmlEscaped()));
            label->setWordWrap(true);
            rowLay->addWidget(label);
            auto buttons = new QHBoxLayout;
            const App::DocumentObjectT target(issue.object);
            const auto add = [&buttons](const QString& name, std::function<void()> run) {
                auto b = new QPushButton(name);
                b->setAutoDefault(false);
                QObject::connect(b, &QPushButton::clicked, b, [run] { QTimer::singleShot(0, run); });
                buttons->addWidget(b);
            };
            add(T("Show"), [target] {
                App::DocumentObject* o = target.getObject();
                if (!o) {
                    return;
                }
                Gui::Selection().clearSelection();
                Gui::Selection().addSelection(o->getDocument()->getName(), o->getNameInDocument());
                // betroffene Kanten/Flächen am Körper (Warnung "Kanten nach Lage wiedergefunden")
                auto elements = freecad_cast<App::PropertyStringList*>(o->getPropertyByName("ErrorElements"));
                auto bodies = freecad_cast<App::PropertyLinkList*>(o->getPropertyByName("Bodies"));
                if (elements && bodies && bodies->getSize()) {
                    App::DocumentObject* body = bodies->getValues().front();
                    for (const auto& e : elements->getValues()) {
                        Gui::Selection().addSelection(o->getDocument()->getName(), body->getNameInDocument(), e.c_str());
                    }
                }
            });
            add(T("Edit"), [target] {
                App::DocumentObject* o = target.getObject();
                if (!o) {
                    return;
                }
                Gui::Control().closeDialog();  // ein Dialog zur Zeit: erst die Liste zu, dann der Schritt
                QTimer::singleShot(0, [target] {
                    if (App::DocumentObject* again = target.getObject()) {
                        auto gdoc = Gui::Application::Instance->getDocument(again->getDocument());
                        gdoc->setEdit(gdoc->getViewProvider(again));
                    }
                });
            });
            if (issue.warning) {
                add(T("Looks Right"), [this, target] {
                    App::DocumentObject* o = target.getObject();
                    auto warning = o ? freecad_cast<App::PropertyString*>(o->getPropertyByName("Warning")) : nullptr;
                    if (!warning) {
                        return;
                    }
                    doc->openTransaction("Confirm");
                    warning->setValue("");
                    doc->commitTransaction();
                    refresh();
                });
            }
            buttons->addStretch(1);
            rowLay->addLayout(buttons);
            lay->addWidget(row);
        }
    }

    App::Document* doc;
    QWidget* box = nullptr;
};

void startCheckReferences(App::Document* doc)
{
    Gui::Control().showDialog(new TaskReferences(doc));
}

/// Phase 11.9: Foto wählen, Breite des Teils angeben, Skizze daraus (DesignGui::photoToSketch)
void startPhotoToSketch(App::Document*)
{
    const QString file = QFileDialog::getOpenFileName(Gui::getMainWindow(), T("Photo to Sketch"), QString(),
                                                      T("Images (*.png *.jpg *.jpeg *.bmp *.webp)"));
    if (file.isEmpty()) {
        return;
    }
    askAndTrace(file);
}

/// Skizze für Python: App.getDocument('…').getObject('…')
std::string pySketch(const Sketcher::SketchObject* sketch)
{
    return "App.getDocument('" + std::string(sketch->getDocument()->getName()) + "').getObject('"
        + sketch->getNameInDocument() + "')";
}

/// B8 Bahnkurve: in der Strichmännchen-Skizze die Kurbel einmal herumdrehen; der Weg der gewählten Punkte (sonst aller
/// beweglichen Drehpunkte) kommt als Hilfskurve in die Skizze (DesignLinkage.trace)
class TracePathCommand: public DesignCommand
{
public:
    TracePathCommand()
        : DesignCommand("Design_TracePath", "Trace Path",
                        "Trace Path: turn the crank of a linkage sketch once and draw the path of the selected points",
                        "Design_TracePath", "", [](App::Document*) { trace(); })
    {}

protected:
    bool isActive() override
    {
        return editedSketch() != nullptr;
    }

private:
    static void trace()
    {
        Sketcher::SketchObject* sketch = editedSketch();
        if (!sketch) {
            return;
        }
        std::string picked = "[";
        for (const auto& sel : Gui::Selection().getSelectionEx(sketch->getDocument()->getName())) {
            if (sel.getObject() == sketch) {
                for (const auto& sub : sel.getSubNames()) {
                    if (sub.rfind("Vertex", 0) == 0) {
                        picked += "'" + sub + "',";
                    }
                }
            }
        }
        App::Document* doc = sketch->getDocument();
        const bool own = !doc->hasPendingTransaction();
        if (own) {
            doc->openTransaction("Trace Path");
        }
        const QJsonValue r = versionsCall("__import__('DesignLinkage').trace(" + pySketch(sketch) + ", " + picked
                                              + "], __import__('DesignSheet').german())",
                                          T("Trace Path"));
        if (own) {
            r.isObject() ? doc->commitTransaction() : doc->abortTransaction();
        }
        if (r.isObject()) {
            toolHint(T("Trace Path"), r.toObject().value(QStringLiteral("full")).toBool()
                                          ? T("The crank turns all the way round. The new construction curve shows the path.")
                                          : T("The crank turns only part of the way, then the links pull straight. The "
                                              "curve shows how far it gets."));
        }
    }
};

/// B8 Gestänge bauen: aus der Strichmännchen-Skizze Stäbe in Lagen, Bolzen mit Kappe und Joints (DesignLinkage.build).
/// Jede Änderung im Panel baut neu (Transaktion zurück, neu bauen); OK behält das Gestänge, Abbrechen nimmt es zurück
class TaskBuildLinkage: public Gui::TaskView::TaskDialog
{
public:
    explicit TaskBuildLinkage(Sketcher::SketchObject* sketch)
        : sketch(sketch)
    {
        auto w = new QWidget;
        w->setWindowTitle(T("Build Linkage"));
        auto form = new QFormLayout(w);
        const auto field = [&](const QString& label, double value, double lowest) {
            auto box = new Gui::QuantitySpinBox;
            box->setUnit(Base::Unit::Length);
            box->setRange(lowest, 1000);
            box->setValue(Base::Quantity(value, Base::Unit::Length));
            form->addRow(label, box);
            QObject::connect(box, qOverload<double>(&Gui::QuantitySpinBox::valueChanged), [this] { build(); });
            return box;
        };
        width = field(T("Width"), 8, 1);
        thickness = field(T("Thickness"), 3, 0.2);
        pin = field(T("Pin diameter"), 3, 0.5);
        clearance = field(T("Clearance"),  // wie das Scharnier: Spiel „locker“ aus dem Druckertest
                          App::GetApplication()
                              .GetParameterGroupByPath("User parameter:BaseApp/Preferences/MyCAD")
                              ->GetFloat("PrintFitLoose", 0.3),
                          0);
        addTaskBox(w, false);
        build();
    }
    QDialogButtonBox::StandardButtons getStandardButtons() const override
    {
        return QDialogButtonBox::Ok | QDialogButtonBox::Cancel;
    }
    bool accept() override
    {
        sketch->getDocument()->commitTransaction();
        return true;
    }
    bool reject() override
    {
        App::Document* doc = sketch->getDocument();
        doc->abortTransaction();
        doc->recompute();
        return true;
    }

private:
    void build()
    {
        App::Document* doc = sketch->getDocument();
        if (doc->hasPendingTransaction()) {
            doc->abortTransaction();
        }
        doc->openTransaction("Build Linkage");
        const auto mm = [](const Gui::QuantitySpinBox* box) { return QString::number(box->rawValue(), 'g', 17).toStdString(); };
        versionsCall("__import__('DesignLinkage').build(" + pySketch(sketch) + ", " + mm(width) + ", " + mm(thickness)
                         + ", " + mm(pin) + ", " + mm(clearance) + ", __import__('DesignSheet').german())",
                     T("Build Linkage"));
    }
    Sketcher::SketchObject* sketch;
    Gui::QuantitySpinBox *width, *thickness, *pin, *clearance;
};

void startBuildLinkage(App::Document* doc)
{
    std::vector<App::DocumentObject*> picked = Gui::Selection().getObjectsOfType(
        Sketcher::SketchObject::getClassTypeId(), doc->getName());
    if (picked.empty()) {
        toolHint(T("Build Linkage"), T("Select the sketch with the links first. Lines are links, where they meet are "
                                       "pivots; draw the frame between two fixed points."));
        return;
    }
    Gui::Control().showDialog(new TaskBuildLinkage(static_cast<Sketcher::SketchObject*>(picked.front())));
}

/// A2 Hält das? Last eintippen ("5 kg"), Richtung wählen, die Fläche anklicken, auf die sie wirkt, und die Flächen, an
/// denen das Teil gehalten wird (Schraublöcher als Vorschlag). Der Körper zeigt sich als Ampel nach Sicherheit, dazu ein
/// Satz statt MPa. Gerechnet wird nur, wenn sich Flächen oder Richtung ändern (die Größe der Last skaliert linear).
/// OK behält den Lastfall am Körper (Druckrichtung vorschlagen bezieht ihn ein), Abbrechen nicht.
class TaskHold: public Gui::TaskView::TaskDialog, public Gui::SelectionObserver
{
public:
    TaskHold(Design::Body* body, const std::string& face)
        : body(body)
        , c(Design::holdCase(body))
    {
        if (!face.empty() && c.load.empty()) {
            c.load = {face};
        }
        if (c.amount.empty()) {
            c.amount = "1 kg";
        }
        printWasOn = DesignGui::printView();
        if (printWasOn) {
            DesignGui::setPrintView(false);  // zwei Färbungen übereinander läse niemand
        }
        auto w = new QWidget;
        w->setWindowTitle(T("Will It Hold?"));
        auto form = new QFormLayout(w);
        amount = new QLineEdit(QString::fromStdString(c.amount));
        amount->setObjectName(QStringLiteral("HoldAmount"));
        amount->setPlaceholderText(T("e.g. 5 kg or 50 N"));
        QObject::connect(amount, &QLineEdit::textChanged, amount, [this](const QString& t) {
            c.amount = t.toStdString();
            refresh();
        });
        form->addRow(T("Load"), amount);
        form->addRow(T("Direction"), Gui::Shell::segmented({T("Down"), T("Push"), T("Pull")}, c.direction, [this](int i) {
                         c.direction = i;
                         solve();
                     }));
        const auto pickRow = [&](const QString& label, const char* name, const QString& spoken, int which, QLabel*& count) {
            auto row = new QHBoxLayout;
            count = new QLabel;
            row->addWidget(count, 1);
            auto choose = new QPushButton(T("Choose"));
            choose->setObjectName(QString::fromLatin1(name));
            choose->setAccessibleName(spoken);  // zwei Knöpfe „Wählen“: der Screenreader sagt, wofür
            choose->setCheckable(true);
            choose->setAutoDefault(false);
            QObject::connect(choose, &QPushButton::clicked, choose, [this, which](bool on) { setMode(on ? which : 0); });
            row->addWidget(choose);
            form->addRow(label, row);
            return choose;
        };
        pickLoad = pickRow(T("Load on"), "HoldPickLoad", T("Choose load faces"), 1, loadCount);
        pickHeld = pickRow(T("Held at"), "HoldPickHeld", T("Choose held faces"), 2, heldCount);
        auto holes = new QPushButton(T("Use Screw Holes"));
        holes->setObjectName(QStringLiteral("HoldScrewHoles"));
        holes->setAutoDefault(false);
        holes->setToolTip(T("Hold the part at all its screw holes"));
        QObject::connect(holes, &QPushButton::clicked, holes, [this] {
            for (const auto& h : Design::holdScrewHoles(this->body->Shape.getShape())) {
                if (std::ranges::find(c.fixed, h) == c.fixed.end()) {
                    c.fixed.push_back(h);
                }
            }
            solve();
        });
        form->addRow(QString(), holes);
        verdict = new QLabel;
        verdict->setObjectName(QStringLiteral("HoldVerdict"));
        verdict->setWordWrap(true);
        QFont big = Gui::Shell::textFont(Gui::Shell::Text::Headline);
        big.setFeature(QFont::Tag("tnum"), 1);  // Tabellenziffern: die Zahl ändert sich beim Tippen der Last (T-5)
        verdict->setFont(big);
        form->addRow(verdict);
        detail = new QLabel;
        detail->setObjectName(QStringLiteral("HoldDetail"));
        detail->setWordWrap(true);
        form->addRow(detail);
        turn = new QPushButton(T("Print That Way"));
        turn->setObjectName(QStringLiteral("HoldTurn"));
        turn->setAutoDefault(false);
        QObject::connect(turn, &QPushButton::clicked, turn, [this] {
            App::Document* doc = this->body->getDocument();
            doc->openTransaction("Print Direction");
            Design::setPrintUp(doc, better);
            doc->recompute();  // Tropfenformen und Fasen folgen der Druckrichtung
            doc->commitTransaction();
            refresh();
        });
        form->addRow(turn);
        note = new QLabel;
        note->setObjectName(QStringLiteral("Secondary"));  // Farbe aus dem Stylesheet der App (ein eigenes nähme die Schrift)
        note->setWordWrap(true);
        Gui::Shell::setTextStyle(note, Gui::Shell::Text::Caption);
        form->addRow(note);
        addTaskBox(w, false);
        // Rückgängig kann den Körper samt Flächen wegnehmen: dann schließen wie Abbrechen (OK schrieb sonst in den
        // gelöschten Körper, SIGSEGV, GUI-Fuzz 10.12. Seed 22)
        setAutoCloseOnTransactionChange(true);
        setMode(c.load.empty() ? 1 : c.fixed.empty() ? 2 : 0);
        solve();
    }
    ~TaskHold() override
    {
        DesignGui::showHold(nullptr, {});
        if (printWasOn) {
            // erst nach dem Löschen: die Druckansicht zeigt „Preparing …“ und verarbeitet dafür Ereignisse, mitten im
            // verzögerten Löschen dieses Panels löschte das seine Widgets schon, ~TaskDialog dann noch einmal (SIGSEGV,
            // GUI-Fuzz 08.12.: Hält das? bei an Druckansicht, Rückgängig, Esc)
            QTimer::singleShot(0, [] { DesignGui::setPrintView(true); });
        }
    }
    QDialogButtonBox::StandardButtons getStandardButtons() const override
    {
        return QDialogButtonBox::Ok | QDialogButtonBox::Cancel;
    }
    bool accept() override
    {
        App::Document* doc = body->getDocument();
        doc->openTransaction("Will It Hold?");
        Design::setHoldCase(body, c);
        doc->commitTransaction();
        return true;
    }
    bool reject() override
    {
        return true;
    }

private:
    void setMode(int which)
    {
        mode = which;
        pickLoad->setChecked(mode == 1);
        pickHeld->setChecked(mode == 2);
        refresh();
    }
    void onSelectionChanged(const Gui::SelectionChanges& msg) override
    {
        if (msg.Type != Gui::SelectionChanges::AddSelection || !mode) {
            return;
        }
        // ein Klick in die Ansicht kommt als Pfad über die Komponente: das angeklickte Objekt und sein Element
        const std::string face = msg.Object.getOldElementName();
        if (msg.Object.getSubObject() != body || face.rfind("Face", 0) != 0) {
            return;
        }
        QTimer::singleShot(0, verdict, [this, face] {
            auto& list = mode == 1 ? c.load : c.fixed;
            if (const auto it = std::ranges::find(list, face); it != list.end()) {
                list.erase(it);  // noch einmal klicken nimmt sie wieder weg
            }
            else {
                list.push_back(face);
            }
            if (mode == 1 && !c.load.empty() && c.fixed.empty()) {
                setMode(2);  // weiter: wo wird es gehalten?
            }
            Gui::Selection().clearSelection();
            solve();
        });
    }
    Base::Vector3d toBody(const Base::Vector3d& world) const
    {
        Base::Vector3d v;
        Design::componentOf(body)->globalPlacement().getRotation().inverse().multVec(world, v);
        return v;
    }
    void solve()
    {
        solved = false;
        if (!c.load.empty() && !c.fixed.empty()) {
            Gui::Shell::BusyScope busy(T("Calculating …"));
            result = Design::holdCheck(body, c);
            solved = true;
        }
        refresh();
    }
    std::vector<Base::Vector3f> triangles(const std::vector<std::string>& faces) const
    {
        Part::TopoShape shape = body->Shape.getShape();
        shape.setPlacement(Base::Placement());
        std::vector<Base::Vector3f> out;
        for (const auto& name : faces) {
            const Part::TopoShape face = shape.getSubTopoShape(name.c_str(), true);
            std::vector<Base::Vector3d> points;
            std::vector<Data::ComplexGeoData::Facet> facets;
            if (!face.isNull()) {
                face.getFaces(points, facets, 0.05);
            }
            for (const auto& f : facets) {
                for (const auto i : {f.I1, f.I2, f.I3}) {
                    out.emplace_back(float(points[i].x), float(points[i].y), float(points[i].z));
                }
            }
        }
        return out;
    }
    void refresh()
    {
        const auto count = [](size_t n) { return n == 1 ? T("1 face") : T("%1 faces").arg(n); };
        loadCount->setText(c.load.empty() ? T("none") : count(c.load.size()));
        heldCount->setText(c.fixed.empty() ? T("none") : count(c.fixed.size()));
        const Design::HoldMaterial m = Design::holdMaterial();
        note->setText(T("Estimate for %1 with %2 % infill and full walls (Settings › 3D Printing). Not a proof: try the "
                        "part before it carries anything that matters.")
                          .arg(QString::fromStdString(App::GetApplication()
                                                          .GetParameterGroupByPath("User parameter:BaseApp/Preferences/MyCAD")
                                                          ->GetASCII("EstimateMaterial", "PLA")))
                          .arg(std::lround(m.infill * 100)));
        turn->hide();
        detail->clear();
        DesignGui::HoldView view;
        view.held = triangles(c.fixed);
        Part::TopoShape shape = body->Shape.getShape();
        shape.setPlacement(Base::Placement());
        const double diagonal = std::max(1.0, shape.getBoundBox().CalcDiagonalLength());
        const double force = Design::holdForce(c.amount);
        // Pfeil auf die Mitte der Lastflächen: drückt hin (nach unten, in die Fläche), zieht weg (aus ihr heraus)
        if (!c.load.empty()) {
            GProp_GProps props;
            for (const auto& name : c.load) {
                const Part::TopoShape face = shape.getSubTopoShape(name.c_str(), true);
                if (!face.isNull()) {
                    GProp_GProps one;
                    BRepGProp::SurfaceProperties(face.getShape(), one);
                    props.Add(one);
                }
            }
            const gp_Pnt mid = props.CentreOfMass();
            const Base::Vector3d at(mid.X(), mid.Y(), mid.Z()), dir = Design::holdDirection(body, c) * (0.3 * diagonal);
            view.arrows.emplace_back(c.direction == 2 ? at : at - dir, c.direction == 2 ? at + dir : at);
        }
        if (c.load.empty()) {
            verdict->setText(T("Click the face the load acts on."));
        }
        else if (c.fixed.empty()) {
            verdict->setText(T("Click the faces where the part is held: screwed, glued or clamped."));
        }
        else if (!solved || !result.error.empty()) {
            verdict->setText(solved ? T(result.error.c_str()) : QString());
        }
        else if (force <= 0) {
            verdict->setText(T("Type the load, for example 5 kg or 50 N."));
        }
        else {
            const Base::Vector3d up = toBody(Design::printUp(body->getDocument()));
            Base::Vector3d where;
            bool across = false;
            const double safety = Design::holdSafety(result, up, force, &where, &across);
            Design::holdColors(result, up, force, view.holds, view.tight, view.breaks);
            const QString times = safety >= 10 ? QStringLiteral("10") : QLocale().toString(safety, 'f', 1);
            verdict->setText(safety >= 10  ? T("✓ Holds: more than 10× safety")
                             : safety >= 2 ? T("✓ Holds: %1× safety").arg(times)
                             : safety >= 1 ? T("≈ Tight: %1× safety").arg(times)
                                           : T("⚠ Probably breaks: %1× safety").arg(times));
            QStringList lines;
            if (safety < 2) {
                view.marked = true;
                view.weakest = where;
                view.size = 0.03 * diagonal;
                lines << (across ? T("At the red dot the load pulls the layers apart: across its layers a print holds only "
                                     "%1 % of its strength.")
                                       .arg(std::lround(m.across * 100))
                                 : T("The red dot carries the most."));
                // dieselbe Rechnung, andere Lage auf dem Bett: hält es liegend oder stehend besser?
                double best = safety;
                for (const auto& [x, y, z] : {std::tuple {0, 0, 1}, {0, 0, -1}, {1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}}) {
                    const Base::Vector3d candidate(x, y, z);
                    if (const double s = Design::holdSafety(result, toBody(candidate), force); s > best * 1.25 && s > best + 0.2) {
                        best = s;
                        better = candidate;
                    }
                }
                if (best > safety) {
                    lines << T("Lying differently on the bed it holds %1×.").arg(QLocale().toString(std::min(best, 10.0), 'f', 1));
                    turn->show();
                }
            }
            if (const double sag = result.sag * force; sag >= 0.05) {
                lines << T("It gives about %1 mm under the load.").arg(QLocale().toString(sag, 'f', sag < 1 ? 2 : 1));
            }
            if (!result.converged) {
                lines << T("The estimate did not settle: hold the part at more faces.");
            }
            detail->setText(lines.join(QLatin1Char(' ')));
        }
        DesignGui::showHold(body, view);
    }

    Design::Body* body;
    Design::HoldCase c;
    Design::HoldResult result;
    bool solved = false, printWasOn = false;
    int mode = 0;  ///< 0 nichts, 1 Lastfläche wählen, 2 feste Flächen wählen
    Base::Vector3d better;
    QLineEdit* amount;
    QPushButton *pickLoad, *pickHeld, *turn;
    QLabel *loadCount, *heldCount, *verdict, *detail, *note;
};

void startHold(App::Document* doc)
{
    Design::Body* body = nullptr;
    std::string face;
    for (auto& sel : Gui::Selection().getSelectionEx(doc->getName())) {
        if (auto b = freecad_cast<Design::Body*>(sel.getObject()); b && !body) {
            body = b;
            for (const auto& sub : sel.getSubNames()) {
                if (sub.rfind("Face", 0) == 0 && face.empty()) {
                    face = sub;
                }
            }
        }
    }
    if (!body) {
        std::vector<Design::Body*> visible;
        for (auto obj : doc->getObjectsOfType(Design::Body::getClassTypeId())) {
            auto b = static_cast<Design::Body*>(obj);
            if (b->Visibility.getValue() && !b->Shape.getShape().isNull()) {
                visible.push_back(b);
            }
        }
        if (visible.size() != 1) {
            toolHint(T("Will It Hold?"), T("Click the face the load acts on first."));
            return;
        }
        body = visible.front();
    }
    Gui::Selection().clearSelection();
    Gui::Control().showDialog(new TaskHold(body, face));
}

/// B11 Stempel: einen gespeicherten Stempel wählen, dann die ebene Fläche anklicken, auf die er kommt (DesignStamp).
/// Speichern: Rechtsklick auf eine Gruppe in der Timeline
void startStamp(App::Document* doc)
{
    const auto text = [](const QString& s) { return "bytes.fromhex('" + s.toUtf8().toHex().toStdString() + "').decode()"; };
    const QJsonArray list = versionsCall("[s[1] for s in __import__('DesignStamp').stamps("
                                             + text(Gui::Shell::projectsFolder() + QStringLiteral("/Stamps")) + ")]",
                                         T("Stamp")).toArray();
    if (list.isEmpty()) {
        toolHint(T("Stamp"), T("No stamps yet. Group steps in the timeline, right-click the group and choose Save as Stamp."));
        return;
    }
    QMenu menu;
    for (const QJsonValue& v : list) {
        menu.addAction(QFileInfo(v.toString()).completeBaseName())->setData(v.toString());
    }
    const QAction* chosen = menu.exec(QCursor::pos());
    if (!chosen) {
        return;
    }
    const QString path = chosen->data().toString();
    PlanePicker::start(activeContainer(doc), [path, text](App::DocumentObject* obj, const std::string& face, const Base::Vector3d& at) {
        auto body = freecad_cast<Design::Body*>(obj);
        if (!body) {
            toolHint(T("Stamp"), T("Click a flat face of a body where the stamp goes."));
            return;
        }
        App::Document* d = body->getDocument();
        const std::string pyDoc = "App.getDocument('" + std::string(d->getName()) + "')";
        d->openTransaction("Stamp");
        const QJsonValue made = versionsCall(
            "[o.Name for o in __import__('DesignStamp').insert(" + pyDoc + ", " + text(path) + ", " + pyDoc + ".getObject('"
                + body->getNameInDocument() + "'), '" + face + "', App.Vector("
                + QStringLiteral("%1, %2, %3").arg(at.x, 0, 'g', 17).arg(at.y, 0, 'g', 17).arg(at.z, 0, 'g', 17).toStdString()
                + "), __import__('DesignSheet').german())]",
            T("Stamp"));
        made.isArray() ? d->commitTransaction() : d->abortTransaction();
    }, false);
    toolHint(T("Stamp"), T("Click a flat face of a body where the stamp goes."));
}

/// C13 Handy als Kamera und AR-Fenster: QR-Code zur kleinen Seite im eigenen Netz (DesignPhone). Fotos vom Handy gehen
/// direkt in Foto zu Skizze, „Auf den Tisch stellen“ holt das Design, wie es gerade ist. Der Server läuft, solange das
/// Fenster offen ist
void connectPhone(App::Document* doc)
{
    static QPointer<QDialog> open;
    if (open) {
        open->raise();
        open->activateWindow();
        return;
    }
    const QString url = versionsCall("__import__('DesignPhone').start(App.getDocument('" + std::string(doc->getName())
                                         + "'), __import__('DesignSheet').german())", T("Connect Phone")).toString();
    if (url.isEmpty()) {
        return;
    }
    const QJsonArray rows = versionsCall("__import__('DesignPhone').qr_rows('" + url.toStdString() + "')",
                                         T("Connect Phone")).toArray();
    const int n = int(rows.size()), scale = 7, quiet = 4;  // Ruhezone 4 Module, dunkel auf hell wie verlangt
    QImage code((n + 2 * quiet) * scale, (n + 2 * quiet) * scale, QImage::Format_RGB32);
    code.fill(Qt::white);
    {
        QPainter p(&code);
        for (int y = 0; y < n; ++y) {
            const QString row = rows[y].toString();
            for (int x = 0; x < row.size(); ++x) {
                if (row[x] == QLatin1Char('1')) {
                    p.fillRect((x + quiet) * scale, (y + quiet) * scale, scale, scale, Qt::black);
                }
            }
        }
    }
    auto dlg = new QDialog(Gui::getMainWindow());
    open = dlg;
    dlg->setAttribute(Qt::WA_DeleteOnClose);
    dlg->setObjectName(QStringLiteral("ConnectPhone"));
    dlg->setWindowTitle(T("Connect Phone"));
    auto lay = new QVBoxLayout(dlg);
    lay->setContentsMargins(24, 20, 24, 20);
    lay->setSpacing(12);
    auto intro = new QLabel(T("Scan the code with the phone's camera. Phone and computer need to be in the same Wi-Fi."));
    intro->setWordWrap(true);
    lay->addWidget(intro);
    auto picture = new QLabel;
    picture->setPixmap(QPixmap::fromImage(code));
    picture->setAlignment(Qt::AlignCenter);
    picture->setAccessibleName(T("QR code for the phone"));
    lay->addWidget(picture);
    auto link = new QLabel(url);  // zum Abtippen, falls die Kamera den Code nicht liest
    link->setObjectName(QStringLiteral("phoneUrl"));
    link->setAlignment(Qt::AlignCenter);
    link->setTextInteractionFlags(Qt::TextSelectableByMouse);
    lay->addWidget(link);
    auto status = new QLabel(T("Waiting for the phone …"));
    status->setObjectName(QStringLiteral("phoneStatus"));
    status->setWordWrap(true);
    lay->addWidget(status);
    auto help = new QLabel(T("On the phone, Take Photo sends a photo straight into Photo to Sketch, Place on the Table "
                             "shows the design at 1:1 in AR. The connection ends when you close this window."));
    help->setWordWrap(true);
    lay->addWidget(help);
    auto buttons = new QDialogButtonBox;
    buttons->addButton(T("Disconnect"), QDialogButtonBox::RejectRole);
    QObject::connect(buttons, &QDialogButtonBox::rejected, dlg, &QDialog::reject);
    lay->addWidget(buttons);
    QObject::connect(dlg, &QDialog::finished, [] { versionsCall("__import__('DesignPhone').stop()", T("Connect Phone")); });
    auto timer = new QTimer(dlg);
    auto visits = std::make_shared<int>(0);
    auto busy = std::make_shared<bool>(false);
    QObject::connect(timer, &QTimer::timeout, dlg, [status, visits, busy] {
        if (*busy) {  // Foto zu Skizze fragt gerade nach dem Maßstab
            return;
        }
        const QJsonObject r = versionsCall("__import__('DesignPhone').poll()", T("Connect Phone")).toObject();
        if (r[QStringLiteral("visits")].toInt() > *visits) {
            *visits = r[QStringLiteral("visits")].toInt();
            status->setText(T("Phone connected. Take a photo or place the design on the table."));
        }
        for (const QJsonValue& photo : r[QStringLiteral("photos")].toArray()) {
            *busy = true;
            Gui::getMainWindow()->activateWindow();
            const bool traced = askAndTrace(photo.toString()) != nullptr;
            status->setText(traced ? T("Photo received and traced into a sketch.") : T("Photo received, not traced."));
            *busy = false;
        }
    });
    timer->start(300);
    dlg->show();
}

/// Material per Ziehen: Kugel oder Chip ziehen, auf einem Körper in der Ansicht loslassen
constexpr const char* MaterialMime = "application/x-mycad-material";

class MaterialDrag: public QObject
{
public:
    MaterialDrag(QAbstractButton* button, std::function<int()> index)
        : QObject(button)
        , index(std::move(index))
    {
        button->installEventFilter(this);
    }

protected:
    bool eventFilter(QObject* obj, QEvent* event) override
    {
        auto button = static_cast<QAbstractButton*>(obj);
        if (event->type() == QEvent::MouseButtonPress) {
            start = static_cast<QMouseEvent*>(event)->position().toPoint();
        }
        else if (event->type() == QEvent::MouseMove && (static_cast<QMouseEvent*>(event)->buttons() & Qt::LeftButton)
                 && (static_cast<QMouseEvent*>(event)->position().toPoint() - start).manhattanLength()
                     >= QApplication::startDragDistance()) {
            auto mime = new QMimeData;
            mime->setData(QLatin1String(MaterialMime), QByteArray::number(index()));
            auto drag = new QDrag(button);
            drag->setMimeData(mime);
            drag->setPixmap(Gui::Shell::materialPreview(index(), 40, button->devicePixelRatioF()));
            drag->setHotSpot(QPoint(20, 20));
            button->setDown(false);
            drag->exec(Qt::CopyAction);
            return true;
        }
        return false;
    }

private:
    std::function<int()> index;
    QPoint start;
};

/// Material auf einen Körper oder einzelne Flächen (Indizes ab 0). Flächen tragen keine Textur (FreeCAD färbt Flächen nur
/// einfarbig), sie bekommen die mittlere Farbe des Fotos.
// ponytail: Je Fläche wechselt in Coin nur die Farbe (Bindung PER_PART), Glanz, Metall und Lack kommen von der ersten
// Fläche. Echte Materialien je Fläche bräuchten eigene Flächen-Gruppen im SoBrepFaceSet.
void applyMaterial(App::DocumentObject* obj, const std::vector<int>& faces, App::Material material)
{
    auto vp = freecad_cast<Gui::ViewProviderGeometryObject*>(Gui::Application::Instance->getViewProvider(obj));
    auto part = freecad_cast<Part::Feature*>(obj);
    if (!vp) {
        return;
    }
    if (faces.empty() || !part) {
        vp->ShapeAppearance.setValue(material);
        markAppearanceChosen(obj);  // eigene Wahl merken
        return;
    }
    material.imagePath.clear();
    const auto count = part->Shape.getShape().countSubShapes(TopAbs_FACE);
    std::vector<App::Material> list = vp->ShapeAppearance.getValues();
    if (list.size() != count) {
        list.assign(count, list.empty() ? App::Material() : list.front());
    }
    for (int f : faces) {
        if (f >= 0 && std::size_t(f) < count) {
            list[f] = material;
        }
    }
    vp->ShapeAppearance.setValues(list);
}

/// Aussehen: die Materialbibliothek als Kugeln, gerendert wie im Modell; Varianten einer Oberfläche (Farben, Finish)
/// als Chips darunter. Suche, "In diesem Design", Favoriten (Kontextmenü). Klick wendet auf die Auswahl an, Ziehen auf
/// einen Körper in der Ansicht auch ohne Auswahl. Mit gewählten Flächen: nur diese Flächen oder der ganze Körper.
class TaskAppearance: public Gui::TaskView::TaskDialog
{
public:
    TaskAppearance(App::Document* doc, std::vector<App::DocumentObject*> bodies, std::map<App::DocumentObject*, std::vector<int>> faces)
        : doc(doc)
        , bodies(std::move(bodies))
        , faces(std::move(faces))
        , list(Gui::Shell::bodyMaterialList())
    {
        doc->openTransaction("Appearance");
        auto w = new QWidget;
        w->setWindowTitle(T("Appearance"));
        auto lay = new QVBoxLayout(w);
        auto summary = new QLabel(this->bodies.empty() ? T("Drag a material onto a body, or select bodies first.")
                                  : this->bodies.size() == 1 ? T("%1 selected").arg(QString::fromUtf8(this->bodies.front()->Label.getValue()))
                                                             : T("%1 selected").arg(T("%1 bodies").arg(this->bodies.size())));
        summary->setWordWrap(true);
        lay->addWidget(summary);
        if (!this->faces.empty()) {
            onFaces = true;
            lay->addWidget(Gui::Shell::segmented({T("Faces"), T("Body")}, 0, [this](int i) { onFaces = i == 0; }));
        }
        // Physisches Material (Dichte für Masse): folgt der Appearance, bis man selbst einen Werkstoff wählt
        if (!this->bodies.empty()) {
            auto row = new QHBoxLayout;
            auto label = new QLabel(T("Physical material"));
            physical = new QComboBox;
            physical->setAccessibleName(T("Physical material"));
            physical->addItem(T("From appearance"));
            for (const auto& m : Design::physicalMaterials()) {
                physical->addItem(T(m.name), QString::fromLatin1(m.uuid));
            }
            auto first = freecad_cast<Part::Feature*>(this->bodies.front());
            if (first && Design::physicalMaterialChosen(first)) {
                physical->setCurrentIndex(std::max(0, physical->findData(first->ShapeMaterial.getValue().getUUID())));
            }
            QObject::connect(physical, &QComboBox::currentIndexChanged, physical, [this](int i) {
                for (auto body : this->bodies) {
                    auto part = freecad_cast<Part::Feature*>(body);
                    if (!part) {
                        continue;
                    }
                    if (i > 0) {
                        Design::setPhysicalMaterial(part, physical->itemData(i).toString().toStdString(), true);
                    }
                    else {  // zurück zur Appearance: Werkstoff aus der aktuellen Appearance ableiten
                        auto vp = freecad_cast<Gui::ViewProviderGeometryObject*>(
                            Gui::Application::Instance->getViewProvider(body));
                        const int index = vp ? Gui::Shell::bodyMaterialIndex(vp->ShapeAppearance[0]) : -1;
                        const std::string uuid = index >= 0
                            ? Design::physicalMaterialFor(list[index].name, list[index].category)
                            : std::string();
                        if (!uuid.empty() || Design::physicalMaterialChosen(part)) {
                            Design::setPhysicalMaterial(part, uuid.empty() ? Design::physicalMaterials().front().uuid : uuid,
                                                        false);
                        }
                    }
                }
            });
            row->addWidget(label);
            row->addWidget(physical, 1);
            lay->addLayout(row);
        }
        search = new QLineEdit;
        search->setPlaceholderText(T("Search materials"));
        search->setClearButtonEnabled(true);
        search->setAccessibleName(T("Search materials"));
        lay->addWidget(search);
        content = new QWidget;
        lay->addWidget(content);
        QObject::connect(search, &QLineEdit::textChanged, w, [this] { rebuild(); });
        rebuild();
        addTaskBox(w, false);
        watchDrops();
    }
    ~TaskAppearance() override
    {
        if (viewport) {
            viewport->removeEventFilter(dropFilter);
        }
        delete dropFilter;
    }
    QDialogButtonBox::StandardButtons getStandardButtons() const override
    {
        return QDialogButtonBox::Ok | QDialogButtonBox::Cancel;
    }
    bool accept() override
    {
        doc->commitTransaction();
        return true;
    }
    bool reject() override
    {
        doc->abortTransaction();
        return true;
    }

private:
    static ParameterGrp::handle params()
    {
        return App::GetApplication().GetParameterGroupByPath("User parameter:BaseApp/Preferences/MyCAD");
    }
    static std::set<int> favorites()
    {
        std::set<int> out;
        for (const QString& n : QString::fromStdString(params()->GetASCII("MaterialFavorites", "")).split(QLatin1Char(','), Qt::SkipEmptyParts)) {
            out.insert(n.toInt());
        }
        return out;
    }
    static void toggleFavorite(int index)
    {
        std::set<int> favs = favorites();
        if (!favs.erase(index)) {
            favs.insert(index);
        }
        QStringList out;
        for (int i : favs) {
            out << QString::number(i);
        }
        params()->SetASCII("MaterialFavorites", out.join(QLatin1Char(',')).toStdString());
    }

    void apply(const App::Material& material)
    {
        for (auto body : bodies) {
            auto f = faces.find(body);
            const bool wholeBody = !(onFaces && f != faces.end());
            applyMaterial(body, wholeBody ? std::vector<int>() : f->second, material);
            // Walnuss -> Holz, PLA -> PLA …: Masse stimmt ohne eigenen Schritt; eine eigene Wahl bleibt stehen
            auto part = freecad_cast<Part::Feature*>(body);
            const int index = Gui::Shell::bodyMaterialIndex(material);
            if (wholeBody && part && index >= 0 && !Design::physicalMaterialChosen(part)) {
                const std::string uuid = Design::physicalMaterialFor(list[index].name, list[index].category);
                if (!uuid.empty()) {
                    Design::setPhysicalMaterial(part, uuid, false);
                }
            }
        }
    }

    /// Materialien, die in diesem Design schon vorkommen (ganze Körper und einzelne Flächen)
    std::vector<int> usedInDesign() const
    {
        std::vector<int> used;
        for (auto obj : doc->getObjectsOfType(Part::Feature::getClassTypeId())) {
            auto vp = freecad_cast<Gui::ViewProviderGeometryObject*>(Gui::Application::Instance->getViewProvider(obj));
            if (!vp || !obj->isDerivedFrom<Design::Body>()) {
                continue;
            }
            for (const auto& m : vp->ShapeAppearance.getValues()) {
                const int i = Gui::Shell::bodyMaterialIndex(m);
                if (i >= 0 && std::ranges::find(used, i) == used.end()) {
                    used.push_back(i);
                }
            }
        }
        return used;
    }

    bool matches(int i, const QString& text) const
    {
        const auto& e = list[i];
        for (const char* s : {e.name, e.family, e.category}) {
            if (QString::fromLatin1(s).contains(text, Qt::CaseInsensitive) || T(s).contains(text, Qt::CaseInsensitive)) {
                return true;
            }
        }
        return false;
    }

    /// Kugel mit Namen, darunter die Varianten als Chips; Klick auf einen Chip zeigt ihn auch in der Kugel
    QWidget* tile(const std::vector<int>& variants, bool familyName)
    {
        const qreal ratio = content->devicePixelRatioF();
        auto box = new QWidget;
        auto column = new QVBoxLayout(box);
        column->setContentsMargins(0, 0, 0, 0);
        column->setSpacing(4);
        auto sphere = new QToolButton;
        const QSize size(56, 56);
        sphere->setIconSize(size);
        sphere->setStyleSheet(Gui::Shell::themed(QStringLiteral("QToolButton { padding: 0; background: transparent; border-radius: 30px; "
                                                                "border: 2px solid transparent; }"
                                                                "QToolButton:hover, QToolButton:focus { border: 2px solid @focusRing; }")));
        auto caption = new QLabel;
        caption->setWordWrap(true);
        caption->setAlignment(Qt::AlignHCenter | Qt::AlignTop);
        caption->setFont(Gui::Shell::textFont(Gui::Shell::Text::Caption));
        auto shown = std::make_shared<int>(variants.front());
        auto show = [=, this](int i) {
            *shown = i;
            sphere->setIcon(Gui::Shell::materialPreview(i, size.width(), ratio));
            sphere->setToolTip(T(list[i].name));
            sphere->setAccessibleName(T(list[i].name));
            caption->setText(T(familyName ? list[i].family : list[i].name));
        };
        show(variants.front());
        new MaterialDrag(sphere, [shown] { return *shown; });
        QObject::connect(sphere, &QToolButton::clicked, box, [this, shown] { apply(Gui::Shell::bodyMaterialAppearance(*shown)); });
        sphere->setContextMenuPolicy(Qt::CustomContextMenu);
        QObject::connect(sphere, &QWidget::customContextMenuRequested, box, [this, shown, sphere](const QPoint& at) {
            QMenu menu;
            const bool fav = favorites().contains(*shown);
            menu.addAction(fav ? T("Remove from Favorites") : T("Add to Favorites"), [this, shown] {
                toggleFavorite(*shown);
                QTimer::singleShot(0, content, [this] { rebuild(); });
            });
            menu.exec(sphere->mapToGlobal(at));
        });
        column->addWidget(sphere, 0, Qt::AlignHCenter);
        column->addWidget(caption);
        if (variants.size() > 1) {
            auto chips = new QGridLayout;
            chips->setSpacing(4);
            int n = 0;
            for (int i : variants) {
                auto chip = new QToolButton;
                chip->setFixedSize(Gui::Shell::Token::IconL, Gui::Shell::Token::IconL);
                chip->setIconSize(QSize(Gui::Shell::Token::IconM, Gui::Shell::Token::IconM));
                chip->setIcon(Gui::Shell::materialPreview(i, Gui::Shell::Token::IconM, ratio));
                chip->setToolTip(T(list[i].name));
                chip->setAccessibleName(T(list[i].name));
                chip->setStyleSheet(Gui::Shell::themed(QStringLiteral("QToolButton { padding: 0; background: transparent; border-radius: 10px; "
                                                                      "border: 1px solid @separator; }"
                                                                      "QToolButton:hover, QToolButton:focus { border: 2px solid @focusRing; }")));
                new MaterialDrag(chip, [i] { return i; });
                QObject::connect(chip, &QToolButton::clicked, box, [this, show, i] {
                    show(i);
                    apply(Gui::Shell::bodyMaterialAppearance(i));
                });
                chips->addWidget(chip, n / 4, n % 4);
                ++n;
            }
            column->addLayout(chips);
            column->setAlignment(chips, Qt::AlignHCenter);
        }
        column->addStretch();
        return box;
    }

    void section(QVBoxLayout* lay, const QString& title, const std::vector<std::vector<int>>& tiles, bool familyNames)
    {
        if (tiles.empty()) {
            return;
        }
        auto label = Gui::Shell::sectionLabel(title);
        label->setContentsMargins(0, 8, 0, 4);
        lay->addWidget(label);
        auto grid = new QGridLayout;
        grid->setSpacing(8);
        for (int column = 0; column < 3; ++column) {
            grid->setColumnStretch(column, 1);  // gleich breite Spalten
        }
        for (int i = 0; i < int(tiles.size()); ++i) {
            grid->addWidget(tile(tiles[i], familyNames), i / 3, i % 3);
        }
        lay->addLayout(grid);
    }

    void rebuild()
    {
        auto fresh = new QWidget;
        auto lay = new QVBoxLayout(fresh);
        lay->setContentsMargins(0, 0, 0, 0);
        content->parentWidget()->layout()->replaceWidget(content, fresh);
        content->hide();  // sofort weg, gelöscht wird später
        content->deleteLater();
        content = fresh;
        fresh->show();
        const QString text = search->text().trimmed();
        auto single = [&](const auto& indices) {
            std::vector<std::vector<int>> out;
            for (int i : indices) {
                if (text.isEmpty() || matches(i, text)) {
                    out.push_back({i});
                }
            }
            return out;
        };
        section(lay, T("In this design"), single(usedInDesign()), false);
        section(lay, T("Favorites"), single(favorites()), false);
        // je Gruppe der Bibliothek die Oberflächen (Familien) in der Reihenfolge der Tabelle
        std::vector<QString> categories;
        for (const auto& e : list) {
            if (std::ranges::find(categories, QLatin1String(e.category)) == categories.end()) {
                categories.emplace_back(QLatin1String(e.category));
            }
        }
        for (const QString& category : categories) {
            std::vector<std::vector<int>> families;
            std::vector<QString> names;
            for (int i = 0; i < int(list.size()); ++i) {
                if (category != QLatin1String(list[i].category) || (!text.isEmpty() && !matches(i, text))) {
                    continue;
                }
                const QString family = QLatin1String(list[i].family);
                auto known = std::ranges::find(names, family);
                if (known == names.end()) {
                    names.push_back(family);
                    families.push_back({i});
                }
                else {
                    families[known - names.begin()].push_back(i);
                }
            }
            section(lay, T(category.toLatin1().constData()), families, true);
        }
        if (text.isEmpty()) {
            colors(lay);
        }
        else if (lay->count() == 0) {
            auto none = new QLabel(T("No material matches “%1”.").arg(text));
            none->setWordWrap(true);
            lay->addWidget(none);
        }
    }

    /// Eigene Farbe: die Systemfarben als Kunststoff
    void colors(QVBoxLayout* lay)
    {
        auto label = Gui::Shell::sectionLabel(T("Color"));
        label->setContentsMargins(0, 8, 0, 4);
        lay->addWidget(label);
        auto swatches = new QGridLayout;
        swatches->setSpacing(8);
        const char* hexes[] = {"#FF3B30", "#FF9500", "#FFCC00", "#34C759", "#00C7BE", "#30B0C7", "#007AFF",
                               "#5856D6", "#AF52DE", "#FF2D55", "#A2845E", "#8E8E93", "#F2F2F7", "#1C1C1E"};
        int i = 0;
        for (const char* hex : hexes) {
            auto swatch = new QToolButton;
            swatch->setFixedSize(30, 30);
            swatch->setToolTip(QString::fromLatin1(hex));
            // Farbfelder sind Inhalt (Körperfarben), nur Rand und Hover-Ring kommen aus dem Theme
            swatch->setStyleSheet(Gui::Shell::themed(QStringLiteral("QToolButton { background: %1; border-radius: 15px; "
                                                                     "border: 1px solid @separator; }"
                                                                     "QToolButton:hover, QToolButton:focus { border: 2px solid @focusRing; }"))
                                      .arg(QString::fromLatin1(hex)));
            swatch->setAccessibleName(QString::fromLatin1(hex));
            const QColor c(QString::fromLatin1(hex));
            QObject::connect(swatch, &QToolButton::clicked, swatch, [this, c] {
                App::Material material(App::Material::PLASTIC);
                material.diffuseColor = Base::Color(float(c.redF()), float(c.greenF()), float(c.blueF()));
                material.emissiveColor = Base::Color(0, 0, 1 / 255.0F);  // Markierung: kein Metall (BodyShading.h)
                apply(material);
            });
            swatches->addWidget(swatch, i / 7, i % 7);
            ++i;
        }
        lay->addLayout(swatches);
    }

    /// Ablegen auf der 3D-Ansicht: Körper (oder mit "Flächen" die Fläche) unter dem Mauszeiger bekommt das Material
    void watchDrops()
    {
        auto gdoc = Gui::Application::Instance->getDocument(doc);
        auto view = gdoc ? dynamic_cast<Gui::View3DInventor*>(gdoc->getActiveView()) : nullptr;
        if (!view) {
            return;
        }
        Gui::View3DInventorViewer* viewer = view->getViewer();
        viewport = viewer->viewport();
        dropFilter = new DropFilter([this, viewer](QDropEvent* e) {
            bool number = false;  // die Daten können auch aus einem anderen Programm kommen
            const int index = e->mimeData()->data(QLatin1String(MaterialMime)).toInt(&number);
            if (!number || index < 0 || index >= int(list.size())) {
                return false;
            }
            const QPoint at = e->position().toPoint();
            std::unique_ptr<SoPickedPoint> pp(viewer->pickPoint(viewer->fromQPoint(at)));
            // wie die Auswahl: Treffer in der Komponente ("Body001.Face6") zum Körper und seiner Fläche auflösen
            auto vp = dynamic_cast<Gui::ViewProviderDocumentObject*>(pp ? viewer->getViewProviderByPath(pp->getPath()) : nullptr);
            std::string sub;
            if (!vp || !vp->getElementPicked(pp.get(), sub)) {
                return false;
            }
            App::ElementNamePair element;
            App::DocumentObject* obj = App::GeoFeature::resolveElement(vp->getObject(), sub.c_str(), element);
            if (!obj || !obj->isDerivedFrom<Part::Feature>()) {
                return false;
            }
            std::vector<int> face;
            if (onFaces && element.oldName.starts_with("Face")) {
                face.push_back(std::atoi(element.oldName.c_str() + 4) - 1);
            }
            applyMaterial(obj, face, Gui::Shell::bodyMaterialAppearance(index));
            return true;
        });
        viewport->setAcceptDrops(true);
        viewport->installEventFilter(dropFilter);
    }

    class DropFilter: public QObject
    {
    public:
        explicit DropFilter(std::function<bool(QDropEvent*)> drop)
            : drop(std::move(drop))
        {}

    protected:
        bool eventFilter(QObject*, QEvent* event) override
        {
            const auto type = event->type();
            if (type != QEvent::DragEnter && type != QEvent::DragMove && type != QEvent::Drop) {
                return false;
            }
            auto e = static_cast<QDropEvent*>(event);
            if (!e->mimeData()->hasFormat(QLatin1String(MaterialMime))) {
                return false;  // Dateien usw. wie bisher
            }
            if (type != QEvent::Drop || drop(e)) {
                e->acceptProposedAction();
            }
            return true;
        }

    private:
        std::function<bool(QDropEvent*)> drop;
    };

    App::Document* doc;
    std::vector<App::DocumentObject*> bodies;
    std::map<App::DocumentObject*, std::vector<int>> faces;  ///< gewählte Flächen je Körper
    std::vector<Gui::Shell::BodyMaterialEntry> list;
    bool onFaces = false;
    QLineEdit* search;
    QComboBox* physical = nullptr;
    QWidget* content;
    QPointer<QWidget> viewport;
    DropFilter* dropFilter = nullptr;
};

void startAppearance(App::Document* doc)
{
    std::vector<App::DocumentObject*> bodies;
    std::map<App::DocumentObject*, std::vector<int>> faces;
    for (auto b : selectedBodies()) {
        bodies.push_back(b);
    }
    for (auto& sel : Gui::Selection().getSelectionEx(doc->getName())) {
        for (const std::string& sub : sel.getSubNames()) {
            if (sub.starts_with("Face") && std::ranges::find(bodies, sel.getObject()) != bodies.end()) {
                faces[sel.getObject()].push_back(std::atoi(sub.c_str() + 4) - 1);
            }
        }
    }
    Gui::Selection().clearSelection();
    Gui::Control().showDialog(new TaskAppearance(doc, bodies, faces));
}

/// Parameter wie in Fusion ("Change Parameters"): Name und Ausdruck ("40 mm", "Width / 10"); Maßfelder der
/// Features nehmen diese Namen an. Änderungen wirken sofort, Abbrechen nimmt alle zurück.
/// value: Messwert aus "Messen ohne Werkzeug", steht schon im Wertfeld; der Name fehlt noch
void showParametersWith(App::Document* doc, const QString& value)
{
    doc->openTransaction("Parameters");
    App::DocumentObject* set = DesignGui::parameters(doc, true);
    QDialog dlg(Gui::getMainWindow());
    dlg.setWindowTitle(T("Parameters"));
    dlg.setMinimumSize(520, 360);
    auto lay = new QVBoxLayout(&dlg);
    lay->setContentsMargins(24, 20, 24, 20);
    auto hint = new QLabel(T("Use the names in any dimension field, e.g. “Width * 2”."));
    hint->setWordWrap(true);
    lay->addWidget(hint);
    auto table = new QTableWidget(0, 4);
    table->setHorizontalHeaderLabels({T("Name"), T("Expression"), T("Value"), QString()});
    table->verticalHeader()->hide();
    table->setShowGrid(false);
    table->horizontalHeader()->setSectionResizeMode(0, QHeaderView::ResizeToContents);
    table->horizontalHeader()->setSectionResizeMode(1, QHeaderView::Stretch);
    table->horizontalHeader()->setSectionResizeMode(2, QHeaderView::ResizeToContents);
    table->horizontalHeader()->setSectionResizeMode(3, QHeaderView::Fixed);  // Breite der Knöpfe setzt refresh
    lay->addWidget(table);
    auto error = new QLabel;  // unter der Eingabezeile, auch für Fehler in der Tabelle
    error->setWordWrap(true);
    error->setStyleSheet(QStringLiteral("color: %1;").arg(Gui::Shell::theme().red.name()));

    auto names = [set] {
        std::vector<App::Property*> props;
        set->getPropertyList(props);
        std::vector<std::string> result;
        for (auto prop : props) {
            if (prop->getGroup() && std::strcmp(prop->getGroup(), "Parameters") == 0) {
                result.emplace_back(prop->getName());
            }
        }
        return result;
    };
    std::function<void()> refresh;
    // wie in der Notiz: Namen mit Umlauten, Dezimalkomma; was keinen Wert ergibt, wirft
    auto setExpression = [set, doc](const std::string& name, const QString& text) {
        Design::setParameterExpression(set, set->getPropertyByName(name.c_str()), text.toStdString());
        doc->recompute();
    };
    refresh = [&, set, table] {
        table->blockSignals(true);
        table->setRowCount(0);
        int buttonWidth = 0;
        for (const auto& name : names()) {
            auto prop = static_cast<App::PropertyQuantity*>(set->getPropertyByName(name.c_str()));
            const int r = table->rowCount();
            table->insertRow(r);
            const char* written = prop->getDocumentation();  // geschriebener Name, z. B. "Wandstärke"
            const QString shown = QString::fromUtf8(written && *written ? written : name.c_str());
            auto nameItem = new QTableWidgetItem(shown);
            nameItem->setFlags(Qt::ItemIsEnabled);
            nameItem->setData(Qt::UserRole, QString::fromStdString(name));
            table->setItem(r, 0, nameItem);
            const auto info = set->getExpression(App::ObjectIdentifier(*prop));
            auto expression = new QTableWidgetItem(
                info.expression ? QString::fromStdString(Design::fromParameterExpression(doc, info.expression->toString()))
                                : QString());
            table->setItem(r, 1, expression);
            auto value = new QTableWidgetItem(QString::fromStdString(prop->getQuantityValue().getUserString()));
            value->setFlags(Qt::ItemIsEnabled);
            table->setItem(r, 2, value);
            // aus einer Notiz (Idee 3): dort steht er, dort wird er gelöscht
            const App::DocumentObject* source = nullptr;
            for (auto note : doc->getObjectsOfType(Design::Note::getClassTypeId())) {
                const auto& defined = static_cast<Design::Note*>(note)->Defines.getValues();
                if (std::ranges::find(defined, name) != defined.end()) {
                    source = note;
                }
            }
            if (source) {
                // geändert wird in der Notiz, sonst liefen Notiz und Tabelle auseinander
                expression->setFlags(Qt::ItemIsEnabled);
                auto from = new QLabel(T("In note %1").arg(QString::fromUtf8(source->Label.getValue())));
                from->setContentsMargins(8, 0, 8, 0);
                table->setCellWidget(r, 3, from);
                buttonWidth = std::max(buttonWidth, from->sizeHint().width());
                continue;
            }
            auto remove = new QPushButton(T("Remove"));
            remove->setAutoDefault(false);
            // destruktiv: Text system.red (MyStyle 9.3)
            remove->setStyleSheet(QStringLiteral("color: %1;").arg(Gui::Shell::theme().red.name()));
            QObject::connect(remove, &QPushButton::clicked, table, [&, set, name, shown] {
                // ein gebrauchter Parameter bleibt: die Formeln, die ihn nennen, ergäben sonst keinen Wert mehr
                const auto users = Design::parameterUsers(set, name);
                if (!users.empty()) {
                    QStringList labels;
                    for (const auto& u : users) {
                        labels << QString::fromUtf8(u.c_str());
                    }
                    error->setText(T("“%1” is still used by %2. Change that formula first.").arg(shown, labels.join(QStringLiteral(", "))));
                    return;
                }
                error->clear();
                set->removeDynamicProperty(name.c_str());
                doc->recompute();
                QTimer::singleShot(0, table, [&] { refresh(); });
            });
            table->setCellWidget(r, 3, remove);
            buttonWidth = std::max(buttonWidth, remove->sizeHint().width());
        }
        // ResizeToContents misst die Knöpfe in den Zellen nicht mit ("Remove" wurde zu "emove")
        table->horizontalHeader()->resizeSection(3, buttonWidth + 8);
        table->blockSignals(false);
    };
    QObject::connect(table, &QTableWidget::itemChanged, table, [&, table](QTableWidgetItem* item) {
        if (item->column() != 1) {
            return;
        }
        const std::string name = table->item(item->row(), 0)->data(Qt::UserRole).toString().toStdString();
        try {
            setExpression(name, item->text());
            error->clear();
        }
        catch (const Base::Exception&) {
            error->setText(T("“%1” is not a value or formula. Write e.g. 40 mm or Width / 4.").arg(item->text()));
        }
        QTimer::singleShot(0, table, [&] { refresh(); });
    });

    auto row = new QHBoxLayout;
    auto nameEdit = new QLineEdit;
    nameEdit->setPlaceholderText(T("Name, e.g. Width"));
    auto exprEdit = new QLineEdit;
    exprEdit->setPlaceholderText(T("Value, e.g. 40 mm"));
    auto add = new QPushButton(T("Add"));
    add->setAutoDefault(false);
    row->addWidget(nameEdit);
    row->addWidget(exprEdit);
    row->addWidget(add);
    lay->addLayout(row);
    lay->addWidget(error);
    QObject::connect(add, &QPushButton::clicked, &dlg, [&, set] {
        // Namen wie in der Notiz: "Wandstärke" wird zur Property "Wandstaerke", angezeigt wird der geschriebene
        static const QRegularExpression valid(QStringLiteral("^[A-Za-z_][A-Za-z0-9_]*$"));
        const QString name = nameEdit->text().trimmed();
        const std::string id = NoteParameters::identifier(name.toStdString());
        if (!valid.match(QString::fromStdString(id)).hasMatch() || set->getPropertyByName(id.c_str())) {
            error->setText(T("Use a new name of letters, digits and _ (no spaces)."));
            return;
        }
        if (!App::ExpressionParser::isTokenAnIndentifier(id)) {  // "mm", "h", "pi": in Formeln nicht lesbar
            error->setText(T("“%1” is a unit or a constant. Choose another name.").arg(name));
            return;
        }
        const QString text = exprEdit->text().trimmed().isEmpty() ? QStringLiteral("0 mm") : exprEdit->text();
        set->addDynamicProperty("App::PropertyQuantity", id.c_str(), "Parameters", name.toUtf8().constData());
        try {
            setExpression(id, text);
            error->clear();
            nameEdit->clear();
            exprEdit->clear();
        }
        catch (const Base::Exception&) {
            set->removeDynamicProperty(id.c_str());
            error->setText(T("“%1” is not a value or formula. Write e.g. 40 mm or Width / 4.").arg(text));
        }
        refresh();
    });
    refresh();

    auto buttons = new QDialogButtonBox(QDialogButtonBox::Ok | QDialogButtonBox::Cancel);
    QObject::connect(buttons, &QDialogButtonBox::accepted, &dlg, &QDialog::accept);
    QObject::connect(buttons, &QDialogButtonBox::rejected, &dlg, &QDialog::reject);
    lay->addWidget(buttons);
    if (!value.isEmpty()) {
        exprEdit->setText(value);
        nameEdit->setFocus();
        add->setDefault(true);  // Name tippen, Enter legt an
    }
    if (dlg.exec() == QDialog::Accepted) {
        doc->commitTransaction();
    }
    else {
        doc->abortTransaction();
        doc->recompute();
    }
}

void showParameters(App::Document* doc)
{
    showParametersWith(doc, QString());
}

void startMeasure(App::Document*)
{
    Gui::Control().showDialog(new TaskMeasure);
}

/// Messen ohne Werkzeug (Phase 11.4): zwei gewählte Elemente (oder ein Kreis/Zylinder) zeigen sofort Abstand, Winkel
/// oder Durchmesser als kleine Glas-Karte daneben. Ein Klick auf einen Wert legt damit einen Parameter an. Nur ohne
/// offenes Werkzeug und außerhalb der Skizze; jede andere Auswahl schließt die Karte.
class QuickMeasureChip: public Gui::SelectionObserver
{
public:
    QuickMeasureChip()
    {
        // die Kamera bewegt die Karte (CameraFollow); ein geöffnetes Werkzeug ändert nicht immer die Auswahl (H5: Signal)
        QObject::connect(&Gui::Control(), &Gui::ControlSingleton::dialogChanged, &follow, [this] {
            if (Gui::Control().activeDialog()) {
                hide();
            }
        }, Qt::QueuedConnection);
    }

private:
    void onSelectionChanged(const Gui::SelectionChanges& msg) override
    {
        if (msg.Type == Gui::SelectionChanges::AddSelection || msg.Type == Gui::SelectionChanges::RmvSelection
            || msg.Type == Gui::SelectionChanges::ClrSelection || msg.Type == Gui::SelectionChanges::SetSelection) {
            QTimer::singleShot(0, &follow, [this] { refresh(); });
        }
    }

    void hide()
    {
        follow.stop();
        if (panel) {
            panel->hide();
        }
    }

    void refresh()
    {
        hide();
        std::vector<TopoDS_Shape> shapes;
        App::Document* doc = nullptr;
        for (const auto& sel : Gui::Selection().getSelectionEx()) {
            doc = sel.getObject() ? sel.getObject()->getDocument() : nullptr;
            for (const auto& name : sel.getSubNames()) {
                const Part::TopoShape s = Part::Feature::getTopoShape(
                    sel.getObject(), Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform
                                         | Part::ShapeOption::NeedSubElement, name.c_str());
                if (s.isNull() || shapes.size() == 2) {
                    return;  // mehr als zwei Elemente: nichts zu zeigen
                }
                shapes.push_back(s.getShape());
            }
        }
        auto gdoc = doc ? Gui::Application::Instance->getDocument(doc) : nullptr;
        if (shapes.empty() || !gdoc || gdoc->getInEdit() || Gui::Control().activeDialog()) {
            return;
        }
        measured = Design::quickMeasure(shapes);
        auto view = dynamic_cast<Gui::View3DInventor*>(gdoc->getActiveView());
        viewer = view ? view->getViewer() : nullptr;
        // Abstand null zwischen zwei Elementen, die sich berühren, sagt nichts; dann zählt nur der Winkel
        if (measured.distance < 1e-7 && measured.angle >= 0) {
            measured.distance = -1;
        }
        // parallel (0°) sagt neben dem Abstand nichts
        if (measured.angle >= 0 && measured.angle < 1e-6 && measured.distance >= 0) {
            measured.angle = -1;
        }
        if (!viewer || (measured.distance < 0 && measured.angle < 0 && measured.diameter < 0)) {
            return;
        }
        build(doc);
        place();
        panel->show();
        QCoreApplication::sendPostedEvents(content);  // Schrift und Stil der Szene, erst dann stimmt die Größe
        for (QWidget* w : content->findChildren<QWidget*>()) {
            QCoreApplication::sendPostedEvents(w);
        }
        content->adjustSize();
        place();
        follow.start(viewer);
    }

    void build(App::Document* doc)
    {
        if (!panel) {
            content = new QWidget;
            content->setObjectName(QStringLiteral("QuickMeasure"));
            auto lay = new QHBoxLayout(content);
            lay->setContentsMargins(6, 4, 6, 4);
            lay->setSpacing(2);
            panel = new Gui::Shell::GlassPanel(content, Gui::Shell::Token::RadiusTile, true);
            panel->setZValue(9);
        }
        if (panel->scene() != viewer->scene()) {
            viewer->scene()->addItem(panel);
        }
        for (QWidget* w : content->findChildren<QWidget*>(QString(), Qt::FindDirectChildrenOnly)) {
            delete w;
        }
        const auto length = [](double v) {
            return QString::fromStdString(Base::Quantity(v, Base::Unit::Length).getUserString());
        };
        // Anzeige in der Einheit des Benutzers, als Parameter eine Zahl, die jede Formel liest (Punkt, keine Rundung)
        const std::tuple<double, QString, QString, const char*> values[] = {
            {measured.distance, length(measured.distance), QStringLiteral("%1 mm"), "Distance"},
            {measured.angle, QStringLiteral("∠ %1°").arg(measured.angle, 0, 'f', 2), QStringLiteral("%1 °"), "Angle"},
            {measured.diameter, QStringLiteral("⌀ ") + length(measured.diameter), QStringLiteral("%1 mm"), "Diameter"}};
        const App::DocumentT target(doc);
        for (const auto& [value, text, expression, label] : values) {
            if (value < 0) {
                continue;
            }
            auto button = new QPushButton(text);
            button->setObjectName(QStringLiteral("QuickMeasureValue"));
            button->setFlat(true);
            button->setAutoDefault(false);
            button->setCursor(Qt::PointingHandCursor);
            button->setAccessibleName(T(label));
            button->setToolTip(T("%1: click to use it as a parameter").arg(T(label)));
            const QString parameter = expression.arg(QString::number(value, 'g', 10));
            QObject::connect(button, &QPushButton::clicked, button, [this, target, parameter] {
                hide();
                QTimer::singleShot(0, [target, parameter] {  // modal: erst nach dem Klick öffnen
                    if (App::Document* d = target.getDocument()) {
                        showParametersWith(d, parameter);
                    }
                });
            });
            content->layout()->addWidget(button);
        }
        content->adjustSize();
    }

    /// unter dem Messpunkt, im Fenster gehalten (rechts daneben steht nach Doppelklick die Karte der Flächen-Maße)
    void place()
    {
        if (!panel || !viewer || !panel->isVisible()) {
            return;
        }
        const Base::Vector3d& a = measured.anchor;
        const QPoint p = viewer->toQPoint(viewer->getPointOnViewport(SbVec3f(float(a.x), float(a.y), float(a.z))));
        const QSizeF s = content->sizeHint();
        const QRectF view = viewer->scene()->sceneRect();
        const qreal x = std::clamp<qreal>(p.x() - s.width() / 2, view.left() + 12, view.right() - s.width() - 12);
        const qreal y = std::clamp<qreal>(p.y() + 20, view.top() + 80, view.bottom() - s.height() - 80);
        panel->setGeometry(QRectF(x, y, s.width(), s.height()));
    }

    Design::QuickMeasure measured;
    QPointer<Gui::View3DInventorViewer> viewer;
    QPointer<Gui::Shell::GlassPanel> panel;  // stirbt mit der Szene eines geschlossenen Designs
    QWidget* content = nullptr;
    DesignGui::CameraFollow follow {[this] { place(); }};
};

/// Kontext-Leiste (Phase 12.2): die paar Werkzeuge, die zur Auswahl passen, als Glas-Kapsel direkt über ihr (die
/// Messkarte steht darunter). Profil → Extrude, Revolve …; ebene Fläche → Press Pull, Skizze, Bohrung …; runde Fläche →
/// Gewinde, Passung …; Kante → Rundung, Fase; ganzer Körper → Bewegen, Spiegeln, Muster …; Ebene → Skizze. "Suchen"
/// am Ende öffnet alle Befehle. Nur ohne offenes Werkzeug, außerhalb von Skizze und Scribble; abschaltbar
/// (Einstellungen › Allgemein › Werkzeuge an der Auswahl).
class ContextBar: public Gui::SelectionObserver
{
public:
    ContextBar()
    {
        QObject::connect(&Gui::Control(), &Gui::ControlSingleton::dialogChanged, &follow, [this] {
            if (Gui::Control().activeDialog()) {
                hide();
            }
        }, Qt::QueuedConnection);
    }

    /// Befehle zur aktuellen Auswahl, in dieser Reihenfolge; leer = keine Leiste
    static std::vector<const char*> commandsForSelection()
    {
        enum class Kind
        {
            None,
            Profile,
            FlatFaces,
            CurvedFaces,
            Edges,
            Bodies,
            Plane
        } kind = Kind::None;
        bool mixed = false;
        int bodies = 0;
        const auto is = [&](Kind k) {
            mixed = mixed || (kind != Kind::None && kind != k);
            kind = k;
        };
        for (auto& sel : Gui::Selection().getSelectionEx()) {
            App::DocumentObject* obj = sel.getObject();
            if (!obj) {
                continue;
            }
            const auto& subs = sel.getSubNames();
            if (obj->isDerivedFrom<Design::Profiles>() || obj->isDerivedFrom<Sketcher::SketchObject>()) {
                is(Kind::Profile);
            }
            else if (obj->isDerivedFrom<Design::Body>()) {
                ++bodies;
                if (subs.empty()) {
                    is(Kind::Bodies);
                }
                for (const std::string& s : subs) {
                    if (s.rfind("Edge", 0) == 0) {
                        is(Kind::Edges);
                    }
                    else if (s.rfind("Face", 0) == 0) {
                        is(isPlanarFace(obj, s) ? Kind::FlatFaces : Kind::CurvedFaces);
                    }
                    else {
                        mixed = true;  // Ecken: nichts Eindeutiges anzubieten
                    }
                }
            }
            else if (obj->isDerivedFrom<App::Plane>() || obj->getTypeId().isDerivedFrom(Base::Type::fromName("PartDesign::Plane"))) {
                is(Kind::Plane);
            }
            else {
                mixed = true;
            }
        }
        if (mixed) {
            return {};
        }
        switch (kind) {
            case Kind::Profile:
                return {"Design_Extrude", "Design_Revolve", "Design_Sweep", "Design_Loft", "MyCAD_Search"};
            case Kind::FlatFaces:
                return {"Design_PressPull", "Design_CreateSketch", "Design_Hole", "Design_Shell", "Design_Appearance", "MyCAD_Search"};
            case Kind::CurvedFaces:
                return {"Design_PressPull", "Design_Thread", "Design_Fit", "Design_Appearance", "MyCAD_Search"};
            case Kind::Edges:
                return {"Design_Fillet", "Design_Chamfer", "MyCAD_Search"};
            case Kind::Bodies:
                if (bodies >= 2) {
                    return {"Design_Combine", "Design_Move", "Design_Mirror", "Design_Pattern", "Design_Appearance", "MyCAD_Search"};
                }
                return {"Design_Move", "Design_Mirror", "Design_Pattern", "Design_Shell", "Design_Appearance", "MyCAD_Search"};
            case Kind::Plane:
                return {"Design_CreateSketch", "Design_OffsetPlane", "MyCAD_Search"};
            default:
                return {};
        }
    }

private:
    void onSelectionChanged(const Gui::SelectionChanges& msg) override
    {
        if (msg.Type == Gui::SelectionChanges::AddSelection || msg.Type == Gui::SelectionChanges::RmvSelection
            || msg.Type == Gui::SelectionChanges::ClrSelection || msg.Type == Gui::SelectionChanges::SetSelection) {
            QTimer::singleShot(0, &follow, [this] { refresh(); });
        }
    }

    void hide()
    {
        follow.stop();
        if (panel) {
            panel->hide();
        }
    }

    void refresh()
    {
        hide();
        const auto selection = Gui::Selection().getSelectionEx();
        App::Document* doc = selection.empty() || !selection.back().getObject() ? nullptr : selection.back().getObject()->getDocument();
        auto gdoc = doc ? Gui::Application::Instance->getDocument(doc) : nullptr;
        if (!gdoc || gdoc->getInEdit() || Gui::Control().activeDialog()
            || !App::GetApplication().GetParameterGroupByPath("User parameter:BaseApp/Preferences/MyCAD")->GetBool("ContextBar", true)) {
            return;
        }
        std::vector<const char*> commands;
        for (const char* name : commandsForSelection()) {
            if (Gui::Shell::actionOf(name)) {
                commands.push_back(name);
            }
        }
        auto view = dynamic_cast<Gui::View3DInventor*>(gdoc->getActiveView());
        viewer = view ? view->getViewer() : nullptr;
        if (commands.empty() || !viewer || !anchorOf(selection)) {
            return;
        }
        build(commands);
        panel->show();
        // wie die Messkarte: erst Schrift und Stil der Szene an alle Knöpfe, dann messen; sonst stand die Leiste mit
        // der Größe vor dem Stil (8 × 9 px) und wuchs danach über den angeklickten Punkt
        QCoreApplication::sendPostedEvents(content);
        for (QWidget* w : content->findChildren<QWidget*>()) {
            QCoreApplication::sendPostedEvents(w);
        }
        content->adjustSize();
        place();
        QTimer::singleShot(0, &follow, [this] { place(); });
        follow.start(viewer);
    }

    /// Wo die Leiste hingehört: der zuletzt angeklickte Punkt, sonst die Mitte der Auswahl (gewählt im Browser)
    bool anchorOf(const std::vector<Gui::SelectionObject>& selection)
    {
        for (auto it = selection.rbegin(); it != selection.rend(); ++it) {
            if (!it->getPickedPoints().empty()) {
                anchor = it->getPickedPoints().back();
                return true;
            }
        }
        Base::BoundBox3d box;
        for (const auto& sel : selection) {
            const auto& subs = sel.getSubNames();
            for (size_t i = 0; i < std::max<size_t>(1, subs.size()); ++i) {
                const Part::TopoShape s = Part::Feature::getTopoShape(
                    sel.getObject(), Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform
                                         | (subs.empty() ? Part::ShapeOption::NoFlag : Part::ShapeOption::NeedSubElement),
                    subs.empty() ? nullptr : subs[i].c_str());
                if (!s.isNull()) {
                    box.Add(s.getBoundBox());
                }
            }
        }
        if (!box.IsValid()) {
            return false;
        }
        anchor = box.GetCenter();
        return true;
    }

    void build(const std::vector<const char*>& commands)
    {
        if (!panel) {
            content = new QWidget;
            content->setObjectName(QStringLiteral("GlassContent"));
            auto lay = new QHBoxLayout(content);
            lay->setContentsMargins(4, 4, 4, 4);
            lay->setSpacing(2);
            panel = new Gui::Shell::GlassPanel(content, Gui::Shell::Token::RadiusCapsule);
            panel->setZValue(9);
        }
        if (panel->scene() != viewer->scene()) {
            viewer->scene()->addItem(panel);
        }
        for (QWidget* w : content->findChildren<QWidget*>(QString(), Qt::FindDirectChildrenOnly)) {
            delete w;
        }
        for (const char* name : commands) {
            QAction* action = Gui::Shell::actionOf(name);
            auto button = new QToolButton;
            button->setObjectName(QStringLiteral("GlassButton"));
            button->setProperty("command", QString::fromLatin1(name));
            button->setProperty("contextBar", true);  // für Tests: von den gleichen Knöpfen der Werkzeugleiste zu unterscheiden
            button->setIcon(Gui::Shell::iconOf(name));  // MyCADs Symbol wie in der Werkzeugleiste, nicht das von FreeCAD
            button->setIconSize(QSize(Gui::Shell::Token::IconWindow, Gui::Shell::Token::IconWindow));
            button->setFixedSize(Gui::Shell::Token::WindowButton, Gui::Shell::Token::WindowButton);
            button->setToolTip(action->toolTip().isEmpty() ? action->text() : action->toolTip());
            button->setAccessibleName(Gui::Shell::labelOf(name));
            button->setCursor(Qt::PointingHandCursor);
            const std::string command = name;
            QObject::connect(button, &QToolButton::clicked, button, [this, command] {
                hide();
                QTimer::singleShot(0, [command] {  // die Auswahl bleibt, das Werkzeug nimmt sie
                    Gui::Application::Instance->commandManager().runCommandByName(command.c_str());
                });
            });
            content->layout()->addWidget(button);
        }
        content->adjustSize();
    }

    /// über dem Anker, ist dort kein Platz (Toolbar), darunter; nie auf dem Anker selbst: der zweite Klick eines
    /// Doppelklicks (Maße an der Fläche) muss die Fläche treffen, nicht die Leiste
    void place()
    {
        if (!panel || !viewer || !panel->isVisible()) {
            return;
        }
        const QPoint p = viewer->toQPoint(viewer->getPointOnViewport(SbVec3f(float(anchor.x), float(anchor.y), float(anchor.z))));
        const QSizeF s = content->sizeHint();
        const QRectF view = viewer->scene()->sceneRect();
        constexpr qreal gap = 24, top = 150, bottom = 90;  // Abstand zum Punkt; oben Toolbar, unten Timeline frei
        const qreal x = std::clamp<qreal>(p.x() - s.width() / 2, view.left() + 12, view.right() - s.width() - 12);
        const qreal above = p.y() - gap - s.height();
        const qreal y = above >= view.top() + top ? above : std::min<qreal>(p.y() + gap, view.bottom() - s.height() - bottom);
        panel->setGeometry(QRectF(x, y, s.width(), s.height()));
    }

    Base::Vector3d anchor;
    QPointer<Gui::View3DInventorViewer> viewer;
    QPointer<Gui::Shell::GlassPanel> panel;
    QWidget* content = nullptr;
    DesignGui::CameraFollow follow {[this] { place(); }};
};

/// Schnittansicht: das Modell an einer Ebene oder ebenen Fläche aufschneiden (nochmal: Schnitt aufheben)
void toggleSection(App::Document* doc)
{
    auto gdoc = Gui::Application::Instance->getDocument(doc);
    auto view = gdoc ? dynamic_cast<Gui::View3DInventor*>(gdoc->getActiveView()) : nullptr;
    if (!view) {
        return;
    }
    Gui::View3DInventorViewer* viewer = view->getViewer();
    if (viewer->hasClippingPlane()) {
        viewer->toggleClippingPlane(0);
        return;
    }
    gp_Pln pln;
    bool found = false;
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        const auto& names = sel.getSubNames();
        const Part::TopoShape s = Part::Feature::getTopoShape(
            sel.getObject(), Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform | Part::ShapeOption::NeedSubElement,
            names.empty() ? nullptr : names.front().c_str());
        TopExp_Explorer face(s.getShape(), TopAbs_FACE);
        if (face.More()) {
            BRepAdaptor_Surface surface(TopoDS::Face(face.Current()));
            if (surface.GetType() == GeomAbs_Plane) {
                pln = surface.Plane();
                found = true;
                break;
            }
        }
    }
    if (!found) {
        toolHint(T("Section Analysis"),
                                 T("Select a plane or a planar face to cut the model at."));
        return;
    }
    const gp_Pnt o = pln.Location();
    const gp_Dir n = pln.Axis().Direction();
    const Base::Placement placement(Base::Vector3d(o.X(), o.Y(), o.Z()),
                                    Base::Rotation(Base::Vector3d(0, 0, 1), Base::Vector3d(n.X(), n.Y(), n.Z())));
    Gui::Selection().clearSelection();
    viewer->toggleClippingPlane(1, false, true, placement);  // ohne FreeCADs Ziehgriffe: die Ebene legt die Auswahl fest
}

/// Ebene durch eine gerade Kante unter einem Winkel zur Bezugsebene (Fläche an der Kante, Skizzenebene oder gewählte Ebene)
class TaskAnglePlane: public Gui::TaskView::TaskDialog
{
public:
    /// axisPoint/axisDir: Kantenmitte und -richtung in den lokalen Koordinaten der Bezugsebene; a: Startwinkel in Grad
    TaskAnglePlane(App::DocumentObject* plane, Base::Vector3d axisPoint, Base::Vector3d axisDir, double a = 45.0)
        : plane(plane)
        , point(axisPoint)
        , dir(axisDir)
    {
        auto w = new QWidget;
        w->setWindowTitle(T("Plane at Angle"));
        auto form = new QFormLayout(w);
        auto angle = new Gui::QuantitySpinBox;
        angle->setUnit(Base::Unit::Angle);
        angle->setRange(-360, 360);
        angle->setValue(Base::Quantity(a, Base::Unit::Angle));
        form->addRow(T("Angle"), angle);
        addTaskBox(w, false);
        QObject::connect(angle, qOverload<double>(&Gui::QuantitySpinBox::valueChanged), [this](double a) { setAngle(a); });
        setAngle(a);
    }
    QDialogButtonBox::StandardButtons getStandardButtons() const override
    {
        return QDialogButtonBox::Ok | QDialogButtonBox::Cancel;
    }
    bool accept() override
    {
        plane->getDocument()->commitTransaction();
        return true;
    }
    bool reject() override
    {
        App::Document* doc = plane->getDocument();
        doc->abortTransaction();
        doc->recompute();
        return true;
    }

private:
    void setAngle(double a)
    {
        // Ursprung in der Kantenmitte (Ebene mittig an der Kante), um die Kante gedreht. Achse und Winkel bleiben so in
        // AttachmentOffset stehen und lassen sich beim Nachbearbeiten wieder auslesen (getRawValue, auch bei 0°)
        auto offset = static_cast<App::PropertyPlacement*>(plane->getPropertyByName("AttachmentOffset"));
        offset->setValue(Base::Placement(point, Base::Rotation(dir, a * M_PI / 180.0)));
        plane->getDocument()->recompute();
    }
    App::DocumentObject* plane;
    Base::Vector3d point, dir;
};

void startAnglePlane(App::Document* doc)
{
    App::DocumentObject* edgeObj = nullptr;
    std::string edgeName;
    App::DocumentObject* ref = nullptr;
    std::string refName;
    for (auto& sel : Gui::Selection().getSelectionEx()) {
        App::DocumentObject* obj = sel.getObject();
        const auto& names = sel.getSubNames();
        if (names.empty() && isPlane(obj)) {
            ref = obj;
        }
        else if (names.empty() && obj->isDerivedFrom<App::Line>()) {
            edgeObj = obj;  // Ursprungsachse
        }
        for (const auto& name : names) {
            if (name.rfind("Edge", 0) == 0 && !edgeObj) {
                edgeObj = obj;
                edgeName = name;
            }
            else if (name.rfind("Face", 0) == 0 && isPlanarFace(obj, name)) {
                ref = obj;
                refName = name;
            }
        }
    }
    gp_Pnt p0;
    gp_Dir d0;
    bool line = false;
    if (edgeObj) {
        const TopoDS_Shape s = Part::Feature::getTopoShape(edgeObj, Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform
                                                                         | Part::ShapeOption::NeedSubElement,
                                                           edgeName.empty() ? nullptr : edgeName.c_str())
                                   .getShape();
        TopExp_Explorer e(s, TopAbs_EDGE);
        if (e.More()) {
            BRepAdaptor_Curve c(TopoDS::Edge(e.Current()));
            if (c.GetType() == GeomAbs_Line) {
                p0 = c.Value((c.FirstParameter() + c.LastParameter()) / 2);  // Mitte (Ursprungsachsen: 0)
                d0 = c.Line().Direction();
                line = true;
            }
        }
    }
    if (!line) {
        toolHint(T("Plane at Angle"),
                                 T("Select a straight edge, sketch line or axis (and optionally the "
                                   "plane or face to measure the angle from)."));
        return;
    }
    // Bezugsebene: gewählt, sonst die Skizzenebene, eine ebene Fläche an der Kante oder XY
    if (!ref) {
        if (edgeObj->isDerivedFrom<Part::Part2DObject>()) {
            ref = static_cast<Part::Part2DObject*>(edgeObj)->AttachmentSupport.getValue();
            const auto& subs = static_cast<Part::Part2DObject*>(edgeObj)->AttachmentSupport.getSubValues();
            refName = subs.empty() ? std::string() : subs.front();
        }
        else if (auto body = freecad_cast<Design::Body*>(edgeObj)) {
            const TopoDS_Shape edge = body->Shape.getShape().getSubShape(edgeName.c_str(), true);
            TopTools_IndexedDataMapOfShapeListOfShape adjacency;
            TopExp::MapShapesAndAncestors(body->Shape.getShape().getShape(), TopAbs_EDGE, TopAbs_FACE, adjacency);
            const int idx = adjacency.FindIndex(edge);
            if (idx > 0) {
                for (TopTools_ListOfShape::Iterator it(adjacency(idx)); it.More(); it.Next()) {
                    const std::string name = elementName(body->Shape.getShape().getShape(), it.Value());
                    if (isPlanarFace(body, name)) {
                        ref = body;
                        refName = name;
                        break;
                    }
                }
            }
        }
        if (!ref) {
            ref = activeContainer(doc)->getOrigin()->getXY();
        }
    }
    stableRef(ref, refName);
    doc->openTransaction("Plane at Angle");
    App::DocumentObject* plane = doc->addObject("PartDesign::Plane", "Plane");
    auto attach = plane->getExtensionByType<Part::AttachExtension>();
    attach->AttachmentSupport.setValue(ref, std::vector<std::string> {refName});
    attach->MapMode.setValue("FlatFace");
    Design::folder(Design::componentOf(ref), "Construction")->addObject(plane);
    plane->recomputeFeature();
    // Kante in lokale Koordinaten der befestigten (noch ungedrehten) Ebene umrechnen
    const Base::Placement inverse = static_cast<App::GeoFeature*>(plane)->Placement.getValue().inverse();
    Base::Vector3d point, dir;
    inverse.multVec(Base::Vector3d(p0.X(), p0.Y(), p0.Z()), point);
    inverse.getRotation().multVec(Base::Vector3d(d0.X(), d0.Y(), d0.Z()), dir);
    styleDatum(plane);  // erst danach: die Verschiebung zur Flächenmitte ersetzt TaskAnglePlane durch die Kantenmitte
    Gui::Selection().clearSelection();
    Gui::Control().showDialog(new TaskAnglePlane(plane, point, dir));
}

void startOffsetPlane(App::Document* doc)
{
    App::DocumentObject* support = nullptr;
    std::string element;
    auto selection = Gui::Selection().getSelectionEx();
    for (auto& sel : selection) {
        App::DocumentObject* obj = sel.getObject();
        const auto& subs = sel.getSubNames();
        if (isPlane(obj) && subs.empty()) {
            support = obj;
        }
        else if (obj && subs.size() == 1 && isPlanarFace(obj, subs.front())) {
            support = obj;
            element = subs.front();
        }
    }
    if (!support) {
        toolHint(T("Offset Plane"),
                                 T("Select a plane or a planar face first."));
        return;
    }
    stableRef(support, element);
    doc->openTransaction("Offset Plane");
    App::DocumentObject* plane = doc->addObject("PartDesign::Plane", "Plane");
    if (!plane) {
        doc->abortTransaction();
        return;
    }
    Design::folder(Design::componentOf(support), "Construction")->addObject(plane);
    static_cast<App::PropertyLinkSubList*>(plane->getPropertyByName("AttachmentSupport"))
        ->setValue(support, std::vector<std::string> {element});
    static_cast<App::PropertyEnumeration*>(plane->getPropertyByName("MapMode"))->setValue("FlatFace");

    styleDatum(plane);
    Gui::Selection().clearSelection();
    Gui::Control().showDialog(new TaskOffsetPlane(plane));
}

/// Doppelklick auf eine Konstruktionsebene im Browser (PartDesigns ViewProviderDatum ruft Design_EditConstruction):
/// Abstand bzw. Winkel ändern, beides steht in AttachmentOffset. Mittelebenen rechnen ihren Abstand selbst.
void editConstruction(App::Document* doc)
{
    const auto picked = Gui::Selection().getSelection(doc->getName());
    App::DocumentObject* plane = picked.size() == 1 ? picked.front().pObject : nullptr;
    auto offset = plane ? freecad_cast<App::PropertyPlacement*>(plane->getPropertyByName("AttachmentOffset")) : nullptr;
    if (!offset || !plane->getPropertyByName("Width") || std::string(plane->getNameInDocument()).rfind("Midplane", 0) == 0) {
        return;  // Achsen, Punkte: keine Werte zum Ändern
    }
    const Base::Placement value = offset->getValue();
    Base::Vector3d axis;
    double angle = 0;
    value.getRotation().getRawValue(axis, angle);
    Gui::Selection().clearSelection();
    doc->openTransaction("Edit Plane");
    if (value.getRotation().isIdentity() && axis.z > 0.999) {
        Gui::Control().showDialog(new TaskOffsetPlane(plane, value.getPosition().z));
    }
    else {
        Gui::Control().showDialog(new TaskAnglePlane(plane, value.getPosition(), axis, angle * 180.0 / M_PI));
    }
}

/// Oberste ebene Fläche eines Körpers (Normale nach oben, am höchsten), "" ohne
std::string topFace(Design::Body* body)
{
    std::string best;
    double height = -1e100;
    const Part::TopoShape shape = body->Shape.getShape();
    const auto faces = shape.getSubTopoShapes(TopAbs_FACE);
    for (size_t i = 0; i < faces.size(); ++i) {
        const TopoDS_Face& f = TopoDS::Face(faces[i].getShape());
        BRepAdaptor_Surface surface(f);
        if (surface.GetType() != GeomAbs_Plane) {
            continue;
        }
        gp_Dir n = surface.Plane().Axis().Direction();
        if (f.Orientation() == TopAbs_REVERSED) {
            n.Reverse();
        }
        GProp_GProps props;
        BRepGProp::SurfaceProperties(f, props);
        if (n.Z() > 0.99 && props.CentreOfMass().Z() > height) {
            height = props.CentreOfMass().Z();
            best = "Face" + std::to_string(i + 1);
        }
    }
    return best;
}
}  // namespace

namespace
{
/// Foto als Graustufen; ponytail: auf höchstens 1000 Pixel verkleinert (schnell, glättet Papierstruktur), feine Teile
/// brauchen ein näheres Foto
bool loadGray(const std::string& file, std::vector<std::uint8_t>& gray, int& w, int& h)
{
    QImage image(QString::fromStdString(file));
    if (image.isNull()) {
        return false;
    }
    if (std::max(image.width(), image.height()) > 1000) {
        image = image.scaled(1000, 1000, Qt::KeepAspectRatio, Qt::SmoothTransformation);
    }
    image = image.convertToFormat(QImage::Format_Grayscale8);
    w = image.width();
    h = image.height();
    gray.assign(size_t(w) * h, 0);
    for (int y = 0; y < h; ++y) {
        std::copy_n(image.constScanLine(y), w, gray.begin() + size_t(y) * w);
    }
    return true;
}
}  // namespace

bool DesignGui::photoSheet(const std::string& file)
{
    std::vector<std::uint8_t> gray;
    int w = 0, h = 0;
    return loadGray(file, gray, w, h) && PhotoContour::findSheet(gray, w, h).found;
}

double DesignGui::photoGrid(const std::string& file)
{
    std::vector<std::uint8_t> gray;
    int w = 0, h = 0;
    return loadGray(file, gray, w, h) ? PhotoContour::gridPeriod(gray, w, h, PhotoContour::partMask(gray, w, h)) : 0;
}

App::DocumentObject* DesignGui::photoToSketch(const std::string& file, double widthMm, double squareMm, bool all)
{
    App::Document* doc = App::GetApplication().getActiveDocument();
    std::vector<std::uint8_t> gray;
    int w = 0, h = 0;
    if (!doc || !loadGray(file, gray, w, h)) {
        toolHint(T("Photo to Sketch"), T("The photo could not be opened."));
        return nullptr;
    }
    double gridPx = 0;  // Rasterpapier: Maßstab aus der Kästchengröße
    if (squareMm > 0) {
        gridPx = PhotoContour::gridPeriod(gray, w, h, PhotoContour::partMask(gray, w, h));
        if (gridPx <= 0) {
            toolHint(T("Photo to Sketch"), T("No grid found on the paper. Type the width of the part instead."));
            return nullptr;
        }
    }
    // ohne Breite und Kästchen: ganzes A4-Blatt im Bild, entzerrt, Koordinaten schon in mm (y nach unten)
    const bool sheet = widthMm <= 0 && squareMm <= 0;
    const double others = all ? 0.05 : 0;
    const auto loops = sheet ? PhotoContour::outlinesOnSheet(gray, w, h, 210, 297, 0.4, others)
                             : PhotoContour::outlines(gray, w, h, 1.5, others);  // runde Löcher als Kreise
    if (loops.empty()) {
        toolHint(T("Photo to Sketch"), T("No part found. Lay it on plain paper that fills the photo and take the photo from straight above."));
        return nullptr;
    }
    double minX = 1e100, maxX = -1e100, maxY = -1e100;
    for (const auto& loop : loops) {
        if (loop.circle) {
            minX = std::min(minX, loop.c.centre.x - loop.c.radius);
            maxX = std::max(maxX, loop.c.centre.x + loop.c.radius);
            maxY = std::max(maxY, loop.c.centre.y + loop.c.radius);
        }
        for (const auto& p : loop.points) {
            minX = std::min(minX, p.x);
            maxX = std::max(maxX, p.x);
            maxY = std::max(maxY, p.y);
        }
    }
    const double scale = sheet ? 1.0 : gridPx > 0 ? squareMm / gridPx : widthMm / std::max(1e-9, maxX - minX);  // mm je Pixel
    widthMm = (maxX - minX) * scale;
    doc->openTransaction("Photo to Sketch");
    Sketcher::SketchObject* sketch = newSketch(activeContainer(doc));
    sketch->Label.setValue("Photo");
    int circles = 0;
    for (const auto& outline : loops) {
        const int first = sketch->getHighestCurveIndex() + 1;
        const auto mm = [&](const PhotoContour::Point& p) {
            return Base::Vector3d((p.x - minX) * scale, (maxY - p.y) * scale, 0);  // Bild-y nach unten, Skizze nach oben
        };
        if (outline.circle) {
            Part::GeomCircle circle;
            circle.setCenter(mm(outline.c.centre));
            circle.setRadius(outline.c.radius * scale);
            sketch->addGeometry(&circle);
            ++circles;
            continue;
        }
        const auto& loop = outline.points;
        for (size_t i = 0; i < loop.size(); ++i) {
            auto segment = std::make_unique<Part::GeomLineSegment>();
            segment->setPoints(mm(loop[i]), mm(loop[(i + 1) % loop.size()]));
            sketch->addGeometry(segment.get());
        }
        const int n = static_cast<int>(loop.size());
        for (int i = 0; i < n; ++i) {
            auto c = std::make_unique<Sketcher::Constraint>();
            c->Type = Sketcher::Coincident;
            c->First = first + i;
            c->FirstPos = Sketcher::PointPos::end;
            c->Second = first + (i + 1) % n;
            c->SecondPos = Sketcher::PointPos::start;
            sketch->addConstraint(std::move(c));
        }
    }
    doc->recompute();
    doc->commitTransaction();
    toolHint(T("Photo to Sketch"), T("Traced %1 outlines (%2 of them circles), %3 mm wide. Check the size with Measure, then extrude it.")
                                      .arg(loops.size())
                                      .arg(circles)
                                      .arg(widthMm));
    return sketch;
}

void DesignGui::dressUp(const std::string& kind, double size, bool all)
{
    App::Document* doc = App::GetApplication().getActiveDocument();
    if (!doc || Gui::Control().activeDialog()) {
        return;
    }
    if (kind == "Chamfer") {
        startDressUp(doc, "Design::Chamfer", "Chamfer", false, size, all);
    }
    else if (kind == "Shell") {  // gewählte Flächen offen, sonst ganz hohl
        startDressUp(doc, "Design::Shell", "Shell", true, size);
    }
    else {
        startDressUp(doc, "Design::Fillet", "Fillet", false, size, all);
    }
}

void DesignGui::moveBy(double x, double y, double z)
{
    App::Document* doc = App::GetApplication().getActiveDocument();
    if (!doc || Gui::Control().activeDialog()) {
        return;
    }
    auto bodies = selectedBodies();
    if (bodies.empty()) {  // nichts gewählt: der einzige sichtbare Körper
        for (auto obj : doc->getObjectsOfType(Design::Body::getClassTypeId())) {
            if (obj->Visibility.getValue()) {
                bodies.push_back(static_cast<Design::Body*>(obj));
            }
        }
        if (bodies.size() != 1) {
            toolHint(T("Move"), T("Select one or more bodies or a component first."));
            return;
        }
    }
    auto feature = static_cast<Design::Move*>(addFeature(doc, "Design::Move", "Move", bodies.front()));
    feature->Translation.setValue(Base::Vector3d(x, y, z));
    modifyBodies(feature, bodies);
    doc->recompute();
    startEditing(feature, false, nullptr);
}

void DesignGui::primitive(long type, double a, double b, double c)
{
    App::Document* doc = App::GetApplication().getActiveDocument();
    if (!doc || Gui::Control().activeDialog() || a <= 0 || b <= 0) {
        return;
    }
    startPrimitive(doc, type, [type, a, b, c](Design::Primitive* f) {
        if (type == 1) {
            f->Radius.setValue(a / 2);
            f->Height.setValue(b);
        }
        else {
            f->Length.setValue(a);
            f->Width.setValue(b);
            f->Height.setValue(c);
        }
    });
}

namespace
{
/// Fläche für Bohrungen per Satz: gewählte ebene Körperfläche, sonst Oberseite des gewählten oder einzigen sichtbaren
/// Körpers; false mit Hinweis, wenn es keine gibt
bool holeTarget(App::Document* doc, Design::Body*& body, std::string& face)
{
    body = nullptr;
    face.clear();
    for (const auto& sel : Gui::Selection().getSelectionEx()) {
        if (auto b = freecad_cast<Design::Body*>(const_cast<App::DocumentObject*>(sel.getObject()))) {
            body = b;
            for (const auto& name : sel.getSubNames()) {
                face = isPlanarFace(b, name) ? name : face;
            }
        }
    }
    if (!body) {
        std::vector<Design::Body*> shown;
        for (auto obj : doc->getObjectsOfType(Design::Body::getClassTypeId())) {
            if (obj->Visibility.getValue()) {
                shown.push_back(static_cast<Design::Body*>(obj));
            }
        }
        body = shown.size() == 1 ? shown.front() : nullptr;
    }
    if (body && face.empty()) {
        face = topFace(body);
    }
    if (!body || face.empty()) {
        toolHint(T("Hole"), T("Select the face (or the body) the holes go into."));
        return false;
    }
    return true;
}

/// Bohrung als ISO-Durchgangsloch size ("M3") oder mit diameter, durch alles
std::function<void(Design::Hole*)> holeSize(const std::string& size, double diameter)
{
    return [size, diameter](Design::Hole* hole) {
        hole->ThroughAll.setValue(true);
        if (!size.empty()) {
            hole->Standard.setValue("ISO metric");
            for (const auto& name : hole->Size.getEnumVector()) {
                if (name.rfind(size + "x", 0) == 0) {
                    hole->Size.setValue(name.c_str());
                    hole->Kind.setValue("Clearance hole");
                    return;
                }
            }
        }
        if (diameter > 0) {
            hole->Diameter.setValue(diameter);
        }
    };
}
}  // namespace

void DesignGui::patternHoles(bool circle, int count, const std::string& size, double diameter, double pitch)
{
    App::Document* doc = App::GetApplication().getActiveDocument();
    Design::Body* body = nullptr;
    std::string face;
    if (!doc || Gui::Control().activeDialog() || count < 2 || !holeTarget(doc, body, face)) {
        return;
    }
    const double nominal = size.empty() ? diameter : std::strtod(size.c_str() + 1, nullptr);
    holeOnFace(body, face, Base::Vector3d(), -1, holeSize(size, diameter),
               [circle, count, pitch, nominal](Sketcher::SketchObject* sketch, const Base::BoundBox3d& box) {
                   const Base::Vector3d centre(box.GetCenter().x, box.GetCenter().y, 0);
                   std::vector<Base::Vector3d> at;
                   if (circle) {  // erste Bohrung oben, dann gleichmäßig herum
                       for (int k = 0; k < count; ++k) {
                           const double a = M_PI / 2 + 2 * M_PI * k / count;
                           at.emplace_back(centre.x + pitch / 2 * std::cos(a), centre.y + pitch / 2 * std::sin(a), 0);
                       }
                   }
                   else {  // durch die Mitte entlang der längeren Seite; ohne Abstand gleichmäßig, 2 × Nennmaß vom Rand
                       const bool alongX = box.LengthX() >= box.LengthY();
                       const double length = alongX ? box.LengthX() : box.LengthY();
                       const double step = pitch > 0 ? pitch : (length - 4 * nominal) / (count - 1);
                       for (int k = 0; k < count; ++k) {
                           const double t = (k - (count - 1) / 2.0) * step;
                           at.push_back(alongX ? Base::Vector3d(centre.x + t, centre.y, 0) : Base::Vector3d(centre.x, centre.y + t, 0));
                       }
                   }
                   int construction = -1;
                   if (circle) {  // Lochkreis als Hilfskreis mit Durchmesser: im Skizzen-Bearbeiten änderbar
                       Part::GeomCircle guide;
                       guide.setCenter(centre);
                       guide.setRadius(pitch / 2);
                       construction = sketch->addGeometry(&guide, true);
                       auto d = std::make_unique<Sketcher::Constraint>();
                       d->Type = Sketcher::Diameter;
                       d->First = construction;
                       d->setValue(pitch);
                       sketch->addConstraint(std::move(d));
                   }
                   for (int k = 0; k < count; ++k) {
                       Base::Vector3d p = at[k];
                       const Part::GeomPoint point(p);
                       int index = 0;
                       if (k == 0) {
                           sketch->setGeometry(0, &point);
                       }
                       else {
                           index = sketch->addGeometry(&point);
                       }
                       if (circle) {
                           auto on = std::make_unique<Sketcher::Constraint>();
                           on->Type = Sketcher::PointOnObject;
                           on->First = index;
                           on->FirstPos = Sketcher::PointPos::start;
                           on->Second = construction;
                           sketch->addConstraint(std::move(on));
                       }
                       else {
                           dimensionHolePoint(sketch, index, p, {}, 0);  // Randabstände, als Reihe gebunden
                       }
                   }
               });
}

void DesignGui::cornerHoles(const std::string& size, double diameter, double offset)
{
    App::Document* doc = App::GetApplication().getActiveDocument();
    Design::Body* body = nullptr;
    std::string face;
    if (!doc || Gui::Control().activeDialog() || !holeTarget(doc, body, face)) {
        return;
    }
    holeOnFace(body, face, Base::Vector3d(), offset, holeSize(size, diameter));
}

void DesignGui::explainProblems()
{
    App::Document* doc = App::GetApplication().getActiveDocument();
    if (!doc) {
        return;
    }
    // gewählt: nur dessen Probleme (ein Körper auch die seiner Schritte), sonst alle
    const auto chosen = Gui::Selection().getObjectsOfType(App::DocumentObject::getClassTypeId(), doc->getName());
    const auto relevant = [&chosen](App::DocumentObject* obj) {
        if (chosen.empty() || std::ranges::find(chosen, obj) != chosen.end()) {
            return true;
        }
        auto feature = freecad_cast<Design::Feature*>(obj);
        return feature && std::ranges::any_of(chosen, [feature](App::DocumentObject* c) {
                   return std::ranges::find(feature->Bodies.getValues(), c) != feature->Bodies.getValues().end();
               });
    };
    QStringList lines;
    std::vector<App::DocumentObject*> marked;
    for (const auto& [obj, text] : Design::problems(doc)) {
        if (relevant(obj) && lines.size() < 3) {
            lines << QStringLiteral("%1: %2").arg(QString::fromUtf8(obj->Label.getValue()), T(text.c_str()));
            marked.push_back(obj);
        }
    }
    // B10: verletzte Regeln der Notizen (DesignNotes) gehören dazu, ohne Auswahl
    if (chosen.empty()) {
        try {
            Base::PyGILStateLocker lock;
            const std::string broken = Base::Interpreter().runStringWithKey(
                ("import FreeCAD as App, DesignNotes\n_d = App.getDocument('" + std::string(doc->getName())
                 + "')\n_r = '\\n'.join('%s ⚠ %s' % (l, p) for n, l, p in DesignNotes.update(_d, goals=False))").c_str(), "_r");
            for (const QString& line : QString::fromStdString(broken).split(QLatin1Char('\n'), Qt::SkipEmptyParts)) {
                if (lines.size() < 4) {
                    lines << T("Rule") + QStringLiteral(": ") + line;
                }
            }
        }
        catch (const Base::Exception&) {
        }
    }
    if (lines.isEmpty()) {
        // nichts rechnet falsch: rot ist dann der Überhang der Druckansicht
        lines << (DesignGui::printView() ? T("Red stripes in the Print View are overhangs that need supports. Suggest "
                                             "Orientation or a teardrop hole can avoid them.")
                                         : T("Nothing is red: every step computes."));
    }
    else {
        Gui::Selection().clearSelection();
        for (auto obj : marked) {
            Gui::Selection().addSelection(doc->getName(), obj->getNameInDocument());
        }
    }
    toolHint(T("Why is this red?"), lines.join(QStringLiteral("\n")));
}

void DesignGui::showDependents()
{
    App::Document* doc = App::GetApplication().getActiveDocument();
    const auto chosen = doc ? Gui::Selection().getObjectsOfType(App::DocumentObject::getClassTypeId(), doc->getName())
                            : std::vector<App::DocumentObject*>();
    if (chosen.empty()) {
        toolHint(T("What depends on this?"), T("Select a sketch, plane, step or body first."));
        return;
    }
    App::DocumentObject* obj = chosen.front();
    const auto users = Design::dependents(obj);
    const QString name = QString::fromUtf8(obj->Label.getValue());
    if (users.empty()) {
        toolHint(T("What depends on this?"), T("Nothing uses %1: you can change or delete it freely.").arg(name));
        return;
    }
    QStringList labels;
    Gui::Selection().clearSelection();
    for (auto user : users) {
        labels << QString::fromUtf8(user->Label.getValue());
        Gui::Selection().addSelection(doc->getName(), user->getNameInDocument());  // im Browser und im Modell markiert
    }
    toolHint(T("What depends on this?"), T("%1 is used by: %2").arg(name, labels.join(QStringLiteral(", "))));
}

/// 12.7: Stückliste der Normteile (Schrauben, Muttern, Lager …) im Design, zum Kopieren in eine Tabelle.
/// Muster und Spiegeln von Körpern zählen mit (Design::partsList). ponytail: ein Feature-Muster eines eingefügten
/// Normteils (Join) zählt als ein Stück
void showPartsList(App::Document* doc)
{
    const std::map<std::string, int> count = Design::partsList(doc);
    if (count.empty()) {
        toolHint(T("Parts List"), T("This design has no standard parts yet. Add some with Standard Part."));
        return;
    }
    QDialog dlg(Gui::getMainWindow());
    dlg.setWindowTitle(T("Parts List"));
    dlg.setMinimumWidth(420);
    auto lay = new QVBoxLayout(&dlg);
    auto table = new QTableWidget(int(count.size()), 2);
    table->setHorizontalHeaderLabels({T("Qty"), T("Part")});
    table->verticalHeader()->hide();
    table->horizontalHeader()->setStretchLastSection(true);
    table->setEditTriggers(QAbstractItemView::NoEditTriggers);
    table->setAccessibleName(T("Parts List"));
    QStringList lines {T("Qty") + QLatin1Char('\t') + T("Part")};
    int row = 0;
    for (const auto& [name, n] : count) {
        // Bezeichnung übersetzen: Normnummern bleiben, Wörter wie "Ball bearing" werden "Kugellager"
        QString text = QString::fromStdString(name);
        for (const char* word : {"Heat-set insert", "Ball bearing", "Disc magnet", "Block magnet", "Aluminum profile"}) {
            text.replace(QLatin1String(word), T(word));
        }
        table->setItem(row, 0, new QTableWidgetItem(QString::number(n)));
        table->setItem(row, 1, new QTableWidgetItem(text));
        lines << QString::number(n) + QLatin1Char('\t') + text;
        ++row;
    }
    table->resizeColumnToContents(0);
    lay->addWidget(table);
    auto buttons = new QDialogButtonBox(QDialogButtonBox::Close);
    auto copy = buttons->addButton(T("Copy"), QDialogButtonBox::ActionRole);
    QObject::connect(copy, &QPushButton::clicked, &dlg, [lines] {
        QGuiApplication::clipboard()->setText(lines.join(QLatin1Char('\n')) + QLatin1Char('\n'));  // Tabulatoren: Spalten
    });
    QObject::connect(buttons, &QDialogButtonBox::rejected, &dlg, &QDialog::reject);
    lay->addWidget(buttons);
    dlg.exec();
}

/// E17 Fingerzinken an allen Stößen der gewählten Platten, ohne Wahl aller sichtbaren
void startFingerJoints(App::Document* doc)
{
    std::vector<Design::Body*> bodies = selectedBodies();
    if (bodies.size() < 2) {
        bodies.clear();
        for (auto obj : doc->getObjectsOfType(Design::Body::getClassTypeId())) {
            auto b = static_cast<Design::Body*>(obj);
            const Part::TopoShape shape = b->Shape.getShape();
            if (b->Visibility.getValue() && Design::stateAtMarker(b) && !shape.isNull()
                && shape.countSubShapes(TopAbs_SOLID) == 1 && Design::laserCheck(shape).notFlat.empty()) {
                bodies.push_back(b);
            }
        }
    }
    if (bodies.size() < 2) {
        toolHint(T("Finger Joints"), T("Select two or more flat plates that meet at their edges, like the walls of a box."));
        return;
    }
    doc->openTransaction("Finger Joints");
    try {
        startEditing(Design::makeFingerJoints(bodies), false, nullptr);
    }
    catch (const Base::ValueError& e) {
        doc->abortTransaction();
        toolHint(T("Finger Joints"), T(e.what()));
    }
}

/// E17 Scheiben für den Laser: ein neuer Körper aus Platten, gestapelt oder gesteckt; das Original wird ausgeblendet
void startSlices(App::Document* doc)
{
    const auto bodies = selectedBodies();
    if (bodies.size() != 1) {
        toolHint(T("Slice for Laser"), T("Select one body to cut into flat plates."));
        return;
    }
    Design::Body* source = bodies.front();
    auto feature = static_cast<Design::Slices*>(addFeature(doc, "Design::Slices", "Slices", source));
    auto copy = static_cast<Design::Body*>(doc->addObject("Design::Body", "Body"));
    copy->Label.setValue(std::string(source->Label.getValue()) + " Slices");
    copyLook(source, copy);
    Design::folder(Design::componentOf(source), "Bodies")->addObject(copy);
    copy->Tip.setValue(feature);
    feature->SourceBodies.setValues({source});
    feature->SourceFeatures.setValues({Design::stateAtMarker(source)});
    feature->Bodies.setValues({copy});
    source->Visibility.setValue(false);  // die Scheiben liegen im Original
    doc->recompute();
    startEditing(feature, false, nullptr);
}

/// E17 Laser: die Platten (gewählte Körper, sonst alle sichtbaren) flach aufs Blatt gelegt als DXF, um die halbe
/// Schnittbreite versetzt (DesignLaser); je Dicke und Blatt eine Datei
void exportForLaser(App::Document* doc)
{
    const std::string pyDoc = "App.getDocument('" + std::string(doc->getName()) + "')";
    std::string objs = "None";
    if (const auto chosen = selectedBodies(); !chosen.empty()) {
        objs = "[";
        for (auto b : chosen) {
            objs += pyDoc + ".getObject('" + b->getNameInDocument() + "'),";
        }
        objs += "]";
    }
    const QString file0 = QString::fromUtf8(doc->FileName.getValue());
    const QDir dir = file0.isEmpty() ? QDir::home() : QFileInfo(file0).absoluteDir();
    QString file = QFileDialog::getSaveFileName(Gui::getMainWindow(), T("Export for Laser"),
                                                dir.filePath(QString::fromUtf8(doc->Label.getValue()) + QStringLiteral(".dxf")),
                                                T("DXF for the laser (*.dxf)"));
    if (file.isEmpty()) {
        return;
    }
    if (QFileInfo(file).suffix().toLower() != QLatin1String("dxf")) {
        file += QStringLiteral(".dxf");
    }
    QString path = file;
    path.replace(QLatin1Char('\\'), QStringLiteral("\\\\")).replace(QLatin1Char('\''), QStringLiteral("\\'"));
    try {
        std::string result;
        {
            Gui::Shell::BusyScope busy(T("Laying out the plates …"));
            Base::PyGILStateLocker lock;
            result = Base::Interpreter().runStringWithKey(
                ("import FreeCAD as App, DesignLaser\n_w, _s = DesignLaser.write(" + pyDoc + ", '" + path.toStdString() + "', "
                 + objs + ")\n_r = '%d|%d|%d' % (len(_w), sum(n for _, _, n in _w), len(_s))").c_str(), "_r");
        }
        const QStringList n = QString::fromStdString(result).split(QLatin1Char('|'));
        QString done = n.value(0) == QLatin1String("1") ? T("%1 plates for the laser saved to %2").arg(n.value(1), file)
                                                        : T("%1 plates on %2 sheets for the laser saved next to %3").arg(n.value(1), n.value(0), file);
        if (n.value(2) != QLatin1String("0")) {
            done += QLatin1Char(' ') + T("(%1 parts are not flat and were left out)").arg(n.value(2));
        }
        notify(done);
    }
    catch (const Base::Exception& e) {
        QMessageBox::warning(Gui::getMainWindow(), T("Export for Laser"), T(e.what()));
    }
}

/// D16 Veröffentlichen-Paket: ein Klick legt neben der Design-Datei einen Ordner und dasselbe als ZIP für Printables
/// und MakerWorld an (DesignPublish: 3MF je Teil, Bilder, Beschreibung) und öffnet den Ordner
void publishPackage(App::Document* doc)
{
    const std::string pyDoc = "App.getDocument('" + std::string(doc->getName()) + "')";
    try {
        std::string result;
        {
            Base::PyGILStateLocker lock;
            if (Base::Interpreter().runStringWithKey(
                    ("import FreeCAD as App, DesignPublish; _r = str(len(DesignPublish.parts(" + pyDoc + ")))").c_str(), "_r")
                == "0") {
                toolHint(T("Publish Package"), T("There is nothing to print in this design. Standard parts are bought, so they get no file."));
                return;
            }
        }
        {
            Gui::Shell::BusyScope busy(T("Packing the design for publishing …"));
            Base::PyGILStateLocker lock;
            result = Base::Interpreter().runStringWithKey(
                ("import FreeCAD as App, DesignPublish, DesignSheet; _d = " + pyDoc
                 + "; _r = DesignPublish.publish(_d, DesignPublish.target(_d, DesignSheet.german()))"
                   "; _r = '%d|%d|%s' % (_r['parts'], _r['images'], _r['folder'])").c_str(), "_r");
        }
        const QString all = QString::fromStdString(result);
        const QString folder = all.section(QLatin1Char('|'), 2);  // der Pfad zuletzt: darf selbst | enthalten
        QDesktopServices::openUrl(QUrl::fromLocalFile(folder));
        notify(T("%1 parts and %2 pictures for publishing saved to %3 (and as ZIP next to it)")
                   .arg(all.section(QLatin1Char('|'), 0, 0), all.section(QLatin1Char('|'), 1, 1), folder));
    }
    catch (const Base::Exception& e) {
        QMessageBox::warning(Gui::getMainWindow(), T("Publish Package"), T(e.what()));
    }
}

/// D15 Zum Ansehen senden: eine HTML-Datei mit Modell und Betrachter (DesignReview), läuft offline in jedem Browser
void sendForReview(App::Document* doc)
{
    const std::string pyDoc = "App.getDocument('" + std::string(doc->getName()) + "')";
    const auto hex = [](const QString& s) { return QString::fromLatin1(s.toUtf8().toHex()).toStdString(); };
    QString suggestion;
    try {
        Base::PyGILStateLocker lock;
        if (Base::Interpreter().runStringWithKey(
                ("import FreeCAD as App, DesignPublish; _r = str(len(DesignPublish.groups(" + pyDoc + ")))").c_str(), "_r")
            == "0") {
            toolHint(T("Send for Review"), T("There is no visible body to send."));
            return;
        }
        suggestion = QString::fromStdString(Base::Interpreter().runStringWithKey(
            ("import FreeCAD as App, DesignReview, DesignSheet; _r = DesignReview.target(" + pyDoc + ", DesignSheet.german())").c_str(),
            "_r"));
    }
    catch (const Base::Exception& e) {
        QMessageBox::warning(Gui::getMainWindow(), T("Send for Review"), QString::fromUtf8(e.what()));
        return;
    }
    QString file = QFileDialog::getSaveFileName(Gui::getMainWindow(), T("Send for Review"), suggestion,
                                                T("Review file for any browser (*.html)"));
    if (file.isEmpty()) {
        return;
    }
    if (!file.endsWith(QLatin1String(".html"), Qt::CaseInsensitive)) {
        file += QStringLiteral(".html");
    }
    try {
        Gui::Shell::BusyScope busy(T("Writing the review file …"));
        Base::PyGILStateLocker lock;
        Base::Interpreter().runString(("import FreeCAD as App, DesignReview, DesignSheet\nDesignReview.export(" + pyDoc
                                       + ", bytes.fromhex('" + hex(file) + "').decode(), DesignSheet.german())")
                                          .c_str());
        notify(T("Saved to %1. Send it by mail or messenger: it opens in any browser, without MyCAD. When it comes back with "
                 "notes, drag it into MyCAD.")
                   .arg(file));
    }
    catch (const Base::Exception& e) {
        QMessageBox::warning(Gui::getMainWindow(), T("Send for Review"), pythonMessage(e));
    }
}

/// 12.5 Werkstattblatt: ein Blatt je Körper (die gewählten, sonst alle sichtbaren ohne Normteile) als PDF oder DXF
/// (DesignSheet); das PDF öffnet danach im Standardbetrachter (im Flatpak über das Portal)
void showWorkshopSheet(App::Document* doc)
{
    const std::string pyDoc = "App.getDocument('" + std::string(doc->getName()) + "')";
    std::string objs = "None";
    if (const auto chosen = selectedBodies(); !chosen.empty()) {
        objs = "[";
        for (auto b : chosen) {
            objs += pyDoc + ".getObject('" + b->getNameInDocument() + "'),";
        }
        objs += "]";
    }
    try {
        Base::PyGILStateLocker lock;
        const std::string count = Base::Interpreter().runStringWithKey(
            ("import FreeCAD as App, DesignSheet\n_r = str(len(DesignSheet.drawing_bodies(" + pyDoc + ", " + objs + ")))").c_str(), "_r");
        if (count == "0") {
            toolHint(T("Workshop Sheet"), T("There is no body for a workshop sheet. Standard parts are bought, so they get none."));
            return;
        }
    }
    catch (const Base::Exception& e) {
        QMessageBox::warning(Gui::getMainWindow(), T("Workshop Sheet"), QString::fromUtf8(e.what()));
        return;
    }
    const QString file0 = QString::fromUtf8(doc->FileName.getValue());
    const QDir dir = file0.isEmpty() ? QDir::home() : QFileInfo(file0).absoluteDir();
    const QStringList filters = {T("PDF to print (*.pdf)"), T("DXF for CAD and laser (*.dxf)")};
    QString filter = filters.first();
    QString file = QFileDialog::getSaveFileName(Gui::getMainWindow(), T("Workshop Sheet"),
                                                dir.filePath(QString::fromUtf8(doc->Label.getValue()) + QStringLiteral(".pdf")),
                                                filters.join(QStringLiteral(";;")), &filter);
    if (file.isEmpty()) {
        return;
    }
    QString suffix = QFileInfo(file).suffix().toLower();
    if (suffix != QLatin1String("pdf") && suffix != QLatin1String("dxf")) {
        suffix = filter == filters.last() ? QStringLiteral("dxf") : QStringLiteral("pdf");
        file += QLatin1Char('.') + suffix;
    }
    QString path = file;
    path.replace(QLatin1Char('\\'), QStringLiteral("\\\\")).replace(QLatin1Char('\''), QStringLiteral("\\'"));
    try {
        std::string written;
        {
            Gui::Shell::BusyScope busy(T("Drawing the workshop sheet …"));
            Base::PyGILStateLocker lock;
            written = Base::Interpreter().runStringWithKey(
                ("import FreeCAD as App, DesignSheet\n_r = str(len(DesignSheet.write(" + pyDoc + ", '" + path.toStdString()
                 + "', " + objs + ")))").c_str(), "_r");
        }
        if (suffix == QLatin1String("pdf")) {
            QDesktopServices::openUrl(QUrl::fromLocalFile(file));
        }
        notify(written == "1" ? T("Workshop sheet saved to %1").arg(file)
                              : T("%1 workshop sheets saved next to %2").arg(QString::fromStdString(written), file));
    }
    catch (const Base::Exception& e) {
        QMessageBox::warning(Gui::getMainWindow(), T("Workshop Sheet"), QString::fromUtf8(e.what()));
    }
}

/// C12 Nachmessen: runde Maße der gedruckten Teile (Kennungen wie auf dem Werkstattblatt) mit dem Messschieber messen
/// und eintragen; MyCAD lernt daraus, um wie viel Bohrungen und Wellen anders herauskommen (DesignCalibrate.learn), und
/// zeichnet Druck-Passungen, Druck-Gewinde und Einschmelzmuttern ab dann so, dass sie gedruckt stimmen. USB-Messschieber
/// tippen wie eine Tastatur: Enter springt in die nächste Zeile
namespace
{
QString compensationText()
{
    Base::PyGILStateLocker lock;
    const std::string r = Base::Interpreter().runStringWithKey(
        "import DesignCalibrate as C\n"
        "_m = C.measurements()\n"
        "_r = '%d|%d|%.3f|%.3f|%d|%.3f' % (sum(1 for m in _m if m[0] is True), sum(1 for m in _m if m[0] is False), "
        "C.compensation(5, True), C.compensation(8, False), sum(1 for m in _m if m[0] == 'w'), C.gear_span())", "_r");
    const QStringList v = QString::fromStdString(r).split(QLatin1Char('|'));
    const bool round = v.size() == 6 && (v[0] != QLatin1String("0") || v[1] != QLatin1String("0"));
    const bool gears = v.size() == 6 && v[4] != QLatin1String("0");
    if (!round && !gears) {
        return T("No measurements yet: holes, shafts and gears are drawn as they are.");
    }
    const auto mm = [](const QString& s) {
        const double d = s.toDouble();
        return (d >= 0 ? QStringLiteral("+") : QString()) + QLocale().toString(d, 'f', 2) + QStringLiteral(" mm");
    };
    QStringList text;
    if (round) {
        text << T("Learned from %1 holes and %2 shafts. A Ø5 hole is drawn %3, a Ø8 shaft %4, so they print true.")
                    .arg(v[0], v[1], mm(v[2]), mm(v[3]));
    }
    if (gears) {  // F8: W_k über die Zähne
        text << T("From %1 gears: the span over the teeth prints %2, gear teeth are drawn that much thinner.")
                    .arg(v[4], mm(v[5]));
    }
    return text.join(QLatin1Char(' '));
}
}  // namespace

void showMeasurePrint(App::Document* doc)
{
    std::string json;
    try {
        Base::PyGILStateLocker lock;
        json = Base::Interpreter().runStringWithKey(
            ("import json, FreeCAD as App, DesignSheet\n_r = json.dumps(DesignSheet.measurable(App.getDocument('"
             + std::string(doc->getName()) + "')))").c_str(), "_r");
    }
    catch (const Base::Exception& e) {
        QMessageBox::warning(Gui::getMainWindow(), T("Measure the Print"), QString::fromUtf8(e.what()));
        return;
    }
    const QJsonArray rows = QJsonDocument::fromJson(QByteArray::fromStdString(json)).array();
    if (rows.isEmpty()) {
        toolHint(T("Measure the Print"), T("There is nothing round to measure: no holes, fits or threads on the visible bodies."));
        return;
    }
    QDialog dlg(Gui::getMainWindow());
    dlg.setWindowTitle(T("Measure the Print"));
    dlg.setMinimumWidth(620);
    auto lay = new QVBoxLayout(&dlg);
    auto intro = new QLabel(T("Measure the printed part with a caliper and type what you measure, or send it from a USB "
                              "caliper. Enter jumps to the next row. The IDs are the same as on the workshop sheet."));
    intro->setWordWrap(true);
    lay->addWidget(intro);
    auto table = new QTableWidget(int(rows.size()), 5);
    table->setObjectName(QStringLiteral("MeasureTable"));
    table->setHorizontalHeaderLabels({T("ID"), T("Body"), T("Feature"), T("Drawn"), T("Measured")});
    table->verticalHeader()->hide();
    // die übrigen Spalten nach Inhalt und Kopf, beim Anzeigen: resizeColumnsToContents vorher maß noch ohne das
    // Stylesheet, Körper, Gezeichnet und Gemessen waren dann abgeschnitten („P…“, „4…“)
    for (int c : {0, 1, 3, 4}) {
        table->horizontalHeader()->setSectionResizeMode(c, QHeaderView::ResizeToContents);
    }
    table->horizontalHeader()->setSectionResizeMode(2, QHeaderView::Stretch);
    table->setAccessibleName(T("Measure the Print"));
    for (int i = 0; i < rows.size(); ++i) {
        const QJsonObject r = rows[i].toObject();
        const auto fixed = [](const QString& text) {
            auto item = new QTableWidgetItem(text);
            item->setFlags(item->flags() & ~Qt::ItemIsEditable);
            return item;
        };
        table->setItem(i, 0, fixed(r[QStringLiteral("id")].toString()));
        table->setItem(i, 1, fixed(r[QStringLiteral("label")].toString()));
        table->setItem(i, 2, fixed(r[QStringLiteral("text")].toString()));
        table->setItem(i, 3, fixed(QLocale().toString(r[QStringLiteral("diameter")].toDouble(), 'f', 2)));
        table->setItem(i, 4, new QTableWidgetItem());
    }
    // Enter im Feld übernimmt und öffnet das Feld der nächsten Zeile: ein Messschieber nach dem anderen Wert
    QObject::connect(table, &QTableWidget::itemChanged, table, [table](QTableWidgetItem* item) {
        if (item->column() == 4 && !item->text().trimmed().isEmpty() && item->row() + 1 < table->rowCount()) {
            QTimer::singleShot(0, table, [table, row = item->row() + 1] {
                table->setCurrentCell(row, 4);
                table->editItem(table->item(row, 4));
            });
        }
    });
    // die Zeile zeigt ihren Körper im Modell
    const std::string docName = doc->getName();
    QObject::connect(table, &QTableWidget::currentCellChanged, table, [rows, docName](int row, int, int, int) {
        if (row >= 0 && row < rows.size()) {
            Gui::Selection().clearSelection();
            Gui::Selection().addSelection(docName.c_str(), rows[row].toObject()[QStringLiteral("body")].toString().toUtf8().constData());
        }
    });
    lay->addWidget(table);
    auto state = new QLabel(compensationText());
    state->setObjectName(QStringLiteral("MeasureState"));
    state->setWordWrap(true);
    lay->addWidget(state);
    auto buttons = new QDialogButtonBox(QDialogButtonBox::Close);
    auto learn = buttons->addButton(T("Learn"), QDialogButtonBox::AcceptRole);
    learn->setDefault(false);
    learn->setAutoDefault(false);  // Enter gehört dem Messfeld, nicht dem Knopf
    auto forget = buttons->addButton(T("Forget All Measurements"), QDialogButtonBox::ResetRole);
    forget->setAutoDefault(false);
    QObject::connect(forget, &QPushButton::clicked, &dlg, [state] {
        Base::PyGILStateLocker lock;
        Base::Interpreter().runString("import DesignCalibrate\nDesignCalibrate.forget()");
        state->setText(compensationText());
    });
    QObject::connect(learn, &QPushButton::clicked, &dlg, [&dlg, table, rows, state] {
        std::string list = "[";
        QStringList bad;
        for (int i = 0; i < table->rowCount(); ++i) {
            const QString text = table->item(i, 4)->text().trimmed();
            if (text.isEmpty()) {
                continue;
            }
            QString esc = text;
            esc.replace(QLatin1Char('\\'), QString()).replace(QLatin1Char('\''), QString());
            const QJsonObject r = rows[i].toObject();
            const bool span = r[QStringLiteral("span")].toBool();  // F8 Zahnweite eines Stirnrads
            list += "(" + std::string(span ? "'w'" : r[QStringLiteral("inner")].toBool() ? "True" : "False") + ", "
                + QString::number(r[QStringLiteral("diameter")].toDouble(), 'f', 4).toStdString()
                + ", C.parse_number('" + esc.toStdString() + "')),";
        }
        list += "]";
        if (list == "[]") {
            state->setText(T("Type at least one measured value."));
            return;
        }
        try {
            Base::PyGILStateLocker lock;
            const std::string skipped = Base::Interpreter().runStringWithKey(
                ("import DesignCalibrate as C\n_x = C.learn(" + list + ")\n"
                 "_r = str(len(_x['rejected']))").c_str(), "_r");
            QString text = compensationText();
            if (skipped != "0") {
                text += QLatin1Char(' ') + T("%1 values were skipped: not a number, or more than 1 mm off (wrong hole or a typo?).")
                                              .arg(QString::fromStdString(skipped));
            }
            state->setText(text);
            notify(text);
            if (skipped == "0") {
                dlg.accept();
            }
        }
        catch (const Base::Exception& e) {
            state->setText(QString::fromUtf8(e.what()));
        }
    });
    QObject::connect(buttons, &QDialogButtonBox::rejected, &dlg, &QDialog::reject);
    lay->addWidget(buttons);
    QTimer::singleShot(0, table, [table] {
        table->setCurrentCell(0, 4);
        table->editItem(table->item(0, 4));
    });
    dlg.exec();
}

/// 12.4: Testteil fürs Druckerprofil (DesignCalibrate) in einem neuen Design, mit einer Notiz, was zu tun ist. Geht
/// auch ohne offenes Design (von der Startseite und aus den Einstellungen)
class PrinterTestCommand: public DesignCommand
{
public:
    PrinterTestCommand()
        : DesignCommand("Design_PrinterTest", "Printer Test",
                        "Printer Test: print it once, then click in Settings what fit; fits, threads and the print view use it",
                        "Std_Print", "", [](App::Document*) { make(); })
    {}

protected:
    bool isActive() override
    {
        return !Gui::Control().activeDialog();
    }

private:
    static void make()
    {
        Gui::Application::Instance->commandManager().runCommandByName("Std_New");
        App::Document* doc = App::GetApplication().getActiveDocument();
        if (!doc) {
            return;
        }
        const auto hex = [](const QString& s) { return QString::fromLatin1(s.toUtf8().toHex()).toStdString(); };
        doc->Label.setValue(T("Printer Test").toStdString());
        doc->openTransaction("Printer Test");
        try {
            Base::Interpreter().runString(
                ("import DesignCalibrate, FreeCAD\nDesignCalibrate.make(FreeCAD.ActiveDocument, bytes.fromhex('"
                 + hex(QString::fromStdString(dxfTextFont())) + "').decode(), [bytes.fromhex(n).decode() for n in ('"
                 + hex(T("Fit Plate")) + "', '" + hex(T("Pin")) + "', '" + hex(T("Limits")) + "')])")
                    .c_str());
        }
        catch (const Base::Exception& e) {
            doc->abortTransaction();
            e.reportException();
            return;
        }
        auto note = static_cast<Design::Note*>(doc->addObject("Design::Note", "Note"));
        Design::folder(Design::root(doc, true), "Notes")->addObject(note);
        note->Text.setValue(T("Printer test\n"
                              "1. Print all three parts with your usual settings.\n"
                              "2. Push the pin into the holes: which is the first it slides into?\n"
                              "3. Look at the overhangs (30 to 70°) and walls (0.4 to 1.2 mm).\n"
                              "4. Settings › 3D Printing: click what fit.")
                                .toStdString());
        doc->recompute();
        doc->commitTransaction();
        Gui::Application::Instance->sendMsgToActiveView("ViewFit");  // die Python-Form ist veraltet und warnte sichtbar
    }
};

// ---------------------------------------------------------------------------------------------
// F1 Zahnrad-Baukasten: Räder wie Legosteine (Rechnen in DesignGears.py, hier nur Panel und Ziehen im 3D-Fenster)

namespace
{
constexpr const char* GearMime = "application/x-mycad-gear";

/// DesignGears (G) oder DesignNotes (N) aufrufen: code sieht _d (das Dokument), App und json und setzt _r (Text)
std::string designCall(App::Document* doc, const std::string& code)
{
    try {
        Base::PyGILStateLocker lock;
        return Base::Interpreter().runStringWithKey(("import json, FreeCAD as App, DesignGears as G, DesignNotes as N\n_d = App.getDocument('"
                                                     + std::string(doc->getName()) + "')\n_r = ''\n" + code).c_str(),
                                                    "_r");
    }
    catch (const Base::Exception& e) {
        Base::Console().log("Design: %s\n", e.what());
        return {};
    }
}

std::string pyVector(const Base::Vector3d& v)
{
    std::ostringstream s;
    s << std::setprecision(17) << "App.Vector(" << v.x << ", " << v.y << ", " << v.z << ")";
    return s.str();
}

struct KitGear
{
    std::string name;
    int teeth = 0;
    Base::Vector3d top, axis;  ///< Mitte der Oberseite (Zahnstange: Anfang der Teilgeraden oben), Achse
    double ra = 0;             ///< Kopfkreis (Hohlrad: Kranz außen)
    bool own = false;          ///< eigene Komponente: lässt sich schieben
    bool held = false;         ///< F4 festgehalten
    std::string kind;          ///< "spur", "ring", "rack"
    double inner = 0;          ///< Hohlrad: Kopfkreis der Zähne innen
    Base::Vector3d x, y;       ///< Zahnstange: entlang, zu den Zähnen
    double length = 0, ymin = 0, ymax = 0;
    std::vector<Base::Vector3d> belt;  ///< Riemenscheibe: Weg ihres Riemens (leer: keiner)
    QString beltText;
    double lead = 0;  ///< Schnecke: Steigung je Umdrehung (Ziehen entlang dreht sie)
    /// von oben ein Rechteck: Zahnstange, quer liegende Schnecke
    bool rack() const
    {
        return kind == "rack" || kind == "worm";
    }
    /// wo die Kapsel sitzt: Mitte der Oberseite
    Base::Vector3d middle() const
    {
        return rack() ? top + x * (length / 2) + y * ((ymin + ymax) / 2) : top;
    }
};

/// Teile aus DesignGears.listing (JSON)
std::vector<KitGear> kitGears(const std::string& json)
{
    std::vector<KitGear> out;
    const QJsonArray list = QJsonDocument::fromJson(QByteArray::fromStdString(json)).array();
    for (const auto& item : list) {
        const QJsonObject o = item.toObject();
        const auto vec = [&o](const char* key) {
            const QJsonArray a = o[QLatin1String(key)].toArray();
            return Base::Vector3d(a[0].toDouble(), a[1].toDouble(), a[2].toDouble());
        };
        KitGear g;
        g.name = o[QLatin1String("name")].toString().toStdString();
        g.teeth = o[QLatin1String("z")].toInt();
        g.top = vec("top");
        g.axis = vec("axis");
        g.ra = o[QLatin1String("ra")].toDouble();
        g.own = o[QLatin1String("own")].toBool();
        g.held = o[QLatin1String("held")].toBool();
        g.kind = o[QLatin1String("kind")].toString().toStdString();
        g.inner = o[QLatin1String("inner")].toDouble();
        g.x = vec("x");
        g.y = vec("y");
        g.length = o[QLatin1String("length")].toDouble();
        g.ymin = o[QLatin1String("ymin")].toDouble();
        g.ymax = o[QLatin1String("ymax")].toDouble();
        g.lead = o[QLatin1String("lead")].toDouble();
        for (const auto& pt : o[QLatin1String("belt")].toArray()) {
            const QJsonArray a = pt.toArray();
            g.belt.emplace_back(a[0].toDouble(), a[1].toDouble(), a[2].toDouble());
        }
        g.beltText = o[QLatin1String("belttext")].toString();
        out.push_back(g);
    }
    return out;
}

/// Stein im Panel: Zahnrad, so groß wie seine Zähnezahl (12 klein … 60 groß), mit Achsloch
QIcon gearIcon(int teeth, const QColor& color, qreal ratio, const QString& kind = QStringLiteral("spur"))
{
    constexpr int size = 36;
    QPixmap pm(QSize(size, size) * ratio);
    pm.setDevicePixelRatio(ratio);
    pm.fill(Qt::transparent);
    QPainter p(&pm);
    p.setRenderHint(QPainter::Antialiasing);
    p.setPen(Qt::NoPen);
    p.setBrush(color);
    const double c = size / 2.0;
    if (kind == QLatin1String("rack")) {  // Stange mit Zähnen oben
        QPolygonF bar;
        bar << QPointF(3, 25) << QPointF(3, 19);
        for (int k = 0; k < 6; ++k) {
            const double x = 3 + k * 5;
            bar << QPointF(x + 1, 19) << QPointF(x + 2, 15) << QPointF(x + 3.5, 15) << QPointF(x + 4.5, 19);
        }
        bar << QPointF(33, 19) << QPointF(33, 25);
        p.drawPolygon(bar);
        return QIcon(pm);
    }
    if (kind == QLatin1String("pulley")) {  // Scheibe mit Rillen und Bordscheibe
        QPainterPath rim, body, hole;
        rim.addEllipse(QPointF(c, c), 15, 15);
        QPolygonF grooved;
        for (int k = 0; k < 20 * 4; ++k) {
            const double a = 2 * M_PI * k / 80, rr = k % 4 == 1 || k % 4 == 2 ? 10.5 : 12;
            grooved << QPointF(c + rr * std::cos(a), c + rr * std::sin(a));
        }
        body.addPolygon(grooved);
        body.closeSubpath();
        QPainterPath ring = rim.subtracted([&] {
            QPainterPath in;
            in.addEllipse(QPointF(c, c), 13.5, 13.5);
            return in;
        }());
        hole.addEllipse(QPointF(c, c), 3, 3);
        p.drawPath(ring.united(body.subtracted(hole)));
        return QIcon(pm);
    }
    if (kind == QLatin1String("cycloid")) {  // Scheibe mit Höckern im Bolzenring
        QPolygonF lobes;
        for (int k = 0; k < 160; ++k) {
            const double a = 2 * M_PI * k / 160, rr = 10.5 + 1.6 * std::cos(8 * a);
            lobes << QPointF(c + 1.2 + rr * std::cos(a), c + rr * std::sin(a));
        }
        p.drawPolygon(lobes);
        for (int k = 0; k < 9; ++k) {
            const double a = 2 * M_PI * k / 9;
            p.drawEllipse(QPointF(c + 15 * std::cos(a), c + 15 * std::sin(a)), 1.8, 1.8);
        }
        return QIcon(pm);
    }
    if (kind == QLatin1String("worm")) {  // Walze mit schrägen Gängen
        p.drawRoundedRect(QRectF(4, 12, 28, 12), 4, 4);
        p.setPen(QPen(Gui::Shell::theme().glassOpaqueTop, 1.6));
        for (int k = 0; k < 5; ++k) {
            p.drawLine(QPointF(8 + k * 5, 24), QPointF(12 + k * 5, 12));
        }
        return QIcon(pm);
    }
    if (kind == QLatin1String("bevel")) {  // zwei Kegel im rechten Winkel
        QPolygonF lying, standing;
        lying << QPointF(4, 31) << QPointF(26, 31) << QPointF(21, 24) << QPointF(9, 24);
        standing << QPointF(31, 4) << QPointF(31, 26) << QPointF(24, 21) << QPointF(24, 9);
        p.drawPolygon(lying);
        p.drawPolygon(standing);
        return QIcon(pm);
    }
    if (kind == QLatin1String("planet")) {  // Sonne, drei Planeten, Hohlrad
        p.setBrush(Qt::NoBrush);
        p.setPen(QPen(color, 2.2));
        p.drawEllipse(QPointF(c, c), 15, 15);
        p.setPen(Qt::NoPen);
        p.setBrush(color);
        p.drawEllipse(QPointF(c, c), 4.5, 4.5);
        for (int k = 0; k < 3; ++k) {
            const double a = 2 * M_PI * k / 3 - M_PI / 2;
            p.drawEllipse(QPointF(c + 9 * std::cos(a), c + 9 * std::sin(a)), 3.6, 3.6);
        }
        return QIcon(pm);
    }
    if (kind == QLatin1String("belt")) {  // zwei Scheiben, Riemen drum
        p.setBrush(Qt::NoBrush);
        p.setPen(QPen(color, 2.4, Qt::SolidLine, Qt::RoundCap));
        p.drawEllipse(QPointF(10, c), 6, 6);
        p.drawEllipse(QPointF(27, c), 5, 5);
        p.drawLine(QPointF(10, c - 6), QPointF(27, c - 5));
        p.drawLine(QPointF(10, c + 6), QPointF(27, c + 5));
        return QIcon(pm);
    }
    if (kind == QLatin1String("ring")) {  // Kranz mit Zähnen innen
        QPainterPath rim, inner;
        rim.addEllipse(QPointF(c, c), 16, 16);
        QPolygonF teethIn;
        for (int k = 0; k < 24 * 4; ++k) {
            const double a = 2 * M_PI * k / 96, rr = k % 4 == 1 || k % 4 == 2 ? 11 : 13;
            teethIn << QPointF(c + rr * std::cos(a), c + rr * std::sin(a));
        }
        inner.addPolygon(teethIn);
        inner.closeSubpath();
        p.drawPath(rim.subtracted(inner));
        return QIcon(pm);
    }
    const double r = 7 + 10 * (teeth - 12) / 48.0, depth = std::max(1.4, r * 0.12);
    QPolygonF outline;
    for (int k = 0; k < teeth * 4; ++k) {
        const double a = 2 * M_PI * k / (teeth * 4), rr = k % 4 == 1 || k % 4 == 2 ? r : r - depth;
        outline << QPointF(c + rr * std::cos(a), c + rr * std::sin(a));
    }
    QPainterPath body, hole;
    body.addPolygon(outline);
    body.closeSubpath();
    hole.addEllipse(QPointF(c, c), r * 0.22, r * 0.22);
    p.drawPath(body.subtracted(hole));
    return QIcon(pm);
}

/// Stein ziehen: Zähnezahl als Ziehdaten, Ablegen im 3D-Fenster legt das Rad dorthin
class GearChipDrag: public QObject
{
public:
    GearChipDrag(QAbstractButton* button, QByteArray what)
        : QObject(button)
        , what(std::move(what))
    {
        button->installEventFilter(this);
    }

protected:
    bool eventFilter(QObject* obj, QEvent* event) override
    {
        auto button = static_cast<QAbstractButton*>(obj);
        if (event->type() == QEvent::MouseButtonPress) {
            start = static_cast<QMouseEvent*>(event)->position().toPoint();
        }
        else if (event->type() == QEvent::MouseMove && (static_cast<QMouseEvent*>(event)->buttons() & Qt::LeftButton)
                 && (static_cast<QMouseEvent*>(event)->position().toPoint() - start).manhattanLength()
                     >= QApplication::startDragDistance()) {
            auto mime = new QMimeData;
            mime->setData(QLatin1String(GearMime), what);
            auto drag = new QDrag(button);
            drag->setMimeData(mime);
            drag->setPixmap(button->icon().pixmap(QSize(36, 36), button->devicePixelRatioF()));
            drag->setHotSpot(QPoint(18, 18));
            button->setDown(false);
            drag->exec(Qt::CopyAction);
            return true;
        }
        return false;
    }

private:
    QByteArray what;  ///< Zähnezahl eines Stirnrads oder "rack", "ring"
    QPoint start;
};

/// Im 3D-Fenster, solange der Baukasten offen ist: Rad in der Mitte greifen schiebt es (rastet ein, stapelt), am Rand
/// greifen dreht es samt Kette. Fängt nur Klicks auf Rädern, sonst navigiert die Ansicht wie immer
class GearOverlay: public QGraphicsItem
{
public:
    std::function<void(const std::string&)> touched;  ///< Rad angefasst: es wird der Antrieb
    std::function<bool(const QPointF&)> overPanel;  ///< Punkt der Szene über dem Panel: Rad zurücklegen
    std::function<void()> changed;
    std::map<std::string, QString> captions;  ///< beim Drehen: Drehzahl (und Moment) je Rad, sonst die Zähnezahl
    std::set<std::string> colliding;          ///< Räder, deren Zähne beim Drehen stoßen: roter Ring

    GearOverlay(Gui::View3DInventorViewer* viewer, App::Document* doc)
        : viewer(viewer)
        , doc(doc)
    {
        setZValue(5);  // unter den Glass-Panels
        setAcceptHoverEvents(true);
        viewer->scene()->addItem(this);
        refresh();
    }
    /// Teile neu lesen; neu gezeichnet wird nur, wenn sich etwas geändert hat (sonst zeichnete der Abgleich alle
    /// 300 ms die ganze 3D-Ansicht und kostete Akku, H2)
    void refresh()
    {
        const std::string json = designCall(doc, "_r = json.dumps(G.listing(_d))");
        if (json == listing) {
            return;
        }
        listing = json;
        prepareGeometryChange();
        gears = kitGears(json);
        if (hovered >= int(gears.size())) {
            hovered = -1;
        }
        update();
    }
    bool busy() const
    {
        return active >= 0;
    }
    QRectF boundingRect() const override
    {
        return scene() ? scene()->sceneRect() : QRectF();
    }
    QPainterPath shape() const override
    {
        QPainterPath path;
        if (viewer) {
            for (const auto& g : gears) {
                path = path.united(area(g));
            }
        }
        return path;
    }
    void paint(QPainter* p, const QStyleOptionGraphicsItem*, QWidget*) override
    {
        if (!viewer) {
            return;
        }
        const Gui::Shell::Theme& th = Gui::Shell::theme();
        p->setRenderHint(QPainter::Antialiasing);
        QFont font = Gui::Shell::textFont(Gui::Shell::Text::Caption, 600);
        font.setFeature(QFont::Tag("tnum"), 1);
        p->setFont(font);
        for (int i = 0; i < int(gears.size()); ++i) {
            const KitGear& g = gears[i];
            if (i == (active >= 0 ? active : hovered)) {  // Ring am Rand bzw. Zahnseite: drehen; Umriss: schieben
                p->setBrush(Qt::NoBrush);
                p->setPen(QPen(th.accent, zone == Turn ? 3 : 2));
                p->drawPolygon(zone == Turn ? grip(g) : border(g));
            }
            if (colliding.contains(g.name)) {  // Text im Panel sagt, welche (Farbe nie allein)
                p->setBrush(Qt::NoBrush);
                p->setPen(QPen(th.red, 3));
                p->drawPolygon(border(g));
            }
        }
        // Riemen: Linie um beide Scheiben, Kapsel auf dem oberen Trum mit Länge und Zähnen
        std::vector<QRectF> taken;
        for (const KitGear& g : gears) {
            if (g.belt.size() < 2) {
                continue;
            }
            QPolygonF line;
            for (const auto& pt : g.belt) {
                line << screen(pt);
            }
            p->setBrush(Qt::NoBrush);
            p->setPen(QPen(th.labelSecondary, 2.5, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
            p->drawPolygon(line);
            const QPointF mid = (line[line.size() / 2 - 1] + line[line.size() / 2]) / 2;
            const QRectF r = capsuleRect(p, mid, g.beltText);
            taken.push_back(r);
            capsule(p, r, g.beltText, false);
        }
        // je Rad eine Kapsel in der Mitte; gestapelte liegen übereinander, die nächste rückt darunter
        for (const KitGear& g : gears) {
            const auto it = captions.find(g.name);
            const QString plain = g.kind == "carrier" ? T("Carrier")
                                  : g.kind == "worm"  ? T("Worm")
                                  : g.kind == "disc"  ? T("Cycloid")
                                  : g.kind == "shaft" ? T("Crank")
                                                      : QString::number(g.teeth);
            const QString text = it != captions.end() ? it->second : g.held ? plain + QStringLiteral(" · ") + T("held") : plain;
            QRectF r = capsuleRect(p, screen(g.middle()), text);
            while (std::ranges::any_of(taken, [&r](const QRectF& t) { return t.intersects(r); })) {
                r.translate(0, r.height() + 4);
            }
            taken.push_back(r);
            capsule(p, r, text, false);
        }
        if (!label.isEmpty()) {
            capsule(p, capsuleRect(p, labelAt + QPointF(0, -36), label), label, bad);
        }
    }

protected:
    void hoverMoveEvent(QGraphicsSceneHoverEvent* event) override
    {
        Base::Vector3d at;
        hovered = hit(event->scenePos(), at);
        if (hovered >= 0) {
            zone = zoneAt(gears[hovered], at);
            setCursor(zone == Move ? Qt::SizeAllCursor : Qt::OpenHandCursor);
        }
        update();
    }
    void hoverLeaveEvent(QGraphicsSceneHoverEvent*) override
    {
        hovered = -1;
        update();
    }
    void mousePressEvent(QGraphicsSceneMouseEvent* event) override
    {
        Base::Vector3d at;
        const int i = event->button() == Qt::LeftButton ? hit(event->scenePos(), at) : -1;
        if (i < 0) {
            event->ignore();  // Navigation wie immer
            return;
        }
        active = i;
        grabbed = gears[i];
        zone = zoneAt(grabbed, at);
        offset = grabbed.top - at;
        last = where(at);
        doc->openTransaction(zone == Move ? "Move Gear" : "Turn Gear");
        if (touched) {
            touched(grabbed.name);
        }
        if (zone == Turn) {
            setCursor(Qt::ClosedHandCursor);
        }
        event->accept();
    }
    void mouseMoveEvent(QGraphicsSceneMouseEvent* event) override
    {
        if (active < 0 || !viewer) {
            return;
        }
        Base::Vector3d at;
        if (!onPlane(event->scenePos(), grabbed, at)) {
            return;
        }
        if (zone == Move) {
            const QJsonArray r = QJsonDocument::fromJson(QByteArray::fromStdString(designCall(
                doc, "_t = G.place_text(G.place(_d, '" + grabbed.name + "', " + pyVector(at + offset)
                         + "))\n_r = json.dumps(list(_t))"))).array();
            label = r.size() == 2 ? r[0].toString() : QString();
            bad = r.size() == 2 && r[1].toBool();
        }
        else {  // Rad drehen (Grad) bzw. Zahnstange schieben (mm)
            const double w = where(at);
            double delta = w - last;
            if (!grabbed.rack()) {
                delta *= 180 / M_PI;
                delta -= 360 * std::round(delta / 360);  // über ±180° springt atan2
            }
            else if (grabbed.kind == "worm" && grabbed.lead > 0) {  // eine Steigung entlang = eine Umdrehung
                delta *= 360 / grabbed.lead;
            }
            last = w;
            std::ostringstream s;
            s << std::setprecision(17) << delta;
            const bool turned = designCall(doc, "_r = str(G.turn(_d, '" + grabbed.name + "', " + s.str() + "))") == "True";
            label = turned ? QString() : T("Jams: a loop turns against itself");
            bad = !turned;
        }
        labelAt = event->scenePos();
        refresh();
        update();  // die Kapsel am Mauszeiger
    }
    void mouseReleaseEvent(QGraphicsSceneMouseEvent* event) override
    {
        if (active < 0) {
            return;
        }
        if (zone == Move && overPanel && overPanel(event->scenePos())) {
            designCall(doc, "G.remove(_d, '" + grabbed.name + "')");  // zurück in den Kasten
        }
        doc->recompute();
        doc->commitTransaction();
        active = -1;
        label.clear();
        bad = false;
        unsetCursor();
        refresh();
        update();
        if (changed) {
            changed();
        }
    }

private:
    enum Zone
    {
        Move,
        Turn
    };
    /// Richtungen in der Ebene des Rads: u, v senkrecht zur Achse
    static void basis(const KitGear& g, Base::Vector3d& u, Base::Vector3d& v)
    {
        u = std::abs(g.axis.x) < 0.9 ? Base::Vector3d(1, 0, 0) : Base::Vector3d(0, 1, 0);
        u = (u - g.axis * (u * g.axis)).Normalize();
        v = g.axis % u;
    }
    QPointF screen(const Base::Vector3d& p) const
    {
        return viewer->toQPoint(viewer->getPointOnViewport(SbVec3f(float(p.x), float(p.y), float(p.z))));
    }
    /// Zahnstange: Rechteck auf der Oberseite zwischen y0 und y1 (quer zur Stange)
    QPolygonF band(const KitGear& g, double y0, double y1) const
    {
        QPolygonF poly;
        for (const auto& [a, b] : {std::pair {0.0, y0}, {g.length, y0}, {g.length, y1}, {0.0, y1}}) {
            poly << screen(g.top + g.x * a + g.y * b);
        }
        return poly;
    }
    /// Umriss: Kopfkreis, Kranz des Hohlrads, Rechteck der Zahnstange
    QPolygonF border(const KitGear& g) const
    {
        return g.rack() ? band(g, g.ymin, g.ymax) : outline(g, g.ra);
    }
    /// wo man dreht bzw. schiebt: Ring am Rand, mitten auf dem Kranz, Zahnseite der Stange
    QPolygonF grip(const KitGear& g) const
    {
        return g.rack() ? band(g, (g.ymin + g.ymax) / 2, g.ymax) : outline(g, g.kind == "ring" ? (g.inner + g.ra) / 2 : g.ra * 0.86);
    }
    /// Fläche, auf der Klicks dem Baukasten gehören (Hohlrad: innen frei für das Rad darin)
    QPainterPath area(const KitGear& g) const
    {
        QPainterPath path;
        path.addPolygon(border(g));
        path.closeSubpath();
        if (g.kind == "ring") {
            QPainterPath hole;
            hole.addPolygon(outline(g, g.inner));
            hole.closeSubpath();
            path = path.subtracted(hole);
        }
        return path;
    }
    /// Punkt auf der Oberseite gehört zu g?
    static bool inside(const KitGear& g, const Base::Vector3d& at)
    {
        const Base::Vector3d d = at - g.top;
        if (g.rack()) {
            return d * g.x >= 0 && d * g.x <= g.length && d * g.y >= g.ymin && d * g.y <= g.ymax;
        }
        return d.Length() <= g.ra && d.Length() > g.inner;
    }
    QPolygonF outline(const KitGear& g, double radius) const
    {
        Base::Vector3d u, v;
        basis(g, u, v);
        QPolygonF poly;
        for (int k = 0; k < 48; ++k) {
            const double a = 2 * M_PI * k / 48;
            poly << screen(g.top + u * (radius * std::cos(a)) + v * (radius * std::sin(a)));
        }
        return poly;
    }
    /// Mausstrahl trifft die Ebene der Oberseite von g
    bool onPlane(const QPointF& pos, const KitGear& g, Base::Vector3d& at) const
    {
        try {
            const SbVec3f p = viewer->getPointOnXYPlaneOfPlacement(viewer->fromQPoint(pos.toPoint()),
                                                                   Base::Placement(g.top, Base::Rotation(Base::Vector3d(0, 0, 1), g.axis)));
            at = Base::Vector3d(p[0], p[1], p[2]);
            return true;
        }
        catch (const Base::Exception&) {
            return false;  // Blick genau entlang der Ebene
        }
    }
    /// Rad unter der Maus (bei mehreren das vorderste) und der Punkt auf seiner Oberseite
    int hit(const QPointF& pos, Base::Vector3d& at) const
    {
        if (!viewer) {
            return -1;
        }
        const SbVec3f cam = viewer->getSoRenderManager()->getCamera()->position.getValue();
        int best = -1;
        double nearest = 1e300;
        for (int i = 0; i < int(gears.size()); ++i) {
            Base::Vector3d p;
            if (onPlane(pos, gears[i], p) && inside(gears[i], p)) {
                const double d = (p - Base::Vector3d(cam[0], cam[1], cam[2])).Length();
                if (d < nearest) {
                    nearest = d;
                    best = i;
                    at = p;
                }
            }
        }
        return best;
    }
    /// am Rand drehen, in der Mitte schieben (Hohlrad: äußere Hälfte des Kranzes; Zahnstange: Zahnseite schiebt sie
    /// entlang, der Rücken versetzt sie); Teile ohne eigene Komponente lassen sich nur drehen
    static Zone zoneAt(const KitGear& g, const Base::Vector3d& at)
    {
        const Base::Vector3d d = at - g.top;
        if (g.kind == "bevel" || g.kind == "worm" || g.kind == "disc" || g.kind == "pinring" || g.kind == "shaft") {  // bleibt, wie gelegt: nur drehen
            return Turn;
        }
        const bool rim = g.rack()             ? d * g.y > (g.ymin + g.ymax) / 2
                         : g.kind == "ring" ? d.Length() > (g.inner + g.ra) / 2
                                            : d.Length() > 0.72 * g.ra;
        return !g.own || rim ? Turn : Move;
    }
    /// Stellung unter der Maus: Winkel um die Achse (Bogenmaß), bei der Zahnstange der Weg entlang (mm)
    double where(const Base::Vector3d& at) const
    {
        const Base::Vector3d d = at - grabbed.top;
        if (grabbed.rack()) {
            return d * grabbed.x;
        }
        Base::Vector3d u, v;
        basis(grabbed, u, v);
        return std::atan2(d * v, d * u);
    }
    /// Kapsel wie am Ziehpfeil; schlecht: rote Schrift und roter Rand, der Text sagt, was los ist (C-5)
    static QRectF capsuleRect(QPainter* p, const QPointF& at, const QString& text)
    {
        const double w = QFontMetricsF(p->font()).horizontalAdvance(text) + 18;
        return {at - QPointF(w / 2, 11), QSizeF(w, 22)};
    }
    static void capsule(QPainter* p, const QRectF& r, const QString& text, bool bad)
    {
        const Gui::Shell::Theme& th = Gui::Shell::theme();
        p->setPen(QPen(bad ? th.red : th.glassPopupBorder, 1));
        p->setBrush(th.glassOpaqueTop);
        p->drawRoundedRect(r, 11, 11);
        p->setPen(bad ? th.red : th.labelPrimary);
        p->drawText(r, Qt::AlignCenter, text);
    }

    QPointer<Gui::View3DInventorViewer> viewer;
    App::Document* doc;
    std::vector<KitGear> gears;
    std::string listing;  ///< zuletzt gelesen (JSON), um Unverändertes nicht neu zu zeichnen
    int hovered = -1, active = -1;
    Zone zone = Move;
    KitGear grabbed;
    Base::Vector3d offset;
    double last = 0;  ///< Stellung beim letzten Mausschritt (where)
    QString label;
    QPointF labelAt;
    bool bad = false;
};

/// Panel des Baukastens: Modul, Dicke, Steine (klicken legt das Rad eingerastet ans letzte, ziehen legt es unter die
/// Maus), Drehen mit U/min. Jede Handlung ist ein eigener Schritt zum Rückgängigmachen; Schließen behält alles
class TaskGearKit: public Gui::TaskView::TaskDialog
{
public:
    explicit TaskGearKit(App::Document* doc)
        : doc(doc)
    {
        const bool de = Gui::Shell::language() == QLatin1String("German");
        auto w = new QWidget;
        w->setWindowTitle(T("Gears"));
        w->setObjectName(QStringLiteral("GearKit"));
        panel = w;
        auto lay = new QVBoxLayout(w);
        auto hint = new QLabel(T("Drag or click a gear. Grab it in the middle to move it, at the rim to turn it, and drag "
                                 "it back here to put it away."));
        hint->setWordWrap(true);
        lay->addWidget(hint);
        status = new QLabel;  // oben: die Rückmeldung bleibt sichtbar, auch wenn das Panel scrollt
        status->setObjectName(QStringLiteral("GearStatus"));
        status->setWordWrap(true);
        Gui::Shell::setTextStyle(status, Gui::Shell::Text::Callout, 600);
        lay->addWidget(status);
        lay->addWidget(Gui::Shell::sectionLabel(T("Module")));
        QStringList modules;
        for (double m : Modules) {
            modules << (de ? QString::number(m).replace(QLatin1Char('.'), QLatin1Char(',')) : QString::number(m));
        }
        lay->addWidget(Gui::Shell::segmented(modules, 1, [this](int i) { module = Modules[i]; }));
        // F3c Zähne: gerade, schräg (20°) oder Pfeil; die Hand stellt das Einrasten
        auto teethStyle = Gui::Shell::segmented({T("Straight"), T("Helical"), T("Chevron")}, 0, [this](int i) { style = i; });
        teethStyle->setAccessibleName(T("Teeth"));
        lay->addWidget(teethStyle);
        auto form = new QFormLayout;
        height = new Gui::QuantitySpinBox;
        height->setUnit(Base::Unit::Length);
        height->setRange(1, 100);
        height->setValue(Base::Quantity(6, Base::Unit::Length));
        height->setAccessibleName(T("Thickness"));
        form->addRow(T("Thickness"), height);
        lay->addLayout(form);
        lay->addWidget(Gui::Shell::sectionLabel(T("Gears")));
        auto chips = new QGridLayout;
        chips->setSpacing(6);
        const QColor color = Gui::Shell::theme().labelPrimary;
        int n = 0;
        // Stirnräder, dazu Zahnstange und Hohlrad (F3); ihre Zähne ändert man danach im Zahnrad-Schritt
        std::vector<std::pair<QString, int>> bricks;
        for (int teeth : Teeth) {
            bricks.emplace_back(QStringLiteral("spur"), teeth);
        }
        bricks.emplace_back(QStringLiteral("rack"), RackTeeth);
        bricks.emplace_back(QStringLiteral("ring"), RingTeeth);
        bricks.emplace_back(QStringLiteral("pulley"), PulleyTeeth);  // F3b GT2
        bricks.emplace_back(QStringLiteral("belt"), 0);
        bricks.emplace_back(QStringLiteral("planet"), 0);  // F4
        bricks.emplace_back(QStringLiteral("bevel"), 0);   // F3d
        bricks.emplace_back(QStringLiteral("worm"), 0);
        bricks.emplace_back(QStringLiteral("cycloid"), 0);  // F5
        for (const auto& [kind, teeth] : bricks) {
            auto chip = new QToolButton;
            const bool spur = kind == QLatin1String("spur");
            const std::map<QString, std::pair<QString, QString>> named {
                {QStringLiteral("rack"), {T("Rack"), T("Rack, %1 teeth").arg(teeth)}},
                {QStringLiteral("ring"), {T("Ring"), T("Ring gear, %1 teeth").arg(teeth)}},
                {QStringLiteral("pulley"), {T("Pulley"), T("GT2 pulley, %1 teeth; a second one gets a belt to the first").arg(teeth)}},
                {QStringLiteral("belt"), {T("Belt"), T("Belt: click to put it on the last two pulleys or take it off, or drop it on a pulley")}},
                {QStringLiteral("planet"), {T("Planet"), T("Planetary gear for the ratio below (or 1:5); with Chevron a gear bearing that prints in one piece")}},
                {QStringLiteral("bevel"), {T("Bevel"), T("Bevel pair at a right angle for the ratio below (or 1:1)")}},
                {QStringLiteral("worm"), {T("Worm"), T("Worm and wheel for the ratio below (or 1:20); a single-start worm locks itself")}},
                {QStringLiteral("cycloid"), {T("Cycloid"), T("Cycloidal drive for the ratio below (or 1:10): pin ring, disc, eccentric shaft and output disc; turn the shaft, that is the crank")}}};
            const QString tip = spur ? T("%1 teeth").arg(teeth) : named.at(kind).second;
            chip->setObjectName(spur ? QStringLiteral("Gear%1").arg(teeth)
                                     : QStringLiteral("Gear") + kind.left(1).toUpper() + kind.mid(1));
            chip->setText(spur ? QString::number(teeth) : named.at(kind).first);
            chip->setToolTip(tip);
            chip->setAccessibleName(tip);
            chip->setIcon(gearIcon(teeth, color, w->devicePixelRatioF(), kind));
            chip->setIconSize(QSize(36, 36));
            chip->setToolButtonStyle(Qt::ToolButtonTextUnderIcon);
            chip->setFixedSize(50, 58);
            chip->setStyleSheet(Gui::Shell::themed(QStringLiteral(
                "QToolButton { background: transparent; border: 1px solid @separator; border-radius: 12px; }"
                "QToolButton:hover, QToolButton:focus { border: 2px solid @focusRing; }")));
            new GearChipDrag(chip, spur ? QByteArray::number(teeth) : kind.toLatin1());
            QObject::connect(chip, &QToolButton::clicked, w, [this, kind, teeth] {
                kind == QLatin1String("belt")     ? toggleBelt(std::string())
                : kind == QLatin1String("planet") ? laySet("lay_planetary", "0.2", true)
                : kind == QLatin1String("bevel")  ? laySet("lay_bevel", "1", false)
                : kind == QLatin1String("worm")   ? laySet("lay_worm", "0.05", true)
                : kind == QLatin1String("cycloid") ? laySet("lay_cycloid", "0.1", true)
                                                  : add(kind, teeth, std::string());
            });
            chips->addWidget(chip, n / 5, n % 5);
            ++n;
        }
        lay->addLayout(chips);
        lay->addWidget(Gui::Shell::sectionLabel(T("Turn")));
        auto row = new QHBoxLayout;
        rpm = new QDoubleSpinBox;
        rpm->setRange(-600, 600);
        rpm->setDecimals(0);
        rpm->setValue(30);
        rpm->setSuffix(QLatin1Char(' ') + T("rpm"));
        rpm->setAccessibleName(T("Speed of the gear you touched last"));
        turn = new QPushButton(T("Turn"));
        turn->setObjectName(QStringLiteral("GearTurn"));
        turn->setCheckable(true);
        turn->setAutoDefault(false);
        // F6: Drehmoment am Antrieb (0 = keins) und Wirkungsgrad je Eingriff; an jedem Rad steht dann sein Moment
        torque = new QDoubleSpinBox;
        torque->setRange(0, 1000);
        torque->setDecimals(2);
        torque->setSingleStep(0.1);
        torque->setSuffix(QStringLiteral(" N·m"));
        torque->setAccessibleName(T("Torque at the gear you touched last"));
        torque->setToolTip(T("Torque at the gear you touched last; 0 shows only the speeds"));
        efficiency = new QDoubleSpinBox;
        efficiency->setRange(50, 100);
        efficiency->setDecimals(0);
        efficiency->setValue(98);
        efficiency->setSuffix(QStringLiteral(" %"));
        efficiency->setAccessibleName(T("Efficiency per mesh"));
        efficiency->setToolTip(T("Efficiency per mesh: spur gears about 98 %, printed ones less"));
        auto hold = new QPushButton(T("Hold"));  // F4: das zuletzt angefasste Teil festhalten oder loslassen
        hold->setObjectName(QStringLiteral("GearHold"));
        hold->setAutoDefault(false);
        hold->setToolTip(T("Hold the part you touched last, or let it turn again (a held ring makes a planetary gear)"));
        QObject::connect(hold, &QPushButton::clicked, w, [this] { toggleHeld(); });
        row->addWidget(rpm, 1);
        row->addWidget(hold);
        row->addWidget(turn);
        lay->addLayout(row);
        auto loadRow = new QHBoxLayout;
        loadRow->addWidget(torque, 1);
        loadRow->addWidget(efficiency);
        lay->addLayout(loadRow);
        // F2: Übersetzung eintippen, die Räder liegen eingerastet da (ein oder zwei Stufen); Achsabstand nur bei Bedarf
        lay->addWidget(Gui::Shell::sectionLabel(T("Ratio")));
        auto ratioRow = new QHBoxLayout;
        ratio = new QLineEdit;
        ratio->setObjectName(QStringLiteral("GearRatio"));
        ratio->setPlaceholderText(de ? QStringLiteral("1:3,5") : QStringLiteral("1:3.5"));
        ratio->setAccessibleName(T("Ratio"));
        auto layButton = new QPushButton(T("Lay Gears"));
        layButton->setObjectName(QStringLiteral("GearLay"));
        layButton->setAutoDefault(false);
        ratioRow->addWidget(ratio, 1);
        ratioRow->addWidget(layButton);
        lay->addLayout(ratioRow);
        auto ratioForm = new QFormLayout;
        distance = new Gui::QuantitySpinBox;
        distance->setUnit(Base::Unit::Length);
        distance->setRange(0, 1000);
        distance->setValue(Base::Quantity(0, Base::Unit::Length));
        distance->setToolTip(T("0 = any; otherwise the gears are chosen for this distance between the axles"));
        distance->setAccessibleName(T("Centre distance"));
        ratioForm->addRow(T("Centre distance"), distance);
        lay->addLayout(ratioForm);
        QObject::connect(layButton, &QPushButton::clicked, w, [this] { layTrain(); });
        QObject::connect(ratio, &QLineEdit::returnPressed, w, [this] { layTrain(); });
        addTaskBox(w, false);

        timer = new QTimer(w);
        timer->setInterval(40);
        QObject::connect(timer, &QTimer::timeout, w, [this] { step(); });
        QObject::connect(turn, &QPushButton::toggled, w, [this](bool on) { animate(on); });
        for (QDoubleSpinBox* box : {rpm, torque, efficiency}) {
            QObject::connect(box, qOverload<double>(&QDoubleSpinBox::valueChanged), w, [this] {
                if (timer->isActive()) {
                    showSpeeds();
                }
                showStatus();  // F7: hält es mit diesem Moment?
            });
        }

        auto gdoc = Gui::Application::Instance->getDocument(doc);
        auto view = gdoc ? dynamic_cast<Gui::View3DInventor*>(gdoc->getActiveView()) : nullptr;
        if (view) {
            Gui::View3DInventorViewer* viewer = view->getViewer();
            overlay = new GearOverlay(viewer, doc);
            overlay->touched = [this](const std::string& name) { driver = name; };
            overlay->overPanel = [this, viewer](const QPointF& at) {
                if (!panel) {
                    return false;
                }
                // das Panel liegt als Glas über der Ansicht (Proxy in derselben Szene); ohne Proxy über den Bildschirm
                QWidget* top = panel->window();
                if (auto proxy = top->graphicsProxyWidget()) {
                    return proxy->mapToScene(QRectF(panel->mapTo(top, QPoint(0, 0)), QSizeF(panel->size())))
                        .boundingRect()
                        .contains(at);
                }
                const QPoint global = viewer->viewport()->mapToGlobal(at.toPoint());
                return panel->rect().contains(panel->mapFromGlobal(global));
            };
            overlay->changed = [this] { showStatus(); };
            viewport = viewer->viewport();
            viewport->setAcceptDrops(true);
            dropFilter = new GearDrop([this, viewer](QDropEvent* e) {
                bool number = false;  // die Daten können auch aus einem anderen Programm kommen
                const QByteArray what = e->mimeData()->data(QLatin1String(GearMime));
                const int teeth = what.toInt(&number);
                const QString kind = number ? QStringLiteral("spur") : QString::fromLatin1(what);
                if (number ? std::ranges::find(Teeth, teeth) == std::end(Teeth)
                           : kind != QLatin1String("rack") && kind != QLatin1String("ring") && kind != QLatin1String("pulley")
                               && kind != QLatin1String("belt")) {
                    return false;
                }
                std::string at;
                try {  // Grundebene unter der Maus
                    const SbVec3f p = viewer->getPointOnXYPlaneOfPlacement(viewer->fromQPoint(e->position().toPoint()),
                                                                           Base::Placement());
                    at = pyVector(Base::Vector3d(p[0], p[1], 0));
                }
                catch (const Base::Exception&) {
                }
                if (kind == QLatin1String("belt")) {
                    toggleBelt(at);
                    return !at.empty();
                }
                add(kind, number ? teeth : kind == QLatin1String("rack") ? RackTeeth : kind == QLatin1String("ring") ? RingTeeth : PulleyTeeth, at);
                return true;
            });
            viewport->installEventFilter(dropFilter);
        }
        refreshTimer = new QTimer(w);  // Rückgängig, Löschen im Browser …: das Overlay folgt
        refreshTimer->setInterval(300);
        QObject::connect(refreshTimer, &QTimer::timeout, w, [this] {
            if (overlay && !overlay->busy() && !timer->isActive()) {
                overlay->refresh();
            }
        });
        refreshTimer->start();
        showStatus();
    }
    ~TaskGearKit() override
    {
        if (viewport && dropFilter) {
            viewport->removeEventFilter(dropFilter);
        }
        delete dropFilter;
        delete overlay;  // nimmt sich aus der Szene
    }
    QDialogButtonBox::StandardButtons getStandardButtons() const override
    {
        return QDialogButtonBox::Close;
    }
    bool reject() override
    {
        animate(false);
        return true;
    }

private:
    static constexpr std::array<double, 4> Modules {0.5, 1.0, 1.5, 2.0};
    static constexpr std::array<int, 9> Teeth {12, 16, 20, 24, 30, 36, 40, 48, 60};
    static constexpr int RackTeeth = 20, RingTeeth = 60, PulleyTeeth = 20;

    class GearDrop: public QObject
    {
    public:
        explicit GearDrop(std::function<bool(QDropEvent*)> drop)
            : drop(std::move(drop))
        {}

    protected:
        bool eventFilter(QObject*, QEvent* event) override
        {
            const auto type = event->type();
            if (type != QEvent::DragEnter && type != QEvent::DragMove && type != QEvent::Drop) {
                return false;
            }
            auto e = static_cast<QDropEvent*>(event);
            if (!e->mimeData()->hasFormat(QLatin1String(GearMime))) {
                return false;  // Dateien, Materialien usw. wie bisher
            }
            if (type != QEvent::Drop || drop(e)) {
                e->acceptProposedAction();
            }
            return true;
        }

    private:
        std::function<bool(QDropEvent*)> drop;
    };

    /// Rad legen: at leer = eingerastet ans zuletzt gelegte, sonst dorthin (rastet ein, wenn es nah genug ist)
    void add(const QString& kind, int teeth, const std::string& at)
    {
        animate(false);
        std::ostringstream call;
        call << std::setprecision(17) << "_r = G.add(_d, " << teeth << ", module=" << module
             << ", height=" << height->value().getValue() << ", kind='" << kind.toStdString() << "'" << styleArgs()
             << (at.empty() ? "" : ", at=" + at) << ").Name";
        doc->openTransaction("Add Gear");
        const std::string name = designCall(doc, call.str());
        doc->commitTransaction();
        if (!name.empty()) {
            driver = name;
        }
        if (overlay) {
            overlay->refresh();
        }
        showStatus();
    }
    void layTrain()
    {
        animate(false);
        std::ostringstream call;
        call << std::setprecision(17) << "_s = G.parse_ratio(" << pyString(ratio->text()) << ")\n"
             << "try:\n    _n, _r = G.lay_train(_d, _s, module=" << module << ", height=" << height->value().getValue()
             << ", distance=" << distance->value().getValue() << " or None" << styleArgs() << ")\n"
             << "    _r = json.dumps([_n, _r, False])\n"
             << "except ValueError as e:\n    _r = json.dumps(['', str(e), True])";
        doc->openTransaction("Lay Gears");
        const QJsonArray r = QJsonDocument::fromJson(QByteArray::fromStdString(designCall(doc, call.str()))).array();
        doc->commitTransaction();
        if (r.size() != 3) {
            return;
        }
        if (!r[0].toString().isEmpty()) {
            driver = r[0].toString().toStdString();
        }
        if (overlay) {
            overlay->refresh();
        }
        showStatus();
        // was der Assistent gefunden hat (oder warum nicht) steht unter der Zusammenfassung
        const QString said = r[2].toBool() ? T(r[1].toString()) : r[1].toString();
        status->setText(r[2].toBool() ? said : status->text() + QStringLiteral("\n") + said);
        status->setStyleSheet(r[2].toBool() ? QStringLiteral("color: %1;").arg(Gui::Shell::theme().red.name()) : QString());
    }
    static std::string pyString(const QString& text)
    {
        return "bytes.fromhex('" + text.toUtf8().toHex().toStdString() + "').decode()";
    }
    /// F4 Planetengetriebe (leer: 1:5; Pfeil: Lager zum Drucken in einem Stück) bzw. F3d Kegelradpaar (leer: 1:1) für die
    /// Übersetzung im Feld
    void laySet(const char* fn, const char* fallback, bool styled)
    {
        animate(false);
        std::ostringstream call;
        call << std::setprecision(17) << "_s = G.parse_ratio(" << pyString(ratio->text()) << ") or " << fallback << "\n"
             << "try:\n    _n, _r = G." << fn << "(_d, _s, module=" << module;
        if (styled) {
            call << ", height=" << height->value().getValue() << styleArgs();
        }
        call << ")\n    _r = json.dumps([_n, _r, False])\n"
             << "except ValueError as e:\n    _r = json.dumps(['', str(e), True])";
        doc->openTransaction("Gears");
        const QJsonArray r = QJsonDocument::fromJson(QByteArray::fromStdString(designCall(doc, call.str()))).array();
        doc->recompute();
        doc->commitTransaction();
        if (r.size() != 3) {
            return;
        }
        if (!r[0].toString().isEmpty()) {
            driver = r[0].toString().toStdString();
        }
        if (overlay) {
            overlay->refresh();
        }
        showStatus();
        const QString said = r[2].toBool() ? T(r[1].toString()) : r[1].toString();
        status->setText(r[2].toBool() ? said : status->text() + QLatin1Char('\n') + said);
        status->setStyleSheet(r[2].toBool() ? QStringLiteral("color: %1;").arg(Gui::Shell::theme().red.name()) : QString());
    }
    /// F4 Halten: das zuletzt angefasste Teil festhalten oder loslassen
    void toggleHeld()
    {
        if (driver.empty()) {
            return;
        }
        animate(false);
        doc->openTransaction("Hold");
        const std::string said = designCall(doc, "_r = G.toggle_held(_d, '" + driver + "')");
        doc->commitTransaction();
        if (overlay) {
            overlay->refresh();
        }
        showStatus();
        status->setText(status->text() + QLatin1Char('\n') + QString::fromStdString(said));
    }
    /// F3b Riemen auf- oder abnehmen: at leer = zwischen den beiden letzten Scheiben, sonst an die Scheibe dort
    void toggleBelt(const std::string& at)
    {
        animate(false);
        doc->openTransaction("Belt");
        const std::string said = designCall(doc, "_r = G.belt_toggle(_d" + (at.empty() ? std::string() : ", at=" + at) + ")");
        doc->recompute();
        doc->commitTransaction();
        if (overlay) {
            overlay->refresh();
        }
        showStatus();
        status->setText(status->text().isEmpty() ? QString::fromStdString(said)
                                                 : status->text() + QLatin1Char('\n') + QString::fromStdString(said));
    }
    void animate(bool on)
    {
        if (on == timer->isActive()) {
            return;
        }
        if (on) {
            if (driver.empty() || designCall(doc, "_r = str(any(g.name == '" + driver + "' for g in G.gears(_d)))") != "True") {
                driver = designCall(doc, "_g = G.gears(_d)\n_r = _g[0].name if _g else ''");
            }
            if (driver.empty()) {
                QSignalBlocker block(turn);
                turn->setChecked(false);
                return;
            }
            // F6: erst prüfen, ob Zähne beim Drehen stoßen (echte Körper, eine Teilung in feinen Schritten)
            Gui::WaitCursor wait;
            const QJsonArray hit =
                QJsonDocument::fromJson(QByteArray::fromStdString(designCall(
                    doc, "_r = json.dumps(G.check_text(_d, '" + driver + "'))"))).array();
            if (overlay) {
                overlay->colliding.clear();
                for (const auto& n : hit.size() == 2 ? hit[1].toArray() : QJsonArray()) {
                    overlay->colliding.insert(n.toString().toStdString());
                }
                overlay->update();
            }
            if (hit.size() == 2 && !hit[0].toString().isEmpty()) {
                QSignalBlocker block(turn);
                turn->setChecked(false);
                showStatus();
                status->setText(hit[0].toString());
                status->setStyleSheet(QStringLiteral("color: %1;").arg(Gui::Shell::theme().red.name()));
                return;
            }
            doc->openTransaction("Turn Gears");
            showSpeeds();
            timer->start();
        }
        else {
            timer->stop();
            doc->commitTransaction();
            if (overlay) {
                overlay->captions.clear();
                overlay->refresh();
                overlay->update();
            }
        }
        QSignalBlocker block(turn);
        turn->setChecked(on);
        turn->setText(on ? T("Stop") : T("Turn"));
        showStatus();
    }
    void step()
    {
        std::ostringstream call;
        call << "_r = str(G.step(_d, '" << driver << "', " << rpm->value() << ", 0.04))";
        if (designCall(doc, call.str()) != "True") {
            animate(false);
            status->setText(T("The train jams: a loop turns against itself"));
            return;
        }
        if (overlay) {
            overlay->update();
        }
    }
    void showSpeeds()
    {
        if (!overlay) {
            return;
        }
        std::ostringstream call;
        call << std::setprecision(17) << "_r = json.dumps(G.captions(_d, '" << driver << "', " << rpm->value() << ", "
             << torque->value() << ", " << efficiency->value() / 100 << "))";
        const QJsonObject o = QJsonDocument::fromJson(QByteArray::fromStdString(designCall(doc, call.str()))).object();
        overlay->captions.clear();
        for (auto it = o.begin(); it != o.end(); ++it) {
            overlay->captions[it.key().toStdString()] = it.value().toString();
        }
        overlay->update();
    }
    void showStatus()
    {
        const std::string text = driver.empty() ? std::string() : designCall(doc, "_r = G.summary(_d, '" + driver + "')");
        const bool jam = text.find("lemmt") != std::string::npos || text.find("jams") != std::string::npos
                         || text.find("sperrt") != std::string::npos || text.find("locks") != std::string::npos;
        // F6: Spiel am Abtrieb, wenn der Antrieb festgehalten wird
        std::string play = driver.empty() || jam ? std::string() : designCall(doc, "_r = G.play_text(_d, '" + driver + "')");
        if (!driver.empty() && !jam && torque->value() > 0) {  // F7: hält der schwächste Zahn? sonst was hilft
            std::ostringstream call;
            call << std::setprecision(17) << "_r = G.advice(_d, '" << driver << "', " << torque->value() << ", "
                 << efficiency->value() / 100 << ")";
            const std::string held = designCall(doc, call.str());
            play = held.empty() ? play : play.empty() ? held : play + "\n" + held;
        }
        status->setText(QString::fromStdString(play.empty() ? text : text + "\n" + play));
        status->setStyleSheet(jam ? QStringLiteral("color: %1;").arg(Gui::Shell::theme().red.name()) : QString());
    }

    App::Document* doc;
    QPointer<QWidget> panel, viewport;
    Gui::QuantitySpinBox* height;
    QDoubleSpinBox *rpm, *torque, *efficiency;
    QLineEdit* ratio;
    Gui::QuantitySpinBox* distance;
    QPushButton* turn;
    QLabel* status;
    QTimer *timer, *refreshTimer;
    GearOverlay* overlay = nullptr;
    GearDrop* dropFilter = nullptr;
    double module = 1.0;
    int style = 0;  ///< Zähne: 0 gerade, 1 schräg, 2 Pfeil
    std::string styleArgs() const
    {
        return style == 0 ? std::string() : style == 1 ? ", helix=20" : ", helix=20, herringbone=True";
    }
    std::string driver;  ///< zuletzt angefasstes Rad: dreht beim Animieren
};
}  // namespace

void startGearKit(App::Document* doc)
{
    Gui::Selection().clearSelection();
    Gui::Control().showDialog(new TaskGearKit(doc));
}

namespace
{
/// A5 Varianten-Galerie: ein Parameter (oder die Spalten einer Konfiguration) aus der Notiz in Stufen, je mit Bild,
/// Druckzeit, Filament, Masse und Ampel der Druckansicht; ein Klick übernimmt die Stufe. Gerechnet wird in
/// DesignNotes.gallery_view, danach steht das Design wie vorher
class TaskVariants: public Gui::TaskView::TaskDialog
{
public:
    explicit TaskVariants(App::Document* doc)
        : doc(doc)
        , de(Gui::Shell::language() == QLatin1String("German"))
    {
        auto w = new QWidget;
        w->setWindowTitle(T("Variants"));
        w->setObjectName(QStringLiteral("Variants"));
        auto lay = new QVBoxLayout(w);
        auto hint = new QLabel(T("Pick a parameter or a configuration from a note. MyCAD computes it in steps and shows "
                                 "each one; click a picture to take that step."));
        hint->setWordWrap(true);
        lay->addWidget(hint);
        choice = new QComboBox;
        choice->setObjectName(QStringLiteral("VariantName"));
        choice->setAccessibleName(T("Parameter"));
        lay->addWidget(choice);
        range = new QWidget;
        auto form = new QFormLayout(range);
        form->setContentsMargins(0, 0, 0, 0);
        from = new QLineEdit;
        from->setObjectName(QStringLiteral("VariantFrom"));
        from->setAccessibleName(T("From"));
        to = new QLineEdit;
        to->setObjectName(QStringLiteral("VariantTo"));
        to->setAccessibleName(T("To"));
        form->addRow(T("From"), from);
        form->addRow(T("To"), to);
        auto count = Gui::Shell::segmented({QStringLiteral("4"), QStringLiteral("5"), QStringLiteral("6")}, 1,
                                           [this](int i) { steps = 4 + i; });
        count->setAccessibleName(T("Steps"));
        form->addRow(T("Steps"), count);
        lay->addWidget(range);
        auto show = new QPushButton(T("Show Variants"));
        show->setObjectName(QStringLiteral("VariantShow"));
        show->setAutoDefault(false);
        lay->addWidget(show);
        status = new QLabel;
        status->setObjectName(QStringLiteral("VariantStatus"));
        status->setWordWrap(true);
        Gui::Shell::setTextStyle(status, Gui::Shell::Text::Callout, 600);
        lay->addWidget(status);
        grid = new QGridLayout;
        grid->setSpacing(8);
        lay->addLayout(grid);
        addTaskBox(w, false);

        const QJsonArray all = QJsonDocument::fromJson(QByteArray::fromStdString(
                                   designCall(doc, "_r = json.dumps(N.gallery_choices(_d))"))).array();
        for (const auto& item : all) {
            const QJsonObject c = item.toObject();
            Choice entry {c[QLatin1String("name")].toString(), c[QLatin1String("kind")].toString() == QLatin1String("configuration"),
                          c[QLatin1String("value")].toDouble(), c[QLatin1String("unit")].toString()};
            QStringList options;
            for (const auto& o : c[QLatin1String("options")].toArray()) {
                options << o.toString();
            }
            choice->addItem(entry.name + QStringLiteral(" · ")
                            + (entry.config ? options.join(QStringLiteral(" | ")) : c[QLatin1String("text")].toString()));
            choices.push_back(entry);
        }
        if (choices.empty()) {
            choice->setEnabled(false);
            show->setEnabled(false);
            range->setVisible(false);
            status->setText(T("No parameters yet. Write one in a note, e.g. “Wall = 2 mm”, and use its name in a "
                              "dimension."));
            return;
        }
        QObject::connect(choice, qOverload<int>(&QComboBox::currentIndexChanged), w, [this] { prefill(); });
        QObject::connect(show, &QPushButton::clicked, w, [this] { compute(); });
        QObject::connect(from, &QLineEdit::returnPressed, w, [this] { compute(); });
        QObject::connect(to, &QLineEdit::returnPressed, w, [this] { compute(); });
        prefill();
        // Strg+K "Varianten Wand 1 bis 3": die Suche hinterlegt, was sie verstanden hat (DesignNotes.request)
        const QJsonArray asked = QJsonDocument::fromJson(QByteArray::fromStdString(designCall(
            doc, "_q = N.__dict__.pop('request', None)\n_n = _q and N.find_choice(_d, _q[0])\n"
                 "_r = json.dumps([_n, _q[1], _q[2]] if _n else None)"))).array();
        if (!asked.isEmpty()) {
            const auto it = std::ranges::find_if(choices, [&](const Choice& c) { return c.name == asked[0].toString(); });
            choice->setCurrentIndex(int(it - choices.begin()));
            if (asked[1].toDouble() != asked[2].toDouble()) {
                from->setText(number(asked[1].toDouble()));
                to->setText(number(asked[2].toDouble()));
            }
            QTimer::singleShot(0, w, [this] { compute(); });  // erst zeigen, dann rechnen
        }
    }
    QDialogButtonBox::StandardButtons getStandardButtons() const override
    {
        return QDialogButtonBox::Close;
    }

private:
    static constexpr int Picture = 120;  ///< Bildgröße in der Kachel (logische Pixel; gerendert doppelt)
    struct Choice
    {
        QString name;
        bool config = false;
        double value = 0;
        QString unit;
    };

    QString number(double v) const
    {
        const QString s = QString::number(v, 'g', 6);
        return de ? QString(s).replace(QLatin1Char('.'), QLatin1Char(',')) : s;
    }
    void prefill()
    {
        const Choice& c = choices[size_t(choice->currentIndex())];
        range->setVisible(!c.config);
        const double span = c.value != 0 ? std::abs(c.value) * 0.5 : 2.0;  // wie DesignNotes.steps
        from->setText(number(c.value - span));
        to->setText(number(c.value + span));
        clearTiles();
        status->clear();
    }
    void clearTiles()
    {
        while (QLayoutItem* item = grid->takeAt(0)) {
            delete item->widget();
            delete item;
        }
        tiles.clear();
    }
    void compute()
    {
        clearTiles();
        const Choice& c = choices[size_t(choice->currentIndex())];
        std::ostringstream call;
        call << std::setprecision(17) << "_r = json.dumps(N.gallery_view(_d, " << pyString(c.name);
        if (!c.config) {
            bool okFrom = false, okTo = false;
            const double lo = QString(from->text()).replace(QLatin1Char(','), QLatin1Char('.')).toDouble(&okFrom);
            const double hi = QString(to->text()).replace(QLatin1Char(','), QLatin1Char('.')).toDouble(&okTo);
            if (!okFrom || !okTo) {
                status->setText(T("Write two numbers for From and To, e.g. 1 and 3."));
                return;
            }
            call << ", lo=" << lo << ", hi=" << hi << ", count=" << steps;
        }
        call << ", px=" << 2 * Picture << "))";
        QJsonArray found;
        {
            Gui::WaitCursor wait;
            found = QJsonDocument::fromJson(QByteArray::fromStdString(designCall(doc, call.str()))).array();
        }
        if (found.isEmpty()) {
            status->setText(T("The variants could not be computed. Check the parameter in the note."));
            return;
        }
        for (int i = 0; i < found.size(); ++i) {
            addTile(found[i].toObject(), i);
        }
        QDir(QFileInfo(found[0].toObject()[QLatin1String("image")].toString()).absolutePath()).removeRecursively();
        status->setText(T("Click a picture to take that step."));
    }
    void addTile(const QJsonObject& v, int i)
    {
        auto tile = new QToolButton;
        tile->setObjectName(QStringLiteral("Variant%1").arg(i));
        const qreal ratio = choice->devicePixelRatioF();
        QPixmap pix(QSize(Picture, Picture) * ratio);
        pix.setDevicePixelRatio(ratio);
        pix.fill(Qt::transparent);
        QPainter p(&pix);
        p.setRenderHint(QPainter::Antialiasing);
        p.setRenderHint(QPainter::SmoothPixmapTransform);
        const QImage image(v[QLatin1String("image")].toString());
        if (!image.isNull()) {  // kleinere Stufen kleiner: alle im selben Maßstab
            const double s = std::clamp(v[QLatin1String("scale")].toDouble(1.0), 0.15, 1.0) * Picture;
            p.drawImage(QRectF((Picture - s) / 2, (Picture - s) / 2, s, s), image);
        }
        const QString light = v[QLatin1String("light")].toString();  // Ampel als Punkt; die Worte stehen darunter
        const auto& theme = Gui::Shell::theme();
        p.setPen(Qt::NoPen);
        p.setBrush(light == QLatin1String("red") ? theme.red : light == QLatin1String("yellow") ? theme.yellow : theme.green);
        p.drawEllipse(QRectF(4, Picture - 14, 10, 10));
        p.end();
        QStringList lines;
        for (const auto& line : v[QLatin1String("lines")].toArray()) {
            lines << line.toString();
        }
        tile->setIcon(QIcon(pix));
        tile->setIconSize(QSize(Picture, Picture));
        tile->setText(lines.join(QLatin1Char('\n')));
        tile->setToolButtonStyle(Qt::ToolButtonTextUnderIcon);
        tile->setMinimumWidth(Picture + 16);
        tile->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Preferred);
        const QJsonArray size = v[QLatin1String("size")].toArray();
        QStringList dims;
        for (const auto& d : size) {
            dims << number(std::round(d.toDouble() * 10) / 10);
        }
        tile->setToolTip(dims.join(QStringLiteral(" × ")) + QStringLiteral(" mm"));
        Gui::Shell::setTextStyle(tile, Gui::Shell::Text::Caption);
        tiles.push_back(tile);
        mark(tile, v[QLatin1String("current")].toBool(), lines);
        const QJsonValue value = v[QLatin1String("value")];
        QObject::connect(tile, &QToolButton::clicked, tile, [this, value, i] { take(value, i); });
        grid->addWidget(tile, i / 2, i % 2);
    }
    /// die Stufe, die gerade gilt, trägt einen Rahmen in der Akzentfarbe (und sagt es dem Screenreader)
    static void mark(QToolButton* tile, bool current, const QStringList& lines)
    {
        tile->setProperty("current", current);
        tile->setAccessibleName(lines.join(QStringLiteral(", ")) + (current ? QStringLiteral(", ") + T("current") : QString()));
        tile->setStyleSheet(Gui::Shell::themed(
            current ? QStringLiteral("QToolButton { background: transparent; border: 2px solid @accent; border-radius: 12px; padding: 6px; }"
                                     "QToolButton:hover, QToolButton:focus { border: 2px solid @focusRing; }")
                    : QStringLiteral("QToolButton { background: transparent; border: 1px solid @separator; border-radius: 12px; padding: 7px; }"
                                     "QToolButton:hover, QToolButton:focus { border: 2px solid @focusRing; padding: 6px; }")));
    }
    void take(const QJsonValue& value, int index)
    {
        Choice& c = choices[size_t(choice->currentIndex())];
        std::ostringstream call;
        call << std::setprecision(17) << "N.take(_d, " << pyString(c.name) << ", ";
        if (value.isString()) {
            call << pyString(value.toString());
        }
        else {
            call << value.toDouble();
        }
        call << ")";
        doc->openTransaction("Variant");
        designCall(doc, call.str());
        doc->commitTransaction();
        if (!c.config) {
            c.value = value.toDouble();
        }
        for (int i = 0; i < int(tiles.size()); ++i) {
            mark(tiles[size_t(i)], i == index, tiles[size_t(i)]->text().split(QLatin1Char('\n')));
        }
        const QString shown = tiles[size_t(index)]->text().section(QLatin1Char('\n'), 0, 0);
        status->setText(T("Took %1 = %2").arg(c.name, shown));
    }

    App::Document* doc;
    bool de;
    QComboBox* choice;
    QWidget* range;
    QLineEdit *from, *to;
    QLabel* status;
    QGridLayout* grid;
    std::vector<Choice> choices;
    std::vector<QToolButton*> tiles;
    int steps = 5;
};
}  // namespace

void startVariants(App::Document* doc)
{
    Gui::Control().showDialog(new TaskVariants(doc));
}

namespace
{
/// C14 Größenvergleich: Hand, AA-Batterie, Handy, 1-€-Münze, Kreditkarte, Zollstock halbtransparent neben das Modell
/// (DesignCompare, nur in der Ansicht: nicht im Export, nicht in der Stückliste). Sie stehen, solange das Panel offen
/// ist; Schließen räumt sie weg, so bleibt nichts an einer alten Stelle stehen
class TaskCompare: public Gui::TaskView::TaskDialog
{
public:
    explicit TaskCompare(App::Document* doc)
        : doc(doc)
    {
        auto w = new QWidget;
        w->setWindowTitle(T("Size Comparison"));
        w->setObjectName(QStringLiteral("Compare"));
        auto lay = new QVBoxLayout(w);
        auto hint = new QLabel(T("Put familiar things next to the model, at real size. They are only in the view: not "
                                 "exported, not in the parts list."));
        hint->setWordWrap(true);
        lay->addWidget(hint);
        auto chips = new QGridLayout;
        chips->setSpacing(6);
        const QJsonArray kinds = QJsonDocument::fromJson(QByteArray::fromStdString(designCall(
            doc, "import DesignCompare as C\n_r = json.dumps([(k, C.name(k)) for k in C.KINDS])"))).array();
        int n = 0;
        for (const auto& item : kinds) {
            const QString kind = item.toArray()[0].toString();
            auto chip = new QCheckBox(item.toArray()[1].toString());  // Mehrfachauswahl: Checkbox (MyStyle 9.3)
            chip->setObjectName(QStringLiteral("Compare_") + kind);
            QObject::connect(chip, &QCheckBox::toggled, w, [this, kind](bool) {
                designCall(this->doc, "import DesignCompare as C\nC.toggle(_d, " + pyString(kind) + ")");
            });
            chips->addWidget(chip, n / 2, n % 2);
            ++n;
        }
        lay->addLayout(chips);
        addTaskBox(w, false);
    }
    ~TaskCompare() override
    {
        if (App::GetApplication().getDocument(name.c_str())) {  // weg damit; das Dokument kann schon zu sein
            designCall(doc, "import DesignCompare as C\nC.show(_d, [])");
        }
    }
    QDialogButtonBox::StandardButtons getStandardButtons() const override
    {
        return QDialogButtonBox::Close;
    }

private:
    App::Document* doc;
    std::string name {doc->getName()};
};
}  // namespace

void startCompare(App::Document* doc)
{
    Gui::Control().showDialog(new TaskCompare(doc));
}

/// B7: Gridfinity-Behälter aus einem Foto der Werkzeuge (DesignGridfinity): neues Design, Umrisse aller Teile, Taschen
/// mit Spiel und Griffmulde, Maße in einer Notiz. Ohne Foto (Abbrechen im Dateidialog) passiert nichts
class GridfinityCommand: public DesignCommand
{
public:
    GridfinityCommand()
        : DesignCommand("Design_GridfinityPhoto", "Gridfinity Bin from Photo",
                        "Gridfinity Bin from Photo: photograph your tools on a sheet of paper and get a Gridfinity bin "
                        "with a pocket for each, sizes in a note",
                        "Design_GridfinityPhoto", "", [](App::Document*) { make(); })
    {}

protected:
    bool isActive() override
    {
        return !Gui::Control().activeDialog();
    }

private:
    static void make()
    {
        const QString file = QFileDialog::getOpenFileName(Gui::getMainWindow(), T("Gridfinity Bin from Photo"), QDir::homePath(),
                                                          T("Photos (*.png *.jpg *.jpeg)"));
        if (file.isEmpty()) {
            return;
        }
        Gui::Application::Instance->commandManager().runCommandByName("Std_New");
        App::Document* doc = App::GetApplication().getActiveDocument();
        if (!doc) {
            return;
        }
        doc->Label.setValue(T("Gridfinity Bin").toStdString());
        App::DocumentObject* sketch = askAndTrace(file, true);
        if (!sketch) {
            return;  // Hinweis kam schon (kein Teil gefunden) oder abgebrochen
        }
        doc->openTransaction("Gridfinity Bin");
        try {
            Base::PyGILStateLocker lock;
            Base::Interpreter().runString(
                ("import FreeCAD as App, DesignGridfinity as G\n_d = App.getDocument('" + std::string(doc->getName())
                 + "')\n_s = _d.getObject('" + sketch->getNameInDocument() + "')\nG.make(_d, G.outer_outlines(_s))\n"
                 "_s.Visibility = False").c_str());
        }
        catch (const Base::Exception& e) {
            doc->abortTransaction();
            QMessageBox::warning(Gui::getMainWindow(), T("Gridfinity Bin from Photo"), QString::fromUtf8(e.what()));
            return;
        }
        doc->commitTransaction();
        Gui::Application::Instance->sendMsgToActiveView("ViewFit");
        toolHint(T("Gridfinity Bin from Photo"), T("Change Depth, Gap or Units in the note and press Enter: the bin follows."));
    }
};

void CreateDesignCommands()
{
    static QuickMeasureChip quickMeasure;
    static ContextBar contextBar;
    auto& mgr = Gui::Application::Instance->commandManager();
    mgr.addCommand(new SketchCompleteCommand);
    mgr.addCommand(new PrinterTestCommand);
    mgr.addCommand(new GridfinityCommand);
    mgr.addCommand(new DesignCommand("Design_CreateSketch", "Create Sketch",
                                     "Create Sketch: click a plane or planar face to sketch on",
                                     "Sketcher_NewSketch", "S", createSketchCommand));
    mgr.addCommand(new DesignCommand("Design_Extrude", "Extrude",
                                     "Extrude: select sketch profiles or a flat face of a body",
                                     "PartDesign_Pad", "E", startExtrude));
    mgr.addCommand(new DesignCommand("Design_Revolve", "Revolve", "Revolve: select one or more sketch profiles",
                                     "PartDesign_Revolution", "", [](App::Document* doc) {
                                         startProfileFeature(doc, "Design::Revolve", "Revolve", [](Design::Feature* f) {
                                             // erste Achse, die den Querschnitt nicht schneidet (Donut: Kreis neben
                                             // der Achse); Reihenfolge Skizze Y, Skizze X, Z, X, Y
                                             auto revolve = static_cast<Design::Revolve*>(f);
                                             Part::TopoShape tool;
                                             std::string error;
                                             for (int axis : {1, 0, 4, 2, 3}) {
                                                 revolve->Axis.setValue(axis);
                                                 if (revolve->makeTool(tool, error)) {
                                                     return true;
                                                 }
                                             }
                                             revolve->Axis.setValue(1);
                                             return true;
                                         });
                                     }));
    mgr.addCommand(new DesignCommand("Design_Fillet", "Fillet", "Fillet: select edges or faces of a body",
                                     "PartDesign_Fillet", "F", [](App::Document* doc) {
                                         startDressUp(doc, "Design::Fillet", "Fillet");
                                     }));
    mgr.addCommand(new DesignCommand("Design_Shell", "Shell", "Shell: select faces to remove (or the body)",
                                     "PartDesign_Thickness", "", [](App::Document* doc) {
                                         startDressUp(doc, "Design::Shell", "Shell", true);
                                     }));
    mgr.addCommand(new DesignCommand("Design_Combine", "Combine",
                                     "Combine: select the target body, then the tool bodies",
                                     "Part_Fuse", "", startCombine));
    mgr.addCommand(new DesignCommand("Design_Move", "Move", "Move: select bodies to move or rotate",
                                     "Std_TransformManip", "M", startMove));
    mgr.addCommand(new DesignCommand("Design_Mirror", "Mirror", "Mirror: select bodies to mirror",
                                     "PartDesign_Mirrored", "", startMirror));
    mgr.addCommand(new DesignCommand("Design_Delete", "Delete", "Delete: remove features, sketches or bodies with their steps",
                                     "edit-delete", "", deleteSelected));
    mgr.addCommand(new DesignCommand("Design_Copy", "Copy", "Copy the selected bodies (Ctrl+V pastes them)",
                                     "edit-copy", "", copyCommand));
    mgr.addCommand(new DesignCommand("Design_Cut", "Cut", "Cut the selected bodies (Ctrl+V pastes them)",
                                     "edit-cut", "", cutCommand));
    mgr.addCommand(new DesignCommand("Design_Paste", "Paste", "Paste copied bodies and move them",
                                     "edit-paste", "", pasteBodies));
    mgr.addCommand(new DesignCommand("Design_Duplicate", "Duplicate", "Duplicate: copy the selected sketches",
                                     "Design_Duplicate", "", duplicateSketches));
    mgr.addCommand(new DesignCommand("Design_Export", "Export", "Export bodies as 3MF, STL or STEP, or sketches as DXF",
                                     "document-save-as", "", exportBodies));
    mgr.addCommand(new DesignCommand("Design_Import", "Insert",
                                     "Insert a STEP file as bodies, or a DXF or SVG file as a sketch",
                                     "document-open", "", importFile));
    mgr.addCommand(new DesignCommand("Design_Hole", "Hole", "Hole: place points in a sketch on a face",
                                     "PartDesign_Hole", "H", startHole));
    mgr.addCommand(new DesignCommand("Design_Pattern", "Pattern",
                                     "Pattern: select an Extrude, Revolve or Hole in the timeline",
                                     "PartDesign_LinearPattern", "", startPattern));
    mgr.addCommand(new DesignCommand("Design_OffsetPlane", "Offset Plane",
                                     "Offset Plane: select a plane or planar face", "PartDesign_Plane", "",
                                     startOffsetPlane));
    mgr.addCommand(new DesignCommand("Design_RemoveFace", "Remove Face",
                                     "Remove Face: select faces of a body, e.g. a fillet or a hole; the faces around close the gap",
                                     "Part_Defeaturing", "", [](App::Document* doc) {
                                         startDressUp(doc, "Design::RemoveFace", "RemoveFace");
                                     }));
    mgr.addCommand(new DesignCommand("Design_PressPull", "Press Pull", "Press Pull: select planar faces of a body",
                                     "Part_Extrude", "Q", [](App::Document* doc) {
                                         startDressUp(doc, "Design::PressPull", "PressPull");
                                     }));
    mgr.addCommand(new DesignCommand("Design_Plane", "Plane",
                                     "Plane: select three points, a face and a point, or an edge and a point",
                                     "PartDesign_Plane", "", [](App::Document* doc) {
                                         startConstruct(doc, "PartDesign::Plane", "Plane",
                                                        "Select three points, a face and a point, or an edge "
                                                        "and a point.");
                                     }));
    mgr.addCommand(new DesignCommand("Design_AnglePlane", "Plane at Angle",
                                     "Plane at Angle: select a straight edge or axis (and optionally a plane)",
                                     "PartDesign_Plane", "", startAnglePlane));
    mgr.addCommand(new DesignCommand("Design_Midplane", "Midplane", "Midplane: select two parallel planes or faces",
                                     "PartDesign_Plane", "", startMidplane));
    mgr.addCommand(new DesignCommand("Design_Axis", "Axis",
                                     "Axis: select a cylindrical face, a straight edge, two points or two planes",
                                     "PartDesign_Line", "", [](App::Document* doc) {
                                         startConstruct(doc, "PartDesign::Line", "Axis",
                                                        "Select a cylindrical face, a straight edge, two points "
                                                        "or two planes.");
                                     }));
    mgr.addCommand(new DesignCommand("Design_Point", "Point",
                                     "Point: select a vertex, a circular edge, an edge and a plane, or three planes",
                                     "PartDesign_Point", "", [](App::Document* doc) {
                                         startConstruct(doc, "PartDesign::Point", "Point",
                                                        "Select a vertex, a circular edge, an edge and a plane, "
                                                        "or three planes.");
                                     }));
    // ohne Menütext: nicht in Suche und Leisten, nur für den Doppelklick auf eine Konstruktionsebene
    mgr.addCommand(new DesignCommand("Design_EditConstruction", "", "", "", "", editConstruction));
    mgr.addCommand(new DesignCommand("Design_PhotoToSketch", "Photo to Sketch",
                                     "Photo to Sketch: trace a part photographed on plain paper into a sketch to scale",
                                     "Design_PhotoToSketch", "", startPhotoToSketch));
    mgr.addCommand(new DesignCommand("Design_Stamp", "Stamp",
                                     "Stamp: put a saved group of steps (screw boss, lid rim, vent grille) on a flat face",
                                     "Design_Stamp", "", startStamp));
    mgr.addCommand(new DesignCommand("Design_ConnectPhone", "Connect Phone",
                                     "Connect Phone: scan a QR code to send photos from the phone into Photo to Sketch "
                                     "and to place the design on the table at 1:1 in AR",
                                     "Design_ConnectPhone", "", connectPhone));
    mgr.addCommand(new DesignCommand("Design_CheckReferences", "Check References",
                                     "Check References: list every step that no longer finds its edges or faces for certain",
                                     "Design_CheckReferences", "", startCheckReferences));
    mgr.addCommand(new DesignCommand("Design_Measure", "Measure",
                                     "Measure: select one or two points, edges, faces or bodies", "Std_Measure",
                                     "I", startMeasure));
    mgr.addCommand(new DesignCommand("Design_Section", "Section Analysis",
                                     "Section Analysis: select a plane or face to cut the view (again: turn off)",
                                     "Std_ToggleClipPlane", "", toggleSection));
    mgr.addCommand(new DesignCommand("Design_Sweep", "Sweep", "Sweep: select a profile and a path",
                                     "PartDesign_AdditivePipe", "", [](App::Document* doc) {
                                         startProfileFeature(doc, "Design::Sweep", "Sweep", setSweepPath);
                                     }));
    mgr.addCommand(new DesignCommand("Design_Loft", "Loft", "Loft: select two or more profiles in order",
                                     "PartDesign_AdditiveLoft", "", startLoft));
    struct Shape
    {
        const char* command;
        const char* text;
        long type;
    };
    for (const Shape& s : {Shape {"Design_Box", "Box", 0}, Shape {"Design_Cylinder", "Cylinder", 1},
                           Shape {"Design_Sphere", "Sphere", 2}, Shape {"Design_Torus", "Torus", 3},
                           Shape {"Design_Coil", "Coil", 4}}) {
        const long type = s.type;
        mgr.addCommand(new DesignCommand(s.command, s.text,
                                         "Primitive on the selected plane or face (otherwise XY)", "Part_Box", "",
                                         [type](App::Document* doc) { startPrimitive(doc, type); }));
    }
    // 12.7: Normteile als Grundkörper-Typen ab 5 (Schraube, Mutter, Scheibe, Einschmelzmutter, Lager, Magnet, Profil)
    mgr.addCommand(new DesignCommand("Design_StandardPart", "Standard Part",
                                     "Standard Part: screws, nuts, washers, heat-set inserts, bearings, magnets and "
                                     "aluminum profiles as real bodies, on the selected plane or face",
                                     "Part_Box", "", [](App::Document* doc) { startPrimitive(doc, 5); }));
    mgr.addCommand(new DesignCommand("Design_CodeStep", "Code Step",
                                     "Code Step: a body from Python code, with sizes from your notes; runs only after "
                                     "you read it and click Run",
                                     "Part_Box", "", startCodeStep));
    mgr.addCommand(new DesignCommand("Design_SnapRecess", "Snap Recess",
                                     "Snap Recess: select a snap hook; cuts the matching window into the part over its "
                                     "catch, with clearance, and follows the hook",
                                     "Part_Box", "", startSnapRecess));
    mgr.addCommand(new DesignCommand("Design_Gear", "Gear",
                                     "Gear: spur gear with involute teeth; two gears mesh at a distance of module × "
                                     "(teeth 1 + teeth 2) / 2",
                                     "Part_Box", "", [](App::Document* doc) { startPrimitive(doc, 15); }));
    mgr.addCommand(new DesignCommand("Design_GearKit", "Gears",
                                     "Gears: drag gears into the view like building bricks. They snap into each other, "
                                     "turn one and all linked gears turn with it",
                                     "Design_GearKit", "", startGearKit));
    mgr.addCommand(new DesignCommand("Design_Hinge", "Hinge",
                                     "Hinge: prints in one piece and moves right off the bed, with the play from your "
                                     "printer profile",
                                     "Part_Box", "", [](App::Document* doc) { startPrimitive(doc, 16); }));
    mgr.addCommand(new DesignCommand("Design_SnapHook", "Snap Hook",
                                     "Snap Hook: a flexing beam with a catch; MyCAD checks that it bends without breaking",
                                     "Part_Box", "", [](App::Document* doc) { startPrimitive(doc, 17); }));
    mgr.addCommand(new DesignCommand("Design_LivingHinge", "Living Hinge",
                                     "Living Hinge: two leaves joined by a thin film that folds; MyCAD checks that your "
                                     "filament bends that far without breaking",
                                     "Part_Box", "", [](App::Document* doc) { startPrimitive(doc, 27); }));
    mgr.addCommand(new DesignCommand("Design_Flexure", "Flexure",
                                     "Flexure: two blocks joined by a thin upright blade that swings a few degrees, "
                                     "without a pin; MyCAD checks the bending",
                                     "Part_Box", "", [](App::Document* doc) { startPrimitive(doc, 28); }));
    mgr.addCommand(new DesignCommand("Design_KerfBend", "Kerf Bend",
                                     "Kerf Bend: rows of slits that let a laser-cut plate bend; select the plate's face, "
                                     "the pattern is as long as the bend needs",
                                     "Part_Box", "", [](App::Document* doc) { startPrimitive(doc, 29); }));
    mgr.addCommand(new DesignCommand("Design_FingerJoint", "Finger Joints",
                                     "Finger Joints: where flat plates meet at their edges, like the walls of a box, they "
                                     "interlock with fingers; select the plates or use all visible ones",
                                     "Part_Box", "", startFingerJoints));
    mgr.addCommand(new DesignCommand("Design_LaserSlices", "Slice for Laser",
                                     "Slice for Laser: cuts the selected body into flat plates for the laser, stacked in "
                                     "layers or slotted together crosswise; the body itself is hidden",
                                     "Part_Slice", "", startSlices));
    mgr.addCommand(new DesignCommand("Design_LaserExport", "Export for Laser",
                                     "Export for Laser: lays the flat plates on the laser sheet and saves them as DXF, "
                                     "widened by half the kerf so the parts come out to size",
                                     "Std_Export", "", exportForLaser));
    mgr.addCommand(new DesignCommand("Design_Publish", "Publish Package",
                                     "Publish Package: one folder and ZIP for Printables or MakerWorld with a 3MF per part "
                                     "in print direction, cover pictures, exploded view, assembly steps and a description",
                                     "document-package", "", publishPackage));
    mgr.addCommand(new DesignCommand("Design_Review", "Send for Review",
                                     "Send for Review: one HTML file with the model that opens in any browser; others turn, "
                                     "measure, write on it with the red pen and pin notes. Drag it back in for the cards",
                                     "Design_Review", "", sendForReview));
    mgr.addCommand(new DesignCommand("Design_WorkshopSheet", "Workshop Sheet",
                                     "Workshop Sheet: a PDF or DXF drawing with the views, main dimensions, a table of the "
                                     "holes, threads and fits, and a title block, for whoever makes the part",
                                     "Design_WorkshopSheet", "", showWorkshopSheet));
    mgr.addCommand(new DesignCommand("Design_MeasurePrint", "Measure the Print",
                                     "Measure the Print: type the diameters you measure on the printed part, and MyCAD "
                                     "learns how your printer makes holes and shafts, so the next fits come out true",
                                     "Design_MeasurePrint", "", showMeasurePrint));
    mgr.addCommand(new DesignCommand("Design_PartsList", "Parts List",
                                     "Parts List: every standard part in the design with its quantity, to copy into a table",
                                     "Part_Box", "", showPartsList));
    mgr.addCommand(new DesignCommand("Design_Draft", "Draft", "Draft: select side faces of a body to tilt",
                                     "PartDesign_Draft", "", [](App::Document* doc) {
                                         startDressUp(doc, "Design::Draft", "Draft");
                                     }));
    mgr.addCommand(new DesignCommand("Design_Scale", "Scale", "Scale: select one or more bodies", "Part_Scale",
                                     "", startScale));
    mgr.addCommand(new DesignCommand("Design_Align", "Align",
                                     "Align: select a face, edge or point of a body, then the target", "Std_TransformManip",
                                     "", startAlign));
    mgr.addCommand(new DesignCommand("Design_SplitBody", "Split Body",
                                     "Split Body: select a body and a plane or face to split it with", "Part_Slice", "",
                                     startSplit));
    mgr.addCommand(new DesignCommand("Design_Versions", "Versions",
                                     "Versions: every state is kept; open, compare or restore one, or try a variant",
                                     "Std_Revert", "", showVersions));
    mgr.addCommand(new DesignCommand("Design_RedPen", "Red Pen",
                                     "Red Pen: write corrections straight on the model, e.g. R2 next to an edge or M5 on a face",
                                     nullptr, "", startRedPen));
    mgr.addCommand(new DesignCommand("Design_PrintView", "Print View",
                                     "Print View: shows overhangs, faces on the bed and thin walls, or for CNC milling "
                                     "what the tool cannot reach, for the laser which parts are flat plates, for resin "
                                     "closed hollows; click again to hide",
                                     "Std_ViewIvIssueCamPos", "", [](App::Document*) {
                                         DesignGui::setPrintView(!DesignGui::printView());
                                     }));
    mgr.addCommand(new DesignCommand("Design_Hold", "Will It Hold?",
                                     "Will It Hold?: type a load, click where it acts and where the part is held; the part "
                                     "shows as a traffic light, with the layers of the print in mind",
                                     "Design_Hold", "", startHold));
    mgr.addCommand(new DesignCommand("Design_PrintDown", "Choose Bottom Face",
                                     "Choose Bottom Face: click the flat face that lies on the print bed",
                                     "Std_ViewBottom", "", choosePrintBottom));
    mgr.addCommand(new DesignCommand("Design_PrintSuggest", "Suggest Orientation",
                                     "Suggest Orientation: lays the design on the bed with little support and low height, "
                                     "so that it fits the print bed",
                                     "Std_ViewBottom", "", suggestPrintBottom));
    mgr.addCommand(new DesignCommand("Design_PrintSplit", "Split for Printing",
                                     "Split for Printing: cuts a part that is too big for the print bed in the middle, "
                                     "with pins to join the pieces",
                                     "Part_Slice", "", splitForPrinting));
    mgr.addCommand(new DesignCommand("Design_Print", "Print",
                                     "Print: opens the design in your slicer (OrcaSlicer, Bambu Studio, PrusaSlicer, Cura)",
                                     "Std_Print", "", printBodies));
    mgr.addCommand(new DesignCommand("Design_Fit", "Fit",
                                     "Fit: select a hole and its pin (or flat faces) for a 3D print or ISO fit",
                                     "Part_Offset", "", startFit));
    mgr.addCommand(new DesignCommand("Design_Fastener", "Screw Here",
                                     "Screw Here: click the top face of a part that lies on another part",
                                     "PartDesign_Hole", "", startFastener));
    mgr.addCommand(new DesignCommand("Design_Thread", "Thread", "Thread: select a cylindrical face of a body",
                                     "PartDesign_Hole", "", [](App::Document* doc) {
                                         startDressUp(doc, "Design::Thread", "Thread");
                                         // neue Gewinde mit Fase an freien Enden (alte Dateien behalten ihre Form)
                                         auto threads = doc->getObjectsOfType(Design::Thread::getClassTypeId());
                                         if (!threads.empty() && Gui::Control().activeDialog()) {
                                             static_cast<Design::Thread*>(threads.back())->EndChamfer.setValue(true);
                                             doc->recompute();
                                         }
                                     }));
    mgr.addCommand(new DesignCommand("Design_Appearance", "Appearance",
                                     "Appearance: select bodies, then pick a material or color", "Std_SetAppearance",
                                     "A", startAppearance));
    mgr.addCommand(new DesignCommand("Design_Rib", "Rib", "Rib: select a body and sketch lines", "PartDesign_Rib",
                                     "", [](App::Document* doc) { startRib(doc, 0); }));
    mgr.addCommand(new DesignCommand("Design_Web", "Web",
                                     "Web: select a body and sketch lines; walls grow perpendicular to the sketch",
                                     "PartDesign_Rib", "", [](App::Document* doc) { startRib(doc, 1); }));
    mgr.addCommand(new DesignCommand("Design_Parameters", "Change Parameters",
                                     "Parameters: named values to use in any dimension field", "Std_VarSet", "",
                                     showParameters));
    mgr.addCommand(new DesignCommand("Design_Variants", "Variants",
                                     "Variants: a parameter of a note in steps side by side, each with print time, "
                                     "grams and the print check; click one to take it",
                                     "Design_Variants", "", startVariants));
    mgr.addCommand(new DesignCommand("Design_Compare", "Size Comparison",
                                     "Size comparison: a hand, a battery, a phone, a coin, a credit card or a folding rule "
                                     "next to the model at real size, only in the view",
                                     "Design_Compare", "", startCompare));
    mgr.addCommand(new NoteCommand);
    mgr.addCommand(new ScribbleCommand);
    {
        using DesignGui::ViewProviderScribble;
        using Tool = ViewProviderScribble::Tool;
        const auto tool = [&mgr](const char* name, const char* text, const char* tip, Tool t) {
            mgr.addCommand(new ScribbleTool(name, text, tip, [t](ViewProviderScribble*) { ViewProviderScribble::setTool(t); }));
        };
        tool("Design_ScribblePencil", "Pencil", "Pencil: a soft line, thinner the lighter you press", Tool::Pencil);
        tool("Design_ScribblePen", "Fineliner", "Fineliner: an even, dark line", Tool::Pen);
        tool("Design_ScribbleMarker", "Marker", "Marker: a broad, see-through stroke for highlighting", Tool::Marker);
        // Radierer und Auswählen schalten wie E und V um: noch einmal geht zurück zum Stift (auch für Tablett-Tasten)
        const auto toggle = [&mgr](const char* name, const char* text, const char* tip, Tool t) {
            mgr.addCommand(new ScribbleTool(name, text, tip, [t](ViewProviderScribble*) { ViewProviderScribble::toggleTool(t); }));
        };
        toggle("Design_ScribbleEraser", "Eraser",
               "Eraser (E): wipe over strokes to remove them. E again goes back to the pen. On pens with an eraser end, the back of the pen erases too", Tool::Eraser);
        tool("Design_ScribbleSheet", "Move Sheet",
             "Move Sheet: tap a body face to lay the sheet on it, a straight stroke to stand it up along that line, "
             "or empty space to turn it towards you",
             Tool::Sheet);
        tool("Design_ScribbleLine", "Line", "Line: drag from start to end. It snaps level, plumb and to stroke ends", Tool::Line);
        tool("Design_ScribbleRectangle", "Rectangle", "Rectangle: drag from one corner to the opposite one", Tool::Rectangle);
        tool("Design_ScribbleCircle", "Circle", "Circle: drag from the center outwards", Tool::Circle);
        tool("Design_ScribbleArrow", "Arrow", "Arrow: drag from the tail to the tip", Tool::Arrow);
        tool("Design_ScribbleTriangle", "Triangle", "Triangle: drag across it, the tip points up", Tool::Triangle);
        tool("Design_ScribbleHexagon", "Hexagon", "Hexagon: drag from the center to a corner", Tool::Hexagon);
        tool("Design_ScribbleEllipse", "Ellipse", "Ellipse: drag across it from corner to corner", Tool::Ellipse);
        toggle("Design_ScribbleSelect", "Select",
               "Select (V): tap a stroke or draw around strokes, then drag them. Delete removes them, a colour recolours them",
               Tool::Select);
        tool("Design_ScribbleText", "Text", "Text: click on the sheet and type. Enter or Esc puts it down, Shift+Enter starts a new line", Tool::Text);
        tool("Design_ScribbleFill", "Fill",
             "Fill: tap inside a closed shape to colour it, or draw around an area to fill it", Tool::Fill);
        // Farben: MyStyle-Systemfarben des hellen Modus, das Blatt ist immer hell
        const struct
        {
            const char* name;
            const char* text;
            Base::Color color;
        } inks[] = {
            {"Design_ScribbleBlack", "Black", ViewProviderScribble::ink()},
            {"Design_ScribbleBlue", "Blue", Base::Color(0x0088FFFFu)},
            {"Design_ScribbleRed", "Red", Base::Color(0xFF383CFFu)},
            {"Design_ScribbleGreen", "Green", Base::Color(0x34C759FFu)},
            {"Design_ScribbleYellow", "Yellow", Base::Color(0xFFCC00FFu)},
        };
        std::vector<Base::Color> colors;
        for (const auto& ink : inks) {
            const Base::Color color = ink.color;
            colors.push_back(color);
            mgr.addCommand(new ScribbleTool(ink.name, ink.text, "Color for the next strokes",
                                            [color](ViewProviderScribble*) { ViewProviderScribble::setColor(color); }));
        }
        // für eine Tablett-Taste: reihum durch die Farben oben (eine eigene Farbe geht zurück zur ersten)
        mgr.addCommand(new ScribbleTool("Design_ScribbleNextColor", "Next Color", "Next Color: switch to the next Scribble color",
                                        [colors](ViewProviderScribble*) {
                                            const auto it = std::find(colors.begin(), colors.end(), ViewProviderScribble::color());
                                            const size_t i = it == colors.end() ? colors.size() - 1 : size_t(it - colors.begin());
                                            ViewProviderScribble::setColor(colors[(i + 1) % colors.size()]);
                                        }));
        mgr.addCommand(new ScribbleTool("Design_ScribbleLookAt", "Look At", "Look At (L): view the sheet straight on",
                                        [](ViewProviderScribble* vp) { vp->lookAtSheet(); }));
        mgr.addCommand(new ScribbleTool("Design_ScribbleTracing", "Tracing Paper",
                                        "Tracing Paper: the model shows through the sheet, so you can draw over it",
                                        [](ViewProviderScribble* vp) {
                                            auto scribble = static_cast<Design::Scribble*>(vp->getObject());
                                            scribble->Tracing.setValue(!scribble->Tracing.getValue());
                                        }));
        mgr.addCommand(new ScribbleTool("Design_ScribbleCorrect", "Apply Corrections",
                                        "Apply Corrections: what you wrote on the model (R2, M5, Ø8, +5, 3×, H7, 12) becomes "
                                        "features, after you confirm each one",
                                        readCorrections));
        mgr.addCommand(new ScribbleTool("Design_ScribbleToSketch", "Convert to Sketch",
                                        "Convert to Sketch: lines, circles and rectangles on this sheet become sketch "
                                        "geometry you can dimension and extrude. Written sizes like Ø12, R5 or 40 next "
                                        "to a circle or line become its dimension",
                                        scribbleToSketch));
        mgr.addCommand(new ScribbleTool("Design_ScribbleFocus", "Only the Sheet",
                                        "Only the Sheet (Tab): toolbar, browser and palette fold into a small pill at the top. "
                                        "Tab again brings them back",
                                        [](ViewProviderScribble*) { Gui::Shell::setScribbleFocus(!Gui::Shell::scribbleFocus()); }));
        mgr.addCommand(new ScribbleTool("Design_ScribbleDeleteSelection", "Delete", "Delete the selected strokes (Del)",
                                        [](ViewProviderScribble* vp) { vp->deleteSelection(); }));
        mgr.addCommand(new ScribbleTool("Design_ScribbleFinish", "Finish Scribble", "Finish Scribble (Esc)",
                                        [](ViewProviderScribble* vp) {
                                            Gui::Application::Instance->getDocument(vp->getObject()->getDocument())->resetEdit();
                                        }));
    }
    mgr.addCommand(new DesignCommand("Design_ReplaceFace", "Replace Face",
                                     "Replace Face: select faces of a body, then the target plane or face",
                                     "Part_Extrude", "", [](App::Document* doc) {
                                         startFaceTool(doc, "Design::ReplaceFace", "Replace Face", "Target",
                                                       "Select the faces to replace, then the target plane or face.");
                                     }));
    mgr.addCommand(new DesignCommand("Design_SplitFace", "Split Face",
                                     "Split Face: select faces of a body, then a plane, face or sketch",
                                     "Part_Slice", "", [](App::Document* doc) {
                                         startFaceTool(doc, "Design::SplitFace", "Split Face", "Tool",
                                                       "Select the faces to split, then a plane, face or sketch.");
                                     }));
    mgr.addCommand(new DesignCommand("Design_Emboss", "Emboss",
                                     "Emboss: select sketch profiles or text and the face to emboss on",
                                     "PartDesign_Pad", "", startEmboss));
    mgr.addCommand(new DesignCommand("Design_Joint", "Joint",
                                     "Joint: select a snap point on the component to move, then where to join it",
                                     "Assembly_CreateJointFixed", "J", startJoint));
    mgr.addCommand(new DesignCommand("Design_BuildLinkage", "Build Linkage",
                                     "Build Linkage: turn a stick-figure sketch into printable links with pins and joints",
                                     "Design_BuildLinkage", "", startBuildLinkage));
    mgr.addCommand(new TracePathCommand);
    mgr.addCommand(new DesignCommand("Design_NewComponent", "New Component",
                                     "New Component: an empty part with its own origin, active right away",
                                     "Std_Part", "", startNewComponent));
    mgr.addCommand(new DesignCommand("Design_Chamfer", "Chamfer", "Chamfer: select edges or faces of a body",
                                     "PartDesign_Chamfer", "", [](App::Document* doc) {
                                         startDressUp(doc, "Design::Chamfer", "Chamfer");
                                     }));
}
