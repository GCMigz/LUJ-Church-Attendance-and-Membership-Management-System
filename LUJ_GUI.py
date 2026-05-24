import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from datetime import datetime
import sqlite3
from datetime import datetime, timedelta
from typing import Optional
import calendar
import os
import json

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_NAME = os.path.join(SCRIPT_DIR, "lujsv_attendance.db")
DATABASE_CONFIG_FILE = os.path.join(SCRIPT_DIR, "database_config.json")
DB_NAME = DEFAULT_DB_NAME


def get_connection():
    """Create and return a database connection."""
    global DB_NAME
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def get_database_display_name():
    return os.path.basename(DB_NAME)


def set_database(path: str):
    """Switch the active database file."""
    global DB_NAME
    DB_NAME = path


def save_database_config():
    try:
        with open(DATABASE_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({"last_database": DB_NAME}, f)
    except Exception:
        pass


def load_database_config():
    global DB_NAME
    if os.path.exists(DATABASE_CONFIG_FILE):
        try:
            with open(DATABASE_CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
            db_path = config.get("last_database")
            if db_path and os.path.exists(db_path):
                DB_NAME = db_path
        except Exception:
            pass


def initialize_database():
    """Create all necessary tables if they don't exist."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Members table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            contact TEXT,
            birthday DATE,
            age INTEGER,
            address TEXT,
            cell_leader TEXT,
            invited_by TEXT,
            date_added DATE DEFAULT CURRENT_DATE,
            active INTEGER DEFAULT 1
        )
    """)
    
    # Ministries table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ministries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    """)
    
    # Member ministries junction table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS member_ministries (
            member_id INTEGER NOT NULL,
            ministry_id INTEGER NOT NULL,
            FOREIGN KEY (member_id) REFERENCES members(id),
            FOREIGN KEY (ministry_id) REFERENCES ministries(id),
            PRIMARY KEY (member_id, ministry_id)
        )
    """)
    
    # Events table (includes regular Sunday services and special events)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            date DATE NOT NULL,
            event_type TEXT NOT NULL,  -- 'sunday_service' or 'special_event'
            service_time TEXT,  -- 'first' (8-10AM), 'second' (10:30-12:30PM), or NULL for special events
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Attendance table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id INTEGER NOT NULL,
            event_id INTEGER NOT NULL,
            status TEXT NOT NULL,  -- 'present', 'absent', 'unmarked'
            first_service_attended INTEGER DEFAULT 0,  -- Boolean: 1 or 0
            second_service_attended INTEGER DEFAULT 0,  -- Boolean: 1 or 0
            marked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (member_id) REFERENCES members(id),
            FOREIGN KEY (event_id) REFERENCES events(id),
            UNIQUE(member_id, event_id)
        )
    """)
    
    # Newcomer tracking table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS newcomer_tracking (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id INTEGER NOT NULL,
            event_id INTEGER NOT NULL,
            attendance_count INTEGER DEFAULT 1,
            first_attendance_date DATE,
            second_attendance_date DATE,
            FOREIGN KEY (member_id) REFERENCES members(id),
            FOREIGN KEY (event_id) REFERENCES events(id),
            UNIQUE(member_id)
        )
    """)
    
    # Insert default ministries if not exist
    ministries = [
        "Sunday School Teachers",
        "Dance Ministry",
        "Worship Team",
        "Ladies and Mens Ministry",
        "Young Couples Ministry",
        "Ushering Ministry",
        "Ablaze Youth Ministry",
        "Young Pro Ministry",
        "Sunday School: Pre-school Student",
        "Sunday School: Primary Student",
        "Sunday School: Intermediate Student"
    ]
    
    for ministry in ministries:
        cursor.execute("INSERT OR IGNORE INTO ministries (name) VALUES (?)", (ministry,))
    
    # Database migration: add new columns if they don't exist
    try:
        cursor.execute("ALTER TABLE members ADD COLUMN birthday DATE")
    except sqlite3.OperationalError:
        pass
    
    try:
        cursor.execute("ALTER TABLE members ADD COLUMN cell_leader TEXT")
    except sqlite3.OperationalError:
        pass
    
    try:
        cursor.execute("ALTER TABLE members ADD COLUMN age INTEGER")
    except sqlite3.OperationalError:
        pass
    
    try:
        cursor.execute("ALTER TABLE members ADD COLUMN invited_by TEXT")
    except sqlite3.OperationalError:
        pass
    
    conn.commit()
    conn.close()


def calculate_age(birthday_str):
    """Calculate age from birthday string."""
    if not birthday_str:
        return None
    try:
        birthday = datetime.strptime(birthday_str, "%Y-%m-%d")
        today = datetime.now()
        age = today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day))
        return age
    except ValueError:
        return None


def add_member(name: str, contact: str = None, birthday: str = None, age: int = None, address: str = None, cell_leader: str = None, invited_by: str = None, ministries: list = None) -> int:
    """Add a new member to the database."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO members (name, contact, birthday, age, address, cell_leader, invited_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (name, contact, birthday, age, address, cell_leader, invited_by)
    )
    member_id = cursor.lastrowid
    
    # Add ministries if provided
    if ministries:
        for ministry_name in ministries:
            cursor.execute("SELECT id FROM ministries WHERE name = ?", (ministry_name,))
            ministry_row = cursor.fetchone()
            if ministry_row:
                cursor.execute("INSERT INTO member_ministries (member_id, ministry_id) VALUES (?, ?)", 
                             (member_id, ministry_row['id']))
    
    conn.commit()
    conn.close()
    return member_id


def delete_member(member_id: int) -> bool:
    """Soft delete a member (mark as inactive)."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE members SET active = 0 WHERE id = ?",
        (member_id,)
    )
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0


def update_member(member_id: int, name: str = None, contact: str = None, birthday: str = None, age: int = None, address: str = None, cell_leader: str = None, invited_by: str = None, ministries: list = None) -> bool:
    """Update member information."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Build update query dynamically
    updates = []
    params = []
    if name is not None:
        updates.append("name = ?")
        params.append(name)
    if contact is not None:
        updates.append("contact = ?")
        params.append(contact)
    if birthday is not None:
        updates.append("birthday = ?")
        params.append(birthday)
    if age is not None:
        updates.append("age = ?")
        params.append(age)
    if address is not None:
        updates.append("address = ?")
        params.append(address)
    if cell_leader is not None:
        updates.append("cell_leader = ?")
        params.append(cell_leader)
    if invited_by is not None:
        updates.append("invited_by = ?")
        params.append(invited_by)
    
    if updates:
        params.append(member_id)
        query = f"UPDATE members SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(query, params)
    
    # Update ministries if provided
    if ministries is not None:
        # Remove existing ministries
        cursor.execute("DELETE FROM member_ministries WHERE member_id = ?", (member_id,))
        # Add new ministries
        for ministry_name in ministries:
            cursor.execute("SELECT id FROM ministries WHERE name = ?", (ministry_name,))
            ministry_row = cursor.fetchone()
            if ministry_row:
                cursor.execute("INSERT INTO member_ministries (member_id, ministry_id) VALUES (?, ?)", 
                             (member_id, ministry_row['id']))
    
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0


def search_members(search_term: str, include_inactive: bool = False) -> list:
    """Search members by name or contact."""
    conn = get_connection()
    cursor = conn.cursor()
    
    if include_inactive:
        cursor.execute("SELECT * FROM members WHERE name LIKE ? OR contact LIKE ?", (f"%{search_term}%", f"%{search_term}%"))
    else:
        cursor.execute("SELECT * FROM members WHERE active = 1 AND (name LIKE ? OR contact LIKE ?)", (f"%{search_term}%", f"%{search_term}%"))
    
    members = [dict(row) for row in cursor.fetchall()]
    
    # Add ministries and age to each member
    for member in members:
        member['ministries'] = get_member_ministries(member['id'])
        member['age'] = member.get('age') if member.get('age') is not None else calculate_age(member.get('birthday'))
    
    conn.close()
    return members


def get_all_members(include_inactive: bool = False) -> list:
    """Retrieve all members."""
    conn = get_connection()
    cursor = conn.cursor()
    
    if include_inactive:
        cursor.execute("SELECT * FROM members ORDER BY name")
    else:
        cursor.execute("SELECT * FROM members WHERE active = 1 ORDER BY name")
    
    members = [dict(row) for row in cursor.fetchall()]
    
    # Add ministries and age to each member
    for member in members:
        member['ministries'] = get_member_ministries(member['id'])
        member['age'] = member.get('age') if member.get('age') is not None else calculate_age(member.get('birthday'))
    
    conn.close()
    return members


def get_member_ministries(member_id: int) -> list:
    """Get list of ministry names for a member."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT m.name FROM ministries m
        JOIN member_ministries mm ON m.id = mm.ministry_id
        WHERE mm.member_id = ?
        ORDER BY m.name
    """, (member_id,))
    
    ministries = [row['name'] for row in cursor.fetchall()]
    conn.close()
    return ministries


def get_all_ministries() -> list:
    """Get all available ministries."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM ministries ORDER BY name")
    ministries = [row['name'] for row in cursor.fetchall()]
    conn.close()
    return ministries


def get_member_absent_events(member_id: int) -> list:
    """Get events where a member was absent."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute(
        """SELECT e.name, e.date, e.event_type
           FROM events e
           JOIN attendance a ON e.id = a.event_id
           WHERE a.member_id = ? AND a.status = 'absent'
           ORDER BY e.date DESC""",
        (member_id,)
    )
    
    events = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return events


def get_members_with_absences(threshold: int = 5) -> list:
    """Get members with specified number of absences."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute(
        """SELECT m.id, m.name,
            COUNT(DISTINCT CASE WHEN a.status = 'absent' THEN a.event_id END) as absence_count,
            GROUP_CONCAT(min.name) as ministries
           FROM members m
           LEFT JOIN attendance a ON m.id = a.member_id
           LEFT JOIN member_ministries mm ON m.id = mm.member_id
           LEFT JOIN ministries min ON mm.ministry_id = min.id
           WHERE m.active = 1
           GROUP BY m.id
           HAVING absence_count >= ?
           ORDER BY absence_count DESC""",
        (threshold,)
    )
    
    result = []
    for row in cursor.fetchall():
        result.append({
            'id': row['id'],
            'name': row['name'],
            'absence_count': row['absence_count'],
            'ministries': row['ministries'].split(',') if row['ministries'] else []
        })
    
    conn.close()
    return result


def get_members_with_most_absences(limit: int = 5) -> list:
    """Get members with the highest absence counts."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute(
        """SELECT m.id, m.name,
            COUNT(DISTINCT CASE WHEN a.status = 'absent' THEN a.event_id END) as absence_count
           FROM members m
           LEFT JOIN attendance a ON m.id = a.member_id
           WHERE m.active = 1
           GROUP BY m.id
           HAVING absence_count > 0
           ORDER BY absence_count DESC
           LIMIT ?""",
        (limit,)
    )
    
    result = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return result


