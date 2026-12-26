"""
Unit tests for datacache client layer.

Tests the high-level client interface, HTTP fetching,
rate limiting, and integration with storage.
"""

import asyncio
import tempfile
import unittest.mock
from pathlib import Path

import aiosqlite
import httpx  # respx type-checks its canned replies as httpx.Response, even under httpcore2
import httpx2
import meteorjson
import pytest
import pytest_asyncio
import respx

import nowplaying.datacache
import nowplaying.datacache.client
import nowplaying.utils.sqlite


@pytest_asyncio.fixture
async def temp_client(bootstrap):  # pylint: disable=unused-argument
    """Create temporary client instance"""
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        client = nowplaying.datacache.client.DataCacheClient(temp_path)
        await client.initialize()
        yield client
        await client.close()


@pytest.mark.asyncio
async def test_client_initialization(temp_client):  # pylint: disable=redefined-outer-name
    """Test client initializes properly"""
    assert temp_client._initialized is True  # pylint: disable=protected-access
    assert temp_client.storage is not None
    assert temp_client._session is not None  # pylint: disable=protected-access


@pytest.mark.asyncio
async def test_get_or_fetch_cache_hit(temp_client):  # pylint: disable=redefined-outer-name
    """Test cache hit returns cached data without HTTP request"""
    # Pre-populate cache
    test_url = "https://example.com/cached.jpg"
    test_data = b"cached_image_data"

    success = await temp_client.storage.store(
        url=test_url,
        identifier="test_artist",
        data_type="thumbnail",
        provider="test",
        data_value=test_data,
        ttl_seconds=3600,
    )
    # store() returns the stored entry, carrying its cachekey and detected mime_type
    assert success is not None and success.cachekey

    result = await temp_client.get_or_fetch(
        nowplaying.datacache.FetchRequest(
            url=test_url,
            identifier="test_artist",
            data_type="thumbnail",
            provider="test",
            ttl_seconds=3600,
            immediate=True,
        )
    )

    assert result is not None
    assert result.data == test_data


@pytest.mark.asyncio
async def test_get_or_fetch_immediate_false_queues_request(temp_client):  # pylint: disable=redefined-outer-name
    """Test immediate=False queues request instead of fetching"""
    test_url = "https://example.com/queue_test.jpg"

    result = await temp_client.get_or_fetch(
        nowplaying.datacache.FetchRequest(
            url=test_url,
            identifier="queue_artist",
            data_type="thumbnail",
            provider="test",
            ttl_seconds=3600,
            immediate=False,
        )
    )

    # Should return None (queued for later)
    assert result is None

    # Should have queued the request
    request = await temp_client.queue.get_next_request()
    assert request is not None
    assert request["request_key"] == "fetch_url"
    assert request["params"]["url"] == test_url


@pytest.mark.asyncio
async def test_get_random_image(temp_client):  # pylint: disable=redefined-outer-name
    """Test random image retrieval"""
    # Store multiple images
    urls = ["https://example.com/r1.jpg", "https://example.com/r2.jpg"]

    for i, url in enumerate(urls):
        await temp_client.storage.store(
            url=url,
            identifier="random_test_artist",
            data_type="thumbnail",
            provider="test",
            data_value=f"random_data_{i}".encode(),
            ttl_seconds=3600,
        )

    # Get random image
    result = await temp_client.get_random_image(
        identifier="random_test_artist",
        data_type="thumbnail",
    )

    assert result is not None
    assert result.data.startswith(b"random_data_")


@pytest.mark.asyncio
async def test_get_cache_keys_for_identifier(temp_client):  # pylint: disable=redefined-outer-name
    """Test retrieving cache keys for identifier/type"""
    # Store multiple images
    urls = ["https://example.com/all1.jpg", "https://example.com/all2.jpg"]

    for i, url in enumerate(urls):
        await temp_client.storage.store(
            url=url,
            identifier="all_test_artist",
            data_type="logo",
            provider="test",
            data_value=f"all_data_{i}".encode(),
            ttl_seconds=3600,
        )

    # Get cache keys
    cache_keys = await temp_client.get_cache_keys_for_identifier(
        identifier="all_test_artist",
        data_type="logo",
    )

    assert isinstance(cache_keys, list)
    assert len(cache_keys) == 2

    for cache_key in cache_keys:
        assert isinstance(cache_key, str)
        # Keys are now opaque UUIDs (36 chars: 8-4-4-4-12)
        assert len(cache_key) == 36
        assert cache_key.count("-") == 4


