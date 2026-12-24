import os
import json

AI_LOG_PATH = "data/ai_cache.json"

def load_ai_cache():
    if not os.path.exists(AI_LOG_PATH):
        return {}
    with open(AI_LOG_PATH, "r", encoding="utf-8") as file:
        try:
            return json.load(file)
        except json.JSONDecodeError:
            return {}

def save_ai_cache(cache_data):
    os.makedirs(os.path.dirname(AI_LOG_PATH), exist_ok=True)
    with open(AI_LOG_PATH, "w", encoding="utf-8") as file:
        json.dump(cache_data, file, indent=2, ensure_ascii=False)

def get_cached_response(prompt):
    cache = load_ai_cache()
    return cache.get(prompt)

def add_to_cache(prompt, response):
    cache = load_ai_cache()
    cache[prompt] = response
    save_ai_cache(cache)