def get_events(include_past: bool = False) -> list:
    """Get all events."""
    conn = get_connection()
    cursor = conn.cursor()
    
    if include_past:
        cursor.execute("SELECT * FROM events ORDER BY date DESC, service_time")
    else:
        cursor.execute("SELECT * FROM events WHERE date >= date('now') ORDER BY date, service_time")
    
    events = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return events


def search_events(search_term: str, include_past: bool = False) -> list:
    """Search events by name."""
    conn = get_connection()
    cursor = conn.cursor()
    
    if include_past:
        cursor.execute("SELECT * FROM events WHERE name LIKE ? ORDER BY date DESC", (f"%{search_term}%",))
    else:
        cursor.execute("SELECT * FROM events WHERE date >= date('now') AND name LIKE ? ORDER BY date", (f"%{search_term}%",))
    
    events = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return events


def create_special_event(name: str, date: datetime) -> int:
    """Create a special event."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO events (name, date, event_type) VALUES (?, ?, 'special_event')",
        (name, date.strftime("%Y-%m-%d"))
    )
    event_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return event_id


def create_sunday_service(date: datetime, service_time: str) -> int:
    """Create a Sunday service."""
    service_name = f"Sunday Service - {service_time.title()} Service"
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO events (name, date, event_type, service_time) VALUES (?, ?, 'sunday_service', ?)",
        (service_name, date.strftime("%Y-%m-%d"), service_time)
    )
    event_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return event_id


def update_event(event_id: int, name: str = None, date: datetime = None) -> bool:
    """Update event information."""
    conn = get_connection()
    cursor = conn.cursor()
    
    updates = []
    params = []
    if name is not None:
        updates.append("name = ?")
        params.append(name)
    if date is not None:
        updates.append("date = ?")
        params.append(date.strftime("%Y-%m-%d"))
    
    if updates:
        params.append(event_id)
        query = f"UPDATE events SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(query, params)
        affected = cursor.rowcount
    else:
        affected = 0
    
    conn.commit()
    conn.close()
    return affected > 0


def delete_event(event_id: int) -> bool:
    """Delete an event and cascade delete any associated attendance records."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Delete attendance records first (cascade delete)
    cursor.execute("DELETE FROM attendance WHERE event_id = ?", (event_id,))
    
    # Then delete the event
    cursor.execute("DELETE FROM events WHERE id = ?", (event_id,))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0