@pytest.mark.asyncio
async def test_get_or_fetch_queues_for_background(temp_client):  # pylint: disable=redefined-outer-name
    """get_or_fetch(immediate=False) queues the URL and returns None"""
    result = await temp_client.get_or_fetch(
        nowplaying.datacache.FetchRequest(
            url="https://example.com/queue.jpg",
            identifier="queue_artist",
            data_type="thumbnail",
            provider="test",
            ttl_seconds=3600,
            immediate=False,
            queue_priority=1,
        )
    )

    assert result is None  # queued for background processing

    # Verify request was queued
    request = await temp_client.queue.get_next_request()
    assert request is not None
    assert request["priority"] == 1
    assert request["params"]["url"] == "https://example.com/queue.jpg"


@pytest.mark.asyncio
async def test_fetch_and_store_json_response(temp_client):  # pylint: disable=redefined-outer-name
    """Test fetching and storing JSON response"""
    test_data = {"test": "data", "id": 123}

    with respx.mock(using="httpcore2") as mock_responses:
        mock_responses.get("https://api.example.com/test.json").mock(
            return_value=httpx.Response(
                200, json=test_data, headers={"content-type": "application/json"}
            )
        )

        result = await temp_client._fetch_and_store(  # pylint: disable=protected-access
            url="https://api.example.com/test.json",
            identifier="json_test",
            data_type="api_response",
            provider="test",
            timeout=30.0,
            retries=3,
            ttl_seconds=3600,
            metadata=None,
        )

        assert result is not None
        assert isinstance(result.data, bytes)
        assert meteorjson.loads(result.data) == test_data

        # Verify stored in cache
        cached = await temp_client.storage.retrieve_by_url("https://api.example.com/test.json")
        assert cached is not None


@pytest.mark.asyncio
async def test_fetch_and_store_binary_response(temp_client):  # pylint: disable=redefined-outer-name
    """Test fetching and storing binary response"""
    test_data = b"fake_jpeg_data"

    with respx.mock(using="httpcore2") as mock_responses:
        mock_responses.get("https://example.com/image.jpg").mock(
            return_value=httpx.Response(
                200, content=test_data, headers={"content-type": "image/jpeg"}
            )
        )

        result = await temp_client._fetch_and_store(  # pylint: disable=protected-access
            url="https://example.com/image.jpg",
            identifier="binary_test",
            data_type="image",
            provider="test",
            timeout=30.0,
            retries=3,
            ttl_seconds=3600,
            metadata=None,
        )

        assert result is not None
        assert result.data == test_data


@pytest.mark.asyncio
async def test_fetch_and_store_http_error(temp_client):  # pylint: disable=redefined-outer-name
    """Test handling HTTP error responses"""
    with respx.mock(using="httpcore2") as mock_responses:
        mock_responses.get("https://example.com/notfound.jpg").mock(
            return_value=httpx.Response(404)
        )

        result = await temp_client._fetch_and_store(  # pylint: disable=protected-access
            url="https://example.com/notfound.jpg",
            identifier="error_test",
            data_type="image",
            provider="test",
            timeout=30.0,
            retries=0,  # No retries for faster test
            ttl_seconds=3600,
            metadata=None,
        )

        assert result is None


@pytest.mark.asyncio
async def test_fetch_and_store_rate_limit_handling(temp_client):  # pylint: disable=redefined-outer-name
    """Test rate limit response handling"""
    with respx.mock(using="httpcore2") as mock_responses:
        mock_responses.get("https://example.com/ratelimited.jpg").mock(
            return_value=httpx.Response(429, headers={"Retry-After": "1"})
        )

        # Should handle rate limit gracefully (but we won't wait for retry in test)
        result = await temp_client._fetch_and_store(  # pylint: disable=protected-access
            url="https://example.com/ratelimited.jpg",
            identifier="rate_test",
            data_type="image",
            provider="test",
            timeout=30.0,
            retries=0,  # No retries to avoid waiting
            ttl_seconds=3600,
            metadata=None,
        )

        # Should fail due to rate limit with no retries
        assert result is None


