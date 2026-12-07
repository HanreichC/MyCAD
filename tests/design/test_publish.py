# SPDX-License-Identifier: LGPL-2.1-or-later
"""D16 Veröffentlichen-Paket: je Teil ein 3MF in Druckrichtung, Montage aus den Gelenken, Explosionsrichtung,
Beschreibung mit Teilen und Normteilen, je Spalte einer Konfiguration ein Ordner, alles noch einmal als ZIP. Die
Bilder prüft tests/gui/test_publish_ui.py (sie brauchen die Oberfläche)"""
import os
import re
import tempfile
import zipfile

import DesignPublish as P
from design import *
from test_joints import component_with_box, face, joint
from test_note_params import note


def height(path):
    """Höhe (z) des Modells in einer 3MF-Datei"""
    with zipfile.ZipFile(path) as z:
        model = z.read("3D/3dmodel.model").decode()
    zs = [float(v) for v in re.findall(r' z="([-0-9.e]+)"', model)]
    return max(zs) - min(zs)


class Publish(DesignTest):
    def lid_on_box(self):
        _, a = box(self.doc, 40, 30, 10)
        a.Label = "Box"
        lid, b = component_with_box(self.doc, 40, 30, 2, "Lid")
        joint(self.doc, lid, b, face(b, lambda c: abs(c.z) < 1e-6), a, face(a, lambda c: abs(c.z - 10) < 1e-6),
              Type="Rigid")
        return a, lid, b

    def out(self):
        return os.path.join(tempfile.mkdtemp(), "package")

    def readme(self, r):
        with open(os.path.join(r["folder"], "README.md"), encoding="utf-8") as f:
            return f.read()

    def test_one_3mf_per_part_in_print_direction(self):
        self.lid_on_box()
        Design.setPrintUp(self.doc, V(1, 0, 0))  # auf der Seite gedruckt: die 40 mm stehen hoch
        r = P.publish(self.doc, self.out(), de=False, images=False)
        self.assertEqual(r["parts"], 2)
        files = sorted(os.listdir(r["folder"]))
        self.assertEqual(files, ["Box.3mf", "LidBody.3mf", "README.md"])
        self.assertAlmostEqual(height(os.path.join(r["folder"], "Box.3mf")), 40, places=3)
        self.assertAlmostEqual(height(os.path.join(r["folder"], "LidBody.3mf")), 40, places=3)
        with zipfile.ZipFile(r["zip"]) as z:
            self.assertEqual(sorted(z.namelist()), files)

    def test_assembly_follows_the_joints(self):
        _, lid, _ = self.lid_on_box()
        steps = P.assembly_steps(self.doc)
        self.assertEqual([c for c, _ in steps], [Design.root(self.doc), lid])
        self.assertEqual(steps[1][1].Type, "Rigid")
        offsets = P.explode(self.doc, steps)
        self.assertEqual(offsets[steps[0][0]].Length, 0)  # das Unterteil bleibt stehen
        diagonal = (40 ** 2 + 30 ** 2 + 12 ** 2) ** 0.5
        self.assertTrue(offsets[lid].isEqual(V(0, 0, 0.6 * diagonal), 1e-6))  # der Deckel fliegt nach oben
        r = P.publish(self.doc, self.out(), de=False, images=False)
        self.assertIn("## Assembly\n\n1. Lid (Rigid)\n", self.readme(r))

    def test_description_lists_parts_and_hardware(self):
        _, low = box(self.doc, 20, 20, 10, at=(-10, -10))
        sk = sketch(self.doc, rect(-10, -10, 10, 10), App.Placement(V(0, 0, 10), App.Rotation()))
        _, up = extrude(self.doc, sk, 5)
        f = Design.fastenerAt(up, V(0, 0, 15), V(0, 0, -1))
        f.Size = "M4"
        self.doc.recompute()
        r = P.publish(self.doc, self.out(), de=True, images=False)
        self.assertEqual(r["parts"], 2)  # die Schraube kauft man
        text = self.readme(r)
        self.assertIn("## Normteile\n\n- 1 × ISO 4762 M4 × 8\n", text)
        self.assertEqual(len([line for line in text.splitlines() if line.startswith("| ") and ".3mf" in line]), 2)
        self.assertIn("Zusammen etwa", text)
        self.assertNotIn("## Montage", text)  # eine Komponente: nichts zu montieren

    def test_each_configuration_column_gets_a_folder(self):
        n = note(self.doc, "Größe: S | L\nBreite = 20 mm | 40 mm")
        before = n.Text
        sk = sketch(self.doc, rect(0, 0, 10, 10))
        f, _ = extrude(self.doc, sk, 1)
        f.setExpression("Distance", "Parameters.Breite")
        self.doc.recompute()
        r = P.publish(self.doc, self.out(), de=False, images=False)
        self.assertEqual(r["configurations"], 1)
        folders = sorted(d for d in os.listdir(r["folder"]) if os.path.isdir(os.path.join(r["folder"], d)))
        self.assertEqual(folders, ["Größe L", "Größe S"])
        for name, h in (("Größe S", 20), ("Größe L", 40)):
            (part,) = os.listdir(os.path.join(r["folder"], name))
            self.assertAlmostEqual(height(os.path.join(r["folder"], name, part)), h, places=3)
        self.assertEqual(n.Text, before)  # danach steht alles wie vorher
        self.assertAlmostEqual(f.Shape.BoundBox.ZLength, 20, places=6)
        self.assertIn("- Größe: Größe S, Größe L\n", self.readme(r))
        with zipfile.ZipFile(r["zip"]) as z:
            self.assertIn("Größe L/" + part, z.namelist())

    def test_never_writes_into_an_existing_folder(self):
        box(self.doc, 10, 10, 10)
        where = tempfile.mkdtemp()
        self.doc.saveAs(os.path.join(where, "Thing.FCStd"))
        first = P.target(self.doc, de=False)
        self.assertEqual(first, os.path.join(where, "Thing – to publish"))
        P.publish(self.doc, first, de=False, images=False)
        self.assertEqual(P.target(self.doc, de=False), first + " 2")

    def test_nothing_to_print(self):
        with self.assertRaisesRegex(ValueError, "nothing to print"):
            P.publish(self.doc, self.out(), images=False)

    def test_file_names(self):
        taken = set()
        self.assertEqual(P.file_name('Lid: "top"/v2', taken), "Lid- -top-v2")
        self.assertEqual(P.file_name("lid- -TOP-v2", taken), "lid- -TOP-v2 2")
        self.assertEqual(P.file_name("...", taken), "Part")
