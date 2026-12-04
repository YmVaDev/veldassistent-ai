
import json

from config import MODEL_DIR
from engine.model import AIModel


def load_models(model_ids=None):

    models = []

    for folder in MODEL_DIR.iterdir():

        if not folder.is_dir():
            continue

        config_path = folder / "config.json"

        if not config_path.exists():
            continue

        with open(config_path, encoding="utf-8") as f:
            config = json.load(f)

        model_id = config.get("id", folder.name)

        if model_ids is not None and model_id not in model_ids:
            continue

        models.append(
            AIModel(folder.name)
        )

    return models