@pytest.mark.asyncio
async def test_fetch_and_store_timeout_handling(temp_client):  # pylint: disable=redefined-outer-name
    """Test timeout handling with retries"""
    with respx.mock(using="httpcore2") as mock_responses:
        mock_responses.get("https://example.com/timeout.jpg").mock(
            side_effect=httpx2.ReadTimeout("timed out")
        )
        result = await temp_client._fetch_and_store(  # pylint: disable=protected-access
            url="https://example.com/timeout.jpg",
            identifier="timeout_test",
            data_type="image",
            provider="test",
            timeout=0.001,  # Very short timeout to trigger timeout quickly
            retries=1,  # One retry
            ttl_seconds=3600,
            metadata=None,
        )

        # Should fail after retries
        assert result is None


@pytest.mark.asyncio
async def test_process_queue_single_request(temp_client):  # pylint: disable=redefined-outer-name
    """Test processing single queued request"""
    url = "https://example.com/process.jpg"
    expected_data = b"processed_data"

    await temp_client.queue.queue_request(
        provider="test",
        request_key="fetch_url",
        params={
            "url": url,
            "identifier": "process_test",
            "data_type": "thumbnail",
            "timeout": 30.0,
            "retries": 3,
            "ttl_seconds": 3600,
            "metadata": None,
        },
        priority=2,
    )

    with respx.mock(using="httpcore2") as mock_responses:
        mock_responses.get(url).mock(
            return_value=httpx.Response(
                200, content=expected_data, headers={"content-type": "image/jpeg"}
            )
        )

        stats = await temp_client.process_queue()

    assert stats["processed"] == 1
    assert stats["succeeded"] == 1
    assert stats["failed"] == 0

    # Verify data was actually stored in the cache
    cached = await temp_client.storage.retrieve_by_url(url)
    assert cached is not None
    assert cached.data == expected_data


@pytest.mark.asyncio
async def test_process_queue_empty_queue(temp_client):  # pylint: disable=redefined-outer-name
    """Test processing empty queue"""
    stats = await temp_client.process_queue()

    assert stats["processed"] == 0
    assert stats["succeeded"] == 0
    assert stats["failed"] == 0


@pytest.mark.asyncio
async def test_process_queue_fetch_and_store_exception(  # pylint: disable=redefined-outer-name
    temp_client, monkeypatch
):
    """_fetch_and_store raising counts as failed and marks the DB row failed"""

    async def _boom(*args, **kwargs):
        raise RuntimeError("simulated fetch failure")

    monkeypatch.setattr(temp_client, "_fetch_and_store", _boom)

    await temp_client.queue.queue_request(
        provider="test",
        request_key="fetch_url",
        params={
            "url": "https://example.com/boom.jpg",
            "identifier": "boom_artist",
            "data_type": "thumbnail",
            "timeout": 30.0,
            "retries": 0,
            "ttl_seconds": 3600,
            "metadata": None,
        },
        priority=2,
    )

    stats = await temp_client.process_queue()

    assert stats["processed"] == 1
    assert stats["succeeded"] == 0
    assert stats["failed"] == 1

    async def _check_status() -> aiosqlite.Row | None:
        async with aiosqlite.connect(str(temp_client.storage.database_path), timeout=30.0) as conn:
            conn.row_factory = aiosqlite.Row
            async with conn.execute(
                "SELECT status FROM pending_requests WHERE provider = 'test'"
            ) as cursor:
                return await cursor.fetchone()

    row = await nowplaying.utils.sqlite.retry_sqlite_operation_async(_check_status)
    assert row is not None
    assert row["status"] == "failed"


@pytest.mark.asyncio
async def test_process_queue_unknown_request_key(temp_client):  # pylint: disable=redefined-outer-name
    """Test processing request with unknown request key"""
    # Queue request with unknown key
    await temp_client.queue.queue_request(
        provider="test",
        request_key="unknown_operation",
        params={"test": "data"},
        priority=1,
    )

    stats = await temp_client.process_queue()

    assert stats["processed"] == 1
    assert stats["succeeded"] == 0
    assert stats["failed"] == 1


def test_get_client_singleton():
    """Test client singleton behavior"""
    # Should return same instance
    client1 = nowplaying.datacache.client.get_client()
    client2 = nowplaying.datacache.client.get_client()

    assert client1 is client2


