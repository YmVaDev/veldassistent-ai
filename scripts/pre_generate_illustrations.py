
from pathlib import Path
import sys

# Zorg dat imports vanuit de projectmap werken.
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from storage.database import Database
from services.illustration_service import IllustrationService

SELECTED_SPECIES = [
    # Woodland and woodpeckers
    "Common kingfisher",
]

def main():

    print("=" * 55)
    print(" VELDASSISTENT - PRE-GENERATE ILLUSTRATIONS")
    print("=" * 55)

    db = Database()
    service = IllustrationService(db)

    generated = 0
    skipped = 0
    failed = 0

    try:
        all_species = db.get_species()

        species_list = [
            row for row in all_species
            if row["english"] in SELECTED_SPECIES
        ]

        total = len(species_list)

        print(f"\nAantal soorten in database: {total}\n")

        for index, row in enumerate(species_list, start=1):

            # sqlite3.Row omzetten naar een gewone dictionary.
            species = dict(row)

            name = species.get("english", "Onbekende soort")

            species_image = species.get("species_image_path")
            habitat_image = species.get("habitat_image_path")

            print(f"\n[{index}/{total}] {name}")

            # Beide afbeeldingen bestaan al in de database.
            if species_image and habitat_image:
                print("  Beide afbeeldingen zijn al geregistreerd.")
                skipped += 1
                continue

            try:
                service.generate_if_missing(species)

                # Controleren of de paden in de database staan.
                updated_species = db.get_species_by_id(
                    species["id"]
                )

                if updated_species is None:
                    raise RuntimeError(
                        "Soort niet meer gevonden in de database."
                    )

                updated_species = dict(updated_species)

                if (
                    updated_species.get("species_image_path")
                    and updated_species.get("habitat_image_path")
                ):
                    print("  Beide afbeeldingen succesvol geregistreerd.")
                    generated += 1
                else:
                    print("  WAARSCHUWING: niet alle afbeeldingen zijn geregistreerd.")
                    failed += 1

            except Exception as exc:
                print(f"  FOUT: {exc}")
                failed += 1

    finally:
        db.close()

    print("\n" + "=" * 55)
    print(" KLAAR")
    print("=" * 55)
    print(f"Nieuwe koppelingen: {generated}")
    print(f"Overgeslagen:       {skipped}")
    print(f"Mislukt:            {failed}")
    print("=" * 55)


if __name__ == "__main__":
    main()

