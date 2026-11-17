

import json
import re
import sys
from pathlib import Path


# ==================================================
# PROJECTPADEN
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent

# Zorg dat modules uit het bestaande project gevonden worden.
sys.path.insert(0, str(BASE_DIR))

from config import MODEL_DIR, WATERCOLOUR_REFERENCE_IMAGE
from providers.openai_image_provider import OpenAIImageProvider


PROMPT_PATH = BASE_DIR / "prompts" / "watercolour_species_illustration.txt"

DATA_DIR = BASE_DIR / "data"
WATERCOLOUR_SPECIES_JSON = DATA_DIR / "watercolour_species.json"

OUTPUT_DIR = BASE_DIR / "generated_watercolour" / "species"


# ==================================================
# TESTSOORTEN
# ==================================================

TEST_SPECIES = [
    {
        "dutch": "IJsvogel",
        "scientific": "Alcedo atthis",
    },
    {
        "dutch": "Blauwe reiger",
        "scientific": "Ardea cinerea",
    },
    {
        "dutch": "Koolmees",
        "scientific": "Parus major",
    }
]


# ==================================================
# HULPFUNCTIES
# ==================================================

def make_slug(scientific_name):
    """
    Maakt een veilige en herkenbare bestandsnaam.
    Bijvoorbeeld: Alcedo atthis -> alcedo_atthis
    """
    return re.sub(
        r"[^a-z0-9]+",
        "_",
        scientific_name.lower()
    ).strip("_")


def find_species_json():
    """
    Zoekt het bestaande species.json-bestand.
    Dit bestand wordt uitsluitend gelezen.
    """

    candidates = list(
        MODEL_DIR.glob("*/classifier/species.json")
    )

    if not candidates:
        raise FileNotFoundError(
            "Geen species.json gevonden in "
            "models/<modelnaam>/classifier/"
        )

    if len(candidates) > 1:
        paths = "\n".join(
            str(path) for path in candidates
        )

        raise RuntimeError(
            "Meerdere species.json-bestanden gevonden.\n"
            "Selecteer eerst het juiste bestand:\n"
            f"{paths}"
        )

    return candidates[0]


# ==================================================
# SOORTEN KOPPELEN
# ==================================================

def prepare_species():

    source_path = find_species_json()

    print(f"\nBronbestand: {source_path}")

    with source_path.open(
        "r",
        encoding="utf-8"
    ) as file:
        source_species = json.load(file)

    # Index op wetenschappelijke naam.
    species_index = {}

    for english_name, data in source_species.items():

        scientific_name = data.get("scientificName")

        if not scientific_name:
            continue

        key = scientific_name.strip().casefold()

        species_index.setdefault(key, []).append(
            (english_name, data)
        )

    prepared = []
    errors = []

    for requested in TEST_SPECIES:

        scientific = requested["scientific"]
        key = scientific.strip().casefold()

        matches = species_index.get(key, [])

        if len(matches) == 0:
            errors.append(
                f"Niet gevonden: "
                f'{requested["dutch"]} ({scientific})'
            )
            continue

        if len(matches) > 1:
            errors.append(
                f"Meerdere matches voor {scientific}"
            )
            continue

        english_name, source = matches[0]

        record = {
            "dutch": requested["dutch"],
            "scientific": scientific,
            "english": english_name,
            "habitat": source.get("habitat", ""),
            "diet": source.get("diet", ""),
            "external_id": source.get("birdbaseId"),
        }

        prepared.append(record)

    if errors:
        print("\nProblemen bij het koppelen:")

        for error in errors:
            print(f"  - {error}")

        raise RuntimeError(
            "Niet alle soorten konden correct gekoppeld worden. "
            "Er worden geen afbeeldingen gegenereerd."
        )

    # Aparte WATERCOLOUR-soortenlijst opslaan.
    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with WATERCOLOUR_SPECIES_JSON.open(
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            prepared,
            file,
            ensure_ascii=False,
            indent=2
        )

    print(f"\nWATERCOLOUR-soortenlijst opgeslagen:")
    print(WATERCOLOUR_SPECIES_JSON)

    print("\nControleer de koppelingen:\n")

    for species in prepared:
        print(
            f'{species["dutch"]}: '
            f'{species["english"]} | '
            f'{species["scientific"]}'
        )

        print(f'  Habitat: {species["habitat"]}')
        print(f'  Dieet: {species["diet"]}')
        print(f'  Externe ID: {species["external_id"]}')

    return prepared


# ==================================================
# PROMPT OPBOUWEN
# ==================================================

def build_watercolour_prompt(species):

    template = PROMPT_PATH.read_text(
        encoding="utf-8"
    )

    return template.format(
        english=species["english"],
        scientific=species["scientific"],
        habitat=species["habitat"],
        diet=species["diet"],
    )


# ==================================================
# ILLUSTRATIES GENEREREN
# ==================================================

def generate_watercolour_illustrations(species_list):

    # Eerst controleren of alle bestanden aanwezig zijn.
    if not PROMPT_PATH.is_file():
        raise FileNotFoundError(
            f"WATERCOLOUR-prompt niet gevonden: {PROMPT_PATH}"
        )

    if not WATERCOLOUR_REFERENCE_IMAGE.is_file():
        raise FileNotFoundError(
            "WATERCOLOUR-referentieafbeelding niet gevonden: "
            f"{WATERCOLOUR_REFERENCE_IMAGE}"
        )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("Er worden geen habitatillustraties gemaakt.")
    print("De bestaande database wordt niet gebruikt.")
    print("\nTyp GENERATE om de generatie te starten.")
    print("Typ iets anders om te stoppen.")

    confirmation = input("\n> ").strip()

    if confirmation != "GENERATE":
        print("\nGestopt. Er zijn geen afbeeldingen gegenereerd.")
        return

    # De provider wordt pas geïnitialiseerd na bevestiging.
    provider = OpenAIImageProvider()

    for species in species_list:

        slug = make_slug(species["scientific"])

        output_path = OUTPUT_DIR / f"{slug}.png"

        # Bestaande afbeeldingen niet overschrijven.
        if output_path.is_file():
            print(
                f"\nOverslaan: {species['dutch']}. "
                "De illustratie bestaat al."
            )
            continue

        print(
            f"\nGenereren: {species['dutch']} "
            f"({species['scientific']})"
        )

        try:
            prompt = build_watercolour_prompt(species)

            result = provider.generate(
                prompt=prompt,
                output_path=output_path,
                reference_images=[
                    WATERCOLOUR_REFERENCE_IMAGE
                ],
            )

            print(f"Opgeslagen: {result}")

        except Exception as error:
            print(
                f"Fout bij {species['dutch']}: {error}"
            )

    print("\nWATERCOLOUR-test afgerond.")


# ==================================================
# START
# ==================================================

if __name__ == "__main__":

    print("====================================")
    print(" WATERCOLOUR - TEST SOORTENILLUSTRATIES")
    print("====================================")

    species_list = prepare_species()

    generate_watercolour_illustrations(species_list)