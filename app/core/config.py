from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "InvisionU Admissions Helper API"
    api_v1_prefix: str = "/api"
    database_url: str = "postgresql+psycopg://postgres:postgres@postgres:5432/invisionu"
    jwt_secret_key: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    s3_endpoint_url: str = "http://minio:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_region: str = "us-east-1"
    s3_bucket_name: str = "invisionu-applications"
    s3_use_ssl: bool = False
    s3_public_endpoint_url: str = "http://192.168.1.105:9000"
    s3_download_url_expire_seconds: int = 300
    max_document_upload_bytes: int = 10 * 1024 * 1024
    max_video_upload_bytes: int = 250 * 1024 * 1024
    ffmpeg_binary: str = "ffmpeg"
    extracted_audio_sample_rate_hz: int = 16000
    extracted_audio_channels: int = 1
    audio_extraction_worker_poll_seconds: int = 5
    audio_extraction_processing_timeout_minutes: int = 30
    audio_extraction_max_attempts: int = 3
    drive_evaluator_base_url: str = "http://192.168.1.101:8000/"
    drive_evaluation_request_timeout_seconds: int = 180
    drive_evaluation_processing_timeout_minutes: int = 30
    drive_evaluation_max_attempts: int = 3
    drive_score_base_url: str = "http://192.168.1.100:8082"
    drive_score_request_timeout_seconds: int = 180
    drive_score_worker_poll_seconds: int = 5
    drive_score_processing_timeout_minutes: int = 30
    drive_score_max_attempts: int = 3
    whisper_model_size: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_beam_size: int = 5
    whisper_vad_filter: bool = True
    whisper_condition_on_previous_text: bool = False
    whisper_cpu_threads: int = 0
    whisper_model_cache_dir: str = "/cache/faster-whisper"
    resend_api_key: str = ""
    email_from: str = "onboarding@resend.dev"
    frontend_base_url: str = "http://localhost:3000"
    cors_allow_origins: list[str] = ["*"]
    cors_allow_methods: list[str] = ["*"]
    cors_allow_headers: list[str] = ["*"]
    cors_allow_credentials: bool = False
    case_duration_minutes: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="",
        case_sensitive=False,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
