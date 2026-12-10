"""Application configuration loaded from environment variables."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    database_url: str = (
        "postgresql+psycopg2://pizza:pizza@localhost:5432/pizza_tracker"
    )

    # Auth0 (placeholders until a real tenant is configured).
    # TODO: set these to real values once an Auth0 tenant/application exists.
    auth0_domain: str = "CHANGE_ME.us.auth0.com"
    auth0_client_id: str = "CHANGE_ME"
    auth0_client_secret: str = "CHANGE_ME"
    auth0_audience: str = "https://pizza-tracker-api"

    # When true (default until Auth0 is wired up), authentication is stubbed
    # out: requests are treated as an authenticated mock user instead of
    # verifying a real JWT. Set to "false" once real Auth0 credentials are
    # configured so FastAPI verifies JWTs via JWKS.
    auth_stub_mode: bool = True

    # Geocoding (Phase 2 — Map & Location). Same stub-until-configured
    # pattern as Auth0 above: with no real API key, pizzeria addresses are
    # geocoded by a deterministic fake geocoder (see app/geocoding.py) so
    # local dev/CI always has pins to render on the map, without requiring
    # real credentials. Set GEOCODING_PROVIDER=google and GOOGLE_MAPS_API_KEY
    # to a real key to geocode real-world addresses via the Google Maps
    # Geocoding API.
    geocoding_provider: str = "stub"
    google_maps_api_key: str = ""

    # Photo storage (Phase 4 — Media). Same stub-until-configured pattern as
    # Auth0/geocoding above: with "stub" (the default), uploaded photos are
    # written to local disk and served from a dev-only FastAPI route, so the
    # full presigned-upload -> Celery-processing -> CDN-URL pipeline is
    # exercisable in local dev/CI without real AWS credentials. Set
    # STORAGE_PROVIDER=s3 plus AWS_S3_BUCKET/AWS_REGION/AWS credentials (and
    # ideally CLOUDFRONT_DOMAIN) once a real bucket/distribution exist —
    # nothing else needs to change, get_storage_client() picks the real S3
    # client automatically.
    storage_provider: str = "stub"
    aws_s3_bucket: str = "CHANGE_ME"
    aws_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    # Public CDN hostname in front of the bucket (e.g. "d123abc.cloudfront.net").
    # Falls back to a direct S3 URL (not recommended for prod) if left blank.
    cloudfront_domain: str = ""
    # Local-disk root used only by the stub storage client.
    stub_storage_dir: str = "./.stub_storage"

    # Photo upload limits, enforced server-side on presign + processing.
    max_photos_per_rating: int = 5
    max_photo_size_bytes: int = 10 * 1024 * 1024  # 10 MB
    max_photo_dimension_px: int = 4096
    allowed_photo_content_types: tuple[str, ...] = (
        "image/jpeg",
        "image/png",
        "image/webp",
    )

    # AI photo tagging (Phase 4 — Media). "stub" (default) returns
    # deterministic fake tags derived from the image bytes, so tagging is
    # fully exercisable without a real vision API key. Swap in a real
    # provider later (e.g. AWS Rekognition) behind the same
    # AITaggingClient interface in app/ai_tagging.py.
    ai_tagging_provider: str = "stub"

    # Celery / Redis (Phase 4 — Media): async photo processing queue.
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/0"
    # When true, Celery tasks run synchronously in-process instead of via a
    # worker/broker — used by the test suite so pytest doesn't require a
    # running Redis instance.
    celery_task_always_eager: bool = False


settings = Settings()
