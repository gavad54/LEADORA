"""Tenant-isolated lead discovery from user-provided public business sources."""
import os, re, json, html, socket, ssl, http.client, ipaddress, hashlib, urllib.request, urllib.parse, urllib.error
from html.parser import HTMLParser
from datetime import datetime, timezone
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field, HttpUrl

MAX_SOURCE_BYTES = 900_000
USER_AGENT = "LEADORA-LeadDiscovery/1.0 (+public business research)"
class SourceIn(BaseModel):
    kind: str = Field(default="website", pattern="^(website|store|app|chat|text)$")
    url: str = Field(default="", max_length=2048)
    content: str = Field(default="", max_length=12000)
    label: str = Field(default="", max_length=160)
class DiscoverIn(BaseModel):
    sources: list[SourceIn] = Field(min_length=1, max_length=10)
    goal: str = Field(default="both", pattern="^(customers|suppliers|both)$")
    industry: str = Field(default="", max_length=160)
    markets: list[str] = Field(default_factory=list, max_length=12)
    keywords: list[str] = Field(default_factory=list, max_length=30)
    limit: int = Field(default=10, ge=1, le=25)

class IdealCustomerProfileIn(BaseModel):
    industry: str = Field(default="", max_length=160)
    markets: list[str] = Field(default_factory=list, max_length=12)
    keywords: list[str] = Field(default_factory=list, max_length=30)
    target_types: list[str] = Field(default_factory=lambda: ["customers", "suppliers"], max_length=2)

class ScoreLeadsIn(BaseModel):
    lead_ids: list[int] = Field(default_factory=list, max_length=300)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl): return None

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.title=False; self.title_text=[]; self.text=[]; self.meta={}; self.links=[]; self.skip=0
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag in ("script","style","noscript","svg"): self.skip+=1
        if tag=="title": self.title=True
        if tag=="meta" and (a.get("name") or a.get("property")):
            self.meta[(a.get("name") or a.get("property")).lower()]=a.get("content","")[:1200]
        if tag=="a" and a.get("href") and len(self.links)<250: self.links.append((a.get("href")[:1000],a.get("aria-label","")[:160]))
    def handle_endtag(self, tag):
        if tag=="title": self.title=False
        if tag in ("script","style","noscript","svg") and self.skip: self.skip-=1
    def handle_data(self,data):
        if self.skip:return
        value=" ".join(data.split())
        if not value:return
        if self.title:self.title_text.append(value)
        if len(self.text)<8000:self.text.append(value)

def _resolve_public_url(raw):
    """Resolve once, reject every non-public answer, and return the exact IPs to connect to."""
    try:
        u = urllib.parse.urlsplit(raw.strip())
    except Exception:
        raise HTTPException(422, "نشانی منبع معتبر نیست.")
    if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password:
        raise HTTPException(422, "فقط نشانی عمومی HTTP/HTTPS پذیرفته می‌شود.")
    host = u.hostname.rstrip(".").lower()
    if host in ("localhost", "localhost.localdomain") or host.endswith((".local", ".internal")):
        raise HTTPException(422, "نشانی داخلی یا محلی مجاز نیست.")
    try:
        port = u.port or (443 if u.scheme == "https" else 80)
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        if not infos:
            raise ValueError("no DNS answers")
        addresses = []
        for info in infos:
            ip = ipaddress.ip_address(info[4][0].split("%")[0])
            if not ip.is_global:
                raise HTTPException(422, "نشانی‌های خصوصی، محلی یا رزروشده قابل دریافت نیستند.")
            if str(ip) not in addresses:
                addresses.append(str(ip))
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "میزبان نشانی قابل بررسی نیست.")
    return u, tuple(addresses)


def _validate_public_url(raw):
    # Compatibility wrapper for callers that only need URL validation.
    return _resolve_public_url(raw)[0]


class _PinnedHTTPConnection(http.client.HTTPConnection):
    """HTTP connection that never performs a second DNS lookup."""
    def __init__(self, host, port, addresses, timeout=7):
        super().__init__(host=host, port=port, timeout=timeout)
        self.addresses = tuple(addresses)

    def _connect_validated_ip(self):
        last_error = None
        for address in self.addresses:
            try:
                sock = socket.create_connection((address, self.port), self.timeout, self.source_address)
                if self._tunnel_host:
                    self.sock = sock
                    self._tunnel()
                    sock = self.sock
                return sock
            except OSError as exc:
                last_error = exc
        if last_error:
            raise last_error
        raise OSError("No validated public address is available.")

    def connect(self):
        self.sock = self._connect_validated_ip()


