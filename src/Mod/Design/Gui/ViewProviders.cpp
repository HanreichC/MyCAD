// SPDX-License-Identifier: LGPL-2.1-or-later

#include "ViewProviders.h"

#include <App/Application.h>
#include <App/Document.h>
#include <Base/Tools.h>
#include <Base/Console.h>
#include <Base/Interpreter.h>
#include <App/DocumentObjectGroup.h>
#include <App/Part.h>
#include <Gui/Application.h>
#include <Gui/Action.h>
#include <Gui/Command.h>
#include <Gui/BitmapFactory.h>
#include <Gui/Control.h>
#include <Gui/Document.h>
#include <Gui/MainWindow.h>
#include <Gui/QuantitySpinBox.h>
#include <Gui/Selection/Selection.h>
#include <Gui/ViewProviderDocumentObject.h>
#include <Mod/Sketcher/App/SketchObject.h>
#include <Gui/TaskView/TaskDialog.h>
#include <Gui/TaskView/TaskView.h>
#include <Mod/Design/App/Features.h>

#include <QCheckBox>
#include <QButtonGroup>
#include <QComboBox>
#include <QFormLayout>
#include <QLabel>
#include <QMessageBox>
#include <QPushButton>
#include <QSpinBox>
#include <QTimer>
#include <Inventor/sensors/SoNodeSensor.h>
#include <Inventor/nodes/SoCamera.h>
#include <optional>
#include <utility>
#include <cstring>
#include <regex>
#include <QLineEdit>
#include <QKeyEvent>
#include <QApplication>
#include <QMouseEvent>
#include <App/ObjectIdentifier.h>
#include <App/Expression.h>
#include <App/QuantityInput.h>
#include <App/VarSet.h>
#include <QDoubleSpinBox>
#include <QFontMetricsF>
#include <QGraphicsItem>
#include <QGraphicsScene>
#include <QGraphicsSceneHoverEvent>
#include <QGraphicsSceneMouseEvent>
#include <QGuiApplication>
#include <QPainter>
#include <QPainterPath>
#include <QFontDatabase>
#include <QPlainTextEdit>
#include <QPointer>
#include <QStyleHints>

#include <Gui/View3DInventor.h>
#include <Gui/View3DInventorViewer.h>
#include <Inventor/SbVec3f.h>
#include <Inventor/nodes/SoCoordinate3.h>
#include <Inventor/nodes/SoFaceSet.h>
#include <Inventor/nodes/SoDepthBuffer.h>
#include <Inventor/nodes/SoDrawStyle.h>
#include <Inventor/nodes/SoLineSet.h>
#include <Inventor/nodes/SoCone.h>
#include <Inventor/nodes/SoSphere.h>
#include <Inventor/nodes/SoTransform.h>
#include <Inventor/nodes/SoTranslation.h>
#include <Inventor/nodes/SoFragmentShader.h>
#include <Inventor/nodes/SoLightModel.h>
#include <Inventor/nodes/SoMaterial.h>
#include <Inventor/nodes/SoPickStyle.h>
#include <Inventor/nodes/SoPolygonOffset.h>
#include <Inventor/actions/SoSearchAction.h>
#include <Inventor/SoPath.h>
#include <Inventor/nodes/SoSeparator.h>
#include <Inventor/nodes/SoShaderParameter.h>
#include <Inventor/nodes/SoShaderProgram.h>
#include <Inventor/nodes/SoSwitch.h>
#include <Inventor/nodes/SoVertexShader.h>
#include <QBrush>
#include <QHBoxLayout>
#include <QPixmap>
#include <QVBoxLayout>

#include <BRepAdaptor_Surface.hxx>
#include <BRepAlgoAPI_Common.hxx>
#include <BRepBndLib.hxx>
#include <Bnd_Box.hxx>
#include <BRepClass3d_SolidClassifier.hxx>
#include <BRepGProp.hxx>
#include <BRepBuilderAPI_MakeVertex.hxx>
#include <BRepExtrema_DistShapeShape.hxx>
#include <BRepBuilderAPI_MakeEdge.hxx>
#include <gp_Ax2.hxx>
#include <gp_Circ.hxx>
#include <Precision.hxx>
#include <BRep_Builder.hxx>
#include <GProp_GProps.hxx>
#include <BRep_Tool.hxx>
#include <Poly_Triangulation.hxx>
#include <TopExp.hxx>
#include <TopTools_IndexedMapOfShape.hxx>
#include <TopoDS.hxx>
#include <gp_Pln.hxx>
#include <TopoDS_Compound.hxx>

#include <functional>

#include <algorithm>
#include <Gui/Shell/GlassPanel.h>
#include <Gui/Shell/Shell.h>
#include <Gui/Shell/Theme.h>
#include <Gui/Shell/ViewCube.h>

using Gui::Shell::T;

using namespace DesignGui;

PROPERTY_SOURCE(DesignGui::ViewProviderBody, PartGui::ViewProviderPartExt)

ViewProviderBody::ViewProviderBody()
{
    // Farben kommen über die View-Parameter, die Textur der Vorgabe hier. Beim Laden überschreibt die Datei beides.
    if (const char* texture = Gui::Shell::defaultBodyTexture()) {
        App::Material material = ShapeAppearance[0];
        material.imagePath = texture;
        ShapeAppearance.setValue(material);
    }
}

QIcon ViewProviderBody::getIcon() const
{
    return Gui::BitmapFactory().pixmap("PartDesign_Body");
}

namespace
{
bool printViewOn = false;

/// Muster der Druckansicht, damit nicht nur die Farbe trägt: 1 Schraffur (Überhang), 2 Punkte (Bett), 3 Kreuz (Wand),
/// 4 Querstreifen (Fräsen: zu tief).
/// Lücken zeigen den Körper darunter.
const char* const PrintVertex = R"(
#version 120
void main()
{
    gl_FrontColor = gl_Color;
    gl_Position = ftransform();
}
)";
const char* const PrintFragment = R"(
#version 120
uniform int pattern;
void main()
{
    vec2 p = gl_FragCoord.xy;
    if (pattern == 1 && mod(p.x + p.y, 9.0) >= 4.0) discard;
    if (pattern == 2 && (mod(p.x, 6.0) >= 3.0 || mod(p.y, 6.0) >= 3.0)) discard;
    if (pattern == 3 && mod(p.x + p.y, 9.0) >= 3.0 && mod(p.x - p.y, 9.0) >= 3.0) discard;
    if (pattern == 4 && mod(p.y, 6.0) >= 2.0) discard;
    gl_FragColor = gl_Color;
}
)";

SoSeparator* printLayer(const std::vector<Base::Vector3f>& triangles, const QColor& color, int pattern)
{
    auto sep = new SoSeparator;
    auto material = new SoMaterial;
    material->diffuseColor.setValue(float(color.redF()), float(color.greenF()), float(color.blueF()));
    sep->addChild(material);
    auto program = new SoShaderProgram;
    auto vertex = new SoVertexShader;
    vertex->sourceType = SoShaderObject::GLSL_PROGRAM;
    vertex->sourceProgram = PrintVertex;
    auto fragment = new SoFragmentShader;
    fragment->sourceType = SoShaderObject::GLSL_PROGRAM;
    fragment->sourceProgram = PrintFragment;
    auto kind = new SoShaderParameter1i;
    kind->name = "pattern";
    kind->value = pattern;
    fragment->parameter.addNode(kind);
    program->shaderObject.addNode(vertex);
    program->shaderObject.addNode(fragment);
    sep->addChild(program);
    auto coords = new SoCoordinate3;
    coords->point.setNum(int(triangles.size()));
    SbVec3f* points = coords->point.startEditing();
    for (size_t i = 0; i < triangles.size(); ++i) {
        points[i].setValue(triangles[i].x, triangles[i].y, triangles[i].z);
    }
    coords->point.finishEditing();
    sep->addChild(coords);
    auto faces = new SoFaceSet;
    faces->numVertices.setNum(int(triangles.size() / 3));
    int32_t* counts = faces->numVertices.startEditing();
    std::fill(counts, counts + triangles.size() / 3, 3);
    faces->numVertices.finishEditing();
    sep->addChild(faces);
    return sep;
}

/// Musterfeld für die Legende, wie in der Ansicht
QPixmap swatch(const QColor& color, Qt::BrushStyle style)
{
    QPixmap pix(18, 18);
    pix.fill(Qt::transparent);
    QPainter p(&pix);
    p.setRenderHint(QPainter::Antialiasing);
    p.setPen(QPen(color, 1.5));
    p.setBrush(QBrush(color, style));
    p.drawRoundedRect(QRectF(1, 1, 16, 16), 3, 3);
    return pix;
}

/// Linie für die Legende (Fräsen: scharfe Innenecke), wie in der Ansicht
QPixmap lineSwatch(const QColor& color)
{
    QPixmap pix(18, 18);
    pix.fill(Qt::transparent);
    QPainter p(&pix);
    p.setRenderHint(QPainter::Antialiasing);
    p.setPen(QPen(color, 4, Qt::SolidLine, Qt::RoundCap));
    p.drawLine(QPointF(9, 3), QPointF(9, 15));
    return pix;
}

/// Lage eines Panels, die kein anderes sichtbares Glas-Panel der Szene überdeckt (Scribble-Palette, Post-its,
/// Korrektur-Karten, Legende): so lange nach unten (down) bzw. oben schieben, bis es frei ist, aber in der Szene bleiben
QRectF freeSpot(const Gui::Shell::GlassPanel* self, QRectF rect, bool down)
{
    const QRectF area = self->scene()->sceneRect();
    for (bool moved = true; moved && rect.top() >= area.top() && rect.bottom() <= area.bottom();) {
        moved = false;
        for (QGraphicsItem* item : self->scene()->items()) {
            auto other = dynamic_cast<Gui::Shell::GlassPanel*>(item);
            const QRectF glass = other ? other->mapRectToScene(other->shape().boundingRect()) : QRectF();
            if (other && other != self && other->isVisible() && glass.intersects(rect)) {
                rect.moveTop(down ? glass.bottom() + 12 : glass.top() - 12 - rect.height());
                moved = true;
            }
        }
    }
    rect.moveTop(std::clamp(rect.top(), area.top(), area.bottom() - rect.height()));
    return rect;
}

/// Legende der Druckansicht rechts unter dem ViewCube in der aktiven Ansicht, mit den Knöpfen "Diese Fläche nach unten" und "Drucken"
class PrintLegend
{
public:
    PrintLegend()
    {
        // Strg+Z/Strg+Y: die zurückgeholte Form kommt ohne Neuberechnen, Ansicht und Vorschläge folgen ihr hier
        for (auto* signal : {&App::GetApplication().signalUndo, &App::GetApplication().signalRedo}) {
            signal->connect([] {
                QTimer::singleShot(0, [] {
                    if (DesignGui::printView()) {
                        DesignGui::refreshPrintView();
                    }
                });
            });
        }
    }

    void show(bool on)
    {
        auto view = qobject_cast<Gui::View3DInventor*>(Gui::getMainWindow()->activeWindow());
        Gui::View3DInventorViewer* viewer = view ? view->getViewer() : nullptr;
        if (!on || !viewer) {
            if (panel) {
                panel->hide();
            }
            resized.stop();
            return;
        }
        if (!panel) {
            build();
        }
        if (panel->scene() != viewer->scene()) {
            if (panel->scene()) {
                panel->scene()->removeItem(panel);
            }
            viewer->scene()->addItem(panel);
            // H5: einer Notiz oder einem anderen Panel ausweichen, das später erscheint oder wandert (vorher im
            // 250-ms-Takt); bleibt die Lage gleich, ändert setGeometry nichts und es bleibt ruhig
            QObject::connect(viewer->scene(), &QGraphicsScene::changed, panel, [this] { place(); }, Qt::QueuedConnection);
        }
        this->viewer = viewer;
        refreshFixes();
        place();
        panel->show();
        resized.start(viewer);
    }

    /// Phase 11.3 Druckbar machen: je Schritt, der mit einer Einstellung besser druckt, eine Zeile mit Übernehmen.
    /// E17: Zeilen und Knöpfe nach der Fertigungsart des Designs (Fräsen: Innenecken runden oder Dogbone)
    void refreshFixes()
    {
        if (!fixBox || !bedRow) {
            return;
        }
        for (QWidget* w : fixBox->findChildren<QWidget*>(QString(), Qt::FindDirectChildrenOnly)) {
            delete w;
        }
        App::Document* doc = App::GetApplication().getActiveDocument();
        const std::string process = doc ? Design::process(doc) : "FDM";
        refreshRows(process);
        if (process != "FDM") {
            bedRow->hide();
            process == "CNC" ? millFixes(doc) : process == "Resin" ? resinFixes(doc) : laserSummary(doc);
            return;
        }
        // 12.8: passt es so nicht aufs Bett, steht es hier (Lage vorschlagen dreht es, wenn es anders passt)
        Design::Body* big = doc ? Design::tooBigToPrint(doc) : nullptr;
        if (big) {
            const Base::Vector3d size = Design::printSize(big);
            const auto mm = [](double v) { return QString::number(v, 'f', 0); };
            bedText->setText(T("%1 is larger than the print bed: %2 × %3 × %4 mm")
                                 .arg(QString::fromUtf8(big->Label.getValue()), mm(size.x), mm(size.y), mm(size.z)));
        }
        bedRow->setVisible(big);
        const auto fixes = doc ? Design::printFixes(doc) : std::vector<Design::PrintFix>();
        fixBox->setVisible(!fixes.empty());
        auto lay = static_cast<QVBoxLayout*>(fixBox->layout());
        if (!fixes.empty()) {
            lay->addWidget(Gui::Shell::sectionLabel(T("Make printable")));
        }
        std::vector<std::tuple<App::DocumentObjectT, std::string, double>> all;
        for (const auto& fix : fixes) {
            auto row = new QWidget;
            row->setObjectName(QStringLiteral("PrintFix"));
            auto line = new QHBoxLayout(row);
            line->setContentsMargins(0, 0, 0, 0);
            auto text = new QLabel(QStringLiteral("%1: %2").arg(QString::fromUtf8(fix.feature->Label.getValue()),
                                                                 T(fix.label.c_str()).arg(fix.value)));
            text->setWordWrap(true);
            line->addWidget(text, 1);
            auto apply = new QPushButton(T("Apply"));
            apply->setAutoDefault(false);
            const App::DocumentObjectT target(fix.feature);
            const std::string property = fix.property;
            const double value = fix.value;
            QObject::connect(apply, &QPushButton::clicked, apply, [this, target, property, value] {
                QTimer::singleShot(0, [this, target, property, value] { applyFixes({{target, property, value}}); });
            });
            line->addWidget(apply);
            lay->addWidget(row);
            all.emplace_back(target, property, value);
        }
        if (all.size() > 1) {
            auto every = new QPushButton(T("Apply All"));
            every->setAutoDefault(false);
            QObject::connect(every, &QPushButton::clicked, every, [this, all] {
                QTimer::singleShot(0, [this, all] { applyFixes(all); });
            });
            lay->addWidget(every);
        }
        if (panel) {
            panel->content()->adjustSize();
            place();
        }
    }

private:
    /// Titel, Umschalter, Zeilen und Knöpfe der Legende für Drucken, Fräsen, Lasern oder Harz
    void refreshRows(const std::string& process)
    {
        const bool cnc = process == "CNC", laser = process == "Laser", resin = process == "Resin";
        const auto& theme = Gui::Shell::theme();
        const auto params = App::GetApplication().GetParameterGroupByPath("User parameter:BaseApp/Preferences/MyCAD");
        const double tool = params->GetFloat("MillTool", 6), depth = params->GetFloat("MillDepth", 4);
        struct Row
        {
            QColor color;
            Qt::BrushStyle style;  // NoBrush: Linie (Innenecke)
            QString text;
        };
        const std::vector<Row> rows = cnc
            ? std::vector<Row> {{theme.red, Qt::BDiagPattern, T("Not reachable from above")},
                                {theme.yellow, Qt::DiagCrossPattern, T("Narrower than the tool (Ø%1 mm)").arg(tool)},
                                {theme.purple, Qt::HorPattern, T("Deeper than %1 mm (%2 × tool Ø)").arg(tool * depth).arg(depth)},
                                {theme.orange, Qt::NoBrush, T("Sharp inner corner")},
                                {theme.green, Qt::Dense5Pattern, T("Lies on the table")}}
            : laser
            ? std::vector<Row> {{theme.red, Qt::BDiagPattern, T("Not cut from one flat plate")},
                                {theme.green, Qt::Dense5Pattern, T("Outline the laser cuts")}}
            : resin
            ? std::vector<Row> {{theme.red, Qt::BDiagPattern, T("Overhang over %1°").arg(params->GetFloat("OverhangAngle", 45))},
                                {theme.purple, Qt::HorPattern, T("Hollow without a drain")},
                                {theme.green, Qt::Dense5Pattern, T("Lies on the build plate")},
                                {theme.yellow, Qt::DiagCrossPattern,
                                 T("Wall thinner than %1 mm").arg(params->GetFloat("ResinWall", 0.6))}}
            : std::vector<Row> {{theme.red, Qt::BDiagPattern, T("Overhang over %1°").arg(params->GetFloat("OverhangAngle", 45))},
                                {theme.green, Qt::Dense5Pattern, T("Lies on the bed")},
                                {theme.yellow, Qt::DiagCrossPattern,
                                 T("Wall thinner than %1 mm").arg(params->GetFloat("MinWall", 0.8))}};
        title->setText(cnc ? T("Milling View") : laser ? T("Laser View") : resin ? T("Resin View") : T("Print View"));
        leave->setText(cnc     ? T("Exit Milling View")
                       : laser ? T("Exit Laser View")
                       : resin ? T("Exit Resin View")
                               : T("Exit Print View"));
        processBox->findChild<QButtonGroup*>()->button(cnc ? 1 : laser ? 2 : resin ? 3 : 0)->setChecked(true);
        for (size_t i = 0; i < std::size(rowBox); ++i) {
            rowBox[i]->setVisible(i < rows.size());
            if (i < rows.size()) {
                icons[i]->setPixmap(rows[i].style == Qt::NoBrush ? lineSwatch(rows[i].color) : swatch(rows[i].color, rows[i].style));
                texts[i]->setText(rows[i].text);
            }
        }
        for (const auto& [w, processes] : buttons) {
            w->setVisible(processes.contains(QString::fromStdString(process)));
        }
    }

    /// Laser: wie viele Platten welcher Dicke, und der Export dafür
    void laserSummary(App::Document* doc)
    {
        Gui::Document* gdoc = Gui::Application::Instance->getDocument(doc);
        std::map<double, int> plates;  // Dicke auf 0,01 mm → Zahl
        int notFlat = 0;
        for (auto obj : gdoc ? doc->getObjectsOfType(Design::Body::getClassTypeId()) : std::vector<App::DocumentObject*>()) {
            auto vp = dynamic_cast<ViewProviderBody*>(gdoc->getViewProvider(obj));
            if (!vp || !vp->Visibility.getValue()) {
                continue;
            }
            for (const double t : vp->plates) {
                ++plates[std::round(t * 100) / 100];
            }
            notFlat += vp->notFlat;
        }
        QStringList parts;
        for (const auto& [t, n] : plates) {
            parts << T("%1 × %2 mm").arg(n).arg(t);
        }
        auto lay = static_cast<QVBoxLayout*>(fixBox->layout());
        lay->addWidget(Gui::Shell::sectionLabel(T("Plates")));
        auto text = new QLabel(parts.isEmpty() ? T("None yet: a plate is a flat part with straight edges, like an extrusion.")
                                               : parts.join(QStringLiteral(", ")));
        text->setObjectName(QStringLiteral("LaserPlates"));
        text->setWordWrap(true);
        lay->addWidget(text);
        if (notFlat) {
            auto warn = new QLabel(T("%1 bodies are not flat and are left out").arg(notFlat));
            warn->setWordWrap(true);
            lay->addWidget(warn);
        }
        fixBox->setVisible(true);
        if (panel) {
            panel->content()->adjustSize();
            place();
        }
    }

    /// Harz ablaufen lassen: je Körper mit geschlossenem Hohlraum eine Zeile mit Ablauflöchern
    void resinFixes(App::Document* doc)
    {
        Gui::Document* gdoc = Gui::Application::Instance->getDocument(doc);
        auto lay = static_cast<QVBoxLayout*>(fixBox->layout());
        bool any = false;
        for (auto obj : gdoc ? doc->getObjectsOfType(Design::Body::getClassTypeId()) : std::vector<App::DocumentObject*>()) {
            auto vp = dynamic_cast<ViewProviderBody*>(gdoc->getViewProvider(obj));
            if (!vp || !vp->Visibility.getValue() || vp->hollows == 0) {
                continue;
            }
            if (!any) {
                lay->addWidget(Gui::Shell::sectionLabel(T("Drain the resin")));
                any = true;
            }
            auto row = new QWidget;
            row->setObjectName(QStringLiteral("ResinFix"));
            auto line = new QHBoxLayout(row);
            line->setContentsMargins(0, 0, 0, 0);
            const QString label = QString::fromUtf8(obj->Label.getValue());
            auto text = new QLabel(vp->hollows == 1 ? T("%1: a hollow without a drain").arg(label)
                                                    : T("%1: %2 hollows without a drain").arg(label).arg(vp->hollows));
            text->setWordWrap(true);
            line->addWidget(text, 1);
            auto button = new QPushButton(T("Add Drain Holes"));
            button->setAutoDefault(false);
            const App::DocumentObjectT target(obj);
            QObject::connect(button, &QPushButton::clicked, button, [target] {
                QTimer::singleShot(0, [target] {
                    auto body = freecad_cast<Design::Body*>(target.getObject());
                    if (!body) {
                        return;
                    }
                    body->getDocument()->openTransaction("Drain Holes");
                    Design::drainHollows(body);
                    body->getDocument()->commitTransaction();
                    DesignGui::refreshPrintView();
                });
            });
            line->addWidget(button);
            lay->addWidget(row);
        }
        fixBox->setVisible(any);
        if (panel) {
            panel->content()->adjustSize();
            place();
        }
    }

