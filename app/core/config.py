from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Course Service"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./course_db.sqlite3"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    teacher_service_url: str = "http://localhost:8001"
    teacher_service_timeout: float = 3.0
    kafka_enabled: bool = False
    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_topic: str = "grading.events"
    kafka_group_id: str = "course-service"
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    kafka_dlt_topic: str = "grading.events.dlt"
    eureka_enabled: bool = False
    eureka_server_url: str = "https://campus-eureka-server.onrender.com/eureka"
    eureka_app_name: str = "COURSE-SERVICE"
    eureka_instance_host: str = "course-service-kr4e.onrender.com"
    eureka_instance_port: int = 443
    eureka_secure_port: bool = True


settings = Settings()
