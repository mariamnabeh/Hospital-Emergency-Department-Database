# Emergency Department System

Files: `Emergency_ERD_Mapping.drawio` (ERD and mapping), `emergency_db.sql`, `main.py`.

## Problem Statement
An emergency department handles many patients at once, and each visit involves registration, triage, room assignment, medical staff and billing. When this information is recorded on paper or in separate files, it is easy to lose or duplicate data, hard to see who is waiting and which cases are urgent, and slow to check room availability and unpaid visits. This system keeps the data in one relational database with a simple desktop interface.

## Scope
**In scope**
- Patient registration and phone numbers
- Emergency visits, status and discharge
- Triage: priority, vital signs, needs and lab tests
- Staff (doctors, nurses, receptionists) and rooms
- Billing
- Dashboard statistics, search and five reports

**Out of scope**
- User login and permissions
- Lab test results, prescriptions and pharmacy
- Appointments, inpatient admission and insurance
- Payment processing and online access

## Roles
These are the real-world users. The application has no login, so it does not restrict what each role can do.

| Role | Main tasks |
|---|---|
| Receptionist | Registers patients, opens visits, issues bills |
| Nurse | Performs triage, records needs and lab tests, cares for patients |
| Doctor | Examines patients assigned to the visit |

## Assumptions
- A patient can have many visits; each visit belongs to one patient.
- A patient can have more than one phone number.
- A visit can have several doctors and nurses, and may have none while waiting.
- A visit can have no room or one room; a room holds up to its capacity of active visits.
- A visit can have several triage assessments, each done by one nurse.
- Each visit has at most one bill, issued by one receptionist.
- Each staff member has exactly one role.
- Priority ranges from 1 (most urgent) to 5.

## Requirements
Python 3.9+ (with Tkinter) and MySQL 8.0.16+ (needed for CHECK constraints).

## 1. Database
**This drops and recreates `emergency_db`, so back up any data first.**

    mysql -u root -p < emergency_db.sql

Or open the file in MySQL Workbench and run it all.

## 2. Dependencies

    pip install sqlalchemy pymysql cryptography

## 3. Connection
Set your password (other settings: DB_USER, DB_HOST, DB_PORT, DB_NAME).

    PowerShell:   $env:DB_PASSWORD="your_password"
    CMD:          set DB_PASSWORD=your_password
    macOS/Linux:  export DB_PASSWORD=your_password

## 4. Run

    python main.py

## User Guide
The window has four main tabs: **Dashboard**, **Records**, **Related Records** and **Reports**.

### A typical visit
1. **Patient Registration** → **+ Add**: enter the patient's details and phone numbers. Skip this for a returning patient.
2. **Emergency Visits** → **+ Add**: choose the patient and complaint; room, doctor and nurse are optional.
3. **Triage Assessment** → **+ Add**: choose the visit and nurse, set the priority, and enter vital signs, needs and lab tests.
4. **Billing** → **+ Add**: choose the visit and receptionist, then enter the amount.
5. **Emergency Visits** → select the visit → **Edit**: set Status to Discharged and add discharge notes. The discharge time is filled in automatically.

### Common actions
- **Edit / Delete:** select a row first. Delete asks for confirmation.
- **Search:** type in the search box, and pick a column to narrow the results.
- **Refresh:** reloads data from the database.
- Fields marked `*` are required. Dates use `YYYY-MM-DD`.

### Staff and rooms
Add staff from **Staff Management** and choose a role. Add rooms from the **Room** tab with a room number and capacity.

### Dashboard and reports
The **Dashboard** shows live totals. **Reports** contains Patient Visits, Visit Rooms, Visit Doctors, Triage Reports and Patient Bills.

## Notes
- Visit status: Waiting, In Treatment, Discharged. Saving a triage moves a waiting visit to In Treatment.
- High priority means level 1 or 2 on an active visit (1 is the most urgent).
- A room is available while its active visits are fewer than its capacity.
- A patient with visits, or a billed visit, cannot be deleted until the dependent records are removed.
- Extra fields (phones, doctor, nurse, needs, lab tests, role) appear when adding. Change them later under Related Records or the role tabs.
