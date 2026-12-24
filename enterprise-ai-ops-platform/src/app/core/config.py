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
    llm_api_key: str = ""
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    llm_model: str = "gemini-3.5-flash-lite"
    agent_rate_limit: int = 20

settings = Settings()