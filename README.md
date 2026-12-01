
# Compliance Management Platform

### Employee Compliance, Licence Management and Monitoring System

**Developer:** Sphesihle Zwane  
**Language:** Python  
**Application Type:** Desktop Software  
**Industry:** Mining and Industrial Operations  
**Project Status:** Active Development  

---

## 1. Project Overview

The Compliance Management Platform is a Python-based desktop application designed to simplify employee compliance, licence management and equipment authorisation tracking within the mining industry.

The application aims to replace manual spreadsheet-based compliance processes with a structured, centralised and maintainable software solution.

It combines software engineering, relational database management, business process automation and graphical user interface development.

---

## 2. Problem Statement

Traditional spreadsheet-based compliance management presents several challenges:

- Manual employee record management.
- Missed licence expiry dates.
- Inconsistent compliance information.
- Limited user access control.
- Difficulty monitoring employee compliance.
- Limited accountability for administrative changes.
- Risk of accidental data loss.

The Compliance Management Platform addresses these challenges through software development and automated monitoring.

---

## 3. Core Features

### Employee Management

- Create and manage employee records.
- Organise employees by department.
- View individual employee profiles.
- Search and filter employee information.
- Manage employee compliance records.

### Compliance Management

- Track employee licences and authorisations.
- Manage compliance categories.
- Calculate remaining days before expiry.
- Automatically determine compliance status.
- Monitor expired and upcoming licences.

### Compliance Dashboard

The application uses colour-coded indicators to simplify compliance monitoring.

| Indicator | Days Remaining | Status |
|---|---:|---|
| Green | More than 90 days | Compliant |
| Yellow | 31 to 90 days | Approaching expiry |
| Red | 0 to 30 days | Urgent attention |
| Red | Below 0 days | Expired |

### Authentication and Access Control

- User authentication.
- Password hashing using bcrypt.
- Administrator, Editor and Viewer roles.
- Permission-based access to application functions.

### Database Management

- SQLite relational database.
- SQLAlchemy ORM integration.
- Alembic database migrations.
- Foreign key constraints.
- Database transaction management.
- Data integrity controls.

### Backup and Recovery

- Database backup creation.
- Timestamped backup files.
- Backup integrity validation.
- Database restoration.
- Administrative permission checks.

### Audit Logging

- Record administrative activities.
- Track changes to application records.
- Maintain historical audit information.
- Improve accountability and traceability.

### Excel Integration

Excel import and export functionality is under development and refinement to support existing spreadsheet-based compliance workflows.

---

## 4. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Application programming |
| Tkinter | Graphical user interface |
| SQLite | Relational database |
| SQLAlchemy | Object Relational Mapping |
| Alembic | Database schema migrations |
| bcrypt | Password hashing |
| openpyxl | Excel file processing |
| Pytest | Automated software testing |
| Git | Version control |
| GitHub | Source code management |
| Visual Studio Code | Development environment |
| PowerShell | Development and command-line operations |

---

## 5. Software Architecture

The application follows a layered software architecture that separates the user interface, business logic and database operations.

```text
+----------------------------------+
|          APPLICATION USER        |
+----------------------------------+
                 |
                 v
+----------------------------------+
|      GRAPHICAL USER INTERFACE    |
|             Tkinter              |
+----------------------------------+
                 |
                 v
+----------------------------------+
|        APPLICATION SERVICES      |
|                                  |
|  Authentication                  |
|  Compliance calculations         |
|  Dashboard statistics            |
|  Backup and recovery             |
|  Excel integration               |
|  Audit logging                   |
+----------------------------------+
                 |
                 v
+----------------------------------+
|         REPOSITORY LAYER         |
|       Database operations        |
+----------------------------------+
                 |
                 v
+----------------------------------+
|         SQLALCHEMY ORM           |
|       Models and relationships   |
+----------------------------------+
                 |
                 v
+----------------------------------+
|          SQLITE DATABASE         |
+----------------------------------+
```

### Architecture Benefits

- Separation of responsibilities.
- Improved code maintainability.
- Easier software testing.
- Reusable application components.
- Structured database operations.
- Support for future application expansion.

---

## 6. Database Design

The application uses a relational database containing six primary entities.

| Entity | Responsibility |
|---|---|
| Departments | Organisational departments |
| Employees | Employee information |
| Users | Application user accounts |
| Compliance Categories | Licence and compliance types |
| Compliance Records | Individual compliance information |
| Audit Logs | Application activity history |

### Simplified Database Relationships

```text
DEPARTMENTS
     |
     | One-to-Many
     v
EMPLOYEES
     |
     | One-to-Many
     v
COMPLIANCE RECORDS
     ^
     | One-to-Many
     |
COMPLIANCE CATEGORIES


USERS
     |
     | One-to-Many
     v
AUDIT LOGS
```

The database design supports structured relationships, data consistency and compliance record management.

---

## 7. Project Structure

