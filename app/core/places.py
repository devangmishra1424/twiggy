"""City names people use, and well-known areas to deliver to.

There is no map service, so no extra key or limit to run into. Choosing an area gives an address
real coordinates, and that is what makes delivery times differ. The points are approximate.
"""

import re
from statistics import mean

_OTHER_NAMES = {
    "bangalore": "bengaluru",
    "bombay": "mumbai",
    "madras": "chennai",
    "new delhi": "delhi",
    "delhi ncr": "delhi",
}

AREAS: dict[str, dict[str, tuple[float, float]]] = {
    "Bengaluru": {
        "Hebbal": (13.0358, 77.5970),
        "HSR Layout": (12.9116, 77.6389),
        "Indiranagar": (12.9719, 77.6412),
        "Jayanagar": (12.9299, 77.5826),
        "Koramangala": (12.9352, 77.6245),
        "Malleshwaram": (13.0055, 77.5692),
        "MG Road": (12.9756, 77.6068),
        "Rajajinagar": (12.9982, 77.5530),
    },
    "Mumbai": {
        "Andheri East": (19.1136, 72.8697),
        "Bandra West": (19.0596, 72.8295),
        "Chembur": (19.0522, 72.9005),
        "Dadar": (19.0178, 72.8478),
        "Juhu": (19.1075, 72.8263),
        "Kurla": (19.0726, 72.8845),
        "Lower Parel": (18.9953, 72.8300),
        "Powai": (19.1176, 72.9060),
    },
    "Delhi": {
        "Connaught Place": (28.6315, 77.2167),
        "Hauz Khas": (28.5494, 77.2001),
        "Karol Bagh": (28.6519, 77.1909),
        "Lajpat Nagar": (28.5677, 77.2433),
        "Laxmi Nagar": (28.6304, 77.2773),
        "Rajouri Garden": (28.6415, 77.1209),
        "Saket": (28.5245, 77.2066),
    },
    "Hyderabad": {
        "Ameerpet": (17.4375, 78.4483),
        "Banjara Hills": (17.4156, 78.4347),
        "Charminar": (17.3616, 78.4747),
        "Dilsukhnagar": (17.3688, 78.5247),
        "Hitech City": (17.4435, 78.3772),
        "Kukatpally": (17.4849, 78.4138),
        "Secunderabad": (17.4399, 78.4983),
    },
    "Pune": {
        "Aundh": (18.5580, 73.8075),
        "Baner": (18.5590, 73.7868),
        "Camp": (18.5158, 73.8790),
        "Hadapsar": (18.5089, 73.9260),
        "Koregaon Park": (18.5362, 73.8940),
        "Kothrud": (18.5074, 73.8077),
        "Shivajinagar": (18.5308, 73.8475),
        "Viman Nagar": (18.5679, 73.9143),
    },
    "Chennai": {
        "Adyar": (13.0067, 80.2570),
        "Anna Nagar": (13.0850, 80.2101),
        "Egmore": (13.0732, 80.2609),
        "Guindy": (13.0067, 80.2206),
        "Mylapore": (13.0368, 80.2676),
        "Nungambakkam": (13.0569, 80.2425),
        "T Nagar": (13.0418, 80.2341),
        "Velachery": (12.9815, 80.2180),
    },
}


def take_out_places(text: str, home: str) -> tuple[str, str | None]:
    """Removes city and area names from a search, as in "best biryani in Hyderabad".

    Also returns the other city if the text names one, because only `home` can be searched.
    """
    elsewhere = None
    names = {name: key.title() for name, key in _OTHER_NAMES.items()}
    for city, areas in AREAS.items():
        names |= {city: city} | dict.fromkeys(areas, city)
    for name in sorted(names, key=len, reverse=True):
        without = re.sub(rf"\b(?:in |near |at |around )?{name}\b", " ", text, flags=re.IGNORECASE)
        if without != text and names[name] != home:
            elsewhere = names[name]
        text = without
    return text, elsewhere


def centre(city: str) -> tuple[float, float]:
    """The middle of a city's areas."""
    lat, lng = map(mean, zip(*AREAS[city].values(), strict=True))
    return lat, lng


def city_key(name: str) -> str:
    """The same key for "Bangalore", "bengaluru" and " Bengaluru "."""
    key = " ".join(name.lower().split())
    return _OTHER_NAMES.get(key, key)
