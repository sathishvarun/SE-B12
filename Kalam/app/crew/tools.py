"""Agent tools: SerpApi web search, Google Maps reviews, and a firewalled page reader.

Every search goes through a 24-hour cache, so the same query is never paid for
twice, and through a per-run budget, so one report can't drain the quota."""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import timedelta
from typing import Any, Callable, Type

import httpx
from bs4 import BeautifulSoup
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from ..config import config
from ..db import Run, RunMeta, SearchCache, db_session, get_setting, utcnow
from ..security import UnsafeURL, check_public_url, guard_untrusted
from ..services.events import add_event

log = logging.getLogger("kalam")
SERPAPI_URL = "https://serpapi.com/search.json"
CACHE_HOURS = 24
USER_AGENT = "Mozilla/5.0 (compatible; KalamResearch/1.0; +market research)"


class BudgetExceeded(Exception):
    pass


def _cache_key(params: dict[str, Any]) -> str:
    clean = {k: v for k, v in sorted(params.items()) if k != "api_key"}
    return hashlib.sha256(json.dumps(clean, sort_keys=True).encode()).hexdigest()


def serpapi_query(params: dict[str, Any], run_id: str | None = None,
                  fetch: Callable[[dict[str, Any]], dict[str, Any]] | None = None) -> dict[str, Any]:
    """Call SerpApi with caching and the per-run search budget."""
    key = _cache_key(params)
    with db_session() as db:
        hit = db.get(SearchCache, key)
        meta = db.get(RunMeta, run_id) if run_id else None
        if meta is not None and meta.fresh:  # "Re-run" asks for fresh results, not the 24-hour cache
            hit = None
        if hit and utcnow() - hit.at < timedelta(hours=CACHE_HOURS):
            if run_id:
                run = db.get(Run, run_id)
                if run:
                    run.cache_hits += 1
            return json.loads(hit.response)
        if run_id:
            run = db.get(Run, run_id)
            if run is not None:
                if run.cancel_requested:
                    raise BudgetExceeded("This run was stopped by the user or admin. Stop working now.")
                cap = int(get_setting(db, "max_searches_per_run") or 40)
                if run.searches >= cap:
                    raise BudgetExceeded(
                        f"Search budget of {cap} reached for this report. "
                        "Finish with the evidence you already have."
                    )
                run.searches += 1
    if fetch is not None:
        data = fetch(params)
    else:
        if not config.SERPAPI_API_KEY:
            raise BudgetExceeded("SerpApi key is missing. Ask the admin to add it.")
        with httpx.Client(timeout=40) as client:
            r = client.get(SERPAPI_URL, params={**params, "api_key": config.SERPAPI_API_KEY})
        try:
            data = r.json()
        except ValueError:
            data = {"error": f"SerpApi answered {r.status_code}"}
        if r.status_code >= 400 and "error" not in data:
            data["error"] = f"SerpApi answered {r.status_code}"
    if data.get("error"):
        log.warning("SerpApi error for %s: %s", params.get("engine"), data["error"])
        return data  # errors are not cached
    payload = json.dumps(data)[:400_000]
    try:
        with db_session() as db:  # merge = insert or update, safe when two agents search the same thing
            db.merge(SearchCache(key=key, engine=str(params.get("engine", "")),
                                 query=str(params.get("q", params.get("data_id", "")))[:500],
                                 response=payload, at=utcnow()))
    except Exception:  # a cache write must never break the research
        log.warning("search cache write skipped")
    return data


# ---------------------------------------------------------------- tool inputs

class SearchInput(BaseModel):
    query: str = Field(description="What to search for, e.g. 'millet meal box delivery Coimbatore price'")
    location: str = Field(default="", description="City and country, e.g. 'Coimbatore, Tamil Nadu, India'")


class MapsInput(BaseModel):
    business: str = Field(description="Competitor business name")
    city: str = Field(description="City where the business operates")


class ReadPageInput(BaseModel):
    url: str = Field(description="Full https link of a public web page")


class _RunTool(BaseTool):
    run_id: str = ""
    agent_label: str = ""

    def _log(self, text: str) -> None:
        if self.run_id:
            add_event(self.run_id, "tool", text, agent=self.agent_label)


class WebSearchTool(_RunTool):
    name: str = "web_search"
    description: str = (
        "Search Google for competitors, prices, menus and offers. Returns titles, links and "
        "snippets. Always keep the link of any fact you use so it can be cited."
    )
    args_schema: Type[BaseModel] = SearchInput

    def _run(self, query: str, location: str = "") -> str:
        q = query.strip()
        if location and location.split(",")[0].strip().lower() not in q.lower():
            q = f"{q} {location.split(',')[0].strip()}"
        self._log(f"Searching the web: {q}")
        # Google India, English. City goes into the query text (free-text locations are often rejected).
        params: dict[str, Any] = {"engine": "google", "q": q[:300], "gl": "in", "hl": "en",
                                  "google_domain": "google.co.in", "num": 10}
        try:
            data = serpapi_query(params, self.run_id)
        except BudgetExceeded as exc:
            return str(exc)
        except Exception as exc:  # network problem
            log.exception("web_search failed")
            return f"Search failed ({type(exc).__name__}). Try again with a simpler query."
        if data.get("error"):
            return f"No results: {data['error']}. Try different, simpler words."
        lines = []
        for item in (data.get("organic_results") or [])[:6]:
            lines.append(f"- {item.get('title','')}\n  link: {item.get('link','')}\n  {item.get('snippet','')}")
        for item in (data.get("local_results", {}) or {}).get("places", [])[:5] if isinstance(data.get("local_results"), dict) else []:
            lines.append(f"- {item.get('title','')} (rating {item.get('rating','?')}) {item.get('address','')}")
        text = "\n".join(lines) or "No results. Try different words."
        clean, _ = guard_untrusted(text, limit=3500)
        return clean


