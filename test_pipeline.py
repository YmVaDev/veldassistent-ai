from engine.engine import Engine
from engine.loader import load_models

engine = Engine()

for model in load_models():
    engine.add_model(model)

result = engine.process(
    "/opt/veldassistent-ai/tmp/test/testvogels.jpg",
    "wz520"
)

print("\nTESTRESULTAAT")
print("Samenvatting:", result["summary"])

for detection in result["detections"]:
    print(detection)
