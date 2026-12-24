import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_env():
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_load_env()


class Config:
    def __init__(self):
        e = os.environ.get
        self.database_url = e("DATABASE_URL", f"sqlite:///{ROOT / 'christmasly.db'}")
        self.production = e("APP_ENV", "") == "production"
        # Render sets RENDER_EXTERNAL_URL itself, so links are correct even before PUBLIC_URL is filled in
        self.public_url = (e("PUBLIC_URL") or e("RENDER_EXTERNAL_URL") or "http://localhost:8000").rstrip("/")
        self.encryption_key = e("SHRINKME_ENCRYPTION_KEY", "")
        self.secret_key = e("SECRET_KEY", "")
        self.admin_password = e("ADMIN_PASSWORD", "")
        self.shrinkme_api_key = e("SHRINKME_API_KEY", "")
        self.trust_proxy = e("TRUST_PROXY", "0") == "1"
        self.create_limit = int(e("CREATE_LIMIT_PER_HOUR", "30"))
        self.contact_email = e("CONTACT_EMAIL", "")
        for old in ("postgres://", "postgresql://"):
            if self.database_url.startswith(old):
                self.database_url = "postgresql+psycopg://" + self.database_url[len(old):]
        if self.production:
            if not self.database_url.startswith("postgresql+psycopg://"):
                raise RuntimeError("APP_ENV=production needs a PostgreSQL DATABASE_URL")
            if not self.secret_key:
                raise RuntimeError("SECRET_KEY must be set in production")
        if not self.secret_key:
            if self.public_url.startswith("https://"):
                raise RuntimeError("SECRET_KEY must be set when PUBLIC_URL is https")
            self.secret_key = secrets.token_hex(32)