    /// Fräsbar machen: je Körper mit scharfen Innenecken eine Zeile mit Runden und Dogbone
    void millFixes(App::Document* doc)
    {
        Gui::Document* gdoc = Gui::Application::Instance->getDocument(doc);
        auto lay = static_cast<QVBoxLayout*>(fixBox->layout());
        bool any = false;
        for (auto obj : gdoc ? doc->getObjectsOfType(Design::Body::getClassTypeId()) : std::vector<App::DocumentObject*>()) {
            auto vp = dynamic_cast<ViewProviderBody*>(gdoc->getViewProvider(obj));
            if (!vp || !vp->Visibility.getValue() || vp->sharpCorners == 0) {
                continue;
            }
            if (!any) {
                lay->addWidget(Gui::Shell::sectionLabel(T("Make machinable")));
                any = true;
            }
            auto row = new QWidget;
            row->setObjectName(QStringLiteral("MillFix"));
            auto line = new QHBoxLayout(row);
            line->setContentsMargins(0, 0, 0, 0);
            auto text = new QLabel(T("%1: %2 sharp inner corners").arg(QString::fromUtf8(obj->Label.getValue())).arg(vp->sharpCorners));
            text->setWordWrap(true);
            line->addWidget(text, 1);
            const App::DocumentObjectT target(obj);
            for (const auto& [label, dogbone] : {std::pair {T("Round"), false}, std::pair {T("Add Dogbones"), true}}) {
                auto button = new QPushButton(label);
                button->setAutoDefault(false);
                QObject::connect(button, &QPushButton::clicked, button, [target, dogbone = dogbone] {
                    QTimer::singleShot(0, [target, dogbone] {
                        auto body = freecad_cast<Design::Body*>(target.getObject());
                        if (!body) {
                            return;
                        }
                        body->getDocument()->openTransaction("Make Machinable");
                        try {
                            Design::millCorners(body, dogbone);
                            body->getDocument()->commitTransaction();
                        }
                        catch (const Base::Exception& e) {  // Hinweis unter dem ViewCube wie die übrigen Werkzeuge
                            body->getDocument()->abortTransaction();
                            Base::Console().send<Base::LogStyle::Notification, Base::IntendedRecipient::User,
                                                 Base::ContentType::Translated>("MyCAD", "{}", T(e.what()).toStdString());
                        }
                        DesignGui::refreshPrintView();
                    });
                });
                line->addWidget(button);
            }
            lay->addWidget(row);
        }
        fixBox->setVisible(any);
        if (panel) {
            panel->content()->adjustSize();
            place();
        }
    }

    /// E17: Fertigungsart des aktiven Designs; gespeichert mit dem Design, kein Schritt zum Rückgängigmachen
    void setProcess(const char* process)
    {
        App::Document* doc = App::GetApplication().getActiveDocument();
        if (!doc || Design::process(doc) == process) {
            return;
        }
        Gui::Shell::BusyScope busy(T("Preparing the print view …"));
        Design::setProcess(doc, process);
        DesignGui::refreshPrintView();
    }

    /// Vorschläge übernehmen: eine Transaktion (Strg+Z nimmt alle zurück), danach neu prüfen
    void applyFixes(const std::vector<std::tuple<App::DocumentObjectT, std::string, double>>& fixes)
    {
        App::Document* doc = nullptr;
        for (const auto& [target, property, value] : fixes) {
            App::DocumentObject* obj = target.getObject();
            if (!obj) {
                continue;
            }
            if (!doc) {
                doc = obj->getDocument();
                doc->openTransaction("Make Printable");
            }
            App::Property* prop = obj->getPropertyByName(property.c_str());
            if (auto flag = freecad_cast<App::PropertyBool*>(prop)) {
                flag->setValue(value != 0);
            }
            else if (auto number = freecad_cast<App::PropertyFloat*>(prop)) {
                number->setValue(value);
            }
        }
        if (doc) {
            doc->recompute();
            doc->commitTransaction();
        }
        DesignGui::refreshPrintView();
        refreshFixes();
    }

    void build()
    {
        // das alte Panel starb mit der Szene eines geschlossenen Designs, seine Knöpfe mit; ohne clear rief refreshRows
        // setVisible auf sie (SIGSEGV, GUI-Fuzz 08.12.)
        buttons.clear();
        const auto& theme = Gui::Shell::theme();
        auto content = new QWidget;
        content->setObjectName(QStringLiteral("PrintLegend"));
        auto lay = new QVBoxLayout(content);
        lay->setContentsMargins(14, 12, 14, 12);
        lay->setSpacing(6);
        title = new QLabel;  // Text, Zeilen und Umschalter setzt refreshRows
        Gui::Shell::setTextStyle(title, Gui::Shell::Text::Headline);
        lay->addWidget(title);
        // E17: wie das Design gefertigt wird
        processBox = Gui::Shell::segmented({T("3D Print"), T("CNC"), T("Laser"), T("Resin")}, 0, [this](int i) {
            static const char* processes[] = {"FDM", "CNC", "Laser", "Resin"};
            QTimer::singleShot(0, [this, i] { setProcess(processes[i]); });
        });
        lay->addWidget(processBox);
        for (size_t i = 0; i < std::size(rowBox); ++i) {
            rowBox[i] = new QWidget;
            auto line = new QHBoxLayout(rowBox[i]);
            line->setContentsMargins(0, 0, 0, 0);
            icons[i] = new QLabel;
            line->addWidget(icons[i]);
            texts[i] = new QLabel;
            line->addWidget(texts[i], 1);
            lay->addWidget(rowBox[i]);
        }
        bedRow = new QWidget;
        auto bedLine = new QHBoxLayout(bedRow);
        bedLine->setContentsMargins(0, 0, 0, 0);
        bedText = new QLabel;
        bedText->setObjectName(QStringLiteral("PrintBedSize"));
        bedText->setWordWrap(true);
        bedText->setStyleSheet(QStringLiteral("color: %1;").arg(theme.red.name()));
        bedLine->addWidget(bedText, 1);
        auto split = new QPushButton(T("Split"));
        split->setAutoDefault(false);
        QObject::connect(split, &QPushButton::clicked, split, [] {
            QTimer::singleShot(0, [] { Gui::Application::Instance->commandManager().runCommandByName("Design_PrintSplit"); });
        });
        bedLine->addWidget(split);
        bedRow->hide();
        lay->addWidget(bedRow);
        fixBox = new QWidget;
        auto fixLayout = new QVBoxLayout(fixBox);
        fixLayout->setContentsMargins(0, 6, 0, 2);
        fixLayout->setSpacing(6);
        lay->addWidget(fixBox);
        // Untereinander wie die Zeilen der Sketch Palette: nebeneinander waren die drei Knöpfe gedrängt (2026-11-25)
        lay->addSpacing(6);
        // je Knopf die Fertigungsarten, bei denen er da ist: beim Fräsen liegt die Unterseite auf dem Tisch, der Laser
        // schneidet jede Platte flach
        for (const auto& [text, command, processes] :
             {std::tuple {T("Suggest Orientation"), "Design_PrintSuggest", QStringList {QStringLiteral("FDM")}},
              std::tuple {T("Choose Bottom Face"), "Design_PrintDown",
                          QStringList {QStringLiteral("FDM"), QStringLiteral("CNC"), QStringLiteral("Resin")}},
              std::tuple {T("Print"), "Design_Print", QStringList {QStringLiteral("FDM")}},
              std::tuple {T("Export for Laser"), "Design_LaserExport", QStringList {QStringLiteral("Laser")}}}) {
            auto button = new QPushButton(text);
            button->setAutoDefault(false);
            button->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
            QObject::connect(button, &QPushButton::clicked, button, [command = command] {
                Gui::Application::Instance->commandManager().runCommandByName(command);
            });
            lay->addWidget(button);
            buttons.emplace_back(button, processes);
        }
        lay->addSpacing(8);
        // H1: verlassen wie "Finish Sketch" in der Sketch Palette (blau, unten), nicht nur über einen zweiten Klick oben
        leave = new QPushButton(T("Exit Print View"));
        leave->setObjectName(QStringLiteral("ExitPrintView"));
        leave->setAutoDefault(false);
        QObject::connect(leave, &QPushButton::clicked, leave, [] { QTimer::singleShot(0, [] { DesignGui::setPrintView(false); }); });
        lay->addWidget(leave);
        panel = new Gui::Shell::GlassPanel(content, Gui::Shell::Token::RadiusPanel, true);
        panel->setZValue(8);
        // H5: nachziehen, wenn die Ansicht ihre Größe ändert (resized) oder ein Werkzeug-Panel auf- oder zugeht
        QObject::connect(&Gui::Control(), &Gui::ControlSingleton::dialogChanged, panel, [this] { place(); },
                         Qt::QueuedConnection);
    }

    void place()
    {
        if (!panel || !viewer || !panel->scene()) {
            return;
        }
        const QRectF area = panel->scene()->sceneRect();
        const QSizeF size = panel->content()->sizeHint();
        // Rechts unter dem ViewCube wie die Sketch Palette (vorher unten rechts: anders als jedes andere Modus-Panel)
        constexpr qreal m = Gui::Shell::Token::WindowInset;
        qreal top = area.top() + 170;
        for (QGraphicsItem* item : panel->scene()->items()) {
            if (auto cube = dynamic_cast<Gui::Shell::ViewCube*>(item); cube && cube->isVisible()) {
                top = cube->sceneBoundingRect().bottom() + m;
            }
        }
        panel->setGeometry(freeSpot(panel, QRectF(area.right() - size.width() - m, top, size.width(), size.height()), true));
    }

    QPointer<Gui::Shell::GlassPanel> panel;  // stirbt mit der Szene eines geschlossenen Designs
    QLabel* title = nullptr;
    QPushButton* leave = nullptr;
    QWidget* processBox = nullptr;
    QWidget* rowBox[5] = {};
    QLabel* icons[5] = {};
    QLabel* texts[5] = {};
    std::vector<std::pair<QWidget*, QStringList>> buttons;  ///< Knopf und die Fertigungsarten, bei denen er da ist
    QPointer<QWidget> fixBox;
    QPointer<QLabel> bedText;
    QPointer<QWidget> bedRow;
    QPointer<Gui::View3DInventorViewer> viewer;
    DesignGui::CameraFollow resized {[this] { place(); }};  // folgt auch der Größe der Ansicht
};

PrintLegend& legend()
{
    static PrintLegend l;
    return l;
}

template<class F>
void forEachBody(F f)
{
    for (App::Document* doc : App::GetApplication().getDocuments()) {
        Gui::Document* gdoc = Gui::Application::Instance->getDocument(doc);
        for (auto obj : gdoc ? doc->getObjectsOfType(Design::Body::getClassTypeId()) : std::vector<App::DocumentObject*>()) {
            if (auto vp = dynamic_cast<ViewProviderBody*>(gdoc->getViewProvider(obj))) {
                f(vp);
            }
        }
    }
}
}  // namespace

namespace
{
/// Text der Karte (übersetzt)
QString correctionText(const Design::Correction& c)
{
    const auto n = [](double v) { return QString::number(v, 'g', 6); };
    const double v = c.command.value;
    const bool round = c.body && c.element.rfind("Face", 0) == 0
        && BRepAdaptor_Surface(TopoDS::Face(c.body->Shape.getShape().getSubShape(c.element.c_str()))).GetType()
            == GeomAbs_Cylinder;
    switch (c.command.kind) {
        case RedPen::Kind::Fillet: return T("Fillet R%1 on 1 edge").arg(n(v));
        case RedPen::Kind::Chamfer: return T("Chamfer %1 mm on 1 edge").arg(n(v));
        case RedPen::Kind::Offset: return (v > 0 ? T("Pull face by %1 mm") : T("Push face by %1 mm")).arg(n(std::abs(v)));
        case RedPen::Kind::Thread: return (round ? T("Thread %1") : T("Tapped hole %1")).arg(QString::fromStdString(c.command.size));
        case RedPen::Kind::Diameter: return (round ? T("Diameter %1 mm") : T("Hole Ø%1 mm")).arg(n(v));
        case RedPen::Kind::Fit: return c.command.fit == "print" ? T("3D print fit") : T("Fit %1").arg(QString::fromStdString(c.command.fit));
        case RedPen::Kind::Pattern: return T("Pattern %1×").arg(c.command.count);
        case RedPen::Kind::Value: return T("Dimension %1 mm").arg(n(v));
        case RedPen::Kind::Remove: return T("Remove face");
        default: return QString::fromStdString(c.text);
    }
}

/// Zeigen auf eine Karte hebt ihr Ziel im Modell hervor (Vorschau, wo es wirkt)
class HoverSelect: public QObject
{
public:
    HoverSelect(QWidget* row, std::function<void(bool)> hover)
        : QObject(row)
        , hover(std::move(hover))
    {
        row->installEventFilter(this);
    }

protected:
    bool eventFilter(QObject*, QEvent* event) override
    {
        if (event->type() == QEvent::Enter || event->type() == QEvent::Leave) {
            hover(event->type() == QEvent::Enter);
        }
        return false;
    }

private:
    std::function<void(bool)> hover;
};

class CorrectionCards
{
public:
    void show(App::Document* doc, const std::vector<Design::Correction>& list)
    {
        auto view = qobject_cast<Gui::View3DInventor*>(Gui::getMainWindow()->activeWindow());
        if (list.empty() || !view) {
            if (panel) {
                panel->hide();
            }
            return;
        }
        hidePreview();
        corrections = list;
        docName = doc->getName();
        if (!panel) {
            content = new QWidget;
            content->setObjectName(QStringLiteral("Corrections"));
            panel = new Gui::Shell::GlassPanel(content, Gui::Shell::Token::RadiusPanel, true);
            panel->setZValue(9);
        }
        delete content->layout();
        for (QWidget* w : content->findChildren<QWidget*>(Qt::FindDirectChildrenOnly)) {
            delete w;
        }
        auto lay = new QVBoxLayout(content);
        lay->setContentsMargins(14, 12, 14, 12);
        lay->setSpacing(8);
        auto title = new QLabel(T("Corrections"));
        Gui::Shell::setTextStyle(title, Gui::Shell::Text::Headline);
        lay->addWidget(title);
        rows.clear();
        for (size_t i = 0; i < corrections.size(); ++i) {
            lay->addWidget(row(i));
        }
        auto bottom = new QHBoxLayout;
        auto all = new QPushButton(T("Apply All"));
        all->setAutoDefault(false);
        QObject::connect(all, &QPushButton::clicked, all, [this] {
            if (previewing >= 0) {
                apply(size_t(previewing));  // die gezeigte zuerst übernehmen
            }
            for (size_t i = 0; i < corrections.size(); ++i) {
                apply(i);
            }
        });
        auto close = new QPushButton(T("Close"));
        close->setAutoDefault(false);
        QObject::connect(close, &QPushButton::clicked, close, [this] {
            hidePreview();
            QTimer::singleShot(0, [this] { panel->hide(); });
        });
        bottom->addWidget(all);
        bottom->addWidget(close);
        lay->addLayout(bottom);
        Gui::View3DInventorViewer* viewer = view->getViewer();
        if (panel->scene() != viewer->scene()) {
            if (panel->scene()) {
                panel->scene()->removeItem(panel);
            }
            viewer->scene()->addItem(panel);
        }
        // rechts unter dem ViewCube; neue Zeilen haben ihre Größe erst, wenn sie gezeigt sind: danach nochmal messen
        place = [this, viewer] {
            const QRectF area = viewer->scene()->sceneRect();
            const QSizeF size = content->sizeHint().expandedTo(QSize(320, 0));
            panel->setGeometry(freeSpot(panel, QRectF(area.right() - size.width() - 24, area.top() + 300, size.width(), size.height()), true));
        };
        place();
        panel->show();
        QTimer::singleShot(0, panel, place);
    }

private:
    struct Row
    {
        QLabel* status = nullptr;
        QPushButton* apply = nullptr;
        QPushButton* discard = nullptr;
        QPushButton* show = nullptr;
        QComboBox* choice = nullptr;
        bool done = false;
    };

    QWidget* row(size_t i)
    {
        const Design::Correction& c = corrections[i];
        auto w = new QWidget;
        auto lay = new QVBoxLayout(w);
        lay->setContentsMargins(0, 0, 0, 0);
        lay->setSpacing(4);
        auto line = new QHBoxLayout;
        const QString said = QString::fromStdString(c.text), does = correctionText(c);
        auto text = new QLabel(does == said ? said : QStringLiteral("%1  →  %2").arg(said, does));  // Notiz: nur ihr Text
        text->setWordWrap(true);
        line->addWidget(text, 1);
        Row r;
        r.apply = new QPushButton(T("Apply"));
        r.apply->setAutoDefault(false);
        r.apply->setAccessibleName(T("Apply") + QLatin1Char(' ') + QString::fromStdString(c.text));
        QObject::connect(r.apply, &QPushButton::clicked, r.apply, [this, i] { apply(i); });
        auto discard = new QPushButton(T("Discard"));
        discard->setAutoDefault(false);
        r.discard = discard;
        r.show = new QPushButton(T("Show"));
        r.show->setAutoDefault(false);
        r.show->setAccessibleName(T("Show") + QLatin1Char(' ') + QString::fromStdString(c.text));
        r.show->setToolTip(T("Show the result in the model; Apply keeps it"));
        QObject::connect(r.show, &QPushButton::clicked, r.show, [this, i] {
            if (previewing == int(i)) {
                hidePreview();
            }
            else {
                showPreview(i);
            }
        });
        line->addWidget(r.show);
        QObject::connect(discard, &QPushButton::clicked, discard, [this, i] {
            if (previewing == int(i)) {
                hidePreview();
            }
            finish(i, T("Discarded"));
        });
        line->addWidget(r.apply);
        line->addWidget(discard);
        lay->addLayout(line);
        if (!c.alternatives.empty()) {  // gleich nah: wählen statt raten, die Wahl zeigt sich im Modell
            r.choice = new QComboBox;
            r.choice->setAccessibleName(T("Which one?"));
            for (const auto& a : c.alternatives) {
                r.choice->addItem(QString::fromStdString(a));
            }
            QObject::connect(r.choice, &QComboBox::currentIndexChanged, r.choice, [this, i](int) { highlight(i, true); });
            auto pick = new QHBoxLayout;
            pick->addWidget(new QLabel(T("Which one?")));
            pick->addWidget(r.choice, 1);
            lay->addLayout(pick);
        }
        r.status = new QLabel(c.error.empty() ? QString() : T(c.error.c_str()));
        r.status->setWordWrap(true);
        r.status->setVisible(!c.error.empty());
        r.apply->setEnabled(c.error.empty());
        r.show->setEnabled(c.error.empty());
        lay->addWidget(r.status);
        rows.push_back(r);
        new HoverSelect(w, [this, i](bool on) { highlight(i, on); });
        return w;
    }

    std::string target(size_t i) const
    {
        return rows[i].choice ? rows[i].choice->currentText().toStdString() : corrections[i].element;
    }

    void highlight(size_t i, bool on)
    {
        Gui::Selection().clearSelection();
        const Design::Correction& c = corrections[i];
        if (on && c.body && c.body->isAttachedToDocument() && !target(i).empty() && target(i).find('.') == std::string::npos) {
            Gui::Selection().addSelection(docName.c_str(), c.body->getNameInDocument(), target(i).c_str());
        }
    }

    /// Vorschau: das Feature probehalber anlegen (offene Transaktion); Ausblenden nimmt es zurück, Ausführen behält es.
    /// Solange sie offen ist, speichert MyCAD nicht (Shell: keine offene Transaktion).
    void showPreview(size_t i)
    {
        hidePreview();
        App::Document* doc = App::GetApplication().getDocument(docName.c_str());
        if (!doc || rows[i].done) {
            return;
        }
        Design::Correction c = corrections[i];
        c.element = target(i);
        std::string error;
        Gui::Selection().clearSelection();
        doc->openTransaction("Red Pen");
        if (!Design::applyCorrection(c, error)) {
            doc->abortTransaction();
            status(i, T(error.c_str()));
            return;
        }
        previewing = int(i);
        rows[i].show->setText(T("Hide"));
    }

    void hidePreview()
    {
        if (previewing < 0) {
            return;
        }
        rows[size_t(previewing)].show->setText(T("Show"));
        previewing = -1;
        if (App::Document* doc = App::GetApplication().getDocument(docName.c_str())) {
            doc->abortTransaction();
        }
    }

    void apply(size_t i)
    {
        Row& r = rows[i];
        if (r.done || !corrections[i].error.empty()) {
            return;
        }
        App::Document* doc = App::GetApplication().getDocument(docName.c_str());
        if (!doc) {
            return;
        }
        if (previewing == int(i)) {  // gezeigt: genau das behalten
            previewing = -1;
            doc->commitTransaction();
            r.show->setText(T("Show"));
            finish(i, T("Done"));
            return;
        }
        hidePreview();
        Design::Correction c = corrections[i];
        c.element = target(i);
        std::string error;
        Gui::Selection().clearSelection();
        doc->openTransaction("Red Pen");
        if (Design::applyCorrection(c, error)) {
            doc->commitTransaction();
            finish(i, T("Done"));
        }
        else {
            doc->abortTransaction();
            status(i, T(error.c_str()));
        }
    }

    /// Statuszeile zeigen; die Karte wächst mit (sonst lief sie nach Apply All über den Glasrand hinaus)
    void status(size_t i, const QString& text)
    {
        rows[i].status->setText(text);
        rows[i].status->show();
        if (panel) {
            QTimer::singleShot(0, panel, place);
        }
    }

    /// Zeile erledigt (übernommen oder verworfen): ihre Knöpfe verschwinden, der Status steht an ihrer Stelle
    void finish(size_t i, const QString& text)
    {
        Row& r = rows[i];
        r.done = true;
        r.apply->hide();
        r.show->hide();
        r.discard->hide();
        if (r.choice) {
            r.choice->setEnabled(false);
        }
        status(i, text);
    }

