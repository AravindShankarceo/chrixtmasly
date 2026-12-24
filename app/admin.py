"""Admin panel: server-rendered, signed session cookie, CSRF token on every action."""
import csv
import io
import json
import re
import time
from urllib.parse import parse_qs

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import case, delete, func, insert, select, update

from . import db, security
from .shortlinks import ShortlinkError, ShrinkMe

COOKIE = "cm_admin"
MANUAL = ("provider_views", "provider_earnings_usd", "provider_as_of")


def router(s):
    r = APIRouter()
    key = s.config.secret_key

    def session(request):
        tok = request.cookies.get(COOKIE, "")
        return tok if s.config.admin_password and security.check_session(key, tok) else None

    def audit(c, action, detail=""):
        c.execute(insert(db.audit_log).values(action=action, detail=detail[:300], created_at=db.now()))

    def put(c, k, v):
        c.execute(delete(db.settings).where(db.settings.c.key == k))
        c.execute(insert(db.settings).values(key=k, value=v))

    async def form(request):
        return {k: v[0] for k, v in parse_qs((await request.body()).decode(), keep_blank_values=True).items()}

    def back(msg=""):
        resp = RedirectResponse("/admin/", 303)
        if msg:
            resp.set_cookie("cm_flash", msg, max_age=20, httponly=True, samesite="strict", path="/admin")
        return resp

    def day(ts):
        return time.strftime("%Y-%m-%d", time.gmtime(ts + 19800))  # IST

    def stats():
        a = db.analytics.c
        with s.engine.connect() as c:
            one = lambda q: c.execute(q).scalar() or 0
            views = select(func.count()).where(a.event_type == "view")
            out = {
                "greetings": one(select(func.count()).select_from(db.greetings)),
                "views": one(views),
                "uniques": one(select(func.count(func.distinct(a.visitor_hash))).where(a.event_type == "view")),
                "links": one(select(func.count()).select_from(db.shortlinks).where(db.shortlinks.c.short_url.is_not(None))),
                "shares": one(select(func.count()).where(a.event_type == "share")),
                "ctas": one(select(func.count()).where(a.event_type == "cta")),
            }
            sl = db.shortlinks.c
            out["providers"] = c.execute(select(sl.provider, func.count(), func.sum(case((sl.short_url.is_not(None), 1), else_=0)))
                                         .group_by(sl.provider)).all()
            group = lambda col: c.execute(select(col, func.count()).where(a.event_type == "view")
                                          .group_by(col).order_by(func.count().desc()).limit(12)).all()
            out["countries"], out["referrers"] = group(a.country_code), group(a.referrer_category)
            out["themes"] = c.execute(select(db.greetings.c.theme_id, func.count()).group_by(db.greetings.c.theme_id)
                                      .order_by(func.count().desc())).all()
            since = db.now() - 14 * 86400
            daily = {}
            for ev, ts in c.execute(select(a.event_type, a.created_at).where(
                    a.created_at >= since, a.event_type.in_(("create", "view", "home")))):
                daily.setdefault(day(ts), {"create": 0, "view": 0, "home": 0})[ev] += 1
            out["daily"] = sorted(daily.items(), reverse=True)
        return out

    @r.get("/")
    def dashboard(request: Request, q: str = ""):
        tok = session(request)
        if not tok:
            return s.page(request, "admin/login.html", configured=bool(s.config.admin_password), error="")
        g, rep = db.greetings.c, db.reports.c
        query = select(db.greetings).order_by(g.created_at.desc()).limit(50)
        if q:
            query = query.where(g.id == q.strip().rstrip("/").split("/")[-1])
        with s.engine.connect() as c:
            rows = c.execute(query).mappings().all()
            open_reports = c.execute(select(db.reports, g.message, g.sender_name, g.recipient_name, g.status.label("gstatus"))
                                     .join(db.greetings).where(rep.status == "open").order_by(rep.id.desc()).limit(50)).mappings().all()
            log = c.execute(select(db.audit_log).order_by(db.audit_log.c.id.desc()).limit(20)).mappings().all()
        provider = s.provider()
        with s.engine.connect() as c:
            last_try = c.execute(select(db.shortlinks).order_by(db.shortlinks.c.id.desc()).limit(1)).mappings().first()
        resp = s.page(request, "admin/dashboard.html", csrf=security.csrf_for(key, tok), stats=stats(), rows=rows,
                      reports=open_reports, log=log, q=q, last_try=last_try, themes=s.theme_list(only_active=False), st=s.settings(),
                      key_source=s.shrinkme_key()[1], can_save_key=bool(s.cipher()), day=day,
                      provider_status=provider.get_provider_status() if provider else "off",
                      flash=request.cookies.get("cm_flash", "").strip('"'))
        resp.delete_cookie("cm_flash", path="/admin")
        return resp

    @r.post("/login")
    async def login(request: Request):
        ip = security.client_ip(request, s.config.trust_proxy)
        configured = bool(s.config.admin_password)
        if not s.limiter.allow("login:" + ip, 5, 900):
            return s.page(request, "admin/login.html", 429, configured=configured, error="Too many attempts. Wait 15 minutes.")
        given = (await form(request)).get("password", "")
        if not configured or not security.hmac.compare_digest(given.encode(), s.config.admin_password.encode()):
            return s.page(request, "admin/login.html", 401, configured=configured, error="Wrong password.")
        with s.engine.begin() as c:
            audit(c, "login")
        resp = RedirectResponse("/admin/", 303)
        resp.set_cookie(COOKIE, security.make_session(key), max_age=8 * 3600, httponly=True, samesite="strict",
                        secure=s.config.public_url.startswith("https://"), path="/admin")
        return resp

    @r.post("/action/{action}")
    async def act(action: str, request: Request):
        tok = session(request)
        data = await form(request)
        if not tok or not security.hmac.compare_digest(data.get("csrf", ""), security.csrf_for(key, tok)):
            return Response("Forbidden", 403)
        target, msg = data.get("id", ""), "Saved"
        if action == "logout":
            resp = RedirectResponse("/admin/", 303)
            resp.delete_cookie(COOKIE, path="/admin")
            return resp
        if action == "retry_shortlink":
            _, state = s.make_shortlink(target) if s.greeting(target)[0] else (None, "greeting not active")
            with s.engine.begin() as c:
                audit(c, action, f"{target}: {state}")
            return back(f"Shortlink: {state}")
        if action == "test_shrinkme":
            try:
                ShrinkMe(s.shrinkme_key()[0], s.transport).create_shortlink("https://example.com/")
                msg = "ShrinkMe test passed"
            except ShortlinkError as exc:
                msg = f"ShrinkMe test failed: {exc}"
            with s.engine.begin() as c:
                audit(c, action, msg)
            return back(msg)
        with s.engine.begin() as c:
            if action == "save_shrinkme_key":
                token = data.get("token", "").strip()
                if not s.cipher():
                    return back("Set a valid SHRINKME_ENCRYPTION_KEY on the server first")
                if not re.fullmatch(r"[A-Za-z0-9_-]{8,200}", token):
                    return back("That does not look like an API token; nothing saved")
                put(c, "shrinkme_key_encrypted", s.cipher().encrypt(token.encode()).decode())
                audit(c, action)
            elif action == "remove_shrinkme_key":
                c.execute(delete(db.settings).where(db.settings.c.key == "shrinkme_key_encrypted"))
                audit(c, action)
            elif action == "delete_greeting":
                # erase the personal text, keep the row so counts stay truthful
                c.execute(update(db.greetings).where(db.greetings.c.id == target)
                          .values(status="deleted", sender_name="", recipient_name="", message=""))
                c.execute(update(db.reports).where(db.reports.c.greeting_id == target).values(status="resolved"))
                audit(c, action, target)
                msg = "Greeting deleted"
            elif action == "dismiss_report" and target.isdigit():
                c.execute(update(db.reports).where(db.reports.c.id == int(target)).values(status="dismissed"))
                audit(c, action, target)
            elif action == "toggle_theme":
                active = c.execute(select(db.themes.c.is_active).where(db.themes.c.id == target)).scalar()
                count = c.execute(select(func.count()).where(db.themes.c.is_active.is_(True))).scalar()
                if active and count <= 1:
                    return back("At least one theme must stay on")
                c.execute(update(db.themes).where(db.themes.c.id == target).values(is_active=not active))
                audit(c, action, f"{target} -> {not active}")
            elif action == "settings":
                days, provider = data.get("expiry_days", ""), data.get("shortlink_provider", "")
                ads_client, ads_slot = data.get("ads_client", "").strip(), data.get("ads_slot", "").strip()
                if not (days.isdigit() and int(days) <= 3650) or provider not in ("none", "shrinkme") \
                        or not re.fullmatch(r"(ca-pub-\d{10,20})?", ads_client) or not re.fullmatch(r"\d{0,20}", ads_slot):
                    return back("Invalid settings, nothing saved")
                for k, v in (("expiry_days", str(int(days))), ("shortlink_provider", provider),
                             ("ads_client", ads_client), ("ads_slot", ads_slot)):
                    put(c, k, v)
                audit(c, action, f"expiry={days} provider={provider} ads={bool(ads_client)}")
            elif action == "provider_figures":
                views, usd, as_of = (data.get(k, "").strip() for k in MANUAL)
                if not re.fullmatch(r"\d{0,12}", views) or not re.fullmatch(r"(\d{1,9}(\.\d{1,4})?)?", usd) \
                        or not re.fullmatch(r"(\d{4}-\d{2}-\d{2})?", as_of):
                    return back("Invalid figures, nothing saved")
                for k, v in zip(MANUAL, (views, usd, as_of)):
                    put(c, k, v)
                audit(c, action, f"views={views} usd={usd} as_of={as_of}")
            else:
                return Response("Unknown action", 400)
        return back(msg)

    @r.get("/export.csv")
    def export(request: Request):
        if not session(request):
            return Response("Forbidden", 403)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["time_utc", "event", "greeting_id", "country", "referrer", "visitor_hash_daily"])
        with s.engine.connect() as c:
            for x in c.execute(select(db.analytics).order_by(db.analytics.c.id)).mappings():
                w.writerow([time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(x["created_at"])), x["event_type"],
                            x["greeting_id"] or "", x["country_code"] or "", x["referrer_category"] or "", x["visitor_hash"] or ""])
        with s.engine.begin() as c:
            audit(c, "export_csv")
        return Response(buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": "attachment; filename=christmasly-analytics.csv"})

    @r.get("/export.json")
    def export_json(request: Request):
        if not session(request):
            return Response("Forbidden", 403)
        out = {}
        with s.engine.connect() as c:
            for table in (db.themes, db.greetings, db.shortlinks, db.analytics, db.reports, db.settings, db.audit_log):
                rows = [dict(x) for x in c.execute(select(table)).mappings()]
                if table is db.greetings:
                    for x in rows:
                        x.pop("manage_hash")
                if table is db.settings:
                    rows = [x for x in rows if x["key"] != "shrinkme_key_encrypted"]
                out[table.name] = rows
        with s.engine.begin() as c:
            audit(c, "export_json")
        return Response(json.dumps(out, ensure_ascii=False), media_type="application/json",
                        headers={"Content-Disposition": "attachment; filename=christmasly-data.json"})

    return r
