# Reddit Quotation Import Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a policy-compliant, read-only Reddit OAuth ingestion pipeline that converts approved public `r/Offertes` submissions into privacy-safe, structured, automatically published offers.

**Architecture:** Add a narrowly scoped Reddit adapter behind the existing `ingestion` boundary. Separate configuration, transport, privacy filtering, extraction/OCR, persistence, and synchronization so every layer can be tested without live Reddit access; expose the workflow through idempotent Django management commands and keep production access disabled until approval.

**Tech Stack:** Python 3.14, Django 5.2, SQLite locally, pytest/pytest-django, httpx, Pillow, pytesseract, Windows Task Scheduler, Reddit OAuth Data API.

## Global Constraints

- Use only Reddit's approved OAuth Data API; do not scrape Reddit HTML or use unapproved archives.
- Keep live ingestion disabled until Reddit explicitly approves the application and valid credentials exist.
- Limit access to public submissions in `r/Offertes` with read-only application-only OAuth.
- Do not post, comment, vote, message, moderate, profile authors, infer sensitive attributes, or train models on Reddit content.
- Do not publish or commit Reddit images, `.env`, OAuth credentials, tokens, `db.sqlite3`, logs, or OCR working files.
- Always preserve the canonical Reddit link and propagate source edits, removals, and inaccessibility.
- Omit low-confidence facts instead of guessing; block publication when privacy validation fails.
- Keep the existing fixture importer for isolated automated tests, but remove fixture-backed rows from the local public database before a live trial.
- Commercial use remains disabled until separate written permission is obtained from Reddit.
- Use TDD for every behavior change and make one focused commit per task.

---

## File map

**Create**

- `ingestion/reddit/__init__.py` — Reddit integration package.
- `ingestion/reddit/config.py` — validated environment-backed settings.
- `ingestion/reddit/dto.py` — immutable transport and extraction DTOs.
- `ingestion/reddit/client.py` — OAuth token acquisition and Reddit listing/info requests.
- `ingestion/reddit/privacy.py` — deterministic redaction and privacy blocking.
- `ingestion/reddit/ocr.py` — bounded image download and local Tesseract adapter.
- `ingestion/reddit/extraction.py` — categories, totals, location, items, and confidence.
- `ingestion/reddit/publisher.py` — transactional source/offer upsert and removal handling.
- `ingestion/reddit/sync.py` — backfill, incremental, retry, recheck, and counters.
- `ingestion/management/commands/sync_reddit.py` — operator entry point.
- `ingestion/management/commands/clear_fixture_offers.py` — explicit local fixture cleanup.
- `sources/migrations/0002_importrun_redditsyncstate_and_source_retry_fields.py` — synchronization schema.
- `tests/ingestion/test_reddit_config.py` — disabled-by-default and secret validation.
- `tests/ingestion/test_reddit_client.py` — OAuth, pagination, parsing, and API failures.
- `tests/ingestion/test_reddit_privacy.py` — required redaction patterns.
- `tests/ingestion/test_reddit_extraction.py` — text/OCR classification and confidence.
- `tests/ingestion/test_reddit_publisher.py` — idempotency, gating, and removal behavior.
- `tests/ingestion/test_reddit_sync.py` — backfill, incremental, retries, and run metrics.
- `tests/ingestion/test_clear_fixture_offers.py` — explicit cleanup behavior.
- `scripts/run_reddit_sync.ps1` — scheduled incremental execution.
- `scripts/install_reddit_tasks.ps1` — opt-in six-hour and daily task registration.
- `docs/reddit-data-policy.md` — public scope, privacy, deletion, and non-commercial policy.
- `docs/reddit-access-request.md` — reviewed application text and operating scope.

**Modify**

- `pyproject.toml` — HTTP and local OCR dependencies.
- `.env.example` — placeholder-only Reddit settings.
- `.gitignore` — media/OCR/log exclusions.
- `offerte_site/settings.py` — non-secret Reddit configuration.
- `sources/models.py` — retry metadata, run metrics, and backfill checkpoints.
- `sources/admin.py` — run/checkpoint visibility and review filters.
- `public/views.py` — exclude removed or inaccessible sources at query level.
- `README.md` — approval boundary, local setup, commands, OCR, and scheduling.
- `tests/public/test_views.py` — source-state visibility regression tests.
- `tests/test_packaging.py` — ensure the new package ships.

---

### Task 0: Publish the sanitized foundation for Reddit review

**Files:**
- Inspect only: all currently tracked files.

**Interfaces:**
- Consumes: the approved design commit and existing clean Django foundation.
- Produces: a public GitHub repository named `offertebank` and an `origin` remote; no application code changes.

- [ ] **Step 1: Prove the current repository contains no tracked local secrets or database**

Run: `git status --short`

Expected: only this implementation-plan document is untracked before its planning commit; after that commit the output is empty.

Run: `git ls-files | Select-String -Pattern "(^|/)(\.env|db\.sqlite3)$|media/reddit|tmp/ocr|\.token$"`

Expected: no output.

Run: `git log -1 --oneline`

Expected: the planning commit is the current `master` tip.

- [ ] **Step 2: Create the public repository without generated files**

Use the authenticated GitHub browser session to create a **public** repository named `offertebank`. Do not initialize it with a README, license, or `.gitignore`, because those files already belong to the local history.

Expected: GitHub returns an empty HTTPS clone URL ending in `/offertebank.git` under the authenticated account.

- [ ] **Step 3: Connect and push the exact returned URL**

Run `git remote add origin` with the exact HTTPS clone URL returned in Step 2, then run `git push -u origin master`.

Expected: `git remote -v` shows only the new `origin`, GitHub shows the current local commits on `master`, and no ignored local artifacts appear online.

- [ ] **Step 4: Record the repository URL for the access request**

Copy the exact public browser URL, without `.git`, into the working notes for Task 9. Do not submit the Reddit request yet; the final policy and request documents are added and reviewed in Task 9.

---

### Task 1: Safe configuration and dependency boundary

**Files:**
- Create: `ingestion/reddit/__init__.py`
- Create: `ingestion/reddit/config.py`
- Create: `tests/ingestion/test_reddit_config.py`
- Modify: `pyproject.toml`
- Modify: `.env.example`
- Modify: `.gitignore`
- Modify: `offerte_site/settings.py`

**Interfaces:**
- Consumes: Django settings and environment variables.
- Produces: `RedditConfig.from_django() -> RedditConfig` and `RedditConfigError` for every later Reddit component.

- [ ] **Step 1: Write the failing configuration tests**

```python
# tests/ingestion/test_reddit_config.py
import pytest
from django.test import override_settings

from ingestion.reddit.config import RedditConfig, RedditConfigError


@override_settings(REDDIT_SYNC_ENABLED=False)
def test_reddit_sync_is_disabled_by_default():
    with pytest.raises(RedditConfigError, match="disabled"):
        RedditConfig.from_django()


@override_settings(
    REDDIT_SYNC_ENABLED=True,
    REDDIT_CLIENT_ID="client-id",
    REDDIT_CLIENT_SECRET="client-secret",
    REDDIT_USER_AGENT="windows:offertebank:0.2.0 (by /u/Disastrous-Moment238)",
    REDDIT_SUBREDDIT="Offertes",
)
def test_enabled_config_requires_and_returns_exact_scope():
    config = RedditConfig.from_django()
    assert config.subreddit == "Offertes"
    assert config.user_agent.startswith("windows:offertebank")
    assert config.api_base == "https://oauth.reddit.com"
    assert config.token_url == "https://www.reddit.com/api/v1/access_token"


@override_settings(
    REDDIT_SYNC_ENABLED=True,
    REDDIT_CLIENT_ID="",
    REDDIT_CLIENT_SECRET="",
    REDDIT_USER_AGENT="",
)
def test_enabled_config_rejects_missing_secrets():
    with pytest.raises(RedditConfigError, match="REDDIT_CLIENT_ID"):
        RedditConfig.from_django()
```

- [ ] **Step 2: Run the tests and confirm the missing module failure**

Run: `.\.venv\Scripts\python -m pytest tests\ingestion\test_reddit_config.py -q`

Expected: collection fails with `ModuleNotFoundError: No module named 'ingestion.reddit'`.

- [ ] **Step 3: Add the validated configuration implementation**

```python
# ingestion/reddit/config.py
from dataclasses import dataclass

from django.conf import settings


class RedditConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class RedditConfig:
    client_id: str
    client_secret: str
    user_agent: str
    subreddit: str
    api_base: str = "https://oauth.reddit.com"
    token_url: str = "https://www.reddit.com/api/v1/access_token"
    request_timeout: float = 20.0
    max_image_bytes: int = 10_000_000

    @classmethod
    def from_django(cls) -> "RedditConfig":
        if not settings.REDDIT_SYNC_ENABLED:
            raise RedditConfigError("Reddit synchronization is disabled")
        values = {
            "REDDIT_CLIENT_ID": settings.REDDIT_CLIENT_ID,
            "REDDIT_CLIENT_SECRET": settings.REDDIT_CLIENT_SECRET,
            "REDDIT_USER_AGENT": settings.REDDIT_USER_AGENT,
        }
        missing = [name for name, value in values.items() if not value.strip()]
        if missing:
            raise RedditConfigError(f"Missing Reddit settings: {', '.join(missing)}")
        if settings.REDDIT_SUBREDDIT.casefold() != "offertes":
            raise RedditConfigError("REDDIT_SUBREDDIT must remain Offertes")
        return cls(
            client_id=settings.REDDIT_CLIENT_ID,
            client_secret=settings.REDDIT_CLIENT_SECRET,
            user_agent=settings.REDDIT_USER_AGENT,
            subreddit=settings.REDDIT_SUBREDDIT,
        )
```

