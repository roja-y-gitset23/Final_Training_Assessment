import requests
from redis import Redis
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from app.core.config import settings


class ApiClient:
    def __init__(self, tenant_id: int, grant: str):
        self.grant = grant
        self.key = f"oauth:{tenant_id}:{grant}"
        self.redis = Redis.from_url(settings.redis_url, decode_responses=True)
        retry = Retry(total=4, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
        self.http = requests.Session()
        self.http.mount("http://", HTTPAdapter(max_retries=retry))
        self.http.mount("https://", HTTPAdapter(max_retries=retry))

    def fetch_token(self, data: dict) -> str:
        auth = {
            "client_id": settings.oauth_client_id,
            "client_secret": settings.oauth_client_secret,
        }
        response = self.http.post(f"{settings.mock_url}/oauth/token", data=data | auth, timeout=10)
        response.raise_for_status()
        token = response.json()
        self.redis.hset(self.key, mapping=token)
        return token["access_token"]

    def refresh(self) -> str:
        if self.grant == "client_credentials":
            return self.fetch_token({"grant_type": "client_credentials"})
        refresh_token = self.redis.hget(self.key, "refresh_token")
        if not refresh_token:
            raise RuntimeError("CRM not connected. Call /connectors/oauth/login first")
        return self.fetch_token({"grant_type": "refresh_token", "refresh_token": refresh_token})

    def get(self, path: str, **params) -> dict:
        token = self.redis.hget(self.key, "access_token") or self.refresh()
        for attempt in (1, 2):
            response = self.http.get(
                f"{settings.mock_url}{path}",
                params=params,
                headers={"Authorization": f"Bearer {token}"},
                timeout=10,
            )
            if response.status_code != 401 or attempt == 2:
                break
            token = self.refresh()
        response.raise_for_status()
        return response.json()

    def post(self, path: str, body: dict, key: str) -> dict:
        token = self.redis.hget(self.key, "access_token") or self.refresh()
        for attempt in (1, 2):
            response = self.http.post(
            f"{settings.mock_url}{path}",
            json=body,
            headers={"Authorization": f"Bearer {token}", "Idempotency-Key": key},
            timeout=10,
        )
            if response.status_code != 401 or attempt == 2:
                break
        token = self.refresh()
        response.raise_for_status()
        return response.json()