class MapsReviewsTool(_RunTool):
    name: str = "google_maps_reviews"
    description: str = (
        "Look up a business on Google Maps and read its rating and recent customer reviews. "
        "Use this to find what customers praise and complain about."
    )
    args_schema: Type[BaseModel] = MapsInput

    def _run(self, business: str, city: str) -> str:
        self._log(f"Reading Google Maps reviews: {business}, {city}")
        try:
            found = serpapi_query({"engine": "google_maps", "q": f"{business} {city}"[:200], "type": "search",
                                   "hl": "en"}, self.run_id)
            if found.get("error"):
                return f"Not found on Google Maps: {found['error']}"
            places = found.get("local_results") or []
            place = places[0] if places else found.get("place_results")
            if not place:
                return "Not found on Google Maps."
            data_id = place.get("data_id")
            header = (f"{place.get('title', business)} | rating {place.get('rating', '?')} "
                      f"from {place.get('reviews', '?')} reviews | {place.get('address', '')}\n"
                      f"link: https://www.google.com/maps/place/?q=place_id:{place.get('place_id', '')}")
            if not data_id:
                return header
            reviews = serpapi_query({"engine": "google_maps_reviews", "data_id": data_id, "sort_by": "newestFirst",
                                     "hl": "en"}, self.run_id)
            if reviews.get("error"):
                return header + f"\n(Reviews not available: {reviews['error']})"
        except BudgetExceeded as exc:
            return str(exc)
        except Exception as exc:
            log.exception("maps lookup failed")
            return f"Maps lookup failed ({type(exc).__name__})."
        lines = [header]
        for rv in (reviews.get("reviews") or [])[:10]:
            snippet = (rv.get("snippet") or rv.get("extracted_snippet", {}).get("original") or "")[:400]
            lines.append(f"- {rv.get('rating','?')} stars: {snippet}")
        clean, _ = guard_untrusted("\n".join(lines), limit=6000)
        return clean


class ReadPageTool(_RunTool):
    name: str = "read_web_page"
    description: str = (
        "Open a public web page (menu, pricing page, listing) and read its text. "
        "Only public http(s) links work."
    )
    args_schema: Type[BaseModel] = ReadPageInput
    max_bytes: int = 1_500_000

    def _run(self, url: str) -> str:
        self._log(f"Reading page: {url[:120]}")
        return safe_fetch_text(url, self.max_bytes)


def safe_fetch_text(url: str, max_bytes: int = 1_500_000, client: httpx.Client | None = None) -> str:
    """Fetch a page through the firewall. Redirects are followed by hand so every
    hop is checked again (a public page can't bounce us to an internal address)."""
    own = client is None
    client = client or httpx.Client(timeout=12, follow_redirects=False, headers={"User-Agent": USER_AGENT})
    try:
        current = url
        for _ in range(4):
            try:
                check_public_url(current)
            except UnsafeURL as exc:
                return f"Blocked by Kalam's firewall: {exc}."
            with client.stream("GET", current) as resp:
                if resp.is_redirect:
                    loc = resp.headers.get("location", "")
                    current = str(httpx.URL(current).join(loc))
                    continue
                ctype = resp.headers.get("content-type", "")
                if "text/html" not in ctype and "text/plain" not in ctype:
                    return f"Skipped: this link is not a web page ({ctype or 'unknown type'})."
                buf = bytearray()
                for chunk in resp.iter_bytes():
                    buf.extend(chunk)
                    if len(buf) > max_bytes:
                        break
                html = buf.decode(resp.encoding or "utf-8", errors="replace")
            soup = BeautifulSoup(html, "html.parser")
            for tag in soup(["script", "style", "noscript", "svg", "iframe", "form"]):
                tag.decompose()
            title = (soup.title.string or "").strip() if soup.title else ""
            text = soup.get_text("\n")
            clean, removed = guard_untrusted(f"Page: {title}\nlink: {current}\n{text}", limit=4000)
            if removed:
                clean += f"\n(Note: {removed} suspicious line(s) were removed from this page.)"
            return clean
        return "Too many redirects."
    except httpx.HTTPError as exc:
        return f"Could not open the page ({type(exc).__name__})."
    finally:
        if own:
            client.close()


def tools_for(run_id: str, agent_label: str, kinds: list[str]) -> list[BaseTool]:
    table = {"search": WebSearchTool, "maps": MapsReviewsTool, "read": ReadPageTool}
    return [table[k](run_id=run_id, agent_label=agent_label) for k in kinds]
