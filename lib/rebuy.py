import logging
import re

from .http_client import HttpClient

log = logging.getLogger(__name__)

SCRIPT_URL = "https://cdn.rebuyengine.com/onsite/js/rebuy.js?shop=soylent-ca-prod.myshopify.com"
FEED_URL = "https://rebuyengine.com/api/v1/products/top_sellers?key={key}&limit=50"
REQUEST_BUDGET = 10

_api_key: str | None = None


def _read_api_key(client: HttpClient) -> str:
    match = re.search(r'"api_key"\s*:\s*"([^"]+)"', client.fetch(SCRIPT_URL, timeout=REQUEST_BUDGET).text)
    if not match:
        raise ValueError("no api_key in rebuy.js")
    return match.group(1)


def _fetch_feed(client: HttpClient) -> dict:
    global _api_key
    status = None
    for _ in range(2):
        if _api_key is None:
            _api_key = _read_api_key(client)
        resp = client.fetch(FEED_URL.format(key=_api_key), timeout=REQUEST_BUDGET)
        if resp.status_code == 200:
            return resp.json()
        status = resp.status_code
        _api_key = None
    raise ValueError(f"feed returned HTTP {status}")


def fetch_inventory(client: HttpClient) -> dict[int, int]:
    try:
        inventory = {
            int(variant["id"]): variant["inventory_quantity"]
            for product in _fetch_feed(client)["data"]
            for variant in product["variants"]
            if (variant.get("inventory_quantity") or 0) > 0
        }
    except Exception as e:
        log.warning(f"Rebuy inventory unavailable, counts left blank: {type(e).__name__}: {e}")
        return {}
    log.info(f"Rebuy feed has counts for {len(inventory)} variants")
    return inventory
