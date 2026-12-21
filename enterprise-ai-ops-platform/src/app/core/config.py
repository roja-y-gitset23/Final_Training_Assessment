from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    jwt_secret: str
    redis_url: str
    mongo_url: str
    qdrant_url: str


settings = Settings()