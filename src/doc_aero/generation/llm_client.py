"""Client LLM derrière une interface minimale, pour pouvoir le mocker ou en changer.

La clé API n'est jamais loggée ni affichée : elle est passée au SDK puis oubliée.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Protocol


class LLMError(RuntimeError):
    """Échec de génération (réseau, quota, clé invalide…), message affichable tel quel."""


@dataclass
class Completion:
    text: str
    stop_reason: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = ""


class LLMClient(Protocol):
    model: str

    def generate(
        self, system: str, user: str, on_token: Callable[[str], None] | None = None
    ) -> Completion: ...


@dataclass
class AnthropicClient:
    """Appel de l'API Anthropic en streaming.

    Modèle Haiku : rapide et peu coûteux, suffisant car la réponse s'appuie sur des
    extraits fournis. Pas de `temperature` : les modèles récents de l'API la refusent
    (400) ; la variabilité est réduite par l'effort `low` et un prompt strict.

    Réflexion (thinking) désactivée : sur Haiku 5.5 elle est active par défaut et ses
    tokens comptent dans `max_tokens`. Avec 800 tokens, elle consommait l'essentiel du
    budget et tronquait plus de la moitié des réponses. Reformuler des extraits fournis
    n'en a pas besoin.
    """

    api_key: str
    model: str
    max_tokens: int = 800
    effort: str = "low"
    base_url: str = "https://api.anthropic.com"
    timeout: float = 60.0
    _client: object = field(init=False, repr=False)

    def __post_init__(self) -> None:
        import anthropic

        # base_url explicite : ignore un éventuel ANTHROPIC_BASE_URL de l'environnement.
        self._client = anthropic.Anthropic(
            api_key=self.api_key, base_url=self.base_url, timeout=self.timeout, max_retries=1
        )

    def request_params(self, system: str, user: str) -> dict:
        """Paramètres envoyés à l'API (isolés pour être testés sans appel réseau)."""
        return {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "thinking": {"type": "disabled"},
            "output_config": {"effort": self.effort},
            "messages": [{"role": "user", "content": user}],
        }

    def generate(
        self, system: str, user: str, on_token: Callable[[str], None] | None = None
    ) -> Completion:
        import anthropic

        try:
            with self._client.messages.stream(  # type: ignore[attr-defined]
                **self.request_params(system, user)
            ) as stream:
                for text in stream.text_stream:
                    if on_token:
                        on_token(text)
                final = stream.get_final_message()
        except anthropic.AuthenticationError as e:
            raise LLMError("Clé API refusée par Anthropic.") from e
        except anthropic.PermissionDeniedError as e:
            raise LLMError("Clé API sans accès à ce modèle.") from e
        except anthropic.RateLimitError as e:
            raise LLMError("Limite de débit ou plafond de dépense atteint côté API.") from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"Erreur de l'API Anthropic (HTTP {e.status_code}).") from e
        except anthropic.APIConnectionError as e:
            raise LLMError("API Anthropic injoignable (réseau ou délai dépassé).") from e

        text = "".join(b.text for b in final.content if b.type == "text")
        if final.stop_reason == "refusal":
            raise LLMError("Le modèle a décliné la requête.")
        return Completion(
            text=text,
            stop_reason=final.stop_reason,
            input_tokens=final.usage.input_tokens,
            output_tokens=final.usage.output_tokens,
            model=final.model,
        )


@dataclass
class MockLLMClient:
    """LLM factice pour les tests : renvoie une réponse fixe ou calculée."""

    response: str | Callable[[str, str], str] = "Réponse factice (CS 25.1309 [1])."
    model: str = "mock"
    calls: list[tuple[str, str]] = field(default_factory=list)
    fail_with: str | None = None

    def generate(
        self, system: str, user: str, on_token: Callable[[str], None] | None = None
    ) -> Completion:
        self.calls.append((system, user))
        if self.fail_with:
            raise LLMError(self.fail_with)
        text = self.response(system, user) if callable(self.response) else self.response
        if on_token:
            for piece in _pieces(text):
                on_token(piece)
        return Completion(text=text, stop_reason="end_turn", model=self.model)


def _pieces(text: str, size: int = 12) -> Iterator[str]:
    for i in range(0, len(text), size):
        yield text[i : i + size]
