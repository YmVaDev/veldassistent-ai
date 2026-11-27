import re
import threading
import subprocess
from datetime import datetime
from pathlib import Path

from logger import logger


class VideoRecorder:

    def __init__(
        self,
        rtsp_url,
        output_dir,
        threshold=85.0
    ):
        self.rtsp_url = rtsp_url
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.threshold = threshold
        self.process = None
        self.lock = threading.Lock()

    def maybe_record(self, result):

        if not result:
            return

        detections = result.get("detections", [])

        eligible = [
            d for d in detections
            if float(d.get("score", 0)) >= self.threshold
        ]

        if not eligible:
            return

        detection = max(
            eligible,
            key=lambda d: float(d.get("score", 0))
        )

        species = detection.get("species", {}).get("en", "unknown")
        score = float(detection.get("score", 0))

        try:
            duration = float(detection.get("clip_duration", 30))
        except (TypeError, ValueError):
            duration = 30

        duration = max(1, min(duration, 300))

        with self.lock:

            if self.process and self.process.poll() is None:
                logger.info("Video recording already running; skipping trigger")
                return

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_species = re.sub(r"[^a-zA-Z0-9_-]", "_", species)

            output = self.output_dir / (
                f"{timestamp}_{safe_species}.mp4"
            )

            command = [
                "ffmpeg",
                "-hide_banner",
                "-loglevel", "error",
                "-rtsp_transport", "tcp",
                "-i", self.rtsp_url,
                "-t", str(duration),
                "-map", "0:v:0",
                "-c:v", "copy",
                "-an",
                "-movflags", "+faststart",
                "-y",
                str(output),
            ]

            try:
                self.process = subprocess.Popen(
                    command,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )

                logger.info(
                    f"Video recording started: {species}, "
                    f"score={score:.2f}%, duration={duration}s, "
                    f"file={output}"
                )

            except Exception:
                logger.exception("Could not start video recording")