    std::vector<Design::Correction> corrections;
    std::vector<Row> rows;
    int previewing = -1;  ///< Karte, deren Ergebnis gerade probehalber im Modell steht
    std::string docName;
    QPointer<Gui::Shell::GlassPanel> panel;  // stirbt mit der Szene eines geschlossenen Designs
    QWidget* content = nullptr;
    std::function<void()> place;  ///< Karte rechts unter dem ViewCube an ihre Größe anpassen
};
}  // namespace

namespace
{
std::vector<Base::Vector3f> triangles(Part::TopoShape shape)
{
    std::vector<Base::Vector3f> out;
    if (shape.isNull()) {
        return out;
    }
    std::vector<Base::Vector3d> points;
    std::vector<Data::ComplexGeoData::Facet> facets;
    shape.getFaces(points, facets, 0.05);
    for (const auto& f : facets) {
        for (uint32_t i : {f.I1, f.I2, f.I3}) {
            out.emplace_back(float(points[i].x), float(points[i].y), float(points[i].z));
        }
    }
    return out;
}

/// Geisterbild des Vergleichs in der Szene der aktiven Ansicht, mit Legende
class Comparison
{
public:
    void show(const QString& title, const Part::TopoShape& added, const Part::TopoShape& removed, const QStringList& steps)
    {
        clear();
        auto view = qobject_cast<Gui::View3DInventor*>(Gui::getMainWindow()->activeWindow());
        if (!view || (added.isNull() && removed.isNull())) {
            return;
        }
        viewer = view->getViewer();
        const auto& theme = Gui::Shell::theme();
        node = new SoSeparator;
        node->ref();
        auto pick = new SoPickStyle;
        pick->style = SoPickStyle::UNPICKABLE;
        node->addChild(pick);
        auto light = new SoLightModel;
        light->model = SoLightModel::BASE_COLOR;
        node->addChild(light);
        auto offset = new SoPolygonOffset;
        offset->factor = -2;
        offset->units = -2;
        node->addChild(offset);
        node->addChild(printLayer(triangles(added), theme.green, 2));
        node->addChild(printLayer(triangles(removed), theme.red, 1));
        if (auto root = dynamic_cast<SoGroup*>(viewer->getSceneGraph())) {
            root->addChild(node);
        }

        auto content = new QWidget;
        content->setObjectName(QStringLiteral("Comparison"));
        auto lay = new QVBoxLayout(content);
        lay->setContentsMargins(14, 12, 14, 12);
        lay->setSpacing(6);
        auto head = new QLabel(title);
        Gui::Shell::setTextStyle(head, Gui::Shell::Text::Headline);
        lay->addWidget(head);
        const std::tuple<QColor, Qt::BrushStyle, QString> rows[] = {
            {theme.green, Qt::Dense5Pattern, T("Added since then")}, {theme.red, Qt::BDiagPattern, T("Removed since then")}};
        for (const auto& [color, style, text] : rows) {
            auto line = new QHBoxLayout;
            auto icon = new QLabel;
            icon->setPixmap(swatch(color, style));
            line->addWidget(icon);
            line->addWidget(new QLabel(text), 1);
            lay->addLayout(line);
        }
        for (const QString& step : steps) {
            auto label = new QLabel(step);
            label->setWordWrap(true);
            lay->addWidget(label);
        }
        auto close = new QPushButton(T("Close"));
        close->setAutoDefault(false);
        QObject::connect(close, &QPushButton::clicked, close, [this] { QTimer::singleShot(0, [this] { clear(); }); });
        lay->addWidget(close);
        panel = new Gui::Shell::GlassPanel(content, Gui::Shell::Token::RadiusPanel, true);
        panel->setZValue(9);
        viewer->scene()->addItem(panel);
        const auto place = [this, content] {
            if (!panel || !viewer) {
                return;
            }
            const QRectF area = viewer->scene()->sceneRect();
            const QSizeF size = content->sizeHint().expandedTo(QSize(260, 0));
            panel->setGeometry(freeSpot(panel, QRectF(area.right() - size.width() - 24, area.top() + 300, size.width(), size.height()), true));
        };
        place();
        panel->show();
        QTimer::singleShot(0, panel, place);
    }

    void clear()
    {
        if (node) {
            if (viewer) {
                if (auto root = dynamic_cast<SoGroup*>(viewer->getSceneGraph())) {
                    root->removeChild(node);
                }
            }
            node->unref();
            node = nullptr;
        }
        if (panel) {
            if (panel->scene()) {
                panel->scene()->removeItem(panel);
            }
            panel->deleteLater();
            panel = nullptr;
        }
    }

private:
    QPointer<Gui::View3DInventorViewer> viewer;
    SoSeparator* node = nullptr;
    QPointer<Gui::Shell::GlassPanel> panel;  // stirbt mit der Szene eines geschlossenen Designs
};
}  // namespace

void DesignGui::showComparison(const QString& title, const Part::TopoShape& added, const Part::TopoShape& removed,
                               const QStringList& steps)
{
    static Comparison comparison;
    comparison.show(title, added, removed, steps);
}

void DesignGui::showCorrections(App::Document* doc, const std::vector<Design::Correction>& corrections)
{
    static CorrectionCards cards;
    cards.show(doc, corrections);
}

void DesignGui::setPrintView(bool on)
{
    // Rechnet Überhänge und dünne Wände für alle Körper: bei großen Modellen Sekunden, also zeigen, dass etwas passiert
    std::optional<Gui::Shell::BusyScope> busy;
    if (on) {
        busy.emplace(T("Preparing the print view …"));
    }
    printViewOn = on;
    refreshPrintView();
    legend().show(on);
    // H1: der Knopf oben bleibt gedrückt, solange die Ansicht an ist, gleich auf welchem Weg sie an- oder ausging
    // (die Leiste folgt der Aktion, Shell.cpp)
    Gui::Command* cmd = Gui::Application::Instance->commandManager().getCommandByName("Design_PrintView");
    if (cmd && cmd->getAction()) {
        QAction* action = cmd->getAction()->action();
        action->setCheckable(true);
        action->setChecked(on);
    }
}

bool DesignGui::printView()
{
    return printViewOn;
}

void DesignGui::showHold(Design::Body* body, const HoldView& view)
{
    static App::DocumentObject* shown = nullptr;  // nur ein Körper zeigt die Ampel
    for (App::DocumentObject* obj : {shown, static_cast<App::DocumentObject*>(body)}) {
        auto vp = obj && obj->isAttachedToDocument()
                      ? dynamic_cast<ViewProviderBody*>(Gui::Application::Instance->getViewProvider(obj))
                      : nullptr;
        if (vp && vp->holdRoot) {
            vp->holdRoot->removeAllChildren();
        }
    }
    shown = body;
    auto vp = body ? dynamic_cast<ViewProviderBody*>(Gui::Application::Instance->getViewProvider(body)) : nullptr;
    if (!vp || !vp->holdRoot) {
        return;
    }
    const auto& theme = Gui::Shell::theme();
    auto sep = new SoSeparator;
    auto pick = new SoPickStyle;
    pick->style = SoPickStyle::UNPICKABLE;  // Klicks gehen an die Flächen darunter (feste Flächen wählen)
    sep->addChild(pick);
    auto light = new SoLightModel;
    light->model = SoLightModel::BASE_COLOR;
    sep->addChild(light);
    auto offset = new SoPolygonOffset;
    offset->factor = -2;
    offset->units = -2;
    sep->addChild(offset);
    // Muster wie in der Druckansicht: Farbe nie allein (hält Gitter, knapp Kreuz, bricht schräg, gehalten Streifen)
    sep->addChild(printLayer(view.holds, theme.green, 2));
    sep->addChild(printLayer(view.tight, theme.yellow, 3));
    sep->addChild(printLayer(view.breaks, theme.red, 1));
    sep->addChild(printLayer(view.held, theme.blue, 4));
    auto style = new SoDrawStyle;
    style->lineWidth = 4;
    sep->addChild(style);
    for (const auto& [from, to] : view.arrows) {
        auto arrow = new SoSeparator;
        auto material = new SoMaterial;
        material->diffuseColor.setValue(float(theme.blue.redF()), float(theme.blue.greenF()), float(theme.blue.blueF()));
        arrow->addChild(material);
        const Base::Vector3d dir = to - from;
        const double length = dir.Length();
        if (length < 1e-9) {
            continue;
        }
        const Base::Vector3d stem = to - dir * (0.25);
        auto coords = new SoCoordinate3;
        coords->point.set1Value(0, float(from.x), float(from.y), float(from.z));
        coords->point.set1Value(1, float(stem.x), float(stem.y), float(stem.z));
        arrow->addChild(coords);
        arrow->addChild(new SoLineSet);
        auto place = new SoTransform;  // Spitze: Kegel entlang y, auf die Fläche gesetzt
        place->translation.setValue(float((stem.x + to.x) / 2), float((stem.y + to.y) / 2), float((stem.z + to.z) / 2));
        place->rotation.setValue(SbRotation(SbVec3f(0, 1, 0), SbVec3f(float(dir.x), float(dir.y), float(dir.z))));
        arrow->addChild(place);
        auto cone = new SoCone;
        cone->height = float(length * 0.25);
        cone->bottomRadius = float(length * 0.08);
        arrow->addChild(cone);
        sep->addChild(arrow);
    }
    if (view.marked) {
        auto mark = new SoSeparator;
        auto depth = new SoDepthBuffer;  // auch hinter einer Wand zu sehen
        depth->test = false;
        mark->addChild(depth);
        auto material = new SoMaterial;
        material->diffuseColor.setValue(float(theme.red.redF()), float(theme.red.greenF()), float(theme.red.blueF()));
        mark->addChild(material);
        auto at = new SoTranslation;
        at->translation.setValue(float(view.weakest.x), float(view.weakest.y), float(view.weakest.z));
        mark->addChild(at);
        auto dot = new SoSphere;
        dot->radius = float(view.size / 2);
        mark->addChild(dot);
        sep->addChild(mark);
    }
    vp->holdRoot->addChild(sep);
}

void DesignGui::refreshPrintView()
{
    forEachBody([](ViewProviderBody* vp) { vp->refreshPrintOverlay(); });
    if (printViewOn) {
        legend().refreshFixes();
    }
}

void ViewProviderBody::attach(App::DocumentObject* obj)
{
    PartGui::ViewProviderPartExt::attach(obj);
    // Ein neuer Körper sieht aus wie die Vorgabe (Stahl …): der Werkstoff passt dazu, sonst misst Messen "Default"
    // ohne Masse. Geladene Körper bringen ihren Werkstoff mit.
    auto part = static_cast<Part::Feature*>(obj);
    const int look = Gui::Shell::bodyMaterialIndex(ShapeAppearance[0]);
    if (!obj->getDocument()->testStatus(App::Document::Restoring) && look >= 0 && !Design::physicalMaterialChosen(part)) {
        const Gui::Shell::BodyMaterialEntry entry = Gui::Shell::bodyMaterialList()[size_t(look)];
        const std::string uuid = Design::physicalMaterialFor(entry.name, entry.category);
        if (!uuid.empty()) {
            Design::setPhysicalMaterial(part, uuid, false);
        }
    }
    printSwitch = new SoSwitch;
    printSwitch->whichChild = SO_SWITCH_NONE;
    pcRoot->addChild(printSwitch);
    holdRoot = new SoSeparator;
    pcRoot->addChild(holdRoot);
    // Eigener Tiefenversatz direkt vor den Flächen (ersetzt FreeCADs 1/1 davor): durchsichtige Körper weiter nach hinten.
    // Liegen zwei Körper aufeinander (Acrylplatte unter dem Gehäuse, ConceptKey), sieht man die Berührfläche durch das
    // Acryl; mit gleichem Versatz kämpften beide Flächen dort um die Tiefe: Streifen und Dreiecke. So gewinnt die feste.
    SoSearchAction search;
    search.setNode(faceset);
    search.setSearchingAll(true);  // die Darstellungsart ist beim Anhängen noch nicht gewählt (Schalter aus)
    search.apply(pcRoot);
    if (SoPath* path = search.getPath(); path && path->getLength() > 1) {
        if (auto parent = dynamic_cast<SoGroup*>(path->getNodeFromTail(1))) {
            transparentOffset = new SoPolygonOffset;
            parent->insertChild(transparentOffset, parent->findChild(faceset));
            updateTransparentOffset();
        }
    }
}

void ViewProviderBody::updateTransparentOffset()
{
    if (transparentOffset) {
        const bool clear = Transparency.getValue() > 0;
        transparentOffset->factor = clear ? 2.0F : 1.0F;
        transparentOffset->units = clear ? 4.0F : 1.0F;
    }
}

void ViewProviderBody::updateData(const App::Property* prop)
{
    if (prop == &static_cast<Design::Body*>(getObject())->ShapeMaterial) {
        return;  // der Werkstoff folgt dem Aussehen, nie umgekehrt (FreeCAD färbte den Körper sonst nach der Werkstoffkarte)
    }
    PartGui::ViewProviderPartExt::updateData(prop);
    if (prop == &static_cast<Design::Body*>(getObject())->Shape) {
        keepFaceMaterials();
    }
    if (printViewOn && prop == &static_cast<Design::Body*>(getObject())->Shape) {
        refreshPrintOverlay();
        static bool pending = false;  // ein Neuberechnen ändert oft mehrere Körper: die Vorschläge einmal danach
        if (!std::exchange(pending, true)) {
            QTimer::singleShot(0, [] {
                pending = false;
                if (printViewOn) {
                    legend().refreshFixes();
                }
            });
        }
    }
}

/// Material auf einzelnen Flächen (Aussehen mit gewählten Flächen; ein Klick in die Ansicht wählt eine Fläche) ist eine
/// Liste je Fläche. Änderte ein Extrude oder Teilen die Zahl der Flächen, passte sie nicht mehr, FreeCAD zeigte den ganzen
/// Körper im Material der ersten Fläche: das gewählte Material war weg (Christopher 27.11.). Jetzt bekommt jede neue Fläche
/// das Material der alten Fläche, aus der sie entstand (Name oder dessen Geschichte), sonst der an derselben Stelle (die
/// meisten Punkte ihres Netzes liegen auf ihr), sonst der verschwundenen, die sie verschoben hat (herausgezogene
/// Deckfläche); alle anderen das, das der Körper überwiegend hat.
// ponytail: ohne Namen bis zu 16 Punkte x alte Flächen Abstandsrechnungen je neuer Fläche, nur bei Körpern mit wirklich
// verschiedenen Flächen-Materialien
void ViewProviderBody::keepFaceMaterials()
{
    const Part::TopoShape nowNamed = static_cast<Design::Body*>(getObject())->Shape.getShape();
    const std::vector<App::Material> list = ShapeAppearance.getValues();
    const Part::TopoShape beforeNamed = std::exchange(facesBefore, nowNamed);
    const TopoDS_Shape before = beforeNamed.getShape(), now = nowNamed.getShape();
    if (list.size() <= 1 || before.IsNull() || now.IsNull() || before.IsSame(now)) {
        return;
    }
    TopTools_IndexedMapOfShape oldFaces, newFaces;
    TopExp::MapShapes(before, TopAbs_FACE, oldFaces);
    TopExp::MapShapes(now, TopAbs_FACE, newFaces);
    if (int(list.size()) != oldFaces.Extent()) {
        return;  // passte schon vorher nicht (eben geladen): nichts erfinden
    }
    // das häufigste Material: der Körper
    size_t base = 0, most = 0;
    for (size_t i = 0; i < list.size(); ++i) {
        const auto count = size_t(std::ranges::count(list, list[i]));
        if (count > most) {
            most = count;
            base = i;
        }
    }
    if (most == list.size()) {  // alle gleich: ein Material für den Körper
        ShapeAppearance.setValue(list[base]);
        return;
    }
    std::vector<Bnd_Box> boxes(oldFaces.Extent());
    for (int j = 1; j <= oldFaces.Extent(); ++j) {
        BRepBndLib::Add(oldFaces(j), boxes[j - 1]);
        boxes[j - 1].Enlarge(1e-4);
    }
    std::vector<App::Material> out(newFaces.Extent(), list[base]);
    // Fläche der alten Form mit diesem Namen (oder einem aus seiner Entstehungsgeschichte): eine bemalte Deckfläche, die
    // man nach oben zieht, ist danach woanders, heißt aber noch nach ihr
    const auto byName = [&](int i) {
        Data::MappedName name = nowNamed.getMappedName(Data::IndexedName::fromConst("Face", i));
        std::vector<Data::MappedName> history;
        if (name) {
            Data::MappedName original;
            nowNamed.getElementHistory(name, &original, &history);
            history.insert(history.begin(), name);
            history.push_back(original);
        }
        for (const auto& n : history) {
            const Data::IndexedName idx = n ? beforeNamed.getIndexedName(n) : Data::IndexedName();
            if (idx && std::string(idx.getType()) == "Face" && idx.getIndex() >= 1 && idx.getIndex() <= int(list.size())) {
                return idx.getIndex();
            }
        }
        return 0;
    };
    // Punkte auf einer Fläche: Mitten von bis zu 16 Dreiecken ihres Netzes (für die Anzeige schon berechnet)
    const auto samples = [](const TopoDS_Face& face) {
        std::vector<gp_Pnt> points;
        TopLoc_Location loc;
        const Handle(Poly_Triangulation) mesh = BRep_Tool::Triangulation(face, loc);
        if (mesh.IsNull()) {
            return points;
        }
        const int n = mesh->NbTriangles();
        for (int k = 1; k <= n; k += std::max(1, n / 16)) {
            int a = 0, b = 0, c = 0;
            mesh->Triangle(k).Get(a, b, c);
            gp_Pnt p((mesh->Node(a).XYZ() + mesh->Node(b).XYZ() + mesh->Node(c).XYZ()) / 3);
            points.push_back(p.Transformed(loc.Transformation()));
        }
        return points;
    };
    const auto distance = [&](const gp_Pnt& p, int j) {
        BRepExtrema_DistShapeShape dist(BRepBuilderAPI_MakeVertex(p).Vertex(), oldFaces(j));
        return dist.IsDone() ? dist.Value() : 1e100;
    };
    const auto plane = [](const TopoDS_Face& face) -> std::optional<gp_Pln> {
        BRepAdaptor_Surface surface(face);
        if (surface.GetType() != GeomAbs_Plane) {
            return std::nullopt;
        }
        gp_Pln pln = surface.Plane();
        if (face.Orientation() == TopAbs_REVERSED) {
            pln.SetAxis(pln.Axis().Reversed());
        }
        return pln;
    };
    std::vector<bool> stays(oldFaces.Extent() + 1, false);  // eine neue Fläche liegt (teils) noch auf der alten
    std::vector<int> moved;                                  // neue Flächen ohne alte unter sich
    for (int i = 1; i <= newFaces.Extent(); ++i) {
        if (const int j = byName(i)) {
            out[i - 1] = list[j - 1];
            stays[j] = true;
            continue;
        }
        // über die Lage: die alte Fläche, auf der die meisten Punkte liegen
        std::vector<int> votes(oldFaces.Extent() + 1, 0);
        for (const gp_Pnt& p : samples(TopoDS::Face(newFaces(i)))) {
            for (int j = 1; j <= oldFaces.Extent(); ++j) {
                if (!boxes[j - 1].IsOut(p) && distance(p, j) < 1e-4) {
                    ++votes[j];
                    break;
                }
            }
        }
        const auto best = std::ranges::max_element(votes);
        if (*best > 0) {
            const int j = int(best - votes.begin());
            out[i - 1] = list[j - 1];
            stays[j] = true;
        }
        else {
            moved.push_back(i);
        }
    }
    // Eine Fläche, die man herauszieht oder hineindrückt, liegt danach woanders: eine neue ebene Fläche erbt von einer
    // verschwundenen alten mit gleicher Richtung direkt darunter oder darüber
    for (const int i : moved) {
        const auto pln = plane(TopoDS::Face(newFaces(i)));
        const std::vector<gp_Pnt> points = samples(TopoDS::Face(newFaces(i)));
        if (!pln || points.empty()) {
            continue;
        }
        double nearest = 1e100;
        for (int j = 1; j <= oldFaces.Extent(); ++j) {
            const auto old = plane(TopoDS::Face(oldFaces(j)));
            if (stays[j] || !old || !old->Axis().Direction().IsEqual(pln->Axis().Direction(), 1e-6)) {
                continue;
            }
            const double gap = old->Distance(points.front());
            if (gap < nearest && distance(points.front(), j) - gap < 1e-4) {  // senkrecht über der Fläche, nicht daneben
                nearest = gap;
                out[i - 1] = list[j - 1];
            }
        }
    }
    ShapeAppearance.setValues(out);
}

void ViewProviderBody::onChanged(const App::Property* prop)
{
    PartGui::ViewProviderPartExt::onChanged(prop);
    if (prop == &ShapeAppearance && ShapeAppearance.getSize() > 1 && getObject()) {
        facesBefore = static_cast<Design::Body*>(getObject())->Shape.getShape();  // die Liste gilt für diese Form
    }
    if (prop == &Transparency || prop == &ShapeAppearance) {
        updateTransparentOffset();
    }
    if (printViewOn && prop == &Visibility) {
        refreshPrintOverlay();
    }
}

