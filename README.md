# 🚨 Alerting & Notification Platform

A lightweight yet powerful alerting and notification system designed to **balance administrator configurability with user control**.  
It allows admins to create and manage alerts with specific visibility rules, while users can receive, view, and snooze these notifications.

---

## 📑 Table of Contents
- [🚨 Alerting \& Notification Platform](#-alerting--notification-platform)
  - [📑 Table of Contents](#-table-of-contents)
  - [📂 Project Structure](#-project-structure)
  - [🏗️ System Architecture](#️-system-architecture)
  - [🗄️ Database Schema](#️-database-schema)
  - [🎨 Design Patterns Used](#-design-patterns-used)
  - [🚀 Getting Started](#-getting-started)
    - [✅ Prerequisites](#-prerequisites)
    - [⚙️ Installation \& Setup](#️-installation--setup)
    - [▶️ How to Run the Application](#️-how-to-run-the-application)
  - [🌐 API Endpoints](#-api-endpoints)
    - [🔑 Admin Endpoints](#-admin-endpoints)
    - [👤 User Endpoints](#-user-endpoints)
    - [📊 Analytics Endpoint](#-analytics-endpoint)

---

## 📂 Project Structure
```
.
├── app.py              # Main Flask application file with all the logic and APIs
├── seed.py             # Script to seed the database with initial data
├── requirements.txt    # Python dependencies
└── README.md           # This file
```

---

## 🏗️ System Architecture
The application follows a **monolithic architecture** with a clear separation of concerns.  

- **Web Server (Flask):** Handles incoming API requests and routes them.  
- **Application Logic:** Business rules for alerts, notifications, and preferences.  
- **Database (SQLite):** Stores all data (users, teams, alerts, notifications).  
- **Scheduler (Simulated):** Triggers recurring notifications (via a dedicated endpoint in this MVP).  

---

## 🗄️ Database Schema
- **User:** User information & team association.  
- **Team:** Team details.  
- **Alert:** Alert details (message, severity, visibility rules, start/expiry time).  
- **NotificationDelivery:** Log of notifications sent to users.  
- **UserAlertPreference:** Tracks user state per alert (UNREAD, READ, SNOOZED).  

---

## 🎨 Design Patterns Used
- **Strategy Pattern:** For notification channels (`NotificationChannel` base, `InAppChannel` concrete). Easily extendable to Email, SMS, etc.  
- **Observer Pattern:** Users (observers) are implicitly subscribed to alerts (subjects) based on visibility.  
- **State Pattern:** `UserAlertPreference` manages alert states (`UNREAD`, `READ`, `SNOOZED`).  

---

## 🚀 Getting Started

### ✅ Prerequisites
- Python **3.7+**  
- `pip` (Python package installer)  

### ⚙️ Installation & Setup
```bash
# Clone the repository
git clone <repository_url>
cd <repository_directory>

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate   # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### ▶️ How to Run the Application
```bash
# Initialize database with sample data
python seed.py

# Run Flask server
python app.py
```

Application will be available at 👉 [http://127.0.0.1:5000](http://127.0.0.1:5000)

---

## 🌐 API Endpoints
Use **Postman** or `curl` to interact with the API.

### 🔑 Admin Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| **POST** | `/admin/alerts` | Create a new alert |
| **PUT** | `/admin/alerts/<alert_id>` | Update an existing alert |
| **GET** | `/admin/alerts` | List all alerts (with optional filters) |
| **POST** | `/admin/trigger_reminders` | Manually trigger 2-hour reminder |

**Example: Create an Alert**
```bash
curl -X POST -H "Content-Type: application/json" -d '{
  "title": "System Maintenance",
  "message": "We will be undergoing system maintenance tonight at 11 PM.",
  "severity": "Warning",
  "visibility_type": "ORGANIZATION",
  "start_time": "2025-09-25T20:00:00",
  "expiry_time": "2025-09-26T23:59:59"
}' http://127.0.0.1:5000/admin/alerts
```

---

### 👤 User Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| **GET** | `/users/<user_id>/alerts` | Get all active alerts for a user |
| **POST** | `/users/<user_id>/alerts/<alert_id>/read` | Mark an alert as read |
| **POST** | `/users/<user_id>/alerts/<alert_id>/snooze` | Snooze an alert for today |

**Example: Get User Alerts**
```bash
curl http://127.0.0.1:5000/users/1/alerts
```

---

### 📊 Analytics Endpoint
| Method | Endpoint | Description |
|--------|----------|-------------|
| **GET** | `/analytics` | Get system-wide alert metrics |

**Example: Get Analytics**
```bash
curl http://127.0.0.1:5000/analytics
```

---
✨ Built with **Flask + SQLite** for simplicity, extensibility, and clarity.
