# Flask + React CMS (Render optimized, Postgres ready)

This project is a minimal headless CMS with:

- Flask 3 backend
- PostgreSQL for production
- JWT authentication
- Markdown rendering
- Scheduled publishing
- Categories and tags
- S3 image upload
- React admin UI
- Render deployment config

## Structure

- `backend/` Flask API
- `frontend/` React admin UI
- `render.yaml` Render blueprint

## Local development

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Required env vars

### Backend
- `SECRET_KEY`
- `JWT_SECRET_KEY`
- `ADMIN_USERNAME`
- `ADMIN_PASSWORD`
- `DATABASE_URL`
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `AWS_REGION`
- `S3_BUCKET`

### Frontend
- `VITE_API_BASE_URL`

## Render deployment

1. Push this folder to GitHub.
2. In Render, create a new Blueprint instance from the repo, or create services manually.
3. Render will read `render.yaml`.
4. Set the secret env vars in Render dashboard:
   - `SECRET_KEY`
   - `JWT_SECRET_KEY`
   - `ADMIN_USERNAME`
   - `ADMIN_PASSWORD`
   - `AWS_ACCESS_KEY_ID`
   - `AWS_SECRET_ACCESS_KEY`
   - `AWS_REGION`
   - `S3_BUCKET`

## Notes

- For local development you can use SQLite by setting:
  - `DATABASE_URL=sqlite:///cms.db`
- For Render production, use the Postgres database that Render provisions.
- The backend normalizes Render's Postgres URL if needed.
