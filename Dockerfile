FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && adduser --disabled-password --gecos "" portfolio
COPY --chown=portfolio:portfolio manage.py ./
COPY --chown=portfolio:portfolio core/ core/
COPY --chown=portfolio:portfolio assistant_service/ assistant_service/
COPY --chown=portfolio:portfolio portfolio_project/ portfolio_project/
COPY --chown=portfolio:portfolio templates/ templates/
COPY --chown=portfolio:portfolio static/ static/
COPY --chown=portfolio:portfolio scripts/start_render.py scripts/
RUN mkdir /app/staticfiles && chown portfolio:portfolio /app/staticfiles

USER portfolio
CMD ["python", "scripts/start_render.py"]
