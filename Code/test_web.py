# Test cases for the web interface (web_app.py).  Run with:  python test_web.py
# Needs Flask: pip install flask
import os
import shutil
import tempfile
import unittest

import analyzer
import web_app

HERE = os.path.dirname(os.path.abspath(__file__))


class TestCheckForm(unittest.TestCase):
    def test_01_valid_rows(self):
        test, rows, errors = web_app.check_form(" test 4 ", ["probability", "algebra"], ["40", "18"], ["50", "20"], set())
        self.assertEqual(errors, [])
        self.assertEqual(test, "Test 4")
        self.assertEqual(rows, [["Test 4", "Probability", 40.0, 50.0], ["Test 4", "Algebra", 18.0, 20.0]])

    def test_02_blank_rows_ignored(self):
        _, rows, errors = web_app.check_form("Test 4", ["Algebra", "", ""], ["8", "", ""], ["10", "", ""], set())
        self.assertEqual(len(rows), 1)
        self.assertEqual(errors, [])

    def test_03_empty_test_name(self):
        _, _, errors = web_app.check_form("  ", ["A"], ["5"], ["10"], set())
        self.assertIn("Test name cannot be empty.", errors)

    def test_04_text_marks_rejected(self):
        _, rows, errors = web_app.check_form("Test 4", ["A"], ["abc"], ["10"], set())
        self.assertEqual(rows, [])
        self.assertIn("must be numbers", errors[0])

    def test_05_marks_above_max_rejected(self):
        _, rows, errors = web_app.check_form("Test 4", ["A"], ["15"], ["10"], set())
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1)

    def test_06_zero_max_and_nan_rejected(self):
        _, _, e1 = web_app.check_form("Test 4", ["A"], ["0"], ["0"], set())
        _, _, e2 = web_app.check_form("Test 4", ["A"], ["nan"], ["10"], set())
        self.assertEqual((len(e1), len(e2)), (1, 1))

    def test_07_duplicate_topic_in_form_and_in_file(self):
        _, rows, errors = web_app.check_form("Test 4", ["Algebra", "algebra", "Graphs"], ["5", "6", "7"], ["10", "10", "10"], {"Graphs"})
        self.assertEqual([r[1] for r in rows], ["Algebra"])
        self.assertEqual(len(errors), 2)

    def test_08_nothing_entered(self):
        _, _, errors = web_app.check_form("Test 4", ["", ""], ["", ""], ["", ""], set())
        self.assertEqual(errors, ["Enter at least one topic."])

    def test_09_summary_lists_on_sample_data(self):
        scores, _ = analyzer.load_scores(os.path.join(HERE, "scores.csv"))
        ranked = analyzer.Report(analyzer.build_topics(scores)).topics
        s = web_app.build_summary(ranked)
        self.assertEqual(s["strong"], ["Matrices"])
        self.assertEqual(s["weak"], ["Differentiation", "Probability"])
        self.assertEqual(s["revision"], ["Series", "Differentiation", "Probability"])
        self.assertEqual(s["declined"], ["Series (-14.0)"])


class TestPages(unittest.TestCase):
    def setUp(self):
        self.old_dir = os.getcwd()
        self.tmp = tempfile.mkdtemp()
        os.chdir(self.tmp)                      # the app reads scores.csv from the current folder
        self.client = web_app.app.test_client()

    def tearDown(self):
        os.chdir(self.old_dir)

    def use_sample(self):
        shutil.copy(os.path.join(HERE, "scores.csv"), "scores.csv")

    def test_10_dashboard_without_data(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"No data yet", r.data)

    def test_11_dashboard_with_sample_data(self):
        self.use_sample()
        html = self.client.get("/").get_data(as_text=True)
        for text in ("Matrices", "STRONG", "Revise first", "dropped 14.0 points", "key insights"):
            self.assertIn(text, html)
        self.assertLess(html.index("Matrices"), html.index("Probability"))     # ranked strongest first

    def test_12_history_page(self):
        self.use_sample()
        html = self.client.get("/history").get_data(as_text=True)
        self.assertIn("Test 3", html)
        self.assertIn("56.0%", html)

    def test_13_add_valid_test_saves_and_redirects(self):
        r = self.client.post("/add", data={"test": "test 1", "topic": ["algebra", ""], "marks": ["8", ""], "max_marks": ["10", ""]})
        self.assertEqual(r.status_code, 302)
        scores, _ = analyzer.load_scores()
        self.assertEqual([(s.test, s.topic, s.marks, s.max_marks) for s in scores], [("Test 1", "Algebra", 8.0, 10.0)])

    def test_14_add_invalid_test_shows_errors_and_saves_nothing(self):
        r = self.client.post("/add", data={"test": "Test 1", "topic": ["Algebra"], "marks": ["15"], "max_marks": ["10"]})
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Please fix the following", r.data)
        self.assertFalse(os.path.exists("scores.csv"))

    def test_15_duplicate_topic_for_same_test_rejected(self):
        self.use_sample()
        r = self.client.post("/add", data={"test": "Test 3", "topic": ["Matrices"], "marks": ["40"], "max_marks": ["50"]})
        self.assertIn(b"already entered", r.data)
        scores, _ = analyzer.load_scores()
        self.assertEqual(len(scores), 15)


if __name__ == "__main__":
    unittest.main(verbosity=2)
