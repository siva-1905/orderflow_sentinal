
orderflow_sentinel

Running the Project with Docker

OrderFlow Sentinel can be run using Docker Compose. Docker starts the FastAPI backend and React + Vite dashboard together.

Prerequisites

- Docker Desktop installed and running.
- Docker Compose available.

Start the Application

Open a terminal in the project root directory and run:

```powershell
docker compose up --build -d
```

This builds the images and starts both services.

Access the Application

- **React Dashboard:** http://localhost:5173
- **Backend API:** http://localhost:8000
- **API Documentation:** http://localhost:8000/docs

Stop the Application

Run:

```powershell
docker compose down
```

This stops and removes the containers while preserving the database volume.

Database Persistence

The SQLite database is stored in a named Docker volume:

`orderflow-team_sentinel_data`

The database is mounted at `/app/data/sentinel.db` inside the backend container. Its data is preserved when containers are stopped and recreated.

**Important:** Do not use `docker compose down -v` unless you intend to delete the database volume.

Payment Threshold Configuration

The payment automation thresholds can be configured through environment variables:

| Variable | Default | Description |
|---|---:|---|
| `PAYMENT_LOW_THRESHOLD` | 1 | Verified human resolutions required for low-risk payments |
| `PAYMENT_MEDIUM_THRESHOLD` | 3 | Verified human resolutions required for medium-risk payments |

High-risk uncertain payments remain subject to manual review.

Check Container Status

Run:

```powershell
docker compose ps
```

To view service logs:

```powershell
docker compose logs
```