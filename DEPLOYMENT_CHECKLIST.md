# Streamlit Community Cloud Deployment Checklist

## GitHub

- Repo is public (free tier requirement).
- Default branch set (e.g., `main`).
- `requirements.txt` present and installs cleanly.
- App entrypoint is `streamlit_app.py`.

## Streamlit Cloud

- Create app → select GitHub repo/branch.
- Main file path: `streamlit_app.py`.
- After first deploy, open the app URL and confirm it loads without errors.

## Post-deploy smoke test

- Load defaults and confirm key KPIs render:
  - `PW @ 10% (M$)`
  - `Total Non-Disc CF (M$)`
  - `Abandon Date`
- Download exports and confirm files open:
  - Annual CSV
  - Monthly CSV
  - Matching XLSX workbook
