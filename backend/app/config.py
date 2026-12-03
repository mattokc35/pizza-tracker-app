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


settings = Settings()