Add these settings to `offerte_site/settings.py`:

```python
REDDIT_SYNC_ENABLED = os.getenv("REDDIT_SYNC_ENABLED", "0") == "1"
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "")
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", "")
REDDIT_SUBREDDIT = os.getenv("REDDIT_SUBREDDIT", "Offertes")
```

Add placeholder-only values to `.env.example`:

```dotenv
REDDIT_SYNC_ENABLED=0
REDDIT_CLIENT_ID=
REDDIT_CLIENT_SECRET=
REDDIT_USER_AGENT=windows:offertebank:0.2.0 (by /u/Disastrous-Moment238)
REDDIT_SUBREDDIT=Offertes
```

Add the dependencies to `project.dependencies` in `pyproject.toml`:

```toml
  "httpx>=0.28,<1",
  "Pillow>=11,<13",
  "pytesseract>=0.3.13,<0.4",
```

Append these exclusions to `.gitignore`:

```gitignore
logs/
media/reddit/
tmp/ocr/
*.token
```

- [ ] **Step 4: Install and verify the configuration boundary**

Run: `.\.venv\Scripts\python -m pip install -e ".[dev]"`

Expected: installation succeeds with `httpx`, `Pillow`, and `pytesseract` installed.

Run: `.\.venv\Scripts\python -m pytest tests\ingestion\test_reddit_config.py -q`

Expected: `3 passed`.

- [ ] **Step 5: Commit**

```powershell
git add pyproject.toml .env.example .gitignore offerte_site/settings.py ingestion/reddit tests/ingestion/test_reddit_config.py
git commit -m "feat: add safe Reddit configuration boundary"
```

---

### Task 2: Synchronization state and retry schema

**Files:**
- Modify: `sources/models.py`
- Modify: `sources/admin.py`
- Create: `sources/migrations/0002_importrun_redditsyncstate_and_source_retry_fields.py`
- Modify: `tests/sources/test_models.py`

**Interfaces:**
- Consumes: existing `SourceRecord`, `SourceStatus`, and `ImportStatus`.
- Produces: `SourceRecord.record_failure(message: str)`, `SourceRecord.mark_removed()`, `ImportRun`, and `RedditSyncState`.

- [ ] **Step 1: Write failing model tests**

```python
# append to tests/sources/test_models.py
from datetime import timedelta

from sources.models import ImportRun, ImportRunMode, RedditSyncState


@pytest.mark.django_db
def test_record_failure_schedules_bounded_retry():
    source = SourceRecord.objects.create(
        source_type=SourceType.REDDIT,
        external_id="abc123",
        canonical_url="https://www.reddit.com/r/Offertes/comments/abc123/example/",
        published_at=timezone.now(),
    )
    before = timezone.now()
    source.record_failure("temporary timeout")
    source.refresh_from_db()
    assert source.import_status == ImportStatus.FAILED
    assert source.attempt_count == 1
    assert source.last_error == "temporary timeout"
    assert before + timedelta(minutes=1) <= source.next_retry_at <= before + timedelta(minutes=3)


@pytest.mark.django_db
def test_sync_state_is_unique_per_listing():
    RedditSyncState.objects.create(listing_key="new:all", after="t3_abc")
    with pytest.raises(IntegrityError), transaction.atomic():
        RedditSyncState.objects.create(listing_key="new:all", after="t3_def")


@pytest.mark.django_db
def test_import_run_finishes_with_counters():
    run = ImportRun.objects.create(mode=ImportRunMode.INCREMENTAL)
    run.finish(fetched=3, published=2, skipped=1)
    run.refresh_from_db()
    assert run.finished_at is not None
    assert (run.fetched, run.published, run.skipped) == (3, 2, 1)
```

- [ ] **Step 2: Run the new tests and verify they fail**

Run: `.\.venv\Scripts\python -m pytest tests\sources\test_models.py -q`

Expected: import fails because `ImportRun` and `RedditSyncState` do not exist.

- [ ] **Step 3: Implement retry, run, and checkpoint models**

Add imports to `sources/models.py`:

```python
from datetime import timedelta
```

Add fields to `SourceRecord`:

```python
    content_hash = models.CharField(max_length=64, blank=True)
    last_error = models.TextField(blank=True)
    next_retry_at = models.DateTimeField(null=True, blank=True)
```

Add this method to `SourceRecord` and clear retry fields in `mark_removed`:

```python
    def record_failure(self, message: str) -> None:
        self.attempt_count += 1
        delay_minutes = min(2 ** self.attempt_count, 360)
        self.import_status = ImportStatus.FAILED
        self.last_error = message[:2000]
        self.next_retry_at = timezone.now() + timedelta(minutes=delay_minutes)
        self.save(update_fields=[
            "attempt_count", "import_status", "last_error", "next_retry_at"
        ])

    def mark_removed(self) -> None:
        self.source_status = SourceStatus.REMOVED
        self.import_status = ImportStatus.PROCESSED
        self.last_synced_at = timezone.now()
        self.last_error = ""
        self.next_retry_at = None
        self.save(update_fields=[
            "source_status", "import_status", "last_synced_at",
            "last_error", "next_retry_at",
        ])
```

Add the new models:

```python
class ImportRunMode(models.TextChoices):
    BACKFILL = "backfill", "Historisch"
    INCREMENTAL = "incremental", "Incrementeel"
    RECHECK = "recheck", "Hercontrole"


class ImportRun(models.Model):
    mode = models.CharField(max_length=16, choices=ImportRunMode.choices)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    fetched = models.PositiveIntegerField(default=0)
    created = models.PositiveIntegerField(default=0)
    changed = models.PositiveIntegerField(default=0)
    published = models.PositiveIntegerField(default=0)
    skipped = models.PositiveIntegerField(default=0)
    removed = models.PositiveIntegerField(default=0)
    failed = models.PositiveIntegerField(default=0)

    def finish(self, **counters: int) -> None:
        allowed = {"fetched", "created", "changed", "published", "skipped", "removed", "failed"}
        if set(counters) - allowed:
            raise ValueError("Unknown import counter")
        for name, value in counters.items():
            setattr(self, name, value)
        self.finished_at = timezone.now()
        self.save(update_fields=[*sorted(counters), "finished_at"])


class RedditSyncState(models.Model):
    listing_key = models.CharField(max_length=32, unique=True)
    after = models.CharField(max_length=128, blank=True)
    exhausted = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)
```

- [ ] **Step 4: Generate the migration and run tests**

Run: `.\.venv\Scripts\python manage.py makemigrations sources`

Expected: one `sources` migration adds three `SourceRecord` fields and creates `ImportRun` and `RedditSyncState`.

Run: `.\.venv\Scripts\python manage.py migrate`

Expected: the new `sources` migration applies successfully.

Run: `.\.venv\Scripts\python -m pytest tests\sources\test_models.py -q`

Expected: all source model tests pass.

- [ ] **Step 5: Commit**

```powershell
git add sources tests/sources/test_models.py
git commit -m "feat: track Reddit synchronization state"
```

---

### Task 3: OAuth client and normalized Reddit DTOs

**Files:**
- Create: `ingestion/reddit/dto.py`
- Create: `ingestion/reddit/client.py`
- Create: `tests/ingestion/test_reddit_client.py`

**Interfaces:**
- Consumes: `RedditConfig`.
- Produces: `RedditSubmission`, `RedditPage`, `RedditClient.fetch_page(...)`, `RedditClient.fetch_submission(...)`, and `RedditApiError`.

- [ ] **Step 1: Write failing transport tests with `httpx.MockTransport`**

```python
# tests/ingestion/test_reddit_client.py
import httpx

from ingestion.reddit.client import RedditClient, RedditApiError
from ingestion.reddit.config import RedditConfig


def config():
    return RedditConfig(
        client_id="client",
        client_secret="secret",
        user_agent="windows:offertebank:0.2.0 (by /u/Disastrous-Moment238)",
        subreddit="Offertes",
    )


def test_client_gets_app_token_and_parses_listing_page():
    def handler(request):
        if request.url.path == "/api/v1/access_token":
            assert request.headers["authorization"].startswith("Basic ")
            return httpx.Response(200, json={"access_token": "token", "expires_in": 3600})
        assert request.headers["authorization"] == "bearer token"
        return httpx.Response(200, json={"data": {"after": "t3_next", "children": [{"data": {
            "id": "abc123", "permalink": "/r/Offertes/comments/abc123/test/",
            "title": "Airco offerte € 4.895,00", "selftext": "Regio Utrecht",
            "created_utc": 1_750_000_000, "edited": False,
            "preview": {"images": [{"source": {"url": "https://i.redd.it/example.jpg"}}]},
        }}]}})

    client = RedditClient(config(), transport=httpx.MockTransport(handler))
    page = client.fetch_page(sort="new", time_filter="all")
    assert page.after == "t3_next"
    assert page.submissions[0].external_id == "abc123"
    assert page.submissions[0].canonical_url.startswith("https://www.reddit.com/r/Offertes/")
    assert page.submissions[0].image_urls == ("https://i.redd.it/example.jpg",)


def test_client_maps_404_info_to_missing_submission():
    calls = iter([
        httpx.Response(200, json={"access_token": "token", "expires_in": 3600}),
        httpx.Response(404),
    ])
    client = RedditClient(config(), transport=httpx.MockTransport(lambda request: next(calls)))
    assert client.fetch_submission("missing") is None


def test_client_raises_typed_error_for_rate_limit():
    calls = iter([
        httpx.Response(200, json={"access_token": "token", "expires_in": 3600}),
        httpx.Response(429, headers={"retry-after": "60"}),
    ])
    client = RedditClient(config(), transport=httpx.MockTransport(lambda request: next(calls)))
    try:
        client.fetch_page(sort="new", time_filter="all")
    except RedditApiError as error:
        assert error.retry_after == 60
    else:
        raise AssertionError("Expected RedditApiError")
```