def mark_attendance(member_id: int, event_id: int, status: str) -> bool:
    """Mark attendance for a member at an event."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute(
        "INSERT INTO attendance (member_id, event_id, status) VALUES (?, ?, ?) ON CONFLICT(member_id, event_id) DO UPDATE SET status = ?",
        (member_id, event_id, status, status)
    )
    
    # Update newcomer tracking (pass cursor to avoid nested connections)
    update_newcomer_tracking(member_id, event_id, status == 'present', cursor)
    
    conn.commit()
    conn.close()
    return True


def update_service_attendance(member_id: int, event_id: int, first_service: bool, second_service: bool) -> bool:
    """Update service attendance for a member at an event."""
    status = 'present' if (first_service or second_service) else 'absent'
    
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute(
            """INSERT INTO attendance (member_id, event_id, status, first_service_attended, second_service_attended, marked_at)
               VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(member_id, event_id)
               DO UPDATE SET status = ?, first_service_attended = ?, second_service_attended = ?, marked_at = CURRENT_TIMESTAMP""",
            (member_id, event_id, status, int(first_service), int(second_service), status, int(first_service), int(second_service))
        )
        
        # Update newcomer tracking (pass cursor to avoid nested connections)
        update_newcomer_tracking(member_id, event_id, status == 'present', cursor)
        
        conn.commit()
        success = True
    except sqlite3.Error as e:
        print(f"Error updating service attendance: {e}")
        success = False
    finally:
        conn.close()
    
    return success


def sync_newcomer_tracking(member_id: int, cursor=None):
    """Sync newcomer tracking for a single member based on current attendance."""
    own_conn = False
    if cursor is None:
        conn = get_connection()
        cursor = conn.cursor()
        own_conn = True

    # Count all present attendances for this member
    cursor.execute(
        "SELECT COUNT(*) AS present_count FROM attendance WHERE member_id = ? AND status = 'present'",
        (member_id,)
    )
    row = cursor.fetchone()
    present_count = row['present_count'] if row else 0

    if present_count == 0:
        cursor.execute("DELETE FROM newcomer_tracking WHERE member_id = ?", (member_id,))
        if own_conn:
            conn.commit()
            conn.close()
        return

    cursor.execute(
        "SELECT e.date FROM attendance a JOIN events e ON a.event_id = e.id "
        "WHERE a.member_id = ? AND a.status = 'present' "
        "ORDER BY e.date, e.id LIMIT 1",
        (member_id,)
    )
    first_row = cursor.fetchone()
    first_date = first_row['date'] if first_row else None

    second_date = None
    if present_count >= 2:
        cursor.execute(
            "SELECT e.date FROM attendance a JOIN events e ON a.event_id = e.id "
            "WHERE a.member_id = ? AND a.status = 'present' "
            "ORDER BY e.date, e.id LIMIT 1 OFFSET 1",
            (member_id,)
        )
        second_row = cursor.fetchone()
        second_date = second_row['date'] if second_row else None

    cursor.execute(
        "SELECT e.id FROM attendance a JOIN events e ON a.event_id = e.id "
        "WHERE a.member_id = ? AND a.status = 'present' "
        "ORDER BY e.date DESC, e.id DESC LIMIT 1",
        (member_id,)
    )
    latest_row = cursor.fetchone()
    latest_event_id = latest_row['id'] if latest_row else None

    cursor.execute("SELECT id FROM newcomer_tracking WHERE member_id = ?", (member_id,))
    existing = cursor.fetchone()
    if existing:
        cursor.execute(
            "UPDATE newcomer_tracking SET event_id = ?, attendance_count = ?, first_attendance_date = ?, second_attendance_date = ? "
            "WHERE member_id = ?",
            (latest_event_id, present_count, first_date, second_date, member_id)
        )
    else:
        cursor.execute(
            "INSERT INTO newcomer_tracking (member_id, event_id, attendance_count, first_attendance_date, second_attendance_date) "
            "VALUES (?, ?, ?, ?, ?)",
            (member_id, latest_event_id, present_count, first_date, second_date)
        )

    if own_conn:
        conn.commit()
        conn.close()


def rebuild_newcomer_tracking(cursor=None):
    """Rebuild the newcomer tracking table from current attendance data."""
    own_conn = False
    if cursor is None:
        conn = get_connection()
        cursor = conn.cursor()
        own_conn = True

    cursor.execute("DELETE FROM newcomer_tracking")
    cursor.execute("SELECT DISTINCT member_id FROM attendance")
    for row in cursor.fetchall():
        sync_newcomer_tracking(row['member_id'], cursor)

    if own_conn:
        conn.commit()
        conn.close()


def update_newcomer_tracking(member_id: int, event_id: int, is_present: bool, cursor=None):
    """Update newcomer tracking for a member at an event."""
    # Always recalculate tracking based on current attendance data.
    sync_newcomer_tracking(member_id, cursor)


def reset_database() -> bool:
    """Reset annual tracking by clearing attendance and events only."""
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        # Delete tracking data while preserving member and ministry records
        cursor.execute("DELETE FROM attendance")
        cursor.execute("DELETE FROM newcomer_tracking")
        cursor.execute("DELETE FROM events")
        
        conn.commit()
        success = True
        print("Annual tracking reset successfully. Attendance and events cleared.")
    except sqlite3.Error as e:
        print(f"Error resetting database: {e}")
        success = False
    finally:
        conn.close()
    
    return success


def auto_setup_sunday_services(weeks_ahead: int) -> int:
    """Auto-create Sunday services for the specified number of weeks ahead."""
    from datetime import timedelta
    
    conn = get_connection()
    cursor = conn.cursor()
    
    today = datetime.now().date()
    created_count = 0
    
    # Find next Sunday
    days_until_sunday = (6 - today.weekday()) % 7
    if days_until_sunday == 0:
        days_until_sunday = 7  # If today is Sunday, start from next Sunday
    
    current_sunday = today + timedelta(days=days_until_sunday)
    
    # Create services for each Sunday
    for week in range(weeks_ahead):
        sunday_date = current_sunday + timedelta(weeks=week)
        
        # Check if services already exist for this date
        cursor.execute("SELECT COUNT(*) as count FROM events WHERE date = ? AND event_type = 'sunday_service'", 
                      (sunday_date.strftime("%Y-%m-%d"),))
        existing_count = cursor.fetchone()['count']
        
        if existing_count == 0:
            cursor.execute(
                "INSERT INTO events (name, date, event_type) VALUES (?, ?, 'sunday_service')",
                ("Sunday Service", sunday_date.strftime("%Y-%m-%d"))
            )
            created_count += 1
    
    conn.commit()
    conn.close()
    return created_count


class LUJAttendanceGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("LUJSV Church Attendance System")
        self.root.geometry("1000x700")

        # Create header with clock
        header_frame = ttk.Frame(root)
        header_frame.pack(fill=tk.X, padx=10, pady=5)
        
        title_label = ttk.Label(header_frame, text="LUJSV Church Attendance System", font=("Arial", 14, "bold"))
        title_label.pack(side=tk.LEFT)
        
        self.db_label = ttk.Label(header_frame, text=f"Database: {get_database_display_name()}", font=("Arial", 10))
        self.db_label.pack(side=tk.RIGHT, padx=5)

        switch_db_button = ttk.Button(header_frame, text="Switch Database", command=self.select_database_dialog)
        switch_db_button.pack(side=tk.RIGHT, padx=5)
        
        reset_button = ttk.Button(header_frame, text="Reset Attendance/Events", command=self.reset_database)
        reset_button.pack(side=tk.RIGHT, padx=5)
        
        self.clock_label = ttk.Label(header_frame, text="", font=("Arial", 12), foreground="darkblue")
        self.clock_label.pack(side=tk.RIGHT)
        
        # Start clock update
        self.update_clock()

        # Create main notebook for tabs
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Load last selected database and ensure tables exist
        load_database_config()
        initialize_database()
        self.update_database_label()

        # Create tabs
        self.create_members_attendance_tab()
        self.create_calendar_tab()

    def update_clock(self):
        """Update the clock display every second."""
        now = datetime.now()
        time_str = now.strftime("%a, %b %d, %Y  %H:%M:%S")
        self.clock_label.config(text=time_str)
        self.root.after(1000, self.update_clock)

    def reset_database(self):
        """Reset annual tracking by deleting attendance and event records only."""
        if messagebox.askyesno("Confirm Reset", "Reset annual attendance tracking? This will clear all attendance records and events, but keep members and ministry assignments."):
            if reset_database():
                messagebox.showinfo("Success", "Attendance and events have been reset. Member records are preserved.")
                # Refresh the GUI to show updated data
                self.refresh_all_data()
            else:
                messagebox.showerror("Error", "Failed to reset attendance and events.")

    def refresh_all_data(self):
        """Refresh all data displays after database changes."""
        # Refresh members
        self.refresh_members()
        
        # Refresh events
        self.refresh_events()
        self.refresh_event_combo()
        
        # Refresh calendar
        self.update_calendar()
        self.load_day_events()
        
        # Clear attendance tree
        for item in self.attendance_tree.get_children():
            self.attendance_tree.delete(item)
        
        # Clear report
        self.report_text.delete(1.0, tk.END)

    def update_database_label(self):
        self.db_label.config(text=f"Database: {get_database_display_name()}")

    def select_database_dialog(self):
        """Prompt the user to choose or create a database file."""
        # Create custom dialog
        dialog = tk.Toplevel(self.root)
        dialog.title("Switch Database")
        dialog.geometry("400x200")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)

        # Center the dialog
        dialog.geometry("+{}+{}".format(
            self.root.winfo_x() + (self.root.winfo_width() // 2) - 200,
            self.root.winfo_y() + (self.root.winfo_height() // 2) - 100
        ))

        # Question label
        ttk.Label(dialog, text="Would you like to open an existing database file?\n\nChoose 'Open Existing' to select a file.\nChoose 'Create New' to create a new database.",
                 justify=tk.CENTER).pack(pady=20, padx=20)

        # Buttons frame
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(pady=10)

        result = {'choice': None}

        def on_open_existing():
            result['choice'] = 'open'
            dialog.destroy()

        def on_create_new():
            result['choice'] = 'create'
            dialog.destroy()

        def on_cancel():
            result['choice'] = None
            dialog.destroy()

        # Handle X button
        dialog.protocol("WM_DELETE_WINDOW", on_cancel)

        ttk.Button(btn_frame, text="Open Existing", command=on_open_existing).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="Create New", command=on_create_new).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="Cancel", command=on_cancel).pack(side=tk.LEFT, padx=10)

        # Wait for dialog to close
        dialog.wait_window()

        choice = result['choice']
        if not choice:
            return

        if choice == 'open':
            file_path = filedialog.askopenfilename(
                title="Open Attendance Database",
                filetypes=[("SQLite Database", "*.db *.sqlite *.sqlite3"), ("All Files", "*")]
            )
        else:
            file_path = filedialog.asksaveasfilename(
                title="Create Attendance Database",
                defaultextension=".db",
                filetypes=[("SQLite Database", "*.db *.sqlite *.sqlite3"), ("All Files", "*")]
            )

        if not file_path:
            return

        set_database(file_path)
        initialize_database()
        save_database_config()
        self.update_database_label()
        self.refresh_all_data()
        messagebox.showinfo("Database Switched", f"Now using database:\n{file_path}")

    def create_members_attendance_tab(self):
        """Create combined members and attendance tab with reports."""
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="Members & Attendance")

        # Create a paned window for left (members/attendance) and right (reports) panels
        paned = ttk.PanedWindow(frame, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # LEFT PANEL - Members and Attendance Management
        left_panel = ttk.Frame(paned)
        paned.add(left_panel, weight=2)

        # Search frame for members
        search_frame = ttk.Frame(left_panel)
        search_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Label(search_frame, text="Search Members:").pack(side=tk.LEFT, padx=5)
        self.member_search_var = tk.StringVar()
        self.member_search_var.trace("w", self.on_member_search)
        search_entry = ttk.Entry(search_frame, textvariable=self.member_search_var)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        ttk.Button(search_frame, text="Clear", command=self.clear_member_search).pack(side=tk.RIGHT, padx=5)

        # Event selection frame
        event_frame = ttk.LabelFrame(left_panel, text="Select Event for Attendance")
        event_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Label(event_frame, text="Event:").pack(side=tk.LEFT, padx=5)
        self.event_var = tk.StringVar()
        self.event_combo = ttk.Combobox(event_frame, textvariable=self.event_var, state="readonly")
        self.event_combo.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.event_combo.bind("<<ComboboxSelected>>", self.on_event_selected)

        # Attendance search frame
        attendance_search_frame = ttk.Frame(left_panel)
        attendance_search_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Label(attendance_search_frame, text="Search Attendance:").pack(side=tk.LEFT, padx=5)
        self.attendance_search_var = tk.StringVar()
        self.attendance_search_var.trace("w", self.on_attendance_search)
        attendance_search_entry = ttk.Entry(attendance_search_frame, textvariable=self.attendance_search_var)
        attendance_search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        ttk.Button(attendance_search_frame, text="Clear", command=self.clear_attendance_search).pack(side=tk.RIGHT, padx=5)

        # Attendance marking area
        attendance_frame = ttk.LabelFrame(left_panel, text="Mark Attendance")
        attendance_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Treeview for attendance with service checkboxes
        columns = ("Name", "1st Service", "2nd Service", "Absent", "Status")
        self.attendance_tree = ttk.Treeview(attendance_frame, columns=columns, show="headings", height=12)

        for col in columns:
            self.attendance_tree.heading(col, text=col)
            if col == "Name":
                self.attendance_tree.column(col, width=120)
            elif col == "Status":
                self.attendance_tree.column(col, width=80)
            else:
                self.attendance_tree.column(col, width=70)

        scrollbar = ttk.Scrollbar(attendance_frame, orient=tk.VERTICAL, command=self.attendance_tree.yview)
        self.attendance_tree.configure(yscrollcommand=scrollbar.set)

        self.attendance_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Bind click event to toggle service attendance
        self.attendance_tree.bind('<ButtonRelease-1>', self.toggle_service_attendance)

        # Attendance buttons
        attendance_btn_frame = ttk.Frame(attendance_frame)
        attendance_btn_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Button(attendance_btn_frame, text="Mark All Unmarked as Absent", command=self.mark_all_unmarked_absent).pack(side=tk.LEFT, padx=5)

        # RIGHT PANEL - Activity Report
        right_panel = ttk.Frame(paned)
        paned.add(right_panel, weight=1)

        report_title = ttk.Label(right_panel, text="Activity Report", font=("Arial", 10, "bold"))
        report_title.pack(fill=tk.X, padx=5, pady=5)

        self.report_text = tk.Text(right_panel, wrap=tk.WORD, height=30, width=40)
        scrollbar2 = ttk.Scrollbar(right_panel, command=self.report_text.yview)
        self.report_text.configure(yscrollcommand=scrollbar2.set)

        self.report_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        scrollbar2.pack(side=tk.RIGHT, fill=tk.Y)

        # Buttons frame for members management
        btn_frame = ttk.Frame(left_panel)
        btn_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Button(btn_frame, text="Add Member", command=self.add_member_dialog).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Edit Member", command=self.edit_member_dialog).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Remove Member", command=self.remove_member).pack(side=tk.LEFT, padx=5)

        # Members list
        list_frame = ttk.LabelFrame(left_panel, text="Members List")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        columns_members = ("Name", "Invited By", "Cell Leader", "Contact", "Birthday", "Age", "Address", "Status")
        self.members_tree = ttk.Treeview(list_frame, columns=columns_members, show="headings", height=12)

        for col in columns_members:
            self.members_tree.heading(col, text=col)
            if col == "Name":
                self.members_tree.column(col, width=120)
            elif col == "Invited By":
                self.members_tree.column(col, width=100)
            elif col == "Cell Leader":
                self.members_tree.column(col, width=100)
            elif col == "Contact":
                self.members_tree.column(col, width=100)
            elif col == "Birthday":
                self.members_tree.column(col, width=80)
            elif col == "Age":
                self.members_tree.column(col, width=50)
            elif col == "Address":
                self.members_tree.column(col, width=120)
            else:  # Status
                self.members_tree.column(col, width=70)

        scrollbar_members = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.members_tree.yview)
        self.members_tree.configure(yscrollcommand=scrollbar_members.set)

        self.members_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar_members.pack(side=tk.RIGHT, fill=tk.Y)

        # Bind double-click to show member details
        self.members_tree.bind('<Double-1>', self.show_member_details)

        # Initialize
        self.refresh_members()
        self.refresh_event_combo()
        self.show_activity_report()

    def show_member_details(self, event=None):
        """Show detailed information about a member including absent events and ministries."""
        selection = self.members_tree.selection()
        if not selection:
            return

        member_id = selection[0]
        
        # Get member info
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM members WHERE id = ?", (member_id,))
        member = cursor.fetchone()
        
        # Get ministries
        ministries = get_member_ministries(member_id)
        
        # Get absent events
        absent_events = get_member_absent_events(member_id)
        
        conn.close()

        if not member:
            return

        # Create details dialog
        dialog = tk.Toplevel(self.root)
        dialog.title(f"Member Details - {member['name']}")
        dialog.geometry("600x500")
        dialog.transient(self.root)
        dialog.grab_set()

        # Member info
        info_frame = ttk.LabelFrame(dialog, text="Member Information")
        info_frame.pack(fill=tk.X, padx=10, pady=5)
        
        info_text = f"""Name: {member['name']}
