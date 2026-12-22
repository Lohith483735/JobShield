"""Public metadata only. No endpoint comes from a submission or provider response."""
import ipaddress
import json
import re
import socket
import ssl
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlencode

import certifi
import idna
import tldextract
import urllib3

SUFFIX = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)
DNS = "https://dns.google/resolve"
GLEIF = "https://api.gleif.org/api/v1/lei-records"
BOARD = "https://boards-api.greenhouse.io/v1/boards/cloudflare/jobs"
REGISTRY = "https://rdap.verisign.com/"
ATS = "https://www.cloudflare.com/careers/jobs/"
ALLOWED = {urlsplit(x).hostname for x in (DNS, GLEIF, BOARD, REGISTRY)}
COMPANIES = {
    "Cloudflare": ("Cloudflare, Inc.", "cloudflare.com", ATS),
    "Infosys": ("Infosys Limited", "infosys.com",
                "https://www.infosys.com/careers/apply/recruitment-fraud-alert.html"),
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize(value):
    try:
        uri = urlsplit(value if "://" in value else "https://" + value)
        if uri.scheme not in ("https", "http") or not uri.hostname or uri.port == 0:
            return ""
        host = idna.encode(uri.hostname.rstrip("."), uts46=True, std3_rules=True).decode()
        return host if "." in host else ""
    except (ValueError, UnicodeError):
        return ""


def public_name(value):
    # Only the public registrable name is eligible, never arbitrary subdomains.
    host = normalize(value)
    if not host:
        return ""
    parts = SUFFIX(host)
    if not parts.suffix or not parts.domain or re.search(r"\d{4}|otp|password|token", parts.domain):
        return ""
    return parts.top_domain_under_public_suffix


def endpoints(company, domain):
    urls = {}
    if company in COMPANIES:
        urls["GLEIF"] = GLEIF + "?" + urlencode({"filter[entity.legalName]": COMPANIES[company][0],
                                                  "page[size]": 10})
    if company == "Cloudflare":
        urls["Greenhouse"] = BOARD
    if domain and domain == public_name(domain):
        for kind in ["A", "MX"]:
            urls[kind] = DNS + "?" + urlencode({"name": domain, "type": kind, "edns_client_subnet": "0.0.0.0/0"})
        suffix = domain.split(".")[-1]
        if suffix in ("com", "net"):
            urls["RDAP"] = REGISTRY + suffix + "/v1/domain/" + domain
    return urls


class Unavailable(Exception):
    pass


def fetch(url):
    # No implicit proxy, cookies, redirects, or second hostname resolution.
    uri = urlsplit(url)
    if (uri.scheme != "https" or uri.netloc not in ALLOWED or uri.fragment or
            not (url.startswith((DNS+"?", GLEIF+"?", REGISTRY)) or url == BOARD)):
        raise Unavailable("Unapproved endpoint")
    host = uri.hostname
    for attempt in range(2):
        try:
            addresses = [ipaddress.ip_address(r[4][0]) for r in socket.getaddrinfo(
                host, 443, type=socket.SOCK_STREAM)]
            if not addresses or any(not a.is_global or a.is_multicast or a.is_reserved for a in addresses):
                raise Unavailable("Blocked network address")
            address = min(addresses, key=lambda ip: ip.version)
            with urllib3.HTTPSConnectionPool(str(address), port=443, server_hostname=host,
                                             assert_hostname=host, cert_reqs=ssl.CERT_REQUIRED,
                                             ca_certs=certifi.where()) as pool:
                response = pool.urlopen("GET", uri.path + ("?" + uri.query if uri.query else ""),
                                        headers={"Host": host, "Accept": "application/json, application/rdap+json",
                                                 "Accept-Encoding": "identity", "User-Agent": "JobShieldAcademic/4"},
                                        redirect=False, retries=False, preload_content=False,
                                        timeout=urllib3.Timeout(connect=3, read=5, total=8))
                with response:
                    if response.status == 429:
                        raise Unavailable("Rate limited. Wait before retrying.")
                    if response.status >= 500:
                        raise OSError
                    if response.status != 200:
                        raise Unavailable("HTTP " + str(response.status))
                    if "json" not in response.headers.get("Content-Type", "").lower():
                        raise Unavailable("Unexpected content type")
                    body = response.read(3_000_001, decode_content=False)
                    if len(body) > 3_000_000:
                        raise Unavailable("Response exceeds limit")
                    return json.loads(body)
        except (OSError, urllib3.exceptions.HTTPError):
            if attempt:
                raise Unavailable("Connection or TLS unavailable") from None
            time.sleep(.4)


def registration(data, domain):
    if data.get("ldhName", "").lower() != domain:
        raise ValueError
    date = next(x["eventDate"] for x in data["events"] if x["eventAction"] == "registration")
    registered = datetime.fromisoformat(date.replace("Z", "+00:00"))
    age = (datetime.now(timezone.utc)-registered).days
    if age < 0:
        raise ValueError
    return f"Registered {registered.date().isoformat()} · {age} days old"


def live_smoke():
    for key, url in endpoints("Cloudflare", "example.com").items():
        try:
            data = fetch(url)
            print(key, "response keys", list(data)[:6])
        except Exception as exc:
            print(key, type(exc).__name__, str(exc) if isinstance(exc, Unavailable) else "")


if __name__ == "__main__":
    live_smoke()