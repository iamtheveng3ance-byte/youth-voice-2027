import csv
import io

from flask import render_template, request, redirect, url_for, abort, Response
from flask_login import login_required, current_user

STATUSES = ["pending", "approved", "rejected"]
COLUMNS = ["reference_id", "category", "province", "city", "age_group",
           "issue_title", "description", "solution", "status", "created_at"]


def filters():
    sql, values = " WHERE 1 = 1", []
    for name, clause in [("category", "category = ?"), ("province", "province = ?"),
                         ("age_group", "age_group = ?"), ("status", "status = ?"),
                         ("start", "date(created_at) >= ?"), ("end", "date(created_at) <= ?"),
                         ("search", "instr(lower(issue_title), lower(?))")]:
        if request.args.get(name):
            sql += " AND " + clause
            values.append(request.args[name])
    return sql, values


def safe(value):
    # Excel formula injection se bachao
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def register(app, run_query, names, provinces, ages):
    run_query("""CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, admin_id INTEGER REFERENCES admin_users(id),
        action TEXT NOT NULL, submission_id INTEGER,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")

    def count(column):
        return dict(run_query(f"SELECT {column}, COUNT(*) FROM submissions GROUP BY 1 ORDER BY 1"))

    @app.route("/admin")
    @login_required
    def admin():
        charts = {"category": count("category"), "province": count("province"),
                  "city": count("COALESCE(NULLIF(city, ''), 'Not saved')"),
                  "age": count("age_group"), "date": count("date(created_at)")}
        return render_template("admin.html", charts=charts, status=count("status"),
                               username=current_user.username)

    @app.route("/admin/submissions")
    @login_required
    def submissions():
        where, values = filters()
        rows = run_query("SELECT id, issue_title, category, province, status, created_at "
                         "FROM submissions" + where + " ORDER BY id DESC", values)
        return render_template("submissions.html", rows=rows, names=names,
                               provinces=provinces, ages=ages, statuses=STATUSES)

    @app.route("/admin/export")
    @login_required
    def export():
        where, values = filters()
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(COLUMNS)
        for row in run_query(f"SELECT {', '.join(COLUMNS)} FROM submissions" + where, values):
            writer.writerow([safe(value) for value in row])
        run_query("INSERT INTO audit_logs (admin_id, action) VALUES (?, 'export')", (current_user.id,))
        return Response(output.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=submissions.csv"})

    @app.route("/admin/submission/<int:item_id>", methods=["GET", "POST"])
    @login_required
    def submission_detail(item_id):
        rows = run_query(f"SELECT {', '.join(COLUMNS)} FROM submissions WHERE id = ?", (item_id,))
        if not rows:
            abort(404)
        if request.method == "POST":
            status = request.form.get("status")
            if status not in STATUSES:
                abort(400)
            run_query("UPDATE submissions SET status = ? WHERE id = ?", (status, item_id))
            run_query("INSERT INTO audit_logs (admin_id, action, submission_id) VALUES (?, ?, ?)",
                      (current_user.id, status, item_id))
            return redirect(url_for("submissions"))
        return render_template("detail.html", item=dict(zip(COLUMNS, rows[0])), statuses=STATUSES)
