from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    use_sqlite: bool = False
    sqlite_path: str = "hamrah_test.db"

    database_url: str = "postgresql+psycopg2://postgres:sunesara107@localhost:5432/fyp"
    database_hostname: str = "localhost"
    database_port: int = 5432
    database_password: str = "sunesara107"
    database_name: str = "fyp"
    database_username: str = "postgres"
    secret_key: str
    algorithm: str
    access_token_expire_minutes: int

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

    ai_provider: str = "openai"  
    ai_api_key: str = ""        
    ai_model: str = "gpt-4o-mini"  
    ai_enabled: bool = False     
    ai_recommendation_hour: int = 22 
    ai_recommendation_minute: int = 0

    class Config:
        env_file = ".env"
        case_sensitive = False

settings = Settings()