void ViewProviderBody::refreshPrintOverlay()
{
    if (!printSwitch) {
        return;
    }
    printSwitch->removeAllChildren();
    printSwitch->whichChild = SO_SWITCH_NONE;
    auto body = freecad_cast<Design::Body*>(getObject());
    // Visibility statt isShow(): ein neuer Körper (Spiegeln, Scheiben) wird erst nach dem Neuberechnen eingeblendet,
    // ohne dass sich Visibility ändert; mit isShow() blieb er ohne Druckansicht und fehlte in der Legende
    if (!printViewOn || !body || !Visibility.getValue() || body->Shape.getShape().isNull()) {
        return;
    }
    const auto& theme = Gui::Shell::theme();
    auto sep = new SoSeparator;
    auto pick = new SoPickStyle;
    pick->style = SoPickStyle::UNPICKABLE;
    sep->addChild(pick);
    auto light = new SoLightModel;
    light->model = SoLightModel::BASE_COLOR;
    sep->addChild(light);
    auto offset = new SoPolygonOffset;  // vor die Fläche, die es markiert (andere Dreiecke, sonst Z-Kampf)
    offset->factor = -2;
    offset->units = -2;
    sep->addChild(offset);
    sharpCorners = 0;
    plates.clear();
    notFlat = 0;
    hollows = 0;
    const std::string process = Design::process(body->getDocument());
    if (process == "Resin") {
        const Design::ResinCheckResult check = Design::resinCheck(body);
        sep->addChild(printLayer(check.print.bed, theme.green, 2));
        sep->addChild(printLayer(check.print.overhang, theme.red, 1));
        sep->addChild(printLayer(check.print.thin, theme.yellow, 3));
        // der Hohlraum liegt innen: durch den Körper hindurch zeigen
        auto through = new SoSeparator;
        auto depth = new SoDepthBuffer;
        depth->test = false;
        through->addChild(depth);
        through->addChild(printLayer(check.hollow, theme.purple, 4));
        sep->addChild(through);
        hollows = check.hollows;
    }
    else if (process == "Laser") {
        const Design::LaserCheckResult check = Design::laserCheck(body->Shape.getShape());
        sep->addChild(printLayer(check.outline, theme.green, 2));
        sep->addChild(printLayer(check.notFlat, theme.red, 1));
        plates = check.thicknesses;
        notFlat = !check.notFlat.empty();
    }
    else if (process == "CNC") {
        const Design::MillCheckResult check = Design::millCheck(body);
        sep->addChild(printLayer(check.table, theme.green, 2));
        sep->addChild(printLayer(check.unreachable, theme.red, 1));
        sep->addChild(printLayer(check.narrow, theme.yellow, 3));
        sep->addChild(printLayer(check.deep, theme.purple, 4));
        // scharfe Innenecken: dicke Linien, vor den Flächen
        auto style = new SoDrawStyle;
        style->lineWidth = 5;
        sep->addChild(style);
        auto material = new SoMaterial;
        material->diffuseColor.setValue(float(theme.orange.redF()), float(theme.orange.greenF()), float(theme.orange.blueF()));
        sep->addChild(material);
        auto coords = new SoCoordinate3;
        coords->point.setNum(int(check.corners.size()));
        for (size_t i = 0; i < check.corners.size(); ++i) {
            coords->point.set1Value(int(i), check.corners[i].x, check.corners[i].y, check.corners[i].z);
        }
        sep->addChild(coords);
        auto lines = new SoLineSet;
        lines->numVertices.setNum(int(check.corners.size() / 2));
        for (size_t i = 0; i < check.corners.size() / 2; ++i) {
            lines->numVertices.set1Value(int(i), 2);
        }
        sep->addChild(lines);
        sharpCorners = int(check.cornerEdges.size());
    }
    else {
        const Design::PrintCheckResult check = Design::printCheck(body);
        sep->addChild(printLayer(check.bed, theme.green, 2));
        sep->addChild(printLayer(check.overhang, theme.red, 1));
        sep->addChild(printLayer(check.thin, theme.yellow, 3));
    }
    printSwitch->addChild(sep);
    printSwitch->whichChild = 0;
}

// ---------------------------------------------------------------------------------------------

PROPERTY_SOURCE(DesignGui::ViewProviderProfiles, PartGui::ViewProviderPartExt)

ViewProviderProfiles::ViewProviderProfiles()
{
    ShowInTree.setValue(false);
    ShapeAppearance.setDiffuseColor(1.0F, 0.78F, 0.52F);  // helles Orange wie in Fusion, gewählt wird es blau
    Transparency.setValue(55);
}

void ViewProviderProfiles::attach(App::DocumentObject* obj)
{
    ViewProviderPartExt::attach(obj);
    DisplayMode.setValue("Shaded");  // nur Flächen, die Linien zeigt die Skizze selbst
}

void ViewProviderProfiles::finishRestoring()
{
    ViewProviderPartExt::finishRestoring();
    // ältere Dokumente: Innenflächen der Skizze fangen sonst den Klick auf die Profile ab
    auto profiles = static_cast<Design::Profiles*>(getObject());
    auto sketch = freecad_cast<Sketcher::SketchObject*>(profiles->Sketch.getValue());
    if (sketch && sketch->MakeInternals.getValue()) {
        sketch->MakeInternals.setValue(false);
    }
    if (sketch && profiles->Visibility.getValue() != sketch->Visibility.getValue()) {
        profiles->Visibility.setValue(sketch->Visibility.getValue());  // sichtbare Skizze = anklickbare Profile
    }
}

// ---------------------------------------------------------------------------------------------

namespace
{

/// Ziehpfeil im 3D-Fenster wie in Fusion: Griff an der Spitze entlang einer Achse ziehen ändert den Abstand
class DragArrow: public QGraphicsItem
{
public:
    DragArrow(Gui::View3DInventorViewer* viewer, const SbVec3f& base, const SbVec3f& dir,
              std::function<double()> get, std::function<void(double)> set)
        : viewer(viewer)
        , base(base)
        , dir(dir)
        , get(std::move(get))
        , set(std::move(set))
    {
        setZValue(5);  // unter den Glass-Panels
        setAcceptHoverEvents(true);
        viewer->scene()->addItem(this);
        // Ziehen: nur den neuesten Wert rechnen. Jeder Mausschritt rechnete sonst das Feature neu (Boolean), die
        // Schritte stauten sich und der Griff hing hinterher (~5 Bilder/s). Der Griff zeigt den Wert sofort.
        pendingTimer.setSingleShot(true);
        pendingTimer.setInterval(0);
        QObject::connect(&pendingTimer, &QTimer::timeout, [this] { flush(); });
    }

    QRectF boundingRect() const override
    {
        return scene() ? scene()->sceneRect() : QRectF();  // zeichnet überall, greift nur am Griff
    }
    /// Fußpunkt verschieben (Extrude: Startversatz)
    void setBase(const SbVec3f& b)
    {
        base = b;
        update();
    }
    QPainterPath shape() const override
    {
        QPainterPath path;
        path.addEllipse(tip, 15, 15);
        return path;
    }

    void paint(QPainter* p, const QStyleOptionGraphicsItem*, QWidget*) override
    {
        if (!viewer) {
            return;
        }
        const double d = pending ? *pending : get();
        const QPointF from = viewer->toQPoint(viewer->getPointOnViewport(base));
        tip = viewer->toQPoint(viewer->getPointOnViewport(base + dir * float(d)));
        const Gui::Shell::Theme& th = Gui::Shell::theme();
        const QColor accent = th.accent;
        p->setRenderHint(QPainter::Antialiasing);
        p->setPen(QPen(accent, 2.5, Qt::SolidLine, Qt::RoundCap));
        p->drawLine(from, tip);
        p->setBrush(accent);
        p->setPen(Qt::NoPen);
        p->drawEllipse(from, 3.5, 3.5);

        // Griff: Glas-Kreis mit Pfeil in Zugrichtung
        p->setBrush(hovered || dragging ? accent : th.glassOpaqueTop);
        p->setPen(QPen(accent, 2));
        p->drawEllipse(tip, 11, 11);
        QLineF axis(from, tip);
        if (axis.length() < 1) {
            axis = QLineF(from, from + QPointF(0, -1));
        }
        QLineF unit = axis.unitVector();
        const QPointF u = (unit.p2() - unit.p1()) * (d < 0 ? -1 : 1);
        const QPointF n(-u.y(), u.x());
        QPainterPath chevron;
        chevron.moveTo(tip - u * 2.5 + n * 4);
        chevron.lineTo(tip + u * 3.5);
        chevron.lineTo(tip - u * 2.5 - n * 4);
        p->setBrush(Qt::NoBrush);
        p->setPen(QPen(hovered || dragging ? th.labelOnAccent : th.accentText, 2, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
        p->drawPath(chevron);

        // Maß-Kapsel neben dem Griff
        QFont font = Gui::Shell::textFont(Gui::Shell::Text::Caption, 600);
        font.setFeature(QFont::Tag("tnum"), 1);  // Tabellenziffern: der Wert ändert sich beim Ziehen (T-5)
        p->setFont(font);
        const QString text = QString::fromStdString(Base::Quantity(d, Base::Unit::Length).getUserString());
        const QRectF label(tip + QPointF(18, -12), QSizeF(QFontMetricsF(font).horizontalAdvance(text) + 18, 24));
        p->setPen(QPen(th.glassPopupBorder, 1));
        p->setBrush(th.glassOpaqueTop);
        p->drawRoundedRect(label, 12, 12);
        p->setPen(th.labelPrimary);
        p->drawText(label, Qt::AlignCenter, text);
    }

protected:
    void hoverEnterEvent(QGraphicsSceneHoverEvent*) override
    {
        hovered = true;
        setCursor(Qt::SizeAllCursor);
        update();
    }
    void hoverLeaveEvent(QGraphicsSceneHoverEvent*) override
    {
        hovered = false;
        update();
    }
    void mousePressEvent(QGraphicsSceneMouseEvent* event) override
    {
        dragging = true;
        event->accept();
    }
    void mouseMoveEvent(QGraphicsSceneMouseEvent* event) override
    {
        if (!dragging || !viewer) {
            return;
        }
        // Punkt auf der Zugachse, der dem Mausstrahl am nächsten liegt
        const SbVec3f onAxis = viewer->getPointOnLine(viewer->fromQPoint(event->scenePos().toPoint()), base, dir);
        pending = std::round((onAxis - base).dot(dir) * 10.0) / 10.0;  // auf 0,1 mm rasten
        update();
        pendingTimer.start();
    }
    void mouseReleaseEvent(QGraphicsSceneMouseEvent*) override
    {
        dragging = false;
        flush();
        update();
    }
    void flush()
    {
        pendingTimer.stop();
        if (auto d = std::exchange(pending, std::nullopt)) {
            set(*d);
        }
    }

private:
    QPointer<Gui::View3DInventorViewer> viewer;
    SbVec3f base, dir;
    std::function<double()> get;
    std::function<void(double)> set;
    QPointF tip;
    bool hovered = false;
    bool dragging = false;
    std::optional<double> pending;  ///< gezogen, noch nicht gerechnet
    QTimer pendingTimer;
};

Gui::View3DInventorViewer* activeViewer(App::Document* doc)
{
    auto gdoc = Gui::Application::Instance->getDocument(doc);
    auto view = gdoc ? dynamic_cast<Gui::View3DInventor*>(gdoc->getActiveView()) : nullptr;
    return view ? view->getViewer() : nullptr;
}

QString featureTitle(const Design::Feature* f)
{
    if (f->isDerivedFrom<Design::CodeStep>()) {
        return T("Code Step");
    }
    if (f->isDerivedFrom<Design::Revolve>()) {
        return T("Revolve");
    }
    if (f->isDerivedFrom<Design::Fillet>()) {
        return T("Fillet");
    }
    if (f->isDerivedFrom<Design::Chamfer>()) {
        return T("Chamfer");
    }
    if (f->isDerivedFrom<Design::Shell>()) {
        return T("Shell");
    }
    if (f->isDerivedFrom<Design::Combine>()) {
        return T("Combine");
    }
    if (f->isDerivedFrom<Design::Move>()) {
        return T("Move");
    }
    if (f->isDerivedFrom<Design::Mirror>()) {
        return T("Mirror");
    }
    if (f->isDerivedFrom<Design::Pattern>()) {
        return T("Pattern");
    }
    if (f->isDerivedFrom<Design::Hole>()) {
        return T("Hole");
    }
    if (f->isDerivedFrom<Design::Fitting>()) {
        return T("Fit");
    }
    if (f->isDerivedFrom<Design::Fastener>()) {
        return T("Screw Here");
    }
    if (f->isDerivedFrom<Design::FingerJoint>()) {
        return T("Finger Joints");
    }
    if (f->isDerivedFrom<Design::Slices>()) {
        return T("Slices");
    }
    if (f->isDerivedFrom<Design::DrainHoles>()) {
        return T("Drain Holes");
    }
    if (f->isDerivedFrom<Design::PressPull>()) {
        return T("Press Pull");
    }
    if (f->isDerivedFrom<Design::Import>()) {
        return T("Insert");
    }
    if (f->isDerivedFrom<Design::Sweep>()) {
        return T("Sweep");
    }
    if (f->isDerivedFrom<Design::Loft>()) {
        return T("Loft");
    }
    if (auto primitive = freecad_cast<const Design::Primitive*>(f)) {
        return T(primitive->Type.getValueAsString());
    }
    if (f->isDerivedFrom<Design::Draft>()) {
        return T("Draft");
    }
    if (f->isDerivedFrom<Design::Scale>()) {
        return T("Scale");
    }
    if (f->isDerivedFrom<Design::Split>()) {
        return T("Split Body");
    }
    if (f->isDerivedFrom<Design::Thread>()) {
        return T("Thread");
    }
    if (f->isDerivedFrom<Design::ReplaceFace>()) {
        return T("Replace Face");
    }
    if (f->isDerivedFrom<Design::SplitFace>()) {
        return T("Split Face");
    }
    if (f->isDerivedFrom<Design::RemoveFace>()) {
        return T("Remove Face");
    }
    if (auto emboss = freecad_cast<const Design::Emboss*>(f)) {
        return T(emboss->Type.getValueAsString());
    }
    if (auto rib = freecad_cast<const Design::Rib*>(f)) {
        return T(rib->Mode.getValueAsString());
    }
    return T("Extrude");
}

/// positive: Größen wie Durchmesser oder Tiefe; das Feld nimmt kein Minus an (sonst rechnete das Feature still mit dem
/// Betrag). Ohne: ein Minus dreht die Richtung um (Abstand beim Extrudieren, Musterabstand)
Gui::QuantitySpinBox* quantityBox(const Base::Unit& unit, double value, bool positive = false)
{
    auto box = new Gui::QuantitySpinBox;
    box->setUnit(unit);
    box->setRange(positive ? 0 : -1e7, 1e7);
    box->setValue(Base::Quantity(value, unit));
    return box;
}

/// Commit eines Maßfelds (Enter oder Fokus weg); true = Ereignis verbraucht
class CommitFilter: public QObject
{
public:
    std::function<bool()> commit;

protected:
    bool eventFilter(QObject* obj, QEvent* event) override
    {
        if (!static_cast<QWidget*>(obj)->isEnabled()) {
            return false;  // Dialog geschlossen (TaskView sperrt die Felder): der Fokus geht, es gibt nichts zu übernehmen
        }
        if (event->type() == QEvent::KeyPress) {
            const int key = static_cast<QKeyEvent*>(event)->key();
            return (key == Qt::Key_Return || key == Qt::Key_Enter) && commit();
        }
        if (event->type() == QEvent::FocusOut) {
            commit();  // Spinbox stellt danach den gültigen Wert dar
        }
        return false;
    }
};

/// Wartet im Feature-Dialog auf einen Klick auf eine Fläche, Kante oder Ebene und setzt damit einen Bezug.
/// Körperflächen werden auf den Timeline-Zustand vor diesem Feature umgehängt (sonst hinge das Feature an sich selbst).
class ReferencePicker: public Gui::SelectionObserver
{
public:
    /// context: läuft der verzögerte Abschluss erst, nachdem der Dialog zu ist, fällt er mit context weg
    ReferencePicker(Design::Feature* feature, App::PropertyLinkSub* link, QObject* context, std::function<void()> done)
        : feature(feature)
        , link(link)
        , context(context)
        , done(std::move(done))
    {
        Gui::getMainWindow()->showMessage(T("Click a face, edge or plane…"));
    }

private:
    void onSelectionChanged(const Gui::SelectionChanges& msg) override
    {
        if (msg.Type != Gui::SelectionChanges::AddSelection) {
            return;
        }
        App::DocumentObject* obj = msg.Object.getSubObject();
        std::string element = msg.Object.getOldElementName();
        if (!obj) {
            return;
        }
        // Ein Body, den dieses Feature selbst verändert: Fläche im Zustand davor suchen
        const auto& bodies = feature->Bodies.getValues();
        const auto& bases = feature->BaseFeatures.getValues();
        const auto idx = std::ranges::find(bodies, obj) - bodies.begin();
        if (idx < static_cast<long>(bases.size()) && !element.empty()) {
            auto base = freecad_cast<Design::Feature*>(bases[idx]);
            const TopoDS_Shape sub = static_cast<Design::Body*>(obj)->Shape.getShape().getSubShape(element.c_str(), true);
            const std::string name = base ? Design::elementName(base->shapeFor(obj).getShape(), sub) : std::string();
            if (name.empty()) {
                Gui::getMainWindow()->showMessage(T("Pick a face that exists before this feature"));
                return;
            }
            obj = base;
            element = name;
        }
        else {
            Design::stableRef(obj, element);
        }
        if (obj == feature) {
            return;
        }
        const App::DocumentObjectT target(obj);
        auto finish = done;
        auto property = link;
        // Nicht im Selektions-Callback rechnen; done() löscht diesen Picker
        QTimer::singleShot(0, context, [target, element, finish, property] {
            Gui::Selection().clearSelection();
            if (auto o = target.getObject()) {
                property->setValue(o, std::vector<std::string> {element});
                finish();
            }
        });
    }

    Design::Feature* feature;
    App::PropertyLinkSub* link;
    QObject* context;
    std::function<void()> done;
};

/// Rundung/Fase bei offenem Dialog: ein Klick auf eine Kante oder Fläche des Körpers nimmt sie dazu, ein zweiter
/// Klick wieder heraus (wie Fusion). Der Körper zeigt dabei schon die Vorschau; die Namen gelten aber für den Zustand
/// davor, also wird wie beim ReferencePicker dort nach dem gleichen Element gesucht.
class EdgePicker: public Gui::SelectionObserver
{
public:
    EdgePicker(Design::DressUp* feature, QObject* context, std::function<void()> changed)
        : feature(feature)
        , context(context)
        , changed(std::move(changed))
    {}

private:
    void onSelectionChanged(const Gui::SelectionChanges& msg) override
    {
        if (msg.Type != Gui::SelectionChanges::AddSelection) {
            return;
        }
        App::DocumentObject* obj = msg.Object.getSubObject();
        const std::string element = msg.Object.getOldElementName();
        const auto& bodies = feature->Bodies.getValues();
        const auto& bases = feature->BaseFeatures.getValues();
        if (!obj || bodies.empty() || bases.empty() || obj != bodies.front()
            || (element.rfind("Edge", 0) != 0 && element.rfind("Face", 0) != 0)) {
            return;
        }
        auto base = freecad_cast<Design::Feature*>(bases.front());
        const TopoDS_Shape sub = static_cast<Design::Body*>(obj)->Shape.getShape().getSubShape(element.c_str(), true);
        std::string name = base ? Design::elementName(base->shapeFor(obj).getShape(), sub) : std::string();
        if (name.empty() && base && !sub.IsNull()) {
            // Rundungsfläche der Vorschau oder deren Randkante gibt es vorher nicht: sie steht für die gewählte Kante,
            // aus der sie entstand. Die nächste gewählte Kante (innerhalb zweier Radien) wird wieder herausgenommen.
            GProp_GProps props;
            if (sub.ShapeType() == TopAbs_FACE) {
                BRepGProp::SurfaceProperties(sub, props);
            }
            else {
                BRepGProp::LinearProperties(sub, props);
            }
            const TopoDS_Vertex centre = BRepBuilderAPI_MakeVertex(props.CentreOfMass());
            const Part::TopoShape before = base->shapeFor(obj);
            double best = 2 * feature->Size.getValue();
            for (const auto& edge : feature->Edges.getValues()) {
                BRepExtrema_DistShapeShape dist(centre, before.getSubShape(edge.c_str(), true));
                if (dist.IsDone() && dist.Value() < best) {
                    best = dist.Value();
                    name = edge;
                }
            }
        }
        if (name.empty()) {
            Gui::getMainWindow()->showMessage(T("Pick an edge that exists before this feature"));
            return;
        }
        const App::DocumentObjectT target(feature);
        auto done = changed;
        // Nicht im Selektions-Callback rechnen
        QTimer::singleShot(0, context, [target, name, done] {
            Gui::Selection().clearSelection();
            auto dress = freecad_cast<Design::DressUp*>(target.getObject());
            if (!dress) {
                return;
            }
            std::vector<std::string> edges = dress->Edges.getValues();
            if (auto it = std::ranges::find(edges, name); it != edges.end()) {
                if (edges.size() > 1) {  // die letzte bleibt, sonst gäbe es nichts zu runden
                    edges.erase(it);
                }
            }
            else {
                edges.push_back(name);
            }
            dress->Edges.setValues(edges);
            dress->getDocument()->recompute();
            done();
        });
    }

    Design::DressUp* feature;
    QObject* context;
    std::function<void()> changed;
};

/// Extrude/Rotieren bei offenem Dialog: ein Klick auf ein weiteres Profil derselben Skizze nimmt es dazu, ein Klick
/// auf ein gewähltes wieder heraus (wie Fusion); eines bleibt immer. Die Vorschau deckt gewählte Profile zu: ein Klick
/// auf den Teil des Körpers, den dieser Schritt erzeugt, nimmt das Profil darunter heraus.
class ProfilePicker: public Gui::SelectionObserver
{
public:
    ProfilePicker(Design::Feature* feature, App::PropertyLinkSub* profile, QObject* context, std::function<void()> changed)
        : feature(feature)
        , profile(profile)
        , context(context)
        , changed(std::move(changed))
    {}

private:
    void onSelectionChanged(const Gui::SelectionChanges& msg) override
    {
        if (msg.Type != Gui::SelectionChanges::AddSelection) {
            return;
        }
        App::DocumentObject* obj = msg.Object.getSubObject();
        std::string face = msg.Object.getOldElementName();
        const auto bodies = feature->Bodies.getValues();
        if (obj && std::ranges::find(bodies, obj) != bodies.end() && profile->getSubValues().size() > 1) {
            face = profileUnder(Base::Vector3d(msg.x, msg.y, msg.z));
            obj = face.empty() ? nullptr : profile->getValue();
        }
        if (!obj || obj != profile->getValue() || face.rfind("Face", 0) != 0) {
            return;
        }
        auto prop = profile;
        auto done = changed;
        QTimer::singleShot(0, context, [prop, face, done] {
            Gui::Selection().clearSelection();
            std::vector<std::string> faces = prop->getSubValues();
            if (auto it = std::ranges::find(faces, face); it != faces.end()) {
                if (faces.size() > 1) {
                    faces.erase(it);
                }
            }
            else {
                faces.push_back(face);
            }
            prop->setValue(prop->getValue(), faces);
            done();
        });
    }

    /// Gewähltes Profil, aus dem der Punkt (global) des Werkzeugkörpers entstand: beim Extrude liegt es senkrecht
    /// darunter in der Skizzenebene (also am nächsten), beim Rotieren trifft der Kreis des Punkts um die Achse es.
    /// Leer, wenn der Punkt nicht auf dem Werkzeugkörper liegt (Teil des Körpers von vorher).
    std::string profileUnder(const Base::Vector3d& global) const
    {
        Part::TopoShape tool;
        std::string error;
        auto profiles = freecad_cast<Design::Profiles*>(profile->getValue());
        auto sketch = profiles ? freecad_cast<App::GeoFeature*>(profiles->Sketch.getValue()) : nullptr;
        if (!sketch || !feature->makeTool(tool, error) || tool.isNull()) {
            return {};
        }
        Base::Vector3d local;
        Design::componentOf(feature)->globalPlacement().inverse().multVec(global, local);
        const gp_Pnt p(local.x, local.y, local.z);
        BRepClass3d_SolidClassifier inside(tool.getShape(), p, 1e-2);  // Klickpunkt aus Coin: float-genau
        if (inside.State() == TopAbs_OUT) {
            return {};
        }
        TopoDS_Shape probe = BRepBuilderAPI_MakeVertex(p);
        if (auto revolve = freecad_cast<Design::Revolve*>(feature)) {
            Base::Vector3d o, d;
            revolve->axisLine(revolve->Axis.getValue(), sketch->Placement.getValue(), o, d);
            const gp_Ax1 axis(gp_Pnt(o.x, o.y, o.z), gp_Dir(d.x, d.y, d.z));
            const gp_Vec along(axis.Direction());
            const gp_Pnt centre = axis.Location().Translated(along * gp_Vec(axis.Location(), p).Dot(along));
            if (centre.Distance(p) > Precision::Confusion()) {
                probe = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(centre, axis.Direction(), gp_Vec(centre, p)), centre.Distance(p)));
            }
        }
        std::string best;
        double nearest = Precision::Infinite();
        for (const auto& name : profile->getSubValues()) {
            BRepExtrema_DistShapeShape dist(probe, profiles->Shape.getShape().getSubShape(name.c_str(), true));
            if (dist.IsDone() && dist.Value() < nearest) {
                nearest = dist.Value();
                best = name;
            }
        }
        return best;
    }

