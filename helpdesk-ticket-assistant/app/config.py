from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_mode: Literal["mock", "live"] = "mock"
    gateway_api_key: SecretStr = SecretStr("")
    viewer_api_key: SecretStr = SecretStr("")
    jev_model: str = "~typesafe/jev-latest"
    openrouter_api_key: SecretStr = SecretStr("")
    openrouter_model: str = ""
    provider_timeout_seconds: float = Field(default=30, gt=0, le=300)
    rate_limit_requests: int = Field(default=30, ge=1)
    rate_limit_window_seconds: int = Field(default=60, ge=1)

    def check_credentials(self) -> None:
        gateway = self.gateway_api_key.get_secret_value()
        if not gateway.strip() or gateway.startswith("replace-"):
            raise RuntimeError("Set GATEWAY_API_KEY in the project's .env file.")
        viewer = self.viewer_api_key.get_secret_value()
        if viewer and (not viewer.strip() or viewer.startswith("replace-") or viewer == gateway):
            raise RuntimeError("VIEWER_API_KEY must be blank or a distinct, non-placeholder key.")
        if self.app_mode == "live":
            provider_keys = [self.openrouter_api_key.get_secret_value()]
            if any(not key.strip() or key.startswith("replace-") for key in provider_keys):
                raise RuntimeError(
                    "Live mode requires OPENROUTER_API_KEY for classification and reply generation."
                )
            if gateway in provider_keys or (viewer and viewer in provider_keys):
                raise RuntimeError("Use a separate gateway key, distinct from provider keys.")
            if not self.openrouter_model.strip() or not self.jev_model.strip():
                raise RuntimeError("Live mode requires OPENROUTER_MODEL and JEV_MODEL.")
