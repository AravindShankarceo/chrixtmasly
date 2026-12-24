import io
import json
import re
import unicodedata
from typing import Literal

import qrcode
from cryptography.fernet import Fernet, InvalidToken
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, insert, select, update
from starlette.exceptions import HTTPException

from . import admin, db, security
from .config import ROOT, Config
from .shortlinks import PROVIDERS, ShortlinkError
from .themes import EFFECTS, FONTS, SUGGESTIONS

HEX = r"^#[0-9a-fA-F]{6}$"
DEFAULT_SETTINGS = {"expiry_days": "90", "shortlink_provider": "none", "ads_client": "", "ads_slot": ""}


def clean(text, multiline=False):
    """Plain text only: strip control and bidi-override characters, collapse whitespace."""
    text = unicodedata.normalize("NFC", text)
    keep = {"\u200c", "\u200d"} | ({"\n"} if multiline else set())  # joiners needed by Indic text and emoji
    text = "".join(ch for ch in text if ch in keep or unicodedata.category(ch)[0] != "C")
    text = re.sub(r"[^\S\n]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n", text).strip()


class Custom(BaseModel):
    model_config = ConfigDict(extra="forbid")
    font: str | None = None
    size: float = Field(1.0, ge=0.75, le=1.35)
    color: str | None = Field(None, pattern=HEX)
    background: str | None = Field(None, pattern=HEX)
    align: Literal["left", "center", "right"] = "center"
    position: Literal["top", "middle", "bottom"] = "middle"
    decorations: bool = True
    effects: list[str] = Field(default_factory=list, max_length=6)
    envelope: bool = True
    fade: bool = True
    music: bool = False
    reduced_motion: bool = False

    @field_validator("font")
    @classmethod
    def _font(cls, v):
        if v is not None and v not in FONTS:
            raise ValueError("unknown font")
        return v

    @field_validator("effects")
    @classmethod
    def _effects(cls, v):
        if any(e not in EFFECTS for e in v):
            raise ValueError("unknown effect")
        return sorted(set(v))


class GreetingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sender_name: str = Field("", max_length=40)
    recipient_name: str = Field("", max_length=40)
    message: str = Field("", max_length=280)
    theme_id: str = Field(max_length=32)
    customisation: Custom = Field(default_factory=Custom)
    website: str = Field("", max_length=200)  # honeypot: humans never see this field


class ReportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    greeting: str = Field(min_length=1, max_length=300)
    reason: str = Field(min_length=5, max_length=500)