- [ ] **Step 2: Run tests and confirm the missing client failure**

Run: `.\.venv\Scripts\python -m pytest tests\ingestion\test_reddit_client.py -q`

Expected: collection fails because `ingestion.reddit.client` does not exist.

- [ ] **Step 3: Implement immutable DTOs and the OAuth client**

```python
# ingestion/reddit/dto.py
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RedditSubmission:
    external_id: str
    canonical_url: str
    title: str
    body: str
    published_at: datetime
    modified_at: datetime | None
    image_urls: tuple[str, ...]
    removed: bool


@dataclass(frozen=True)
class RedditPage:
    submissions: tuple[RedditSubmission, ...]
    after: str
```

Create `ingestion/reddit/client.py` with this implementation:

```python
import html
import time
from datetime import UTC, datetime

import httpx

from .config import RedditConfig
from .dto import RedditPage, RedditSubmission


class RedditApiError(RuntimeError):
    def __init__(self, message: str, retry_after: int | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class RedditClient:
    def __init__(self, config: RedditConfig, transport: httpx.BaseTransport | None = None):
        self.config = config
        self.http = httpx.Client(
            transport=transport,
            timeout=config.request_timeout,
            headers={"User-Agent": config.user_agent},
        )
        self._access_token = ""
        self._expires_at = 0.0

    def fetch_page(
        self,
        *,
        sort: str,
        time_filter: str,
        after: str = "",
        limit: int = 100,
    ) -> RedditPage:
        if sort not in {"new", "top", "controversial"}:
            raise ValueError("Unsupported Reddit listing sort")
        params = {"limit": min(limit, 100), "raw_json": 1}
        if after:
            params["after"] = after
        if sort in {"top", "controversial"}:
            params["t"] = time_filter
        response = self._request("GET", f"/r/{self.config.subreddit}/{sort}", params=params)
        listing = response.json()["data"]
        submissions = tuple(self._parse_submission(child["data"]) for child in listing["children"])
        return RedditPage(submissions=submissions, after=listing.get("after") or "")

    def fetch_submission(self, external_id: str) -> RedditSubmission | None:
        response = self._request("GET", "/api/info", params={"id": f"t3_{external_id}", "raw_json": 1}, allow_404=True)
        if response is None:
            return None
        children = response.json()["data"]["children"]
        return self._parse_submission(children[0]["data"]) if children else None

    def _token(self) -> str:
        if self._access_token and time.monotonic() < self._expires_at - 60:
            return self._access_token
        try:
            response = self.http.post(
                self.config.token_url,
                data={"grant_type": "client_credentials"},
                auth=(self.config.client_id, self.config.client_secret),
            )
            response.raise_for_status()
            payload = response.json()
            self._access_token = str(payload["access_token"])
            self._expires_at = time.monotonic() + int(payload["expires_in"])
            return self._access_token
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            raise RedditApiError("Reddit OAuth token request failed") from error

    def _request(self, method: str, path: str, *, params: dict, allow_404: bool = False):
        try:
            response = self.http.request(
                method,
                f"{self.config.api_base}{path}",
                params=params,
                headers={"Authorization": f"bearer {self._token()}"},
            )
        except httpx.HTTPError as error:
            raise RedditApiError("Reddit API transport failed") from error
        if allow_404 and response.status_code == 404:
            return None
        if response.status_code == 429:
            raw_retry = response.headers.get("retry-after", "")
            retry_after = int(raw_retry) if raw_retry.isdigit() else None
            raise RedditApiError("Reddit API rate limit reached", retry_after=retry_after)
        if response.status_code in {401, 403} or response.status_code >= 500:
            raise RedditApiError(f"Reddit API returned HTTP {response.status_code}")
        try:
            response.raise_for_status()
            response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise RedditApiError("Reddit API returned an invalid response") from error
        return response

    def _parse_submission(self, data: dict) -> RedditSubmission:
        permalink = str(data["permalink"])
        if not permalink.casefold().startswith("/r/offertes/"):
            raise RedditApiError("Reddit response escaped the approved subreddit scope")
        body = str(data.get("selftext") or "")
        edited = data.get("edited")
        modified_at = (
            datetime.fromtimestamp(float(edited), tz=UTC)
            if isinstance(edited, (int, float)) and not isinstance(edited, bool)
            else None
        )
        image_urls = []
        for image in (data.get("preview") or {}).get("images") or ():
            url = html.unescape(str((image.get("source") or {}).get("url") or ""))
            if url:
                image_urls.append(url)
        removed = bool(data.get("removed_by_category")) or body in {"[deleted]", "[removed]"}
        return RedditSubmission(
            external_id=str(data["id"]),
            canonical_url=f"https://www.reddit.com{permalink}",
            title=str(data.get("title") or ""),
            body=body,
            published_at=datetime.fromtimestamp(float(data["created_utc"]), tz=UTC),
            modified_at=modified_at,
            image_urls=tuple(dict.fromkeys(image_urls)),
            removed=removed,
        )
```

- [ ] **Step 4: Run focused tests**

Run: `.\.venv\Scripts\python -m pytest tests\ingestion\test_reddit_client.py -q`

Expected: all client tests pass with zero live network requests.

- [ ] **Step 5: Commit**

```powershell
git add ingestion/reddit/dto.py ingestion/reddit/client.py tests/ingestion/test_reddit_client.py
git commit -m "feat: add approved Reddit OAuth client"
```

---

### Task 4: Privacy filter and local OCR boundary

**Files:**
- Create: `ingestion/reddit/privacy.py`
- Create: `ingestion/reddit/ocr.py`
- Create: `tests/ingestion/test_reddit_privacy.py`

**Interfaces:**
- Consumes: arbitrary post/OCR text and permitted image URLs.
- Produces: `redact_text(text: str) -> PrivacyResult` and `OcrReader.read_url(url: str) -> str`.

- [ ] **Step 1: Write failing privacy and OCR boundary tests**

```python
# tests/ingestion/test_reddit_privacy.py
import httpx
import pytest

from ingestion.reddit.ocr import OcrError, OcrReader
from ingestion.reddit.privacy import redact_text


@pytest.mark.parametrize("private_value", [
    "jan@example.nl", "+31 6 12345678", "NL91 ABNA 0417 1643 00",
    "Klantnummer: 123456", "Offertenummer Q-2026-991", "Naam klant: Jan Jansen",
])
def test_privacy_filter_removes_required_identifiers(private_value):
    result = redact_text(f"Totaal € 4.895,00\n{private_value}")
    assert private_value not in result.clean_text
    assert "[PRIVACY]" in result.clean_text


def test_signature_marker_blocks_automatic_publication():
    result = redact_text("Handtekening klant: krabbel")
    assert result.blocked is True
    assert "signature" in result.reasons


def test_ocr_rejects_non_reddit_media_host():
    reader = OcrReader(max_bytes=1000)
    with pytest.raises(OcrError, match="host"):
        reader.read_url("https://example.com/private.jpg")
```

- [ ] **Step 2: Run tests and confirm missing modules**

Run: `.\.venv\Scripts\python -m pytest tests\ingestion\test_reddit_privacy.py -q`

Expected: collection fails because the privacy and OCR modules do not exist.

- [ ] **Step 3: Implement deterministic privacy filtering**

```python
# ingestion/reddit/privacy.py
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class PrivacyResult:
    clean_text: str
    blocked: bool
    reasons: tuple[str, ...]


PATTERNS = (
    re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
    re.compile(r"(?<!\w)(?:\+31|0)[\s().-]*(?:6|[1-9][0-9])[\s().-]*(?:[0-9][\s().-]*){7,8}(?!\w)"),
    re.compile(r"\b[A-Z]{2}[0-9]{2}(?:\s?[A-Z0-9]){11,30}\b", re.I),
    re.compile(r"\b(?:klant|offerte|factuur|account)(?:nummer|nr\.?)[\s:#-]*[A-Z0-9-]+", re.I),
    re.compile(r"\b(?:naam klant|klantnaam)[\s:]+[^\n]+", re.I),
    re.compile(r"\b[1-9][0-9]{3}\s?[A-Z]{2}\s+[^\n,]+\s+[0-9]{1,5}[a-z]?\b", re.I),
)


def redact_text(text: str) -> PrivacyResult:
    clean = text
    for pattern in PATTERNS:
        clean = pattern.sub("[PRIVACY]", clean)
    reasons = ("signature",) if re.search(r"\bhandtekening\b|\bsignature\b", clean, re.I) else ()
    if reasons:
        clean = re.sub(r"(?im)^.*(?:handtekening|signature).*$", "[PRIVACY]", clean)
    return PrivacyResult(clean_text=clean.strip(), blocked=bool(reasons), reasons=reasons)
```

