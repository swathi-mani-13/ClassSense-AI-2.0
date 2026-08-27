# STAGE 4 — Attendance & Presence Monitoring Engine
## AI Classroom Monitoring System

### Overview
**Stage 4** is the intelligence and presence analytics module of the AI Classroom Monitoring platform. While Stages 1–3 handle video frame capture, face detection, and biometric face recognition, **Stage 4** solves the fundamental problem:

> *"Face recognition alone is not enough. Is the identified student actually present and participating in the classroom throughout the class session?"*

Stage 4 converts upstream face-recognition events into actionable attendance, late-entry tracking, continuous presence verification, presence restoration, possible early-exit flagging, anomalies, and camera health metrics.

---

### Key Capabilities & Rules

1. **Initial Attendance Recording**
   - Ingests recognized student events (`student_id`, `class_id`, `period_id`, `camera_id`, `confidence`, `timestamp`).
   - Ensures zero duplicate attendance sessions for the same student, class period, and date.
   - Marks initial attendance as `PRESENT`.

2. **Late Entry Detection**
   - Compares first detection time against `class_start_time` and configurable `LATE_THRESHOLD_MINUTES` (default 5 minutes).
   - If `detection_time <= class_start + threshold` $\rightarrow$ `ON_TIME` (`late_minutes = 0`).
   - If `detection_time > class_start + threshold` $\rightarrow$ `LATE` (`late_minutes = actual_delta`), logs `LATE_ENTRY` anomaly.

3. **Continuous Presence Verification**
   - Periodically verifies presence across class intervals (`VERIFICATION_INTERVAL_MINUTES`, default 10 minutes).
   - If a student is not detected in a verification interval, marks presence as `PRESENCE_UNVERIFIED` (NOT absent) to account for face turn-away, occlusion, poor lighting, or temporary camera angle changes.

4. **Presence Restoration**
   - When a previously `PRESENCE_UNVERIFIED` student is detected again in a subsequent interval, flags `PRESENCE_RESTORED`.
   - Records restored timestamp, calculates previous unverified duration, and updates the existing attendance session without creating duplicate records.

5. **Possible Early Exit & Presence Exception**
   - If a student is unverified for $\ge$ `ABSENCE_CONFIRMATION_INTERVALS` (default 3 consecutive intervals), flags `PRESENCE_EXCEPTION` and sets `possible_exit = True`.
   - **Safe Terminology Rule**: Never claims *"Student definitely left the classroom"*; safely displays *"Possible Early Exit"* due to potential occlusion or lighting factors.

6. **Historical Attendance Percentage & Classification**
   - Formula: $\text{Attendance } \% = \left(\frac{\text{Present Days}}{\text{Working Days}}\right) \times 100$
   - Classifications:
     - $\ge 75\%$ $\rightarrow$ `GOOD`
     - $65\% - 74.9\%$ $\rightarrow$ `WARNING`
     - $< 65\%$ $\rightarrow$ `CRITICAL`

7. **Multi-Category Anomaly Detection**
   - Detects and records:
     1. `UNKNOWN_FACE`: Unregistered face detected.
     2. `LOW_CONFIDENCE`: Face recognition confidence $< 0.80$ threshold (attendance not marked).
     3. `DUPLICATE_RECOGNITION`: Multiple recognitions within 30-second deduplication window.
     4. `PRESENCE_MISSING`: Missed recognition in interval.
     5. `LATE_ENTRY`: Arrived after late threshold.
     6. `POSSIBLE_EARLY_EXIT`: Consecutive missed intervals.
     7. `CAMERA_OFFLINE`: Camera heartbeat missing.
     8. `MISSING_RECOGNITION_DATA`: Missing stream data.

8. **Camera & Data Health Monitoring**
   - Monitors camera heartbeats. If a camera goes offline, records `CAMERA_OFFLINE` / `MISSING_RECOGNITION_DATA` anomalies without falsely penalizing student attendance records.

---

### Architecture & Directory Structure

```text
├── backend/
│   ├── app/
│   │   ├── config.py                 # Pydantic v2 dynamic configuration & thresholds
│   │   ├── database.py               # SQLAlchemy SQLite/PostgreSQL engine
│   │   ├── main.py                   # FastAPI app, CORS, lifespan & WebSocket router
│   │   ├── seed.py                   # Demo database seeder (students, classes, history)
│   │   ├── models/
│   │   │   └── entities.py           # Student, ClassPeriod, AttendanceSession, PresenceEvent, Anomaly, Camera
│   │   ├── schemas/
│   │   │   └── attendance_schemas.py # Pydantic request/response & DTO models
│   │   ├── stage4/
│   │   │   ├── engine.py             # Core Attendance & Presence Orchestrator
│   │   │   ├── deduplicator.py       # Sliding-window deduplication service
│   │   │   ├── presence_tracker.py   # Continuous interval verifier & exit evaluator
│   │   │   ├── anomaly_detector.py   # Anomaly Logger & Severity Manager
│   │   │   ├── camera_health.py      # Camera Heartbeat & Health Service
│   │   │   └── metrics.py            # Percentage & Classification Calculator
│   │   ├── stages_pipeline/
│   │   │   ├── contracts.py          # Clean interfaces for Stages 1, 2, and 3
│   │   │   └── simulator.py          # Upstream vision event simulator
│   │   └── routes/
│   │       └── attendance.py         # REST endpoints and WebSocket stream
│   └── tests/
│       └── test_stage4_engine.py     # Comprehensive 12-test automated pytest suite
├── frontend/                         # Modern React 18 + Vite real-time glassmorphic dashboard
├── .env.example                      # Configurable environment parameters
└── README.md                         # Project documentation
```

---

### API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/attendance/event` | Ingest upstream recognition event from Stages 1–3 |
| `POST` | `/api/attendance/verify-presence` | Trigger periodic presence interval verification |
| `POST` | `/api/attendance/camera/heartbeat` | Record camera heartbeat & telemetry |
| `GET` | `/api/attendance/summary` | Dashboard summary KPIs & student roster |
| `GET` | `/api/attendance/student/{student_id}` | Get attendance sessions for student |
| `GET` | `/api/attendance/student/{student_id}/timeline` | Student presence timeline & badges |
| `GET` | `/api/attendance/student/{student_id}/percentage` | Student attendance % and classification |
| `GET` | `/api/attendance/anomalies` | List filtered anomalies |
| `PATCH`| `/api/attendance/anomalies/{id}/resolve` | Resolve anomaly with notes |
| `GET` | `/api/attendance/camera/status` | List camera health statuses |
| `GET` | `/api/attendance/config` | Retrieve current engine thresholds |
| `PUT` | `/api/attendance/config` | Update thresholds at runtime |
| `WS` | `/ws/attendance` | Real-time WebSocket event broadcaster |

---

### Running the System

#### 1. Backend Setup & Startup
```powershell
# In root directory:
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```
Swagger UI is accessible at: `http://localhost:8000/docs`

#### 2. Run Automated Tests
```powershell
python -m pytest backend/tests/test_stage4_engine.py -v
```

#### 3. Frontend Dashboard Startup
```powershell
cd frontend
npm.cmd run dev
```
Dashboard is accessible at: `http://localhost:5173`
