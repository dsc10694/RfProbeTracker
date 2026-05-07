"""
RF Probe Tracker MVP
Desktop barcode-style tracking app for reusable RF probes.

Tech stack:
- Python
- Tkinter for desktop UI
- SQLite for local database

How barcode scanning works:
Most USB barcode scanners act like a keyboard. Click inside the barcode field,
scan the label, and the scanner types the barcode then presses Enter.
"""

import sqlite3
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox

DB_NAME = "rf_probe_tracker.db"


def connect_db():
    return sqlite3.connect(DB_NAME)


def initialize_database():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS probes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            barcode TEXT UNIQUE NOT NULL,
            vendor TEXT,
            probe_type TEXT NOT NULL,
            model_number TEXT,
            serial_number TEXT,
            status TEXT DEFAULT 'Active',
            total_sterilizations INTEGER DEFAULT 0,
            max_sterilizations INTEGER DEFAULT 20,
            date_added TEXT NOT NULL
        )
    """)

    # Adds vendor column to older databases if this app was already run before.
    cursor.execute("PRAGMA table_info(probes)")
    existing_columns = [column[1] for column in cursor.fetchall()]
    if "vendor" not in existing_columns:
        cursor.execute("ALTER TABLE probes ADD COLUMN vendor TEXT")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sterilization_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            probe_barcode TEXT NOT NULL,
            sterilized_at TEXT NOT NULL,
            operator_initials TEXT,
            sterilizer TEXT,
            load_number TEXT,
            count_after_cycle INTEGER NOT NULL,
            notes TEXT,
            FOREIGN KEY (probe_barcode) REFERENCES probes(barcode)
        )
    """)

    conn.commit()
    conn.close()


class RFProbeTrackerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("RF Probe Tracker")
        self.root.geometry("1100x650")

        initialize_database()
        self.build_ui()
        self.load_probe_table()
        self.load_history_table()

    def build_ui(self):
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.scan_frame = ttk.Frame(notebook)
        self.add_frame = ttk.Frame(notebook)
        self.probes_frame = ttk.Frame(notebook)
        self.history_frame = ttk.Frame(notebook)

        notebook.add(self.scan_frame, text="Scan / Sterilize")
        notebook.add(self.add_frame, text="Add Probe")
        notebook.add(self.probes_frame, text="All Probes")
        notebook.add(self.history_frame, text="History")

        self.build_scan_tab()
        self.build_add_tab()
        self.build_probes_tab()
        self.build_history_tab()

    def build_scan_tab(self):
        frame = self.scan_frame

        ttk.Label(frame, text="Scan Probe Barcode", font=("Arial", 18, "bold")).pack(pady=15)

        self.scan_barcode_var = tk.StringVar()
        barcode_entry = ttk.Entry(frame, textvariable=self.scan_barcode_var, font=("Arial", 16), width=35)
        barcode_entry.pack(pady=5)
        barcode_entry.bind("<Return>", lambda event: self.find_probe())
        barcode_entry.focus()

        ttk.Button(frame, text="Find Probe", command=self.find_probe).pack(pady=5)

        self.probe_info_label = ttk.Label(frame, text="No probe selected.", font=("Arial", 12), justify="left")
        self.probe_info_label.pack(pady=15)

        form = ttk.LabelFrame(frame, text="Sterilization Entry")
        form.pack(pady=10, padx=20, fill="x")

        self.operator_var = tk.StringVar()
        self.sterilizer_var = tk.StringVar()
        self.load_number_var = tk.StringVar()
        self.notes_var = tk.StringVar()

        ttk.Label(form, text="Operator Initials").grid(row=0, column=0, padx=8, pady=8, sticky="w")
        ttk.Entry(form, textvariable=self.operator_var).grid(row=0, column=1, padx=8, pady=8)

        ttk.Label(form, text="Sterilizer").grid(row=0, column=2, padx=8, pady=8, sticky="w")
        ttk.Entry(form, textvariable=self.sterilizer_var).grid(row=0, column=3, padx=8, pady=8)

        ttk.Label(form, text="Load Number").grid(row=1, column=0, padx=8, pady=8, sticky="w")
        ttk.Entry(form, textvariable=self.load_number_var).grid(row=1, column=1, padx=8, pady=8)

        ttk.Label(form, text="Notes").grid(row=1, column=2, padx=8, pady=8, sticky="w")
        ttk.Entry(form, textvariable=self.notes_var, width=35).grid(row=1, column=3, padx=8, pady=8)

        ttk.Button(frame, text="Record Sterilization Cycle", command=self.record_sterilization).pack(pady=15)

    def build_add_tab(self):
        frame = self.add_frame

        ttk.Label(frame, text="Add New RF Probe", font=("Arial", 18, "bold")).pack(pady=15)

        form = ttk.Frame(frame)
        form.pack(pady=10)

        self.add_barcode_var = tk.StringVar()
        self.add_vendor_var = tk.StringVar()
        self.add_type_var = tk.StringVar()
        self.add_model_var = tk.StringVar()
        self.add_serial_var = tk.StringVar()
        self.add_max_cycles_var = tk.StringVar(value="20")

        fields = [
            ("Barcode / Probe ID", self.add_barcode_var),
            ("Vendor", self.add_vendor_var),
            ("Probe Type", self.add_type_var),
            ("Model Number", self.add_model_var),
            ("Serial Number", self.add_serial_var),
            ("Max Sterilization Cycles", self.add_max_cycles_var),
        ]

        for row, (label, variable) in enumerate(fields):
            ttk.Label(form, text=label).grid(row=row, column=0, padx=8, pady=8, sticky="w")
            ttk.Entry(form, textvariable=variable, width=35).grid(row=row, column=1, padx=8, pady=8)

        ttk.Button(frame, text="Add Probe", command=self.add_probe).pack(pady=15)

    def build_probes_tab(self):
        frame = self.probes_frame

        ttk.Label(frame, text="All RF Probes", font=("Arial", 18, "bold")).pack(pady=10)

        columns = ("barcode", "vendor", "type", "model", "serial", "status", "cycles", "max_cycles", "date_added")
        self.probe_tree = ttk.Treeview(frame, columns=columns, show="headings", height=20)

        headings = {
            "barcode": "Barcode",
            "vendor": "Vendor",
            "type": "Type",
            "model": "Model",
            "serial": "Serial",
            "status": "Status",
            "cycles": "Cycles",
            "max_cycles": "Max",
            "date_added": "Date Added",
        }

        for column in columns:
            self.probe_tree.heading(column, text=headings[column])
            self.probe_tree.column(column, width=115)

        self.probe_tree.pack(fill="both", expand=True, padx=10, pady=10)

        ttk.Button(frame, text="Refresh", command=self.load_probe_table).pack(pady=5)

    def build_history_tab(self):
        frame = self.history_frame

        ttk.Label(frame, text="Sterilization History", font=("Arial", 18, "bold")).pack(pady=10)

        columns = ("barcode", "date", "operator", "sterilizer", "load", "count", "notes")
        self.history_tree = ttk.Treeview(frame, columns=columns, show="headings", height=20)

        headings = {
            "barcode": "Barcode",
            "date": "Date/Time",
            "operator": "Operator",
            "sterilizer": "Sterilizer",
            "load": "Load #",
            "count": "Count After",
            "notes": "Notes",
        }

        for column in columns:
            self.history_tree.heading(column, text=headings[column])
            self.history_tree.column(column, width=130)

        self.history_tree.pack(fill="both", expand=True, padx=10, pady=10)

        ttk.Button(frame, text="Refresh", command=self.load_history_table).pack(pady=5)

    def add_probe(self):
        barcode = self.add_barcode_var.get().strip()
        vendor = self.add_vendor_var.get().strip()
        probe_type = self.add_type_var.get().strip()
        model = self.add_model_var.get().strip()
        serial = self.add_serial_var.get().strip()

        try:
            max_cycles = int(self.add_max_cycles_var.get().strip())
        except ValueError:
            messagebox.showerror("Invalid Input", "Max sterilization cycles must be a number.")
            return

        if not barcode or not probe_type:
            messagebox.showerror("Missing Info", "Barcode and Probe Type are required.")
            return

        conn = connect_db()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                INSERT INTO probes (
                    barcode, vendor, probe_type, model_number, serial_number,
                    max_sterilizations, date_added
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (barcode, vendor, probe_type, model, serial, max_cycles, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

            conn.commit()
            messagebox.showinfo("Success", f"Probe {barcode} added successfully.")

            self.add_barcode_var.set("")
            self.add_vendor_var.set("")
            self.add_type_var.set("")
            self.add_model_var.set("")
            self.add_serial_var.set("")
            self.add_max_cycles_var.set("20")

            self.load_probe_table()

        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate Barcode", "A probe with this barcode already exists.")
        finally:
            conn.close()

    def find_probe(self):
        barcode = self.scan_barcode_var.get().strip()

        if not barcode:
            messagebox.showerror("Missing Barcode", "Scan or enter a barcode first.")
            return

        conn = connect_db()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT barcode, vendor, probe_type, model_number, serial_number, status,
                   total_sterilizations, max_sterilizations
            FROM probes
            WHERE barcode = ?
        """, (barcode,))

        probe = cursor.fetchone()
        conn.close()

        if not probe:
            self.probe_info_label.config(text="Probe not found.")
            messagebox.showwarning("Not Found", f"No probe found for barcode: {barcode}")
            return

        barcode, vendor, probe_type, model, serial, status, cycles, max_cycles = probe
        remaining = max_cycles - cycles

        warning = ""

        if remaining <= 0:
            warning = (
                "\nWARNING: This probe is past the manufacturer validated "
                "20-cycle limit. Add inspection/review notes before continued use."
            )

        elif remaining <= 5:
            warning = (
                "\nCAUTION: This probe is close to the manufacturer "
                "validated 20-cycle limit."
            )

        info = (
            f"Barcode: {barcode}\n"
            f"Vendor: {vendor or 'N/A'}\n"
            f"Type: {probe_type}\n"
            f"Model: {model or 'N/A'}\n"
            f"Serial: {serial or 'N/A'}\n"
            f"Status: {status}\n"
            f"Total Sterilizations: {cycles}\n"
            f"Max Sterilizations: {max_cycles}\n"
            f"Remaining Cycles: {remaining}"
            f"{warning}"
        )

        self.probe_info_label.config(text=info)

    def record_sterilization(self):
        barcode = self.scan_barcode_var.get().strip()

        if not barcode:
            messagebox.showerror("Missing Barcode", "Scan or enter a barcode first.")
            return

        conn = connect_db()
        cursor = conn.cursor()

        cursor.execute("SELECT total_sterilizations, max_sterilizations FROM probes WHERE barcode = ?", (barcode,))
        result = cursor.fetchone()

        if not result:
            conn.close()
            messagebox.showerror("Not Found", "Probe not found. Add it first.")
            return

        current_count, max_cycles = result
        new_count = current_count + 1

        if new_count > max_cycles:
            confirm = messagebox.askyesno(
                "Max Cycles Exceeded",
                "This probe is past the manufacturer validated cycle count. Record anyway and make sure review/inspection notes are documented?"
            )
            if not confirm:
                conn.close()
                return

        cursor.execute("""
            UPDATE probes
            SET total_sterilizations = ?
            WHERE barcode = ?
        """, (new_count, barcode))

        cursor.execute("""
            INSERT INTO sterilization_logs (
                probe_barcode, sterilized_at, operator_initials, sterilizer,
                load_number, count_after_cycle, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            barcode,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            self.operator_var.get().strip(),
            self.sterilizer_var.get().strip(),
            self.load_number_var.get().strip(),
            new_count,
            self.notes_var.get().strip(),
        ))

        conn.commit()
        conn.close()

        messagebox.showinfo("Recorded", f"Sterilization recorded. New count: {new_count}")
        self.find_probe()
        self.load_probe_table()
        self.load_history_table()

    def load_probe_table(self):
        for row in self.probe_tree.get_children():
            self.probe_tree.delete(row)

        conn = connect_db()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT barcode, vendor, probe_type, model_number, serial_number, status,
                   total_sterilizations, max_sterilizations, date_added
            FROM probes
            ORDER BY vendor, barcode
        """)

        for row in cursor.fetchall():
            self.probe_tree.insert("", "end", values=row)

        conn.close()

    def load_history_table(self):
        for row in self.history_tree.get_children():
            self.history_tree.delete(row)

        conn = connect_db()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT probe_barcode, sterilized_at, operator_initials, sterilizer,
                   load_number, count_after_cycle, notes
            FROM sterilization_logs
            ORDER BY sterilized_at DESC
        """)

        for row in cursor.fetchall():
            self.history_tree.insert("", "end", values=row)

        conn.close()


if __name__ == "__main__":
    root = tk.Tk()
    app = RFProbeTrackerApp(root)
    root.mainloop()