    Design::Feature* feature;
    App::PropertyLinkSub* profile;
    QObject* context;
    std::function<void()> changed;
};

/// Dialog für alle Features im Inspector. Läuft in einer eigenen Transaktion: Abbrechen macht alles rückgängig.
/// Extrude/Revolve haben zusätzlich Operation (New Body/Join/Cut/Intersect) und Ziel-Body.
class TaskFeature: public Gui::TaskView::TaskDialog
{
public:
    TaskFeature(Design::Feature* feature, bool create, Design::Body* target)
        : feature(feature)
        , generic(hasParameters(feature))
        , extrude(freecad_cast<Design::Extrude*>(feature))
        , revolve(freecad_cast<Design::Revolve*>(feature))
        // Rundung und Fase behalten ihre Kanten- und Größenzeile, auch mit eigenen Parametern
        , dressUp(generic && !feature->isDerivedFrom<Design::Fillet>() && !feature->isDerivedFrom<Design::Chamfer>()
                      ? nullptr
                      : freecad_cast<Design::DressUp*>(feature))
        , shell(freecad_cast<Design::Shell*>(feature))
        , combine(freecad_cast<Design::Combine*>(feature))
        , move(freecad_cast<Design::Move*>(feature))
        , mirror(freecad_cast<Design::Mirror*>(feature))
        , pattern(freecad_cast<Design::Pattern*>(feature))
        , hole(freecad_cast<Design::Hole*>(feature))
        , create(create)
    {
        typingPause.setSingleShot(true);
        typingPause.setInterval(250);
        QObject::connect(&typingPause, &QTimer::timeout, [this] { applyNow(); });
        qApp->installEventFilter(this);  // Tastendrücke erkennen (eventFilter), endet mit dem Dialog
        auto w = new QWidget;
        w->setWindowTitle(featureTitle(feature));
        form = new QFormLayout(w);
        form->setLabelAlignment(Qt::AlignRight);

        if (extrude) {
            extent = new QComboBox;
            extent->addItems({T("One Side"), T("Symmetric"), T("Two Sides"), T("To Object"), T("All")});
            extent->setCurrentIndex(extrude->Extent.getValue());
            distance = quantityBox(Base::Unit::Length, extrude->Distance.getValue());
            bindExpression(distance, &extrude->Distance);
            distance2 = quantityBox(Base::Unit::Length, extrude->Distance2.getValue(), true);
            bindExpression(distance2, &extrude->Distance2);
            form->addRow(T("Direction"), extent);
            form->addRow(T("Distance"), distance);
            form->addRow(T("Distance 2"), distance2);
            QObject::connect(extent, &QComboBox::currentIndexChanged, [this] { apply(); });
        }
        if (revolve) {
            axis = new QComboBox;
            axis->addItems({T("Sketch X axis"), T("Sketch Y axis"),
                            T("X axis"), T("Y axis"), T("Z axis")});
            axis->setCurrentIndex(revolve->Axis.getValue());
            distance = quantityBox(Base::Unit::Angle, revolve->Angle.getValue());
            bindExpression(distance, &revolve->Angle);
            form->addRow(T("Axis"), axis);
            form->addRow(T("Angle"), distance);
            QObject::connect(axis, &QComboBox::currentIndexChanged, [this] { apply(); });
        }
        if (auto pull = freecad_cast<Design::PressPull*>(feature)) {
            form->addRow(T("Faces"), new QLabel(T("%1 selected").arg(pull->Edges.getSize())));
            distance = quantityBox(Base::Unit::Length, pull->Distance.getValue());
            bindExpression(distance, &pull->Distance);
            form->addRow(T("Distance"), distance);
        }
        else if (feature->isDerivedFrom<Design::RemoveFace>()) {  // nur die Flächen, kein Maß
            form->addRow(T("Faces"), new QLabel(T("%1 selected").arg(dressUp->Edges.getSize())));
        }
        else if (dressUp) {
            auto edges = new QLabel(T("%1 selected").arg(edgeCount()));
            if (!shell) {  // Rundung, Fase: weitere Kanten per Klick dazu oder heraus
                edgePicker = std::make_unique<EdgePicker>(dressUp, edges, [this, edges] {
                    edges->setText(T("%1 selected").arg(edgeCount()));
                });
            }
            distance = quantityBox(Base::Unit::Length, dressUp->Size.getValue(), true);
            bindExpression(distance, &dressUp->Size);
            form->addRow(shell ? T("Open faces") : T("Edges"), edges);
            form->addRow(shell                                         ? T("Thickness")
                             : feature->isDerivedFrom<Design::Fillet>() ? T("Radius")
                                                                        : T("Distance"),
                         distance);
            // Druckbar (11.3): Unterkanten in Druckrichtung als 45°-Fase statt Rundung (kein Überhang)
            if (auto fillet = freecad_cast<Design::Fillet*>(feature)) {
                auto bottom = new QCheckBox(T("Chamfer bottom edges for printing"));
                bottom->setChecked(fillet->PrintChamfer.getValue());
                form->addRow(QString(), bottom);
                QObject::connect(bottom, &QCheckBox::toggled, [this, fillet](bool on) {
                    fillet->PrintChamfer.setValue(on);
                    apply();
                });
                // E17: Freistich statt Rundung, damit ein eckiges Gegenstück in die gefräste Tasche passt
                auto dogbone = new QCheckBox(T("Dogbone for milling"));
                dogbone->setChecked(fillet->Dogbone.getValue());
                form->addRow(QString(), dogbone);
                QObject::connect(dogbone, &QCheckBox::toggled, [this, fillet](bool on) {
                    fillet->Dogbone.setValue(on);
                    apply();
                });
            }
        }
        if (shell) {
            check = new QCheckBox(T("Wall outside"));
            check->setChecked(shell->Outside.getValue());
            form->addRow(QString(), check);
        }
        if (combine) {
            simpleOp = new QComboBox;
            simpleOp->addItems({T("Join"), T("Cut"), T("Intersect")});
            simpleOp->setCurrentIndex(std::max(0L, combine->Operation.getValue() - 1));
            const int tools = combine->ToolBodies.getSize();
            form->addRow(T("Tools"), new QLabel(tools == 1 ? T("1 body") : T("%1 bodies").arg(tools)));
            form->addRow(T("Operation"), simpleOp);
            check = new QCheckBox(T("Keep tools"));
            check->setChecked(combine->KeepTools.getValue());
            form->addRow(QString(), check);
            QObject::connect(simpleOp, &QComboBox::currentIndexChanged, [this] { apply(); });
        }
        if (move) {
            const Base::Vector3d t = move->Translation.getValue();
            moveX = quantityBox(Base::Unit::Length, t.x);
            moveY = quantityBox(Base::Unit::Length, t.y);
            moveZ = quantityBox(Base::Unit::Length, t.z);
            axis = new QComboBox;
            axis->addItems({T("X axis"), T("Y axis"), T("Z axis")});
            axis->setCurrentIndex(move->RotationAxis.getValue());
            distance = quantityBox(Base::Unit::Angle, move->Angle.getValue());
            bindExpression(distance, &move->Angle);
            form->addRow(T("X distance"), moveX);
            form->addRow(T("Y distance"), moveY);
            form->addRow(T("Z distance"), moveZ);
            form->addRow(T("Rotate around"), axis);
            form->addRow(T("Angle"), distance);
            for (auto box : {moveX, moveY, moveZ}) {
                QObject::connect(box, qOverload<double>(&Gui::QuantitySpinBox::valueChanged), [this] { apply(); });
            }
            QObject::connect(axis, &QComboBox::currentIndexChanged, [this] { apply(); });
        }
        if (mirror) {
            axis = new QComboBox;
            axis->addItems({T("XY plane"), T("XZ plane"), T("YZ plane")});
            axis->setCurrentIndex(mirror->Plane.getValue());
            form->addRow(T("Mirror plane"), axis);
            QObject::connect(axis, &QComboBox::currentIndexChanged, [this] { apply(); });
        }
        if (hole && generic) {
            addParameterRows();  // Norm, Größe, Art zuerst: sie bestimmen die Maße darunter
        }
        if (hole) {
            holeType = new QComboBox;
            holeType->addItems({T("Simple"), T("Counterbore"), T("Countersink")});
            holeType->setCurrentIndex(hole->HoleType.getValue());
            distance = quantityBox(Base::Unit::Length, hole->Diameter.getValue(), true);
            bindExpression(distance, &hole->Diameter);
            distance2 = quantityBox(Base::Unit::Length, hole->Depth.getValue(), true);
            bindExpression(distance2, &hole->Depth);
            check = new QCheckBox(T("Through all"));
            check->setChecked(hole->ThroughAll.getValue());
            headDiameter = quantityBox(Base::Unit::Length, hole->HeadDiameter.getValue(), true);
            bindExpression(headDiameter, &hole->HeadDiameter);
            headDepth = quantityBox(Base::Unit::Length, hole->HeadDepth.getValue(), true);
            bindExpression(headDepth, &hole->HeadDepth);
            sinkAngle = quantityBox(Base::Unit::Angle, hole->CountersinkAngle.getValue(), true);
            bindExpression(sinkAngle, &hole->CountersinkAngle);
            flip = new QCheckBox(T("Flip direction"));
            flip->setChecked(hole->Reversed.getValue());
            form->addRow(T("Type"), holeType);
            form->addRow(T("Diameter"), distance);
            form->addRow(T("Depth"), distance2);
            form->addRow(QString(), check);
            // Druckbar (11.3): quer zur Druckrichtung mit 45°-Spitze, druckt ohne Stütze
            auto teardrop = new QCheckBox(T("Teardrop for printing"));
            teardrop->setChecked(hole->Teardrop.getValue());
            form->addRow(QString(), teardrop);
            QObject::connect(teardrop, &QCheckBox::toggled, [this](bool on) {
                this->hole->Teardrop.setValue(on);
                apply();
            });
            form->addRow(T("Head diameter"), headDiameter);
            form->addRow(T("Head depth"), headDepth);
            form->addRow(T("Countersink angle"), sinkAngle);
            form->addRow(QString(), flip);
            QObject::connect(holeType, &QComboBox::currentIndexChanged, [this] { apply(); });
            QObject::connect(flip, &QCheckBox::toggled, [this] { apply(); });
            for (auto box : {headDiameter, headDepth, sinkAngle}) {
                QObject::connect(box, qOverload<double>(&Gui::QuantitySpinBox::valueChanged), [this] { apply(); });
            }
        }
        if (pattern) {
            holeType = new QComboBox;
            holeType->addItems({T("Rectangular"), T("Circular"), T("Along Path")});
            holeType->setCurrentIndex(pattern->Type.getValue());
            auto xyz = [](long index) {
                auto box = new QComboBox;
                box->addItems({QStringLiteral("X"), QStringLiteral("Y"), QStringLiteral("Z")});
                box->setCurrentIndex(index);
                return box;
            };
            auto count = [](long value) {
                auto box = new QSpinBox;
                box->setRange(1, 1000);
                box->setValue(value);
                return box;
            };
            dir1 = xyz(pattern->Direction1.getValue());
            count1 = count(pattern->Count1.getValue());
            distance = quantityBox(Base::Unit::Length, pattern->Spacing1.getValue());
            bindExpression(distance, &pattern->Spacing1);
            dir2 = xyz(pattern->Direction2.getValue());
            count2 = count(pattern->Count2.getValue());
            distance2 = quantityBox(Base::Unit::Length, pattern->Spacing2.getValue());
            bindExpression(distance2, &pattern->Spacing2);
            axis = xyz(pattern->Axis.getValue());
            sinkAngle = quantityBox(Base::Unit::Angle, pattern->Angle.getValue());
            bindExpression(sinkAngle, &pattern->Angle);
            simpleOp = new QComboBox;
            simpleOp->addItems({T("Join"), T("Cut"), T("Intersect")});
            simpleOp->setCurrentIndex(std::max(0L, pattern->Operation.getValue() - 1));
            form->addRow(T("Type"), holeType);
            form->addRow(T("Direction"), dir1);
            form->addRow(T("Count"), count1);
            form->addRow(T("Spacing"), distance);
            form->addRow(T("Direction 2"), dir2);
            form->addRow(T("Count 2"), count2);
            form->addRow(T("Spacing 2"), distance2);
            form->addRow(T("Axis"), axis);
            form->addRow(T("Angle"), sinkAngle);
            form->addRow(T("Operation"), simpleOp);
            for (auto box : {holeType, dir1, dir2, axis, simpleOp}) {
                QObject::connect(box, &QComboBox::currentIndexChanged, [this] { apply(); });
            }
            for (auto box : {count1, count2}) {
                QObject::connect(box, &QSpinBox::valueChanged, [this] { apply(); });
            }
            QObject::connect(sinkAngle, qOverload<double>(&Gui::QuantitySpinBox::valueChanged), [this] { apply(); });
        }
        if (generic && !hole) {
            addParameterRows();
        }
        if (check) {
            QObject::connect(check, &QCheckBox::toggled, [this] { apply(); });
        }
        if (extrude || revolve) {
            auto profile = extrude ? &extrude->Profile : &revolve->Profile;
            profilePicker = std::make_unique<ProfilePicker>(feature, profile, w, [this] {
                this->feature->getDocument()->recompute();
                apply();
            });
            flip = new QCheckBox(T("Flip direction"));
            flip->setChecked(extrude ? extrude->Reversed.getValue() : revolve->Reversed.getValue());
            form->addRow(QString(), flip);
            QObject::connect(flip, &QCheckBox::toggled, [this] { apply(); });
        }
        // 12.10 Code-Schritt: der Code steht im Panel; er läuft erst nach "Run" (gibt diesen Text auf diesem Rechner frei)
        if (auto step = freecad_cast<Design::CodeStep*>(feature)) {
            codeEdit = new QPlainTextEdit;
            codeEdit->setObjectName(QStringLiteral("CodeEdit"));
            codeEdit->setAccessibleName(T("Code"));
            codeEdit->setFont(QFontDatabase::systemFont(QFontDatabase::FixedFont));
            codeEdit->setLineWrapMode(QPlainTextEdit::NoWrap);
            codeEdit->setMinimumHeight(220);  // so breit wie das Panel; lange Zeilen rollen waagerecht
            codeEdit->setPlainText(QString::fromUtf8(step->Code.getValue()));
            form->addRow(codeEdit);
            auto note = new QLabel(T("Code from a file never starts by itself: read it, then click Run. Sizes from a note "
                                     "are p.Name, the code sets result."));
            note->setWordWrap(true);
            note->setObjectName(QStringLiteral("Hint"));
            form->addRow(note);
            auto run = new QPushButton(T("Run"));
            run->setObjectName(QStringLiteral("RunCode"));
            run->setAutoDefault(false);
            form->addRow(QString(), run);
            QObject::connect(run, &QPushButton::clicked, [this, step] {
                const std::string code = codeEdit->toPlainText().toStdString();
                try {
                    Base::PyGILStateLocker lock;
                    Py::Module module(PyImport_ImportModule("DesignCode"), true);
                    Py::Tuple args(1);
                    args[0] = Py::String(code);
                    Py::Callable(module.getAttr("approve")).apply(args);
                }
                catch (Py::Exception&) {
                    Base::PyException().reportException();
                }
                step->Code.setValue(code);
                apply();
            });
        }
        // Features, die Körper erzeugen: New Body / Join / Cut / Intersect und Ziel-Body
        if (extrude || revolve || feature->isDerivedFrom<Design::Sweep>() || feature->isDerivedFrom<Design::Loft>()
            || feature->isDerivedFrom<Design::Primitive>() || feature->isDerivedFrom<Design::CodeStep>()) {
            setupOperation(target);
        }

        if (distance) {
            QObject::connect(distance, qOverload<double>(&Gui::QuantitySpinBox::valueChanged), [this] { apply(); });
        }
        if (distance2) {
            QObject::connect(distance2, qOverload<double>(&Gui::QuantitySpinBox::valueChanged), [this] { apply(); });
        }
        status = new QLabel;
        status->setWordWrap(true);
        status->setStyleSheet(QStringLiteral("color: %1;").arg(Gui::Shell::theme().red.name()));
        form->addRow(status);
        fixBox = new QWidget;  // Idee 6: ein Klick setzt den vorgeschlagenen Wert
        fixLayout = new QVBoxLayout(fixBox);
        fixLayout->setContentsMargins(0, 0, 0, 0);
        form->addRow(fixBox);
        taskBox = static_cast<Gui::TaskView::TaskBox*>(addTaskBox(w, false));
        apply();
        createArrow();
        // Wie Fusion: das Hauptmaß hat gleich den Fokus, Wert markiert: Zahl tippen, Enter. Das Panel wird erst kurz
        // danach sichtbar, darum ein paar Versuche.
        if (distance && (extrude || revolve || dressUp || feature->isDerivedFrom<Design::PressPull>())) {
            focusMainField(QPointer<Gui::QuantitySpinBox>(distance), 10);
        }
    }

    static void focusMainField(QPointer<Gui::QuantitySpinBox> box, int tries)
    {
        QTimer::singleShot(50, [box, tries] {
            if (!box) {
                return;
            }
            if (!box->isVisible()) {
                if (tries > 0) {
                    focusMainField(box, tries - 1);
                }
                return;
            }
            box->setFocus(Qt::OtherFocusReason);
            box->selectAll();
        });
    }

    ~TaskFeature() override
    {
        delete arrow;
    }

    QDialogButtonBox::StandardButtons getStandardButtons() const override
    {
        return QDialogButtonBox::Ok | QDialogButtonBox::Cancel;
    }

    bool accept() override
    {
        if (typingPause.isActive()) {
            applyNow();  // eben getippter Wert, noch in der Pause
        }
        // Code-Schritt: geänderter Text ohne "Run" wird übernommen, läuft aber nicht (die Meldung sagt es)
        if (auto step = freecad_cast<Design::CodeStep*>(feature); step && codeEdit
            && codeEdit->toPlainText().toStdString() != step->Code.getValue()) {
            step->Code.setValue(codeEdit->toPlainText().toStdString());
            apply();
        }
        if (feature->isError()) {
            QMessageBox::warning(nullptr, featureTitle(feature), T(feature->getStatusString()));
            return false;
        }
        // Wie in Fusion: die verwendete Skizze danach ausblenden, aber nur beim ersten neuen Feature aus ihr. Hat man sie
        // für ein weiteres Feature selbst wieder eingeblendet, oder bearbeitet man ein Feature, bleibt sie, wie sie ist.
        auto hideSketch = [this](App::DocumentObject* sketch) {
            Design::Profiles* profiles = Design::Profiles::forSketch(sketch);
            std::vector<App::DocumentObject*> users = sketch->getInList();
            if (profiles) {
                const auto more = profiles->getInList();
                users.insert(users.end(), more.begin(), more.end());
            }
            if (!create || std::ranges::any_of(users, [this](App::DocumentObject* user) {
                    return user != feature && user->isDerivedFrom<Design::Feature>();
                })) {
                return;
            }
            sketch->Visibility.setValue(false);
            if (profiles) {
                profiles->Visibility.setValue(false);
            }
        };
        if (hole && hole->Sketch.getValue()) {
            hideSketch(hole->Sketch.getValue());
        }
        // verwendete Profile, Pfade und Querschnitte (Extrude, Revolve, Sweep, Loft)
        std::vector<App::DocumentObject*> used;
        for (const char* name : {"Profile", "Path", "Curves"}) {  // auch Emboss (Profile)
            if (auto link = freecad_cast<App::PropertyLinkSub*>(feature->getPropertyByName(name))) {
                used.push_back(link->getValue());
            }
        }
        if (auto sections = freecad_cast<App::PropertyLinkSubList*>(feature->getPropertyByName("Sections"))) {
            for (auto obj : sections->getValues()) {
                used.push_back(obj);
            }
        }
        for (auto obj : used) {
            if (auto profiles = freecad_cast<Design::Profiles*>(obj)) {
                obj = profiles->Sketch.getValue();
            }
            if (obj && obj->isDerivedFrom<Sketcher::SketchObject>()) {
                hideSketch(obj);
            }
        }
        // Ein ausgeblendeter Körper, den der neue Schritt verändert (Join auf ihn), wird gezeigt: sonst verschwand das
        // Ergebnis unsichtbar in ihm und "Verbinden bewirkte nichts" (ConceptKey, Monitor Light)
        if (create) {
            for (auto body : feature->Bodies.getValues()) {
                body->Visibility.setValue(true);
            }
        }
        App::Document* doc = feature->getDocument();
        doc->commitTransaction();
        Gui::Application::Instance->getDocument(doc)->resetEdit();
        return true;
    }