class _PinnedHTTPSConnection(_PinnedHTTPConnection):
    """HTTPS connection pins TCP to validated IPs while retaining hostname TLS verification/SNI."""
    def connect(self):
        sock = self._connect_validated_ip()
        context = ssl.create_default_context()
        self.sock = context.wrap_socket(sock, server_hostname=self.host)


def _http_host_header(host, scheme, port):
    """Format the HTTP authority, including IPv6 brackets and non-default ports."""
    authority_host = f"[{host}]" if ":" in host else host
    default_port = 80 if scheme == "http" else 443
    return authority_host if port == default_port else f"{authority_host}:{port}"


def _fetch_public_page(raw):
    current = raw
    for _ in range(4):
        u, addresses = _resolve_public_url(current)
        host = u.hostname
        port = u.port or (443 if u.scheme == "https" else 80)
        connection_type = _PinnedHTTPSConnection if u.scheme == "https" else _PinnedHTTPConnection
        connection = connection_type(host, port, addresses, timeout=7)
        target = urllib.parse.urlunsplit(("", "", u.path or "/", u.query, ""))
        try:
            connection.request("GET", target, headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml;q=0.9",
                "Host": _http_host_header(host, u.scheme, port),
                "Connection": "close",
            })
            response = connection.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                location = response.getheader("Location")
                response.read(1024)
                if not location:
                    raise HTTPException(422, "تغییرمسیر صفحه مقصد معتبری ندارد.")
                current = urllib.parse.urljoin(current, location)
                continue
            if response.status >= 400:
                raise HTTPException(422, f"دریافت صفحه ناموفق بود (HTTP {response.status}).")
            ctype = response.getheader("Content-Type", "").lower()
            if "text/html" not in ctype and "application/xhtml+xml" not in ctype:
                raise HTTPException(415, "این منبع صفحه وب متنی نیست؛ توضیحات یا متن عمومی آن را وارد کنید.")
            data = response.read(MAX_SOURCE_BYTES + 1)
            if len(data) > MAX_SOURCE_BYTES:
                raise HTTPException(413, "حجم صفحه بیش از حد مجاز است.")
            charset = response.headers.get_content_charset() or "utf-8"
            return current, data.decode(charset, errors="replace")
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(422, "دریافت صفحه ناموفق بود؛ نشانی عمومی، دسترسی و اتصال سرور را بررسی کنید.")
        finally:
            connection.close()
    raise HTTPException(422, "تعداد تغییرمسیرهای صفحه بیش از حد مجاز است.")

def _clean(s):
    return re.sub(r"\s+"," ",html.unescape(str(s or ""))).strip()

def _source_profile(source):
    if source.url.strip():
        final,raw=_fetch_public_page(source.url)
        p=PageParser()
        try:p.feed(raw)
        except Exception:pass
        title=_clean(" ".join(p.title_text))[:240]
        desc=_clean(p.meta.get("description") or p.meta.get("og:description") or p.meta.get("twitter:description"))[:1000]
        og=_clean(p.meta.get("og:site_name") or p.meta.get("application-name"))[:160]
        text=_clean(" ".join(p.text))[:6500]
        # Extract only business-facing internal links; never collect personal profile details.
        base=urllib.parse.urlsplit(final)
        paths=[]
        for href,label in p.links:
            target=urllib.parse.urljoin(final,href)
            t=urllib.parse.urlsplit(target)
            if t.hostname==base.hostname and t.scheme in ("http","https") and any(k in (t.path+" "+label).lower() for k in ("product","service","catalog","shop","store","about","contact","category")):
                paths.append({"url":target[:1000],"label":_clean(label)[:120]})
        return {"kind":source.kind,"label":source.label or og or title or base.hostname,"url":final,"title":title,"description":desc,"text":text,"business_links":paths[:30],"status":"scanned"}
    if not source.content.strip():
        raise HTTPException(422,"برای هر منبع، نشانی یا متن عمومی وارد کنید.")
    return {"kind":source.kind,"label":source.label or source.kind,"url":"","title":source.label,"description":"","text":_clean(source.content)[:6500],"business_links":[],"status":"provided_text"}

