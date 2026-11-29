
from pathlib import Path
from config import MEDIA_URL, BASE_DIR


SPECIES_DIR = BASE_DIR / "generated" / "species"
HABITAT_DIR = BASE_DIR / "generated" / "habitats"


def get_image_url(directory, species_id):
    image_path = directory / f"{species_id}.webp"

    if image_path.is_file():
        return MEDIA_URL + f"{directory.name}/{species_id}.webp"

    return None


def get_species_name(row):
    keys = row.keys()

    if "dutch_name" in keys and row["dutch_name"]:
        return row["dutch_name"]

    return row["english"]


def observation_to_public(observation, species=None):

    data = {
        "id": observation["id"],
        "status": observation["status"],
        "created_at": observation["created_at"]
    }

    if species:
        data["species"] = {
            "id": species["id"],
            "name": get_species_name(species),
            "english_name": species["english"],
            "scientific": species["scientific"],
            "image_url": get_image_url(SPECIES_DIR, species["id"]),
            "habitat_image_url": get_image_url(HABITAT_DIR, species["id"])
        }

    return data


def serialize_observation(row, db):

    data = {
        "id": row["id"],
        "status": row["status"],
        "location": row["location"],
        "created_at": row["created_at"],
        "world": row["world"]
    }

    if row["crop_path"]:
        data["image"] = {
            "crop_url": MEDIA_URL + row["crop_path"]
        }

    species = db.get_species_for_observation(row["id"])

    if species:
        data["species"] = {
            "id": species["id"],
            "name": get_species_name(species),
            "english_name": species["english"],
            "scientific": species["scientific"],
            "image_url": get_image_url(SPECIES_DIR, species["id"]),
            "habitat_image_url": get_image_url(HABITAT_DIR, species["id"])
        }

    return data


def serialize_species(row):

    return {
        "id": row["id"],
        "name": get_species_name(row),
        "english_name": row["english"],
        "scientific_name": row["scientific"],
        "habitat": row["habitat"],
        "diet": row["diet"],
        "image_url": get_image_url(SPECIES_DIR, row["id"]),
        "habitat_image_url": get_image_url(HABITAT_DIR, row["id"])
    }


def serialize_species_observation(row):

    return {
        "id": row["observation_id"],
        "photo": row["photo_path"],
        "location": row["location"],
        "world": row["world"],
        "species_id": row["confirmed_species_id"],
        "species": get_species_name(row),
        "english_name": row["english"],
        "species_image": row["species_image_path"],
        "habitat_image": row["habitat_image_path"],
        "date": row["created_at"]
    }