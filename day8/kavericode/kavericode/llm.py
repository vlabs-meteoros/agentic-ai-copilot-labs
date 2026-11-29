"""The chat model: the shared Azure OpenAI deployment, through LangChain's ChatOpenAI and the Azure OpenAI v1 API."""
from .config import azure_settings


def get_chat_model():
    """ChatOpenAI pointed at the Azure deployment from the labs' .env."""
    from langchain_openai import ChatOpenAI

    base_url, key, deployment = azure_settings()
    return ChatOpenAI(model=deployment, base_url=base_url, api_key=key, temperature=0, max_retries=3, timeout=120)
