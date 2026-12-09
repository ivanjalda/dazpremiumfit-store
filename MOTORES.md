# Motores de DAZ Premium Fit — equipo «Podium» (BETELGEUSE → RIGEL)

Actualizado 2026-12-09. **80 motores reales**: 46 que ya tenía la web + 34 nuevos del equipo. De los nuevos, 20 empujan ventas o captación de clientes.

Un motor es una función real con un resultado medible (un archivo de `data/` o `equipo/estado/`). Nada de pruebas vacías.

## Motores nuevos del equipo (equipo/m_*.py → equipo/estado/<id>.md)

| # | Motor | Qué hace | Puesto | Fuente | Frecuencia | Ventas | Estado hoy |
|---|---|---|---|---|---|---|---|
| 47 | `alt_imagenes` | Revisa que cada foto de cada página tenga texto alternativo en el idioma de la página (inglés) y mide cuántas fichas ya llevan el alt reescrito. | Escaparate (SEO y catálogo) | p/*/index.html | diario | — | OK |
| 48 | `descripciones_calidad` | Detecta descripciones cortas, repetidas entre productos, cortadas a mitad de frase, en MAYÚSCULAS o con idioma mezclado. | Escaparate (SEO y catálogo) | catálogo | diario | — | OK |
| 49 | `enlaces_internos` | Mide cuántas páginas enlazan a cada ficha y localiza fichas huérfanas (nadie enlaza a ellas) y páginas de búsqueda sin enlaces desde la portada. | Escaparate (SEO y catálogo) | todas las páginas HTML del repositorio | semanal | sí | OK |
| 50 | `feeds_salud` | Valida los catálogos XML (feeds/catalogo-*.xml): campos obligatorios, precios, enlaces a la web propia, imágenes y que coincidan con el catálogo; detecta artículos sin imagen o con precio 0. | Escaparate (SEO y catálogo) | feeds/catalogo-en.xml, catalogo-es.xml | diario | sí | OK |
| 51 | `galeria_fotos` | Cuenta las fotos por producto: los que tienen una sola foto convierten peor; propone completar ángulos (frente, espalda, detalle, modelo). | Escaparate (SEO y catálogo) | catálogo (display_images) | semanal | — | OK |
| 52 | `huecos_palabras_clave` | Cruza categoría × color × género de TU catálogo con las páginas de búsqueda que ya existen y lista las búsquedas de EE. UU. sin página propia (ordenadas por cuántos productos las respaldan). | Escaparate (SEO y catálogo) | catálogo + títulos de shop/, colecciones/ | semanal | sí | OK |
| 53 | `landings_nuevas` | Escribe el borrador completo (título, h1, texto, FAQ y productos reales) de las 5 páginas de búsqueda con más respaldo de catálogo; quedan listas para publicar tras el visto bueno de calidad. | Escaparate (SEO y catálogo) | equipo/estado/huecos_palabras_clave + catálogo | semanal | sí | OK |
| 54 | `llms_robots` | Genera y mantiene /llms.txt (qué es la web, colecciones, políticas y productos destacados) y comprueba que robots.txt deja pasar a Google, Bing y a los rastreadores de asistentes de IA. | Escaparate (SEO y catálogo) | catálogo + config + robots.txt → llms.txt | diario | sí | OK |
| 55 | `merchant_atributos` | Puntúa cada producto por los atributos que exige Google para listados gratuitos (título, descripción, imagen, precio, marca, color, tallas, material, categoría) y lista lo que falta. | Escaparate (SEO y catálogo) | catálogo | diario | sí | OK |
| 56 | `seo_titulos_aplicar` | Aplica en vivo los títulos, descripciones y textos alternativos que reescribió la Dirección (RIGEL) solo si pasan los filtros de calidad (≤65 letras, 70-160, idioma, marca, precio actual, sin repetidos). | Escaparate (SEO y catálogo) | equipo/entrada_rigel/seo_titulos.json + catálogo → data/seo_aplicado.json | diario | sí | OK |
| 57 | `tallas_cobertura` | Mide qué productos tienen tabla de tallas y tallas listadas; sin guía de tallas suben las devoluciones y bajan las compras. | Escaparate (SEO y catálogo) | catálogo (size_chart, sizes) | semanal | — | OK |
| 58 | `traduccion_paridad` | Comprueba que cada producto tenga nombre y descripción en inglés y en español, que no sean el mismo texto copiado y que cada idioma esté realmente en su idioma. | Escaparate (SEO y catálogo) | catálogo | diario | — | OK |
| 59 | `contacto_marca` | Verifica que en todas las páginas y textos solo aparece el correo de la propia marca (nunca un correo personal de Gmail/Hotmail) y que la dirección postal legal está en las políticas. | Guardia | páginas HTML, assets/app.js, config | diario | — | OK |
| 60 | `imagenes_vivas` | Comprueba en vivo una muestra rotatoria de 40 fotos de producto (todo el catálogo cada pocos días): las que dan error desaparecen de la ficha y de los catálogos. | Guardia | catálogo + peticiones HTTP | diario | — | ERROR |
| 61 | `privacidad_coherencia` | Detecta qué servicios de terceros carga realmente la web (Firebase, Cloudflare, Google Fonts, Brevo, Stripe) y comprueba que las políticas de privacidad y cookies los nombran: lo que se dice debe ser lo que se hace. | Guardia | assets/app.js + páginas + policies/ | diario | — | OK |
| 62 | `salud_workflows` | Consulta la API de GitHub y cuenta las ejecuciones de las últimas 24 h por flujo: cuántas fallaron y cuál es el último fallo; es lo primero que se mira si algo se para. | Guardia | API de GitHub Actions (solo lectura) | diario | — | OK |
| 63 | `secretos_repo` | Busca en todos los archivos del repositorio (público) claves o tokens escritos por error: Stripe, GitHub, Telegram, Brevo, claves privadas; nunca imprime el secreto, solo archivo y tipo. | Guardia | archivos de texto del repositorio | diario | — | OK |
| 64 | `cobro_publico` | Comprueba en cada ficha publicada que existe el botón «Comprar» con enlace seguro de Stripe y que coincide con el del catálogo; deja una prueba legible (data/cobro_publico.json) de que la tienda sí cobra. | Observatorio | p/*/index.html + catálogo | diario | — | OK |
| 65 | `historial_catalogo` | Guarda cada día cuántos productos hay a la venta por categoría y cuántos entraron o salieron: la curva real de crecimiento de la tienda. | Observatorio | catálogo + equipo/memoria | diario | — | OK |
| 66 | `sitemap_cobertura` | Compara sitemap.xml con las páginas reales: fichas que faltan en el mapa, direcciones del mapa que ya no existen, fechas viejas y que robots.txt lo apunte. | Observatorio | sitemap.xml + p/ + robots.txt | diario | — | OK |
| 67 | `telemetria_visitas` | Verifica de punta a punta que la web mide visitas: token de Cloudflare Web Analytics (sin cookies), script cargado en portada y fichas, Firebase y datos recientes; avisa si algo está desconectado. | Observatorio | config analytics + assets/app.js + data/store_analytics.json + medicion | diario | — | OK |
| 68 | `captacion_formulario` | Comprueba que el formulario de suscripción (Brevo) está configurado, que su dirección responde y que aparece en la portada y en las fichas; sin formulario no se captan clientes. | Salón de Ventas | config (newsletter) + páginas + petición al formulario | diario | sí | OK |
| 69 | `creadores_alianzas` | Redacta mensajes personalizados de colaboración (canje de producto o afiliación) por segmento de creador y lista directorios/medios donde pedir inclusión, usando la lista de la Dirección. | Salón de Ventas | catálogo + entrada_rigel (micro_creadores, directorios_alianzas) | semanal | sí | OK |
| 70 | `cro_fichas` | Revisa lo que ve un cliente en cada ficha (botón de comprar visible, precio, tallas, envío, devolución, foto, confianza) y puntúa de 0 a 10; lista las 10 fichas más débiles. | Salón de Ventas | p/*/index.html | diario | sí | OK |
| 71 | `empuje_semana` | Elige los 12 productos que merecen más empuje esta semana: puntuación de atractivo, novedad, foto real, margen y variedad de categorías; los envía a las redes y al correo como lista (no publica). | Salón de Ventas | catálogo + entrada_rigel/empujar_esta_semana.json + medición propia | diario | sí | OK |
| 72 | `fechas_clave` | Calcula cuántos días faltan para cada fecha de compra fuerte en EE. UU. y la fecha límite de pedido para llegar a tiempo (con los plazos reales de confección y entrega de la web). | Salón de Ventas | fecha actual + plazos de envío de la web | diario | sí | OK |
| 73 | `ganchos_tiktok` | Escribe ganchos y guiones de 15 s en inglés para los productos que aún no tienen guion (los de la Dirección se respetan) con los formatos que mejor funcionan: POV, 3 formas de llevarlo, regalo, detrás de cámaras. | Salón de Ventas | catálogo + entrada_rigel/tiktok_reels_ganchos.md | diario | sí | OK |
| 74 | `pagina_404` | Mantiene una página 404 con la marca que, en vez de dejar al cliente en un callejón sin salida, le enseña los productos más fuertes y la tienda (se publica en vivo: es un archivo nuevo y no toca nada existente). | Salón de Ventas | catálogo → 404.html | diario | sí | OK |
| 75 | `paquetes_cruzadas` | Propone «completa el look» y packs de 2 piezas de la misma ocasión comprobando el margen real con la comisión de Stripe (2,9 % + 0,30 $); si el margen no da, propone regalo de envío rápido en lugar de descuento. | Salón de Ventas | catálogo (precio, coste) + entrada_rigel/paquetes_propuestos.json | diario | sí | OK |
| 76 | `pines_pinterest` | Prepara los pines de la semana (tablero, título, descripción con palabra clave, enlace con UTM) con las reglas de la Dirección y el filtro de calidad de fotos; nada se publica sin el aviso de Telegram. | Salón de Ventas | catálogo + entrada_rigel/pinterest_plan.json + data/redes_calidad.json | diario | sí | OK |
| 77 | `precios_coherencia` | Compara cada precio con la mediana de su categoría y con el coste real (Stripe incluido): señala precios atípicos y pérdidas. Solo propone; nunca cambia un precio. | Salón de Ventas | catálogo (precio, coste) | diario | sí | OK |
| 78 | `respuestas_foros` | Prepara respuestas honestas y útiles (con aviso de que somos la marca, sin enlaces forzados) a las preguntas típicas de Reddit/Quora de este sector; las publica una persona. | Salón de Ventas | preguntas tipo del sector + catálogo | semanal | sí | ERROR |
| 79 | `secuencias_brevo` | Actualiza los borradores de Brevo (bienvenida, carrito abandonado, recompra a 45/90/180 días) con los productos más fuertes de hoy y las condiciones reales de la web; no envía nada. | Salón de Ventas | catálogo + config (cupón, envío) + entrada_rigel | semanal | sí | ERROR |
| 80 | `utm_canales` | Genera la hoja de enlaces con etiquetas UTM (Pinterest, TikTok, Instagram, correo, foros, creadores) para los 20 productos más fuertes: así Cloudflare y las medidas saben de dónde viene cada visita. | Salón de Ventas | catálogo | semanal | sí | ERROR |

## Motores que ya tenía la web (scripts/)

| # | Motor | Qué hace | Estado |
|---|---|---|---|
| 1 | `ai_vision.py` | DAZ Premium Fit — Lector de fotos con inteligencia artificial (Gemini, capa gratuita).  Mira las fotos de un producto y devuelve:   - qué es cada foto | activo |
| 2 | `alertas_proveedor.py` | DAZ Premium Fit — MOTOR 42: ALERTAS DEL PROVEEDOR (una vez al día, solo Python estándar).  Guarda cada día en data/proveedores_historial.json el coste | activo |
| 3 | `analitica.py` | DAZ Premium Fit — ANALÍTICA PROPIA (una vez al día, solo Python estándar). APAGADA hasta el sí del dueño.  Qué hace, solo si data/config.json → "anali | apagado (la medición se hace ahora con Cloudflare Web Analytics sin cookies; no cuenta) |
| 4 | `aprobacion.py` | APROBACIÓN DEL DUEÑO POR TELEGRAM (productos nuevos) Y PUBLICACIÓN AUTOMÁTICA EN REDES CON «NO PUBLICAR».  - Productos: cada producto nuevo que pasa e | activo |
| 5 | `asistente.py` | ASISTENTE de la tienda por Telegram. Es la "voz" de todos los motores (médico, curador, mejora diaria, mejora de la web, reunión semanal, informe). Le | activo |
| 6 | `atencion_cliente.py` | ATENCIÓN AL CLIENTE de DAZ Premium Fit (inglés y español), por el mismo bot de Telegram de la tienda.  - Un cliente escribe al bot (desde el chat de l | activo |
| 7 | `auditoria_externa.py` | AUDITORÍA DE TODO LO PUBLICADO FUERA (punto 25 del plan). Corre cada hora con el médico y avisa una vez al día.  Revisa lo que ven Google Merchant, Bi | activo |
| 8 | `autonomous_store_engine.py` | DAZ Premium Fit — Motor autónomo de la tienda (solo Python estándar, sin instalar nada).  Qué hace cada vez que se ejecuta (GitHub Actions lo lanza ca | activo |
| 9 | `bot_loop.py` | BOT DE TELEGRAM SIEMPRE ESCUCHANDO (unos 50 minutos por vuelta; al terminar se vuelve a lanzar solo).  - Botones ✅ / ❌ de productos nuevos → guarda tu | activo |
| 10 | `brand_reel.py` | Vídeo de marca vertical (Reels / TikTok / Shorts) hecho solo, con FFmpeg.  Mezcla, en unos 15 segundos:   1. Tres planos de vídeo de stock gratuitos ( | activo |
| 11 | `calendario_campanas.py` | DAZ Premium Fit — Motor 45: calendario de campañas de EE. UU. (una vez al día).  Guarda el calendario fijo en data/calendario.json y cada día decide l | activo |
| 12 | `calidad.py` | MOTOR DE CALIDAD de DAZ Premium Fit (cada hora, después del curador y antes de publicar la web).  Revisa cada producto ANTES de que se vea en la tiend | activo |
| 13 | `competencia_diaria.py` | Motor 5 — Mejora diaria con ESTUDIO DE LA COMPETENCIA (una vez al día).  Lee SOLO páginas públicas de tres competidores de EE. UU. (Gymshark, YoungLA, | activo |
| 14 | `curador.py` | CURADOR de la tienda (cada hora, antes del médico). Es el "jefe de sala" que deja cada sección perfecta:   1. Cada prenda en SU sección, según el TIPO | activo |
| 15 | `daily_fashion_mailer.py` | DAZ Premium Fit — Correo diario de novedades (solo Python estándar).  Envía una vez al día, a través de Brevo (plan gratuito), una campaña a cada list | activo |
| 16 | `daily_report.py` | DAZ Premium Fit — Informe diario para ti por Telegram (solo Python estándar).  Cada mañana te llega:   - ventas e ingresos de ayer y de los últimos 30 | activo |
| 17 | `design_factory.py` | DAZ Premium Fit — Fábrica de productos a partir de tus diseños (solo Python estándar).  Tú solo pones el diseño:   - lo subes a la carpeta disenos/    | activo |
| 18 | `design_studio.py` | DAZ Premium Fit — Estudio de diseño deportivo automático (gratis: solo Python + Pillow).  Cada día crea diseños ORIGINALES de la marca y los deja en l | activo |
| 19 | `doctor.py` | Motor de mantenimiento ("el médico de la tienda"). Se ejecuta cada hora, al final de todo.  Revisa la tienda entera, ARREGLA SOLO lo que se puede arre | activo |
| 20 | `dpf_settings.py` | DPF — Ajustes de tienda deportiva que se aplican solos en cada vuelta (gestor de tienda).  Mantiene en data/config.json:   - store_rules: solo ropa y  | activo |
| 21 | `dpf_stripe_links.py` | DAZ Premium Fit — Botones de pago automáticos con Stripe (solo Python estándar).  Para cada producto (y cada talla/color/sabor) que todavía no tenga b | activo |
| 22 | `enlaces_rotos.py` | MOTOR 39 · ENLACES ROTOS (una vez al día, con el médico).  Revisa TODAS las páginas publicadas (portada, fichas p/, páginas de búsqueda shop/ y es/, p | activo |
| 23 | `equilibrio_catalogo.py` | DAZ Premium Fit — MOTOR 43: EQUILIBRIO DEL CATÁLOGO (una vez al día, solo Python estándar).  Cuenta lo que hay A LA VISTA (available y no hidden) por  | activo |
| 24 | `feeds_and_pages.py` | DAZ Premium Fit — Escaparates gratis en todas partes (solo Python estándar).  Genera solo, cada hora:   1. Una página propia para cada pieza:  /p/<cód | activo |
| 25 | `fichas_plataformas.py` | DAZ Premium Fit — Fichas preparadas para las plataformas de venta (punto 32).  Cada día lee data/products.json y, con SOLO las piezas que están a la v | activo |
| 26 | `indexnow.py` | IndexNow: avisa gratis a Bing (y a Yandex, Seznam, Naver…) de las páginas nuevas de dazpremiumfit.com.  Uso en publicar-web.yml:   python3 scripts/ind | activo |
| 27 | `informe_diario.py` | INFORME DIARIO por Telegram (una vez al día, a partir de las 21:00 hora de España), al bot de CADA marca.  Cuenta en un solo mensaje todo lo que pasó  | activo |
| 28 | `landing_pages.py` | Páginas de búsqueda (captación en EE. UU.) en inglés y español.  Cada página responde a una búsqueda real de clientes de EE. UU. (p. ej. «women's gym  | activo |
| 29 | `margen_real.py` | DAZ Premium Fit — MOTOR 41: MARGEN REAL (una vez al día, solo Python estándar).  Calcula el beneficio REAL de cada pieza a la venta (available y no hi | activo |
| 30 | `mejora_diaria.py` | Motor de mejora diaria. Se ejecuta en cada pasada horaria, pero trabaja UNA vez al día.  Cada día:   1. Mide la tienda: productos en la web, novedades | activo |
| 31 | `mejora_web.py` | Motor de MEJORA DE LA WEB (una vez al día). Distinto del médico (que busca y arregla errores).  Cada día un "director de tienda" de IA mira los datos  | activo |
| 32 | `meta_publisher.py` | DAZ Premium Fit — Publicación automática en Instagram y en la página de Facebook (y deja el turno listo para Threads y TikTok, que publican lo mismo). | activo |
| 33 | `order_router.py` | DAZ Premium Fit — Pedidos automáticos (solo Python estándar). Se ejecuta cada hora.    1. Mira en Stripe las compras pagadas de los últimos 3 días.    | activo |
| 34 | `portada_es.py` | MOTOR 47 · PORTADA EN ESPAÑOL REAL (/es/).  La web es bilingüe, pero el español solo se activaba con JavaScript (?lang=es): Google y el HTML del servi | activo |
| 35 | `redes_variedad.py` | DAZ Premium Fit — Motor 46: variedad de lo publicado en redes (una vez al día).  Lee data/meta_publisher.json (log de turnos con sus ids) y mira los ú | activo |
| 36 | `retirada.py` | DAZ Premium Fit — RETIRADA de productos que no venden (una vez al día, solo Python estándar).  Cómo funciona (mismo patrón que «🚫 No publicar»):   1.  | activo |
| 37 | `reunion.py` | Reunión automática de dirección (una vez por semana, los lunes; o si han pasado 7 días).  Un "comité" de IA (director creativo, marketing, ventas y at | activo |
| 38 | `revision_redes.py` | REVISIÓN AUTOMÁTICA de cada publicación de redes de DAZ Premium Fit (Instagram, Facebook, Threads y TikTok).  Antes de que una publicación te llegue a | activo |
| 39 | `seo_fichas.py` | DAZ Premium Fit — Motor 44: revisión SEO de todas las fichas y páginas de búsqueda (una vez al día).  Revisa p/*/index.html, shop/*/ y es/*/:   título | activo |
| 40 | `social_media_factory.py` | DAZ Premium Fit — Fábrica diaria de contenido para redes (Python estándar + FFmpeg).  Cada día prepara, en español y en inglés:   - Un vídeo vertical  | activo |
| 41 | `social_studio.py` | Estudio de imagen para redes (DAZMOND · DPF · Valmont).  Convierte la foto de un producto en una pieza "de campaña" al estilo de las grandes casas: -  | activo |
| 42 | `telegram_inbox.py` | DAZ Premium Fit — Buzón del bot de Telegram (solo Python estándar).  Desde el móvil, le mandas al bot:    1) PRODUCTOS de POPCUSTOMS, Inkpod o Interes | activo |
| 43 | `tendencias.py` | DAZ Premium Fit — Motor de TENDENCIAS (una vez al día, solo Python estándar).  Qué hace:   1. Lee páginas PÚBLICAS de novedades («new arrivals», hombr | activo |
| 44 | `threads_publisher.py` | Threads de DAZ Premium Fit (@dpf_dazpremiumfit): publica lo mismo que acaba de salir en Facebook/Instagram.  - Se ejecuta después de meta_publisher.py | activo |
| 45 | `tiktok_publisher.py` | TikTok de DAZ Premium Fit: publica un vídeo vertical de marca (con el logo) con los productos del turno.  - Se ejecuta después de meta_publisher.py, u | activo |
| 46 | `velocidad_web.py` | MOTOR 40 · VELOCIDAD DE LA WEB (una vez al día, con el médico).  Mide lo que pesa cada tipo de página antes de que el cliente vea algo (HTML + JavaScr | activo |
| 47 | `vigilante.py` | DPF — Vigilante: revisa la tienda cada hora y CORRIGE solo lo que puede arreglar con seguridad.  Se ejecuta después del motor de la tienda y antes de  | activo |
| 48 | `viralidad.py` | DAZ Premium Fit — Motor de viralidad (punto 24 del plan). APAGADO hasta que el dueño diga que sí.  Una vez al día, y solo si data/config.json → "viral | apagado hasta el sí del dueño (no cuenta) |

Los motores «apagado», «heredado» o «parado» no cuentan para los 80.

— Podium · Dirección del equipo, equipo de BETELGEUSE (DAZ Premium Fit)
