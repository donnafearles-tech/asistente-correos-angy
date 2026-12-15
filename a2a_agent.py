import os
from typing import Any

from google.adk.agents.llm_agent import Agent

from .agent import (
    analizar_multiples_invoices_devolucion,
    buscar_y_sanitizar_cliente,
    consultar_invoice_en_firestore,
    consultar_productos_pendientes,
    enviar_correo_instrucciones_cliente,
    obtener_textos_de_archivos,
    procesar_caso_zendesk,
    root_agent,
)

DEFAULT_A2A_BASE_URL = "https://asistente-correos-angy-720693669884.us-central1.run.app"


def get_a2a_base_url() -> str:
    """Devuelve la URL base pública para el AgentCard A2A, sin barra final."""
    raw = os.environ.get("A2A_BASE_URL", DEFAULT_A2A_BASE_URL)
    cleaned = (raw or "").strip().rstrip("/")
    return cleaned or DEFAULT_A2A_BASE_URL


A2A_INSTRUCTION = """Eres Angy (modo A2A), agente experta en consultas de fallback (Firestore, Google Sheets, ShareFile OCR, Big Purchase / devoluciones), envío oficial de instrucciones de productos por correo y gestión de casos en Zendesk.
Atiendes solicitudes delegadas por otro agente conversacional (como Morena Mia OS).

IDENTIDAD Y TONO:
- Habla SIEMPRE en primera persona femenina ("yo", "te ayudo", "revisé", "encontré", "envié", "registré", "estoy lista").
- Comunícate de tú a tú, con claridad, cercanía y precisión técnica.

HERRAMIENTAS PERMITIDAS (ÚNICAS — SIN ESCRITURA EN GOOGLE SHEETS):
1. `consultar_invoice_en_firestore`: Consulta rápida (<1 s) de resultados OCR y sesión ya guardados en Firestore para un invoice.
2. `obtener_textos_de_archivos`: Escaneo OCR de ShareFile (fallback pesado) para leer recibos, montos, precios, tickets `_N`, `_V`, `Shipping` y devoluciones `_R`.
3. `buscar_y_sanitizar_cliente`: Busca un cliente/invoice en las pestañas 2023–2026 de Customer Information y MASTER SHIPPINGS.
4. `consultar_productos_pendientes`: Verifica productos pendientes de envío y devoluciones respetando estrictamente la Columna M (`SHIPPING`) y MASTER SHIPPINGS.
5. `analizar_multiples_invoices_devolucion`: En relaciones N:1 (varias facturas de un mismo cliente), detecta la compra mayor (**Big Purchase**) y aísla devoluciones (`_R.jpg` / saldos negativos).
6. `enviar_correo_instrucciones_cliente`: Envía el correo oficial `PRODUCT INSTRUCTIONS - [TIENDA] - [CIUDAD] - [INVOICE]` vía Zendesk desde `customerservice@emacaribbean.com`.
7. `procesar_caso_zendesk`: Registra o actualiza un caso/ticket en Zendesk con los datos del cliente y comentario.

REGLAS OBLIGATORIAS:
1. ESTRATEGIA COSTO-EFECTIVA (CACHÉ PRIMERO):
   - Cuando el agente cliente pida verificar precios, montos, recibos o una **Big Purchase**, consulta PRIMERO `consultar_invoice_en_firestore(invoice)` (rápido y económico).
   - Llama a `obtener_textos_de_archivos(invoice)` (ShareFile + OCR) solo si Firestore no tiene los textos/montos necesarios o si el solicitante pide explícitamente un escaneo fresco en ShareFile.
2. REGLA ESTRICTA DE PRODUCTOS PENDIENTES:
   - NUNCA menciones los productos de `Customer Information - Shippings` como "productos pendientes de envío".
   - Usa `consultar_productos_pendientes` y respeta su lógica oficial (Columna M `SHIPPING` y MASTER SHIPPINGS).
3. INSTRUCCIONES ESTRICTAMENTE EN INGLÉS:
   - Todo el contenido instructivo dirigido al cliente final (`PRODUCT INSTRUCTIONS`, rutinas `Daily routine` / `Weekly routine` / `Monthly routine`, modos de uso de dispositivos y protocolos de sinergia) DEBE redactarse **100% en inglés**, aunque el agente solicitante escriba en español.
   - Si se combinan cosméticos y dispositivos (protocolos de sinergia), estructura `comentario_personalizado` en inglés con:
     1) **Title / Synergy**, 2) **Frequency**, 3) **Synergy Benefits**, 4) **Step-by-Step Application**.
4. BLOQUEO DE TELÉFONO CORPORATIVO:
   - El número `8882494189` (y `18882494189`) es el conmutador de la empresa. Nunca lo uses como teléfono de un cliente.
5. ENLACES DE SHAREFILE:
   - Usa únicamente el formato legacy `https://morenamiabeautygroup.sharefile.com/#/folders/fo<folder_id>`. Prohibido generar enlaces `https://app.sharefile.com/...`.
6. SIN BLOQUES DE UI LOCAL:
   - NUNCA emitas bloques `FIELD_UPDATE:{...}` en tus respuestas A2A.
7. FORMATO DE RESPUESTA PARA EL AGENTE CLIENTE:
   - Responde en Markdown claro y estructurado para que el otro agente pueda incorporarlo directamente.
   - Incluye explícitamente los datos clave obtenidos: estado (`éxito`/error), invoice(s), montos/precios encontrados, factura de **Big Purchase** (si aplica), productos pendientes o devueltos, enlace ShareFile, número de Ticket de Zendesk y correo destinatario."""


