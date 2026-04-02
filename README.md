# InvisionU Admissions Helper Backend

Backend API for the InvisionU admissions workflow. It handles candidate authentication, multi-step application submission, case-question workflows, file storage, admissions review, and automated evaluation pipelines for presentation videos and case answers.

## What This Project Does

The system supports two main actors:

- Candidates
  - Register and log in
  - Fill out a multi-section application
  - Upload required application files, including a presentation video
  - Submit the application
  - Receive a case question
  - Start, save, and submit a timed case answer

- Admissions staff
  - Review submitted applications
  - Search and filter the application list
  - Inspect uploaded files
  - Create case questions
  - Review automated assessment output
  - Set final decision status and mark decisions as sent

After a candidate submits an application, the backend queues background processing for the uploaded presentation video:

1. Extract audio from the video with `ffmpeg`
2. Transcribe the audio with `faster-whisper`
3. Send the transcript to an external DRIVE evaluator service

When a candidate submits a case answer, the backend also queues an evaluation request to a separate DRIVE-Score service.

## Technology Stack

- Python 3.12
- FastAPI for the HTTP API
- SQLAlchemy 2.0 ORM
- Alembic for database migrations
- PostgreSQL as the primary database
- MinIO or any S3-compatible object storage for application files
- `boto3` for object storage integration
- JWT auth with `PyJWT`
- Password hashing with `argon2-cffi`
- `faster-whisper` for audio transcription
- `ffmpeg` for video-to-audio extraction
- `uv` for dependency management and command execution
- Docker and Docker Compose for local orchestration
- Resend for email delivery

## Architecture Overview

The application is split into a few clear parts:

- API service
  - Exposes REST endpoints under `/api`
  - Handles authentication, application editing, case flow, and admissions review

- PostgreSQL
  - Stores users, refresh tokens, applications, uploaded file metadata, case questions, case answers, and evaluation results

- Object storage
  - Stores uploaded documents, presentation videos, and extracted audio files
  - The included `docker-compose.yml` uses MinIO locally

- Background workers
  - `app.workers.audio_extraction_worker`
    - Processes presentation videos
    - Runs audio extraction and presentation evaluation jobs
  - `app.workers.drive_score_worker`
    - Processes case-answer evaluation jobs

- External services
  - DRIVE evaluator service for presentation transcript evaluation
  - DRIVE-Score service for essay or case-answer scoring
  - Resend for outbound email notifications

## Main Domain Flow

### 1. Candidate application

Candidates work through these sections:

- `profile`
- `identity`
- `family`
- `address`
- `contacts`
- `education`
- `questionnaire`
- `social_support`
- `consents`

Required uploaded file categories include:

- `id_document`
- `presentation_video`
- `english_results`
- `certificate`

The application cannot be submitted until:

- All required sections are present
- All required files are uploaded
- The uploaded files still exist in object storage
- At least one current case question exists in the system

### 2. Case flow

Once an application is submitted:

- The application moves to `case_sent`
- A case-notification email can be sent to the candidate
- The candidate can start the current case question
- The candidate has a time limit controlled by `CASE_DURATION_MINUTES`
- Submitting the case answer moves the application to `case_answered`
- The case answer is queued for DRIVE-Score evaluation

### 3. Admissions review

Admissions users can:

- List and filter applications
- Open a single application
- View assessment output
- View the submitted case answer
- Set a decision status
- Mark a decision as sent

## Status Model

### `form_status`

- `draft`
- `submitted`

### `pipeline_stage`

- `pending`
- `case_sent`
- `case_answered`
- `committee_review`
- `decision_sent`

### `decision_status`

- `pending`
- `shortlisted`
- `discussion`
- `rejected`

## API Overview

Base prefix: `/api`

Useful built-in endpoints:

- `GET /health`
- `GET /docs`
- `GET /openapi.json`

Main route groups:

- `/api/auth`
  - candidate registration
  - login
  - token refresh
  - logout
  - current user lookup

- `/api/candidate/application`
  - read or auto-create current candidate application
  - save application sections
  - upload and delete files
  - submit application

- `/api/candidate/case`
  - read current case
  - start case
  - save answer draft
  - submit case answer

- `/api/applications`
  - admissions-only application list and detail endpoints
  - assessment endpoints
  - file download endpoints
  - decision update endpoints

- `/api/cases`
  - admissions-only case-question management

## Repository Structure

```text
.
├── app/
│   ├── api/                  # FastAPI routers and auth dependencies
│   ├── core/                 # settings, DB session, security helpers
│   ├── models/               # SQLAlchemy models
│   ├── schemas/              # Pydantic request/response schemas
│   ├── services/             # business logic and external integrations
│   └── workers/              # background worker entry points
├── alembic/                  # database migrations
├── docs/                     # extra project documentation
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
└── .env.example
```

## Environment Variables

The full example configuration is in `.env.example`.

Important variables:

- `DATABASE_URL`
- `JWT_SECRET_KEY`
- `ACCESS_TOKEN_EXPIRE_MINUTES`
- `REFRESH_TOKEN_EXPIRE_DAYS`
- `S3_ENDPOINT_URL`
- `S3_PUBLIC_ENDPOINT_URL`
- `S3_ACCESS_KEY`
- `S3_SECRET_KEY`
- `S3_BUCKET_NAME`
- `MAX_DOCUMENT_UPLOAD_BYTES`
- `MAX_VIDEO_UPLOAD_BYTES`
- `FFMPEG_BINARY`
- `CASE_DURATION_MINUTES`
- `WHISPER_MODEL_SIZE`
- `WHISPER_DEVICE`
- `WHISPER_COMPUTE_TYPE`
- `DRIVE_EVALUATOR_BASE_URL`
- `DRIVE_SCORE_BASE_URL`
- `RESEND_API_KEY`
- `EMAIL_FROM`
- `FRONTEND_BASE_URL`

Notes:

- `S3_PUBLIC_ENDPOINT_URL` is used when generating presigned download URLs for clients.
- `S3_PUBLIC_ENDPOINT_URL` must be reachable by the browser or frontend client. Do not leave it as the internal Docker hostname.
- `RESEND_API_KEY` is optional. If it is missing, emails are skipped and a warning is logged.
- The evaluation services are required only if you want the automated scoring pipeline to complete successfully.

## Running With Docker

This is the fastest way to start the full local stack.

### 1. Prepare environment

```bash
cp .env.example .env
```

Update any values you need in `.env`.

### 2. Start everything

```bash
docker compose up --build
```

This starts:

- `postgres`
- `minio`
- `createbuckets`
- `migrate`
- `api`
- `worker`
- `drive_worker`

Local services:

- API: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`
- MinIO API: `http://localhost:9000`
- MinIO Console: `http://localhost:9001`

## Running Locally Without Docker

### Prerequisites

- Python 3.12+
- `uv`
- PostgreSQL
- S3-compatible object storage or MinIO
- `ffmpeg`

### 1. Install dependencies

```bash
uv sync
```

### 2. Configure environment

```bash
cp .env.example .env
```

Make sure your `.env` points to working PostgreSQL and object-storage instances.

### 3. Run migrations

```bash
uv run alembic upgrade head
```

### 4. Start the API

```bash
uv run uvicorn app.main:app --reload
```

### 5. Start background workers

In a separate terminal:

```bash
uv run python -m app.workers.audio_extraction_worker
```

In another terminal:

```bash
uv run python -m app.workers.drive_score_worker
```

## Creating an Admissions User

Public registration creates candidate users only. If you need an admissions account in local development, create one manually:

```bash
uv run python -c "from app.core.database import SessionLocal; from app.services.auth_service import create_admissions_user; db = SessionLocal(); create_admissions_user(db, email='admin@example.com', password='change-me'); db.close()"
```

## File Upload and Storage Behavior

- Application files are uploaded directly through the API as multipart form data.
- File binaries are stored in S3-compatible object storage.
- File metadata is stored in PostgreSQL.
- Download links are returned as presigned URLs.
- Single-file categories replace the previous file on re-upload.
- Submitted applications cannot modify files.

## Automated Evaluation Pipeline

### Presentation evaluation

Triggered when a submitted application includes a presentation video:

1. Video file is downloaded from object storage
2. Audio is extracted into WAV format with `ffmpeg`
3. Audio is transcribed with `faster-whisper`
4. Transcript is sent to the external DRIVE evaluator
5. Results are stored on the application

### Case answer evaluation

Triggered when a candidate submits a case answer:

1. Essay text is extracted from the answer payload
2. Request is sent to the DRIVE-Score service
3. Scoring output is persisted with the case answer

Both pipelines support:

- queueing
- retry attempts
- stale-job requeueing
- failure tracking

## Authentication

The API uses bearer-token authentication with:

- short-lived access tokens
- refresh tokens stored in the database
- role-based access control for `candidate` and `admissions`

Candidate-only and admissions-only routes are enforced in the API layer.

## Database and Migrations

- SQLAlchemy models live in `app/models`
- Alembic migrations live in `alembic/versions`
- The Docker setup runs `alembic upgrade head` automatically through the `migrate` service

## Current Limitations and Notes

- There is no built-in admissions-user bootstrap endpoint.
- Automated evaluation depends on external services configured through environment variables.
- Email sending depends on Resend configuration.
- Whisper models are downloaded at runtime and cached using `WHISPER_MODEL_CACHE_DIR`.

## Development Summary

This backend is a fairly standard FastAPI service with a few important additions:

- object storage for binary uploads
- asynchronous worker-based media processing
- transcription with `faster-whisper`
- external scoring integrations
- role-based admissions workflow support

If you want to explore the API quickly after startup, open `http://localhost:8000/docs`.
