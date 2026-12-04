
import cv2
import numpy as np
import onnxruntime as ort
import json
from config import MODEL_DIR
from vision.model_config import load_model_config

class Detector:

    def __init__(self, model_name):

        self.config = load_model_config(model_name)

        detector_config_path = (
            MODEL_DIR
            / model_name
            / self.config["detector"]["model"].replace(".onnx", "_model_config.json")
        )

        with open(detector_config_path, encoding="utf-8") as f:
            self.model_config = json.load(f)

        self.input_size = self.config["detector"]["size"]

        model = (
            MODEL_DIR
            / model_name
            / self.config["detector"]["model"]
        )

        self.session = ort.InferenceSession(model)

    def inference(self, image):

        tensor, ratio, pad = preprocess(
            image,
            self.input_size,
            self.model_config["preprocessing"]["pad_alignment"]
        )

        input_name = self.session.get_inputs()[0].name

        output = self.session.run(
            None,
            {
                input_name: tensor
            }
        )[0]

        return output, ratio, pad

def letterbox(image, new_shape, color=(114, 114, 114), alignment="center"):
    h, w = image.shape[:2]

    r = min(new_shape[0] / h, new_shape[1] / w)

    new_unpad = (int(round(w * r)), int(round(h * r)))

    dw = new_shape[1] - new_unpad[0]
    dh = new_shape[0] - new_unpad[1]

    resized = cv2.resize(
        image,
        new_unpad,
        interpolation=cv2.INTER_LINEAR
    )

    if alignment == "top_left":
        left = 0
        top = 0
        right = dw
        bottom = dh
    else:
        dw /= 2
        dh /= 2

        left = int(round(dw - 0.1))
        right = int(round(dw + 0.1))
        top = int(round(dh - 0.1))
        bottom = int(round(dh + 0.1))

    resized = cv2.copyMakeBorder(
        resized,
        top,
        bottom,
        left,
        right,
        cv2.BORDER_CONSTANT,
        value=color
    )

    return resized, r, (left, top)


def preprocess(image, input_size, alignment="center"):
    img, ratio, pad = letterbox(
        image,
        (input_size, input_size),
        alignment=alignment
    )

    img = img.astype(np.float32)
    img = np.transpose(img, (2, 0, 1))
    img = np.expand_dims(img, axis=0)

    return img, ratio, pad


def objectness(output):

    scores = output[0, :, 4]

    order = np.argsort(scores)[::-1]

    result = []

    for i in order[:20]:

        result.append(
            {
                "index": int(i),
                "score": float(scores[i]),
                "raw": output[0, i]
            }
        )

    return result

def debug_boxes(output):

    scores = output[0, :, 4]

    order = np.argsort(scores)[::-1]

    for i in order[:10]:

        row = output[0, i]

def generate_grids_and_strides(
    input_size,
    strides=(8, 16, 32),
):
    grids = []
    expanded_strides = []

    for stride in strides:

        hsize = input_size // stride
        wsize = input_size // stride

        xv, yv = np.meshgrid(
            np.arange(wsize),
            np.arange(hsize)
        )

        grid = np.stack((xv, yv), axis=2).reshape(-1, 2)

        grids.append(grid)

        expanded_strides.append(
            np.full((grid.shape[0], 1), stride)
        )

    grids = np.concatenate(grids, axis=0)
    expanded_strides = np.concatenate(
        expanded_strides,
        axis=0,
    )

    return grids, expanded_strides

def decode_outputs(output, input_size):

    grids, expanded_strides = generate_grids_and_strides(input_size)

    predictions = output[0].copy()

    predictions[:, 0:2] = (
        predictions[:, 0:2] + grids
    ) * expanded_strides

    predictions[:, 2:4] = (
        np.exp(predictions[:, 2:4])
        * expanded_strides
    )

    return predictions

def calculate_scores(predictions):

    objectness = predictions[:, 4]

    class_scores = predictions[:, 5:]

    bird_scores = class_scores[:, 14]

    best_class = np.argmax(class_scores, axis=1)

    best_score = np.max(class_scores, axis=1)

    for i in np.argsort(objectness * best_score)[::-1][:10]:
        print(
            f"YOLO BIRD CHECK: objectness={objectness[i]:.3f}, "
            f"bird={bird_scores[i]:.3f}, "
            f"best_class={best_class[i]}, "
            f"best_score={best_score[i]:.3f}"
        )

    scores = objectness * best_score

    print(
        f"YOLO SCORE DEBUG: "
        f"objectness max={np.max(objectness):.4f}, "
        f"class max={np.max(best_score):.4f}, "
        f"combined max={np.max(scores):.4f}"
    )   

    for i in np.argsort(scores)[::-1][:10]:
        print(
            f"YOLO TOP: class={best_class[i]}, "
            f"objectness={objectness[i]:.3f}, "
            f"class_score={best_score[i]:.3f}, "
            f"combined={scores[i]:.3f}"
        )

    return scores, best_class

def nms_boxes(predictions, scores, score_threshold=0.15, nms_threshold=0.45):

    boxes = []

    valid_scores = []

    valid_indices = []

    for i in range(len(scores)):

        if scores[i] < score_threshold:
            continue

        cx, cy, w, h = predictions[i, :4]

        x = cx - w / 2
        y = cy - h / 2

        boxes.append([
            float(x),
            float(y),
            float(w),
            float(h),
        ])

        valid_scores.append(float(scores[i]))
        valid_indices.append(i)
        
    print(
        f"YOLO DEBUG: {len(scores)} kandidaten, "
        f"{len(valid_scores)} boven drempel "
        f"{score_threshold}, "
        f"hoogste score: {float(np.max(scores)):.3f}"
    )

    indices = cv2.dnn.NMSBoxes(
        boxes,
        valid_scores,
        score_threshold,
        nms_threshold,
    )

    result = []

    if len(indices) == 0:
        return result

    indices = np.array(indices).flatten()

    for idx in indices:

        i = valid_indices[idx]

        result.append(
            {
                "box": boxes[idx],
                "score": valid_scores[idx],
                "prediction_index": i,
            }
        )

    return result

def scale_boxes(detections, ratio, pad):

    dw, dh = pad

    scaled = []

    for det in detections:

        x, y, w, h = det["box"]

        x1 = (x - dw) / ratio
        y1 = (y - dh) / ratio

        x2 = (x + w - dw) / ratio
        y2 = (y + h - dh) / ratio

        det = det.copy()

        det["box"] = [
            int(round(x1)),
            int(round(y1)),
            int(round(x2)),
            int(round(y2)),
        ]

        scaled.append(det)

    return scaled

def crop_detections(image, detections, context=0.0):

    crops = []

    h, w = image.shape[:2]

    for det in detections:

        x1, y1, x2, y2 = det["box"]

        box_w = x2 - x1
        box_h = y2 - y1

        # Extra context rondom de detectie
        margin_x = box_w * context
        margin_y = box_h * context

        x1 = max(0, int(x1 - margin_x))
        y1 = max(0, int(y1 - margin_y))

        x2 = min(w, int(x2 + margin_x))
        y2 = min(h, int(y2 + margin_y))

        crop = image[y1:y2, x1:x2]

        crops.append(crop)

    return crops