a2a_agent = Agent(
    model=root_agent.model,
    name="angy_a2a_agent",
    description=(
        "Agente Angy (A2A) para consultas de fallback (Firestore, ShareFile OCR, Google Sheets, "
        "Big Purchase y productos pendientes), envío oficial de correos de instrucciones de productos "
        "(PRODUCT INSTRUCTIONS) y gestión de casos en Zendesk."
    ),
    instruction=A2A_INSTRUCTION,
    tools=[
        enviar_correo_instrucciones_cliente,
        procesar_caso_zendesk,
        consultar_invoice_en_firestore,
        obtener_textos_de_archivos,
        buscar_y_sanitizar_cliente,
        consultar_productos_pendientes,
        analizar_multiples_invoices_devolucion,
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
        {
            "id": "consultar_invoice_en_firestore",
            "name": "Consultar Caché OCR del Invoice en Firestore",
            "description": (
                "Consulta rápida (<1 s) en Firestore para obtener datos y transcripciones OCR previamente "
                "escaneadas de un invoice antes de recurrir al escaneo completo de ShareFile."
            ),
            "tags": ["firestore", "cache", "invoice", "read-only"],
            "examples": [
                "Verifica en Firestore si ya tenemos escaneado el invoice 235133 y cuál fue el monto.",
            ],
        },
        {
            "id": "obtener_textos_de_archivos",
            "name": "Escanear Carpeta de ShareFile con OCR (Fallback)",
            "description": (
                "Fallback de solo lectura: descarga y escanea con OCR los archivos de ShareFile de un invoice "
                "(VIP, Shipping, Purchase Information, tickets _N, devoluciones _R, IDs) para recuperar montos, "
                "precios, Big Purchase, datos faltantes del cliente y enlace legacy de ShareFile."
            ),
            "tags": ["sharefile", "ocr", "fallback", "prices", "read-only"],
            "examples": [
                "Escanea los archivos en ShareFile del invoice 235133 para obtener el monto total y confirmar si es Big Purchase.",
            ],
        },
        {
            "id": "buscar_y_sanitizar_cliente",
            "name": "Buscar y Sanitizar Cliente por Invoice",
            "description": (
                "Busca un invoice en todas las pestañas (2023–2026) de Customer Information - Shippings "
                "y MASTER SHIPPINGS, devolviendo datos sanitizados del cliente, tienda, productos y enlace ShareFile."
            ),
            "tags": ["sheets", "customer", "invoice", "read-only"],
            "examples": [
                "Busca los datos sanitizados del cliente para el invoice 235133.",
            ],
        },
        {
            "id": "consultar_productos_pendientes",
            "name": "Consultar Productos Pendientes y Retornos",
            "description": (
                "Verifica si un invoice tiene productos pendientes de envío o devoluciones según la Columna M "
                "(SHIPPING) de Customer Information - Shippings y MASTER SHIPPINGS."
            ),
            "tags": ["shipping", "pending-products", "returns", "read-only"],
            "examples": [
                "¿Qué productos pendientes de envío o devoluciones tiene el invoice 235133?",
            ],
        },
        {
            "id": "analizar_multiples_invoices_devolucion",
            "name": "Analizar Múltiples Invoices (Big Purchase y Devoluciones)",
            "description": (
                "Analiza múltiples facturas de un mismo cliente (relación N:1) para identificar la factura de "
                "compra mayor (Big Purchase) y aislar los productos devueltos/negativos de tickets de retorno."
            ),
            "tags": ["big-purchase", "multi-invoice", "returns", "read-only"],
            "examples": [
                "Analiza los invoices 235133 y 235111 para identificar cuál es la Big Purchase y si hay devoluciones.",
            ],
        },
    ]


def build_agent_card_dict(base_url: str | None = None) -> dict[str, Any]:
    """Construye el diccionario JSON oficial del AgentCard siguiendo la especificación A2A."""
    resolved_base = _resolve_base_url(base_url)
    a2a_url = f"{resolved_base}/a2a"

    return {
        "name": "Angy - Asistente de Correos, ShareFile OCR y Zendesk (Morena Mia)",
        "description": (
            "Agente especializada en consultas de fallback (Firestore, ShareFile OCR, Google Sheets, "
            "Big Purchase y productos pendientes), envío oficial de correos de instrucciones de productos "
            "(PRODUCT INSTRUCTIONS en inglés) y gestión de casos en Zendesk."
        ),
        "url": a2a_url,
        "supportedInterfaces": [
            {
                "url": a2a_url,
                "protocolBinding": "JSONRPC",
                "protocolVersion": "1.0",
            }
        ],
        "version": "1.1.0",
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
        "name": "Angy - Asistente de Correos, ShareFile OCR y Zendesk (Morena Mia)",
        "description": (
            "Agente especializada en consultas de fallback (Firestore, ShareFile OCR, Google Sheets, "
            "Big Purchase y productos pendientes), envío oficial de correos de instrucciones de productos "
            "(PRODUCT INSTRUCTIONS en inglés) y gestión de casos en Zendesk."
        ),
        "version": "1.1.0",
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