class App:
    def __init__(self, config, transport=None):
        self.config = config
        self.transport = transport  # test hook for the shortlink HTTP client
        self.engine = db.make_engine(config.database_url)
        db.migrate(self.engine)
        self.limiter = security.RateLimiter()
        self.templates = Jinja2Templates(directory=str(ROOT / "templates"))

    def settings(self):
        with self.engine.connect() as c:
            stored = dict(c.execute(select(db.settings.c.key, db.settings.c.value)).all())
        return {**DEFAULT_SETTINGS, **stored}

    def theme_list(self, only_active=True):
        q = select(db.themes).order_by(db.themes.c.position)
        if only_active:
            q = q.where(db.themes.c.is_active.is_(True))
        with self.engine.connect() as c:
            rows = c.execute(q).mappings().all()
        return [{"id": r["id"], "name": r["name"], "description": r["description"], "active": r["is_active"],
                 "preview_image": r["preview_image"], "config": json.loads(r["configuration_json"])} for r in rows]

    def cipher(self):
        try:
            return Fernet(self.config.encryption_key.encode()) if self.config.encryption_key else None
        except ValueError:
            return None

    def shrinkme_key(self):
        """(key, source). A key saved in the dashboard wins over the environment variable."""
        saved = self.settings().get("shrinkme_key_encrypted")
        if saved:
            try:
                cipher = self.cipher()
                if cipher:
                    return cipher.decrypt(saved.encode()).decode(), "saved in dashboard"
            except InvalidToken:
                pass
            return "", "saved key cannot be read: check SHRINKME_ENCRYPTION_KEY or replace it"
        key = self.config.shrinkme_api_key
        return key, "set in environment" if key else "not set"

    def provider(self):
        cls = PROVIDERS.get(self.settings()["shortlink_provider"])
        return cls(self.shrinkme_key()[0], self.transport) if cls else None

    def destination(self, gid):
        return f"{self.config.public_url}/g/{gid}"

    def make_shortlink(self, gid):
        """Returns (short_url or None, status). Never raises: monetisation must not break greetings."""
        with self.engine.connect() as c:
            existing = c.execute(select(db.shortlinks.c.short_url).where(
                db.shortlinks.c.greeting_id == gid, db.shortlinks.c.short_url.is_not(None))).scalar()
        provider = self.provider()
        if not provider:
            return None, "off"
        if existing:
            return existing, "ok"
        url, short, status = self.destination(gid), None, "ok"
        try:
            if not url.startswith("https://") or "localhost" in url:
                raise ShortlinkError("PUBLIC_URL must be a public https address")
            short = provider.create_shortlink(url)
        except ShortlinkError as exc:
            status = str(exc)
        with self.engine.begin() as c:
            c.execute(insert(db.shortlinks).values(greeting_id=gid, provider=provider.name, original_url=url,
                                                   short_url=short, provider_status=status, created_at=db.now()))
        return short, "ok" if short else "unavailable"

    def greeting(self, gid):
        """(row, state) where state is ok | missing | expired."""
        with self.engine.connect() as c:
            row = c.execute(select(db.greetings).where(db.greetings.c.id == gid)).mappings().first()
        if not row or row["status"] != "active":
            return None, "missing"
        if row["expires_at"] and row["expires_at"] <= db.now():
            return None, "expired"
        return row, "ok"

    def track(self, request, event, gid=None):
        ua = request.headers.get("user-agent", "")
        if security.is_bot(ua):
            return
        ip = security.client_ip(request, self.config.trust_proxy)
        country = request.headers.get("cf-ipcountry", "") if self.config.trust_proxy else ""
        own = self.config.public_url.split("//")[-1].split("/")[0].split(":")[0]
        with self.engine.begin() as c:
            c.execute(insert(db.analytics).values(
                greeting_id=gid, event_type=event, created_at=db.now(),
                country_code=country if re.fullmatch("[A-Z]{2}", country) else None,
                referrer_category=security.referrer_category(request.headers.get("referer"), ua, own),
                visitor_hash=security.visitor_hash(self.config.secret_key, ip, ua)))

    def page(self, request, name, status=200, **ctx):
        base = {"public_url": self.config.public_url, "contact": self.config.contact_email,
                "fonts_url": "/static/fonts/fonts.css"}
        return self.templates.TemplateResponse(request, name, {**base, **ctx}, status_code=status)


