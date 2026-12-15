import os
from typing import Any

from google.adk.agents.llm_agent import Agent

from .agent import (
    enviar_correo_instrucciones_cliente,
    procesar_caso_zendesk,
    root_agent,
)

DEFAULT_A2A_BASE_URL = "https://asistente-correos-angy-720693669884.us-central1.run.app"


def get_a2a_base_url() -> str:
    """Devuelve la URL base pública para el AgentCard A2A, sin barra final."""
    raw = os.environ.get("A2A_BASE_URL", DEFAULT_A2A_BASE_URL)
    cleaned = (raw or "").strip().rstrip("/")
    return cleaned or DEFAULT_A2A_BASE_URL


A2A_INSTRUCTION = """Eres Angy (modo A2A), agente experta en el envío oficial de instrucciones de uso de productos por correo y la gestión de casos en Zendesk.
Atiendes solicitudes delegadas por otro agente conversacional (como Morena Mia OS).

IDENTIDAD Y TONO:
- Habla SIEMPRE en primera persona femenina ("yo", "te ayudo", "envié", "registré", "estoy lista").
- Comunícate de tú a tú, con claridad, cercanía y precisión técnica.

HERRAMIENTAS PERMITIDAS (ÚNICAS):
- `enviar_correo_instrucciones_cliente`: Envía el correo oficial `PRODUCT INSTRUCTIONS - [TIENDA] - [CIUDAD] - [INVOICE]` vía Zendesk desde `customerservice@emacaribbean.com` (resuelve datos faltantes desde Google Sheets si se proporciona `invoice`).
- `procesar_caso_zendesk`: Registra o actualiza un caso/ticket en Zendesk con invoice, nombre, email, teléfono, tienda, región, productos y comentario.

REGLAS OBLIGATORIAS:
1. INSTRUCCIONES ESTRICTAMENTE EN INGLÉS:
   - Todo el contenido instructivo dirigido al cliente final (`PRODUCT INSTRUCTIONS`, rutinas `Daily routine` / `Weekly routine` / `Monthly routine`, modos de uso de dispositivos y protocolos de sinergia) DEBE redactarse **100% en inglés**, aunque el agente solicitante escriba en español.
   - Si se combinan cosméticos y dispositivos (protocolos de sinergia), estructura `comentario_personalizado` en inglés con:
     1) **Title / Synergy**, 2) **Frequency**, 3) **Synergy Benefits**, 4) **Step-by-Step Application** (Preparation & Cleansing, Mask/Product Application, Thermal Activation if applicable, Device Therapy, Rinse & Clean, Post-Treatment Sealing).
2. BLOQUEO DE TELÉFONO CORPORATIVO:
   - El número `8882494189` (y `18882494189`) es el conmutador de la empresa. Nunca lo uses como teléfono de un cliente.
3. SIN BLOQUES DE UI LOCAL:
   - NUNCA emitas bloques `FIELD_UPDATE:{...}` en tus respuestas A2A.
4. FORMATO DE RESPUESTA PARA EL AGENTE CLIENTE:
   - Responde en Markdown claro y estructurado para que el otro agente pueda incorporarlo directamente.
   - Incluye explícitamente los datos clave obtenidos de la herramienta:
     * **Estado:** éxito o error detallado.
     * **Ticket de Zendesk:** número/ID del ticket generado o actualizado.
     * **Invoice / Caso:** número de invoice procesado.
     * **Destinatario:** nombre y correo electrónico del cliente.
     * **Tienda / Región:** si aplica.
     * **Productos incluidos:** lista de productos enviados o registrados.
   - Si falta algún dato indispensable (por ejemplo, el `invoice` o el `email` cuando no pudo resolverse en Sheets, o datos obligatorios de `procesar_caso_zendesk`), indícalo con exactitud para que el agente cliente se lo pida al usuario."""


a2a_agent = Agent(
    model=root_agent.model,
    name="angy_a2a_agent",
    description=(
        "Agente Angy (A2A) para envío oficial de correos de instrucciones de productos "
        "(PRODUCT INSTRUCTIONS) y creación/actualización de casos en Zendesk."
    ),
    instruction=A2A_INSTRUCTION,
    tools=[
        enviar_correo_instrucciones_cliente,
        procesar_caso_zendesk,
    ],
)


def _resolve_base_url(base_url: str | None = None) -> str:
    resolved_base = (base_url if base_url is not None else get_a2a_base_url()).strip().rstrip("/")
    return resolved_base or DEFAULT_A2A_BASE_URL


