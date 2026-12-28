import os
import tkinter as tk
from datetime import datetime
from tkinter import ttk, messagebox

from sqlalchemy import URL, MetaData, create_engine, delete, insert, select, text, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

# Connection settings come from environment variables (see README.md)
engine = create_engine(URL.create(
    "mysql+pymysql",
    username=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", ""),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "3306")),
    database=os.getenv("DB_NAME", "emergency_db"),
), pool_pre_ping=True)
metadata = MetaData()

ROLES = ("doctor", "nurse", "receptionist")
AUTO_ID = ("staff", "patient", "visit", "triage", "bill")
CHOICES = {"gender": ["M", "F"], "shift": ["Morning", "Evening", "Night"],
           "status": ["Waiting", "In Treatment", "Discharged"],
           "priority_level": ["1", "2", "3", "4", "5"]}
TITLES = {"patient": "Patient Registration", "visit": "Emergency Visits",
          "triage": "Triage Assessment", "staff": "Staff Management", "bill": "Billing"}
ORDER = ["patient", "visit", "triage", "bill", "staff", "doctor", "nurse",
         "receptionist", "room", "patient_phone", "visit_doctor", "visit_nurse",
         "triage_need", "triage_lab_test"]

PERSON = "CONCAT(s.f_name, ' ', s.l_name)"
LOOKUPS = {
    "patient": "SELECT patient_id, CONCAT(f_name, ' ', l_name) FROM patient",
    "staff": f"SELECT s.staff_id, {PERSON} FROM staff s",
    "room": "SELECT room_id, CONCAT('Room ', room_id) FROM room",
    "visit": """SELECT v.visit_id, CONCAT(p.f_name, ' ', p.l_name, ' (', v.status, ')')
                FROM visit v JOIN patient p USING (patient_id)""",
    "triage": """SELECT t.triage_id, CONCAT(p.f_name, ' ', p.l_name, ', visit ', v.visit_id)
                 FROM triage t JOIN visit v USING (visit_id) JOIN patient p USING (patient_id)""",
    **{r: f"SELECT s.staff_id, {PERSON} FROM staff s JOIN {r} x USING (staff_id)" for r in ROLES},
}

# The same five reports as emergency_db.sql
REPORTS = {
    "Patient Visits": """
        SELECT p.f_name, p.l_name, v.visit_id, v.arrival_datetime, v.chief_complaint
        FROM patient p JOIN visit v ON p.patient_id = v.patient_id
        ORDER BY v.visit_id""",
    "Visit Rooms": """
        SELECT v.visit_id, r.room_id, r.capacity
        FROM visit v LEFT JOIN room r ON v.room_id = r.room_id""",
    "Visit Doctors": """
        SELECT v.visit_id, p.f_name AS patient_name,
               CONCAT(s.f_name, ' ', s.l_name) AS doctor_name, d.specialization
        FROM visit v
        JOIN patient p ON v.patient_id = p.patient_id
        JOIN visit_doctor vd ON v.visit_id = vd.visit_id
        JOIN doctor d ON vd.doctor_id = d.staff_id
        JOIN staff s ON d.staff_id = s.staff_id""",
    "Triage Reports": """
        SELECT v.visit_id, p.f_name, t.priority_level,
               t.blood_pressure, t.temperature, t.`condition`
        FROM triage t
        JOIN visit v ON t.visit_id = v.visit_id
        JOIN patient p ON v.patient_id = p.patient_id""",
    "Patient Bills": """
        SELECT b.bill_id, p.f_name, p.l_name, b.bill_date, b.total_amount
        FROM bill b
        JOIN visit v ON b.visit_id = v.visit_id
        JOIN patient p ON v.patient_id = p.patient_id""",
}

STATS = {
    "Total Patients": "SELECT COUNT(*) FROM patient",
    "Total Visits": "SELECT COUNT(*) FROM visit",
    "Active Visits": "SELECT COUNT(*) FROM visit WHERE status <> 'Discharged'",
    "Waiting Visits": "SELECT COUNT(*) FROM visit WHERE status = 'Waiting'",
    "Available Rooms": """SELECT COUNT(*) FROM room r WHERE r.capacity >
        (SELECT COUNT(*) FROM visit v WHERE v.room_id = r.room_id AND v.status <> 'Discharged')""",
    "High-Priority Cases": """SELECT COUNT(DISTINCT v.visit_id) FROM triage t JOIN visit v USING (visit_id)
        WHERE t.priority_level <= 2 AND v.status <> 'Discharged'""",
    "Total Revenue": "SELECT COALESCE(SUM(total_amount), 0) FROM bill",
    "Unbilled Visits": """SELECT COUNT(*) FROM visit v LEFT JOIN bill b USING (visit_id)
        WHERE b.bill_id IS NULL""",
}