# ---------------------------------------------------------------------------
# HTTP error behaviour tests
# (Ported concept from imagecache: verify how 4xx/5xx responses are handled.)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_4xx_not_stored_in_cache(temp_client):  # pylint: disable=redefined-outer-name
    """404 returns None and nothing is written to the cache"""
    url = "https://example.com/gone.jpg"

    with respx.mock(using="httpcore2") as mock_responses:
        mock_responses.get(url).mock(return_value=httpx.Response(404))

        result = await temp_client._fetch_and_store(  # pylint: disable=protected-access
            url=url,
            identifier="gone_artist",
            data_type="thumbnail",
            provider="test",
            timeout=30.0,
            retries=0,
            ttl_seconds=3600,
            metadata=None,
        )

    assert result is None
    # Nothing should have been written
    cached = await temp_client.storage.retrieve_by_url(url)
    assert cached is None


@pytest.mark.asyncio
async def test_404_is_not_retried(temp_client):  # pylint: disable=redefined-outer-name
    """404 is terminal — the server is called exactly once even when retries>0"""
    url = "https://example.com/gone_retry.jpg"
    call_count = 0

    def _count(request):  # pylint: disable=unused-argument
        nonlocal call_count
        call_count += 1
        return httpx.Response(404)

    with respx.mock(using="httpcore2") as mock_responses:
        mock_responses.get(url).mock(side_effect=_count)

        result = await temp_client._fetch_and_store(  # pylint: disable=protected-access
            url=url,
            identifier="gone_retry_artist",
            data_type="thumbnail",
            provider="test",
            timeout=30.0,
            retries=3,
            ttl_seconds=3600,
            metadata=None,
        )

    assert result is None
    assert call_count == 1, "404 must not consume retry budget"


@pytest.mark.asyncio
async def test_5xx_retry_then_success_stores_item(temp_client):  # pylint: disable=redefined-outer-name
    """503 on first attempt then 200 on retry — item ends up in the cache"""
    url = "https://example.com/flaky.jpg"
    good_data = b"finally_succeeded"

    attempts = 0

    def _seq(request):  # pylint: disable=unused-argument
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503)
        return httpx.Response(200, content=good_data, headers={"content-type": "image/jpeg"})

    with respx.mock(using="httpcore2") as mock_responses:
        mock_responses.get(url).mock(side_effect=_seq)

        result = await temp_client._fetch_and_store(  # pylint: disable=protected-access
            url=url,
            identifier="flaky_artist",
            data_type="thumbnail",
            provider="test",
            timeout=30.0,
            retries=1,
            ttl_seconds=3600,
            metadata=None,
        )

    assert result is not None
    assert result.data == good_data
    assert attempts == 2

    cached = await temp_client.storage.retrieve_by_url(url)
    assert cached is not None
    assert cached.data == good_data


@pytest.mark.asyncio
async def test_process_queue_all_failed_drains_queue(temp_client):  # pylint: disable=redefined-outer-name
    """process_queue drains the queue even when every fetch fails"""
    urls = [
        "https://example.com/fail1.jpg",
        "https://example.com/fail2.jpg",
        "https://example.com/fail3.jpg",
    ]
    for url in urls:
        await temp_client.queue.queue_request(
            provider="test",
            request_key="fetch_url",
            params={
                "url": url,
                "identifier": "fail_artist",
                "data_type": "thumbnail",
                "timeout": 30.0,
                "retries": 0,
                "ttl_seconds": 3600,
                "metadata": None,
            },
            priority=2,
        )

    with respx.mock(using="httpcore2") as mock_responses:
        for url in urls:
            mock_responses.get(url).mock(return_value=httpx.Response(503))

        stats = await temp_client.process_queue()

    assert stats["processed"] == 3
    assert stats["failed"] == 3
    assert stats["succeeded"] == 0

    # Queue should be empty — all items were marked failed
    next_request = await temp_client.queue.get_next_request()
    assert next_request is None


