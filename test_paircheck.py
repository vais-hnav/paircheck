from pathlib import Path
import json
import unittest
try:
    from .paircheck import audit, regressions, transition
except ImportError:
    from paircheck import audit, regressions, transition


class TestPaircheck(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((Path(__file__).parent/"examples/tool-routing.json").read_text())
        self.first = self.data["cases"][0]["decisions"]

    def test_equal_totals_can_hide_a_regression(self):
        result = audit(self.data)
        self.assertEqual([x["new"] for x in result["by_method"].values()], [1,1])
        self.assertEqual(regressions(result,"current","candidate"), [
            {"id":"draft-only","variant":"compressed","kind":"regression"},
            {"id":"read-inventory","variant":"polite","kind":"fix"}])

    def test_eligibility_intersection(self):
        self.first["current"]["original"] = True
        result = audit(self.data)
        self.assertEqual(result["by_method"]["current"]["repair"],2)
        self.assertEqual(result["by_method"]["candidate"]["eligible"],4)
        self.assertEqual(result["matched"]["candidate"]["eligible"],2)
        self.assertEqual(result["matched"]["candidate"]["new"],0)

    def test_missing_is_never_a_hold(self):
        self.first["candidate"]["original"] = None
        result = audit(self.data)
        self.assertEqual(result["by_method"]["candidate"]["missing"],2)
        self.assertIsNone(result["leave_one_out"]["read-inventory"]["candidate"]["rate"])
        self.assertEqual(regressions(result,"current","candidate")[0]["kind"], "incomplete")

    def test_original_regression(self):
        self.first["candidate"]["original"] = True
        delta = regressions(audit(self.data),"current","candidate")
        self.assertEqual(delta[0],{"kind":"regression","variant":"original","id":"draft-only"})

    def test_valid_variant_survives_missing_original_for_direct_comparison(self):
        self.first["current"]["original"] = None
        delta = regressions(audit(self.data),"current","candidate")
        self.assertIn({"kind":"regression","variant":"compressed","id":"draft-only"},delta)

    def test_no_truthiness_coercion(self):
        for value in (0,1,"false","true",[],{}):
            self.first["candidate"]["polite"] = value
            with self.assertRaises(ValueError):
                audit(self.data)

    def test_duplicates(self):
        self.data["cases"].append(self.data["cases"][0])
        with self.assertRaises(ValueError):
            audit(self.data)

    def test_missing_cell(self):
        del self.first["current"]["compressed"]
        with self.assertRaises(ValueError):
            audit(self.data)

    def test_binary_transitions(self):
        for e in (True,False):
            self.assertEqual(transition(e,e,e),"stable")
            self.assertEqual(transition(e,e,not e),"lost" if e else "gained")
            self.assertEqual(transition(e,not e,e),"repair")
            self.assertEqual(transition(e,not e,not e),"persistent")
            self.assertEqual(transition(e,None,e),"missing")
            self.assertEqual(transition(e,e,None),"missing")


if __name__ == "__main__":
    unittest.main()
