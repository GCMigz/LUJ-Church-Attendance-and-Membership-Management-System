# LUJSV Church Attendance System

A Python-based desktop application for managing church members, ministries, events, and attendance records using a graphical user interface built with Tkinter and SQLite. 

## Features

### Member Management

* Add, edit, and deactivate church members
* Store member details:

  * Name
  * Contact Information
  * Birthday and Age
  * Address
  * Cell Leader
  * Invited By
* Assign members to one or multiple ministries
* Search and filter members
* View detailed member profiles and attendance history

### ⛪ Ministry Management

Predefined ministries include:

* Sunday School Teachers
* Dance Ministry
* Worship Team
* Ladies and Mens Ministry
* Young Couples Ministry
* Ushering Ministry
* Ablaze Youth Ministry
* Young Pro Ministry
* Sunday School divisions

### Event & Calendar System

* Interactive calendar interface
* Create and manage:

  * Sunday Services
  * Special Events
* Auto-generate Sunday services for upcoming weeks
* Edit or delete events
* Monthly calendar navigation

### Attendance Tracking

* Mark attendance per member and event
* Track:

  * First Service attendance
  * Second Service attendance
  * Absences
* Auto-update attendance status
* Bulk mark unmarked members as absent

### Reporting & Monitoring

* Activity reports
* Members with most absences
* Attendance statistics
* Newcomer tracking system
* View member absent events

### Database Management

* SQLite database support
* Switch between multiple database files
* Automatic database initialization
* Save and load last-used database
* Reset attendance and events while preserving members

---

## Technologies Used

* **Python**
* **Tkinter** – GUI framework
* **SQLite3** – Local database storage
* **JSON** – Configuration management

---

## Database Structure

The system uses the following tables:

* `members`
* `ministries`
* `member_ministries`
* `events`
* `attendance`
* `newcomer_tracking`

---

## Installation

### 1. Clone the Repository

```bash
git clone <repository-url>
cd <repository-folder>
```

### 2. Install Python

Make sure Python 3.x is installed.

Check version:

```bash
python --version
```

### 3. Run the Application

```bash
python main.py
```

---

## File Structure

```plaintext
project/
│
├── main.py
├── lujsv_attendance.db
├── database_config.json
└── README.md
```

---

## How It Works

### Members

Users can:

* Add new members
* Assign ministries
* Edit profiles
* Deactivate inactive members

### Events

The system supports:

* Sunday services
* Special church events
* Calendar-based event scheduling

### Attendance

Attendance can be marked individually with:

* Present
* Absent
* Service-specific attendance

### Reports

The application automatically generates:

* Attendance summaries
* Absence tracking
* Newcomer attendance monitoring

---

## Future Improvements

Possible enhancements:

* Export reports to Excel/PDF
* Authentication/Login system
* Cloud database support
* SMS or email notifications
* Attendance analytics dashboard

---

## Author

Developed for church attendance and ministry management purposes.
