import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Settings:
    PLIVO_AUTH_ID: str = os.getenv("PLIVO_AUTH_ID", "")
    PLIVO_AUTH_TOKEN: str = os.getenv("PLIVO_AUTH_TOKEN", "")
    PLIVO_FROM_NUMBER: str = os.getenv("PLIVO_FROM_NUMBER", "")
    TO_NUMBER: str = os.getenv("TO_NUMBER", "")
    NGROK_BASE_URL: str = os.getenv("NGROK_BASE_URL", "").rstrip("/")
    OTP_CODE: str = os.getenv("OTP_CODE", "1503")
    ASSOCIATE_NUMBER: str = os.getenv("ASSOCIATE_NUMBER", "02264236412")
    AUDIO_URL: str = os.getenv(
        "AUDIO_URL", "https://s3.amazonaws.com/plivocloud/music.mp3"
    )


settings = Settings()
