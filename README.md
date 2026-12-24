# Nitin Daswani · Portfolio

A server-rendered Django portfolio with a comic desktop interface. Django owns the pages, forms, PostgreSQL models, content editing, and public chat endpoint. An internal FastAPI service handles Gemini replies. Vanilla JavaScript powers the terminal and chat streaming.

## Local setup on Windows

The configured workspace already has a root `.env` and a local PostgreSQL database. For a fresh workspace, copy `.env.example` to `.env`, set a random `DJANGO_SECRET_KEY`, and use the same local database password in `LOCAL_POSTGRES_PASSWORD` and `DATABASE_URL`. The Compose configuration binds PostgreSQL to port 55432 on loopback.

```powershell
docker compose up -d --wait
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py loaddata portfolio
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe -m uvicorn portfolio_project.asgi:application --host 127.0.0.1 --port 8000 --no-proxy-headers
```

Load the fixture on a fresh database. Reloading it after editing content will overwrite records with the same primary keys. The local installation created during the rebuild already has the fixture loaded.

Open [the portfolio](http://127.0.0.1:8000/) or [Portfolio studio](http://127.0.0.1:8000/admin/). In **Projects**, use **Featured** and **Sort order** to arrange the homepage. Add a public GitHub repository URL under **Links and featured order** to replace **Coming soon**. Upload project artwork and set its alt text, or select one of the bundled comic covers. Résumé links open a new browser tab and display the copy of `Desktop\RESUME.pdf` in `static/files/Nitin_Daswani_Resume.pdf`.

### Assistant and contact

The ignored root `.env` holds the configured local database URL, Django secret, FastAPI token, Gemini key, and Formspree ID. Process environment variables take precedence in deployment. `GEMINI_MODEL` defaults to Gemini 3.1 Flash-Lite. To enable Ask Nitin on a fresh installation, set `ASK_NITIN_URL=http://127.0.0.1:8001/internal/ask/`, `ASK_NITIN_TOKEN`, and `GEMINI_API_KEY`. Start FastAPI in a second terminal and restart Django after changing its environment:

```powershell
.\.venv\Scripts\python.exe -m uvicorn assistant_service.app:app --host 127.0.0.1 --port 8001 --no-proxy-headers --no-access-log
```

Django applies CSRF protection and defaults to 20 questions per visitor IP per hour. Ask Nitin retrieves curated public facts from Nitin’s résumé, GitHub, portfolio, profile links, and Django records. It prioritizes named projects and uses earlier questions to resolve follow-ups. Clearly unrelated requests are declined in Django. FastAPI checks the model’s scope decision before streaming any answer text. It caps ordinary answers at 160 output tokens and allows 240 for technical deep dives. Selected starter answers are cached for five minutes while the retrieved facts match. Chat replies stream as text. The ordinary form returns the complete answer when JavaScript is disabled.

FastAPI defaults to eight provider calls per worker, a queue of 16, and a three-second queue wait. Set `GEMINI_REQUESTS_PER_MINUTE` and `GEMINI_REQUESTS_PER_DAY` below the actual Google project quota. When the queue or budget fills, visitors see a retry message and the rest of the site remains available. Gemini applies its own project limits. [Gemini rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)

Set `FORMSPREE_FORM_ID` for contact delivery. The local root `.env` already contains the old site’s form ID. The contact page offers email, phone, WhatsApp, GitHub, and LinkedIn links. Automated tests mock Formspree delivery.

### Tests

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe scripts/check_ask_load.py
```

Django tests use a temporary PostgreSQL database, so the local user must be allowed to create databases. The load test starts isolated loopback Django and FastAPI servers. It uses a simulated provider to verify a 100-client burst, rate limiting, overload, and cancellation without using Gemini quota.

## Production with Supabase

Set `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, and `SITE_URL` on the Django host. Configure `SUPABASE_DATABASE_URL` with the direct PostgreSQL URL or Supabase’s IPv4 session pooler URL for a persistent server. The Render container includes the public Supabase CA at `/app/portfolio_project/supabase-ca.crt`. Append `?sslmode=verify-full&sslrootcert=/app/portfolio_project/supabase-ca.crt` to the connection URL. Django uses its ORM and migrations through that connection. [Supabase PostgreSQL connection guide](https://supabase.com/docs/guides/database/connecting-to-postgres)

For a dedicated portfolio Supabase project, disable the Data API before running Django’s migrations. This application accesses PostgreSQL from the server. [Supabase Data API settings](https://supabase.com/docs/guides/api/securing-your-api#disable-the-data-api)

Use a private network for FastAPI and configure the shared token on both services. When chat or contact is enabled, set `REDIS_URL` for shared request limits. Django uses it for visitor quotas and FastAPI atomically reserves the provider budget there. Configure Gemini secrets on FastAPI. Set a persistent `MEDIA_ROOT` and route `MEDIA_URL` to files uploaded by admin. Serve the public site behind HTTPS with buffering disabled for the chat route. Use `--no-proxy-headers` for Uvicorn and list the exact `DJANGO_TRUSTED_PROXY_IPS` if the reverse proxy overwrites `X-Real-IP`. Enable `DJANGO_TRUST_HTTPS_PROXY` only behind a proxy you control that overwrites the HTTPS forwarding header. Set `DJANGO_HSTS_SECONDS` after HTTPS is verified.

Enable `DJANGO_HSTS_INCLUDE_SUBDOMAINS` and `DJANGO_HSTS_PRELOAD` only after confirming every relevant subdomain is served over HTTPS and that you want the domain eligible for preload.

Before switching traffic, back up PostgreSQL and uploaded media, apply migrations, run `collectstatic` and `check --deploy`, and smoke-test the admin, résumé, contact, and Ask Nitin on staging. For an empty Supabase database, load either the bundled seed fixture or an export of the curated local `core` records. When rolling back, keep the preceding application build and restore the matching PostgreSQL and media snapshots if the schema or content changed.

## Legacy content and artwork

The public records in `core/fixtures/portfolio.json` were migrated from a read-only backup of the old portfolio. The seed includes four featured projects, with source-verified architecture, workflows, engineering decisions, and trade-offs. Keep those sections current in Portfolio Studio. Ask Nitin indexes the same fields, so an edited case study becomes available to the assistant after its short content cache refreshes. The original files and database remain in `D:\Projects`.

The built-in image tool generated the comic artwork in `static/art`. Prompts describe a developer with a laptop, a facial verification and ballot scene, a storefront, a retro computer assistant, and a face detection viewfinder on a peach CRT monitor. Local font licenses are in `static/fonts`.
