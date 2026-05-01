from __future__ import annotations

from langchain_groq import ChatGroq

from app.core.config import get_settings


def get_llm(model: str | None = None, temperature: float | None = None) -> ChatGroq:
    settings = get_settings()
    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY is missing. Set it in your environment before starting the API.")
    chosen_model = model or settings.groq_primary_model
    chosen_temperature = settings.groq_temperature if temperature is None else temperature
    return ChatGroq(
        model=chosen_model,
        api_key=settings.groq_api_key,
        temperature=chosen_temperature,
    )


def get_primary_llm() -> ChatGroq:
    settings = get_settings()
    return get_llm(model=settings.groq_primary_model, temperature=settings.groq_temperature)


def get_context_llm() -> ChatGroq:
    settings = get_settings()
    return get_llm(model=settings.groq_context_model, temperature=0.1)
