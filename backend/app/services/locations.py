import httpx

from app.core.errors import DependencyUnavailable

IDE_URL = "https://direcciones.ide.uy/api/v1/geocode/fuzzyGeocode"


def search_locations(query: str) -> dict:
    query = query.strip()
    try:
        with httpx.Client(timeout=5.0) as client:
            params = {"q": query, "soloLocalidad": "true", "limit": 5}
            response = client.get(IDE_URL, params=params)
            response.raise_for_status()
            matches = response.json()

            # IDE ya busca en Uruguay. Si el sufijo impide el resultado,
            # probar solo el nombre (por ejemplo, «melo, uruguaay»).
            locality = query.split(",", 1)[0].strip()
            if not matches and "," in query and locality:
                response = client.get(IDE_URL, params={**params, "q": locality})
                response.raise_for_status()
                matches = response.json()

        results = [
            {
                "name": f"{match['localidad']}, {match['departamento']}",
                "latitude": match["lat"],
                "longitude": match["lng"],
            }
            for match in matches
        ]
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        raise DependencyUnavailable("geocoder_unavailable", "No se pudo consultar IDE Uruguay.") from error

    return {"simulated": False, "results": results}
