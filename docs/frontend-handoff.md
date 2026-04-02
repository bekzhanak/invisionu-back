# Frontend Handoff

This document summarizes the current unsubmitted backend changes from the frontend point of view.

## Base API

- Base prefix: `/api`
- Health check: `GET /health`

## Auth State Right Now

- Candidate-owned routes still require candidate auth.
- Admissions/staff routes for applications and cases are currently open for dev use.
- Auth exists in the backend, but frontend should treat candidate routes as protected endpoints.

## Main Data Model

There are now 2 separate frontend-facing flows:

1. Application flow
- Candidate fills the main application in sections.
- Candidate submits the application.
- On submit, backend moves the application into `case_sent`.

2. Case flow
- Case question is separate from the application.
- Backend stores one global current case question.
- Candidate starts the case in frontend.
- Backend stores case answer separately.

## Status Model

Application status fields:

- `form_status`
  - `draft`
  - `submitted`

- `pipeline_stage`
  - `pending`
  - `case_sent`
  - `case_answered`
  - `committee_review`
  - `decision_sent`

- `decision_status`
  - `pending`
  - `shortlisted`
  - `discussion`
  - `rejected`

Typical lifecycle:

- Draft application: `draft / pending / pending`
- Submitted application: `submitted / case_sent / pending`
- Case answered: `submitted / case_answered / pending`
- Committee review: `submitted / committee_review / pending|shortlisted|discussion|rejected`
- Decision sent: `submitted / decision_sent / shortlisted|discussion|rejected`

## Application Response Shape

Main application read endpoints return `ApplicationDetail`.

Important fields:

- `id`
- `user_id`
- `first_name`
- `last_name`
- `full_name`
- `iin`
- `mobile_phone`
- `city`
- `gender`
- `form_status`
- `pipeline_stage`
- `decision_status`
- `submitted_at`
- `case_sent_at`
- `case_answered_at`
- `decision_sent_at`
- `current_section`
- `profile_data`
- `identity_data`
- `family_data`
- `address_data`
- `contacts_data`
- `education_data`
- `questionnaire_data`
- `social_support_data`
- `consents_data`
- `files`

Each section field is either `null` or the saved payload for that section.

## Candidate Application Endpoints

These are candidate-auth routes.

### `GET /api/candidate/application`

Returns the current candidate application.

Behavior:
- If the candidate does not have an application yet, backend creates a draft automatically.

### `PUT /api/candidate/application/sections/profile`

Payload:

```json
{
  "first_name": "Aruzhan",
  "last_name": "Nurgaliyeva",
  "patronymic": "Serikovna",
  "date_of_birth": "2007-03-15",
  "gender": "Female"
}
```

### `PUT /api/candidate/application/sections/identity`

Payload:

```json
{
  "citizenship": "Kazakhstan",
  "iin": "070315500123",
  "identity_document_type": "Passport",
  "document_no": "N12345678",
  "authority": "Ministry of Internal Affairs",
  "date_of_issue": "2024-01-10"
}
```

### `PUT /api/candidate/application/sections/family`

Payload:

```json
{
  "father": {
    "last_name": "Nurgaliyev",
    "first_name": "Serik",
    "patronymic": null,
    "mobile_phone": "+77010000001"
  },
  "mother": {
    "last_name": "Nurgaliyeva",
    "first_name": "Ainur",
    "patronymic": null,
    "mobile_phone": "+77010000002"
  },
  "guardian": null
}
```

### `PUT /api/candidate/application/sections/address`

Payload:

```json
{
  "country": "Kazakhstan",
  "region": "Almaty Region",
  "city": "Almaty",
  "street": "Abay",
  "house": "12",
  "apartment": "45"
}
```

### `PUT /api/candidate/application/sections/contacts`

Payload:

```json
{
  "mobile_phone": "+77010000000",
  "instagram_handle": "aru.example",
  "telegram_handle": "aru_example",
  "whatsapp_number": "+77010000000"
}
```