# Extra inputs on the Add form, saved in the same transaction: (field, label, table, column)
EXTRAS = {
    "patient": [("phones", "Phone numbers (comma separated)", "patient_phone", "phone_num")],
    "visit": [("doctor", "Doctor", "visit_doctor", "doctor_id"),
              ("nurse", "Nurse", "visit_nurse", "nurse_id")],
    "triage": [("needs", "Needs (comma separated)", "triage_need", "need"),
               ("labs", "Lab tests (comma separated)", "triage_lab_test", "lab_test")],
    "staff": [("role", "Role *", None, None), ("specialization", "Specialization (doctors)", None, None)],
}


def query(sql, **params):
    with engine.connect() as conn:
        result = conn.execute(text(sql), params)
        return list(result.keys()), result.fetchall()


def show(value):
    return "" if value is None else str(value)


def title_of(name):
    return TITLES.get(name, name.replace("_", " ").title())


def target_of(column):
    """Name of the table a foreign key points to, narrowed to the staff role."""
    if not column.foreign_keys:
        return None
    return next(iter(column.foreign_keys)).column.table.name


def options(target):
    return [f"{key} - {label}" for key, label in query(LOOKUPS[target] + " ORDER BY 1")[1]]


def error_message(error):
    if isinstance(error, IntegrityError):
        return ("The database rejected this change. The record may be a duplicate, "
                f"or other records still depend on it.\n\n{error.orig}")
    return str(getattr(error, "orig", error))


def validate(conn, table, values, old):
    """Rules that span rows or tables."""
    if table.name in ROLES:
        for role in ROLES:
            if role != table.name and conn.execute(
                    text(f"SELECT 1 FROM {role} WHERE staff_id = :i"), {"i": values["staff_id"]}).first():
                raise ValueError(f"This staff member is already a {role}.")
    if table.name == "visit":
        if values.get("status") == "Discharged":
            values["discharge_datetime"] = values.get("discharge_datetime") or datetime.now().replace(microsecond=0)
        else:
            values["discharge_datetime"] = None
            room = values.get("room_id")
            if room:
                capacity = conn.execute(text("SELECT capacity FROM room WHERE room_id = :r FOR UPDATE"),
                                        {"r": room}).scalar_one()
                used = conn.execute(text(
                    "SELECT COUNT(*) FROM visit WHERE room_id = :r AND status <> 'Discharged' "
                    "AND visit_id <> :v"), {"r": room, "v": old["visit_id"] if old else 0}).scalar_one()
                if used >= capacity:
                    raise ValueError("This room is full.")


def save_record(table, values, extras, old=None):
    """Insert or update one record and its related rows in one transaction."""
    with engine.begin() as conn:
        validate(conn, table, values, old)
        if old:
            where = [c == old[c.name] for c in table.primary_key]
            conn.execute(update(table).where(*where).values(**values))
            return
        new_id = conn.execute(insert(table).values(**values)).inserted_primary_key[0]
        if table.name == "staff":
            role = extras["role"]
            if role not in ROLES:
                raise ValueError("Choose a role.")
            row = {"staff_id": new_id}
            if role == "doctor":
                row["specialization"] = extras["specialization"] or None
            conn.execute(insert(metadata.tables[role]).values(**row))
            return
        for field, _, child, column in EXTRAS.get(table.name, []):
            raw = extras[field]
            if field in ("doctor", "nurse"):
                items = [raw.split(" - ")[0]] if raw else []
            else:
                items = dict.fromkeys(x.strip() for x in raw.split(",") if x.strip())
            key = next(iter(table.primary_key)).name
            for item in items:
                conn.execute(insert(metadata.tables[child]).values({key: new_id, column: item}))
        if table.name == "triage":
            conn.execute(text("UPDATE visit SET status = 'In Treatment' "
                              "WHERE visit_id = :v AND status = 'Waiting'"), {"v": values["visit_id"]})


