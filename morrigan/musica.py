"""O que está tocando (qualquer player que fala com o Windows) e busca no Spotify."""

from __future__ import annotations

import asyncio
import os
import webbrowser
from dataclasses import dataclass
from urllib.parse import quote


@dataclass
class Tocando:
    titulo: str
    artista: str
    app: str
    tocando: bool


def _app_legivel(aumid: str) -> str:
    a = aumid.lower()
    for chave, nome in (("spotify", "Spotify"), ("chrome", "Chrome"), ("msedge", "Edge"),
                        ("firefox", "Firefox"), ("zune", "Media Player"), ("vlc", "VLC")):
        if chave in a:
            return nome
    return ""


async def _ler() -> Tocando | None:
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Gerente
    gerente = await Gerente.request_async()
    sessao = gerente.get_current_session()
    if sessao is None:
        return None
    props = await sessao.try_get_media_properties_async()
    info = sessao.get_playback_info()
    tocando = int(info.playback_status) == 4  # 4 = Playing
    return Tocando(props.title or "", props.artist or "", _app_legivel(sessao.source_app_user_model_id or ""), tocando)


def tocando_agora() -> Tocando | None:
    """Lê a mídia atual do Windows. None se nada estiver aberto."""
    return asyncio.run(_ler())


def frase_tocando(t: Tocando | None) -> str:
    if t is None or not t.titulo:
        return "Não tem nada tocando agora."
    musica = t.titulo + (f", de {t.artista}" if t.artista else "")
    onde = f" no {t.app}" if t.app else ""
    if t.tocando:
        return f"Está tocando {musica}{onde}."
    return f"Está pausado{onde}: {musica}."


def spotify_buscar(termo: str, tem_app: bool) -> None:
    """Abre a busca no Spotify (aplicativo se instalado, senão no navegador)."""
    if tem_app:
        os.startfile("spotify:search:" + quote(termo))
    else:
        webbrowser.open("https://open.spotify.com/search/" + quote(termo))
