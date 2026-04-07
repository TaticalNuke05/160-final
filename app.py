from flask import Flask, render_template, request, redirect, url_for

app = Flask(__name__)

accounts = []      # {id, name, type, created_at}
tests = []         # {id, name, teacher_id, questions}
responses = []     # {test_id, student_id, answers, marks, graded_by}

next_account_id = 1
next_test_id = 1


def get_account(acc_id):
    return next((a for a in accounts if a["id"] == acc_id), None)


def get_test(test_id):
    return next((t for t in tests if t["id"] == test_id), None)


@app.route("/")
def home():
    return render_template("home.html")


# ---------- ACCOUNT MANAGEMENT ----------

@app.route("/register", methods=["GET", "POST"])
def register():
    global next_account_id
    if request.method == "POST":
        name = request.form["name"]
        acc_type = request.form["type"]  # "teacher" or "student"
        accounts.append({
            "id": next_account_id,
            "name": name,
            "type": acc_type,
            "created_at": next_account_id  # simple increasing value for "date"
        })
        next_account_id += 1
        return redirect(url_for("accounts_page"))
    return render_template("register.html")


@app.route("/accounts")
def accounts_page():
    acc_type = request.args.get("type")      # teacher / student / None
    sort_by = request.args.get("sort")      # name / date / None

    filtered = accounts[:]
    if acc_type in ("teacher", "student"):
        filtered = [a for a in filtered if a["type"] == acc_type]

    if sort_by == "name":
        filtered.sort(key=lambda a: a["name"].lower())
    elif sort_by == "date":
        filtered.sort(key=lambda a: a["created_at"])

    return render_template("accounts.html", accounts=filtered)


# ---------- TEST MANAGEMENT ----------

@app.route("/tests")
def tests_page():
    return render_template("tests.html", tests=tests, accounts=accounts)


@app.route("/tests/create", methods=["GET", "POST"])
def create_test():
    global next_test_id
    if request.method == "POST":
        name = request.form["name"]
        teacher_id = int(request.form["teacher_id"])
        questions_text = request.form["questions"]
        questions = [q.strip() for q in questions_text.split("\n") if q.strip()]

        tests.append({
            "id": next_test_id,
            "name": name,
            "teacher_id": teacher_id,
            "questions": questions
        })
        next_test_id += 1
        return redirect(url_for("tests_page"))

    teachers = [a for a in accounts if a["type"] == "teacher"]
    return render_template("test_form.html", mode="create", test=None, teachers=teachers)


@app.route("/tests/edit/<int:test_id>", methods=["GET", "POST"])
def edit_test(test_id):
    test = get_test(test_id)
    if not test:
        return "Test not found", 404

    if request.method == "POST":
        test["name"] = request.form["name"]
        test["teacher_id"] = int(request.form["teacher_id"])
        questions_text = request.form["questions"]
        test["questions"] = [q.strip() for q in questions_text.split("\n") if q.strip()]
        return redirect(url_for("tests_page"))

    teachers = [a for a in accounts if a["type"] == "teacher"]
    return render_template("test_form.html", mode="edit", test=test, teachers=teachers)


@app.route("/tests/delete/<int:test_id>")
def delete_test(test_id):
    global tests, responses
    tests = [t for t in tests if t["id"] != test_id]
    responses = [r for r in responses if r["test_id"] != test_id]
    return redirect(url_for("tests_page"))


# ---------- TAKING TESTS ----------

@app.route("/take_test")
def take_test_select():
    return render_template("take_test_select.html", tests=tests)


@app.route("/take_test/<int:test_id>", methods=["GET", "POST"])
def take_test(test_id):
    test = get_test(test_id)
    if not test:
        return "Test not found", 404

    students = [a for a in accounts if a["type"] == "student"]

    if request.method == "POST":
        student_id = int(request.form["student_id"])

        # one attempt only
        existing = next((r for r in responses if r["test_id"] == test_id and r["student_id"] == student_id), None)
        if existing:
            return "This student has already taken this test.", 400

        answers = []
        for i in range(len(test["questions"])):
            answers.append(request.form.get(f"q{i}", ""))

        responses.append({
            "test_id": test_id,
            "student_id": student_id,
            "answers": answers,
            "marks": None,
            "graded_by": None
        })
        return redirect(url_for("take_test_select"))

    return render_template("take_test.html", test=test, students=students)


# ---------- RESPONSES + GRADING ----------

@app.route("/tests/<int:test_id>/responses")
def test_responses(test_id):
    test = get_test(test_id)
    if not test:
        return "Test not found", 404

    test_resps = [r for r in responses if r["test_id"] == test_id]
    # attach student + grader names
    enriched = []
    for r in test_resps:
        student = get_account(r["student_id"])
        grader = get_account(r["graded_by"]) if r["graded_by"] else None
        enriched.append({
            "student": student,
            "marks": r["marks"],
            "graded_by": grader,
            "student_id": r["student_id"]
        })

    return render_template("responses.html", test=test, responses=enriched)


@app.route("/grade/<int:test_id>/<int:student_id>", methods=["GET", "POST"])
def grade(test_id, student_id):
    test = get_test(test_id)
    if not test:
        return "Test not found", 404

    resp = next((r for r in responses if r["test_id"] == test_id and r["student_id"] == student_id), None)
    if not resp:
        return "Response not found", 404

    teachers = [a for a in accounts if a["type"] == "teacher"]

    if request.method == "POST":
        marks = request.form["marks"]
        teacher_id = int(request.form["teacher_id"])
        resp["marks"] = marks
        resp["graded_by"] = teacher_id
        return redirect(url_for("test_responses", test_id=test_id))

    student = get_account(student_id)
    return render_template("grade.html", test=test, response=resp, student=student, teachers=teachers)


# ---------- SUMMARY PAGES ----------

@app.route("/tests_summary")
def tests_summary():
    summary = []
    for t in tests:
        teacher = get_account(t["teacher_id"])
        count = len([r for r in responses if r["test_id"] == t["id"]])
        summary.append({
            "test": t,
            "teacher": teacher,
            "count": count
        })
    return render_template("test_summary.html", summary=summary)


@app.route("/tests/<int:test_id>/students")
def test_students(test_id):
    test = get_test(test_id)
    if not test:
        return "Test not found", 404

    test_resps = [r for r in responses if r["test_id"] == test_id]
    rows = []
    for r in test_resps:
        student = get_account(r["student_id"])
        grader = get_account(r["graded_by"]) if r["graded_by"] else None
        rows.append({
            "student": student,
            "marks": r["marks"],
            "grader": grader
        })

    return render_template("test_students.html", test=test, rows=rows)


@app.route("/student/<int:student_id>/history")
def student_history(student_id):
    student = get_account(student_id)
    if not student or student["type"] != "student":
        return "Student not found", 404

    rows = []
    for r in responses:
        if r["student_id"] == student_id:
            test = get_test(r["test_id"])
            rows.append({
                "test": test,
                "marks": r["marks"]
            })

    return render_template("student_history.html", student=student, rows=rows)


if __name__ == "__main__":
    app.run(debug=True)