Create `ingestion/reddit/ocr.py`:

```python
from io import BytesIO
from urllib.parse import urlsplit

import httpx
import pytesseract
from PIL import Image, UnidentifiedImageError


ALLOWED_MEDIA_HOSTS = {"i.redd.it", "preview.redd.it", "external-preview.redd.it"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_PIXELS = 25_000_000


class OcrError(RuntimeError):
    pass


class OcrReader:
    def __init__(self, *, max_bytes: int, transport: httpx.BaseTransport | None = None):
        self.max_bytes = max_bytes
        self.http = httpx.Client(transport=transport, timeout=20.0, follow_redirects=False)

    def read_url(self, url: str) -> str:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or (parsed.hostname or "").casefold() not in ALLOWED_MEDIA_HOSTS:
            raise OcrError("Reddit image host is not allowed")
        try:
            with self.http.stream("GET", url) as response:
                response.raise_for_status()
                content_type = response.headers.get("content-type", "").split(";", 1)[0].casefold()
                if content_type not in ALLOWED_CONTENT_TYPES:
                    raise OcrError("Reddit media is not a supported image")
                chunks = []
                size = 0
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > self.max_bytes:
                        raise OcrError("Reddit image exceeds the configured size limit")
                    chunks.append(chunk)
            image = Image.open(BytesIO(b"".join(chunks)))
            width, height = image.size
            if width * height > MAX_PIXELS:
                raise OcrError("Reddit image exceeds the pixel limit")
            return pytesseract.image_to_string(image.convert("RGB"), lang="nld+eng").strip()
        except OcrError:
            raise
        except (httpx.HTTPError, UnidentifiedImageError, OSError, pytesseract.TesseractError) as error:
            raise OcrError("Reddit image OCR failed") from error
```

- [ ] **Step 4: Run privacy tests and the complete regression suite**

Run: `.\.venv\Scripts\python -m pytest tests\ingestion\test_reddit_privacy.py -q`

Expected: all privacy tests pass.

Run: `.\.venv\Scripts\python -m pytest -q`

Expected: the existing suite and new tests pass.

- [ ] **Step 5: Commit**

```powershell
git add ingestion/reddit/privacy.py ingestion/reddit/ocr.py tests/ingestion/test_reddit_privacy.py
git commit -m "feat: redact private data before Reddit publication"
```

---

### Task 5: Deterministic quotation extraction and confidence

**Files:**
- Modify: `ingestion/reddit/dto.py`
- Create: `ingestion/reddit/extraction.py`
- Create: `tests/ingestion/test_reddit_extraction.py`

**Interfaces:**
- Consumes: `RedditSubmission` plus zero or more OCR text strings.
- Produces: `ExtractedOffer`, `ExtractedItem`, `ExtractedPriceLine`, and `extract_offer(...) -> ExtractedOffer`.

- [ ] **Step 1: Write failing extraction tests**

```python
# tests/ingestion/test_reddit_extraction.py
from datetime import UTC, datetime
from decimal import Decimal

from ingestion.reddit.dto import RedditSubmission
from ingestion.reddit.extraction import extract_offer


def submission(title, body=""):
    return RedditSubmission(
        external_id="abc123",
        canonical_url="https://www.reddit.com/r/Offertes/comments/abc123/test/",
        title=title,
        body=body,
        published_at=datetime(2026, 7, 19, tzinfo=UTC),
        modified_at=None,
        image_urls=(),
        removed=False,
    )


def test_extracts_airco_total_components_and_nl_location():
    result = extract_offer(submission(
        "Offerte airco multi split",
        "3 binnenunits en 1 buitenunit. Totaal inclusief btw: € 4.895,00. Regio Utrecht.",
    ))
    assert result.category_slug == "airco"
    assert result.total_amount == Decimal("4895.00")
    assert result.currency == "EUR"
    assert result.country == "NL"
    assert result.region == "Utrecht"
    assert {item.item_type for item in result.items} == {"binnenunit", "buitenunit"}
    assert result.publishable is True


def test_uses_ocr_text_for_image_only_solar_quote():
    result = extract_offer(
        submission("Offerte zonnepanelen"),
        ocr_texts=("6 zonnepanelen 430 Wp\nTotaal € 3.250,00\nBelgië",),
    )
    assert result.category_slug == "zonnepanelen"
    assert result.total_amount == Decimal("3250.00")
    assert result.country == "BE"


def test_recommendation_request_without_quote_is_not_publishable():
    result = extract_offer(submission("Wie kent een goede kozijnenmaker in Arnhem?"))
    assert result.publishable is False
    assert result.omission_reason == "no_quotation_evidence"


def test_unknown_subject_uses_fallback_without_guessing_amount():
    result = extract_offer(submission("Onbekende klus", "Graag oordeel over deze offerte"))
    assert result.category_slug == "overig"
    assert result.total_amount is None
    assert result.amount_confidence is None
```

- [ ] **Step 2: Run tests and verify the extractor is missing**

Run: `.\.venv\Scripts\python -m pytest tests\ingestion\test_reddit_extraction.py -q`

Expected: collection fails because `ingestion.reddit.extraction` does not exist.

- [ ] **Step 3: Add extraction DTOs and implementation**

Add immutable DTOs to `ingestion/reddit/dto.py`:

```python
from decimal import Decimal


@dataclass(frozen=True)
class ExtractedItem:
    item_type: str
    description: str
    quantity: Decimal | None
    unit: str
    confidence: Decimal


@dataclass(frozen=True)
class ExtractedPriceLine:
    description: str
    amount: Decimal
    currency: str
    confidence: Decimal


@dataclass(frozen=True)
class ExtractedOffer:
    title: str
    summary: str
    category_slug: str
    category_name: str
    total_amount: Decimal | None
    currency: str
    amount_confidence: Decimal | None
    offer_date: date | None
    offer_date_confidence: Decimal | None
    country: str
    region: str
    municipality: str
    location_confidence: Decimal | None
    items: tuple[ExtractedItem, ...]
    price_lines: tuple[ExtractedPriceLine, ...]
    privacy_blocked: bool
    publishable: bool
    omission_reason: str
```

Also add `from datetime import date` to `ingestion/reddit/dto.py`, then create `ingestion/reddit/extraction.py`:

