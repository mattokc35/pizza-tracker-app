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

    # Recommendation cache (Phase 5 — Intelligence). "stub" (default) keeps
    # the collaborative-filtering similarity cache in an in-process dict,
    # same stub-until-configured pattern as geocoding/storage/AI tagging
    # above, so local dev/CI/pytest never need a running Redis instance.
    # Set CACHE_PROVIDER=redis (reuses CELERY_BROKER_URL unless
    # CACHE_REDIS_URL is set) once a shared cache across processes/workers
    # is needed.
    cache_provider: str = "stub"
    cache_redis_url: str = ""

    # Collaborative filtering (Phase 5 — Intelligence) cold-start
    # thresholds: a user needs at least this many of their own ratings...
    cf_min_user_ratings: int = 5
    # ...and at least this many qualifying neighbors (similarity >=
    # cf_min_similarity, computed over >= cf_min_shared_slices commonly
    # rated slices)...
    cf_min_neighbors: int = 2
    cf_min_similarity: float = 0.3
    cf_min_shared_slices: int = 2
    # ...otherwise recommendations fall back to weighted-attribute-only
    # scoring (method="weighted_fallback" instead of "collaborative").
    cf_neighbors_per_user: int = 20
    # TTL for the cached similarity neighbor list, refreshed periodically
    # by app.tasks.recompute_similarity_cache (see celery_app.py's beat
    # schedule).
    cf_cache_ttl_seconds: int = 60 * 60 * 24
    # How often the Celery beat job (app.tasks.recompute_similarity_cache)
    # refreshes that cache.
    cf_similarity_recompute_interval_seconds: int = 60 * 30

    # AI Concierge (Phase 6 — AI Concierge). Same stub-until-configured
    # pattern as Auth0/geocoding/storage/AI-tagging above: "stub" (default)
    # answers with a deterministic keyword-routed fake "LLM" that still
    # calls the *real* tool functions (search/near-me/recommendations), so
    # the full chat -> tool-call -> structured-result pipeline is
    # exercisable in local dev/CI/pytest without a real OpenAI API key. Set
    # CONCIERGE_LLM_PROVIDER=openai and OPENAI_API_KEY to a real key to use
    # OpenAI's chat-completions tool-calling API instead — nothing else
    # needs to change, get_llm_client() picks the real client
    # automatically, and falls back to the stub only on a transient
    # provider failure (not as a silent swap of a real model's output).
    concierge_llm_provider: str = "stub"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_api_base: str = "https://api.openai.com/v1"
    # Hard cap on LLM<->tool round trips per user message, so a model that
    # keeps requesting tool calls can't loop forever / run up cost.
    concierge_max_tool_hops: int = 4
    # Per-user request caps enforced via the existing pluggable
    # CacheClient (see app/cache.py) to bound LLM API cost.
    concierge_rate_limit_per_minute: int = 10
    concierge_rate_limit_per_day: int = 100

    # Account deletion / data retention (Phase 7 — Privacy & Hardening).
    # DELETE /me soft-deletes immediately (anonymizes PII, reassigns
    # authored content to the "Deleted User" placeholder, revokes login)
    # and sets purge_after = now + this many days. A scheduled Celery beat
    # job (app.tasks.purge_expired_deleted_users) hard-deletes the user row
    # itself once that TTL elapses — see docs/DATA_RETENTION.md.
    account_deletion_retention_days: int = 30
    # How often the beat job checks for/purges expired deleted accounts.
    account_deletion_purge_interval_seconds: int = 60 * 60 * 6

    # Observability (Phase 7 — Privacy & Hardening). Same stub-until-
    # configured pattern as every other integration in this app: Sentry is
    # only initialized (see app/observability.py) if a DSN is actually set,
    # so local dev/CI never needs a real Sentry project. Error tracking is
    # deliberately kept this simple — no Prometheus/Grafana/tracing.
    sentry_dsn: str = ""
    sentry_environment: str = "development"
    sentry_traces_sample_rate: float = 0.0
    # Logging (CloudWatch-friendly). "json" emits structured, one-line-per-
    # record logs (what CloudWatch/any log aggregator wants); "text" is the
    # human-readable default for local dev.
    log_format: str = "text"
    log_level: str = "INFO"

    # Google Places API (New) (Phase 9 — one-time pizzeria backfill, see
    # scripts/import_places_backfill.py and docs/PLACES_IMPORT.md). No
    # stub fallback: unlike the integrations above this isn't used in
    # normal app request paths, only by the one-time import script, which
    # refuses to run against the real API without a real key configured.
    google_places_api_key: str = ""


settings = Settings()