def open_form(table, old, on_saved):
    win = tk.Toplevel()
    win.title(("Edit - " if old else "Add - ") + title_of(table.name))
    win.grab_set()
    body = ttk.Frame(win, padding=16)
    body.pack(fill="both", expand=True)
    widgets, extra_widgets = {}, {}

    def add_row(label, choices=None):
        row = body.grid_size()[1]
        ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", padx=5, pady=4)
        if choices is None:
            widget = ttk.Entry(body, width=42)
        else:
            widget = ttk.Combobox(body, values=choices, state="readonly", width=40)
        widget.grid(row=row, column=1, pady=4)
        return widget

    fields = [c for c in table.columns
              if not (c.primary_key and table.name in AUTO_ID and not c.foreign_keys)]
    for c in fields:
        target = target_of(c)
        # staff references named after a role only list staff with that role
        role = c.name.replace("_id", "")
        if target in ROLES:
            role = target
        choices = CHOICES.get(c.name)
        if target:
            choices = options("staff" if table.name in ROLES else role if role in ROLES else target)
            if table.name == "bill" and c.name == "visit_id":
                taken = {str(r[0]) for r in query("SELECT visit_id FROM bill")[1]}
                if old:
                    taken.discard(str(old["visit_id"]))
                choices = [x for x in choices if x.split(" - ")[0] not in taken]
        if choices is not None and c.nullable:
            choices = [""] + choices
        required = not c.nullable and c.server_default is None
        widget = add_row(c.name.replace("_", " ").title() + (" *" if required else ""), choices)
        if old and old[c.name] is not None:
            value = show(old[c.name])
            if target:
                value = next((x for x in choices if x.split(" - ")[0] == value), value)
            widget.set(value) if choices is not None else widget.insert(0, value)
        widgets[c.name] = widget

    if not old:
        for field, label, _, _ in EXTRAS.get(table.name, []):
            choices = None
            if field == "role":
                choices = list(ROLES)
            elif field in ("doctor", "nurse"):
                choices = [""] + options(field)
            extra_widgets[field] = add_row(label, choices)

    def save():
        try:
            values = {}
            for c in fields:
                value = widgets[c.name].get().strip()
                if target_of(c):
                    value = value.split(" - ")[0]
                if value:
                    values[c.name] = value
                elif c.server_default is not None:
                    continue  # let the database use its default
                elif not c.nullable:
                    raise ValueError(c.name.replace("_", " ").title() + " is required.")
                else:
                    values[c.name] = None
            save_record(table, values, {k: w.get().strip() for k, w in extra_widgets.items()}, old)
        except (ValueError, SQLAlchemyError) as error:
            messagebox.showerror("Error", error_message(error), parent=win)
            return
        win.destroy()
        on_saved()

    buttons = ttk.Frame(body)
    buttons.grid(row=body.grid_size()[1], column=0, columnspan=2, pady=10)
    ttk.Button(buttons, text="Save", command=save).pack(side="left", padx=5)
    ttk.Button(buttons, text="Cancel", command=win.destroy).pack(side="left")


def make_page(notebook, title):
    frame = ttk.Frame(notebook, padding=10)
    notebook.add(frame, text=title)
    top = ttk.Frame(frame)
    top.pack(fill="x", pady=(0, 8))
    return frame, top


def make_tree(frame):
    area = ttk.Frame(frame)
    area.pack(fill="both", expand=True)
    tree = ttk.Treeview(area, show="headings", selectmode="browse")
    y = ttk.Scrollbar(area, orient="vertical", command=tree.yview)
    x = ttk.Scrollbar(area, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=y.set, xscrollcommand=x.set)
    tree.grid(row=0, column=0, sticky="nsew")
    y.grid(row=0, column=1, sticky="ns")
    x.grid(row=1, column=0, sticky="ew")
    area.rowconfigure(0, weight=1)
    area.columnconfigure(0, weight=1)
    return tree


def set_columns(tree, columns):
    tree["columns"] = columns
    for col in columns:
        tree.heading(col, text=col.replace("_", " ").title())
        tree.column(col, width=150, minwidth=90)


