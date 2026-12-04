
import json
import uuid
import urllib.request
import urllib.error

import cv2


class MegaDetectorClient:

    def __init__(self, model_name):

        from vision.model_config import load_model_config

        config = load_model_config(model_name)

        detector_config = config["detector"]

        self.service_url = detector_config["service_url"]
        self.context = detector_config.get("context", 0.20)

        print("MegaDetector V6 client geïnitialiseerd")
        print(f"Service: {self.service_url}")
        print(f"Crop context: {self.context}")

    def inference(self, image):

        success, encoded = cv2.imencode(
            ".jpg",
            image
        )

        if not success:
            raise RuntimeError(
                "Afbeelding kon niet worden gecodeerd."
            )

        boundary = uuid.uuid4().hex

        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="file"; filename="image.jpg"\r\n'
            "Content-Type: image/jpeg\r\n\r\n"
        ).encode("utf-8")

        body += encoded.tobytes()

        body += (
            f"\r\n--{boundary}--\r\n"
        ).encode("utf-8")

        request = urllib.request.Request(
            self.service_url,
            data=body,
            headers={
                "Content-Type": f"multipart/form-data; boundary={boundary}"
            },
            method="POST"
        )

        try:

            with urllib.request.urlopen(
                request,
                timeout=120
            ) as response:

                result = json.loads(
                    response.read().decode("utf-8")
                )

        except urllib.error.URLError as error:

            raise RuntimeError(
                f"MegaDetector-service niet bereikbaar: {error}"
            ) from error

        return result["detections"]