@pytest.mark.asyncio
async def test_rate_limiter_integration(temp_client):  # pylint: disable=redefined-outer-name
    """Test rate limiter is applied during fetch"""
    # Get rate limiter for test provider
    rate_limiter = temp_client.rate_limiters.get_limiter("test")

    tokens_before = rate_limiter.available_tokens()
    assert tokens_before > 0

    with respx.mock(using="httpcore2") as mock_responses:
        mock_responses.get("https://example.com/ratelimit_test.txt").mock(
            return_value=httpx.Response(
                200, text="test data", headers={"content-type": "text/plain"}
            )
        )

        # Fetch should apply rate limiting
        result = await temp_client._fetch_and_store(  # pylint: disable=protected-access
            url="https://example.com/ratelimit_test.txt",
            identifier="rate_test",
            data_type="text",
            provider="test",
            timeout=30.0,
            retries=3,
            ttl_seconds=3600,
            metadata=None,
        )

        assert result is not None
        # Rate limiter must have been acquired: tokens_before - tokens_after >= 1
        # (tokens may have partially refilled on slow runners, so check net consumption)
        assert tokens_before - rate_limiter.tokens >= 1.0


@pytest.mark.asyncio
async def test_negative_ttl_caches_404_and_suppresses_retry(
    temp_client,  # pylint: disable=redefined-outer-name
):
    """cached_fetch with negative_ttl stores a 404 sentinel and suppresses the second call."""
    call_count = 0

    async def fetch_once():
        nonlocal call_count
        call_count += 1
        return {}  # falsy-but-not-None = "not found" from the upstream API

    with unittest.mock.patch("nowplaying.datacache.get_client", return_value=temp_client):
        result1 = await nowplaying.datacache.cached_fetch(
            provider="testprovider",
            artist_name="WNP Mock Artist",
            endpoint="search",
            fetch_func=fetch_once,
            negative_ttl=300,
            ttl_seconds=3600,
        )
        assert result1 == {}
        assert call_count == 1, "fetch_func must be called on first (cache miss)"

        result2 = await nowplaying.datacache.cached_fetch(
            provider="testprovider",
            artist_name="WNP Mock Artist",
            endpoint="search",
            fetch_func=fetch_once,
            negative_ttl=300,
            ttl_seconds=3600,
        )
        assert result2 is None, "negative cache hit should suppress retry and return None"
        assert call_count == 1, "fetch_func must NOT be called again on negative cache hit"


@pytest.mark.asyncio
async def test_fetch_rebuilds_a_session_that_went_away(temp_client):  # pylint: disable=redefined-outer-name
    """A session dropped mid-flight must be rebuilt, not retried against.

    reset_client() nulls a live session during test teardown, so a fetch already
    past the guard in _fetch_and_store can find it gone. Retrying an
    AttributeError spends the backoff on something waiting cannot fix, and the
    rate limit token for the request is already gone: the bucket has no release.
    """
    test_data = {"recovered": True}

    with respx.mock(using="httpcore2") as mock_responses:
        mock_responses.get("https://api.example.com/dropped.json").mock(
            return_value=httpx.Response(
                200, json=test_data, headers={"content-type": "application/json"}
            )
        )

        temp_client._session = None  # pylint: disable=protected-access
        temp_client._initialized = False  # pylint: disable=protected-access

        result = await temp_client._fetch_with_retry(  # pylint: disable=protected-access
            url="https://api.example.com/dropped.json",
            provider="test",
            timeout=30.0,
            retries=0,  # no retry budget, so recovery cannot come from a second attempt
            headers=None,
            rate_limiter=temp_client.rate_limiters.get_limiter("test"),
        )

        assert result.ok, "a dropped session should be rebuilt on the first attempt"
        assert meteorjson.loads(result.data) == test_data


@pytest.mark.asyncio
async def test_fetch_gives_up_when_the_session_cannot_be_rebuilt(temp_client):  # pylint: disable=redefined-outer-name
    """With no session obtainable, stop rather than burn the retry budget."""
    with unittest.mock.patch.object(temp_client, "_ensure_session", return_value=None) as ensure:
        result = await temp_client._fetch_with_retry(  # pylint: disable=protected-access
            url="https://api.example.com/never.json",
            provider="test",
            timeout=30.0,
            retries=3,
            headers=None,
            rate_limiter=temp_client.rate_limiters.get_limiter("test"),
        )

    assert not result.ok
    assert result.terminal, "must be terminal so callers do not treat it as retryable"
    assert ensure.await_count == 1, "one look, not one per retry"