    bool reject() override
    {
        typingPause.stop();
        // erst verwerfen: resetEdit schließt die Transaktion ab, danach gäbe es nichts mehr zu verwerfen
        App::Document* doc = feature->getDocument();
        doc->abortTransaction();
        Gui::Application::Instance->getDocument(doc)->resetEdit();
        doc->recompute();
        return true;
    }

private:
    /// Ziehpfeil für Extrude (vom Profil-Schwerpunkt entlang der Skizzennormalen) und Press Pull (Flächennormale)
    void createArrow()
    {
        Gui::View3DInventorViewer* viewer = activeViewer(feature->getDocument());
        if (!viewer || !distance) {
            return;
        }
        TopoDS_Shape faces;
        gp_Dir normal;
        if (extrude) {
            auto profiles = freecad_cast<Design::Profiles*>(extrude->Profile.getValue());
            auto sketch = profiles ? freecad_cast<Part::Feature*>(profiles->Sketch.getValue()) : nullptr;
            if (!sketch) {
                return;
            }
            const Part::TopoShape all = profiles->Shape.getShape();
            BRep_Builder builder;
            TopoDS_Compound compound;
            builder.MakeCompound(compound);
            for (const auto& sub : extrude->Profile.getSubValues()) {
                builder.Add(compound, all.getSubShape(sub.c_str(), true));
            }
            faces = extrude->Profile.getSubValues().empty() ? all.getShape() : TopoDS_Shape(compound);
            const Base::Vector3d n = sketch->Placement.getValue().getRotation().multVec(Base::Vector3d(0, 0, 1));
            normal = gp_Dir(n.x, n.y, n.z);
        }
        else if (auto pull = freecad_cast<Design::PressPull*>(feature)) {
            const auto& bases = pull->BaseFeatures.getValues();
            auto base = bases.empty() ? nullptr : freecad_cast<Design::Feature*>(bases.front());
            if (!base || pull->Edges.getSize() == 0) {
                return;
            }
            const TopoDS_Shape face = base->shapeFor(pull->Bodies.getValues().front())
                                          .getSubShape(pull->Edges.getValues().front().c_str(), true);
            if (face.IsNull() || BRepAdaptor_Surface(TopoDS::Face(face)).GetType() != GeomAbs_Plane) {
                return;
            }
            faces = face;
            normal = BRepAdaptor_Surface(TopoDS::Face(face)).Plane().Axis().Direction();
            if (face.Orientation() == TopAbs_REVERSED) {
                normal.Reverse();
            }
        }
        else {
            return;
        }
        GProp_GProps props;
        BRepGProp::SurfaceProperties(faces, props);
        const gp_Pnt c = props.CentreOfMass();
        arrowBase = SbVec3f(float(c.X()), float(c.Y()), float(c.Z()));
        arrowDir = SbVec3f(float(normal.X()), float(normal.Y()), float(normal.Z()));
        arrow = new DragArrow(
            viewer, arrowBase + arrowDir * float(extrude ? extrude->StartOffset.getValue() : 0.0), arrowDir,
            [this] {
                const double d = distance->value().getValue();
                return extrude && flip->isChecked() ? -d : d;
            },
            [this](double d) {
                distance->setValue(Base::Quantity(extrude && flip->isChecked() ? -d : d, Base::Unit::Length));
            }
        );
        arrow->setVisible(distance->isVisibleTo(distance->parentWidget()));
    }

    void setupOperation(Design::Body* target)
    {
        operation = new QComboBox;
        operation->addItems({T("New Body"), T("Join"), T("Cut"),
                             T("Intersect")});
        if (create) {
            operation->addItem(T("New Component"));  // wie New Body, aber in einer neuen Komponente
        }
        operation->setCurrentIndex(feature->Operation.getValue());
        body = new QComboBox;
        form->addRow(T("Operation"), operation);
        bodyLabel = new QLabel(T("Body"));
        form->addRow(bodyLabel, body);

        // Sichtbare Körper zuerst: der erste ist beim Umschalten auf Verbinden vorgewählt. Stand dort ein ausgeblendeter
        // (PCB in ConceptKey), verschwand das Ergebnis samt Vorschau in ihm, Verbinden "klappte nicht"
        auto bodies = feature->getDocument()->getObjectsOfType(Design::Body::getClassTypeId());
        std::ranges::stable_partition(bodies, [](App::DocumentObject* b) { return b->Visibility.getValue(); });
        for (auto obj : bodies) {
            if (create || std::ranges::find(feature->Bodies.getValues(), obj) != feature->Bodies.getValues().end()) {
                body->addItem(QString::fromUtf8(obj->Label.getValue()), QString::fromLatin1(obj->getNameInDocument()));
            }
        }
        if (create) {
            faceBody = target;  // Skizze auf dieser Körperfläche: ohne Durchdringung Join daran (autoJoinCut)
            // Biegeschnitte kommen schon als Cut (startPrimitive): an der gewählten Platte so lassen
            const bool cut = feature->op() == Design::Feature::Op::Cut;
            setOperation(target ? (cut ? Design::Feature::Op::Cut : Design::Feature::Op::Join) : Design::Feature::Op::NewBody,
                         target);
        }
        else {
            // Beim Bearbeiten bleibt der Ziel-Body fest; Join/Cut/Intersect lassen sich umschalten.
            body->setEnabled(false);
            operation->model()->setData(operation->model()->index(0, 0), 0, Qt::UserRole - 1);  // New Body aus
            if (feature->op() == Design::Feature::Op::NewBody) {
                operation->setEnabled(false);
            }
        }

        QObject::connect(operation, &QComboBox::currentIndexChanged, [this](int idx) {
            operationChosen = true;  // ab jetzt entscheidet der Benutzer, nicht mehr die Richtung (autoJoinCut)
            if (this->create) {
                const bool component = idx == NewComponentIndex;
                // Die Richtung bleibt, wie gezogen (vorher drehte Cut sie um: aus -5 wurde beim Umschalten +5)
                setOperation(component ? Design::Feature::Op::NewBody : static_cast<Design::Feature::Op>(idx),
                             selectedBody(), component);
            }
            else {
                this->feature->Operation.setValue(idx);
            }
            apply();
        });
        QObject::connect(body, &QComboBox::currentIndexChanged, [this] {
            if (this->create && this->feature->op() != Design::Feature::Op::NewBody) {
                setOperation(this->feature->op(), selectedBody());
                apply();
            }
        });
    }

    /// Wie Fusion: geht der Extrude durch Körper, wird er Cut an allen, auch mit Luft zwischen Skizze und Körper oder
    /// mit Startversatz (vorher wurde nur ein Punkt direkt an der Skizze geprüft, und Cut traf nur den Körper unter der
    /// Skizze). Sonst Join an dem Körper, auf dessen Fläche die Skizze liegt, oder New Body. Die Operation nur beim
    /// Anlegen und solange sie nicht von Hand gewählt ist; ein von Hand gewähltes Cut trifft ebenfalls alle Körper.
    /// Geprüft wird gegen den Zustand vor diesem Feature (die Vorschau des Cut höhlt die Körper aus). Ein Körper, den der
    /// Extrude ganz enthält, zählt nicht (ein zweiter Extrude desselben Profils würde ihn sonst wegschneiden).
    void autoJoinCut()
    {
        const auto op = feature->op();
        const bool automatic = !operationChosen
            && (op == Design::Feature::Op::Join || op == Design::Feature::Op::Cut || op == Design::Feature::Op::NewBody);
        if (!create || newComponent || !(automatic || op == Design::Feature::Op::Cut)) {
            return;
        }
        Part::TopoShape tool;
        std::string error;
        if (!extrude->makeTool(tool, error) || tool.isNull()) {
            return;
        }
        std::vector<Design::Body*> hits = bodiesHit(tool);
        const bool own = std::ranges::any_of(hits, [this](Design::Body* b) {  ///< Treffer in der eigenen Komponente
            return Design::componentOf(b) == Design::componentOf(feature);
        });
        auto want = op;
        std::vector<Design::Body*> targets = hits;
        if (automatic) {
            want = own ? Design::Feature::Op::Cut : faceBody ? Design::Feature::Op::Join : Design::Feature::Op::NewBody;
            if (!own) {
                hits.clear();  // nur fremde Körper getroffen: kein Cut
                targets.clear();
            }
            if (hits.empty() && faceBody) {
                targets = {faceBody};
            }
        }
        else if (hits.empty()) {
            return;  // Cut von Hand ohne Durchdringung: Ziel-Body aus der Liste bleibt
        }
        std::vector<App::DocumentObject*> now(targets.begin(), targets.end());
        if (want == op && (want == Design::Feature::Op::NewBody || now == feature->Bodies.getValues())) {
            return;
        }
        setOperation(want, targets.empty() ? nullptr : targets.front());
        if (targets.size() > 1) {
            Design::detachFromBodies(feature);
            Design::attachToBodies(feature, targets);
        }
        feature->recomputeFeature();
    }

    /// Press Pull hineindrücken schneidet wie Extrude-Cut durch alle Körper, die das Werkzeug trifft, nicht nur durch
    /// den eigenen (Fläche des einen Halters bis durch den zweiten). Herausziehen ändert nur den eigenen Körper.
    void pressThrough(Design::PressPull* pull)
    {
        // Nur der neueste Schritt (neu oder gleich wieder bearbeitet): Umhängen nimmt die Zustände am Marker als Basis
        App::Document* doc = pull->getDocument();
        const auto items = Design::timeline(doc);
        const int marker = Design::rollbackMarker(doc);
        const long at = std::ranges::find(items, pull) - items.begin();
        if (pull->Bodies.getSize() == 0 || at != (marker < 0 ? static_cast<long>(items.size()) : marker) - 1) {
            return;
        }
        auto owner = static_cast<Design::Body*>(pull->Bodies.getValues().front());
        std::vector<Design::Body*> targets {owner};
        Part::TopoShape tool;
        std::string error;
        if (pull->Distance.getValue() < 0 && pull->makeTool(tool, error)) {
            for (auto b : bodiesHit(tool)) {
                if (b != owner) {
                    targets.push_back(b);
                }
            }
        }
        if (std::vector<App::DocumentObject*>(targets.begin(), targets.end()) != pull->Bodies.getValues()) {
            Design::detachFromBodies(pull);
            Design::attachToBodies(pull, targets);
        }
    }

    /// Körper, durch die tool geht (gegen den Zustand vor diesem Feature: die Vorschau höhlt sie aus). Ein Körper, den
    /// tool ganz enthält, zählt nicht (ein zweiter Extrude desselben Profils würde ihn sonst wegschneiden).
    std::vector<Design::Body*> bodiesHit(const Part::TopoShape& tool) const
    {
        const auto& attached = feature->Bodies.getValues();
        const auto& bases = feature->BaseFeatures.getValues();
        std::vector<Design::Body*> hits;
        for (auto obj : feature->getDocument()->getObjectsOfType(Design::Body::getClassTypeId())) {
            auto candidate = static_cast<Design::Body*>(obj);
            // Auch Körper anderer Komponenten (11.8: ein Cut geht durch alles darunter). Ob es ein Cut wird, entscheiden
            // nur die Körper der eigenen Komponente: ein neues Teil in seiner Komponente, das die Grundplatte überlappt,
            // soll ein eigener Körper werden wie in Fusion (test_joint), kein Cut der Platte
            if (candidate == newBody || !candidate->Visibility.getValue()) {
                continue;
            }
            TopoDS_Shape solid = candidate->Shape.getShape().getShape();
            if (const auto i = std::ranges::find(attached, obj) - attached.begin(); i < static_cast<long>(attached.size())) {
                auto base = i < static_cast<long>(bases.size()) ? freecad_cast<Design::Feature*>(bases[i]) : nullptr;
                solid = base ? base->shapeFor(obj).getShape() : TopoDS_Shape();
            }
            if (solid.IsNull()) {
                continue;
            }
            GProp_GProps whole, shared;
            BRepGProp::VolumeProperties(solid, whole);
            // Werkzeug in die Koordinaten der Komponente des Körpers
            const Base::Matrix4D m = (Design::componentOf(candidate)->globalPlacement().inverse()
                                      * Design::componentOf(feature)->globalPlacement())
                                         .toMatrix();
            Part::TopoShape toolThere(tool);
            if (!m.isUnity()) {
                toolThere.transformShape(m, true);
            }
            // Schneller Vorfilter: getrennte Hüllquader können sich nicht schneiden (der Boolean je Körper kostete bei
            // jedem Ziehschritt spürbar Zeit)
            Bnd_Box toolBox, solidBox;
            BRepBndLib::Add(toolThere.getShape(), toolBox);
            BRepBndLib::Add(solid, solidBox);
            if (toolBox.IsOut(solidBox)) {
                continue;
            }
            BRepAlgoAPI_Common common(solid, toolThere.getShape());
            if (common.IsDone()) {
                BRepGProp::VolumeProperties(common.Shape(), shared);
            }
            if (shared.Mass() > 1e-6 && shared.Mass() < whole.Mass() * (1 - 1e-6)) {
                hits.push_back(candidate);
            }
        }
        return hits;
    }

    /// Eine Fläche steht für alle ihre Kanten (wie beim Rechnen): gezählt werden die Kanten, nicht die Auswahl
    int edgeCount() const
    {
        int count = dressUp->Edges.getSize();
        const auto& bases = dressUp->BaseFeatures.getValues();
        auto base = shell || bases.empty() ? nullptr : freecad_cast<Design::Feature*>(bases.front());
        if (base && dressUp->Bodies.getSize() > 0) {
            const Part::TopoShape shape = base->shapeFor(dressUp->Bodies.getValues().front());
            TopTools_IndexedMapOfShape selected;
            for (const auto& name : dressUp->Edges.getValues()) {
                TopExp::MapShapes(shape.getSubShape(name.c_str(), true), TopAbs_EDGE, selected);
            }
            count = selected.Extent();
        }
        return count;
    }

    Design::Body* selectedBody() const
    {
        const QString name = body->currentData().toString();
        return freecad_cast<Design::Body*>(feature->getDocument()->getObject(name.toLatin1().constData()));
    }

    static constexpr int NewComponentIndex = 4;

    /// Nur im Erstell-Modus: stellt Operation und Ziel-Body um und legt bei New Body den neuen Body an
    /// (bei inComponent in einer neuen Komponente).
    void setOperation(Design::Feature::Op op, Design::Body* target, bool inComponent = false)
    {
        // vorherigen Ziel-Body wieder freigeben (New Body verwaltet newBody selbst)
        if (!(feature->op() == Design::Feature::Op::NewBody && newBody) && feature->BaseFeatures.getSize() > 0) {
            Design::detachFromBodies(feature);
        }

        App::Document* doc = feature->getDocument();
        // Body/Komponente passen nicht mehr zur gewünschten Variante: neu anlegen
        if (newBody && (op != Design::Feature::Op::NewBody || inComponent != (newComponent != nullptr))) {
            doc->removeObject(newBody->getNameInDocument());
            newBody = nullptr;
        }
        if (newComponent && !(op == Design::Feature::Op::NewBody && inComponent)) {
            newComponent->removeObjectsFromDocument();
            doc->removeObject(newComponent->getNameInDocument());
            newComponent = nullptr;
        }
        if (op == Design::Feature::Op::NewBody) {
            if (inComponent && !newComponent) {
                newComponent = Design::newComponent(Design::componentOf(feature));
            }
            if (!newBody) {
                newBody = Design::newBody(feature, newComponent);
            }
            else {
                feature->Bodies.setValues({newBody});
                feature->BaseFeatures.setValues({});
                newBody->Tip.setValue(feature);
            }
        }
        else {
            if (newBody) {
                doc->removeObject(newBody->getNameInDocument());
                newBody = nullptr;
            }
            if (target) {
                Design::attachToBodies(feature, {target});
                body->blockSignals(true);
                body->setCurrentIndex(body->findData(QString::fromLatin1(target->getNameInDocument())));
                body->blockSignals(false);
            }
            else {
                feature->Bodies.setValues({});
                feature->BaseFeatures.setValues({});
            }
        }
        feature->Operation.setValue(static_cast<long>(op));
        operation->blockSignals(true);
        operation->setCurrentIndex(newComponent ? NewComponentIndex : static_cast<int>(op));
        operation->blockSignals(false);
    }

    /// Maßfeld nimmt auch Ausdrücke mit Parametern an ("Width * 2"); eine Zahl mit Einheit löst den Ausdruck wieder
    void bindExpression(Gui::QuantitySpinBox* box, App::Property* prop)
    {
        auto quantity = freecad_cast<App::PropertyQuantity*>(prop);
        auto integer = freecad_cast<App::PropertyInteger*>(prop);  // F8: Zähne = ZA aus einer Notiz
        auto edit = box->findChild<QLineEdit*>();
        if ((!quantity && !integer) || !edit) {
            return;
        }
        const App::ObjectIdentifier path(*prop);
        App::Document* doc = feature->getDocument();
        auto show = [this, box, path, doc] {
            const auto info = feature->getExpression(path);
            box->setToolTip(info.expression ? QStringLiteral("= %1").arg(QString::fromStdString(
                                                  displayExpression(doc, info.expression->toString())))
                                            : QString());
        };
        show();
        auto filter = new CommitFilter;
        filter->setParent(box);
        filter->commit = [this, box, edit, quantity, integer, path, doc, show] {
            // Dezimalkomma wie in den Maßfeldern ("2,5"), sonst hielte das ein Parameter-Ausdruck für unbekannt
            const QString text = QString::fromStdString(App::decimalCommaAsPoint(edit->text().trimmed().toStdString()));
            try {
                Base::Quantity::parse(text.toStdString());
                // Nur eine getippte Zahl ersetzt den Ausdruck; der angezeigte Wert des Ausdrucks ("20.00 mm" beim
                // Fokusverlust, etwa durch OK) ist nicht geändert
                if (edit->isModified() && feature->getExpression(path).expression) {
                    feature->setExpression(path, nullptr);
                    show();
                }
                return false;  // normale Eingabe
            }
            catch (const Base::Exception&) {
            }
            try {
                App::ExpressionPtr expr = App::Expression::parse(feature, parameterExpression(doc, text.toStdString()));
                expr->eval();  // unbekannter Name ("abc"): hier melden, nicht als kaputte Formel ans Feature hängen
                feature->setExpression(path, std::shared_ptr<App::Expression>(expr.release()));
                doc->recompute();
                quantity ? box->setValue(quantity->getQuantityValue()) : box->setValue(double(integer->getValue()));
                show();
                apply();
            }
            catch (const Base::Exception& e) {
                status->setText(T("Unknown parameter or invalid expression: %1").arg(text));
            }
            return true;
        };
        edit->installEventFilter(filter);
        box->installEventFilter(filter);
        // Solange der Text keine gültige Zahl ist, rechnet die Vorschau mit dem letzten Wert weiter: sagen, warum, statt
        // eine alte Meldung stehen zu lassen. Kurz gewartet, damit "2," auf dem Weg zu "2,5" nicht aufblitzt
        QObject::connect(edit, &QLineEdit::textEdited, box, [this, box, edit] {
            QTimer::singleShot(700, box, [this, box, edit] {
                const QString text = edit->text().trimmed();
                if (box->hasValidInput() || text.isEmpty()) {
                    return;
                }
                bool negative = false;
                try {
                    negative = Base::Quantity::parse(App::decimalCommaAsPoint(text.toStdString())).getValue() < 0;
                }
                catch (const Base::Exception&) {
                }
                status->setText(negative && box->minimum() >= 0
                                    ? T("This value can't be negative; type a positive value")
                                    : T("“%1” is not a number: type a number, or press Enter to use it as a parameter or "
                                        "formula").arg(text));
            });
        });
    }

    /// Hat das Feature Eigenschaften in der Gruppe "Parameters"? Dann baut der Dialog seine Felder daraus.
    static bool hasParameters(Design::Feature* feature)
    {
        std::vector<App::Property*> props;
        feature->getPropertyList(props);
        return std::ranges::any_of(props, [](App::Property* p) {
            return p->getGroup() && std::strcmp(p->getGroup(), "Parameters") == 0;
        });
    }

    /// "Radius2" -> "Radius 2", "RadiusEnd" -> "Radius end" (MyStyle: Satzanfang groß), "PositionX" -> "Position X"
    static QString propertyLabel(const char* name)
    {
        const QString s = QString::fromLatin1(name);
        QString label;
        for (qsizetype i = 0; i < s.size(); ++i) {
            QChar c = s[i];
            if (i > 0 && (c.isUpper() || (c.isDigit() && !s[i - 1].isDigit()))) {
                label += QLatin1Char(' ');
                if (i + 1 < s.size() && s[i + 1].isLower()) {
                    c = c.toLower();  // ein Wort ("End"), kein einzelner Buchstabe ("X")
                }
            }
            label += c;
        }
        return T(label);
    }