```python
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from .dto import ExtractedItem, ExtractedOffer, ExtractedPriceLine, RedditSubmission
from .privacy import redact_text


CATEGORIES = (
    ("airco", "Airco", ("airco", "binnenunit", "buitenunit", "multisplit", "multi split")),
    ("zonnepanelen", "Zonnepanelen", ("zonnepane", "omvormer", "wp")),
    ("warmtepomp", "Warmtepomp", ("warmtepomp", "warmtepompboiler")),
    ("keuken", "Keuken", ("keuken", "werkblad")),
    ("badkamer", "Badkamer", ("badkamer", "douchewand", "waskom")),
    ("kozijnen-glas", "Kozijnen en glas", ("kozijn", "kozijnen", "glasvervanging", "hr++")),
    ("dakwerk", "Dakwerk", ("dakkapel", "dakwerk", "dakbedekking")),
    ("elektra", "Elektra", ("groepenkast", "elektra", "aardlekschakelaar")),
)
ITEM_WORDS = ("binnenunit", "buitenunit", "zonnepaneel", "zonnepanelen", "batterij", "omvormer", "arbeid", "installatie")
AMOUNT = re.compile(r"(?:€|eur\s*)?([0-9]{1,3}(?:\.[0-9]{3})*(?:,[0-9]{2})|[0-9]+(?:,[0-9]{2})?)", re.I)
DATE = re.compile(r"\b(?:offertedatum|datum offerte|datum)\s*:?\s*([0-3]?\d)[-/.]([01]?\d)[-/.]((?:19|20)\d{2})\b", re.I)
PROVINCES = (
    "Drenthe", "Flevoland", "Friesland", "Gelderland", "Groningen", "Limburg",
    "Noord-Brabant", "Noord-Holland", "Overijssel", "Utrecht", "Zeeland", "Zuid-Holland",
)
CITIES = {"arnhem": ("Gelderland", "Arnhem"), "zoetermeer": ("Zuid-Holland", "Zoetermeer")}


def _decimal(raw: str) -> Decimal | None:
    try:
        return Decimal(raw.replace(".", "").replace(",", "."))
    except InvalidOperation:
        return None


def _total(text: str) -> tuple[Decimal | None, Decimal | None]:
    candidates = []
    for line in text.splitlines():
        if "totaal" not in line.casefold():
            continue
        for match in AMOUNT.finditer(line):
            value = _decimal(match.group(1))
            if value is not None:
                confidence = Decimal("0.950") if "btw" in line.casefold() else Decimal("0.900")
                candidates.append((confidence, value))
    if not candidates:
        return None, None
    confidence, value = max(candidates, key=lambda pair: (pair[0], pair[1]))
    return value, confidence


def _category(text: str) -> tuple[str, str]:
    folded = text.casefold()
    for slug, name, words in CATEGORIES:
        if any(word in folded for word in words):
            return slug, name
    return "overig", "Overig"


def _location(text: str) -> tuple[str, str, str, Decimal | None]:
    folded = text.casefold()
    if "belgië" in folded or "belgie" in folded:
        return "BE", "", "", Decimal("0.950")
    for city, (region, municipality) in CITIES.items():
        if city in folded:
            return "NL", region, municipality, Decimal("0.950")
    for province in PROVINCES:
        if province.casefold() in folded:
            return "NL", province, "", Decimal("0.950")
    if "nederland" in folded:
        return "NL", "", "", Decimal("0.950")
    return "", "", "", None


def _offer_date(text: str) -> tuple[date | None, Decimal | None]:
    match = DATE.search(text)
    if not match:
        return None, None
    try:
        return date(int(match.group(3)), int(match.group(2)), int(match.group(1))), Decimal("0.950")
    except ValueError:
        return None, None


def _items(text: str) -> tuple[ExtractedItem, ...]:
    folded = text.casefold()
    result = []
    for word in ITEM_WORDS:
        match = re.search(rf"\b([0-9]+)\s+{re.escape(word)}\b", folded)
        if match or re.search(rf"\b{re.escape(word)}\b", folded):
            singular = "zonnepaneel" if word == "zonnepanelen" else word
            result.append(ExtractedItem(
                item_type=singular,
                description=singular,
                quantity=Decimal(match.group(1)) if match else None,
                unit="stuks" if match else "",
                confidence=Decimal("0.900"),
            ))
    return tuple({item.item_type: item for item in result}.values())


def extract_offer(submission: RedditSubmission, ocr_texts: tuple[str, ...] = ()) -> ExtractedOffer:
    raw = "\n".join((submission.title, submission.body, *ocr_texts)).strip()
    privacy = redact_text(raw)
    text = privacy.clean_text
    slug, category_name = _category(text)
    total, total_confidence = _total(text)
    country, region, municipality, location_confidence = _location(text)
    offer_date, offer_date_confidence = _offer_date(text)
    items = _items(text)
    quotation_wording = "offerte" in text.casefold() or "totaal" in text.casefold()
    publishable = not privacy.blocked and quotation_wording and (total is not None or bool(items))
    omission_reason = "" if publishable else ("privacy_blocked" if privacy.blocked else "no_quotation_evidence")
    price_lines = () if total is None else (ExtractedPriceLine(
        description="Totaal", amount=total, currency="EUR", confidence=total_confidence
    ),)
    return ExtractedOffer(
        title=submission.title[:200], summary=text[:4000],
        category_slug=slug, category_name=category_name,
        total_amount=total, currency="EUR" if total is not None else "",
        amount_confidence=total_confidence,
        offer_date=offer_date, offer_date_confidence=offer_date_confidence,
        country=country, region=region, municipality=municipality,
        location_confidence=location_confidence, items=items, price_lines=price_lines,
        privacy_blocked=privacy.blocked, publishable=publishable,
        omission_reason=omission_reason,
    )
```

- [ ] **Step 4: Run extraction tests**

Run: `.\.venv\Scripts\python -m pytest tests\ingestion\test_reddit_extraction.py -q`

Expected: all extraction tests pass.

- [ ] **Step 5: Commit**

```powershell
git add ingestion/reddit/dto.py ingestion/reddit/extraction.py tests/ingestion/test_reddit_extraction.py
git commit -m "feat: extract structured Reddit quotation data"
```

---

### Task 6: Transactional publication and source removal

**Files:**
- Create: `ingestion/reddit/publisher.py`
- Create: `tests/ingestion/test_reddit_publisher.py`

**Interfaces:**
- Consumes: `RedditSubmission` and `ExtractedOffer`.
- Produces: `publish_submission(submission, extracted) -> PublishResult` and `remove_submission(external_id, inaccessible=False) -> bool`.

- [ ] **Step 1: Write failing persistence tests**

```python
# tests/ingestion/test_reddit_publisher.py
from dataclasses import replace
from decimal import Decimal

import pytest

from ingestion.reddit.dto import ExtractedOffer, RedditSubmission
from ingestion.reddit.publisher import publish_submission, remove_submission
from offers.models import Offer, OfferStatus
from sources.models import SourceRecord, SourceStatus, SourceType


@pytest.mark.django_db
def test_publish_is_idempotent(reddit_submission, extracted_offer):
    first = publish_submission(reddit_submission, extracted_offer)
    second = publish_submission(reddit_submission, replace(extracted_offer, summary="Gewijzigd"))
    assert first.created is True
    assert second.created is False
    assert first.offer.pk == second.offer.pk
    assert Offer.objects.get().summary == "Gewijzigd"
    assert SourceRecord.objects.get().source_type == SourceType.REDDIT


@pytest.mark.django_db
def test_privacy_blocked_result_never_publishes(reddit_submission, extracted_offer):
    result = publish_submission(
        reddit_submission,
        replace(extracted_offer, privacy_blocked=True, publishable=False),
    )
    assert result.offer.status == OfferStatus.PRIVACY_BLOCKED


@pytest.mark.django_db
def test_removal_hides_offer_and_marks_source(reddit_submission, extracted_offer):
    publish_submission(reddit_submission, extracted_offer)
    assert remove_submission(reddit_submission.external_id) is True
    offer = Offer.objects.get()
    assert offer.status == OfferStatus.REMOVED
    assert offer.source.source_status == SourceStatus.REMOVED
```

Add these fixtures to the same test module:

```python
from datetime import UTC, datetime

from ingestion.reddit.extraction import extract_offer


@pytest.fixture
def reddit_submission():
    return RedditSubmission(
        external_id="abc123",
        canonical_url="https://www.reddit.com/r/Offertes/comments/abc123/test/",
        title="Airco offerte",
        body="3 binnenunits. Totaal inclusief btw: € 4.895,00. Regio Utrecht.",
        published_at=datetime(2026, 7, 19, tzinfo=UTC),
        modified_at=None,
        image_urls=(),
        removed=False,
    )


@pytest.fixture
def extracted_offer(reddit_submission):
    result = extract_offer(reddit_submission)
    assert result.amount_confidence == Decimal("0.950")
    return result
```

- [ ] **Step 2: Run tests and confirm the publisher is missing**

Run: `.\.venv\Scripts\python -m pytest tests\ingestion\test_reddit_publisher.py -q`

Expected: collection fails because `ingestion.reddit.publisher` does not exist.

- [ ] **Step 3: Implement atomic upsert and removal**

```python
# ingestion/reddit/publisher.py
from dataclasses import dataclass
from hashlib import sha256

from django.db import transaction
from django.utils import timezone

from offers.models import ExtractionEvidence, Offer, OfferItem, OfferStatus, PriceLine, PriceLineType
from sources.models import ImportStatus, SourceRecord, SourceStatus, SourceType
from taxonomy.models import Category

from .dto import ExtractedOffer, RedditSubmission


@dataclass(frozen=True)
class PublishResult:
    offer: Offer
    created: bool
    changed: bool


@transaction.atomic
def publish_submission(submission: RedditSubmission, extracted: ExtractedOffer) -> PublishResult:
    digest = sha256(f"{submission.title}\n{submission.body}".encode()).hexdigest()
    source, source_created = SourceRecord.objects.select_for_update().get_or_create(
        source_type=SourceType.REDDIT,
        external_id=submission.external_id,
        defaults={"canonical_url": submission.canonical_url, "published_at": submission.published_at},
    )
    changed = bool(source.content_hash and source.content_hash != digest)
    source.canonical_url = submission.canonical_url
    source.published_at = submission.published_at
    source.modified_at = submission.modified_at
    source.last_synced_at = timezone.now()
    source.content_hash = digest
    source.source_status = SourceStatus.CHANGED if changed else SourceStatus.ACTIVE
    source.import_status = ImportStatus.PROCESSED
    source.last_error = ""
    source.next_retry_at = None
    source.full_clean()
    source.save()

    fallback = Category.objects.filter(is_fallback=True).first()
    if fallback is None:
        fallback = Category.objects.create(
            slug="overig", name="Overig", is_active=True, is_fallback=True
        )
    if extracted.category_slug == "overig":
        category = fallback
    else:
        category, _ = Category.objects.get_or_create(
            slug=extracted.category_slug,
            defaults={"name": extracted.category_name, "is_active": True},
        )
    status = OfferStatus.PRIVACY_BLOCKED if extracted.privacy_blocked else (
        OfferStatus.PUBLISHED if extracted.publishable else OfferStatus.LIMITED
    )
    offer, created = Offer.objects.get_or_create(source=source, defaults={
        "title": extracted.title, "summary": extracted.summary,
        "category": category, "status": status,
    })
    for name, value in {
        "title": extracted.title, "summary": extracted.summary, "category": category,
        "status": status, "total_amount": extracted.total_amount,
        "currency": extracted.currency, "amount_confidence": extracted.amount_confidence,
        "offer_date": extracted.offer_date,
        "offer_date_confidence": extracted.offer_date_confidence,
        "country": extracted.country, "region": extracted.region,
        "municipality": extracted.municipality,
        "location_confidence": extracted.location_confidence,
    }.items():
        setattr(offer, name, value)
    offer.full_clean()
    offer.save()
    offer.items.all().delete()
    offer.price_lines.all().delete()
    offer.evidence.all().delete()
    OfferItem.objects.bulk_create([
        OfferItem(offer=offer, item_type=item.item_type, description=item.description,
                  quantity=item.quantity, unit=item.unit, confidence=item.confidence)
        for item in extracted.items
    ])
    PriceLine.objects.bulk_create([
        PriceLine(offer=offer, line_type=PriceLineType.TOTAL, description=line.description,
                  amount=line.amount, currency=line.currency, confidence=line.confidence)
        for line in extracted.price_lines
    ])
    ExtractionEvidence.objects.create(
        offer=offer, field_path="publication", normalized_value=status,
        confidence=1, method="rules", pipeline_version=offer.pipeline_version,
        omission_reason=extracted.omission_reason,
    )
    return PublishResult(offer=offer, created=source_created or created, changed=changed)


@transaction.atomic
def remove_submission(external_id: str, *, inaccessible: bool = False) -> bool:
    try:
        source = SourceRecord.objects.select_for_update().get(
            source_type=SourceType.REDDIT, external_id=external_id
        )
    except SourceRecord.DoesNotExist:
        return False
    source.source_status = SourceStatus.INACCESSIBLE if inaccessible else SourceStatus.REMOVED
    source.import_status = ImportStatus.PROCESSED
    source.last_synced_at = timezone.now()
    source.save(update_fields=["source_status", "import_status", "last_synced_at"])
    Offer.objects.filter(source=source).update(status=OfferStatus.REMOVED)
    return True
```

