import os
from dataclasses import dataclass, field
from typing import List
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class TapisConfig:
    base_url: str
    client_id: str
    client_key: str
    callback_url: str
    admin_usernames: List[str] = field(default_factory=list)

    @property
    def oauth_base(self) -> str:
        return f"{self.base_url.rstrip('/')}/v3/oauth2"

    @property
    def configured(self) -> bool:
        return bool(self.base_url and self.client_id
                    and self.client_key and self.callback_url)


def load_tapis_config() -> TapisConfig:
    base_url = os.getenv("APP_BASE_URL", "http://localhost:8000").rstrip("/")
    tapis_base = os.getenv("TAPIS_BASE_URL", "https://icicleai.tapis.io").rstrip("/")
    callback = os.getenv("TAPIS_CALLBACK_URL", f"{base_url}/auth/callback").rstrip("/")
    admins = [u.strip() for u in os.getenv("TAPIS_ADMIN_USERNAMES", "").split(",") if u.strip()]
    return TapisConfig(
        base_url=tapis_base,
        client_id=os.getenv("TAPIS_CLIENT_ID", "").strip(),
        client_key=os.getenv("TAPIS_CLIENT_KEY", "").strip(),
        callback_url=callback,
        admin_usernames=admins,
    )


APP_SECRET = os.getenv("APP_SECRET", "dev-change-me")