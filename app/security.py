import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from urllib.parse import urlsplit

ALPHABET = "23456789abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ"


def greeting_id():
    return "".join(secrets.choice(ALPHABET) for _ in range(10))  # ~58 bits


def sign(key, msg):
    return hmac.new(key.encode(), msg.encode(), hashlib.sha256).hexdigest()


def make_session(key, ttl=8 * 3600):
    body = f"{int(time.time()) + ttl}.{secrets.token_hex(12)}"
    return f"{body}.{sign(key, 'session' + body)}"


def check_session(key, token):
    try:
        exp, nonce, mac = token.split(".")
        ok = hmac.compare_digest(mac, sign(key, f"session{exp}.{nonce}"))
        return ok and int(exp) > time.time()
    except (ValueError, AttributeError, TypeError):
        return False


def csrf_for(key, session):
    return sign(key, "csrf" + session)


class RateLimiter:
    """In-memory sliding window. Correct for a single server process."""

    def __init__(self):
        self.hits = defaultdict(deque)

    def allow(self, bucket, limit, window):
        t = time.monotonic()
        if len(self.hits) > 20000:
            self.hits.clear()
        q = self.hits[bucket]
        while q and q[0] <= t - window:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(t)
        return True


def client_ip(request, trust_proxy):
    if trust_proxy:
        ip = request.headers.get("cf-connecting-ip")
        if ip:
            return ip
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def visitor_hash(key, ip, ua):
    """Changes daily, so visitors cannot be followed across days. Raw IPs are never stored."""
    day = time.strftime("%Y-%m-%d", time.gmtime())
    return sign(key, f"{day}|{ip}|{ua}")[:32]


def referrer_category(ref, ua, own_host):
    host = (urlsplit(ref or "").hostname or "").lower()
    ua = (ua or "").lower()
    for name, keys, ua_key in (("whatsapp", ("whatsapp.com", "wa.me"), "whatsapp"),
                               ("instagram", ("instagram.com",), "instagram"),
                               ("telegram", ("t.me", "telegram.org"), "telegram"),
                               ("facebook", ("facebook.com", "fb.com"), "fban"),
                               ("search", ("google.com", "google.co.in", "bing.com", "duckduckgo.com"), None),
                               ("shortlink", ("shrinkme.click", "shrinkme.io", "shrinki.cc", "themezon.net"), None)):
        if any(host == k or host.endswith("." + k) for k in keys) or (ua_key and ua_key in ua):
            return name
    if not host:
        return "direct"
    return "internal" if host == own_host else "other"


def is_bot(ua):
    ua = (ua or "").lower()
    if ua.startswith("whatsapp/"):
        return True  # link-preview fetcher
    return any(k in ua for k in ("bot", "crawler", "spider", "facebookexternalhit", "preview", "curl", "wget"))