def table_page(notebook, table):
    frame, top = make_page(notebook, title_of(table.name))
    tree = make_tree(frame)
    columns = [c.name for c in table.columns]
    set_columns(tree, columns)
    search, column = tk.StringVar(), tk.StringVar(value="All columns")
    records, shown = [], {}

    def filter_rows(*_):
        tree.delete(*tree.get_children())
        shown.clear()
        needle = search.get().lower()
        for record, display in records:
            values = display if column.get() == "All columns" else [display[columns.index(column.get())]]
            if any(needle in v.lower() for v in values):
                shown[tree.insert("", "end", values=display)] = record

    def refresh():
        try:
            names = {c.name: {x.split(" - ")[0]: x for x in options(target_of(c))}
                     for c in table.columns if target_of(c)}
            with engine.connect() as conn:
                rows = conn.execute(select(table).order_by(*table.primary_key)).mappings().all()
        except SQLAlchemyError as error:
            messagebox.showerror("Database Error", error_message(error))
            return
        records[:] = [(dict(r), [names.get(c, {}).get(show(r[c]), show(r[c])) for c in columns]) for r in rows]
        filter_rows()

    def selected():
        if not tree.selection():
            messagebox.showwarning("No selection", "Select a record first.")
            return None
        return shown[tree.selection()[0]]

    def form(old=None):
        try:
            open_form(table, old, refresh)
        except SQLAlchemyError as error:
            messagebox.showerror("Database Error", error_message(error))

    def edit():
        record = selected()
        if record:
            form(record)

    def remove():
        record = selected()
        if not record or not messagebox.askyesno("Confirm delete", "Delete the selected record?"):
            return
        try:
            with engine.begin() as conn:
                conn.execute(delete(table).where(*[c == record[c.name] for c in table.primary_key]))
        except SQLAlchemyError as error:
            messagebox.showerror("Delete failed", error_message(error))
        refresh()

    ttk.Label(top, text="Search").pack(side="left")
    ttk.Entry(top, textvariable=search, width=28).pack(side="left", padx=5)
    ttk.Combobox(top, textvariable=column, values=["All columns"] + columns,
                 state="readonly", width=20).pack(side="left")
    search.trace_add("write", filter_rows)
    column.trace_add("write", filter_rows)
    for label, command in (("Refresh", refresh), ("Delete", remove), ("Edit", edit), ("+ Add", form)):
        ttk.Button(top, text=label, command=command).pack(side="right", padx=3)
    frame.refresh = refresh


def report_page(notebook, name, sql):
    frame, top = make_page(notebook, name)
    tree = make_tree(frame)

    def refresh():
        try:
            columns, rows = query(sql)
        except SQLAlchemyError as error:
            messagebox.showerror("Report Error", error_message(error))
            return
        tree.delete(*tree.get_children())
        set_columns(tree, columns)
        for row in rows:
            tree.insert("", "end", values=[show(v) for v in row])

    ttk.Button(top, text="Refresh", command=refresh).pack(side="right")
    frame.refresh = refresh


def dashboard_page(notebook):
    frame, top = make_page(notebook, "Dashboard")
    cards = ttk.Frame(frame)
    cards.pack(fill="x")
    values = {}
    for i, name in enumerate(STATS):
        card = ttk.LabelFrame(cards, text=name, padding=20)
        card.grid(row=i // 4, column=i % 4, sticky="nsew", padx=8, pady=8)
        cards.columnconfigure(i % 4, weight=1)
        values[name] = ttk.Label(card, font=("Arial", 22, "bold"))
        values[name].pack()

    def refresh():
        try:
            for name, sql in STATS.items():
                values[name].config(text=show(query(sql)[1][0][0]))
        except SQLAlchemyError as error:
            messagebox.showerror("Database Error", error_message(error))

    ttk.Button(top, text="Refresh", command=refresh).pack(side="right")
    frame.refresh = refresh


def build_app():
    root = tk.Tk()
    root.title("Emergency Department System")
    root.geometry("1150x700")
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Treeview", rowheight=28)
    tk.Label(root, text="Emergency Department System", bg="#17365d", fg="white",
             font=("Arial", 20, "bold"), pady=14).pack(fill="x")
    try:
        metadata.reflect(bind=engine)
    except SQLAlchemyError as error:
        messagebox.showerror("Connection Error", error_message(error))
        root.destroy()
        return None

    # Three groups keep the tabs readable
    main = ttk.Notebook(root)
    main.pack(fill="both", expand=True, padx=12, pady=12)
    dashboard_page(main)
    groups = {}
    for label in ("Records", "Related Records", "Reports"):
        groups[label] = ttk.Notebook(main)
        main.add(groups[label], text=label)
    for i, name in enumerate(ORDER):
        table_page(groups["Records" if i < 9 else "Related Records"], metadata.tables[name])
    for name, sql in REPORTS.items():
        report_page(groups["Reports"], name, sql)

    def refresh_visible(event):
        page = event.widget.nametowidget(event.widget.select())
        if isinstance(page, ttk.Notebook):
            page = page.nametowidget(page.select())
        page.refresh()

    for book in (main, *groups.values()):
        book.bind("<<NotebookTabChanged>>", refresh_visible)
    return root


if __name__ == "__main__":
    app = build_app()
    if app:
        app.mainloop()
    engine.dispose()
