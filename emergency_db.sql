DROP DATABASE IF EXISTS emergency_db;
CREATE DATABASE emergency_db CHARACTER SET utf8mb4;
USE emergency_db;

-- 1. Staff
CREATE TABLE staff (
    staff_id INT AUTO_INCREMENT PRIMARY KEY,
    f_name VARCHAR(50) NOT NULL,
    l_name VARCHAR(50) NOT NULL,
    phone_num VARCHAR(20),
    `shift` VARCHAR(20) NOT NULL DEFAULT 'Morning' CHECK (`shift` IN ('Morning','Evening','Night'))
);

-- 2. Doctor
CREATE TABLE doctor (
    staff_id INT PRIMARY KEY,
    specialization VARCHAR(50),
    FOREIGN KEY (staff_id) REFERENCES staff(staff_id) ON DELETE CASCADE
);

-- 3. Nurse
CREATE TABLE nurse (
    staff_id INT PRIMARY KEY,
    FOREIGN KEY (staff_id) REFERENCES staff(staff_id) ON DELETE CASCADE
);

-- 4. Receptionist
CREATE TABLE receptionist (
    staff_id INT PRIMARY KEY,
    FOREIGN KEY (staff_id) REFERENCES staff(staff_id) ON DELETE CASCADE
);

-- 5. Room
CREATE TABLE room (
    room_id INT PRIMARY KEY,
    capacity INT NOT NULL CHECK (capacity > 0)
);

-- 6. Patient
CREATE TABLE patient (
    patient_id INT AUTO_INCREMENT PRIMARY KEY,
    national_id CHAR(14) UNIQUE,
    f_name VARCHAR(50) NOT NULL,
    l_name VARCHAR(50) NOT NULL,
    date_of_birth DATE,
    gender CHAR(1) CHECK (gender IN ('M', 'F'))
);

-- 7. Patient Phone
CREATE TABLE patient_phone (
    patient_id INT NOT NULL,
    phone_num VARCHAR(20) NOT NULL,
    PRIMARY KEY (patient_id, phone_num),
    FOREIGN KEY (patient_id) REFERENCES patient(patient_id) ON DELETE CASCADE
);

-- 8. Visit
CREATE TABLE visit (
    visit_id INT AUTO_INCREMENT PRIMARY KEY,
    patient_id INT NOT NULL,
    arrival_datetime DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    chief_complaint VARCHAR(200),
    companion_name VARCHAR(100),
    companion_phone VARCHAR(20),
    room_id INT,
    status VARCHAR(20) NOT NULL DEFAULT 'Waiting'
        CHECK (status IN ('Waiting','In Treatment','Discharged')),
    discharge_datetime DATETIME,
    discharge_notes VARCHAR(255),
    CHECK ((status = 'Discharged') = (discharge_datetime IS NOT NULL)),
    CHECK (discharge_datetime >= arrival_datetime),
    FOREIGN KEY (patient_id) REFERENCES patient(patient_id),
    FOREIGN KEY (room_id) REFERENCES room(room_id)
);

-- 9. Visit Doctor
CREATE TABLE visit_doctor (
    visit_id INT NOT NULL,
    doctor_id INT NOT NULL,
    PRIMARY KEY (visit_id, doctor_id),
    FOREIGN KEY (visit_id) REFERENCES visit(visit_id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id) REFERENCES doctor(staff_id)
);

-- 10. Visit Nurse
CREATE TABLE visit_nurse (
    visit_id INT NOT NULL,
    nurse_id INT NOT NULL,
    PRIMARY KEY (visit_id, nurse_id),
    FOREIGN KEY (visit_id) REFERENCES visit(visit_id) ON DELETE CASCADE,
    FOREIGN KEY (nurse_id) REFERENCES nurse(staff_id)
);

-- 11. Triage
CREATE TABLE triage (
    triage_id INT AUTO_INCREMENT PRIMARY KEY,
    visit_id INT NOT NULL,
    nurse_id INT NOT NULL,
    assessed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    priority_level INT NOT NULL CHECK (priority_level BETWEEN 1 AND 5),
    blood_pressure VARCHAR(10),
    temperature DECIMAL(4,1),
    `condition` VARCHAR(100),
    FOREIGN KEY (visit_id) REFERENCES visit(visit_id) ON DELETE CASCADE,
    FOREIGN KEY (nurse_id) REFERENCES nurse(staff_id)
);

-- 12. Triage Need
CREATE TABLE triage_need (
    triage_id INT NOT NULL,
    need VARCHAR(100) NOT NULL,
    PRIMARY KEY (triage_id, need),
    FOREIGN KEY (triage_id) REFERENCES triage(triage_id) ON DELETE CASCADE
);

-- 13. Triage Lab Test
CREATE TABLE triage_lab_test (
    triage_id INT NOT NULL,
    lab_test VARCHAR(100) NOT NULL,
    PRIMARY KEY (triage_id, lab_test),
    FOREIGN KEY (triage_id) REFERENCES triage(triage_id) ON DELETE CASCADE
);

