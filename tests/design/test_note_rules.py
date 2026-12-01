# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Notiz rechnet rückwärts: Regeln (B10) mit Hinweis dahinter, Ziele (A4) ändern den Parameter, bis die Größe
stimmt, Kippt es? (A3) aus Schwerpunkt und Standfläche"""
from design import *
import DesignNotes as N


def note(doc, text):
    n = doc.addObject("Design::Note", "Note")
    n.Text = text
    Design.syncNoteParameters(n)
    return n


def param_box(doc, w="Width"):
    """Quader 40 × 20 × 10, Breite aus dem Parameter w"""
    sk = sketch(doc, rect(0, 0, 40, 20))
    f, b = extrude(doc, sk, 10)
    return f, b


class Parse(DesignTest):
    def test_rules_in_both_languages(self):
        cases = {
            "Regel: Wand ≥ 1,6 mm": ("wall", 1.6), "Rule: Wall >= 1.6 mm": ("wall", 1.6),
            "Regel: Überhang ≤ 50°": ("overhang", 50.0), "Rule: overhang at most 45°": ("overhang", 45.0),
            "Regel: nur M3, M4": ("only", ["M3", "M4"]), "Rule: only M3 and M5": ("only", ["M3", "M5"]),
            "Regel: passt in 180 × 180 × 100": ("fits", [100.0, 180.0, 180.0]),
            "Rule: fits in 100 x 50 x 20 mm": ("fits", [20.0, 50.0, 100.0]),
            "Regel: Masse ≤ 1,2 kg": ("mass", 1200.0), "Rule: Mass <= 120 g": ("mass", 120.0),
            "Regel: Filament ≤ 50 g": ("filament", 50.0), "Regel: Druckzeit ≤ 2 h": ("time", 7200),
            "Regel: Bohrung ≥ 3 mm": ("hole", 3.0), "Regel: steht bis 15°": ("stands", 15.0),
            "Rule: stands": ("stands", 0.0),
        }
        for text, expected in cases.items():
            self.assertEqual(N.parse_rule(text), expected, text)
            self.assertEqual(N.parse_rule(text + " → ok"), expected, text + " with hint")
        for text in ("Regel: irgendwas", "Wand = 2 mm", "Regel: nur Schrauben", "Rule:"):
            self.assertIsNone(N.parse_rule(text), text)

    def test_goals(self):
        self.assertEqual(N.parse_goal("Ziel: Masse = 80 g mit Wand"), ("mass", 80.0, "Wand"))
        self.assertEqual(N.parse_goal("Goal: Print time = 1,5 h by Wall"), ("time", 5400.0, "Wall"))
        self.assertEqual(N.parse_goal("Goal: Height = 4 cm with H → H = 40"), ("height", 40.0, "H"))
        self.assertIsNone(N.parse_goal("Ziel: Glück = 3 mit Wand"))


class Rules(DesignTest):
    def test_fits_and_hint_written_back(self):
        box(self.doc, 40, 20, 10)
        n = note(self.doc, "Regel: passt in 50 × 30 × 20\nRule: fits in 30 x 30 x 30")
        broken = N.update(self.doc, de=True)
        lines = n.Text.split("\n")
        self.assertEqual(lines[0], "Regel: passt in 50 × 30 × 20 → ok")
        self.assertTrue(lines[1].startswith("Rule: fits in 30 x 30 x 30 ⚠ ist 40 × 20 × 10 mm"), lines[1])
        self.assertEqual(len(broken), 1)
        N.update(self.doc, de=True)  # zweimal: kein doppelter Hinweis
        self.assertEqual(n.Text.split("\n")[0], "Regel: passt in 50 × 30 × 20 → ok")

    def test_only_these_screws(self):
        from test_hole import hole
        b = box(self.doc, 40, 20, 10, at=(-20, -10))[1]
        hole(self.doc, b, [(0, 0)], 10, Standard="ISO metric", Size="M5x0.8", Kind="Tapped hole", Depth=6)
        n = note(self.doc, "Rule: only M3, M4")
        N.update(self.doc, de=False)
        self.assertTrue(n.Text.endswith("⚠ also M5"), n.Text)

    def test_wall_rule_finds_a_thin_shell(self):
        _, b = box(self.doc, 40, 40, 20)
        dress(self.doc, "Design::Shell", b, [top_face(b)], Size=1.0)
        n = note(self.doc, "Regel: Wand ≥ 1,6 mm\nRegel: Wand ≥ 0,8 mm")
        N.update(self.doc, de=True)
        lines = n.Text.split("\n")
        self.assertIn("⚠ Wand dünner als 1,6 mm", lines[0])
        self.assertTrue(lines[1].endswith("→ ok"), lines[1])

    def test_smallest_hole(self):
        _, b = box(self.doc, 40, 20, 10)
        extrude(self.doc, sketch(self.doc, circle(10, 10, 1.2)), 10, op="Cut", bodies=[b])
        n = note(self.doc, "Rule: Hole >= 3 mm")
        N.update(self.doc, de=False)
        self.assertTrue(n.Text.endswith("⚠ hole Ø2.4"), n.Text)

    def test_filament_and_time_from_the_estimate(self):
        box(self.doc, 40, 40, 20)
        n = note(self.doc, "Rule: Filament <= 1 g\nRule: Print time <= 100 h")
        broken = N.update(self.doc, de=False)
        lines = n.Text.split("\n")
        self.assertIn("⚠ ≈ ", lines[0])
        self.assertIn("→ ≈ ", lines[1])
        self.assertEqual(len(broken), 1)


class Stability(DesignTest):
    def test_box_stands_and_tips_toward_the_narrow_side(self):
        box(self.doc, 40, 10, 40, at=(-20, -5))  # schmal in y: kippt nach vorn oder hinten
        s = N.stability(self.doc)
        self.assertTrue(s["stands"])
        self.assertAlmostEqual(s["angle"], math.degrees(math.atan2(5, 20)), places=3)
        self.assertAlmostEqual(abs(s["toward"][1]), 1.0, places=6)
        self.assertIn("It stands", N.tip_text(self.doc, de=False))

    def test_overhanging_part_tips(self):
        # L-Form: Fuß 10 × 10, darauf ein langer Arm weit über den Fuß hinaus
        box(self.doc, 10, 10, 2)
        sk = sketch(self.doc, rect(0, 0, 80, 10), App.Placement(V(0, 0, 2), App.Rotation()))
        extrude(self.doc, sk, 10)
        s = N.stability(self.doc)
        self.assertFalse(s["stands"])
        self.assertEqual(N.direction_word(s["toward"], False), "to the right")
        n = note(self.doc, "Regel: steht")
        N.update(self.doc, de=True)
        self.assertIn("⚠ kippt", n.Text)

    def test_body_of_two_pieces(self):
        # ein Körper aus zwei getrennten Teilen (Compound): Schwerpunkt über beide, kein Absturz (Fuzz, 01.12.)
        _, b = box(self.doc, 10, 10, 10)
        extrude(self.doc, sketch(self.doc, rect(30, 0, 40, 10)), 10, op="Join", bodies=[b])
        self.assertEqual(len(b.Shape.Solids), 2)
        s = N.stability(self.doc)
        self.assertTrue(s["stands"])
        self.assertAlmostEqual(s["height"], 5, places=6)

    def test_stands_rule_with_angle(self):
        box(self.doc, 40, 40, 10, at=(-20, -20))
        n = note(self.doc, "Rule: stands up to 30°\nRule: stands up to 80°")
        N.update(self.doc, de=False)
        lines = n.Text.split("\n")
        self.assertTrue(lines[0].endswith("→ up to 76°") or "→ up to 7" in lines[0], lines[0])
        self.assertIn("⚠ tips at", lines[1])


class Goals(DesignTest):
    def test_height_by_a_parameter(self):
        n = note(self.doc, "Tall = 10 mm\nGoal: Height = 25 mm by Tall")
        sk = sketch(self.doc, rect(0, 0, 20, 20))
        f, b = extrude(self.doc, sk, 10)
        f.setExpression("Distance", "Parameters.Tall")
        self.doc.recompute()
        N.update(self.doc, de=False)
        self.assertAlmostEqual(b.Shape.BoundBox.ZLength, 25, delta=0.05)
        lines = n.Text.split("\n")
        self.assertTrue(lines[0].startswith("Tall = 25"), lines[0])     # die Parameterzeile folgt
        self.assertIn("→ Tall = 25", lines[1])
        self.assertNoErrors()

    def test_mass_by_wall_thickness(self):
        n = note(self.doc, "Wall = 3 mm\nZiel: Volumen = 9 cm³ mit Wall")
        _, b = box(self.doc, 40, 40, 20)
        s = dress(self.doc, "Design::Shell", b, [top_face(b)], Size=3)
        s.setExpression("Size", "Parameters.Wall")
        self.doc.recompute()
        N.update(self.doc, de=True)
        self.assertAlmostEqual(b.Shape.Volume / 1000, 9.0, delta=0.02)
        self.assertIn("→ Wall = ", n.Text)

    def test_unreachable_and_unknown(self):
        n = note(self.doc, "Tall = 10 mm\nGoal: Height = 25 mm by Nope\nGoal: Height = 0 mm by Tall")
        f, b = extrude(self.doc, sketch(self.doc, rect(0, 0, 20, 20)), 10)
        f.setExpression("Distance", "Parameters.Tall")
        self.doc.recompute()
        N.update(self.doc, de=False)
        lines = n.Text.split("\n")
        self.assertIn("⚠ no parameter Nope in a note", lines[1])
        self.assertIn("⚠ not reachable, closest:", lines[2])
        self.assertNoErrors()


if __name__ == "__main__":
    unittest.main()