def create_app(config=None, transport=None):
    s = App(config or Config(), transport)
    app = FastAPI(title="Christmasly API", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.s = s
    app.add_middleware(GZipMiddleware, minimum_size=800)  # smaller pages, scripts and styles
    app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")

    def error(status, msg):
        return JSONResponse({"error": msg}, status_code=status)

    def limited(request, name, limit, window):
        ip = security.client_ip(request, s.config.trust_proxy)
        return not s.limiter.allow(f"{name}:{ip}", limit, window)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            origin = request.headers.get("origin")
            allowed = {s.config.public_url, f"{request.url.scheme}://{request.headers.get('host')}"}
            if origin and origin not in allowed:
                return error(403, "Cross-site request blocked")
            length = request.headers.get("content-length")
            if length is None or not length.isdigit() or int(length) > 10_000:
                return error(413, "Request too large")
            if request.url.path.startswith("/api/") and \
                    request.headers.get("content-type", "").split(";")[0] != "application/json":
                return error(415, "Send JSON")
        resp = await call_next(request)
        # no database query for health checks and static files, so Neon can go to sleep
        quiet = request.url.path.startswith(("/static/", "/_christmasly/"))
        ads = not quiet and bool(s.settings()["ads_client"])
        ad_src = " https://pagead2.googlesyndication.com https://*.googlesyndication.com https://*.doubleclick.net" if ads else ""
        resp.headers["Content-Security-Policy"] = (
            f"default-src 'self'; script-src 'self'{ad_src}; style-src 'self' 'unsafe-inline'; "
            f"font-src 'self'; img-src 'self' data: blob:{ad_src}; frame-src 'self'{ad_src}; "
            f"connect-src 'self'{ad_src}; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if s.config.public_url.startswith("https://"):
            resp.headers["Strict-Transport-Security"] = "max-age=31536000"
        if request.url.path.startswith("/static/fonts/") and request.url.path.endswith(".woff2"):
            resp.headers["Cache-Control"] = "public, max-age=2592000"  # font files never change
        elif request.url.path.startswith("/static/"):
            resp.headers["Cache-Control"] = "public, max-age=3600"
        elif request.url.path.startswith(("/admin", "/api/", "/g/")):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        first = exc.errors()[0]
        field = ".".join(str(p) for p in first["loc"][1:]) or "request"
        return error(422, f"{field}: {first['msg']}")

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        if request.url.path.startswith("/api/") or exc.status_code != 404:
            return error(exc.status_code, exc.detail)
        return s.page(request, "message.html", 404, heading="Page not found",
                      text="This page wandered off into the snow.")

    @app.get("/_christmasly/health")
    def health():
        return {"ok": True}

    # ---------- public API ----------
    @app.get("/api/themes")
    def api_themes():
        return s.theme_list()

    @app.post("/api/greetings", status_code=201)
    def api_create(body: GreetingIn, request: Request):
        if body.website:
            return error(400, "Could not create greeting")
        if limited(request, "create", s.config.create_limit, 3600):
            return error(429, "Too many greetings from this network. Please try again later.")
        if body.theme_id not in {t["id"] for t in s.theme_list()}:
            return error(422, "That theme is not available")
        msg = clean(body.message, multiline=True)
        if msg.count("\n") > 5:
            return error(422, "Please use at most 6 lines")
        gid, token = security.greeting_id(), security.secrets.token_urlsafe(24)
        days = int(s.settings()["expiry_days"])
        expires = db.now() + days * 86400 if days else None
        with s.engine.begin() as c:
            c.execute(insert(db.greetings).values(
                id=gid, sender_name=clean(body.sender_name), recipient_name=clean(body.recipient_name),
                message=msg, theme_id=body.theme_id, customisation_json=body.customisation.model_dump_json(),
                manage_hash=security.sign(s.config.secret_key, token), created_at=db.now(),
                expires_at=expires, status="active"))
        s.track(request, "create", gid)
        short, state = s.make_shortlink(gid)
        return {"id": gid, "url": s.destination(gid), "short_url": short, "shortlink_status": state,
                "manage_token": token, "expires_at": expires}

    @app.get("/api/greetings/{gid}")
    def api_get(gid: str):
        row, state = s.greeting(gid)
        if not row:
            return error(410 if state == "expired" else 404, f"Greeting {state}")
        return {"id": gid, "sender_name": row["sender_name"], "recipient_name": row["recipient_name"],
                "message": row["message"], "theme_id": row["theme_id"],
                "customisation": json.loads(row["customisation_json"])}

    @app.post("/api/greetings/{gid}/shortlink")
    async def api_retry(gid: str, request: Request):
        if limited(request, "retry", 10, 3600):
            return error(429, "Please try again later")
        row, _ = s.greeting(gid)
        try:
            token = str((await request.json()).get("manage_token", ""))
        except (ValueError, AttributeError):
            token = ""
        if not row or not security.hmac.compare_digest(row["manage_hash"], security.sign(s.config.secret_key, token)):
            return error(403, "Not allowed")
        short, state = s.make_shortlink(gid)
        return {"short_url": short, "shortlink_status": state}

    @app.post("/api/events/{gid}/{event}", status_code=204)
    def api_event(gid: str, event: Literal["share", "cta", "open"], request: Request):
        if not limited(request, "event", 120, 3600) and s.greeting(gid)[0]:
            s.track(request, event, gid)
        return Response(status_code=204)

    @app.post("/api/reports", status_code=201)
    def api_report(body: ReportIn, request: Request):
        if limited(request, "report", 5, 3600):
            return error(429, "Too many reports. Please try again later.")
        gid = body.greeting.strip().rstrip("/").split("/")[-1].split("?")[0]
        with s.engine.begin() as c:
            if not c.execute(select(func.count()).select_from(db.greetings).where(db.greetings.c.id == gid)).scalar():
                return error(404, "We could not find that greeting. Paste its christmasly link (/g/...).")
            c.execute(insert(db.reports).values(greeting_id=gid, reason=clean(body.reason, True),
                                                status="open", created_at=db.now()))
        return {"ok": True}

    # ---------- pages ----------
    def boot(**extra):
        data = {"themes": s.theme_list(), "fonts": {k: {"category": c, "family": f} for k, (c, f) in FONTS.items()},
                "suggestions": SUGGESTIONS, **extra}
        # "<" is escaped so user text can never close the <script> data block
        return json.dumps(data).replace("<", "\\u003c")

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        s.track(request, "home")
        st = s.settings()
        return s.page(request, "home.html", boot=boot(), themes=s.theme_list(), ads_client=st["ads_client"], ads_slot=st["ads_slot"])

    @app.get("/create", response_class=HTMLResponse)
    def studio(request: Request):
        groups = {}
        for key, (category, family) in FONTS.items():
            groups.setdefault(category, []).append((key, family))
        return s.page(request, "studio.html", boot=boot(), themes=s.theme_list(), suggestions=SUGGESTIONS,
                      font_groups=groups)

    @app.get("/g/{gid}", response_class=HTMLResponse)
    def view(gid: str, request: Request):
        row, state = s.greeting(gid)
        if not row:
            return s.page(request, "message.html", 410 if state == "expired" else 404,
                          heading="This greeting has expired" if state == "expired" else "Greeting not found",
                          text="But you can still send some Christmas magic of your own.")
        s.track(request, "view", gid)
        greeting = {k: row[k] for k in ("id", "sender_name", "recipient_name", "message", "theme_id")}
        greeting["customisation"] = json.loads(row["customisation_json"])
        theme = next(t for t in s.theme_list(only_active=False) if t["id"] == row["theme_id"])
        data = json.dumps({"greeting": greeting, "theme": theme, "url": s.destination(gid),
                           "fonts": {k: {"family": f} for k, (_, f) in FONTS.items()}}).replace("<", "\\u003c")
        return s.page(request, "greeting.html", boot=data, g=greeting, theme=theme, url=s.destination(gid))

    @app.get("/g/{gid}/qr.png")
    def qr(gid: str):
        if not s.greeting(gid)[0]:
            raise HTTPException(404, "Not found")
        buf = io.BytesIO()
        qrcode.make(s.destination(gid), box_size=8, border=3).save(buf, "PNG")
        return Response(buf.getvalue(), media_type="image/png")

    app.include_router(admin.router(s), prefix="/admin")

    @app.get("/{slug}", response_class=HTMLResponse)
    def info(slug: str, request: Request):
        if slug in ("about", "privacy", "terms", "contact", "report"):
            return s.page(request, "info.html", slug=slug, expiry=int(s.settings()["expiry_days"]))
        if slug == "admin":
            return Response(status_code=303, headers={"Location": "/admin/"})
        if slug == "ads.txt" and s.settings()["ads_client"]:
            pub = s.settings()["ads_client"].removeprefix("ca-")
            return Response(f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n", media_type="text/plain")
        if slug == "robots.txt":
            return Response("User-agent: *\nDisallow: /admin\nDisallow: /g/\nAllow: /\n", media_type="text/plain")
        raise HTTPException(404, "Not found")

    return app