    /// Felder für Länge, Winkel, Auswahl, Haken, Anzahl und Zahl; Sichtbarkeit folgt dem Hidden-Status
    void addParameterRows()
    {
        std::vector<App::Property*> props;
        feature->getPropertyList(props);
        for (App::Property* prop : props) {
            if (!prop->getGroup() || std::strcmp(prop->getGroup(), "Parameters") != 0) {
                continue;
            }
            const QString label = propertyLabel(prop->getName());
            QWidget* field = nullptr;
            if (auto q = freecad_cast<App::PropertyQuantity*>(prop)) {
                auto box = quantityBox(q->getUnit(), shownValue(q), prop->isDerivedFrom<App::PropertyLength>());
                bindExpression(box, q);
                QObject::connect(box, qOverload<double>(&Gui::QuantitySpinBox::valueChanged), [this, q](double v) {
                    q->setValue(v);
                    apply();
                });
                field = box;
            }
            else if (auto e = freecad_cast<App::PropertyEnumeration*>(prop)) {
                auto box = new QComboBox;
                for (const auto& item : e->getEnumVector()) {
                    box->addItem(T(item.c_str()));
                }
                box->setCurrentIndex(e->getValue());
                QObject::connect(box, &QComboBox::currentIndexChanged, [this, e](int i) {
                    e->setValue(i);
                    apply();
                });
                field = box;
            }
            else if (auto b = freecad_cast<App::PropertyBool*>(prop)) {
                // "Kurzer Name; Erklärung": der Name ist die Beschriftung, die Erklärung der Tooltip (T-8: nichts abschneiden)
                const std::string doc = prop->getDocumentation();
                auto box = new QCheckBox(T(doc.substr(0, doc.find("; ")).c_str()));
                if (doc.find("; ") != std::string::npos) {
                    box->setToolTip(T(doc.c_str()));
                }
                box->setChecked(b->getValue());
                QObject::connect(box, &QCheckBox::toggled, [this, b](bool on) {
                    b->setValue(on);
                    apply();
                });
                form->addRow(QString(), box);
                paramRows.emplace_back(prop, box);
                continue;
            }
            else if (auto f = freecad_cast<App::PropertyFloatConstraint*>(prop)) {
                auto box = new QDoubleSpinBox;
                if (const auto* c = f->getConstraints()) {
                    box->setRange(c->LowerBound, c->UpperBound);
                    box->setSingleStep(c->StepSize);
                }
                box->setDecimals(3);
                box->setValue(f->getValue());
                QObject::connect(box, &QDoubleSpinBox::valueChanged, [this, f](double v) {
                    f->setValue(v);
                    apply();
                });
                field = box;
            }
            else if (auto n = freecad_cast<App::PropertyInteger*>(prop)) {
                // wie ein Maßfeld, nur ganz und ohne Einheit: nimmt auch einen Parameter (ZA) oder eine Formel
                auto box = quantityBox(Base::Unit(), double(n->getValue()));
                box->setDecimals(0);
                box->setRange(1, 10000);
                bindExpression(box, n);
                QObject::connect(box, qOverload<double>(&Gui::QuantitySpinBox::valueChanged), [this, n](double v) {
                    n->setValue(long(std::lround(v)));
                    apply();
                });
                field = box;
            }
            else if (auto link = freecad_cast<App::PropertyLinkSub*>(prop)) {
                field = referenceButton(link);
            }
            else if (auto text = freecad_cast<App::PropertyString*>(prop)) {
                field = new QLabel(QString::fromUtf8(text->getValue()));  // Ausgabe, z. B. Spiel einer Passung
            }
            if (field) {
                form->addRow(label, field);
                paramRows.emplace_back(prop, field);
            }
        }
    }

    /// Bezugszeile: der Knopf zeigt den Bezug; gedrückt wartet er auf einen Klick auf Fläche, Kante oder Ebene.
    /// Wird die Zeile sichtbar und ist noch leer, wartet sie gleich (wie Fusion bei "To Object").
    QPushButton* referenceButton(App::PropertyLinkSub* link)
    {
        auto button = new QPushButton;
        button->setCheckable(true);
        button->setAutoDefault(false);
        const auto text = [link, button] {
            App::DocumentObject* obj = link->getValue();
            const auto& subs = link->getSubValues();
            button->setText(button->isChecked() ? T("Click in the view…")
                            : !obj             ? T("Select")
                                               : QString::fromUtf8(obj->Label.getValue())
                                                     + (subs.empty() || subs.front().empty()
                                                            ? QString()
                                                            : QStringLiteral(" · ") + QString::fromStdString(subs.front())));
        };
        text();
        QObject::connect(button, &QPushButton::toggled, button, [this, link, button, text](bool on) {
            picker.reset();
            if (on) {
                for (auto& [other, b] : referenceButtons) {
                    if (b != button && b->isChecked()) {
                        b->setChecked(false);
                    }
                }
                Gui::Selection().clearSelection();
                picker = std::make_unique<ReferencePicker>(feature, link, button, [this, button] {
                    button->setChecked(false);
                    apply();
                });
            }
            text();
        });
        referenceButtons.emplace_back(link, button);
        return button;
    }

    void showRow(QWidget* field, bool show)
    {
        field->setVisible(show);
        if (QWidget* label = form->labelForField(field)) {
            label->setVisible(show);
        }
    }

    /// Beim Tippen erst nach einer kurzen Pause rechnen: jeder Zwischenstand ("1", "12", "12.") kostete eine ganze
    /// Vorschau, bei Profilen mit mehreren Flächen fast eine Sekunde je Taste (ConceptKey). Ziehen am Pfeil, Auswahllisten
    /// und Häkchen rechnen sofort.
    void apply()
    {
        if (typing) {
            typingPause.start();
            return;
        }
        applyNow();
    }

    /// Kommt eine Änderung aus einem Tastendruck? Der Fokus hilft nicht: das Panel liegt in der 3D-Szene, Qt nennt den
    /// Viewer als Fokus. Die Feldänderung läuft synchron im Tastendruck, danach (nächste Runde) ist es vorbei.
    bool eventFilter(QObject* watched, QEvent* event) override
    {
        if (event->type() == QEvent::KeyPress && !typing) {
            typing = true;
            QTimer::singleShot(0, &typingPause, [this] { typing = false; });
        }
        return Gui::TaskView::TaskDialog::eventFilter(watched, event);
    }

    void applyNow()
    {
        typingPause.stop();
        if (extrude) {
            // Negativer Abstand dreht die Richtung um, wie in Fusion
            const double d = distance->value().getValue();
            extrude->Extent.setValue(extent->currentIndex());
            extrude->Distance.setValue(std::abs(d));
            extrude->Distance2.setValue(distance2->value().getValue());
            extrude->Reversed.setValue(flip->isChecked() != (d < 0));
            autoJoinCut();
            const int ext = extent->currentIndex();
            const bool byDistance = ext != Design::Extrude::ExtentToObject && ext != Design::Extrude::ExtentAll;
            showRow(distance, byDistance);
            showRow(distance2, ext == Design::Extrude::ExtentTwoSides);
            if (arrow) {
                arrow->setVisible(byDistance);  // ohne Abstand gibt es nichts zu ziehen
                arrow->setBase(arrowBase + arrowDir * float(extrude->StartOffset.getValue()));
            }
        }
        if (revolve) {
            revolve->Axis.setValue(axis->currentIndex());
            revolve->Angle.setValue(std::abs(distance->value().getValue()));
            revolve->Reversed.setValue(flip->isChecked() != (distance->value().getValue() < 0));
        }
        if (auto pull = freecad_cast<Design::PressPull*>(feature)) {
            pull->Distance.setValue(distance->value().getValue());
            pressThrough(pull);
        }
        else if (dressUp && distance) {
            dressUp->Size.setValue(distance->value().getValue());
        }
        if (shell) {
            shell->Outside.setValue(check->isChecked());
        }
        if (combine) {
            combine->Operation.setValue(simpleOp->currentIndex() + 1L);
            combine->KeepTools.setValue(check->isChecked());
            // ohne "Keep tools" verschwinden die Werkzeug-Bodies wie in Fusion, schon in der Vorschau (sonst verdeckt
            // das Werkzeug beim Cut das Ergebnis); Abbrechen nimmt das mit der Transaktion zurück
            for (auto tool : combine->ToolBodies.getValues()) {
                tool->Visibility.setValue(combine->KeepTools.getValue());
            }
        }
        if (move) {
            move->Translation.setValue(Base::Vector3d(moveX->value().getValue(), moveY->value().getValue(),
                                                      moveZ->value().getValue()));
            move->RotationAxis.setValue(axis->currentIndex());
            axis->setEnabled(!move->AxisReference.getValue());  // eine gewählte Achse ersetzt X/Y/Z
            move->Angle.setValue(distance->value().getValue());
        }
        if (mirror) {
            mirror->Plane.setValue(axis->currentIndex());
            axis->setEnabled(!mirror->PlaneReference.getValue());  // eine gewählte Ebene ersetzt XY/XZ/YZ
        }
        if (hole) {
            const int type = holeType->currentIndex();
            hole->HoleType.setValue(type);
            hole->Depth.setValue(distance2->value().getValue());
            hole->ThroughAll.setValue(check->isChecked());
            hole->Reversed.setValue(flip->isChecked());
            distance2->setEnabled(!check->isChecked());
            // Maße aus der Norm (ReadOnly) zeigen, eigene Maße übernehmen
            const std::pair<App::PropertyQuantity*, Gui::QuantitySpinBox*> sized[] = {
                {&hole->Diameter, distance}, {&hole->HeadDiameter, headDiameter},
                {&hole->HeadDepth, headDepth}, {&hole->CountersinkAngle, sinkAngle}};
            for (const auto& [prop, box] : sized) {
                const bool fromStandard = prop->testStatus(App::Property::ReadOnly);
                if (fromStandard) {
                    box->blockSignals(true);
                    box->setValue(prop->getQuantityValue());
                    box->blockSignals(false);
                }
                else {
                    prop->setValue(box->value().getValue());
                }
                box->setEnabled(!fromStandard);
            }
            showRow(headDiameter, type != 0);
            showRow(headDepth, type == 1);
            showRow(sinkAngle, type == 2);
        }
        if (pattern) {
            const bool rect = holeType->currentIndex() == 0, circular = holeType->currentIndex() == 1;
            pattern->Type.setValue(holeType->currentIndex());
            pattern->Direction1.setValue(dir1->currentIndex());
            pattern->Count1.setValue(count1->value());
            // Minus dreht die Richtung um (wie der Abstand beim Extrudieren)
            pattern->Spacing1.setValue(distance->value().getValue());
            pattern->Direction2.setValue(dir2->currentIndex());
            pattern->Count2.setValue(count2->value());
            pattern->Spacing2.setValue(distance2->value().getValue());
            pattern->Axis.setValue(axis->currentIndex());
            pattern->Angle.setValue(sinkAngle->value().getValue());
            pattern->Operation.setValue(simpleOp->currentIndex() + 1L);
            for (QWidget* w : std::initializer_list<QWidget*> {dir1, dir2, count2, distance2}) {
                showRow(w, rect);
            }
            showRow(distance, !circular);  // Abstand: rechteckig und entlang Pfad
            showRow(axis, circular);
            showRow(sinkAngle, circular);
            dir1->setEnabled(!pattern->Direction1Reference.getValue());
            dir2->setEnabled(!pattern->Direction2Reference.getValue());
            axis->setEnabled(!pattern->AxisReference.getValue());
            showRow(simpleOp, pattern->SourceBodies.getSize() == 0);  // Körper-Muster: neue Bodies, keine Operation
        }
        for (const auto& [prop, field] : paramRows) {
            showRow(field, !prop->testStatus(App::Property::Hidden));
            field->setEnabled(!prop->testStatus(App::Property::ReadOnly));
        }
        // Nur ein Bezug, ohne den das Feature nicht geht (Pfad des Musters, "To Object"), wartet von selbst auf einen
        // Klick. Die freien "...Reference" ersetzen nur X/Y/Z: würden sie warten, setzte der nächste Klick in die Ansicht
        // still einen Bezug
        bool started = picker != nullptr;  // höchstens einer wartet von selbst
        for (auto& [link, button] : referenceButtons) {
            if (!link->testStatus(App::Property::Hidden) && !link->getValue()
                && !std::string_view(link->getName()).ends_with("Reference")
                && !button->property("autoStarted").toBool()) {
                button->setProperty("autoStarted", true);  // nur einmal von selbst, nicht nach jedem Abbrechen
                if (!started) {
                    started = true;
                    QTimer::singleShot(0, button, [button] { button->setChecked(true); });
                }
            }
        }
        if (generic && taskBox) {  // Titel folgt z. B. dem Grundkörper-Typ
            taskBox->setHeaderText(featureTitle(feature));
        }
        if (body) {
            const bool showBody = feature->op() != Design::Feature::Op::NewBody;
            body->setVisible(showBody);
            bodyLabel->setVisible(showBody);
        }

        {
            // Live-Vorschau bei jedem Tastendruck: ein Zwischenstand ("0.00 mm" beim Tippen von 10 auf 2) meldet sonst
            // einen Fehler unter dem ViewCube, der stehen bleibt, obwohl der Wert gleich wieder stimmt. Den Fehler zeigt
            // das Panel selbst (status), beim OK fragt es nach
            Base::ObjectStatusLocker<App::Document::Status, App::Document> quiet(App::Document::IgnoreErrorOnRecompute,
                                                                                 feature->getDocument());
            feature->getDocument()->recompute();
        }
        // Werte, die das Feature selbst setzt (Spiel der Passung, Länge nach Norm, Spiel aus den Einstellungen)
        auto thread = freecad_cast<Design::Thread*>(feature);
        for (const auto& [prop, field] : paramRows) {
            if (auto text = freecad_cast<App::PropertyString*>(prop); text && qobject_cast<QLabel*>(field)) {
                static_cast<QLabel*>(field)->setText(QString::fromUtf8(text->getValue()));
            }
            // Auswahllisten, die vom Rest abhängen (Größen einer Norm), nachladen; "Auto" nennt die gewählte Größe
            auto e = freecad_cast<App::PropertyEnumeration*>(prop);
            if (auto combo = qobject_cast<QComboBox*>(field); e && combo) {
                QStringList items;
                for (const auto& item : e->getEnumVector()) {
                    items << (item == "Auto" && thread && *thread->AutoSize.getValue()
                                  ? T("Auto (%1)").arg(QString::fromUtf8(thread->AutoSize.getValue()))
                                  : T(item.c_str()));
                }
                QStringList shown;
                for (int i = 0; i < combo->count(); ++i) {
                    shown << combo->itemText(i);
                }
                const QSignalBlocker block(combo);
                if (items != shown) {
                    combo->clear();
                    combo->addItems(items);
                }
                combo->setCurrentIndex(e->getValue());
            }
            auto q = freecad_cast<App::PropertyQuantity*>(prop);
            auto box = qobject_cast<Gui::QuantitySpinBox*>(field);
            if (q && box && !box->hasFocus() && std::abs(box->rawValue() - shownValue(q)) > 1e-9) {
                const QSignalBlocker block(box);
                box->setValue(shownValue(q));
            }
        }
        status->setText(feature->isError() ? T(feature->getStatusString()) : QString());
        showFixes();
    }

    /// Vorschläge des Features als Knöpfe; ein Klick setzt den Wert im Feature und im Feld des Dialogs
    void showFixes()
    {
        while (QLayoutItem* item = fixLayout->takeAt(0)) {
            delete item->widget();
            delete item;
        }
        for (const auto& entry : feature->Fixes.getValues()) {
            const QStringList parts = QString::fromStdString(entry).split(QLatin1Char('\t'));
            if (parts.size() != 3) {
                continue;
            }
            auto button = new QPushButton(Gui::Shell::fixText(parts[0]));
            button->setAutoDefault(false);
            const std::string prop = parts[1].toStdString();
            const double value = parts[2].toDouble();
            QObject::connect(button, &QPushButton::clicked, fixBox, [this, prop, value] {
                QTimer::singleShot(0, fixBox, [this, prop, value] { applyFix(prop, value); });
            });
            fixLayout->addWidget(button);
        }
        fixBox->setVisible(fixLayout->count() > 0);
    }

    void applyFix(const std::string& prop, double value)
    {
        if (prop == "Size" && distance) {  // Radius, Abstand, Dicke stehen im ersten Maßfeld
            distance->setValue(Base::Quantity(value, Base::Unit::Length));
        }
        else if (prop == "Axis" && axis) {
            axis->setCurrentIndex(int(value));
        }
        else if (auto p = feature->getPropertyByName(prop.c_str())) {
            if (auto e = freecad_cast<App::PropertyEnumeration*>(p)) {
                e->setValue(long(value));
            }
            else if (auto q = freecad_cast<App::PropertyFloat*>(p)) {
                q->setValue(value);
            }
            else if (auto b = freecad_cast<App::PropertyBool*>(p)) {
                b->setValue(value != 0);
            }
        }
        apply();
    }

    Design::Feature* feature;
    bool generic;
    std::vector<std::pair<App::Property*, QWidget*>> paramRows;

    /// Wert im Feld: beim Nennmaß einer Passung steht 0 für "Durchmesser der Bohrung"; gezeigt wird das benutzte
    /// Nennmaß statt "0.00 mm". Gespeichert wird erst, was der Benutzer selbst eintippt.
    double shownValue(const App::PropertyQuantity* q) const
    {
        auto fit = freecad_cast<Design::Fitting*>(feature);
        return fit && q == &fit->Nominal && q->getValue() == 0 ? fit->UsedNominal.getValue() : q->getValue();
    }
    std::vector<std::pair<App::PropertyLinkSub*, QPushButton*>> referenceButtons;
    std::unique_ptr<ReferencePicker> picker;
    std::unique_ptr<EdgePicker> edgePicker;
    std::unique_ptr<ProfilePicker> profilePicker;
    Design::Extrude* extrude;
    Design::Revolve* revolve;
    Design::DressUp* dressUp;
    Design::Shell* shell;
    Design::Combine* combine;
    Design::Move* move;
    Design::Mirror* mirror;
    Design::Pattern* pattern;
    Design::Hole* hole;
    bool create;
    QTimer typingPause;  ///< Tippen: Vorschau erst nach dieser Pause (apply)
    bool typing = false;  ///< gerade läuft ein Tastendruck (eventFilter)
    bool operationChosen = false;
    Design::Body* faceBody = nullptr;  ///< Körper, auf dessen Fläche die Skizze liegt (beim Anlegen)  ///< Operation von Hand gewählt: autoJoinCut schaltet nicht mehr um
    Design::Body* newBody = nullptr;
    App::Part* newComponent = nullptr;
    QFormLayout* form = nullptr;
    Gui::TaskView::TaskBox* taskBox = nullptr;
    QComboBox* extent = nullptr;
    SbVec3f arrowBase, arrowDir;  ///< Fußpunkt und Richtung des Ziehpfeils ohne Startversatz
    QComboBox* axis = nullptr;
    Gui::QuantitySpinBox* distance = nullptr;
    Gui::QuantitySpinBox* distance2 = nullptr;
    QCheckBox* flip = nullptr;
    QCheckBox* check = nullptr;
    QComboBox* simpleOp = nullptr;
    QComboBox* holeType = nullptr;
    QComboBox* dir1 = nullptr;
    QComboBox* dir2 = nullptr;
    QSpinBox* count1 = nullptr;
    QSpinBox* count2 = nullptr;
    Gui::QuantitySpinBox* headDiameter = nullptr;
    Gui::QuantitySpinBox* headDepth = nullptr;
    Gui::QuantitySpinBox* sinkAngle = nullptr;
    Gui::QuantitySpinBox* moveX = nullptr;
    Gui::QuantitySpinBox* moveY = nullptr;
    Gui::QuantitySpinBox* moveZ = nullptr;
    QComboBox* operation = nullptr;
    QComboBox* body = nullptr;
    QLabel* bodyLabel = nullptr;
    QLabel* status = nullptr;
    QPointer<QPlainTextEdit> codeEdit;
    QWidget* fixBox = nullptr;
    QVBoxLayout* fixLayout = nullptr;
    DragArrow* arrow = nullptr;
};

}  // namespace

PROPERTY_SOURCE(DesignGui::ViewProviderFeature, PartGui::ViewProviderPartExt)

ViewProviderFeature::ViewProviderFeature()
{
    ShowInTree.setValue(false);
}

void ViewProviderFeature::attach(App::DocumentObject* obj)
{
    ViewProviderPartExt::attach(obj);
    Visibility.setValue(false);  // das Ergebnis zeigt der Body
}

QIcon ViewProviderFeature::getIcon() const
{
    const App::DocumentObject* obj = getObject();
    const char* icon = "PartDesign_Pad";
    if (obj->isDerivedFrom<Design::Revolve>()) {
        icon = "PartDesign_Revolution";
    }
    else if (obj->isDerivedFrom<Design::Fillet>()) {
        icon = "PartDesign_Fillet";
    }
    else if (obj->isDerivedFrom<Design::Chamfer>()) {
        icon = "PartDesign_Chamfer";
    }
    else if (obj->isDerivedFrom<Design::Shell>()) {
        icon = "PartDesign_Thickness";
    }
    else if (obj->isDerivedFrom<Design::Combine>()) {
        icon = "Part_Fuse";
    }
    else if (obj->isDerivedFrom<Design::Move>()) {
        icon = "Std_TransformManip";
    }
    else if (obj->isDerivedFrom<Design::Mirror>()) {
        icon = "PartDesign_Mirrored";
    }
    else if (obj->isDerivedFrom<Design::Slices>()) {
        icon = "Part_Slice";
    }
    else if (obj->isDerivedFrom<Design::DrainHoles>()) {
        icon = "PartDesign_Hole";
    }
    else if (obj->isDerivedFrom<Design::Pattern>()) {
        icon = static_cast<const Design::Pattern*>(obj)->Type.getValue() ? "PartDesign_PolarPattern"
                                                                          : "PartDesign_LinearPattern";
    }
    else if (obj->isDerivedFrom<Design::Hole>()) {
        icon = "PartDesign_Hole";
    }
    else if (obj->isDerivedFrom<Design::PressPull>()) {
        icon = "Part_Extrude";
    }
    else if (obj->isDerivedFrom<Design::Import>()) {
        icon = "document-open";
    }
    return Gui::BitmapFactory().pixmap(icon);
}

