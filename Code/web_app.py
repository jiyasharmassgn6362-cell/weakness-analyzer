# web_app.py - Web interface for the "What Am I Weak At?" Analyzer (Flask)
#
# It reuses the same code as the console program (analyzer.py): the same
# scores.csv, the same Score / Topic / Report classes and the same decision trees.
#
# Run:   pip install flask
#        python web_app.py
# Then open  http://127.0.0.1:5000  in a browser.

from flask import Flask, flash, redirect, render_template, request, url_for

import analyzer

app = Flask(__name__)
app.secret_key = "weakness-analyzer"          # needed for flash messages


# ---------------------------------------------------------------
# Helper functions (no Flask inside, so they are easy to test)
# ---------------------------------------------------------------
def build_summary(ranked):
    """The same lists as the console report, for a list of ranked Topic objects."""
    summary = {"weak": [], "strong": [], "repeated": [], "revision": [],
               "improved": [], "declined": []}
    for t in ranked:
        if t.status() == "WEAK":
            summary["weak"].append(t.name)
        if t.status() == "STRONG":
            summary["strong"].append(t.name)
        if t.weak_count() >= analyzer.REPEAT_LIMIT:
            summary["repeated"].append(t.name)
        if t.revision_reason():
            summary["revision"].append(t.name)
        if t.change() > 0:
            summary["improved"].append(f"{t.name} ({t.change():+.1f})")
        elif t.change() < 0:
            summary["declined"].append(f"{t.name} ({t.change():+.1f})")
    return summary


def check_form(test, topics, marks, max_marks, used):
    """Check the 'Add test' form.

    test, topics, marks, max_marks are what the student typed; used is the set of
    topics already saved for this test. Returns (test, rows, errors); rows are
    ready for analyzer.save_rows().
    """
    errors = []
    rows = []
    test = test.strip().title()
    if test == "":
        errors.append("Test name cannot be empty.")

    seen = set(used)
    for number, (topic, m, mx) in enumerate(zip(topics, marks, max_marks), 1):
        topic = topic.strip().title()
        if topic == "" and m.strip() == "" and mx.strip() == "":
            continue                                    # blank row: ignore
        if topic == "":
            errors.append(f"Row {number}: topic name is empty.")
            continue
        if topic in seen:
            errors.append(f"Row {number}: {topic} is already entered for {test}.")
            continue
        try:
            marks_value = float(m)
            max_value = float(mx)
        except ValueError:
            errors.append(f"Row {number}: marks and maximum marks must be numbers.")
            continue
        if not analyzer.is_valid_marks(marks_value, max_value):
            errors.append(f"Row {number}: maximum marks must be above 0 and marks must be between 0 and the maximum.")
            continue
        seen.add(topic)
        rows.append([test, topic, marks_value, max_value])

    if len(rows) == 0 and len(errors) == 0:
        errors.append("Enter at least one topic.")
    return test, rows, errors


# ---------------------------------------------------------------
# Pages
# ---------------------------------------------------------------
@app.route("/")
def dashboard():
    scores, skipped = analyzer.load_scores()
    if len(scores) == 0:
        return render_template("dashboard.html", has_data=False, skipped=skipped)

    ranked = analyzer.Report(analyzer.build_topics(scores)).topics     # strongest first
    summary = build_summary(ranked)
    revise = sorted([t for t in ranked if t.revision_reason()], key=lambda t: t.average())
    return render_template(
        "dashboard.html", has_data=True, skipped=skipped, ranked=ranked, summary=summary,
        revise=revise, tests=analyzer.test_summary(scores), notes=analyzer.insights(scores),
        weak_limit=analyzer.WEAK, strong_limit=analyzer.STRONG)


@app.route("/add", methods=["GET", "POST"])
def add_test():
    if request.method == "GET":
        return render_template("add.html", test="", rows=[("", "", "")] * 5, errors=[])

    test = request.form.get("test", "")
    topics = request.form.getlist("topic")
    marks = request.form.getlist("marks")
    max_marks = request.form.getlist("max_marks")

    scores, _ = analyzer.load_scores()
    used = {s.topic for s in scores if s.test == test.strip().title()}
    test, rows, errors = check_form(test, topics, marks, max_marks, used)

    if errors:                                           # show the form again with the messages
        return render_template("add.html", test=request.form.get("test", ""),
                               rows=list(zip(topics, marks, max_marks)), errors=errors)

    if analyzer.save_rows(rows):
        flash(f"Saved {len(rows)} topic(s) for {test}.")
        return redirect(url_for("dashboard"))
    return render_template("add.html", test=test, rows=list(zip(topics, marks, max_marks)),
                           errors=["Could not save to scores.csv."])


@app.route("/history")
def history():
    scores, _ = analyzer.load_scores()
    tests = analyzer.test_names(scores)
    topics = analyzer.build_topics(scores)
    return render_template("history.html", tests=tests, topics=topics,
                           weak_limit=analyzer.WEAK, strong_limit=analyzer.STRONG)


if __name__ == "__main__":
    app.run(debug=True)