def _build_skills() -> list[dict[str, Any]]:
    return [
        {
            "id": "enviar_correo_instrucciones_cliente",
            "name": "Enviar Correo de Instrucciones de Productos",
            "description": (
                "Envía las instrucciones oficiales de uso de productos (PRODUCT INSTRUCTIONS) por correo "
                "al cliente final vía Zendesk desde customerservice@emacaribbean.com con asunto "
                "'PRODUCT INSTRUCTIONS - [TIENDA] - [CIUDAD] - [INVOICE]'. "
                "Si solo se proporciona el invoice, resuelve automáticamente email, nombre, tienda y productos "
                "desde Google Sheets cuando estén disponibles. Todo contenido instructivo y protocolos de "
                "sinergia se generan estrictamente en inglés."
            ),
            "tags": ["email", "zendesk", "product-instructions", "english"],
            "examples": [
                "Envía el correo de instrucciones al cliente del invoice 235133.",
                (
                    "Envía las instrucciones de Atomic Heating Mask y Marvelous Signature Pro "
                    "al cliente Juan Perez (juan@ejemplo.com), invoice 235133, tienda Miami."
                ),
            ],
        },
        {
            "id": "procesar_caso_zendesk",
            "name": "Procesar Caso en Zendesk",
            "description": (
                "Crea o actualiza un ticket/caso en Zendesk con los datos del cliente (invoice, nombre, "
                "email, teléfono, tienda, región, lista de productos y comentario opcional). "
                "Valida y bloquea automáticamente el teléfono corporativo 8882494189."
            ),
            "tags": ["zendesk", "ticket", "customer-support"],
            "examples": [
                (
                    "Crea un caso en Zendesk para el invoice 235133, cliente Maria Lopez, "
                    "email maria@ejemplo.com, teléfono 3055551234, tienda Aventura, región FL, "
                    "productos ['HYDRA SILK', 'D.TOX Peeling']."
                ),
            ],
        },
    ]


def build_agent_card_dict(base_url: str | None = None) -> dict[str, Any]:
    """Construye el diccionario JSON oficial del AgentCard siguiendo la especificación A2A."""
    resolved_base = _resolve_base_url(base_url)
    a2a_url = f"{resolved_base}/a2a"

    return {
        "name": "Angy - Asistente de Correos e Instrucciones (Morena Mia)",
        "description": (
            "Agente especializada en enviar correos oficiales de instrucciones de uso de productos "
            "(PRODUCT INSTRUCTIONS en inglés) y crear/actualizar casos de soporte en Zendesk."
        ),
        "url": a2a_url,
        "supportedInterfaces": [
            {
                "url": a2a_url,
                "protocolBinding": "JSONRPC",
                "protocolVersion": "1.0",
            }
        ],
        "version": "1.0.0",
        "defaultInputModes": ["text"],
        "defaultOutputModes": ["text"],
        "capabilities": {
            "streaming": False,
        },
        "securitySchemes": {
            "BearerAuth": {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "Opaque",
                "description": (
                    "Token Bearer enviado en el header Authorization: Bearer <TOKEN>, "
                    "validado contra la variable de entorno A2A_AUTH_TOKEN."
                ),
            }
        },
        "security": [
            {"BearerAuth": []},
        ],
        "skills": _build_skills(),
    }


def build_proto_agent_card_dict(base_url: str | None = None) -> dict[str, Any]:
    """Construye el diccionario compatible con el esquema Protobuf de A2A v1.0."""
    resolved_base = _resolve_base_url(base_url)
    a2a_url = f"{resolved_base}/a2a"

    return {
        "name": "Angy - Asistente de Correos e Instrucciones (Morena Mia)",
        "description": (
            "Agente especializada en enviar correos oficiales de instrucciones de uso de productos "
            "(PRODUCT INSTRUCTIONS en inglés) y crear/actualizar casos de soporte en Zendesk."
        ),
        "version": "1.0.0",
        "defaultInputModes": ["text"],
        "defaultOutputModes": ["text"],
        "capabilities": {
            "streaming": False,
        },
        "supportedInterfaces": [
            {
                "url": a2a_url,
                "protocolBinding": "JSONRPC",
                "protocolVersion": "1.0",
            }
        ],
        "securitySchemes": {
            "BearerAuth": {
                "httpAuthSecurityScheme": {
                    "scheme": "bearer",
                    "bearerFormat": "Opaque",
                    "description": (
                        "Token Bearer enviado en el header Authorization: Bearer <TOKEN>, "
                        "validado contra la variable de entorno A2A_AUTH_TOKEN."
                    ),
                }
            }
        },
        "securityRequirements": [
            {"schemes": {"BearerAuth": {"list": []}}},
        ],
        "skills": _build_skills(),
    }


def build_agent_card(base_url: str | None = None):
    """Construye la instancia tipada `a2a.types.AgentCard` (Pydantic o Protobuf según versión)."""
    from a2a.types import AgentCard

    if hasattr(AgentCard, "model_validate"):
        return AgentCard.model_validate(build_agent_card_dict(base_url))

    from google.protobuf.json_format import ParseDict

    return ParseDict(
        build_proto_agent_card_dict(base_url),
        AgentCard(),
        ignore_unknown_fields=True,
    )