- [ ] **Step 4: Run publisher and domain regression tests**

Run: `.\.venv\Scripts\python -m pytest tests\ingestion\test_reddit_publisher.py tests\offers tests\taxonomy -q`

Expected: all selected tests pass.

- [ ] **Step 5: Commit**

```powershell
git add ingestion/reddit/publisher.py tests/ingestion/test_reddit_publisher.py
git commit -m "feat: publish Reddit offers transactionally"
```

---

### Task 7: Backfill, incremental sync, recheck, and commands

**Files:**
- Create: `ingestion/reddit/sync.py`
- Create: `ingestion/management/commands/sync_reddit.py`
- Create: `tests/ingestion/test_reddit_sync.py`

**Interfaces:**
- Consumes: `RedditClient`, `OcrReader`, `extract_offer`, `publish_submission`, sync models.
- Produces: `run_sync(mode: str, max_pages: int, client=None, ocr=None) -> ImportRun` and `manage.py sync_reddit`.

- [ ] **Step 1: Write failing orchestration tests**

```python
# tests/ingestion/test_reddit_sync.py
import pytest
from django.core.management import call_command

from offers.models import Offer, OfferStatus
from sources.models import ImportRun, ImportRunMode, RedditSyncState, SourceRecord


@pytest.mark.django_db
def test_backfill_persists_checkpoint_and_deduplicates(fake_reddit_client, no_op_ocr):
    from ingestion.reddit.sync import run_sync
    run = run_sync("backfill", max_pages=1, client=fake_reddit_client, ocr=no_op_ocr)
    assert run.mode == ImportRunMode.BACKFILL
    assert run.fetched == 1
    assert Offer.objects.count() == 1
    assert RedditSyncState.objects.get(listing_key="new:all").after == "t3_next"


@pytest.mark.django_db
def test_recheck_marks_missing_known_submission_removed(fake_missing_client, no_op_ocr, reddit_offer):
    from ingestion.reddit.sync import run_sync
    run = run_sync("recheck", max_pages=1, client=fake_missing_client, ocr=no_op_ocr)
    reddit_offer.refresh_from_db()
    assert reddit_offer.status == OfferStatus.REMOVED
    assert run.removed == 1


@pytest.mark.django_db
def test_command_refuses_live_execution_when_disabled(settings):
    settings.REDDIT_SYNC_ENABLED = False
    with pytest.raises(Exception, match="disabled"):
        call_command("sync_reddit", mode="incremental", max_pages=1)
```

Add these in-memory fixtures to the same test module:

```python
from datetime import UTC, datetime

from ingestion.reddit.dto import RedditPage, RedditSubmission
from ingestion.reddit.extraction import extract_offer
from ingestion.reddit.publisher import publish_submission


def sample_submission():
    return RedditSubmission(
        external_id="abc123",
        canonical_url="https://www.reddit.com/r/Offertes/comments/abc123/test/",
        title="Airco offerte",
        body="1 binnenunit. Totaal inclusief btw: € 2.500,00. Nederland.",
        published_at=datetime(2026, 7, 19, tzinfo=UTC),
        modified_at=None,
        image_urls=(),
        removed=False,
    )


class FakeListingClient:
    def fetch_page(self, **kwargs):
        return RedditPage(submissions=(sample_submission(),), after="t3_next")


class FakeMissingClient:
    def fetch_submission(self, external_id):
        return None


class NoOpOcr:
    def read_url(self, url):
        return ""


@pytest.fixture
def fake_reddit_client():
    return FakeListingClient()


@pytest.fixture
def fake_missing_client():
    return FakeMissingClient()


@pytest.fixture
def no_op_ocr():
    return NoOpOcr()


@pytest.fixture
def reddit_offer(db):
    item = sample_submission()
    return publish_submission(item, extract_offer(item)).offer
```

- [ ] **Step 2: Run sync tests and confirm missing orchestration**

Run: `.\.venv\Scripts\python -m pytest tests\ingestion\test_reddit_sync.py -q`

Expected: collection fails because `ingestion.reddit.sync` does not exist.

- [ ] **Step 3: Implement bounded orchestration**

`run_sync` must:

```python
def run_sync(mode: str, *, max_pages: int, client=None, ocr=None) -> ImportRun:
    if mode not in ImportRunMode.values:
        raise ValueError("mode must be backfill, incremental, or recheck")
    if max_pages < 1 or max_pages > 100:
        raise ValueError("max_pages must be between 1 and 100")
```

Complete `ingestion/reddit/sync.py` as follows:

```python
from hashlib import sha256

from django.core.exceptions import ValidationError
from django.db import DatabaseError

from sources.models import ImportRun, ImportRunMode, RedditSyncState, SourceRecord, SourceType

from .client import RedditApiError, RedditClient
from .config import RedditConfig
from .extraction import extract_offer
from .ocr import OcrError, OcrReader
from .publisher import publish_submission, remove_submission


LISTINGS = (("new", "all"), ("top", "all"), ("controversial", "all"))


def _digest(submission) -> str:
    return sha256(f"{submission.title}\n{submission.body}".encode()).hexdigest()


def _process(submission, ocr, counters):
    counters["fetched"] += 1
    if submission.removed:
        if remove_submission(submission.external_id):
            counters["removed"] += 1
        else:
            counters["skipped"] += 1
        return None
    ocr_texts = []
    for url in submission.image_urls:
        try:
            text = ocr.read_url(url)
        except OcrError:
            continue
        if text:
            ocr_texts.append(text)
    extracted = extract_offer(submission, tuple(ocr_texts))
    result = publish_submission(submission, extracted)
    counters["created"] += int(result.created)
    counters["changed"] += int(result.changed)
    if result.offer.status == "published":
        counters["published"] += 1
    else:
        counters["skipped"] += 1
    return result


def _safe_process(submission, ocr, counters):
    try:
        return _process(submission, ocr, counters)
    except (ValidationError, DatabaseError, ValueError) as error:
        source, _ = SourceRecord.objects.get_or_create(
            source_type=SourceType.REDDIT,
            external_id=submission.external_id,
            defaults={
                "canonical_url": submission.canonical_url,
                "published_at": submission.published_at,
            },
        )
        source.record_failure(str(error))
        counters["failed"] += 1
        return None


def _backfill(client, ocr, max_pages, counters):
    for sort, time_filter in LISTINGS:
        key = f"{sort}:{time_filter}"
        state, _ = RedditSyncState.objects.get_or_create(listing_key=key)
        if state.exhausted:
            continue
        after = state.after
        for _ in range(max_pages):
            page = client.fetch_page(sort=sort, time_filter=time_filter, after=after)
            for submission in page.submissions:
                _safe_process(submission, ocr, counters)
            state.after = page.after
            state.exhausted = not bool(page.after)
            state.save(update_fields=["after", "exhausted", "updated_at"])
            after = page.after
            if not after:
                break


def _incremental(client, ocr, max_pages, counters):
    after = ""
    for _ in range(max_pages):
        page = client.fetch_page(sort="new", time_filter="all", after=after)
        unchanged = 0
        for submission in page.submissions:
            existing_hash = SourceRecord.objects.filter(
                source_type=SourceType.REDDIT,
                external_id=submission.external_id,
            ).values_list("content_hash", flat=True).first()
            if existing_hash and existing_hash == _digest(submission):
                unchanged += 1
            _safe_process(submission, ocr, counters)
        if page.submissions and unchanged == len(page.submissions):
            break
        after = page.after
        if not after:
            break


def _recheck(client, ocr, max_pages, counters):
    sources = SourceRecord.objects.filter(source_type=SourceType.REDDIT).order_by("last_synced_at", "pk")[: max_pages * 100]
    for source in sources:
        try:
            submission = client.fetch_submission(source.external_id)
            if submission is None or submission.removed:
                if remove_submission(source.external_id, inaccessible=submission is None):
                    counters["removed"] += 1
                continue
            _safe_process(submission, ocr, counters)
        except RedditApiError as error:
            source.record_failure(str(error))
            counters["failed"] += 1


def run_sync(mode: str, *, max_pages: int, client=None, ocr=None) -> ImportRun:
    if mode not in ImportRunMode.values:
        raise ValueError("mode must be backfill, incremental, or recheck")
    if max_pages < 1 or max_pages > 100:
        raise ValueError("max_pages must be between 1 and 100")
    config = None
    if client is None or ocr is None:
        config = RedditConfig.from_django()
    client = client or RedditClient(config)
    ocr = ocr or OcrReader(max_bytes=config.max_image_bytes)
    run = ImportRun.objects.create(mode=mode)
    counters = {name: 0 for name in ("fetched", "created", "changed", "published", "skipped", "removed", "failed")}
    try:
        if mode == ImportRunMode.BACKFILL:
            _backfill(client, ocr, max_pages, counters)
        elif mode == ImportRunMode.INCREMENTAL:
            _incremental(client, ocr, max_pages, counters)
        else:
            _recheck(client, ocr, max_pages, counters)
    except RedditApiError:
        counters["failed"] += 1
        raise
    finally:
        run.finish(**counters)
    return run
```

