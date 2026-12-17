def calculate_kd(air_kills, ground_kills, naval_kills, total_battles, total_victories):
    total_kills = (air_kills or 0) + (ground_kills or 0) + (naval_kills or 0)
    total_deaths = (total_battles or 0) - (total_victories or 0)
 
    if total_deaths > 0:
        kd = round(total_kills / total_deaths, 2)
    else:
        kd = float(total_kills)
 
    return total_kills, total_deaths, kd

def text_bar(value: float, maximum: float, length: int = 10) -> str:
    if maximum <= 0:
        return "░" * length
    filled = round((value / maximum) * length)
    filled = max(0, min(filled, length))
    return "█" * filled + "░" * (length - filled)
