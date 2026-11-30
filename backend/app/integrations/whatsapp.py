from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class TemplateMessage:
    recipient: str
    template_name: str
    language: str
    parameters: tuple[str, ...]


class WhatsAppProvider(Protocol):
    """Contract for an opted-in, approved-template WhatsApp provider."""

    def send_template_message(self, message: TemplateMessage) -> str:
        """Return the provider's message ID; no provider is configured yet."""