Implement the command:

```python
class Command(BaseCommand):
    help = "Synchroniseer goedgekeurde Reddit-offertes"

    def add_arguments(self, parser):
        parser.add_argument("--mode", choices=["backfill", "incremental", "recheck"], required=True)
        parser.add_argument("--max-pages", type=int, default=2)

    def handle(self, *args, **options):
        try:
            run = run_sync(options["mode"], max_pages=options["max_pages"])
        except (RedditConfigError, RedditApiError, ValueError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(
            f"run={run.pk} fetched={run.fetched} published={run.published} "
            f"removed={run.removed} failed={run.failed}"
        ))
```

- [ ] **Step 4: Run sync tests and command safety check**

Run: `.\.venv\Scripts\python -m pytest tests\ingestion\test_reddit_sync.py -q`

Expected: all sync tests pass.

Run: `.\.venv\Scripts\python manage.py sync_reddit --mode incremental --max-pages 1`

Expected: exits non-zero with `Reddit synchronization is disabled` and performs no network request.

- [ ] **Step 5: Commit**

```powershell
git add ingestion/reddit/sync.py ingestion/management/commands/sync_reddit.py tests/ingestion/test_reddit_sync.py
git commit -m "feat: orchestrate Reddit backfill and synchronization"
```

---

### Task 8: Public visibility, review administration, and fixture cleanup

**Files:**
- Modify: `public/views.py`
- Modify: `sources/admin.py`
- Create: `ingestion/management/commands/clear_fixture_offers.py`
- Modify: `tests/public/test_views.py`
- Modify: `tests/sources/test_models.py`
- Create: `tests/ingestion/test_clear_fixture_offers.py`

**Interfaces:**
- Consumes: source and offer state from prior tasks.
- Produces: public queries that never show inactive Reddit sources, searchable admin review state, and explicit fixture-only cleanup.

- [ ] **Step 1: Write failing public-state and cleanup tests**

```python
# append to tests/public/test_views.py
@pytest.mark.django_db
def test_removed_source_is_hidden_from_list_and_detail(client, published_offer):
    published_offer.source.mark_removed()
    published_offer.status = OfferStatus.REMOVED
    published_offer.save(update_fields=["status"])
    assert published_offer.title not in client.get("/").content.decode()
    assert client.get(f"/offertes/{published_offer.pk}/").status_code == 404
```

```python
# tests/ingestion/test_clear_fixture_offers.py
import pytest
from django.core.management import call_command

from offers.models import Offer
from sources.models import SourceRecord, SourceType


def create_offer(source_type, external_id):
    from django.utils import timezone
    from offers.models import OfferStatus
    from taxonomy.models import Category
    category, _ = Category.objects.get_or_create(name="Overig", slug="overig", defaults={"is_fallback": True})
    source = SourceRecord.objects.create(
        source_type=source_type,
        external_id=external_id,
        canonical_url=(
            f"https://example.invalid/{external_id}" if source_type == SourceType.FIXTURE
            else f"https://www.reddit.com/r/Offertes/comments/{external_id}/test/"
        ),
        published_at=timezone.now(),
    )
    return Offer.objects.create(
        source=source, title=external_id, summary="Test",
        category=category, status=OfferStatus.PUBLISHED,
    )


@pytest.fixture
def fixture_offer(db):
    return create_offer(SourceType.FIXTURE, "fixture-1")


@pytest.fixture
def reddit_offer(db):
    return create_offer(SourceType.REDDIT, "reddit-1")


@pytest.mark.django_db
def test_cleanup_requires_confirmation():
    with pytest.raises(Exception, match="--confirm"):
        call_command("clear_fixture_offers")


@pytest.mark.django_db
def test_cleanup_deletes_only_fixture_sources(fixture_offer, reddit_offer):
    call_command("clear_fixture_offers", confirm=True)
    assert not Offer.objects.filter(source__source_type=SourceType.FIXTURE).exists()
    assert Offer.objects.filter(pk=reddit_offer.pk).exists()
    assert not SourceRecord.objects.filter(source_type=SourceType.FIXTURE).exists()
```

- [ ] **Step 2: Run tests and confirm visibility/command failures**

Run: `.\.venv\Scripts\python -m pytest tests\public\test_views.py tests\ingestion\test_clear_fixture_offers.py -q`

Expected: the new tests fail because source status is not filtered and the cleanup command is absent.

- [ ] **Step 3: Enforce public source state and implement explicit cleanup**

Apply the same source-state predicate to list and detail querysets in `public/views.py`:

```python
source__source_status__in=(SourceStatus.ACTIVE, SourceStatus.CHANGED)
```

Import `SourceStatus` alongside `SourceType`. Create the cleanup command:

```python
# ingestion/management/commands/clear_fixture_offers.py
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from offers.models import Offer
from sources.models import SourceRecord, SourceType


class Command(BaseCommand):
    help = "Verwijder uitsluitend lokale fictieve offertedata"

    def add_arguments(self, parser):
        parser.add_argument("--confirm", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        if not options["confirm"]:
            raise CommandError("Pass --confirm to remove local fixture offers")
        offer_count, _ = Offer.objects.filter(source__source_type=SourceType.FIXTURE).delete()
        source_count, _ = SourceRecord.objects.filter(source_type=SourceType.FIXTURE).delete()
        self.stdout.write(self.style.SUCCESS(
            f"Removed {offer_count} fixture offers and {source_count} fixture sources."
        ))
```

Do not delete taxonomy records or Reddit-backed records.

Replace `sources/admin.py` with:

```python
from django.contrib import admin

from .models import ImportRun, RedditSyncState, SourceRecord


@admin.register(SourceRecord)
class SourceRecordAdmin(admin.ModelAdmin):
    list_display = (
        "source_type", "external_id", "source_status", "import_status",
        "attempt_count", "published_at", "modified_at", "last_synced_at",
        "next_retry_at",
    )
    list_filter = ("source_type", "source_status", "import_status", "next_retry_at")
    search_fields = ("external_id", "canonical_url", "last_error")
    readonly_fields = (
        "attempt_count", "published_at", "modified_at", "last_synced_at",
        "content_hash", "last_error", "next_retry_at",
    )


@admin.register(ImportRun)
class ImportRunAdmin(admin.ModelAdmin):
    list_display = (
        "mode", "started_at", "finished_at", "fetched", "created", "changed",
        "published", "skipped", "removed", "failed",
    )
    list_filter = ("mode", "started_at", "finished_at")
    readonly_fields = list_display


@admin.register(RedditSyncState)
class RedditSyncStateAdmin(admin.ModelAdmin):
    list_display = ("listing_key", "after", "exhausted", "updated_at")
    list_filter = ("exhausted",)
    search_fields = ("listing_key", "after")
    readonly_fields = ("updated_at",)
```

Update `test_source_admin_exposes_attempt_and_sync_metadata` in `tests/sources/test_models.py` to assert these exact `list_display`, `list_filter`, and `readonly_fields` tuples. This makes failures searchable without adding a manual publish action.

- [ ] **Step 4: Run focused and acceptance tests**

Run: `.\.venv\Scripts\python -m pytest tests\public tests\ingestion\test_clear_fixture_offers.py tests\test_acceptance.py -q`

Expected: all selected tests pass.

- [ ] **Step 5: Commit**

```powershell
git add public/views.py sources/admin.py ingestion/management/commands/clear_fixture_offers.py tests/public/test_views.py tests/sources/test_models.py tests/ingestion/test_clear_fixture_offers.py
git commit -m "feat: hide inactive sources and clear fixtures safely"
```

---

### Task 9: Operator documentation, local scheduling, packaging, and release verification

**Files:**
- Create: `scripts/run_reddit_sync.ps1`
- Create: `scripts/install_reddit_tasks.ps1`
- Create: `docs/reddit-data-policy.md`
- Create: `docs/reddit-access-request.md`
- Modify: `README.md`
- Modify: `tests/test_packaging.py`

