# Motores de DAZ Premium Fit

> Desde el 09/12/2026 la lista completa y al día (80 motores reales, con el equipo «Podium») está en `MOTORES.md` en la raíz del repositorio. Esta página queda como historia de los 46 primeros.

Un motor es una función real del negocio que trabaja sola, con un resultado que se puede medir en un archivo de `data/` o en la web. Esta lista se comprueba a mano en cada vuelta y la verifica el vigilante del CEO.

Actualizado el 08/12/2026. Hay **46 motores activos** y 2 programados apagados hasta el sí del dueño (viralidad y analítica), 2 heredados de la mudanza y 1 parado a propósito.

## Los 10 obligatorios

| N.º | Función | Motores que la cumplen |
|---|---|---|
| 1 | Dirección | 1 |
| 2 | Operaciones | 2-8 |
| 3 | Calidad antes de publicar | 9-14 |
| 4 | Mantenimiento y reparación | 15-17 |
| 5 | Mejora diaria con competencia | 18-22 |
| 6 | SEO y buscadores | 23-26 |
| 7 | Redes con veto | 27-31 |
| 8 | Ventas y cobros | 32-34 |
| 9 | Atención al cliente | 35-36 |
| 10 | Analítica e informes | 37-38 |

## Lista completa

| # | Motor | Qué hace | Archivo | Cuándo | Dónde se mide |
|---|---|---|---|---|---|
| 1 | Director | informa del estado a YARVIS | yarvis/director.py | cada 3 h | yarvis/estado.json |
| 2 | Tienda autónoma | catálogo, precios con suelo, etiquetas con datos reales, campañas | autonomous_store_engine.py | cada hora y diario | data/store_analytics.json, data/products.json |
| 3 | Fábrica de diseños | crea prendas nuevas con las plantillas de la marca | design_factory.py | cada hora | data/disenos.json |
| 4 | Estudio de diseño | diseños propios por línea (tigre y conejita) | design_studio.py | cada hora | data/design_studio.json |
| 5 | Enrutador de pedidos | pago → taller sin duplicados → correo al cliente | order_router.py | cada hora | data/pedidos_procesados.json |
| 5b | Vigilante de pedidos | avisa si faltan llaves, la tienda de Printify/Printful falla, hay pagos sin enviar o el motor horario no corre | vigilante_pedidos.py | cada hora | data/vigilante_pedidos.json |
| 6 | Escaparates | páginas de producto y catálogos de Google, Bing, Pinterest y Meta | feeds_and_pages.py | cada hora | feeds/catalogo-*.xml |
| 7 | Fichas de plataformas | Amazon, Walmart, Target, eBay y TikTok Shop | fichas_plataformas.py | diario | data/fichas_plataformas.json |
| 8 | Ajustes de tienda | reglas de tienda deportiva | dpf_settings.py | en cada vuelta | data/config.json → store_rules |
| 9 | Curador | cada prenda en su sección, sin duplicados | curador.py | cada hora | data/curador.json |
| 10 | Calidad e imagen premium | nota de atractivo de 7 criterios, mínimo 7; oculta sin borrar | calidad.py | cada hora | data/calidad.json → atractivo |
| 11 | Lector de fotos con IA | tipo, color y tabla de tallas leídos de las fotos | ai_vision.py | al entrar un producto | campos ai_* y size_chart |
| 12 | Revisión de redes | ninguna publicación sale sin pasar la revisión | revision_redes.py | antes de publicar | data/aprobaciones.json |
| 13 | Aprobación con veto | botones ✅/❌ y «🚫 No publicar» | aprobacion.py | cada hora | data/aprobaciones.json |
| 14 | Auditoría externa | catálogos y redes: lo que no está perfecto sale fuera | auditoria_externa.py | cada hora | data/auditoria.json |
| 15 | Médico y guardián | arregla fallos y relanza los motores atrasados | doctor.py | cada hora | data/medico.json, data/guardian.json |
| 16 | Vigilante | revisa la tienda publicada y avisa | vigilante.py | cada hora | data/vigilante.json |
| 17 | Bandeja de Telegram | órdenes del dueño por mensaje | telegram_inbox.py | cada hora | data/telegram_state.json |
| 18 | Competencia diaria | Gymshark, YoungLA y Alphalete: envío, promociones, precios y novedades | competencia_diaria.py | diario | data/competencia.json |
| 19 | Tendencias | colores, prendas y temas en alza, sin marcas | tendencias.py | diario | data/tendencias.json |
| 20 | Mejora diaria | fichas con IA y más vendidos arriba | mejora_diaria.py | diario | data/mejora.json |
| 21 | Mejora de la web | portada y secciones destacadas | mejora_web.py | diario | data/web_tuning.json |
| 22 | Reunión semanal | comité de IA con ideas de mejora | reunion.py | semanal | data/reuniones/ |
| 23 | Páginas de búsqueda | 20 páginas en inglés y español | landing_pages.py | diario | shop/, es/ |
| 24 | IndexNow | avisa a Bing de cada página nueva | indexnow.py | en cada publicación | registro del flujo |
| 25 | Publicación de la web | sube la web | publicar-web.yml | al cambiar | GitHub Pages |
| 26 | Mapa del sitio y robots | Googlebot permitido; sitemap leído en Search Console | feeds_and_pages.py | diario | sitemap.xml |
| 27 | Fábrica de contenidos | piezas diarias de redes | social_media_factory.py | diario | out/ |
| 28 | Estudio de redes | tarjetas de marca con recorte limpio | social_studio.py, brand_reel.py | al publicar | data/meta_publisher.json |
| 29 | Meta | Instagram y Facebook con veto | meta_publisher.py | 2 veces al día | data/meta_publisher.json |
| 30 | Threads | publicación y renovación de la llave | threads_publisher.py | 2 veces al día | data/threads.json |
| 31 | TikTok | vídeo diario (espera la aprobación de la app) | tiktok_publisher.py | diario | data/tiktok_token.enc |
| 32 | Enlaces de pago | enlaces de Stripe de la tienda (solo con permiso) | dpf_stripe_links.py | al cambiar | data/products.json |
| 33 | Correo diario | escaparate diario por Brevo | daily_fashion_mailer.py | diario | registro del flujo |
| 34 | Retirada con veto | propone retirar lo que no vende; «🚫 No retirar» | retirada.py | diario | data/retirada.json |
| 35 | Asistente «Coach DPF» | dudas, elegir producto, talla y paso a persona | assets/chat.js | siempre | docs/asistente-respuestas-tipo.md |
| 36 | Bot de clientes | responde en Telegram y pasa al dueño lo que no sabe | bot_loop.py, atencion_cliente.py | cada 30 min | data/bot_loop.json |
| 37 | Informe diario | resumen al dueño a partir de las 21:00 | informe_diario.py, daily_report.py | diario | data/informe.json |
| 38 | Asistente del dueño | contesta con datos reales por Telegram | asistente.py | al escribirle | data/journal.json |
| 39 | Enlaces rotos | cada enlace interno, foto y script de todas las páginas y del mapa del sitio | enlaces_rotos.py | diario | data/enlaces.json |
| 40 | Velocidad | peso de cada página tipo contra el presupuesto de móvil | velocidad_web.py | diario | data/velocidad.json |
| 41 | Margen real | beneficio real por pieza, suscripción y pedido (peor envío + Stripe) | margen_real.py | diario | data/margenes.json |
| 42 | Alertas del proveedor | subidas de coste o envío y piezas que el proveedor deja de dar | alertas_proveedor.py | diario | data/alertas_proveedor.json |
| 43 | Equilibrio del catálogo | huecos por línea y tipo; prioriza el estudio de diseño | equilibrio_catalogo.py | diario | data/prioridades_diseno.json |
| 44 | SEO de fichas | título, descripción, h1, fotos, hreflang y JSON-LD de 173 páginas | seo_fichas.py | diario | data/seo_fichas.json |
| 45 | Calendario de campañas | campaña de EE. UU. con plazos de entrega honestos, sin descuentos | calendario_campanas.py | diario | data/calendario.json, web_tuning.json → campana |
| 46 | Variedad en redes | no repetir piezas en 14 días y equilibrar líneas | redes_variedad.py | diario | data/redes_variedad.json |
| — | Viralidad (apagado) | aprende hora, gancho y formato ganadores | viralidad.py | diario al encender | data/viralidad.json |
| — | Analítica con consentimiento (apagada) | embudo, más vistos y previsión semanal | analitica.py | diario al encender | data/analitica.json |

## Heredados y parados

- **shopify_import.py** y **mirror_shopify_images.py** son de la mudanza desde Shopify, que ya está cerrada. Quedan en la vuelta horaria por seguridad, pero no cuentan como motores.
- **importar_dazmond.py** está parado: no está en ningún flujo, por la regla de no mezclar negocios. No se enciende.

## Próximos motores, hacia 50 y luego 70

Cada uno se suma solo cuando funcione y se pueda medir:
1. Recuperación de carritos abandonados.
2. Reseñas reales tras la primera venta (autorizaciones).
5. Fechas de temporada (calendario de campañas).
6. Pines diarios de Pinterest (autorizaciones).
7. Previsión de ventas.
8. Margen real por pedido.
9. Recompra de suplementos.
10. Pruebas A/B de la portada.
11. Ganadores por talla y color.
12. Alertas de proveedor (precio o falta de existencias).
