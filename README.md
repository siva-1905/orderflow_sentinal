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

Open the dashboard using:

**React Dashboard:** http://localhost:5173

- Backend API: http://localhost:8000
- API Documentation: http://localhost:8000/docs

**Important:** Open the dashboard using `http://localhost:5173`, not `http://127.0.0.1:5173`, because the backend CORS configuration allows the localhost origin.

Load the Six Sample Incidents

To load the six sample incidents, first make sure the containers are running. Then execute:

```powershell
docker compose exec backend python -m pipeline.loop
```

Stop the Application

Run:

```powershell
docker compose down
```

This stops and removes the containers while preserving the database volume.

Database Persistence

The SQLite database is stored in a named Docker volume:

`sentinel_data`

Docker Compose adds the project folder name as a prefix to the actual volume name.

The database is mounted at `/app/data/sentinel.db` inside the backend container. Its data is preserved when containers are stopped and recreated.

**Important:** Do not use `docker compose down -v` unless you intend to delete the database volume.

Reset the Demo

For rehearsal purposes only, to reset the demo and delete its stored database data, run:

```powershell
docker compose down -v
docker compose up -d
```

**Warning:** The `-v` option permanently deletes the Docker database volume and its data. Use it only when you intentionally want a fresh demo environment.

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