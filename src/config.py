import os
from dataclasses import dataclass
from dotenv import load_dotenv

try:
    import streamlit as st
except Exception:  # pragma: no cover
    st = None

load_dotenv()


def get_secret(name: str, default: str = "") -> str:
    if st is not None:
        try:
            val = st.secrets.get(name, None)
            if val:
                return str(val)
        except Exception:
            pass
    return os.getenv(name, default)


@dataclass
class AppConfig:
    hf_token: str = get_secret("HF_TOKEN")
    dart_api_key: str = get_secret("DART_API_KEY")
    hf_router_url: str = get_secret("HF_ROUTER_URL", "https://router.huggingface.co/v1")
    hf_model_31b: str = get_secret("HF_MODEL_31B", "google/gemma-4-31B-it:deepinfra")
    hf_model_26b: str = get_secret("HF_MODEL_26B", "google/gemma-4-26B-A4B-it:deepinfra")