bool ViewProviderFeature::doubleClicked()
{
    return Gui::Application::Instance->getDocument(getObject()->getDocument())->setEdit(this);
}

bool ViewProviderFeature::setEdit(int)
{
    auto feature = freecad_cast<Design::Feature*>(getObject());
    if (!feature || feature->isDerivedFrom<Design::Import>() || feature->isDerivedFrom<Design::Split>()
        || feature->isDerivedFrom<Design::ReplaceFace>() || feature->isDerivedFrom<Design::SplitFace>()
        || Gui::Control().activeDialog()) {
        return false;  // eingefügte Geometrie und Split haben keine Einstellungen
    }
    App::Document* doc = feature->getDocument();
    if (!doc->hasPendingTransaction()) {
        doc->openTransaction("Edit " + featureTitle(feature).toStdString());
    }
    Gui::Control().showDialog(new TaskFeature(feature, createMode, defaultTarget));
    createMode = false;
    defaultTarget = nullptr;
    return true;
}

void ViewProviderFeature::unsetEdit(int)
{
    Gui::Control().closeDialog();
}

App::DocumentObject* DesignGui::parameters(App::Document* doc, bool create)
{
    App::DocumentObject* set = Design::parameterSet(doc, create);
    // wie in Fusion nur über "Change Parameters" erreichbar, nicht im Browser
    if (auto vp = set ? freecad_cast<Gui::ViewProviderDocumentObject*>(Gui::Application::Instance->getViewProvider(set))
                      : nullptr) {
        vp->ShowInTree.setValue(false);
    }
    return set;
}

namespace
{
/// Bezeichner im Text, die Parameter sind, ersetzen (nicht nach einem Punkt, also keine Objekt.Eigenschaft-Pfade)
}  // namespace

std::string DesignGui::parameterExpression(App::Document* doc, const std::string& text)
{
    return Design::toParameterExpression(doc, text);
}

std::string DesignGui::displayExpression(App::Document* doc, const std::string& text)
{
    return Design::fromParameterExpression(doc, text);
}

// ---------------------------------------------------------------------------------------------

namespace
{
/// Joint-Dialog: Typ, Winkel (Revolute/Cylindrical), Abstand (Slider/Cylindrical), Flip; wirkt sofort
class TaskJoint: public Gui::TaskView::TaskDialog
{
public:
    TaskJoint(Design::Joint* joint, bool create)
        : joint(joint)
        , create(create)
    {
        auto w = new QWidget;
        w->setWindowTitle(T("Joint"));
        form = new QFormLayout(w);
        form->setLabelAlignment(Qt::AlignRight);
        type = new QComboBox;
        for (const auto& item : joint->Type.getEnumVector()) {
            type->addItem(T(item.c_str()));
        }
        type->setCurrentIndex(joint->Type.getValue());
        form->addRow(T("Type"), type);
        QObject::connect(type, &QComboBox::currentIndexChanged, [this] { apply(); });
        // Werte des Gelenks: Felder sind sichtbar, wenn der Typ sie braucht (Joint::onChanged setzt Hidden)
        const std::pair<App::PropertyQuantity*, const char*> fields[] = {
            {&joint->Angle, "Angle"},        {&joint->Offset, "Offset"},        {&joint->Offset2, "Offset 2"},
            {&joint->Angle2, "Tilt"},       {&joint->Angle3, "Roll"},          {&joint->AngleMin, "Angle min"},
            {&joint->AngleMax, "Angle max"}, {&joint->OffsetMin, "Offset min"}, {&joint->OffsetMax, "Offset max"}};
        for (const auto& [prop, label] : fields) {
            auto box = quantityBox(prop->getUnit(), prop->getValue());
            form->addRow(T(label), box);
            boxes.emplace_back(prop, box);
            if (prop == &joint->Offset2) {  // Grenzen nach den Werten, mit ihrem Haken davor
                limited = new QCheckBox(T("Keep angle and distance within limits"));
                limited->setChecked(joint->Limited.getValue());
                QObject::connect(limited, &QCheckBox::toggled, [this] { apply(); });
            }
            QObject::connect(box, qOverload<double>(&Gui::QuantitySpinBox::valueChanged), [this] { apply(); });
        }
        form->insertRow(form->rowCount() - 4, QString(), limited);
        flip = new QCheckBox(T("Flip"));
        flip->setChecked(joint->Flip.getValue());
        form->addRow(QString(), flip);
        QObject::connect(flip, &QCheckBox::toggled, [this] { apply(); });
        // Bewegen: zwischen den Grenzen hin und her (ohne Grenzen eine Umdrehung bzw. 0 bis 20 mm)
        animate = new QPushButton(T("Animate"));
        animate->setCheckable(true);
        animate->setAutoDefault(false);
        collide = new QCheckBox(T("Show collisions"));
        form->addRow(QString(), animate);
        form->addRow(QString(), collide);
        QObject::connect(collide, &QCheckBox::toggled, [this] { recompute(); });  // gleich prüfen, nicht erst beim Bewegen
        timer = new QTimer(w);
        timer->setInterval(40);
        QObject::connect(timer, &QTimer::timeout, [this] { step(); });
        QObject::connect(animate, &QPushButton::toggled, [this](bool on) {
            on ? timer->start() : timer->stop();
            animate->setText(on ? T("Stop") : T("Animate"));
        });
        status = new QLabel;
        status->setWordWrap(true);
        status->setStyleSheet(QStringLiteral("color: %1;").arg(Gui::Shell::theme().red.name()));
        form->addRow(status);
        addTaskBox(w, false);
        apply();
    }
    QDialogButtonBox::StandardButtons getStandardButtons() const override
    {
        return QDialogButtonBox::Ok | QDialogButtonBox::Cancel;
    }
    bool accept() override
    {
        timer->stop();
        App::Document* doc = joint->getDocument();
        doc->commitTransaction();
        Gui::Application::Instance->getDocument(doc)->resetEdit();
        return true;
    }
    bool reject() override
    {
        timer->stop();
        App::Document* doc = joint->getDocument();
        doc->abortTransaction();  // vor resetEdit, das die Transaktion abschlösse
        Gui::Application::Instance->getDocument(doc)->resetEdit();
        doc->recompute();
        return true;
    }

private:
    void showRow(QWidget* field, bool show)
    {
        field->setVisible(show);
        if (QWidget* label = form->labelForField(field)) {
            label->setVisible(show);
        }
    }
    void apply()
    {
        joint->Type.setValue(type->currentIndex());
        joint->Limited.setValue(limited->isChecked());
        joint->Flip.setValue(flip->isChecked());
        for (const auto& [prop, box] : boxes) {
            prop->setValue(box->value().getValue());
        }
        const bool turns = joint->turns(), slides = joint->slides(), rigid = joint->Type.getValue() == Design::Joint::Rigid;
        for (const auto& [prop, box] : boxes) {
            bool show = !prop->testStatus(App::Property::Hidden);
            if (prop == &joint->Angle) {
                show = turns || rigid;  // Rigid: beide Werte als feste Lage
            }
            else if (prop == &joint->Offset) {
                show = slides || rigid || joint->Type.getValue() == Design::Joint::Revolute;  // Versatz entlang der Achse
            }
            showRow(box, show);
        }
        limited->setVisible(!rigid);
        animate->setVisible(!rigid);
        collide->setVisible(!rigid);
        recompute();
    }
    void recompute()
    {
        // Live-Vorschau: Fehler zeigt das Panel selbst, keine Meldung unter dem ViewCube für jeden Zwischenstand
        Base::ObjectStatusLocker<App::Document::Status, App::Document> quiet(App::Document::IgnoreErrorOnRecompute,
                                                                             joint->getDocument());
        // F1: dreht das Gelenk ein Zahnrad, nimmt es seine Kette mit (DesignGears.follow)
        const auto gears = [this](const char* code) {
            try {
                Base::PyGILStateLocker lock;
                Base::Interpreter().runString((std::string("import DesignGears as G, FreeCAD as App\n_d = App.getDocument('")
                                               + joint->getDocument()->getName() + "')\n" + code).c_str());
            }
            catch (const Base::Exception& e) {
                Base::Console().log("Gears: %s\n", e.what());
            }
        };
        gears("_mycad_teeth = G.teeth(_d)");
        joint->getDocument()->recompute();
        gears("G.follow(_d, _mycad_teeth)");
        QString text = joint->isError() ? T(joint->getStatusString()) : QString();
        if (collide->isChecked() && !joint->isError()) {
            if (auto moving = freecad_cast<App::Part*>(joint->Moving.getValue())) {
                const auto hits = Design::collisions(moving);
                if (!hits.empty()) {  // Farbe nie allein (C-5): als Text mit den Namen
                    text = T("Collision: %1 touches %2")
                               .arg(QString::fromUtf8(hits.front().first->Label.getValue()),
                                    QString::fromUtf8(hits.front().second->Label.getValue()));
                }
            }
        }
        status->setText(text);
    }
    /// ein Schritt der Animation: Winkel (bzw. Weg) zwischen Grenzen hin und her
    void step()
    {
        const bool turns = joint->turns();
        App::PropertyQuantity& value = turns ? static_cast<App::PropertyQuantity&>(joint->Angle) : joint->Offset;
        double lo = turns ? -180 : 0, hi = turns ? 180 : 20;
        if (joint->Limited.getValue()) {
            lo = turns ? joint->AngleMin.getValue() : joint->OffsetMin.getValue();
            hi = turns ? joint->AngleMax.getValue() : joint->OffsetMax.getValue();
        }
        const double stepSize = (turns ? 3.0 : 0.5) * direction;
        double v = value.getValue() + stepSize;
        if (v > hi || v < lo) {
            direction = -direction;
            v = std::clamp(v, std::min(lo, hi), std::max(lo, hi));
        }
        value.setValue(v);
        for (const auto& [prop, box] : boxes) {
            if (prop == &value) {
                box->blockSignals(true);
                box->setValue(Base::Quantity(v, prop->getUnit()));
                box->blockSignals(false);
            }
        }
        recompute();
    }
    Design::Joint* joint;
    bool create;
    QFormLayout* form;
    QComboBox* type;
    std::vector<std::pair<App::PropertyQuantity*, Gui::QuantitySpinBox*>> boxes;
    QCheckBox* limited = nullptr;
    QCheckBox* flip;
    QPushButton* animate;
    QCheckBox* collide;
    QTimer* timer;
    QLabel* status;
    double direction = 1;
};
}  // namespace

PROPERTY_SOURCE(DesignGui::ViewProviderNote, Gui::ViewProviderDocumentObject)

QIcon ViewProviderNote::getIcon() const
{
    return QIcon(Gui::BitmapFactory().pixmapFromSvg(":/mycad/icons/Design_Note.svg", QSize(32, 32)));
}

bool ViewProviderNote::doubleClicked()
{
    getObject()->Visibility.setValue(true);
    return true;
}

PROPERTY_SOURCE(DesignGui::ViewProviderJoint, Gui::ViewProviderDocumentObject)

QIcon ViewProviderJoint::getIcon() const
{
    return QIcon(Gui::BitmapFactory().pixmapFromSvg(":/mycad/icons/Design_Joint.svg", QSize(32, 32)));
}

bool ViewProviderJoint::doubleClicked()
{
    return Gui::Application::Instance->getDocument(getObject()->getDocument())->setEdit(this);
}

bool ViewProviderJoint::setEdit(int)
{
    auto joint = freecad_cast<Design::Joint*>(getObject());
    if (!joint || Gui::Control().activeDialog()) {
        return false;
    }
    App::Document* doc = joint->getDocument();
    if (!doc->hasPendingTransaction()) {
        doc->openTransaction("Edit Joint");
    }
    Gui::Control().showDialog(new TaskJoint(joint, createMode));
    createMode = false;
    return true;
}

void ViewProviderJoint::unsetEdit(int)
{
    Gui::Control().closeDialog();
}

// --- Idee 2: Fläche antippen, Zahl ändern ------------------------------------------------------------------------

namespace
{
/// Enter im Feld: übernehmen (Fokus weg übernimmt bewusst nicht); Esc: escape
class EnterFilter: public QObject
{
public:
    using QObject::QObject;
    std::function<void()> enter, escape;

protected:
    bool eventFilter(QObject*, QEvent* event) override
    {
        if (event->type() == QEvent::KeyPress) {
            const int key = static_cast<QKeyEvent*>(event)->key();
            if (key == Qt::Key_Return || key == Qt::Key_Enter) {
                enter();
                return true;
            }
            if (key == Qt::Key_Escape && escape) {
                escape();
                return true;
            }
        }
        return false;
    }
};

/// Glas-Karte neben der doppelt angeklickten Fläche: je treibendem Maß ein Feld. Enter rechnet neu (eine Transaktion,
/// Strg+Z nimmt sie zurück), Esc schließt die Karte und lässt den Wert stehen. Hängt ein Maß an einem Parameter, ändert sich der Parameter.
/// Ein einfacher Klick wählt nur; jede andere Auswahl schließt die Karte.
class FaceDimensions: public QObject, public Gui::SelectionObserver
{
public:
    FaceDimensions()
    {
        qApp->installEventFilter(this);
        // Strg+Z/Strg+Y: die offene Karte zeigt die zurückgeholten Werte (Fläche kann neu heißen)
        for (auto* signal : {&App::GetApplication().signalUndo, &App::GetApplication().signalRedo}) {
            signal->connect([this] {
                QTimer::singleShot(0, this, [this] {
                    if (!shown.empty()) {
                        refresh();
                    }
                });
            });
        }
    }

protected:
    /// Doppelklick ins 3D-Fenster (nicht auf eine Glas-Karte darin): der erste Klick hat die Fläche gewählt
    bool eventFilter(QObject* obj, QEvent* event) override
    {
        if (event->type() != QEvent::MouseButtonDblClick
            || static_cast<QMouseEvent*>(event)->button() != Qt::LeftButton) {
            return false;
        }
        auto vp = qobject_cast<QWidget*>(obj);
        auto view = vp ? dynamic_cast<Gui::View3DInventorViewer*>(vp->parentWidget()) : nullptr;
        if (view && view->viewport() == vp && !view->itemAt(static_cast<QMouseEvent*>(event)->position().toPoint())) {
            QTimer::singleShot(0, [this] { refresh(); });
        }
        return false;
    }

private:
    void onSelectionChanged(const Gui::SelectionChanges& msg) override
    {
        if (msg.Type == Gui::SelectionChanges::AddSelection || msg.Type == Gui::SelectionChanges::RmvSelection
            || msg.Type == Gui::SelectionChanges::ClrSelection || msg.Type == Gui::SelectionChanges::SetSelection) {
            QTimer::singleShot(0, [this] {
                if (shown != selectedFace()) {
                    hide();
                }
            });
        }
    }

    void hide()
    {
        follow.stop();
        shown.clear();
        if (panel) {
            panel->hide();
        }
    }

    /// "Objekt.FaceN", wenn genau eine Fläche gewählt ist
    static std::string selectedFace()
    {
        const auto sel = Gui::Selection().getSelectionEx();
        if (sel.size() != 1 || sel.front().getSubNames().size() != 1) {
            return {};
        }
        return std::string(sel.front().getFeatName()) + "." + sel.front().getSubNames().front();
    }

    /// genau eine Körperfläche gewählt, kein Werkzeug offen: Maße zeigen
    void refresh()
    {
        hide();
        const auto sel = Gui::Selection().getSelectionEx();
        if (sel.size() != 1 || sel.front().getSubNames().size() != 1 || Gui::Control().activeDialog()) {
            return;
        }
        auto body = freecad_cast<Design::Body*>(const_cast<App::DocumentObject*>(sel.front().getObject()));
        const std::string face = sel.front().getSubNames().front();
        auto gdoc = body ? Gui::Application::Instance->getDocument(body->getDocument()) : nullptr;
        if (!body || face.rfind("Face", 0) != 0 || !gdoc || gdoc->getInEdit()) {
            return;
        }
        dims = Design::drivingDimensions(body, face);
        viewer = activeViewer(body->getDocument());
        if (dims.empty() || !viewer) {
            return;
        }
        build();
        place();
        panel->show();
        // In der Szene bekommt die Karte Schrift und Stil der Szene (nachgereichte Ereignisse): erst danach stimmt ihre
        // Größe; ohne das erschien sie ein Bild lang zu klein (194 × 50 statt 211 × 53) und wuchs dann
        QCoreApplication::sendPostedEvents(content);
        for (QWidget* w : content->findChildren<QWidget*>()) {
            QCoreApplication::sendPostedEvents(w);
        }
        content->adjustSize();
        place();
        follow.start(viewer);
        shown = selectedFace();
    }

    void build()
    {
        if (!panel) {
            content = new QWidget;
            content->setObjectName(QStringLiteral("FaceDimensions"));
            form = new QFormLayout(content);
            form->setContentsMargins(12, 10, 12, 10);
            form->setLabelAlignment(Qt::AlignRight);
            panel = new Gui::Shell::GlassPanel(content, Gui::Shell::Token::RadiusPanel, true);
            panel->setZValue(9);
        }
        if (panel->scene() != viewer->scene()) {
            viewer->scene()->addItem(panel);
        }
        while (form->rowCount() > 0) {
            form->removeRow(0);
        }
        error = new QLabel;
        error->setWordWrap(true);
        error->setStyleSheet(QStringLiteral("color: %1;").arg(Gui::Shell::theme().red.name()));
        for (size_t i = 0; i < dims.size(); ++i) {
            const auto& d = dims[i];
            auto box = quantityBox(d.angle ? Base::Unit::Angle : Base::Unit::Length, d.value);
            box->setAccessibleName(T(d.label.c_str()));
            box->setMinimumWidth(110);
            if (!d.expression.empty()) {  // Formel oder Parameter sichtbar machen
                box->setToolTip(QStringLiteral("= ") + QString::fromStdString(d.expression));
            }
            const App::DocumentObjectT owner(d.owner);
            const std::string path = d.path;
            auto commit = [this, box, owner, path] {
                auto o = owner.getObject();
                if (!o) {
                    return;
                }
                App::Document* doc = o->getDocument();
                std::string message;
                doc->openTransaction("Change Dimension");
                if (Design::setDrivingDimension(o, path, box->value().getValue(), message)) {
                    doc->commitTransaction();
                    QTimer::singleShot(0, [this] { refresh(); });  // neue Werte, Fläche kann neu heißen
                }
                else {
                    doc->abortTransaction();
                    doc->recompute();  // der Abbruch holt den alten Wert zurück, der Fehler des Schritts bliebe sonst stehen
                    error->setText(T(message.c_str()));
                    error->show();
                }
            };
            auto enter = new EnterFilter(box);  // nur Enter übernimmt; Verlassen des Felds ändert nichts
            enter->enter = commit;
            enter->escape = [this] { hide(); };
            box->installEventFilter(enter);
            form->addRow(T(d.label.c_str()), box);
        }
        form->addRow(error);
        error->hide();
        content->adjustSize();
    }

    /// neben der Flächenmitte, im Fenster gehalten
    void place()
    {
        if (!panel || !viewer || dims.empty()) {
            return;
        }
        const Base::Vector3d& a = dims.front().anchor;
        const QPoint p = viewer->toQPoint(viewer->getPointOnViewport(SbVec3f(float(a.x), float(a.y), float(a.z))));
        const QSizeF s = content->sizeHint();
        const QRectF view = viewer->scene()->sceneRect();
        const qreal x = std::clamp<qreal>(p.x() + 24, view.left() + 12, view.right() - s.width() - 12);
        const qreal y = std::clamp<qreal>(p.y() - s.height() / 2, view.top() + 80, view.bottom() - s.height() - 80);
        panel->setGeometry(QRectF(x, y, s.width(), s.height()));
    }

    std::vector<Design::DrivingDimension> dims;
    QPointer<Gui::View3DInventorViewer> viewer;
    QPointer<Gui::Shell::GlassPanel> panel;  // stirbt mit der Szene eines geschlossenen Designs
    QWidget* content = nullptr;
    QFormLayout* form = nullptr;
    QLabel* error = nullptr;
    CameraFollow follow {[this] { place(); }};
    std::string shown;  ///< Fläche, zu der die Karte offen ist
};
}  // namespace

DesignGui::CameraFollow::CameraFollow(std::function<void()> moved)
    : moved(std::move(moved))
    , sensor(std::make_unique<SoNodeSensor>([](void* data, SoSensor*) { static_cast<CameraFollow*>(data)->moved(); }, this))
{}

DesignGui::CameraFollow::~CameraFollow()
{
    stop();
}

void DesignGui::CameraFollow::start(Gui::View3DInventorViewer* v)
{
    stop();
    viewer = v;
    if (!viewer) {
        return;
    }
    if (SoCamera* camera = viewer->getCamera()) {
        sensor->attach(camera);
    }
    swapped = QObject::connect(viewer, &Gui::View3DInventorViewer::cameraChanged, this, [this] {
        sensor->detach();
        if (viewer && viewer->getCamera()) {
            sensor->attach(viewer->getCamera());
        }
        moved();
    });
    gone = QObject::connect(viewer, &QObject::destroyed, this, [this] {
        sensor->detach();
        viewer = nullptr;
    });
    viewer->viewport()->installEventFilter(this);
}

void DesignGui::CameraFollow::stop()
{
    sensor->detach();  // darf aus moved() heraus aufgerufen werden: der Sensor selbst bleibt
    QObject::disconnect(swapped);
    QObject::disconnect(gone);
    if (viewer) {
        viewer->viewport()->removeEventFilter(this);
    }
    viewer = nullptr;
}

bool DesignGui::CameraFollow::eventFilter(QObject*, QEvent* event)
{
    if (event->type() == QEvent::Resize) {
        QTimer::singleShot(0, this, [this] {
            if (viewer) {
                moved();
            }
        });
    }
    return false;
}

void DesignGui::startFaceDimensions()
{
    static FaceDimensions observer;
}