-- 14. Bill
CREATE TABLE bill (
    bill_id INT AUTO_INCREMENT PRIMARY KEY,
    bill_date DATE NOT NULL DEFAULT (CURRENT_DATE),
    total_amount DECIMAL(10,2) NOT NULL CHECK (total_amount >= 0),
    visit_id INT NOT NULL UNIQUE,
    receptionist_id INT NOT NULL,
    FOREIGN KEY (visit_id) REFERENCES visit(visit_id),
    FOREIGN KEY (receptionist_id) REFERENCES receptionist(staff_id)
);

-- Seed Data
INSERT INTO staff (staff_id, f_name, l_name, phone_num, `shift`) VALUES
(1, 'Ahmed', 'Ali', '01000000001', 'Morning'),
(2, 'Sara', 'Hassan', '01000000002', 'Night'),
(3, 'Mona', 'Adel', '01000000003', 'Morning'),
(4, 'Omar', 'Samir', '01000000004', 'Morning');

INSERT INTO doctor (staff_id, specialization) VALUES
(1, 'Emergency Medicine'),
(2, 'Cardiology');

INSERT INTO nurse (staff_id) VALUES (3);
INSERT INTO receptionist (staff_id) VALUES (4);

INSERT INTO room (room_id, capacity) VALUES
(101, 2),
(102, 3),
(103, 1);

INSERT INTO patient (patient_id, national_id, f_name, l_name, date_of_birth, gender) VALUES
(1, '30105120100011', 'Ali', 'Mahmoud', '2001-05-12', 'M'),
(2, '29808200100022', 'Nour', 'Ahmed', '1998-08-20', 'F'),
(3, '28502100100033', 'Youssef', 'Adel', '1985-02-10', 'M');

INSERT INTO patient_phone (patient_id, phone_num) VALUES
(1, '01000000111'),
(1, '01100000111'),
(2, '01200000222'),
(3, '01500000333');

INSERT INTO visit (visit_id, patient_id, arrival_datetime, chief_complaint, companion_name, companion_phone, room_id, status, discharge_datetime, discharge_notes) VALUES
(1, 1, '2026-12-28 09:15', 'High fever', 'Hassan Mahmoud', '01000000444', 101, 'In Treatment', NULL, NULL),
(2, 2, '2026-12-28 10:40', 'Chest pain', NULL, NULL, 102, 'In Treatment', NULL, NULL),
(3, 3, '2026-12-28 11:05', 'Dizziness', NULL, NULL, NULL, 'Waiting', NULL, NULL),
(4, 1, '2026-12-20 18:00', 'Sprained ankle', NULL, NULL, 103, 'Discharged', '2026-12-20 20:30', 'Rest and follow up in one week');

INSERT INTO visit_doctor (visit_id, doctor_id) VALUES
(1, 1),
(2, 1),
(2, 2);

INSERT INTO visit_nurse (visit_id, nurse_id) VALUES
(1, 3),
(2, 3);

INSERT INTO triage (triage_id, visit_id, nurse_id, priority_level, blood_pressure, temperature, `condition`) VALUES
(1, 1, 3, 3, '120/80', 39.0, 'Fever'),
(2, 2, 3, 1, '90/60', 37.0, 'Chest pain');

INSERT INTO triage_need (triage_id, need) VALUES
(1, 'Observation'),
(2, 'ECG'),
(2, 'Oxygen');

INSERT INTO triage_lab_test (triage_id, lab_test) VALUES
(1, 'CBC'),
(2, 'Troponin'),
(2, 'CBC');

INSERT INTO bill (visit_id, receptionist_id, total_amount) VALUES
(1, 4, 450.00),
(2, 4, 1200.00);


-- 1. Patient visits
SELECT p.f_name, p.l_name, v.visit_id,
       v.arrival_datetime, v.chief_complaint
FROM patient p
JOIN visit v ON p.patient_id = v.patient_id
ORDER BY v.visit_id;

-- 2. Visits and assigned rooms
SELECT v.visit_id, r.room_id, r.capacity
FROM visit v
LEFT JOIN room r ON v.room_id = r.room_id;

-- 3. Doctors assigned to each visit
SELECT v.visit_id, p.f_name AS patient_name,
       CONCAT(s.f_name, ' ', s.l_name) AS doctor_name, d.specialization
FROM visit v
JOIN patient p ON v.patient_id = p.patient_id
JOIN visit_doctor vd ON v.visit_id = vd.visit_id
JOIN doctor d ON vd.doctor_id = d.staff_id
JOIN staff s ON d.staff_id = s.staff_id;

-- 4. Triage and patient priority
SELECT v.visit_id, p.f_name, t.priority_level,
       t.blood_pressure, t.temperature, t.`condition`
FROM triage t
JOIN visit v ON t.visit_id = v.visit_id
JOIN patient p ON v.patient_id = p.patient_id;

-- 5. Bills and patients
SELECT b.bill_id, p.f_name, p.l_name,
       b.bill_date, b.total_amount
FROM bill b
JOIN visit v ON b.visit_id = v.visit_id
JOIN patient p ON v.patient_id = p.patient_id;