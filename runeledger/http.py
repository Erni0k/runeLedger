import json
import urllib.request

USER_AGENT = "runeLedger/0.2"


def get_json(url: str, headers: dict[str, str] | None = None) -> dict:
    return _request(urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})}))


def post_json(url: str, body: dict, headers: dict[str, str] | None = None) -> dict | list:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"User-Agent": USER_AGENT, "Content-Type": "application/json", **(headers or {})},
        method="POST",
    )
    return _request(request)


def _request(request: urllib.request.Request):
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)