### `PUT /api/candidate/application/sections/education`

Payload:

```json
{
  "presentation_link": "https://drive.google.com/...",
  "english_exam_type": "IELTS 6.0",
  "certificate_type": "UNT"
}
```

### `PUT /api/candidate/application/sections/questionnaire`

Payload:

```json
{
  "answers": {
    "q1": "answer",
    "q2": "answer"
  }
}
```

### `PUT /api/candidate/application/sections/social-support`

Payload:

```json
{
  "has_social_status_certificate": true,
  "additional_information": "Optional note"
}
```

### `PUT /api/candidate/application/sections/consents`

Payload:

```json
{
  "privacy_policy_accepted": true,
  "age_confirmation_accepted": true
}
```

Both booleans must be `true` or backend rejects the request.

### `POST /api/candidate/application/files`

This endpoint currently stores file metadata only.

It does not upload the actual binary file.

Payload:

```json
{
  "section": "identity",
  "category": "id_document",
  "object_key": "applications/1/id/passport.pdf",
  "original_name": "passport.pdf",
  "mime_type": "application/pdf",
  "size_bytes": 1048576
}
```

Current file categories:

- `id_document`
- `english_results`
- `certificate`
- `additional_document`
- `social_status_document`
- `father_income_document`
- `mother_income_document`
- `guardian_income_document`

### `POST /api/candidate/application/submit`

Final application submit.

Backend checks:

- required sections exist
- required file categories exist
- a current case question exists

Required section groups:

- `profile`
- `identity`
- `family`
- `address`
- `contacts`
- `education`
- `questionnaire`
- `consents`

Required file categories:

- `id_document`
- `english_results`
- `certificate`

If valid:

- `form_status = submitted`
- `pipeline_stage = case_sent`
- `decision_status = pending`
- `submitted_at` is set
- `case_sent_at` is set
- backend sends case notification email

## Case Endpoints

### Admissions / Dev Endpoints

These are currently open.

### `POST /api/cases`

Creates a new case question.

Payload:

```json
{
  "title": "Community Impact Case",
  "prompt": "Explain how you would solve..."
}
```

Important behavior:

- the latest created case is treated as the current case
- backend notifies already-submitted applicants after case creation

### `GET /api/cases`

Returns:

```json
{
  "items": [
    {
      "id": 1,
      "title": "Community Impact Case",
      "prompt": "Explain how you would solve...",
      "created_at": "...",
      "updated_at": "..."
    }
  ]
}
```

### `GET /api/cases/current`

Returns the latest created case question.

### `GET /api/cases/{case_id}`

Returns a specific case question by id.

## Candidate Case Endpoints

These are candidate-auth routes.

### `GET /api/candidate/case`

Returns:

```json
{
  "case_question": {
    "id": 1,
    "title": "Community Impact Case",
    "prompt": "Explain how you would solve...",
    "created_at": "...",
    "updated_at": "..."
  },
  "answer": {
    "id": 10,
    "case_question_id": 1,
    "application_id": 3,
    "answer_payload": {
      "text": "..."
    },
    "started_at": "...",
    "submitted_at": null,
    "created_at": "...",
    "updated_at": "..."
  },
  "duration_minutes": 30,
  "expires_at": "..."
}
```

Behavior:

- if candidate has not started yet, `answer` may be `null`

### `POST /api/candidate/case/start`

Starts the case timer on backend.

Behavior:

- creates a `case_answers` row if missing
- sets `started_at`
- returns current case + answer state + `expires_at`

### `PUT /api/candidate/case/answer`

Saves in-progress answer.

Payload:

```json
{
  "answer": {
    "text": "draft answer",
    "structured_answers": {
      "part1": "..."
    }
  }
}
```

Notes:

- backend accepts a flexible JSON object
- frontend can choose its own answer structure
- backend rejects updates if case duration has expired

