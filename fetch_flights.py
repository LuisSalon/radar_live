import json
import math
from datetime import datetime, timezone
import urllib.request

# Bounding Box de Venezuela
LA_MIN, LA_MAX = 0.5, 12.5
LO_MIN, LO_MAX = -73.5, -59.5

# Coordenadas de referencia SVVL (Valera / Carvajal)
SVVL_LAT, SVVL_LON = 9.3405, -70.5841

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 1)

def fetch_json(url, timeout=15):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; RadarVZLA/1.0)"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

def main():
    flights = {}
    sources_status = {"opensky": "error", "adsb_fi": "error"}

    # 1. OpenSky Network
    try:
        url = f"https://opensky-network.org/api/states/all?lamin={LA_MIN}&lomin={LO_MIN}&lamax={LA_MAX}&lomax={LO_MAX}"
        data = fetch_json(url)
        for s in data.get("states") or []:
            icao = (s[0] or "").strip().lower()
            lat, lon = s[6], s[5]
            if not icao or lat is None or lon is None:
                continue
            flights[icao] = {
                "icao24": icao,
                "callsign": (s[1] or "N/A").strip(),
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "alt_ft": round((s[7] or 0) * 3.28084),
                "speed_kts": round((s[9] or 0) * 1.94384),
                "heading": round(s[10] or 0),
                "source": "OpenSky",
                "dist_svvl_km": haversine_km(SVVL_LAT, SVVL_LON, lat, lon),
            }
        sources_status["opensky"] = "online"
    except Exception as e:
        print(f"OpenSky error: {e}")

    # 2. adsb.fi
    try:
        url = "https://opendata.adsb.fi/api/v2/lat/7.5/lon/-66.5/dist/500"
        data = fetch_json(url)
        for ac in data.get("aircraft") or []:
            icao = (ac.get("hex") or "").strip().lower()
            lat, lon = ac.get("lat"), ac.get("lon")
            if not icao or lat is None or lon is None:
                continue
            if not (LA_MIN <= lat <= LA_MAX and LO_MIN <= lon <= LO_MAX):
                continue
            if icao not in flights:
                alt = ac.get("alt_baro")
                alt_ft = alt if isinstance(alt, (int, float)) else 0
                flights[icao] = {
                    "icao24": icao,
                    "callsign": (ac.get("flight") or "N/A").strip(),
                    "lat": round(lat, 5),
                    "lon": round(lon, 5),
                    "alt_ft": round(alt_ft),
                    "speed_kts": round(ac.get("gs") or 0),
                    "heading": round(ac.get("track") or 0),
                    "source": "adsb.fi",
                    "dist_svvl_km": haversine_km(SVVL_LAT, SVVL_LON, lat, lon),
                }
        sources_status["adsb_fi"] = "online"
    except Exception as e:
        print(f"adsb.fi error: {e}")

    output = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "sources": sources_status,
        "count": len(flights),
        "aircraft": list(flights.values()),
    }

    with open("flights.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"Guardado flights.json con {len(flights)} aeronaves.")

if __name__ == "__main__":
    main()
