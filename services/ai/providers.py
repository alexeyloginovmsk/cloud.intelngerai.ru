"""Server-managed providers. Never accept arbitrary URLs or secrets from requests."""
from flask import current_app
from services.ai.gateway import LocalAI

def providers():
    config = current_app.config
    result = {}
    if config["AI_MODE"] in ("local", "both"):
        result["local"] = {"label": "Локальная модель", "url": config["AI_BASE_URL"],
                           "models": [config["AI_MODEL"]], "key": None}
    if config["AI_MODE"] in ("remote", "both") and config.get("AI_REMOTE_API_KEY") and config.get("AI_REMOTE_BASE_URL"):
        models = [m.strip() for m in config.get("AI_REMOTE_MODELS", "").split(",") if m.strip()]
        if models:
            result["remote"] = {"label": "Внешний провайдер", "url": config["AI_REMOTE_BASE_URL"],
                                "models": models, "key": config["AI_REMOTE_API_KEY"]}
    return result

def public_providers():
    return [{"id": name, "label": p["label"], "models": p["models"]}
            for name, p in providers().items()]

def select_gateway(provider=None, model=None):
    choices = providers()
    p = choices.get(provider or next(iter(choices), None))
    if not p or (model and model not in p["models"]):
        raise ValueError("Недоступный провайдер или модель.")
    args = (p["url"], model or p["models"][0], current_app.config["AI_TIMEOUT"])
    return LocalAI(*args, api_key=p["key"]) if p["key"] else LocalAI(*args)
