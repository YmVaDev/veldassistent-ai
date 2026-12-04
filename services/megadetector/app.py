
import io
import sys
import torch

from pathlib import Path
from PIL import Image
from fastapi import FastAPI, UploadFile, File, HTTPException
from torchvision.ops import nms
from torchvision import transforms as T

# =========================================================
# Paths
# =========================================================

BASE_DIR = Path("/opt/veldassistent-ai")

PACKAGE_ROOT = (
    BASE_DIR
    / ".venv-megadetector/lib/python3.14/site-packages/"
    "PytorchWildlife/models/detection/rtdetr_apache/"
    "rtdetrv2_pytorch"
)

WEIGHTS = (
    BASE_DIR
    / "models/megadetector_v6/MDV6-apa-rtdetr-e.pth"
)

CONFIG = (
    PACKAGE_ROOT
    / "configs/rtdetrv2/"
    "rtdetrv2_r101vd_6x_megadetector.yml"
)

sys.path.insert(0, str(PACKAGE_ROOT))

from src.core import YAMLConfig
import src


# =========================================================
# Settings
# =========================================================

CONFIDENCE_THRESHOLD = 0.15
NMS_THRESHOLD = 0.30
IOS_THRESHOLD = 0.80

DEVICE = torch.device("cpu")

transform = T.Compose([
    T.Resize((640, 640)),
    T.ToTensor()
])


# =========================================================
# MegaDetector
# =========================================================

class MegaDetectorService:

    def __init__(self):

        print("MegaDetector V6 laden...")

        cfg = YAMLConfig(
            str(CONFIG),
            resume=str(WEIGHTS)
        )

        checkpoint = torch.load(
            WEIGHTS,
            map_location=DEVICE,
            weights_only=False
        )

        state = checkpoint["ema"]["module"]

        cfg.model.load_state_dict(state)

        self.model = cfg.model.deploy()
        self.postprocessor = cfg.postprocessor.deploy()

        self.model.eval()

        print("MegaDetector V6 geladen!")

    def inference(self, image):

        width, height = image.size

        tensor = transform(image).unsqueeze(0)

        sizes = torch.tensor([
            [width, height]
        ])

        with torch.no_grad():

            outputs = self.model(tensor)

            labels, boxes, scores = (
                self.postprocessor(
                    outputs,
                    sizes
                )
            )

        mask = (
            (labels[0] == 0)
            & (scores[0] >= CONFIDENCE_THRESHOLD)
        )

        boxes = boxes[0][mask]
        scores = scores[0][mask]

        if len(boxes) == 0:
            return []

        keep = nms(
            boxes,
            scores,
            NMS_THRESHOLD
        ).tolist()

        accepted = []
        detections = []

        for index in keep:

            box = boxes[index].tolist()
            score = float(scores[index])

            duplicate = False

            for existing in accepted:

                overlap = self.ios(
                    box,
                    existing["box"]
                )

                if overlap >= IOS_THRESHOLD:
                    duplicate = True
                    break

            if duplicate:
                continue

            accepted.append({
                "box": box
            })

            x1, y1, x2, y2 = box

            detections.append({
                "box": [
                    int(round(x1)),
                    int(round(y1)),
                    int(round(x2)),
                    int(round(y2))
                ],
                "score": round(score, 4)
            })

        return detections

    @staticmethod
    def ios(a, b):

        x1 = max(a[0], b[0])
        y1 = max(a[1], b[1])

        x2 = min(a[2], b[2])
        y2 = min(a[3], b[3])

        intersection = (
            max(0, x2-x1)
            * max(0, y2-y1)
        )

        area_a = (
            (a[2]-a[0])
            * (a[3]-a[1])
        )

        area_b = (
            (b[2]-b[0])
            * (b[3]-b[1])
        )

        return intersection / min(
            area_a,
            area_b
        )


# =========================================================
# FastAPI
# =========================================================

app = FastAPI(
    title="Veldassistent MegaDetector",
    version="1.0.0"
)

detector = None


@app.on_event("startup")
def startup():

    global detector

    detector = MegaDetectorService()


@app.get("/health")
def health():

    return {
        "status": "online",
        "model": "MegaDetector V6",
        "loaded": detector is not None
    }


@app.post("/detect")
async def detect(
    file: UploadFile = File(...)
):

    if detector is None:
        raise HTTPException(
            status_code=503,
            detail="Detector niet geladen"
        )

    try:

        contents = await file.read()

        image = Image.open(
            io.BytesIO(contents)
        ).convert("RGB")

        detections = detector.inference(
            image
        )

        return {
            "model": "megadetector_v6",
            "width": image.width,
            "height": image.height,
            "count": len(detections),
            "detections": detections
        }

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )
