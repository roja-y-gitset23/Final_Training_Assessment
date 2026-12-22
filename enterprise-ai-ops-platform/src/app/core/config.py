from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    jwt_secret: str
    redis_url: str
    mongo_url: str
    qdrant_url: str
    webhook_secret: str
    oauth_client_id: str
    oauth_client_secret: str
    mock_url: str
    mock_public_url: str
    app_public_url: str
    upload_dir: str


settings = Settings()