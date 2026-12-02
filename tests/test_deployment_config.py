from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_image_starts_uvicorn_without_running_migrations_or_seed_admin() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert 'CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]' in dockerfile
    assert "alembic upgrade" not in dockerfile
    assert "seed_admin" not in dockerfile
    assert "COPY .env" not in dockerfile
    assert "USER app" in dockerfile


def test_compose_keeps_postgres_private_and_persistent() -> None:
    compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")

    assert "image: postgres:17-alpine" in compose
    assert "postgres_data:/var/lib/postgresql/data" in compose
    assert "restaurant_uploads:/app/app/uploads" in compose
    assert "uploads_permissions:" in compose
    assert "chown -R 10001:10001 /app/app/uploads" in compose
    assert "service_completed_successfully" in compose
    assert "DATABASE_URL:" in compose
    assert "RATE_LIMIT_MAX_REQUESTS:" in compose
    assert 'profiles: ["maintenance"]' in compose
    assert 'command: ["python", "-m", "alembic", "upgrade", "head"]' in compose
    assert 'command: ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]' in compose
    assert "ports:" not in compose


def test_dockerignore_excludes_secrets_and_development_files() -> None:
    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")

    assert ".env" in dockerignore
    assert ".env.*" in dockerignore
    assert "tests/" in dockerignore
    assert "tools/" in dockerignore


def test_env_example_documents_compose_and_optional_push_settings() -> None:
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")

    for variable in (
        "DATABASE_URL=",
        "POSTGRES_DB=",
        "POSTGRES_USER=",
        "POSTGRES_PASSWORD=",
        "APP_ENV=",
        "APP_SECRET_KEY=",
        "ADMIN_USERNAME=",
        "ADMIN_PASSWORD=",
        "TRUSTED_HOSTS=",
        "COOKIE_SECURE=",
        "FORWARDED_ALLOW_IPS=",
        "VAPID_PUBLIC_KEY=",
        "VAPID_PRIVATE_KEY=",
        "VAPID_SUBJECT=",
        "PUSH_ALLOWED_ENDPOINT_HOSTS=",
        "RATE_LIMIT_MAX_REQUESTS=",
    ):
        assert variable in env_example