Contact: {member['contact'] or 'N/A'}
Birthday: {member['birthday'] or 'N/A'}
Age: {calculate_age(member['birthday']) or 'N/A'}
Address: {member['address'] or 'N/A'}
Cell Leader: {member['cell_leader'] or 'N/A'}
Status: {'Active' if member['active'] else 'Inactive'}
Ministries: {', '.join(ministries) if ministries else 'None'}"""
        
        ttk.Label(info_frame, text=info_text, justify=tk.LEFT).pack(padx=10, pady=5)

        # Absent events
        events_frame = ttk.LabelFrame(dialog, text="Absent Events")
        events_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        events_text = tk.Text(events_frame, wrap=tk.WORD, height=15)
        scrollbar = ttk.Scrollbar(events_frame, command=events_text.yview)
        events_text.configure(yscrollcommand=scrollbar.set)
        
        if absent_events:
            for event in absent_events:
                events_text.insert(tk.END, f"{event['date']} - {event['name']} ({event['event_type'].title()})\n")
        else:
            events_text.insert(tk.END, "No absent events found.")
        
        events_text.config(state=tk.DISABLED)
        events_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Close button
        ttk.Button(dialog, text="Close", command=dialog.destroy).pack(pady=10)

    def on_event_selected(self, event=None):
        """Auto-load members when event is selected."""
        self.load_attendance_members()
        self.show_activity_report()

    def create_members_tab(self):
        """Deprecated - kept for compatibility. Use create_members_attendance_tab instead."""
        pass

    def on_member_search(self, *args):
        """Handle member search input."""
        search_term = self.member_search_var.get().strip()
        if search_term:
            self.search_members(search_term)
        else:
            self.refresh_members()

    def clear_member_search(self):
        """Clear member search."""
        self.member_search_var.set("")
        self.refresh_members()

    def search_members(self, search_term):
        """Search and display members."""
        for item in self.members_tree.get_children():
            self.members_tree.delete(item)

        members = search_members(search_term, include_inactive=True)
        for member in members:
            status = "Active" if member['active'] else "Inactive"
            contact = member['contact'] or "N/A"
            birthday = member['birthday'] or "N/A"
            age = str(member['age']) if member['age'] is not None else "N/A"
            address = member['address'] or "N/A"
            cell_leader = member['cell_leader'] or "N/A"
            invited_by = member['invited_by'] or "N/A"
            
            self.members_tree.insert("", tk.END, iid=member['id'], 
                                   values=(member['name'], invited_by, cell_leader, contact, birthday, age, address, status))
    def refresh_members(self):
        """Refresh the members list."""
        for item in self.members_tree.get_children():
            self.members_tree.delete(item)

        members = get_all_members(include_inactive=True)
        for member in members:
            status = "Active" if member['active'] else "Inactive"
            contact = member['contact'] or "N/A"
            birthday = member['birthday'] or "N/A"
            age = str(member['age']) if member['age'] is not None else "N/A"
            address = member['address'] or "N/A"
            cell_leader = member['cell_leader'] or "N/A"
            
            self.members_tree.insert("", tk.END, iid=member['id'], 
                                   values=(member['name'], cell_leader, contact, birthday, age, address, status))

    def add_member_dialog(self):
        """Show dialog to add a new member."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Add Member")
        dialog.geometry("500x600")
        dialog.transient(self.root)
        dialog.grab_set()

        # Form fields
        ttk.Label(dialog, text="Name:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        name_var = tk.StringVar()
        name_entry = ttk.Entry(dialog, textvariable=name_var)
        name_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Contact:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        contact_var = tk.StringVar()
        contact_entry = ttk.Entry(dialog, textvariable=contact_var)
        contact_entry.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Birthday (YYYY-MM-DD):").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        birthday_var = tk.StringVar()
        birthday_entry = ttk.Entry(dialog, textvariable=birthday_var)
        birthday_entry.grid(row=2, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Address:").grid(row=3, column=0, padx=5, pady=5, sticky="w")
        address_var = tk.StringVar()
        address_entry = ttk.Entry(dialog, textvariable=address_var)
        address_entry.grid(row=3, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Cell Leader:").grid(row=4, column=0, padx=5, pady=5, sticky="w")
        cell_leader_var = tk.StringVar()
        cell_leader_entry = ttk.Entry(dialog, textvariable=cell_leader_var)
        cell_leader_entry.grid(row=4, column=1, padx=5, pady=5, sticky="ew")

        # Ministries checkboxes
        ttk.Label(dialog, text="Ministries:").grid(row=5, column=0, padx=5, pady=5, sticky="nw")
        ministries_frame = ttk.Frame(dialog)
        ministries_frame.grid(row=5, column=1, padx=5, pady=5, sticky="ew")

        ministries = get_all_ministries()
        ministry_vars = {}
        for i, ministry in enumerate(ministries):
            var = tk.BooleanVar()
            ministry_vars[ministry] = var
            ttk.Checkbutton(ministries_frame, text=ministry, variable=var).grid(row=i//2, column=i%2, sticky="w")

        # Buttons
        def save_member():
            name = name_var.get().strip()
            contact = contact_var.get().strip() or None
            birthday = birthday_var.get().strip() or None
            age = calculate_age(birthday) if birthday else None
            address = address_var.get().strip() or None
            cell_leader = cell_leader_var.get().strip() or None
            
            selected_ministries = [m for m, var in ministry_vars.items() if var.get()]

            if not name:
                messagebox.showerror("Error", "Name cannot be empty.")
                return

            member_id = add_member(name, contact, birthday, age, address, cell_leader, selected_ministries)
            messagebox.showinfo("Success", f"Member added with ID: {member_id}")
            dialog.destroy()
            self.refresh_members()

        def cancel():
            dialog.destroy()

        btn_frame = ttk.Frame(dialog)
        btn_frame.grid(row=6, column=0, columnspan=2, pady=10)

        ttk.Button(btn_frame, text="Save", command=save_member).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Cancel", command=cancel).pack(side=tk.LEFT, padx=5)

        dialog.grid_columnconfigure(1, weight=1)

    def edit_member_dialog(self):
        """Show dialog to edit a member."""
        selection = self.members_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a member to edit.")
            return

        member_id = selection[0]

        # Get current member data
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM members WHERE id = ?", (member_id,))
        member = cursor.fetchone()
        current_ministries = get_member_ministries(member_id)
        conn.close()

        if not member:
            messagebox.showerror("Error", "Member not found.")
            return

        # Create edit dialog
        dialog = tk.Toplevel(self.root)
        dialog.title("Edit Member")
        dialog.geometry("500x600")
        dialog.transient(self.root)
        dialog.grab_set()

        # Form fields
        ttk.Label(dialog, text="Name:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        name_var = tk.StringVar(value=member['name'])
        name_entry = ttk.Entry(dialog, textvariable=name_var)
        name_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Contact:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        contact_var = tk.StringVar(value=member['contact'] or "")
        contact_entry = ttk.Entry(dialog, textvariable=contact_var)
        contact_entry.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Birthday (YYYY-MM-DD):").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        birthday_var = tk.StringVar(value=member['birthday'] or "")
        birthday_entry = ttk.Entry(dialog, textvariable=birthday_var)
        birthday_entry.grid(row=2, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Address:").grid(row=3, column=0, padx=5, pady=5, sticky="w")
        address_var = tk.StringVar(value=member['address'] or "")
        address_entry = ttk.Entry(dialog, textvariable=address_var)
        address_entry.grid(row=3, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Cell Leader:").grid(row=4, column=0, padx=5, pady=5, sticky="w")
        cell_leader_var = tk.StringVar(value=member['cell_leader'] or "")
        cell_leader_entry = ttk.Entry(dialog, textvariable=cell_leader_var)
        cell_leader_entry.grid(row=4, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Invited By:").grid(row=5, column=0, padx=5, pady=5, sticky="w")
        invited_by_var = tk.StringVar(value=member['invited_by'] or "")
        invited_by_entry = ttk.Entry(dialog, textvariable=invited_by_var)
        invited_by_entry.grid(row=5, column=1, padx=5, pady=5, sticky="ew")

        # Ministries checkboxes
        ttk.Label(dialog, text="Ministries:").grid(row=6, column=0, padx=5, pady=5, sticky="nw")
        ministries_frame = ttk.Frame(dialog)
        ministries_frame.grid(row=6, column=1, padx=5, pady=5, sticky="ew")

        all_ministries = get_all_ministries()
        ministry_vars = {}
        for i, ministry in enumerate(all_ministries):
            var = tk.BooleanVar(value=ministry in current_ministries)
            ministry_vars[ministry] = var
            ttk.Checkbutton(ministries_frame, text=ministry, variable=var).grid(row=i//2, column=i%2, sticky="w")

        # Buttons
        def save_changes():
            name = name_var.get().strip()
            contact = contact_var.get().strip() or None
            birthday = birthday_var.get().strip() or None
            age = calculate_age(birthday) if birthday else None
            address = address_var.get().strip() or None
            cell_leader = cell_leader_var.get().strip() or None
            invited_by = invited_by_var.get().strip() or None
            
            selected_ministries = [m for m, var in ministry_vars.items() if var.get()]

            if not name:
                messagebox.showerror("Error", "Name cannot be empty.")
                return

            if update_member(member_id, name=name, contact=contact, birthday=birthday, age=age,
                              address=address, cell_leader=cell_leader, invited_by=invited_by, ministries=selected_ministries):
                messagebox.showinfo("Success", "Member updated.")
                dialog.destroy()
                self.refresh_members()
            else:
                messagebox.showerror("Error", "Failed to update member.")

        def cancel():
            dialog.destroy()

        btn_frame = ttk.Frame(dialog)
        btn_frame.grid(row=8, column=0, columnspan=2, pady=10)

        ttk.Button(btn_frame, text="Save", command=save_changes).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Cancel", command=cancel).pack(side=tk.LEFT, padx=5)

        dialog.grid_columnconfigure(1, weight=1)

    def remove_member(self):
        """Remove selected member."""
        selection = self.members_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a member to remove.")
            return

        item = self.members_tree.item(selection[0])
        member_id = selection[0]  # iid is the member_id
        name = item['values'][0]  # name is now at index 0

        if messagebox.askyesno("Confirm", f"Remove member '{name}'?"):
            if delete_member(member_id):
                messagebox.showinfo("Success", "Member marked as inactive.")
                self.refresh_members()
            else:
                messagebox.showerror("Error", "Failed to remove member.")

    def on_event_search(self, *args):
        """Handle event search input."""
        search_term = self.event_search_var.get().strip()
        if search_term:
            self.search_events(search_term)
        else:
            self.refresh_all_events()

    def clear_event_search(self):
        """Clear event search."""
        self.event_search_var.set("")
        self.refresh_all_events()

    def search_events(self, search_term):
        """Search and display events."""
        for item in self.events_tree.get_children():
            self.events_tree.delete(item)

        events = search_events(search_term, include_past=True)
        for event in events:
            # Format date as word form
            date_obj = datetime.strptime(event['date'], "%Y-%m-%d")
            formatted_date = date_obj.strftime("%m/%d")
            event_type = "Sunday" if event['event_type'] == 'sunday_service' else "Special"
            self.events_tree.insert("", tk.END, iid=event['id'], values=(formatted_date, event['name'], event_type))

    def refresh_all_events(self):
        """Refresh the events list."""
        for item in self.events_tree.get_children():
            self.events_tree.delete(item)

        events = get_events(include_past=True)
        for event in events:
            # Format date as word form
            date_obj = datetime.strptime(event['date'], "%Y-%m-%d")
            formatted_date = date_obj.strftime("%m/%d")
            event_type = "Sunday" if event['event_type'] == 'sunday_service' else "Special"
            self.events_tree.insert("", tk.END, iid=event['id'], values=(formatted_date, event['name'], event_type))

    def refresh_event_combo(self):
        """Refresh the event combobox."""
        events = get_events(include_past=False)
        self.event_combo['values'] = [f"{e['name']} ({e['date']})" for e in events]
        if events:
            self.event_combo.current(0)

    def create_special_event_dialog(self):
        """Show dialog to create a special event."""
        name = simpledialog.askstring("Create Special Event", "Enter event name:")
        if name:
            date_str = simpledialog.askstring("Create Special Event", "Enter date (YYYY-MM-DD):")
            try:
                date = datetime.strptime(date_str, "%Y-%m-%d")
                event_id = create_special_event(name, date)
                messagebox.showinfo("Success", f"Event created with ID: {event_id}")
                self.refresh_all_events()
                self.refresh_event_combo()
                self.update_calendar()
            except ValueError:
                messagebox.showerror("Error", "Invalid date format. Use YYYY-MM-DD.")

    def auto_setup_sundays(self):
        """Auto setup Sunday services."""
        weeks = simpledialog.askinteger("Auto Setup Sunday Services", "How many weeks ahead?", minvalue=1, maxvalue=52)
        if weeks:
            created = auto_setup_sunday_services(weeks)
            messagebox.showinfo("Success", f"Created {created} new service events.")
            self.refresh_all_events()
            self.refresh_event_combo()
            self.update_calendar()

    def edit_event_from_tree(self, event):
        """Edit event when double-clicked in tree."""
        selection = self.events_tree.selection()
        if selection:
            self.edit_selected_event_from_list()

    def edit_selected_event_from_list(self):
        """Edit the selected event from the events list."""
        selection = self.events_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select an event to edit.")
            return

        event_id = int(selection[0])
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM events WHERE id = ?", (event_id,))
        event = cursor.fetchone()
        conn.close()

        if not event:
            messagebox.showerror("Error", "Event not found.")
            return

        # Only allow editing special events
        if event['event_type'] == 'sunday_service':
            messagebox.showinfo("Info", "Sunday services cannot be edited. Delete and recreate if needed.")
            return

        # Create edit dialog
        dialog = tk.Toplevel(self.root)
        dialog.title("Edit Event")
        dialog.geometry("400x200")
        dialog.transient(self.root)
        dialog.grab_set()

        # Form fields
        ttk.Label(dialog, text="Event Name:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        name_var = tk.StringVar(value=event['name'])
        name_entry = ttk.Entry(dialog, textvariable=name_var)
        name_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Date (YYYY-MM-DD):").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        date_var = tk.StringVar(value=event['date'])
        date_entry = ttk.Entry(dialog, textvariable=date_var)
        date_entry.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        # Buttons
        def save_changes():
            name = name_var.get().strip()
            date_str = date_var.get().strip()

            if not name:
                messagebox.showerror("Error", "Event name cannot be empty.")
                return

            try:
                date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                if update_event(event_id, name=name, date=date_obj):
                    messagebox.showinfo("Success", "Event updated.")
                    dialog.destroy()
                    self.refresh_all_events()
                    self.refresh_event_combo()
                    self.update_calendar()
                else:
                    messagebox.showerror("Error", "Failed to update event.")
            except ValueError:
                messagebox.showerror("Error", "Invalid date format. Use YYYY-MM-DD.")

        def cancel():
            dialog.destroy()

        btn_frame = ttk.Frame(dialog)
        btn_frame.grid(row=2, column=0, columnspan=2, pady=10)

        ttk.Button(btn_frame, text="Save", command=save_changes).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Cancel", command=cancel).pack(side=tk.LEFT, padx=5)

        dialog.grid_columnconfigure(1, weight=1)

    def delete_selected_event_from_list(self):
        """Delete the selected event from the events list."""
        selection = self.events_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select an event to delete.")
            return

        event_id = int(selection[0])
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM events WHERE id = ?", (event_id,))
        event = cursor.fetchone()
        conn.close()

        if not event:
            messagebox.showerror("Error", "Event not found.")
            return

        if messagebox.askyesno("Confirm", f"Delete event '{event['name']}'?\n\n⚠️ WARNING: This will also delete ALL attendance records for this event.\n\nClick 'Yes' to confirm."):
            if delete_event(event_id):
                messagebox.showinfo("Success", "Event and all associated attendance records deleted.")
                self.refresh_all_events()
                self.refresh_event_combo()
                self.update_calendar()
            else:
                messagebox.showerror("Error", "Failed to delete event.")

    def add_event_on_date(self):
        """Add event on selected date."""
        if not self.selected_date:
            messagebox.showwarning("Warning", "Please select a date first by clicking on a day in the calendar.")
            return

        # Show event type selection
        event_type = self.select_event_type()
        if not event_type:
            return

        if event_type == "special":
            name = simpledialog.askstring("Add Special Event", f"Enter event name for {self.selected_date.strftime('%B %d, %Y')}:")
            if name:
                event_id = create_special_event(name, self.selected_date)
                messagebox.showinfo("Success", f"Event created with ID: {event_id}")
                self.refresh_all_events()
                self.refresh_event_combo()
                self.update_calendar()
                self.load_day_events()
        else:  # sunday service
            service_time = self.select_service_time()
            if service_time:
                event_id = create_sunday_service(self.selected_date, service_time)
                messagebox.showinfo("Success", f"Sunday service created with ID: {event_id}")
                self.refresh_all_events()
                self.refresh_event_combo()
                self.update_calendar()
                self.load_day_events()

    def edit_selected_event(self):
        """Edit the selected event from day events."""
        selection = self.day_events_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select an event to edit.")
            return

        event_id = int(selection[0])
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM events WHERE id = ?", (event_id,))
        event = cursor.fetchone()
        conn.close()

        if not event:
            messagebox.showerror("Error", "Event not found.")
            return

        # For special events, allow editing name and date
        if event['event_type'] == 'special_event':
            new_name = simpledialog.askstring("Edit Event", "Enter new event name:", initialvalue=event['name'])
            if new_name:
                new_date_str = simpledialog.askstring("Edit Event", "Enter new date (YYYY-MM-DD):", initialvalue=event['date'])
                try:
                    new_date = datetime.strptime(new_date_str, "%Y-%m-%d")
                    if update_event(event_id, name=new_name, date=new_date):
                        messagebox.showinfo("Success", "Event updated.")
                        self.refresh_all_events()
                        self.refresh_event_combo()
                        self.update_calendar()
                        self.load_day_events()
                    else:
                        messagebox.showerror("Error", "Failed to update event.")
                except ValueError:
                    messagebox.showerror("Error", "Invalid date format.")
        else:
            messagebox.showinfo("Info", "Sunday services cannot be edited. Delete and recreate if needed.")

    def delete_selected_event(self):
        """Delete the selected event from day events."""
        selection = self.day_events_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select an event to delete.")
            return

        event_id = int(selection[0])
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM events WHERE id = ?", (event_id,))
        event = cursor.fetchone()
        conn.close()

        if not event:
            messagebox.showerror("Error", "Event not found.")
            return

        if messagebox.askyesno("Confirm", f"Delete event '{event['name']}'?\n\n⚠️ WARNING: This will also delete ALL attendance records for this event.\n\nClick 'Yes' to confirm."):
            if delete_event(event_id):
                messagebox.showinfo("Success", "Event and all associated attendance records deleted.")
                self.refresh_all_events()
                self.refresh_event_combo()
                self.update_calendar()
                self.load_day_events()
            else:
                messagebox.showerror("Error", "Failed to delete event.")

    def create_calendar_tab(self):
        """Create interactive calendar tab with full event management."""
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="Calendar & Events")

        # Top control panel
        control_frame = ttk.Frame(frame)
        control_frame.pack(fill=tk.X, padx=5, pady=5)

        # Search section
        search_frame = ttk.LabelFrame(control_frame, text="Search Events")
        search_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        ttk.Label(search_frame, text="Search:").grid(row=0, column=0, padx=5, pady=2, sticky="w")
        self.event_search_var = tk.StringVar()
        self.event_search_var.trace("w", self.on_event_search)
        search_entry = ttk.Entry(search_frame, textvariable=self.event_search_var, width=20)
        search_entry.grid(row=0, column=1, padx=5, pady=2)
        ttk.Button(search_frame, text="Clear", command=self.clear_event_search).grid(row=0, column=2, padx=5, pady=2)

        # Calendar navigation
        nav_frame = ttk.LabelFrame(control_frame, text="Calendar Navigation")
        nav_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        ttk.Button(nav_frame, text="◀", command=self.prev_month).grid(row=0, column=0, padx=2, pady=2)
        self.month_year_label = ttk.Label(nav_frame, text="", font=("Arial", 14, "bold"))
        self.month_year_label.grid(row=0, column=1, padx=10, pady=2)
        ttk.Button(nav_frame, text="▶", command=self.next_month).grid(row=0, column=2, padx=2, pady=2)
        ttk.Button(nav_frame, text="Today", command=self.go_to_today).grid(row=0, column=3, padx=5, pady=2)

        # Event management buttons
        manage_frame = ttk.LabelFrame(control_frame, text="Event Management")
        manage_frame.pack(side=tk.RIGHT, fill=tk.Y)

        ttk.Button(manage_frame, text="Auto Setup Sundays", command=self.auto_setup_sundays).grid(row=0, column=0, padx=2, pady=2)
        ttk.Button(manage_frame, text="Refresh All", command=self.refresh_all_events).grid(row=0, column=1, padx=2, pady=2)

        # Main content area with paned window
        paned = ttk.PanedWindow(frame, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Left panel - Calendar
        calendar_panel = ttk.Frame(paned)
        paned.add(calendar_panel, weight=2)

        # Calendar grid frame
        self.calendar_frame = ttk.Frame(calendar_panel)
        self.calendar_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Day labels
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for i, day in enumerate(days):
            ttk.Label(self.calendar_frame, text=day, font=("Arial", 10, "bold")).grid(row=0, column=i, padx=1, pady=1, sticky="nsew")

        # Calendar buttons (6 weeks max)
        self.day_buttons = []
        for week in range(6):
            week_buttons = []
            for day in range(7):
                btn = tk.Button(self.calendar_frame, text="", width=8, height=3,
                              command=lambda w=week, d=day: self.day_clicked(w, d))
                btn.grid(row=week+1, column=day, padx=1, pady=1, sticky="nsew")
                week_buttons.append(btn)
            self.day_buttons.append(week_buttons)

        # Configure grid weights
        for i in range(7):
            self.calendar_frame.grid_columnconfigure(i, weight=1)
        for i in range(7):
            self.calendar_frame.grid_rowconfigure(i, weight=1)

        # Right panel - Events list and details
        events_panel = ttk.Frame(paned)
        paned.add(events_panel, weight=1)

        # Events list
        list_frame = ttk.LabelFrame(events_panel, text="All Events")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        columns = ("Date", "Event", "Type")
        self.events_tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=12)

        for col in columns:
            self.events_tree.heading(col, text=col)
            if col == "Date":
                self.events_tree.column(col, width=100)
            elif col == "Type":
                self.events_tree.column(col, width=80)
            else:
                self.events_tree.column(col, width=150)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.events_tree.yview)
        self.events_tree.configure(yscrollcommand=scrollbar.set)

        self.events_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Bind double-click to edit event
        self.events_tree.bind('<Double-1>', self.edit_event_from_tree)

        # Event action buttons
        action_frame = ttk.Frame(events_panel)
        action_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Button(action_frame, text="Edit Selected", command=self.edit_selected_event_from_list).pack(side=tk.LEFT, padx=5)
        ttk.Button(action_frame, text="Delete Selected", command=self.delete_selected_event_from_list).pack(side=tk.LEFT, padx=5)

        # Initialize
        self.current_year = datetime.now().year
        self.current_month = datetime.now().month
        self.selected_date = None
        self.refresh_all_events()
        self.update_calendar()

    def update_calendar(self):
        """Update the calendar display for current month."""
        import calendar as cal

        # Update month/year label
        month_name = datetime(self.current_year, self.current_month, 1).strftime("%B %Y")
        self.month_year_label.config(text=month_name)

        # Get calendar data
        cal_data = cal.monthcalendar(self.current_year, self.current_month)

        # Get events for this month
        start_date = f"{self.current_year}-{self.current_month:02d}-01"
        if self.current_month == 12:
            end_date = f"{self.current_year + 1}-01-01"
        else:
            end_date = f"{self.current_year}-{self.current_month + 1:02d}-01"

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, date, name, service_time, event_type FROM events WHERE date >= ? AND date < ?",
            (start_date, end_date)
        )
        events = cursor.fetchall()
        conn.close()

        # Create event lookup by day
        event_days = {}
        for event in events:
            day = int(event['date'].split('-')[2])
            if day not in event_days:
                event_days[day] = []
            event_days[day].append(event)

        # Update day buttons
        for week_idx in range(6):  # Always iterate through all 6 possible weeks
            if week_idx < len(cal_data):
                week = cal_data[week_idx]
                for day_idx, day in enumerate(week):
                    btn = self.day_buttons[week_idx][day_idx]
                    if day == 0:
                        btn.config(text="", state="disabled", bg="lightgray")
                    else:
                        # Check if this day has events
                        has_events = day in event_days
                        event_count = len(event_days[day]) if has_events else 0

                        btn.config(
                            text=f"{day}\n{event_count} events" if has_events else str(day),
                            state="normal",
                            bg="lightblue" if has_events else "white",
                            fg="black"
                        )
            else:
                # Disable buttons for weeks that don't exist in this month
                for day_idx in range(7):
                    btn = self.day_buttons[week_idx][day_idx]
                    btn.config(text="", state="disabled", bg="lightgray")

    def prev_month(self):
        """Go to previous month."""
        if self.current_month == 1:
            self.current_month = 12
            self.current_year -= 1
        else:
            self.current_month -= 1
        self.update_calendar()
        self.clear_day_events()

    def next_month(self):
        """Go to next month."""
        if self.current_month == 12:
            self.current_month = 1
            self.current_year += 1
        else:
            self.current_month += 1
        self.update_calendar()
        self.clear_day_events()

    def go_to_today(self):
        """Go to current month."""
        today = datetime.now()
        self.current_year = today.year
        self.current_month = today.month
        self.update_calendar()
        self.clear_day_events()

    def day_clicked(self, week_idx, day_idx):
        """Handle day button click."""
        import calendar as cal

        cal_data = cal.monthcalendar(self.current_year, self.current_month)
        
        # Check if the week index is within bounds
        if week_idx >= len(cal_data):
            return
            
        day = cal_data[week_idx][day_idx]

        if day == 0:
            return

        # Set selected date
        self.selected_date = datetime(self.current_year, self.current_month, day)

        # Update button appearance
        for w in range(len(cal_data)):  # Use actual number of weeks
            for d in range(7):
                if w == week_idx and d == day_idx:
                    self.day_buttons[w][d].config(bg="lightgreen")
                elif cal_data[w][d] != 0:
                    has_events = self.day_has_events(datetime(self.current_year, self.current_month, cal_data[w][d]))
                    self.day_buttons[w][d].config(bg="lightblue" if has_events else "white")

        # Load events for this day and show popup
        self.show_day_events_popup()

    def show_day_events_popup(self):
        """Show popup with events for the selected day and options to create events."""
        if not self.selected_date:
            return

        # Create popup dialog
        popup = tk.Toplevel(self.root)
        popup.title(f"Events for {self.selected_date.strftime('%B %d, %Y')}")
        popup.geometry("500x400")
        popup.transient(self.root)
        popup.grab_set()
        popup.lift()
        popup.focus_set()

        # Events list
        events_frame = ttk.LabelFrame(popup, text="Events")
        events_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Treeview for events
        columns = ("Time", "Event", "Type")
        events_tree = ttk.Treeview(events_frame, columns=columns, show="headings", height=8)

        for col in columns:
            events_tree.heading(col, text=col)
            events_tree.column(col, width=120)

        scrollbar = ttk.Scrollbar(events_frame, orient=tk.VERTICAL, command=events_tree.yview)
        events_tree.configure(yscrollcommand=scrollbar.set)

        # Load events for this day
        date_str = self.selected_date.strftime("%Y-%m-%d")
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM events WHERE date = ? ORDER BY service_time, name", (date_str,))
        events = cursor.fetchall()
        conn.close()

        for event in events:
            time_str = event['service_time'] or "N/A"
            event_type = "Sunday" if event['event_type'] == 'sunday_service' else "Special"
            events_tree.insert("", tk.END, iid=event['id'], values=(time_str, event['name'], event_type))

        events_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Buttons frame
        btn_frame = ttk.Frame(popup)
        btn_frame.pack(fill=tk.X, padx=10, pady=5)

        def create_special_event_handler():
            name = simpledialog.askstring("Create Special Event", f"Enter event name for {self.selected_date.strftime('%B %d, %Y')}:")
            if name:
                event_id = create_special_event(name, self.selected_date)
                messagebox.showinfo("Success", f"Event created with ID: {event_id}")
                popup.destroy()
                self.refresh_all_events()
                self.refresh_event_combo()
                self.update_calendar()

        def edit_selected_event():
            selection = events_tree.selection()
            if not selection:
                messagebox.showwarning("Warning", "Please select an event to edit.")
                return
            event_id = int(selection[0])
            self.edit_selected_event_from_popup(event_id, popup)

        def delete_selected_event():
            selection = events_tree.selection()
            if not selection:
                messagebox.showwarning("Warning", "Please select an event to delete.")
                return
            event_id = int(selection[0])
            self.delete_selected_event_from_popup(event_id, popup)

        ttk.Button(btn_frame, text="Create Special Event", command=create_special_event_handler).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Edit Event", command=edit_selected_event).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Delete Event", command=delete_selected_event).pack(side=tk.LEFT, padx=5)

    def edit_selected_event_from_popup(self, event_id, parent_popup):
        """Edit event from the day popup."""
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM events WHERE id = ?", (event_id,))
        event = cursor.fetchone()
        conn.close()

        if not event:
            messagebox.showerror("Error", "Event not found.")
            return

        # For special events, allow editing name and date
        if event['event_type'] == 'special_event':
            new_name = simpledialog.askstring("Edit Event", "Enter new event name:", initialvalue=event['name'])
            if new_name:
                new_date_str = simpledialog.askstring("Edit Event", "Enter new date (YYYY-MM-DD):", initialvalue=event['date'])
                try:
                    new_date = datetime.strptime(new_date_str, "%Y-%m-%d")
                    if update_event(event_id, name=new_name, date=new_date):
                        messagebox.showinfo("Success", "Event updated.")
                        parent_popup.destroy()
                        self.refresh_all_events()
                        self.refresh_event_combo()
                        self.update_calendar()
                    else:
                        messagebox.showerror("Error", "Failed to update event.")
                except ValueError:
                    messagebox.showerror("Error", "Invalid date format.")
        else:
            messagebox.showinfo("Info", "Sunday services cannot be edited. Delete and recreate if needed.")

    def delete_selected_event_from_popup(self, event_id, parent_popup):
        """Delete event from the day popup."""
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM events WHERE id = ?", (event_id,))
        event = cursor.fetchone()
        conn.close()

        if not event:
            messagebox.showerror("Error", "Event not found.")
            return

        if messagebox.askyesno("Confirm", f"Delete event '{event['name']}'?\n\n⚠️ WARNING: This will also delete ALL attendance records for this event.\n\nClick 'Yes' to confirm."):
            if delete_event(event_id):
                messagebox.showinfo("Success", "Event and all associated attendance records deleted.")
                parent_popup.destroy()
                self.refresh_all_events()
                self.refresh_event_combo()
                self.update_calendar()
            else:
                messagebox.showerror("Error", "Failed to delete event.")

    def day_has_events(self, date):
        """Check if a date has events."""
        date_str = date.strftime("%Y-%m-%d")
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as count FROM events WHERE date = ?", (date_str,))
        count = cursor.fetchone()['count']
        conn.close()
        return count > 0

    def load_day_events(self):
        """Load events for selected day."""
        if not self.selected_date:
            return

        # Clear current events
        for item in self.day_events_tree.get_children():
            self.day_events_tree.delete(item)

        date_str = self.selected_date.strftime("%Y-%m-%d")
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, name, service_time, event_type FROM events WHERE date = ? ORDER BY service_time",
            (date_str,)
        )
        events = cursor.fetchall()
        conn.close()

        for event in events:
            time_display = ""
            if event['event_type'] == 'sunday_service':
                if event['service_time'] == 'first':
                    time_display = "8-10AM"
                elif event['service_time'] == 'second':
                    time_display = "10:30-12:30PM"
            else:
                time_display = "Special"

            self.day_events_tree.insert("", tk.END, iid=event['id'], values=(time_display, event['name']))

    def clear_day_events(self):
        """Clear the day events display."""
        for item in self.day_events_tree.get_children():
            self.day_events_tree.delete(item)
        self.selected_date = None

    def add_event_on_date(self):
        """Add event on selected date."""
        if not self.selected_date:
            messagebox.showwarning("Warning", "Please select a date first.")
            return

        # Show event type selection
        event_type = self.select_event_type()
        if not event_type:
            return

        if event_type == "special":
            name = simpledialog.askstring("Add Event", "Enter event name:")
            if name:
                event_id = create_special_event(name, self.selected_date)
                messagebox.showinfo("Success", f"Event created with ID: {event_id}")
                self.update_calendar()
                self.load_day_events()
                self.refresh_events()
                self.refresh_event_combo()
        else:  # sunday service
            service_time = self.select_service_time()
            if service_time:
                event_id = create_sunday_service(self.selected_date, service_time)
                messagebox.showinfo("Success", f"Sunday service created with ID: {event_id}")
                self.update_calendar()
                self.load_day_events()
                self.refresh_events()
                self.refresh_event_combo()

    def select_event_type(self):
        """Show dialog to select event type."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Select Event Type")
        dialog.geometry("300x150")
        dialog.transient(self.root)
        dialog.grab_set()

        result = [None]

        def set_result(value):
            result[0] = value
            dialog.destroy()

        ttk.Label(dialog, text="What type of event?").pack(pady=10)
        ttk.Button(dialog, text="Special Event", command=lambda: set_result("special")).pack(pady=5)
        ttk.Button(dialog, text="Sunday Service", command=lambda: set_result("sunday")).pack(pady=5)

        dialog.wait_window()
        return result[0]

    def select_service_time(self):
        """Show dialog to select service time."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Select Service Time")
        dialog.geometry("300x150")
        dialog.transient(self.root)
        dialog.grab_set()

        result = [None]

        def set_result(value):
            result[0] = value
            dialog.destroy()

        ttk.Label(dialog, text="Which service?").pack(pady=10)
        ttk.Button(dialog, text="First Service (8-10AM)", command=lambda: set_result("first")).pack(pady=5)
        ttk.Button(dialog, text="Second Service (10:30-12:30PM)", command=lambda: set_result("second")).pack(pady=5)

        dialog.wait_window()
        return result[0]

    def edit_selected_event(self):
        """Edit the selected event."""
        selection = self.day_events_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select an event to edit.")
            return

        event_id = int(selection[0])
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM events WHERE id = ?", (event_id,))
        event = cursor.fetchone()
        conn.close()

        if not event:
            messagebox.showerror("Error", "Event not found.")
            return

        # For special events, allow editing name and date
        if event['event_type'] == 'special_event':
            new_name = simpledialog.askstring("Edit Event", "Enter new event name:", initialvalue=event['name'])
            if new_name:
                new_date_str = simpledialog.askstring("Edit Event", "Enter new date (YYYY-MM-DD):", initialvalue=event['date'])
                try:
                    new_date = datetime.strptime(new_date_str, "%Y-%m-%d")
                    if update_event(event_id, name=new_name, date=new_date):
                        messagebox.showinfo("Success", "Event updated.")
                        self.update_calendar()
                        self.load_day_events()
                        self.refresh_events()
                        self.refresh_event_combo()
                    else:
                        messagebox.showerror("Error", "Failed to update event.")
                except ValueError:
                    messagebox.showerror("Error", "Invalid date format.")
        else:
            messagebox.showinfo("Info", "Sunday services cannot be edited. Delete and recreate if needed.")

    def delete_selected_event(self):
        """Delete the selected event."""
        selection = self.day_events_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select an event to delete.")
            return

        event_id = int(selection[0])
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM events WHERE id = ?", (event_id,))
        event = cursor.fetchone()
        conn.close()

        if not event:
            messagebox.showerror("Error", "Event not found.")
            return

        if messagebox.askyesno("Confirm", f"Delete event '{event['name']}'?\n\nNote: Events with attendance records cannot be deleted."):
            if delete_event(event_id):
                messagebox.showinfo("Success", "Event deleted.")
                self.update_calendar()
                self.load_day_events()
                self.refresh_events()
                self.refresh_event_combo()
            else:
                messagebox.showerror("Error", "Cannot delete event (may have attendance records).")

    # Member methods
    def refresh_members(self):
        """Refresh the members list."""
        for item in self.members_tree.get_children():
            self.members_tree.delete(item)

        members = get_all_members(include_inactive=True)
        for member in members:
            status = "Active" if member['active'] else "Inactive"
            contact = member['contact'] or "N/A"
            birthday = member['birthday'] or "N/A"
            age = str(member['age']) if member['age'] is not None else "N/A"
            address = member['address'] or "N/A"
            cell_leader = member['cell_leader'] or "N/A"
            invited_by = member['invited_by'] or "N/A"
            
            self.members_tree.insert("", tk.END, iid=member['id'], 
                                   values=(member['name'], invited_by, cell_leader, contact, birthday, age, address, status))

    def add_member_dialog(self):
        """Show dialog to add a new member."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Add Member")
        dialog.geometry("500x600")
        dialog.transient(self.root)
        dialog.grab_set()

        # Form fields
        ttk.Label(dialog, text="Name:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        name_var = tk.StringVar()
        name_entry = ttk.Entry(dialog, textvariable=name_var)
        name_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Contact:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        contact_var = tk.StringVar()
        contact_entry = ttk.Entry(dialog, textvariable=contact_var)
        contact_entry.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Birthday (YYYY-MM-DD):").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        birthday_var = tk.StringVar()
        birthday_entry = ttk.Entry(dialog, textvariable=birthday_var)
        birthday_entry.grid(row=2, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Address:").grid(row=3, column=0, padx=5, pady=5, sticky="w")
        address_var = tk.StringVar()
        address_entry = ttk.Entry(dialog, textvariable=address_var)
        address_entry.grid(row=3, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Cell Leader:").grid(row=4, column=0, padx=5, pady=5, sticky="w")
        cell_leader_var = tk.StringVar()
        cell_leader_entry = ttk.Entry(dialog, textvariable=cell_leader_var)
        cell_leader_entry.grid(row=4, column=1, padx=5, pady=5, sticky="ew")

        ttk.Label(dialog, text="Invited By:").grid(row=5, column=0, padx=5, pady=5, sticky="w")
        invited_by_var = tk.StringVar()
        invited_by_entry = ttk.Entry(dialog, textvariable=invited_by_var)
        invited_by_entry.grid(row=5, column=1, padx=5, pady=5, sticky="ew")

        # Ministries checkboxes
        ttk.Label(dialog, text="Ministries:").grid(row=6, column=0, padx=5, pady=5, sticky="nw")
        ministries_frame = ttk.Frame(dialog)
        ministries_frame.grid(row=6, column=1, padx=5, pady=5, sticky="ew")

        ministries = get_all_ministries()
        ministry_vars = {}
        for i, ministry in enumerate(ministries):
            var = tk.BooleanVar()
            ministry_vars[ministry] = var
            ttk.Checkbutton(ministries_frame, text=ministry, variable=var).grid(row=i//2, column=i%2, sticky="w")

        # Buttons
        def save_member():
            name = name_var.get().strip()
            contact = contact_var.get().strip() or None
            birthday = birthday_var.get().strip() or None
            age = calculate_age(birthday) if birthday else None
            address = address_var.get().strip() or None
            cell_leader = cell_leader_var.get().strip() or None
            invited_by = invited_by_var.get().strip() or None
            
            selected_ministries = [m for m, var in ministry_vars.items() if var.get()]

            if not name:
                messagebox.showerror("Error", "Name cannot be empty.")
                return

            member_id = add_member(name, contact, birthday, age, address, cell_leader, invited_by, selected_ministries)
            messagebox.showinfo("Success", f"Member added with ID: {member_id}")
            dialog.destroy()
            self.refresh_members()

        def cancel():
            dialog.destroy()

        btn_frame = ttk.Frame(dialog)
        btn_frame.grid(row=7, column=0, columnspan=2, pady=10)

        ttk.Button(btn_frame, text="Save", command=save_member).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Cancel", command=cancel).pack(side=tk.LEFT, padx=5)

        dialog.grid_columnconfigure(1, weight=1)

    def remove_member(self):
        """Remove selected member."""
        selection = self.members_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a member to remove.")
            return

        item = self.members_tree.item(selection[0])
        member_id = selection[0]  # iid is the member_id
        name = item['values'][0]  # name is now at index 0

        if messagebox.askyesno("Confirm", f"Remove member '{name}'?"):
            if delete_member(member_id):
                messagebox.showinfo("Success", "Member marked as inactive.")
                self.refresh_members()
            else:
                messagebox.showerror("Error", "Failed to remove member.")

    def on_member_search(self, *args):
        """Handle member search input."""
        search_term = self.member_search_var.get().strip()
        if search_term:
            self.search_members(search_term)
        else:
            self.refresh_members()

    def clear_member_search(self):
        """Clear member search."""
        self.member_search_var.set("")
        self.refresh_members()

    def search_members(self, search_term):
        """Search and display members."""
        for item in self.members_tree.get_children():
            self.members_tree.delete(item)

        members = search_members(search_term, include_inactive=True)
        for member in members:
            status = "Active" if member['active'] else "Inactive"
            contact = member['contact'] or "N/A"
            birthday = member['birthday'] or "N/A"
            age = str(member['age']) if member['age'] is not None else "N/A"
            address = member['address'] or "N/A"
            cell_leader = member['cell_leader'] or "N/A"
            invited_by = member['invited_by'] or "N/A"
            
            self.members_tree.insert("", tk.END, iid=member['id'], 
                                   values=(member['name'], invited_by, cell_leader, contact, birthday, age, address, status))

    def refresh_events(self):
        """Refresh the events list."""
        for item in self.events_tree.get_children():
            self.events_tree.delete(item)

        events = get_events(include_past=True)
        for event in events:
            # Format date as word form
            date_obj = datetime.strptime(event['date'], "%Y-%m-%d")
            formatted_date = date_obj.strftime("%B %d, %Y")
            self.events_tree.insert("", tk.END, iid=event['id'], values=(formatted_date, event['name']))

    def refresh_event_combo(self):
        """Refresh the event combobox."""
        events = get_events(include_past=False)
        self.event_combo['values'] = [f"{e['name']} ({e['date']})" for e in events]
        if events:
            self.event_combo.current(0)

    def create_special_event_dialog(self):
        """Show dialog to create a special event."""
        name = simpledialog.askstring("Create Event", "Enter event name:")
        if name:
            date_str = simpledialog.askstring("Create Event", "Enter date (YYYY-MM-DD):")
            try:
                date = datetime.strptime(date_str, "%Y-%m-%d")
                event_id = create_special_event(name, date)
                messagebox.showinfo("Success", f"Event created with ID: {event_id}")
                self.refresh_events()
                self.refresh_event_combo()
            except ValueError:
                messagebox.showerror("Error", "Invalid date format. Use YYYY-MM-DD.")

    def auto_setup_sundays(self):
        """Auto setup Sunday services."""
        weeks = simpledialog.askinteger("Auto Setup", "How many weeks ahead?", minvalue=1, maxvalue=52)
        if weeks:
            created = auto_setup_sunday_services(weeks)
            messagebox.showinfo("Success", f"Created {created} new service events.")
            self.refresh_events()
            self.refresh_event_combo()

    def load_attendance_members(self):
        """Load members for attendance marking with service checkboxes."""
        event_str = self.event_combo.get()
        if not event_str:
            messagebox.showwarning("Warning", "Please select an event.")
            return

        # Parse event name and date from the combo value
        # Format: "Event Name (YYYY-MM-DD)"
        try:
            name_part = event_str.rsplit(' (', 1)[0]
            date_part = event_str.rsplit(' (', 1)[1].rstrip(')')
            
            # Find the event ID
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM events WHERE name = ? AND date = ?", (name_part, date_part))
            event_row = cursor.fetchone()
            conn.close()
            
            if not event_row:
                messagebox.showerror("Error", "Event not found.")
                return
                
            event_id = event_row['id']
        except (IndexError, ValueError):
            messagebox.showerror("Error", "Invalid event format.")
            return

        # Clear current items
        for item in self.attendance_tree.get_children():
            self.attendance_tree.delete(item)

        # Get members and their service attendance
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """SELECT m.id, m.name, a.first_service_attended, a.second_service_attended, a.status
               FROM members m
               LEFT JOIN attendance a ON m.id = a.member_id AND a.event_id = ?
               WHERE m.active = 1
               ORDER BY m.name""",
            (event_id,)
        )
        records = cursor.fetchall()
        conn.close()

        for record in records:
            first = "✓" if record['first_service_attended'] else "☐"
            second = "✓" if record['second_service_attended'] else "☐"
            absent = "✓" if record['status'] == 'absent' else "☐"
            status = record['status'] or "unmarked"
            status = status.capitalize()
            self.attendance_tree.insert("", tk.END, iid=record['id'], values=(record['name'], first, second, absent, status))

        self.current_event_id = event_id

    def toggle_service_attendance(self, event):
        """Toggle service attendance when clicking on a row."""
        if not hasattr(self, 'current_event_id'):
            return

        # Get the item clicked
        item = self.attendance_tree.identify_row(event.y)
        if not item:
            return

        # Get the column clicked
        col = self.attendance_tree.identify_column(event.x)
        if col not in ("#2", "#3", "#4"):  # Allow toggling service and absent columns
            return

        member_id = item  # iid is member_id
        values = list(self.attendance_tree.item(item)['values'])
        
        if col == "#2":  # 1st Service
            first_service = not (values[1] == "✓")
            second_service = values[2] == "✓"
            absent = values[3] == "✓"
            values[1] = "✓" if first_service else "☐"
        elif col == "#3":  # 2nd Service
            first_service = values[1] == "✓"
            second_service = not (values[2] == "✓")
            absent = values[3] == "✓"
            values[2] = "✓" if second_service else "☐"
        else:  # Absent column
            first_service = values[1] == "✓"
            second_service = values[2] == "✓"
            absent = not (values[3] == "✓")
            values[3] = "✓" if absent else "☐"

        # Calculate status
        if first_service or second_service:
            status = "Present"
        elif absent:
            status = "Absent"
        else:
            status = "Unmarked"
        values[4] = status

        # Update database
        if status == "Present":
            update_service_attendance(member_id, self.current_event_id, first_service, second_service)
        else:
            # For absent or unmarked, update the status directly
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """INSERT INTO attendance (member_id, event_id, status, first_service_attended, second_service_attended, marked_at)
                   VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                   ON CONFLICT(member_id, event_id)
                   DO UPDATE SET status = ?, first_service_attended = ?, second_service_attended = ?, marked_at = CURRENT_TIMESTAMP""",
                (member_id, self.current_event_id, status.lower(), int(first_service), int(second_service), 
                 status.lower(), int(first_service), int(second_service))
            )
            # Recalculate newcomer tracking after attendance status changes
            update_newcomer_tracking(member_id, self.current_event_id, False, cursor)
            conn.commit()
            conn.close()

        # Update display
        self.attendance_tree.item(item, values=values)
        self.show_activity_report()  # Update report in real-time

    def mark_all_unmarked_absent(self):
        """Mark all unmarked members as absent for the current event."""
        if not hasattr(self, 'current_event_id'):
            messagebox.showwarning("Warning", "Please select an event first.")
            return

        if not messagebox.askyesno("Confirm", "Mark all unmarked members as absent?"):
            return

        conn = get_connection()
        cursor = conn.cursor()
        
        # Update all unmarked attendance to absent
        cursor.execute(
            """UPDATE attendance SET status = 'absent', marked_at = CURRENT_TIMESTAMP
               WHERE event_id = ? AND (status IS NULL OR status = 'unmarked')""",
            (self.current_event_id,)
        )
        
        # Insert absent records for members who don't have attendance records yet
        cursor.execute(
            """INSERT INTO attendance (member_id, event_id, status, marked_at)
               SELECT m.id, ?, 'absent', CURRENT_TIMESTAMP
               FROM members m
               WHERE m.active = 1 AND NOT EXISTS (
                   SELECT 1 FROM attendance a WHERE a.member_id = m.id AND a.event_id = ?
               )""",
            (self.current_event_id, self.current_event_id)
        )
        
        # Rebuild newcomer tracking for all members after batch absent update
        rebuild_newcomer_tracking(cursor)
        
        conn.commit()
        conn.close()
        
        # Refresh the attendance display
        self.load_attendance_members()
        self.show_activity_report()

    def mark_selected(self, status):
        """Deprecated - mark_selected removed per user request."""
        pass

    def view_attendance_report(self):
        """Deprecated - use show_activity_report instead."""
        pass

    # Report methods
    def show_activity_report(self):
        """Show activity report with newcomer information."""
        self.report_text.delete(1.0, tk.END)
        self.report_text.insert(tk.END, "ACTIVITY REPORT\n")
        self.report_text.insert(tk.END, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        self.report_text.insert(tk.END, "=" * 72 + "\n\n")

        # Absence summaries with non-overlapping categories
        members_10 = get_members_with_absences(10)
        members_5 = [m for m in get_members_with_absences(5) if m['absence_count'] < 10]
        members_3 = [m for m in get_members_with_absences(3) if m['absence_count'] < 5]

        if members_3:
            self.report_text.insert(tk.END, "MEMBERS WITH 3-4 ABSENCES\n")
            self.report_text.insert(tk.END, f"{'Name':<32}{'Absences':<12}{'Ministries'}\n")
            self.report_text.insert(tk.END, "-" * 72 + "\n")
            for member in members_3:
                ministries = get_member_ministries(member['id'])
                ministries_str = ', '.join(ministries) if ministries else 'None'
                self.report_text.insert(tk.END, f"{member['name']:<32}{member['absence_count']:<12}{ministries_str}\n")
            self.report_text.insert(tk.END, "\n")

        if members_5:
            self.report_text.insert(tk.END, "MEMBERS WITH 5-9 ABSENCES\n")
            self.report_text.insert(tk.END, f"{'Name':<32}{'Absences':<12}{'Ministries'}\n")
            self.report_text.insert(tk.END, "-" * 72 + "\n")
            for member in members_5:
                ministries = get_member_ministries(member['id'])
                ministries_str = ', '.join(ministries) if ministries else 'None'
                self.report_text.insert(tk.END, f"{member['name']:<32}{member['absence_count']:<12}{ministries_str}\n")
            self.report_text.insert(tk.END, "\n")

        if members_10:
            self.report_text.insert(tk.END, "MEMBERS WITH 10+ ABSENCES\n")
            self.report_text.insert(tk.END, f"{'Name':<32}{'Absences':<12}{'Ministries'}\n")
            self.report_text.insert(tk.END, "-" * 72 + "\n")
            for member in members_10:
                ministries = get_member_ministries(member['id'])
                ministries_str = ', '.join(ministries) if ministries else 'None'
                self.report_text.insert(tk.END, f"{member['name']:<32}{member['absence_count']:<12}{ministries_str}\n")
            self.report_text.insert(tk.END, "\n")

        # Newcomer attendance report based on current present attendance
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT m.name,
                   COUNT(*) AS present_count,
                   MIN(e.date) AS first_date,
                   (SELECT e2.date
                      FROM attendance a2
                      JOIN events e2 ON a2.event_id = e2.id
                      WHERE a2.member_id = a.member_id AND a2.status = 'present'
                      ORDER BY e2.date, e2.id
                      LIMIT 1 OFFSET 1
                   ) AS second_date
            FROM attendance a
            JOIN events e ON a.event_id = e.id
            JOIN members m ON a.member_id = m.id
            WHERE a.status = 'present'
            GROUP BY m.id, m.name
            HAVING present_count >= 1
            ORDER BY present_count DESC, m.name
        """,
        )
        newcomers = cursor.fetchall()
        conn.close()

        first_timers = [n for n in newcomers if n['present_count'] == 1]
        second_timers = [n for n in newcomers if n['present_count'] == 2]
        third_plus_timers = [n for n in newcomers if n['present_count'] >= 3]

        if first_timers:
            self.report_text.insert(tk.END, "FIRST-TIME COMERS\n")
            self.report_text.insert(tk.END, f"{'Name':<32}{'First Date'}\n")
            self.report_text.insert(tk.END, "-" * 48 + "\n")
            for newcomer in first_timers:
                first_date = newcomer['first_date'] or 'N/A'
                self.report_text.insert(tk.END, f"{newcomer['name']:<32}{first_date}\n")
            self.report_text.insert(tk.END, "\n")

        if second_timers:
            self.report_text.insert(tk.END, "SECOND-TIME COMERS\n")
            self.report_text.insert(tk.END, f"{'Name':<32}{'First Date':<14}{'Second Date'}\n")
            self.report_text.insert(tk.END, "-" * 60 + "\n")
            for newcomer in second_timers:
                first_date = newcomer['first_date'] or 'N/A'
                second_date = newcomer['second_date'] or 'N/A'
                self.report_text.insert(tk.END, f"{newcomer['name']:<32}{first_date:<14}{second_date}\n")
            self.report_text.insert(tk.END, "\n")

    def show_most_absences(self):
        """Show members with most absences."""
        self.report_text.delete(1.0, tk.END)
        members = get_members_with_most_absences()

        if not members:
            self.report_text.insert(tk.END, "No members with absences found.")
            return

        self.report_text.insert(tk.END, "MEMBERS WITH MOST ABSENCES\n\n")
        self.report_text.insert(tk.END, f"{'Name':<30}{'Absences':<12}\n")
        self.report_text.insert(tk.END, "-" * 45 + "\n")

        for member in members:
            self.report_text.insert(tk.END, f"{member['name']:<30}{member['absence_count']:<12}\n")

    def on_attendance_search(self, *args):
        """Handle attendance search input."""
        search_term = self.attendance_search_var.get().strip()
        if search_term:
            self.search_attendance_members(search_term)
        else:
            self.load_attendance_members()

    def clear_attendance_search(self):
        """Clear attendance search."""
        self.attendance_search_var.set("")
        self.load_attendance_members()

    def search_attendance_members(self, search_term):
        """Search and display attendance members."""
        if not hasattr(self, 'current_event_id'):
            return

        # Clear current items
        for item in self.attendance_tree.get_children():
            self.attendance_tree.delete(item)

        # Get members and their service attendance with search
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """SELECT m.id, m.name, a.first_service_attended, a.second_service_attended, a.status
               FROM members m
               LEFT JOIN attendance a ON m.id = a.member_id AND a.event_id = ?
               WHERE m.active = 1 AND m.name LIKE ?
               ORDER BY m.name""",
            (self.current_event_id, f"%{search_term}%")
        )
        records = cursor.fetchall()
        conn.close()

        for record in records:
            first = "✓" if record['first_service_attended'] else "☐"
            second = "✓" if record['second_service_attended'] else "☐"
            absent = "✓" if record['status'] == 'absent' else "☐"
            status = record['status'] or "unmarked"
            status = status.capitalize()
            self.attendance_tree.insert("", tk.END, iid=record['id'], values=(record['name'], first, second, absent, status))


def main():
    root = tk.Tk()
    app = LUJAttendanceGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()