from abc import ABC, abstractmethod

import httpx


class WhatsAppChecker(ABC):
    @abstractmethod
    async def has_whatsapp(self, phone_e164: str) -> bool:
        raise NotImplementedError


class AllowAllWhatsAppChecker(WhatsAppChecker):
    async def has_whatsapp(self, phone_e164: str) -> bool:
        return True


class RejectAllWhatsAppChecker(WhatsAppChecker):
    async def has_whatsapp(self, phone_e164: str) -> bool:
        return False


INVALID_MARKERS = (
    "phone number shared via url is invalid",
    "the phone number shared via url is invalid",
    "el número de teléfono no es válido",
    "el numero de telefono no es valido",
    "no es un número de teléfono válido",
)


class HttpWhatsAppChecker(WhatsAppChecker):
    """Heuristic GET to wa.me / api.whatsapp.com. Not an official API; can drift."""

    def __init__(self, timeout_seconds: float = 8.0) -> None:
        self.timeout_seconds = timeout_seconds

    async def has_whatsapp(self, phone_e164: str) -> bool:
        digits = phone_e164.lstrip("+")
        urls = (
            f"https://wa.me/{digits}",
            f"https://api.whatsapp.com/send/?phone={digits}",
        )
        async with httpx.AsyncClient(follow_redirects=True, timeout=self.timeout_seconds) as client:
            for url in urls:
                try:
                    response = await client.get(
                        url,
                        headers={"User-Agent": "Mozilla/5.0 (WaitlistBot/0.1)"},
                    )
                except httpx.HTTPError:
                    continue
                body = response.text.lower()
                if any(marker in body for marker in INVALID_MARKERS):
                    return False
        return True