@pytest.mark.asyncio
async def test_fetch_survives_a_failed_session_rebuild(temp_client):  # pylint: disable=redefined-outer-name
    """A rebuild that itself fails must not raise out of the fetch.

    _ensure_session() runs outside the retry loop's try, so an exception from
    initialize() would escape _fetch_with_retry and reach the artist extras
    plugins, which have to degrade rather than raise during a set.
    """
    temp_client._session = None  # pylint: disable=protected-access
    temp_client._initialized = False  # pylint: disable=protected-access

    with unittest.mock.patch.object(
        temp_client, "initialize", side_effect=RuntimeError("no ssl context for you")
    ):
        result = await temp_client._fetch_with_retry(  # pylint: disable=protected-access
            url="https://api.example.com/broken.json",
            provider="test",
            timeout=30.0,
            retries=3,
            headers=None,
            rate_limiter=temp_client.rate_limiters.get_limiter("test"),
        )

    assert not result.ok
    assert result.terminal, "a failed rebuild is not worth retrying"


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [200, 404])
async def test_cache_url_keys_the_entry_instead_of_url(
    temp_client: nowplaying.datacache.client.DataCacheClient,  # pylint: disable=redefined-outer-name
    status: int,
) -> None:
    """the fetch goes to url, but both hits and negative hits are keyed by cache_url"""
    fetch_url = "https://example.com/json/secretkey/search.php?s=x"
    cache_url = "https://example.com/json/search.php?s=x"
    request = nowplaying.datacache.FetchRequest(
        url=fetch_url,
        cache_url=cache_url,
        identifier="wnpmockartist",
        data_type="api_response",
        provider="test",
        ttl_seconds=3600,
        negative_ttl=300,
        retries=0,
    )

    with respx.mock(using="httpcore2") as mock_responses:
        route = mock_responses.get(fetch_url).mock(
            return_value=httpx.Response(status, json={"ok": True})
        )
        await temp_client.get_or_fetch(request)
        await temp_client.get_or_fetch(request)
        assert route.call_count == 1

    assert await temp_client.storage.retrieve_by_url(fetch_url) is None
    stored = await temp_client.storage.retrieve_by_url(cache_url)
    assert stored is not None
    assert stored.status_code == status


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("cache_url", "immediate", "mutate"),
    [
        ("", True, False),
        ("https://example.com/json/a", False, False),
        ("https://example.com/json/a", True, True),
    ],
    ids=["empty-cache-url", "queued", "queued-after-construction"],
)
async def test_cache_url_refused_where_the_secret_would_persist(  # pylint: disable=redefined-outer-name
    temp_client: nowplaying.datacache.client.DataCacheClient,
    cache_url: str,
    immediate: bool,
    mutate: bool,
) -> None:
    """an empty cache_url, or one on a queued request, must neither fetch, store nor queue"""
    fetch_url = "https://example.com/json/secretkey/a"
    request = nowplaying.datacache.FetchRequest(
        url=fetch_url,
        cache_url=cache_url,
        identifier="wnpmockartist",
        data_type="api_response",
        provider="test",
        ttl_seconds=3600,
        immediate=immediate,
    )
    if mutate:
        request.immediate = False

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_responses:
        route = mock_responses.get(fetch_url).mock(return_value=httpx.Response(200, json={}))
        assert await temp_client.get_or_fetch(request) is None
        assert route.call_count == 0

    assert await temp_client.queue.get_next_request() is None
    assert await temp_client.storage.retrieve_by_url(fetch_url) is None


@pytest.mark.asyncio
async def test_cache_url_hit_reports_the_submitted_url(
    temp_client: nowplaying.datacache.client.DataCacheClient,  # pylint: disable=redefined-outer-name
) -> None:
    """on_complete is told the url the caller submitted, not the cache key"""
    fetch_url = "https://example.com/json/secretkey/a"
    cache_url = "https://example.com/json/a"
    await temp_client.storage.store(
        url=cache_url,
        identifier="wnpmockartist",
        data_type="api_response",
        provider="test",
        data_value=b"{}",
        ttl_seconds=3600,
    )
    seen: list[str] = []

    async def on_complete(url: str, _entry: nowplaying.datacache.CachedEntry | None) -> None:
        seen.append(url)

    result = await temp_client.get_or_fetch(
        nowplaying.datacache.FetchRequest(
            url=fetch_url,
            cache_url=cache_url,
            identifier="wnpmockartist",
            data_type="api_response",
            provider="test",
            ttl_seconds=3600,
            on_complete=on_complete,
        )
    )
    await asyncio.sleep(0)

    assert result is not None
    assert seen == [fetch_url]
