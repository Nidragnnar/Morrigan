"""Previsão do tempo pelo Open-Meteo (gratuito, sem chave). Só envia o nome da cidade."""

from __future__ import annotations

import httpx

# Códigos WMO -> descrição falada.
CONDICOES = {
    0: "céu limpo", 1: "céu quase limpo", 2: "parcialmente nublado", 3: "nublado",
    45: "neblina", 48: "neblina", 51: "garoa fraca", 53: "garoa", 55: "garoa forte",
    61: "chuva fraca", 63: "chuva", 65: "chuva forte", 66: "chuva congelante", 67: "chuva congelante",
    71: "neve fraca", 73: "neve", 75: "neve forte", 80: "pancadas de chuva fracas",
    81: "pancadas de chuva", 82: "pancadas de chuva fortes", 95: "trovoadas",
    96: "trovoadas com granizo", 99: "trovoadas com granizo",
}


def escolher_local(cidade: str, resultados: list[dict]) -> dict | None:
    """Escolhe a cidade certa: nome exato > estado informado > Brasil > primeiro.

    "Toledo" -> Toledo (MG), não Toledópolis. "Toledo, Castela" filtra pelo estado/região."""
    from .texto import normalizar
    nome, _, estado = (normalizar(p) for p in cidade.partition(","))
    if not resultados:
        return None

    def nota(r: dict) -> tuple:
        return (normalizar(r.get("name", "")) == nome,
                bool(estado) and estado in normalizar(r.get("admin1", "")),
                r.get("country_code") == "BR")

    return max(resultados, key=nota)  # max é estável: empate fica com o mais relevante


def _local(cidade: str, http: httpx.Client) -> tuple[float, float, str] | None:
    nome = cidade.split(",")[0].strip()
    r = http.get("https://geocoding-api.open-meteo.com/v1/search",
                 params={"name": nome, "count": 10, "language": "pt", "format": "json"})
    r.raise_for_status()
    esc = escolher_local(cidade, r.json().get("results") or [])
    if not esc:
        return None
    return esc["latitude"], esc["longitude"], esc["name"]


DIAS_SEMANA = ["segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo"]
DIAS_FALADOS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]


def _indice(dias: list[str], dia: str) -> int:
    """Posição do dia pedido na previsão (0 = hoje): amanhã, depois de amanhã ou dia da semana."""
    if dia in DIAS_SEMANA:
        from datetime import date
        alvo = DIAS_SEMANA.index(dia)
        return next((i for i, d in enumerate(dias) if date.fromisoformat(d).weekday() == alvo), 0)
    return {"amanha": 1, "depois": 2}.get(dia, 0)


def montar_frase(d: dict, nome: str, dia: str = "hoje") -> str:
    """Frase falada a partir da resposta do Open-Meteo (separada da consulta para testar sem internet)."""
    dd = d["daily"]
    i = _indice(dd.get("time", []), dia)
    maxima, minima = round(dd["temperature_2m_max"][i]), round(dd["temperature_2m_min"][i])
    chuva = dd["precipitation_probability_max"][i] or 0
    cond = CONDICOES.get(dd["weather_code"][i], "tempo variável")
    if i == 0:
        agora = d["current"]
        inicio = (f"Agora em {nome}: {round(agora['temperature_2m'])} graus, "
                  f"{CONDICOES.get(agora['weather_code'], 'tempo variável')}. Hoje, ")
    elif i == 1:
        inicio = f"Amanhã em {nome}: {cond}, "
    elif i == 2 and dia == "depois":
        inicio = f"Depois de amanhã em {nome}: {cond}, "
    else:
        from datetime import date
        sem = date.fromisoformat(dd["time"][i]).weekday()
        inicio = f"{'No' if sem >= 5 else 'Na'} {DIAS_FALADOS[sem]} em {nome}: {cond}, "
    return f"{inicio}máxima de {maxima} e mínima de {minima} graus, com {chuva}% de chance de chuva."


def previsao(cidade: str, dia: str = "hoje") -> str:
    """Frase falada com o tempo de hoje (com o agora), amanhã, depois de amanhã ou de um dia da semana."""
    if not cidade.strip():
        return "Ainda não sei sua cidade. Coloque o nome dela no config ponto toml, na parte de clima."
    with httpx.Client(timeout=10) as http:
        local = _local(cidade, http)
        if not local:
            return f"Não encontrei a cidade {cidade}."
        lat, lon, nome = local
        r = http.get("https://api.open-meteo.com/v1/forecast", params={
            "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 7,
            "current": "temperature_2m,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
        })
        r.raise_for_status()
        d = r.json()
    return montar_frase(d, nome, dia)