def _search_tavily(query, limit):
    key=os.getenv("TAVILY_API_KEY","").strip()
    if not key:return None
    payload=json.dumps({"api_key":key,"query":query,"search_depth":"basic","max_results":min(10,limit),"include_answer":False,"include_raw_content":False}).encode()
    req=urllib.request.Request("https://api.tavily.com/search",data=payload,headers={"Content-Type":"application/json","Accept":"application/json","User-Agent":USER_AGENT},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=12) as r: data=json.loads(r.read(1_500_000).decode("utf-8"))
        out=[]
        for x in data.get("results",[]):
            url=str(x.get("url",""))
            if not url.startswith(("http://","https://")):continue
            out.append({"name":_clean(x.get("title"))[:240],"url":url[:1500],"summary":_clean(x.get("content"))[:1000],"source":"web_search","score":x.get("score")})
        return out
    except Exception:
        raise HTTPException(502,"سرویس جست‌وجوی وب تنظیم شده اما در دسترس نیست؛ وضعیت TAVILY_API_KEY و اتصال سرور را بررسی کنید.")

def _normalize_match_text(value):
    value = _clean(value).casefold()
    return re.sub(r"\s+", " ", re.sub(r"[^\w\u0600-\u06FF]+", " ", value)).strip()


def _score_discovered_lead(lead, profile, profile_version):
    haystack = _normalize_match_text(" ".join(str(lead.get(k, "") or "") for k in ("name", "url", "summary", "lead_type")))
    industry = _clean(profile.get("industry", ""))
    industry_terms = [x for x in _normalize_match_text(industry).split() if len(x) > 2]
    matched_industry = [x for x in industry_terms if x in haystack]
    keywords = [_clean(x) for x in profile.get("keywords", [])]
    matched_keywords = [x for x in keywords if _normalize_match_text(x) and _normalize_match_text(x) in haystack]
    markets = [_clean(x) for x in profile.get("markets", [])]
    matched_markets = [x for x in markets if _normalize_match_text(x) and _normalize_match_text(x) in haystack]
    target_types = profile.get("target_types", [])
    type_match = not target_types or lead.get("lead_type") in target_types

    possible = 10
    earned = 10 if type_match else 0
    points = {"target_type": earned}
    if industry_terms:
        possible += 30
        points["industry"] = 30 if matched_industry else 0
        earned += points["industry"]
    if keywords:
        possible += 45
        points["keywords"] = round(45 * len(matched_keywords) / len(keywords))
        earned += points["keywords"]
    if markets:
        possible += 15
        points["markets"] = 15 if matched_markets else 0
        earned += points["markets"]
    fit_score = max(0, min(100, round(100 * earned / possible)))
    quality_fields = ("name", "url", "summary", "source")
    quality_score = round(100 * sum(bool(str(lead.get(k, "") or "").strip()) for k in quality_fields) / len(quality_fields))
    band = "high" if fit_score >= 75 else "medium" if fit_score >= 45 else "low"
    explanation = {
        "matched_industry_terms": matched_industry,
        "missing_industry_terms": [x for x in industry_terms if x not in matched_industry],
        "matched_keywords": matched_keywords,
        "missing_keywords": [x for x in keywords if x not in matched_keywords],
        "matched_markets": matched_markets,
        "missing_markets": [x for x in markets if x not in matched_markets],
        "target_type_match": type_match,
        "points": points,
        "max_points": possible,
        "method": "tenant_configured_rules_v1",
    }
    return {"fit_score": fit_score, "quality_score": quality_score, "score_band": band,
            "explanation": explanation, "profile_version": profile_version}


