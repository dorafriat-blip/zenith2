import os


class Settings:
    database_url: str = os.environ["DATABASE_URL"]
    redis_url: str = os.environ.get("REDIS_URL", "redis://redis:6379/1")
    nats_url: str = os.environ.get("NATS_URL", "nats://nats:4222")
    nats_password: str | None = os.environ.get("NATS_PASSWORD")
    auth_service_url: str = os.environ.get("AUTH_SERVICE_URL", "http://auth-service:8002")
    vault_service_url: str = os.environ.get("VAULT_SERVICE_URL", "http://vault-service:8003")
    graph_service_url: str = os.environ.get("GRAPH_SERVICE_URL", "http://graph-service:8004")
    port: int = int(os.environ.get("PORT", "8001"))


settings = Settings()
