
import json
import numpy as np
import onnxruntime as ort
from PIL import Image

from config import MODEL_DIR
from vision.model_config import load_model_config
from domain.prediction import Prediction


class Classifier:

    def __init__(self, model_name):

        self.config = load_model_config(model_name)

        model = MODEL_DIR / model_name / self.config["classifier"]["model"]
        labels = MODEL_DIR / model_name / self.config["classifier"]["labels"]

        locations_path = (
            MODEL_DIR
            / model_name
            / "classifier"
            / "species_locations.json"
        )

        with open(locations_path, "r", encoding="utf-8") as f:
            self.species_locations = json.load(f)

        self.session = ort.InferenceSession(str(model))

        with open(labels, "r", encoding="utf-8") as f:
            self.labels = [line.strip() for line in f]

        self.mean = np.array(
            self.config["classifier"].get(
                "mean", [0.5, 0.5, 0.5]
            ),
            dtype=np.float32
        )

        self.std = np.array(
            self.config["classifier"].get(
                "std", [0.5, 0.5, 0.5]
            ),
            dtype=np.float32
        )

    def classify(self, image, location=None, world=None):

        # OpenCV BGR -> RGB
        image = image[:, :, ::-1]

        img = Image.fromarray(image)

        input_size = self.config["classifier"]["size"]

        # Birder preprocessing: Resize + Bicubic
        img = img.resize(
            (input_size, input_size),
            Image.Resampling.BICUBIC
        )

        # RGB naar float32 [0, 1]
        x = np.asarray(img).astype(np.float32) / 255.0

        # Model-specifieke normalisatie
        x = (x - self.mean) / self.std

        # HWC -> CHW -> NCHW
        x = np.transpose(x, (2, 0, 1))
        x = np.expand_dims(x, axis=0)

        outputs = self.session.run(
            None,
            {"input": x}
        )

        logits = outputs[0][0]

        exp = np.exp(logits - np.max(logits))
        probs = exp / np.sum(exp)

        # Locatiegebonden scorecorrectie
        weights = np.ones(len(self.labels), dtype=np.float32)

        world_key = (world or "").lower()

        for idx, species in enumerate(self.labels):
            settings = self.species_locations.get(species, {})
            weights[idx] = settings.get(world_key, 1.0)

        adjusted_probs = probs * weights
        adjusted_probs /= np.sum(adjusted_probs)

        indices = np.argsort(adjusted_probs)[::-1][:5]

        predictions = []

        for rank, idx in enumerate(indices, start=1):
            predictions.append(
                Prediction(
                    species=self.labels[idx],
                    score=round(
                        float(adjusted_probs[idx]) * 100,
                        1
                    ),
                    rank=rank
                )
            )

        return predictions