```text
Compliance_Platform/
|
|-- app/
|   |-- models/
|   |-- repositories/
|   |-- services/
|   |-- ui/
|   |-- config.py
|   |-- database.py
|
|-- migrations/
|   |-- versions/
|
|-- tests/
|
|-- .env.example
|-- .gitignore
|-- .gitattributes
|-- alembic.ini
|-- main.py
|-- pytest.ini
|-- requirements.txt
|-- README.md
```

### Folder Responsibilities

| Folder | Description |
|---|---|
| models | Database entities and relationships |
| repositories | Database access operations |
| services | Business logic and application functionality |
| ui | Graphical user interfaces |
| migrations | Database schema version management |
| tests | Automated software testing |

---

## 8. Software Engineering Principles

The project incorporates the following software engineering principles:

- Object-oriented programming.
- Modular application development.
- Separation of concerns.
- Repository design pattern.
- Database normalisation principles.
- Transaction management.
- Exception handling.
- Automated software testing.
- Configuration management.
- Version control.
- Incremental software development.

---

## 9. Installation and Setup

### Prerequisites

- Python
- Git
- Windows or a compatible Python environment

### Step 1: Clone the Repository

```bash
git clone https://github.com/StanMbatha/Compliance_Platform.git
cd Compliance_Platform
```

Authorised repository access is required while the repository remains private.

### Step 2: Create a Virtual Environment

```powershell
python -m venv .venv
```

### Step 3: Activate the Virtual Environment

```powershell
.\.venv\Scripts\Activate.ps1
```

### Step 4: Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### Step 5: Initialise Database Migrations

```bash
alembic upgrade head
```

### Step 6: Start the Application

```bash
python main.py
```

Initial administrator account configuration may be required before login.

The setup instructions will be refined and verified as development progresses.

---

## 10. Software Testing

The project includes automated tests covering:

- User authentication.
- Employee management.
- Department management.
- Compliance calculations.
- Database integrity.
- Dashboard statistics.
- Database backup validation.
- Database restoration.
- Audit logging.
- Excel import and export.

### Run the Test Suite

```bash
python -m pytest
```

Automated testing helps identify software defects, verify application functionality and reduce the risk of introducing new problems during development.

---

## 11. Security and Data Protection

The application incorporates several security measures:

- Password hashing using bcrypt.
- Role-based access control.
- Environment-based configuration.
- Database integrity validation.
- Administrative permission checks.
- Audit logging.
- Exclusion of sensitive files from version control.

Operational databases, employee information, confidential spreadsheets, credentials and application logs are excluded from the intended repository contents.

The application remains under development and requires further security assessment before production deployment.

---

## 12. Artificial Intelligence in Development

Artificial intelligence is used as a development assistant throughout the project.

AI-assisted development supports:

- Software architecture planning.
- Code implementation.
- Technical problem-solving.
- Debugging.
- Database design.
- Software testing.
- Technical documentation.
- Learning new programming concepts.

The development approach combines human decision-making, engineering principles and AI-assisted programming.

Generated solutions are reviewed, tested and refined during implementation.

---

## 13. Skills Demonstrated

### Software Development

- Python programming.
- Desktop application development.
- Object-oriented programming.
- Database integration.
- User interface development.
- Software architecture.
- Software debugging.
- Automated testing.

### Database Engineering

- Relational database design.
- SQL and SQLite.
- Database migrations.
- Object Relational Mapping.
- Database integrity.
- Backup and recovery.

### Security

- User authentication.
- Password hashing.
- Access control.
- Configuration management.
- Audit logging.

### Professional Skills

- Analytical thinking.
- Engineering problem-solving.
- Technical research.
- Project planning.
- Technical documentation.
- AI-assisted software development.

---

## 14. Development Roadmap

| Feature | Status |
|---|---|
| Application architecture | Implemented |
| Database models | Implemented |
| Repository layer | Implemented |
| User authentication | Implemented |
| Employee management | Implemented |
| Compliance engine | Implemented |
| Dashboard | Implemented |
| Audit logging | Implemented |
| Database backup and recovery | Implemented |
| Automated testing | Ongoing |
| Excel integration | Under development |
| Password recovery | Planned |
| Automated expiry notifications | Planned |
| PostgreSQL integration | Planned |
| Multi-user deployment | Planned |
| Web-based application | Future consideration |

---

## 15. Developer

**Sphesihle Zwane**

Software Development | Electrical Engineering | Applied Artificial Intelligence

Bachelor of Engineering Technology in Electrical Engineering  
University of Johannesburg, South Africa

**Professional Interests**

- Software engineering
- Python development
- Database engineering
- Artificial intelligence
- Automation
- Electrical engineering
- Cloud computing and security

**GitHub:** [StanMbatha](https://github.com/StanMbatha)

---

## 16. Project Status and Confidentiality

This project is under active development.

Access to the source code is restricted while development and confidentiality reviews are ongoing.

No real employee records or confidential operational data should be distributed with this project.

---

**Transforming manual processes into intelligent software solutions.**

*Designed with engineering principles. Developed through software. Enhanced by artificial intelligence.*

