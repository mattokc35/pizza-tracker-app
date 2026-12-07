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


settings = Settings()