**Interfaces:**
- Consumes: completed commands and approved design.
- Produces: reproducible setup, opt-in scheduler installation, public review material, and a GitHub-ready repository.

- [ ] **Step 1: Write failing packaging and documentation tests**

```python
# append to tests/test_packaging.py
from pathlib import Path


def test_reddit_package_and_public_policy_are_shipped():
    assert Path("ingestion/reddit/client.py").is_file()
    assert Path("docs/reddit-data-policy.md").is_file()
    assert Path("docs/reddit-access-request.md").is_file()
    assert Path("scripts/run_reddit_sync.ps1").is_file()


def test_repository_does_not_track_local_or_secret_artifacts():
    ignored = Path(".gitignore").read_text(encoding="utf-8")
    for pattern in (".env", "db.sqlite3", "media/reddit/", "tmp/ocr/", "*.token"):
        assert pattern in ignored
```

- [ ] **Step 2: Run the test and verify missing release artifacts**

Run: `.\.venv\Scripts\python -m pytest tests\test_packaging.py -q`

Expected: fails because the policy, request, and scripts do not exist.

- [ ] **Step 3: Add safe scheduling scripts and public documentation**

```powershell
# scripts/run_reddit_sync.ps1
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $ProjectRoot
& "$ProjectRoot\.venv\Scripts\python.exe" manage.py sync_reddit --mode incremental --max-pages 2
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```

```powershell
# scripts/install_reddit_tasks.ps1
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = "$ProjectRoot\.venv\Scripts\python.exe"
$Incremental = New-ScheduledTaskAction -Execute $Python -Argument "manage.py sync_reddit --mode incremental --max-pages 2" -WorkingDirectory $ProjectRoot
$Recheck = New-ScheduledTaskAction -Execute $Python -Argument "manage.py sync_reddit --mode recheck --max-pages 1" -WorkingDirectory $ProjectRoot
$IncrementalTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Hours 6)
$RecheckTrigger = New-ScheduledTaskTrigger -Daily -At "03:00"
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "Offertebank Reddit incremental" -Action $Incremental -Trigger $IncrementalTrigger -Settings $Settings -Description "Read-only r/Offertes synchronization"
Register-ScheduledTask -TaskName "Offertebank Reddit recheck" -Action $Recheck -Trigger $RecheckTrigger -Settings $Settings -Description "Daily Reddit deletion and edit recheck"
```

Create `docs/reddit-data-policy.md` with this content:

```markdown
# Reddit Data Policy

Offertebank is a non-commercial, read-only index of public quotation posts from r/Offertes. Live access stays disabled until Reddit explicitly approves the application.

The app stores the Reddit submission ID, canonical link, quotation-relevant title and text, timestamps, source state, category, components, price, date, country, region, municipality, and confidence. It does not index authors, profile Redditors, infer sensitive characteristics, combine identities with off-platform data, train AI models, or mirror Reddit images.

Before publication it masks telephone numbers, email addresses, IBANs, customer names, full residential addresses, signatures, and customer, quotation, invoice, and account numbers. Low-confidence values are omitted. Deleted, removed, or inaccessible sources are hidden during recurring synchronization.

The app never posts, comments, votes, sends messages, or performs moderation. Advertising, subscriptions, paid access, licensing, and other commercial use remain prohibited without separate written approval from Reddit. Operational Reddit contact: u/Disastrous-Moment238.
```

Create `docs/reddit-access-request.md` with this content, leaving only the repository sentence absent until GitHub returns the real URL:

```markdown
# Reddit Data API Access Request

## Benefit for Redditors

The app will help Redditors compare quotations shared in r/Offertes. It will organize public quotation posts by category, components, price, date, country and region, while always linking back to the original Reddit post. Its purpose is to make older and newer quotations easier to find and compare. The project is non-commercial and has no advertisements, subscriptions or paid access.

## Detailed operation

The application is a read-only Django web application that accesses public posts from r/Offertes through Reddit's approved OAuth Data API. It retrieves only the Reddit post ID, canonical URL, title, public post text, publication and modification timestamps, permitted public quotation images for transient OCR, and removal status. It derives quotation fields and marks uncertainty instead of guessing. It synchronizes removals and changes.

The app will not post, comment, vote, send private messages, contact users, moderate communities, build user profiles, infer sensitive characteristics, combine Reddit identities with off-platform data, or train an AI model. Images are not mirrored publicly. The initial scope is r/Offertes and reasonable approved API use.

## Why Devvit is insufficient

This project requires a standalone external website and relational database where quotation records can be searched and filtered by category, components, price, date, country and region. It must run independently from an individual Reddit post or subreddit interface and maintain a synchronized structured index with canonical Reddit links. It does not need interactive or moderation functionality inside Reddit, so an external read-only Data API integration is required.

## Subreddit

r/Offertes only.
```

Append this section to `README.md`, preserving the existing local MVP instructions:

````markdown
## Reddit integration

Live Reddit access is disabled by default and may only be enabled after explicit Reddit approval. The integration is read-only, restricted to `r/Offertes`, and governed by [docs/reddit-data-policy.md](docs/reddit-data-policy.md).

Install Tesseract OCR for Windows with Dutch and English language packs. Confirm the executable is available and both languages are installed:

```powershell
tesseract --version
tesseract --list-langs
```

Set `REDDIT_SYNC_ENABLED`, `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT`, and `REDDIT_SUBREDDIT` as local environment variables. Never commit their values. With synchronization disabled, this safety check must fail without opening a network connection:

```powershell
.\.venv\Scripts\python manage.py sync_reddit --mode incremental --max-pages 1
```

After approval and a successful controlled trial:

```powershell
.\.venv\Scripts\python manage.py clear_fixture_offers --confirm
.\.venv\Scripts\python manage.py sync_reddit --mode incremental --max-pages 1
.\.venv\Scripts\python manage.py sync_reddit --mode backfill --max-pages 2
.\.venv\Scripts\python manage.py sync_reddit --mode recheck --max-pages 1
.\scripts\install_reddit_tasks.ps1
```

The scheduled incremental task runs every six hours and the recheck runs daily. Windows starts missed tasks when possible, but no local import can run while the computer is powered off and unavailable.
````

The resulting documentation must cover:

- the Reddit approval prerequisite and disabled-by-default behavior;
- Python 3.14 setup and test commands;
- Tesseract installation prerequisite with Dutch and English language packs;
- `.env` variable names without values;
- dry safety check showing the disabled command failure;
- backfill, incremental, and recheck commands;
- fixture cleanup command;
- scheduler installation as an explicit command the operator runs only after approval and trial acceptance;
- a statement that local automation only runs while Windows can start scheduled tasks.

- [ ] **Step 4: Run complete verification before exposing the repository**

Run: `.\.venv\Scripts\python -m pytest -q`

Expected: all tests pass.

Run: `.\.venv\Scripts\python manage.py check`

Expected: `System check identified no issues (0 silenced).`

Run: `.\.venv\Scripts\python manage.py makemigrations --check --dry-run`

Expected: `No changes detected`.

Run: `git diff --check`

Expected: no output.

Run: `git ls-files | Select-String -Pattern "(^|/)(\.env|db\.sqlite3)$|media/reddit|tmp/ocr|\.token$"`

Expected: no output.

- [ ] **Step 5: Commit the release material**

```powershell
git add README.md scripts docs/reddit-data-policy.md docs/reddit-access-request.md tests/test_packaging.py
git commit -m "docs: prepare Reddit integration for public review"
```

- [ ] **Step 6: Push the completed implementation to the existing public repository**

Use the exact public URL saved in Task 0, add it to `docs/reddit-access-request.md`, commit that one documentation change, and push `master` to the existing `origin`.

Expected: GitHub shows the same commit as local `master`, the repository contains no ignored artifacts, and its README clearly says live Reddit import requires approval.

- [ ] **Step 7: Submit the access request and stop before live access**

Paste the reviewed text from `docs/reddit-access-request.md` into Reddit's Data Access Request form, include the exact public repository URL, and submit once. Do not enable `REDDIT_SYNC_ENABLED`, create scheduled tasks, or attempt a live Data API request until Reddit supplies explicit approval and access information.

Expected: Reddit displays or emails a submission confirmation; the local site remains functional with live import disabled.

---

## Post-approval activation checkpoint

This checkpoint is intentionally not executable before Reddit approval.

After explicit approval arrives:

1. Confirm the approved authentication flow, scopes, rate limits, retention terms, and permitted historical endpoints match this plan. Revise the adapter first if Reddit grants narrower access.
2. Install Tesseract with Dutch and English language data and confirm `tesseract --list-langs` includes `nld` and `eng`.
3. Put credentials only in the untracked `.env`, set `REDDIT_SYNC_ENABLED=1`, and run one incremental page.
4. Inspect every result in the controlled trial for source link, category, amount, location, OCR, and privacy behavior.
5. Run one repeated page to prove idempotency and one recheck to prove removal handling.
6. Only after all acceptance checks pass, run the bounded backfill and then explicitly execute `scripts/install_reddit_tasks.ps1`.

No claim of live Reddit ingestion is complete until this checkpoint succeeds with evidence from the approved API.
