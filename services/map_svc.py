from functools import lru_cache

import folium
from geopy.geocoders import Nominatim

CENTER = (40.4168, -3.7038, "Madrid Centro")


@lru_cache(maxsize=128)
def _geocode(location_name: str) -> tuple[float, float, str]:
  """Cached: the web app reruns on every message, and OpenStreetMap's free
  geocoder allows ~1 request per second."""
  geolocator = Nominatim(user_agent="tokyo_assistant_madrid")
  try:
    location = geolocator.geocode(f"{location_name}, Madrid, Spain", timeout=5)
  except Exception:
    return CENTER
  return (location.latitude, location.longitude, location.address) if location else CENTER


def get_madrid_map(location_name: str = "Puerta del Sol"):
  """Peta Madrid interaktif via OpenStreetMap (100% gratis tanpa API key)."""
  lat, lon, addr = _geocode(location_name.strip()[:100])

  m = folium.Map(location=[lat, lon], zoom_start=14)
  folium.Marker(
      [lat, lon],
      popup=addr,
      tooltip=location_name,
      icon=folium.Icon(color="red", icon="info-sign"),
  ).add_to(m)
  return m