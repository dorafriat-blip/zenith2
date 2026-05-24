import os


class Settings:
    auth_service_url: str = os.environ.get("AUTH_SERVICE_URL", "http://auth-service:8002")
    core_service_url: str = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")
    graph_service_url: str = os.environ.get("GRAPH_SERVICE_URL", "http://graph-service:8004")
    metrics_service_url: str = os.environ.get("METRICS_SERVICE_URL", "http://metrics-service:8005")
    terminal_service_url: str = os.environ.get("TERMINAL_SERVICE_URL", "http://terminal-service:8006")
    orchestration_service_url: str = os.environ.get("ORCHESTRATION_SERVICE_URL", "http://orchestration-service:8007")
    upgrade_service_url: str = os.environ.get("UPGRADE_SERVICE_URL", "http://upgrade-service:8008")
    vault_service_url: str = os.environ.get("VAULT_SERVICE_URL", "http://vault-service:8003")
    dr_service_url: str = os.environ.get("DR_SERVICE_URL", "http://dr-service:8009")
    jwt_secret: str = os.environ.get("JWT_SECRET", "")
    jwt_algorithm: str = os.environ.get("JWT_ALGORITHM", "HS256")


settings = Settings()
