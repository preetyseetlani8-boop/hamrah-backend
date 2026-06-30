from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    use_sqlite: bool = False
    sqlite_path: str = "hamrah_test.db"

    database_url: str = "postgresql+psycopg2://username:password@localhost:5432/hamrah_db"
    database_hostname: str = "localhost"
    database_port: int = 5432
    database_password: str = "postgres"
    database_name: str = "hamrah_db"
    database_username: str = "postgres"
    secret_key: str
    algorithm: str
    access_token_expire_minutes: int

    # Email settings (can be accessed as email_host, email_user, etc.)
    email_host: str
    email_port: int
    email_user: str
    email_pass: str

    # Agora
    agora_app_id: str
    agora_app_certificate: str

    # SOS
    sos_police_number: str
    sos_hamrah_support_number: str
    sos_campus_security_number: str

    # AI / LLM (for AI-based ride recommendations)
    # Supports OpenAI-compatible APIs. Set provider to "openai", "gemini", or "groq"
    ai_provider: str = "openai"  # "openai" | "gemini" | "groq"
    ai_api_key: str = ""         # API key for the chosen provider
    ai_model: str = "gpt-4o-mini"  # default model (use "gemini-1.5-flash" for Gemini, "llama-3.1-70b-versatile" for Groq)
    ai_enabled: bool = False     # Set True to enable AI-based recommendations
    ai_recommendation_hour: int = 22  # 10 PM in 24-hour format
    ai_recommendation_minute: int = 0

    class Config:
        env_file = ".env"
        case_sensitive = False

settings = Settings()
