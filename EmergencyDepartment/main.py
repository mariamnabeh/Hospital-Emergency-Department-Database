
import tkinter as tk
from tkinter import ttk, messagebox
from sqlalchemy import create_engine, URL, MetaData, select, insert, text
from sqlalchemy.exc import SQLAlchemyError

url = URL.create(
    "mysql+pymysql",
    username="root",
    password="vega",
    host="localhost",
    database="emergency_db"
)

engine = create_engine(url, pool_pre_ping=True)

root = tk.Tk()
root.title("Emergency Department System")
root.geometry("1150x700")

style = ttk.Style()
style.theme_use("clam")
style.configure("Treeview", rowheight=28)
style.configure("TNotebook.Tab", padding=(10, 8))

tk.Label(
    root, text="Emergency Department System",
    bg="#17365d", fg="white", font=("Arial", 20, "bold"),
    pady=16
).pack(fill="x")

notebook = ttk.Notebook(root)
notebook.pack(fill="both", expand=True, padx=12, pady=12)


# Display database tables
def build_page(table):
    frame = ttk.Frame(notebook, padding=12)
    notebook.add(frame, text=table.name.replace("_", " ").title())

    top = ttk.Frame(frame)
    top.pack(fill="x", pady=(0, 10))

    ttk.Label(
        top, text=table.name.replace("_", " ").title(),
        font=("Arial", 16, "bold")
    ).pack(side="left")

    area = ttk.Frame(frame)
    area.pack(fill="both", expand=True)

    cols = [c.name for c in table.columns]

    tree = ttk.Treeview(area, columns=cols, show="headings")

    y = ttk.Scrollbar(area, orient="vertical", command=tree.yview)
    x = ttk.Scrollbar(area, orient="horizontal", command=tree.xview)

    tree.configure(yscrollcommand=y.set, xscrollcommand=x.set)

    tree.grid(row=0, column=0, sticky="nsew")
    y.grid(row=0, column=1, sticky="ns")
    x.grid(row=1, column=0, sticky="ew")

    area.rowconfigure(0, weight=1)
    area.columnconfigure(0, weight=1)

    for col in cols:
        tree.heading(col, text=col.replace("_", " ").title())
        tree.column(col, width=145, minwidth=90)

    def refresh():
        try:
            with engine.connect() as conn:
                rows = conn.execute(select(table)).all()

            tree.delete(*tree.get_children())

            for row in rows:
                tree.insert(
                    "", "end",
                    values=["" if v is None else str(v) for v in row]
                )

        except SQLAlchemyError as e:
            messagebox.showerror("Database Error", str(e))

    # Add new record
    def add():
        win = tk.Toplevel(root)
        win.title("Add " + table.name)
        win.transient(root)
        win.grab_set()

        body = ttk.Frame(win, padding=18)
        body.pack(fill="both", expand=True)

        entries = {}

        fields = [
            c for c in table.columns
            if not c.primary_key or c.foreign_keys
        ]

        # Skip columns with automatic database defaults
        fields = [
            c for c in fields
            if not c.server_default
            and c.name not in ("assessed_at", "arrival_datetime", "bill_date")
        ]

        for i, c in enumerate(fields):
            required = not c.nullable and not c.server_default

            label = c.name.replace("_", " ").title()

            ttk.Label(
                body, text=label + (" *" if required else "")
            ).grid(row=i, column=0, sticky="w", padx=5, pady=5)

            if c.name == "gender":
                entry = ttk.Combobox(
                    body, values=["M", "F"], state="readonly"
                )
            else:
                entry = ttk.Entry(body, width=30)

            entry.grid(row=i, column=1, padx=5, pady=5)
            entries[c.name] = entry

        def save():
            try:
                values = {}

                for c in fields:
                    v = entries[c.name].get().strip()

                    if not v:
                        if not c.nullable and not c.server_default:
                            raise ValueError(c.name + " is required")

                        values[c.name] = None
                    else:
                        values[c.name] = v

                with engine.begin() as conn:
                    conn.execute(insert(table).values(**values))

            except (ValueError, SQLAlchemyError) as e:
                messagebox.showerror("Error", str(e), parent=win)
                return

            win.destroy()
            refresh()
            messagebox.showinfo("Saved", "Record saved successfully.")

        ttk.Button(
            body, text="Save", command=save
        ).grid(row=len(fields), column=0, pady=12)

        ttk.Button(
            body, text="Cancel", command=win.destroy
        ).grid(row=len(fields), column=1, pady=12)

    ttk.Button(top, text="+ Add", command=add).pack(side="right")

    ttk.Button(
        top, text="Refresh", command=refresh
    ).pack(side="right", padx=8)

    refresh()


