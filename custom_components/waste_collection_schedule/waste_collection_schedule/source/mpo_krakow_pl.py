import logging
import re
import unicodedata
from datetime import date

import requests
from waste_collection_schedule import Collection, Icons
from waste_collection_schedule.exceptions import (
    SourceArgAmbiguousWithSuggestions,
    SourceArgumentNotFound,
    SourceArgumentRequired,
)

_LOGGER = logging.getLogger(__name__)

# CONSTANTS
TITLE = "MPO Kraków"
DESCRIPTION = "Source script for MPO Kraków"
URL = "https://harmonogram.mpo.krakow.pl/"

TEST_CASES = {
    "Romanowicza 1 DM": {"street_name": "Romanowicza", "building_number": "1 DM"},
    "Na Wrzosach 43 DJ": {"street_name": "Na Wrzosach", "building_number": "43 DJ"},
    "Świtezianki 7 DB": {"street_name": "Świtezianki", "building_number": "7 DB"},
    "Przewóz 40d DW": {"street_name": "Przewóz", "building_number": "40d DW"},
}

API_URL = "https://harmonogram.mpo.krakow.pl/api.php"
TIMEOUT = 30

ICON_MAP = {
    "Zmieszane": Icons.GENERAL_WASTE,
    "Szkło": Icons.GLASS,
    "Papier": Icons.PAPER,
    "Tworzywa sztuczne": Icons.RECYCLING,
    "Bio": Icons.ORGANIC,
    "Zielone": Icons.GARDEN,
    "Beczka - odpady kuchenne": Icons.ORGANIC,
}

WASTE_TYPE_MAP = {
    "f_black": "Zmieszane",
    "f_green": "Szkło",
    "f_blue": "Papier",
    "f_yellow": "Tworzywa sztuczne",
    "f_brown": "Bio",
    "f_garden": "Zielone",
    "f_barrel": "Beczka - odpady kuchenne",
}


def _normalize(value: str) -> str:
    """Normalize address text to compare Polish spelling and whitespace."""
    value = value.casefold().replace("ł", "l")
    value = unicodedata.normalize("NFKD", value)
    return re.sub(
        r"\s+", " ", "".join(c for c in value if not unicodedata.combining(c))
    ).strip()


def _street_name(value: str) -> str:
    value = _normalize(value)
    return re.sub(r"^(?:ul\.|al\.|os\.|pl\.)\s+", "", value)


def _compact(value: str) -> str:
    """Normalize a building number, ignoring spaces ("40 d" == "40D")."""
    return _normalize(value).replace(" ", "")


def fetch_property_id(street_name: str, building_number: str) -> str:
    """Find the property ID using the address search API."""
    # The search does not understand the property type suffix (e.g. "1 DM").
    house_number = re.sub(r"\s+[A-Z]{2,}$", "", building_number.strip().upper())

    response = requests.get(
        API_URL,
        params={"action": "search", "q": f"{street_name} {house_number}"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    properties = response.json()
    if not isinstance(properties, list):
        raise ValueError("Unexpected response while searching for MPO Kraków addresses")

    wanted_street = _street_name(street_name)
    wanted_number = _compact(building_number)
    exact = []
    partial = []
    for item in properties:
        number = str(item.get("house_number") or "").strip()
        address = str(item.get("full_address") or "").strip()
        property_type = str(item.get("property_type") or "").strip()
        if wanted_number not in (_compact(number), _compact(number + property_type)):
            continue
        street = _street_name(address[: len(address) - len(number)])
        if street == wanted_street:
            exact.append(item)
        # The API includes first names, e.g. "Tadeusza Romanowicza".
        elif street.endswith(" " + wanted_street):
            partial.append(item)

    matches = exact or partial
    if not matches:
        raise SourceArgumentNotFound(
            "building_number",
            building_number,
            f"no such address on street '{street_name}', please check both arguments.",
        )
    if len(matches) > 1:
        streets = {
            i["full_address"][: -len(i["house_number"])].strip() for i in matches
        }
        if len(streets) > 1:
            raise SourceArgAmbiguousWithSuggestions(
                "street_name", street_name, sorted(streets)
            )
        raise SourceArgAmbiguousWithSuggestions(
            "building_number",
            building_number,
            sorted(f"{i['house_number']} {i['property_type']}" for i in matches),
        )
    return str(matches[0]["id"])


def fetch_schedule(property_id: str) -> list[dict]:
    """Fetch the waste collection schedule as JSON."""
    response = requests.get(
        API_URL,
        params={"action": "schedule", "property_id": property_id},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or not isinstance(data.get("pickups"), list):
        raise ValueError("Unexpected MPO Kraków schedule response")
    return data["pickups"]


class Source:
    def __init__(self, street_name: str, building_number: str):
        # Preserve the original configuration and validation.
        if not street_name:
            _LOGGER.error("Street name not provided to Source constructor.")
            raise SourceArgumentRequired(
                argument="street_name",
                reason="Street name is required to load the schedule.",
            )
        if not building_number:
            _LOGGER.error("Building number not provided to Source constructor.")
            raise SourceArgumentRequired(
                argument="building_number",
                reason="Building number is required to load the schedule.",
            )
        self.street_name = street_name.strip().title()
        self.building_number = building_number.strip().upper()

    def fetch(self) -> list[Collection]:
        _LOGGER.debug(
            "Fetching data for street '%s' and building number '%s'.",
            self.street_name,
            self.building_number,
        )
        property_id = fetch_property_id(self.street_name, self.building_number)
        schedule = fetch_schedule(property_id)

        # Build the final schedule list, as in the original source.
        collections = []
        for item in schedule:
            pickup_date = date.fromisoformat(item["pickup_date"])
            for flag, waste_type in WASTE_TYPE_MAP.items():
                if item.get(flag) == 1:
                    collections.append(
                        Collection(
                            date=pickup_date,
                            t=waste_type,
                            icon=ICON_MAP.get(waste_type),
                        )
                    )
        return collections