### `POST /api/candidate/case/submit`

Final case submission.

Payload shape is the same as `PUT /answer`.

If valid:

- `case_answers.submitted_at` is set
- `applications.pipeline_stage = case_answered`
- `applications.case_answered_at` is set

## Admissions Application Endpoints

These are currently open.

### `GET /api/applications`

Query params:

- `search`
- `formStatus`
- `pipelineStage`
- `decisionStatus`
- `city`
- `gender`
- `limit`
- `offset`

### `GET /api/applications/{application_id}`

Returns full application detail, including section payloads and file metadata.

### `GET /api/applications/{application_id}/case`

Returns the case question tied to that application and the saved/submitted answer if one exists.

Response shape matches `GET /api/candidate/case`:

```json
{
  "case_question": {
    "id": 1,
    "title": "Community Impact Case",
    "prompt": "Explain how you would solve...",
    "created_at": "...",
    "updated_at": "..."
  },
  "answer": {
    "id": 10,
    "case_question_id": 1,
    "application_id": 3,
    "answer_payload": {
      "text": "..."
    },
    "started_at": "...",
    "submitted_at": "...",
    "created_at": "...",
    "updated_at": "..."
  },
  "duration_minutes": 30,
  "expires_at": "..."
}
```

Behavior:

- if the application already has a case answer, backend returns that answer and its original case question
- if the application has not started a case yet, backend falls back to the current global case and returns `answer: null`

### `POST /api/applications/{application_id}/decision`

Payload:

```json
{
  "decision_status": "shortlisted"
}
```

Allowed values:

- `shortlisted`
- `discussion`
- `rejected`

Behavior:

- sets `pipeline_stage = committee_review`
- sets `decision_status`

### `POST /api/applications/{application_id}/send-decision`

Behavior:

- sets `pipeline_stage = decision_sent`
- sets `decision_sent_at`

## Frontend Constraints / Important Notes

### 1. File upload is not finished yet

Backend only stores metadata through `/api/candidate/application/files`.

Current frontend assumption should be:

- upload binary to storage by your current temporary approach
- then call backend with the resulting `object_key` and metadata

There is no presigned upload endpoint yet.

### 2. Candidate app submit depends on a case existing

Application submit will fail if no current case question exists.

Frontend implication:

- admissions should create a case before candidates submit applications
- otherwise candidate submit will return an error

### 3. Case timer is backend-validated

Frontend should still run its own 30-minute timer and auto-submit, but backend also validates expiration from `started_at`.

Current backend source of truth:

- `CASE_DURATION_MINUTES`
- default is `30`

### 4. Case question is “latest created case”

There is no active/inactive switching yet.

Frontend/admin implication:

- the newest case is treated as the current one

### 5. Candidate answer payload is intentionally flexible

Backend accepts `answer: { ... }` as free-form JSON.

Frontend team can choose:

- single rich text field
- multiple question parts
- autosave structure

as long as it is sent under the `answer` key.

### 6. Candidate routes still expect auth

Candidate routes currently depend on authenticated candidate user context.

If frontend needs a temporary dev shortcut, that still has to be added separately.

## Recommended Frontend Build Order

1. Candidate application load/save by section
2. File metadata submission after each upload
3. Final application submit
4. Admissions case creation screen
5. Candidate case start / autosave / submit flow
6. Admissions applications list + detail + decision actions

## Env Assumptions That Affect Frontend

Relevant backend envs:

- `FRONTEND_BASE_URL`
  - used in case notification email link
  - default: `http://localhost:3000`

- `CASE_DURATION_MINUTES`
  - case timer duration
  - default: `30`

## Suggested Frontend Questions Back To Backend

- whether candidate auth should stay required during frontend dev or be temporarily bypassed
- what storage flow should be used before presigned upload endpoints exist
- exact final frontend route that should receive the case notification email link