# SQL JOIN Reports
reports = {
    "Patient Visits": """
        SELECT p.f_name, p.l_name, v.visit_id,
               v.arrival_datetime, v.chief_complaint
        FROM patient p
        JOIN visit v ON p.patient_id = v.patient_id
    """,

    "Visit Rooms": """
        SELECT v.visit_id, r.room_id, r.capacity
        FROM visit v
        LEFT JOIN room r ON v.room_id = r.room_id
    """,

    "Visit Doctors": """
        SELECT v.visit_id, p.f_name AS patient_name,
               s.f_name AS doctor_name, d.specialization
        FROM visit v
        JOIN patient p ON v.patient_id = p.patient_id
        JOIN visit_doctor vd ON v.visit_id = vd.visit_id
        JOIN doctor d ON vd.doctor_id = d.staff_id
        JOIN staff s ON d.staff_id = s.staff_id
    """,

    "Triage Reports": """
        SELECT v.visit_id, p.f_name, t.priority_level,
               t.blood_pressure, t.temperature, t.`condition`
        FROM triage t
        JOIN visit v ON t.visit_id = v.visit_id
        JOIN patient p ON v.patient_id = p.patient_id
    """,

    "Patient Bills": """
        SELECT b.bill_id, p.f_name, p.l_name,
               b.bill_date, b.total_amount
        FROM bill b
        JOIN visit v ON b.visit_id = v.visit_id
        JOIN patient p ON v.patient_id = p.patient_id
    """
}


# Display query results
def build_report(name, query):
    frame = ttk.Frame(notebook, padding=12)
    notebook.add(frame, text=name)

    top = ttk.Frame(frame)
    top.pack(fill="x", pady=(0, 10))

    ttk.Label(
        top, text=name,
        font=("Arial", 16, "bold")
    ).pack(side="left")

    area = ttk.Frame(frame)
    area.pack(fill="both", expand=True)

    tree = ttk.Treeview(area, show="headings")

    y = ttk.Scrollbar(area, orient="vertical", command=tree.yview)
    x = ttk.Scrollbar(area, orient="horizontal", command=tree.xview)

    tree.configure(yscrollcommand=y.set, xscrollcommand=x.set)

    tree.grid(row=0, column=0, sticky="nsew")
    y.grid(row=0, column=1, sticky="ns")
    x.grid(row=1, column=0, sticky="ew")

    area.rowconfigure(0, weight=1)
    area.columnconfigure(0, weight=1)

    def refresh():
        try:
            with engine.connect() as conn:
                result = conn.execute(text(query))

                columns = list(result.keys())
                rows = result.fetchall()

            tree.delete(*tree.get_children())

            tree["columns"] = columns

            for col in columns:
                tree.heading(col, text=col.replace("_", " ").title())
                tree.column(col, width=150, minwidth=90)

            for row in rows:
                tree.insert(
                    "", "end",
                    values=["" if v is None else str(v) for v in row]
                )

        except SQLAlchemyError as e:
            messagebox.showerror("Report Error", str(e))

    ttk.Button(
        top, text="Refresh", command=refresh
    ).pack(side="right")

    refresh()


# Connect database and build GUI
try:
    metadata = MetaData()
    metadata.reflect(bind=engine)

    order = [
        "patient", "patient_phone", "visit", "triage",
        "triage_need", "triage_lab_test", "staff", "doctor",
        "nurse", "receptionist", "room", "visit_doctor",
        "visit_nurse", "bill"
    ]

    for name in order:
        if name in metadata.tables:
            build_page(metadata.tables[name])

    # Add the five SQL reports
    for name, query in reports.items():
        build_report(name, query)

except SQLAlchemyError as e:
    messagebox.showerror("Connection Error", str(e))
    root.destroy()

else:
    root.mainloop()

finally:
    engine.dispose()