def install_lead_discovery(app, db, user_from_header, ROOT):
    from .lead_discovery_migration import apply_lead_discovery_migration

    with db() as c:
        apply_lead_discovery_migration(c)
    @app.get("/lead-discovery")
    def lead_discovery_page():
        return FileResponse(ROOT/"static"/"lead-discovery.html")
    @app.get("/api/lead-discovery/status")
    def lead_discovery_status(u=Depends(user_from_header)):
        return {"web_search_configured":bool(os.getenv("TAVILY_API_KEY","").strip()),
                "providers":["Tavily"] if os.getenv("TAVILY_API_KEY","").strip() else [],
                "source_types":["website","store","app","chat","text"],
                "max_sources":10,"max_results":25,
                "message":"بدون کلید جست‌وجوی وب، تحلیل منابع واردشده و ساخت عبارت‌های جست‌وجو فعال است؛ کشف آنلاین تا تنظیم TAVILY_API_KEY فعال نمی‌شود."}
    @app.get("/api/lead-discovery/profile")
    def get_ideal_customer_profile(u=Depends(user_from_header)):
        with db() as c:
            row = c.execute("SELECT profile_json,version,updated_at FROM lead_discovery_profiles WHERE tenant_id=?", (u["tenant_id"],)).fetchone()
        if not row:
            return {"configured": False, "profile": None, "version": 0}
        return {"configured": True, "profile": json.loads(row["profile_json"]),
                "version": row["version"], "updated_at": row["updated_at"]}

    @app.put("/api/lead-discovery/profile")
    def put_ideal_customer_profile(body: IdealCustomerProfileIn, u=Depends(user_from_header)):
        industry = _clean(body.industry)[:160]
        markets = list(dict.fromkeys(_clean(x)[:100] for x in body.markets if _clean(x)))
        keywords = list(dict.fromkeys(_clean(x)[:120] for x in body.keywords if _clean(x)))
        target_types = list(dict.fromkeys(body.target_types))
        if any(x not in ("customers", "suppliers") for x in target_types):
            raise HTTPException(422, "نوع هدف فقط می‌تواند customers یا suppliers باشد.")
        if not (industry or markets or keywords):
            raise HTTPException(422, "حداقل یکی از صنعت، بازار هدف یا کلیدواژه‌ها باید مشخص شود.")
        profile = {"industry": industry, "markets": markets, "keywords": keywords, "target_types": target_types}
        with db() as c:
            current = c.execute("SELECT version FROM lead_discovery_profiles WHERE tenant_id=?", (u["tenant_id"],)).fetchone()
            version = int(current["version"]) + 1 if current else 1
            c.execute("""INSERT INTO lead_discovery_profiles(tenant_id,profile_json,version)
              VALUES(?,?,?) ON CONFLICT(tenant_id) DO UPDATE SET profile_json=excluded.profile_json,
              version=excluded.version,updated_at=CURRENT_TIMESTAMP""",
              (u["tenant_id"], json.dumps(profile, ensure_ascii=False), version))
            c.execute("INSERT INTO audit_log(tenant_id,action) VALUES(?,?)",
                      (u["tenant_id"], "lead_discovery.profile.updated:v" + str(version)))
        return {"configured": True, "profile": profile, "version": version}

    @app.post("/api/lead-discovery/score")
    def score_discovered_leads(body: ScoreLeadsIn, u=Depends(user_from_header)):
        with db() as c:
            profile_row = c.execute("SELECT profile_json,version FROM lead_discovery_profiles WHERE tenant_id=?", (u["tenant_id"],)).fetchone()
            if not profile_row:
                raise HTTPException(409, "ابتدا پروفایل مشتری ایده‌آل این شرکت را ثبت کنید.")
            profile = json.loads(profile_row["profile_json"])
            version = int(profile_row["version"])
            if body.lead_ids:
                placeholders = ",".join("?" for _ in body.lead_ids)
                rows = c.execute("SELECT id,name,url,summary,lead_type,source FROM discovered_leads WHERE tenant_id=? AND id IN (" + placeholders + ") ORDER BY id DESC",
                                 [u["tenant_id"], *body.lead_ids]).fetchall()
            else:
                rows = c.execute("SELECT id,name,url,summary,lead_type,source FROM discovered_leads WHERE tenant_id=? ORDER BY id DESC LIMIT 300",
                                 (u["tenant_id"],)).fetchall()
            results = []
            for row in rows:
                lead = dict(row)
                scored = _score_discovered_lead(lead, profile, version)
                c.execute("""INSERT INTO discovered_lead_scores
                  (tenant_id,lead_id,profile_version,fit_score,quality_score,score_band,explanation_json)
                  VALUES(?,?,?,?,?,?,?) ON CONFLICT(tenant_id,lead_id,profile_version) DO UPDATE SET
                  fit_score=excluded.fit_score,quality_score=excluded.quality_score,
                  score_band=excluded.score_band,explanation_json=excluded.explanation_json,
                  scored_at=CURRENT_TIMESTAMP""",
                  (u["tenant_id"], lead["id"], version, scored["fit_score"], scored["quality_score"],
                   scored["score_band"], json.dumps(scored["explanation"], ensure_ascii=False)))
                results.append({"id": lead["id"], "name": lead["name"], **scored})
            c.execute("INSERT INTO audit_log(tenant_id,action) VALUES(?,?)",
                      (u["tenant_id"], "lead_discovery.leads.scored:" + str(len(results))))
        results.sort(key=lambda x: (-x["fit_score"], x["name"].casefold()))
        return {"profile_version": version, "scored_count": len(results), "results": results,
                "message": "امتیاز تناسب بر اساس معیارهای ثبت‌شده همین شرکت محاسبه شد؛ این امتیاز تضمین خرید یا اعتبارسنجی حقوقی نیست."}

    @app.post("/api/lead-discovery/run")
    def run_discovery(p:DiscoverIn,u=Depends(user_from_header)):
        with db() as c:
            recent=c.execute("SELECT COUNT(*) n FROM lead_discovery_runs WHERE tenant_id=? AND created_at>=datetime('now','-1 day')",(u["tenant_id"],)).fetchone()["n"]
        if recent>=30:raise HTTPException(429,"سقف ۳۰ اجرای مشتریابی در ۲۴ ساعت برای این شرکت تکمیل شده است.")
        profiles=[]
        for source in p.sources:
            profiles.append(_source_profile(source))
        public_profiles=[{k:v for k,v in item.items() if k!="text"} for item in profiles]
        all_text=" ".join(" ".join((x.get("label",""),x.get("title",""),x.get("description",""),x.get("text",""))) for x in profiles)
        # Keep only bounded, user-supplied business keywords; no personal-data inference.
        words=[]
        for word in re.findall(r"[A-Za-z0-9\u0600-\u06FF][A-Za-z0-9\u0600-\u06FF&+.-]{2,}",all_text.lower()):
            if word not in words and word not in ("https","http","www","com","the","and","for","with","this","that","from","your","our","you","are","www","شرکت","برای","این","است","های","فروشگاه","محصولات"):
                words.append(word)
            if len(words)>=18:break
        keywords=list(dict.fromkeys([_clean(x)[:80] for x in p.keywords if _clean(x)]+words))[:25]
        markets=[_clean(x)[:80] for x in p.markets if _clean(x)][:8]
        industry=_clean(p.industry)[:160]
        queries=[]
        kinds=["customers","suppliers"] if p.goal=="both" else [p.goal]
        for kind in kinds:
            label="potential buyers/customers" if kind=="customers" else "suppliers/manufacturers/distributors"
            terms=" ".join(keywords[:8])
            sector=industry or terms or "business products and services"
            market=" ".join(markets[:3])
            queries.append({"type":kind,"query":_clean(f'{label} for {sector} {terms} {market}').strip()[:400]})
            if terms:
                queries.append({"type":kind,"query":_clean(f'{sector} {terms} {label} {market} official website').strip()[:400]})
        # Deduplicate query strings.
        seen=set(); queries=[q for q in queries if not (q["query"].lower() in seen or seen.add(q["query"].lower()))][:6]
        candidates=[]
        for q in queries:
            found=_search_tavily(q["query"],max(3,p.limit//max(1,len(queries))))
            if found is not None:
                for item in found:
                    item["lead_type"]=q["type"]
                    if item["url"] not in {x["url"] for x in candidates}:candidates.append(item)
        provider="tavily" if os.getenv("TAVILY_API_KEY","").strip() else "query_generation_only"
        with db() as c:
            cur=c.execute("INSERT INTO lead_discovery_runs(tenant_id,user_id,goal,profile_json,queries_json,provider) VALUES(?,?,?,?,?,?)",
                (u["tenant_id"],u["id"],p.goal,json.dumps(public_profiles,ensure_ascii=False),json.dumps(queries,ensure_ascii=False),provider))
            run_id=cur.lastrowid
            saved=[]
            for item in candidates[:p.limit]:
                try:
                    cur=c.execute("INSERT INTO discovered_leads(tenant_id,run_id,name,url,summary,lead_type,source,confidence) VALUES(?,?,?,?,?,?,?,?)",
                        (u["tenant_id"],run_id,item["name"] or item["url"],item["url"],item["summary"],item["lead_type"],item["source"],item.get("score")))
                    saved.append({"id":cur.lastrowid,**item,"status":"new"})
                except Exception:
                    row=c.execute("SELECT id,name,url,summary,lead_type,source,status,confidence FROM discovered_leads WHERE tenant_id=? AND url=?",(u["tenant_id"],item["url"])).fetchone()
                    if row:saved.append(dict(row))
                # Keep the main LEADORA prospecting registry in sync for shared pipeline/export.
                fingerprint="websearch:"+hashlib.sha256(item["url"].strip().lower().encode("utf-8")).hexdigest()
                c.execute("""INSERT INTO business_leads(tenant_id,source,source_record_id,name,category,website,source_url,notes,fingerprint,status)
                  VALUES(?,?,?,?,?,?,?,?,?,'new')
                  ON CONFLICT(tenant_id,fingerprint) DO UPDATE SET
                  name=CASE WHEN excluded.name!='' THEN excluded.name ELSE business_leads.name END,
                  website=CASE WHEN excluded.website!='' THEN excluded.website ELSE business_leads.website END,
                  source_url=CASE WHEN excluded.source_url!='' THEN excluded.source_url ELSE business_leads.source_url END,
                  notes=CASE WHEN excluded.notes!='' THEN excluded.notes ELSE business_leads.notes END,
                  last_seen_at=CURRENT_TIMESTAMP""",
                  (u["tenant_id"],"web_search",item["url"],item["name"] or item["url"],item["lead_type"],item["url"],item["url"],item["summary"],fingerprint))
            c.execute("INSERT INTO audit_log(tenant_id,action) VALUES(?,?)",(u["tenant_id"],"lead_discovery.run:"+str(run_id)))
        return {"run_id":run_id,"profile":public_profiles,"keywords":keywords,"queries":queries,
                "provider":provider,"search_configured":provider=="tavily","results":saved,
                "result_count":len(saved),"message":("کشف آنلاین انجام شد؛ نتایج باید از نظر تناسب و اعتبار بررسی شوند." if provider=="tavily" else "منابع تحلیل و عبارت‌های جست‌وجو ساخته شدند؛ برای یافتن خودکار شرکت‌های واقعی، مدیر سامانه باید TAVILY_API_KEY را در متغیرهای امن Railway تنظیم کند.")}
    @app.get("/api/lead-discovery/leads")
    def list_discovered_leads(status:str="",limit:int=100,u=Depends(user_from_header)):
        if limit<1 or limit>300:raise HTTPException(422,"limit باید بین ۱ تا ۳۰۰ باشد.")
        with db() as c:
            if status and status not in ("new","qualified","contacted","won","lost","ignored"):raise HTTPException(422,"وضعیت نامعتبر است.")
            if status:
                rows=c.execute("SELECT id,name,url,summary,lead_type,source,status,confidence,created_at FROM discovered_leads WHERE tenant_id=? AND status=? ORDER BY id DESC LIMIT ?",(u["tenant_id"],status,limit)).fetchall()
            else:
                rows=c.execute("SELECT id,name,url,summary,lead_type,source,status,confidence,created_at FROM discovered_leads WHERE tenant_id=? ORDER BY id DESC LIMIT ?",(u["tenant_id"],limit)).fetchall()
        return [dict(r) for r in rows]
    @app.patch("/api/lead-discovery/leads/{lead_id}")
    def update_discovered_lead(lead_id:int,p:dict,u=Depends(user_from_header)):
        status=p.get("status")
        if status not in ("new","qualified","contacted","won","lost","ignored"):raise HTTPException(422,"وضعیت نامعتبر است.")
        with db() as c:
            row=c.execute("SELECT url FROM discovered_leads WHERE id=? AND tenant_id=?",(lead_id,u["tenant_id"])).fetchone()
            if not row:raise HTTPException(404,"سرنخ یافت نشد.")
            cur=c.execute("UPDATE discovered_leads SET status=? WHERE id=? AND tenant_id=?",(status,lead_id,u["tenant_id"]))
            fingerprint="websearch:"+hashlib.sha256(row["url"].strip().lower().encode("utf-8")).hexdigest()
            shared_status={"new":"new","qualified":"qualified","contacted":"contacted","won":"converted","lost":"discarded","ignored":"discarded"}[status]
            c.execute("UPDATE business_leads SET status=?,last_seen_at=CURRENT_TIMESTAMP WHERE tenant_id=? AND fingerprint=?",(shared_status,u["tenant_id"],fingerprint))
            c.execute("INSERT INTO audit_log(tenant_id,action) VALUES(?,?)",(u["tenant_id"],"lead_discovery.lead_status:"+str(lead_id)+":"+status))
        return {"id":lead_id,"status":status}
