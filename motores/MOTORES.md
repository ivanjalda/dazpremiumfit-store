# MOTORES — DAZ Premium Fit

Equipo **Equipo de Motores · DAZ Premium Fit**. Total: **72 motores reales** de la fábrica (tope 200). Corren juntos cada noche (`motores/ejecutar.py`, workflow `fabrica-motores.yml`). Trabajan solo dentro de este negocio; no tocan precios ni pagos y no publican nada solos.

| # | Motor | Rol | Qué vigila | Frecuencia | Último estado |
|---|---|---|---|---|---|
| 1 | datos_frescos | Analista de Datos | Datos que llevan demasiado tiempo sin actualizarse | diaria | ok · Los datos con fecha están frescos (<=10 días) |
| 2 | datos_validos | Analista de Datos | Archivos de datos con JSON válido | diaria | ok · Todos los data/*.json son JSON válido |
| 3 | duplicados_producto | Analista de Datos | Productos con identificador repetido | semanal | pendiente ·  |
| 4 | enlaces_externos_https | Ingeniería Web | Enlaces que usan http:// en vez de https:// | semanal | ok · Ningún enlace usa http:// inseguro |
| 5 | enlaces_rotos_about | Ingeniería Web | Enlaces internos rotos en la sección about | diaria | ok · Sin enlaces internos rotos en about |
| 6 | enlaces_rotos_contact | Ingeniería Web | Enlaces internos rotos en la sección contact | diaria | ok · Sin enlaces internos rotos en contact |
| 7 | enlaces_rotos_equipo | Ingeniería Web | Enlaces internos rotos en la sección equipo | diaria | ok · Sin enlaces internos rotos en equipo |
| 8 | enlaces_rotos_es | Ingeniería Web | Enlaces internos rotos en la sección es | diaria | aviso · 9 enlaces internos rotos en es |
| 9 | enlaces_rotos_find | Ingeniería Web | Enlaces internos rotos en la sección find | diaria | ok · Sin enlaces internos rotos en find |
| 10 | enlaces_rotos_p | Ingeniería Web | Enlaces internos rotos en la sección p | diaria | ok · Sin enlaces internos rotos en p |
| 11 | enlaces_rotos_policies | Ingeniería Web | Enlaces internos rotos en la sección policies | diaria | ok · Sin enlaces internos rotos en policies |
| 12 | enlaces_rotos_raiz | Ingeniería Web | Enlaces internos rotos en la sección (raíz) | diaria | ok · Sin enlaces internos rotos en (raíz) |
| 13 | enlaces_rotos_shop | Ingeniería Web | Enlaces internos rotos en la sección shop | diaria | aviso · 9 enlaces internos rotos en shop |
| 14 | enlaces_rotos_tiktok | Ingeniería Web | Enlaces internos rotos en la sección tiktok | diaria | ok · Sin enlaces internos rotos en tiktok |
| 15 | favicon | Ingeniería Web | Favicon declarado en todas las páginas | mensual | pendiente ·  |
| 16 | feed_valido | Analista de Datos | Feeds RSS/Atom con XML válido | semanal | pendiente ·  |
| 17 | fichas_completas | Analista de Conversión | Fichas de producto completas (nombre, descripción, imagen) | diaria | aviso · 1445 productos con ficha incompleta |
| 18 | h1_unico_about | Jefa de SEO | Un H1 único por página en la sección about | semanal | pendiente ·  |
| 19 | h1_unico_contact | Jefa de SEO | Un H1 único por página en la sección contact | semanal | pendiente ·  |
| 20 | h1_unico_equipo | Jefa de SEO | Un H1 único por página en la sección equipo | semanal | pendiente ·  |
| 21 | h1_unico_es | Jefa de SEO | Un H1 único por página en la sección es | semanal | pendiente ·  |
| 22 | h1_unico_find | Jefa de SEO | Un H1 único por página en la sección find | semanal | ok · Un H1 por página en find |
| 23 | h1_unico_p | Jefa de SEO | Un H1 único por página en la sección p | semanal | aviso · 1 páginas sin un H1 único en p |
| 24 | h1_unico_policies | Jefa de SEO | Un H1 único por página en la sección policies | semanal | ok · Un H1 por página en policies |
| 25 | h1_unico_raiz | Jefa de SEO | Un H1 único por página en la sección (raíz) | semanal | pendiente ·  |
| 26 | h1_unico_shop | Jefa de SEO | Un H1 único por página en la sección shop | semanal | ok · Un H1 por página en shop |
| 27 | h1_unico_tiktok | Jefa de SEO | Un H1 único por página en la sección tiktok | semanal | ok · Un H1 por página en tiktok |
| 28 | img_alt_about | Ingeniería Web | Imágenes con texto alternativo en la sección about | semanal | ok · Todas las imágenes con alt en about |
| 29 | img_alt_contact | Ingeniería Web | Imágenes con texto alternativo en la sección contact | semanal | pendiente ·  |
| 30 | img_alt_equipo | Ingeniería Web | Imágenes con texto alternativo en la sección equipo | semanal | pendiente ·  |
| 31 | img_alt_es | Ingeniería Web | Imágenes con texto alternativo en la sección es | semanal | pendiente ·  |
| 32 | img_alt_find | Ingeniería Web | Imágenes con texto alternativo en la sección find | semanal | pendiente ·  |
| 33 | img_alt_p | Ingeniería Web | Imágenes con texto alternativo en la sección p | semanal | pendiente ·  |
| 34 | img_alt_policies | Ingeniería Web | Imágenes con texto alternativo en la sección policies | semanal | ok · Todas las imágenes con alt en policies |
| 35 | img_alt_raiz | Ingeniería Web | Imágenes con texto alternativo en la sección (raíz) | semanal | pendiente ·  |
| 36 | img_alt_shop | Ingeniería Web | Imágenes con texto alternativo en la sección shop | semanal | pendiente ·  |
| 37 | img_alt_tiktok | Ingeniería Web | Imágenes con texto alternativo en la sección tiktok | semanal | pendiente ·  |
| 38 | jsonld_about | Jefa de SEO | Datos estructurados (schema.org) en la sección about | semanal | aviso · 1 páginas sin datos estructurados en about |
| 39 | jsonld_contact | Jefa de SEO | Datos estructurados (schema.org) en la sección contact | semanal | aviso · 1 páginas sin datos estructurados en contact |
| 40 | jsonld_equipo | Jefa de SEO | Datos estructurados (schema.org) en la sección equipo | semanal | aviso · 1 páginas sin datos estructurados en equipo |
| 41 | jsonld_es | Jefa de SEO | Datos estructurados (schema.org) en la sección es | semanal | ok · Datos estructurados presentes en es |
| 42 | jsonld_find | Jefa de SEO | Datos estructurados (schema.org) en la sección find | semanal | ok · Datos estructurados presentes en find |
| 43 | jsonld_p | Jefa de SEO | Datos estructurados (schema.org) en la sección p | semanal | aviso · 1 páginas sin datos estructurados en p |
| 44 | jsonld_raiz | Jefa de SEO | Datos estructurados (schema.org) en la sección (raíz) | semanal | aviso · 3 páginas sin datos estructurados en (raíz) |
| 45 | lang_html | Cumplimiento y Transparencia | Atributo lang en <html> de todas las páginas | mensual | pendiente ·  |
| 46 | metas_duplicadas | Jefa de SEO | Meta descripciones repetidas en varias páginas | semanal | pendiente ·  |
| 47 | precios_sanos | Analista de Datos | Precios del catálogo dentro de un rango coherente (solo aviso) | diaria | aviso · 1445 productos con precio dudoso (solo aviso: no se cambia ningún precio ni Stripe) |
| 48 | robots_sitemap | Cumplimiento y Transparencia | robots.txt presente y con el sitemap indicado | semanal | pendiente ·  |
| 49 | seo_meta_about | Jefa de SEO | Meta descripción en la sección about | semanal | pendiente ·  |
| 50 | seo_meta_contact | Jefa de SEO | Meta descripción en la sección contact | semanal | pendiente ·  |
| 51 | seo_meta_equipo | Jefa de SEO | Meta descripción en la sección equipo | semanal | pendiente ·  |
| 52 | seo_meta_es | Jefa de SEO | Meta descripción en la sección es | semanal | ok · Meta descripción presente en 10 páginas de es |
| 53 | seo_meta_find | Jefa de SEO | Meta descripción en la sección find | semanal | ok · Meta descripción presente en 18 páginas de find |
| 54 | seo_meta_p | Jefa de SEO | Meta descripción en la sección p | semanal | pendiente ·  |
| 55 | seo_meta_policies | Jefa de SEO | Meta descripción en la sección policies | semanal | aviso · 6 páginas sin meta descripción útil en policies |
| 56 | seo_meta_raiz | Jefa de SEO | Meta descripción en la sección (raíz) | semanal | pendiente ·  |
| 57 | seo_meta_shop | Jefa de SEO | Meta descripción en la sección shop | semanal | ok · Meta descripción presente en 9 páginas de shop |
| 58 | seo_meta_tiktok | Jefa de SEO | Meta descripción en la sección tiktok | semanal | pendiente ·  |
| 59 | seo_titulos_about | Jefa de SEO | Títulos <title> mejorables en la sección about | semanal | ok · Títulos correctos en 1 páginas de about |
| 60 | seo_titulos_contact | Jefa de SEO | Títulos <title> mejorables en la sección contact | semanal | pendiente ·  |
| 61 | seo_titulos_equipo | Jefa de SEO | Títulos <title> mejorables en la sección equipo | semanal | pendiente ·  |
| 62 | seo_titulos_es | Jefa de SEO | Títulos <title> mejorables en la sección es | semanal | pendiente ·  |
| 63 | seo_titulos_find | Jefa de SEO | Títulos <title> mejorables en la sección find | semanal | pendiente ·  |
| 64 | seo_titulos_p | Jefa de SEO | Títulos <title> mejorables en la sección p | semanal | pendiente ·  |
| 65 | seo_titulos_policies | Jefa de SEO | Títulos <title> mejorables en la sección policies | semanal | pendiente ·  |
| 66 | seo_titulos_raiz | Jefa de SEO | Títulos <title> mejorables en la sección (raíz) | semanal | pendiente ·  |
| 67 | seo_titulos_shop | Jefa de SEO | Títulos <title> mejorables en la sección shop | semanal | pendiente ·  |
| 68 | seo_titulos_tiktok | Jefa de SEO | Títulos <title> mejorables en la sección tiktok | semanal | pendiente ·  |
| 69 | sitemap_cobertura | Jefa de SEO | Páginas públicas que faltan en el sitemap | semanal | pendiente ·  |
| 70 | sitemap_huerfanos | Jefa de SEO | URLs del sitemap que ya no tienen página | semanal | pendiente ·  |
| 71 | titulos_duplicados | Jefa de SEO | Títulos repetidos en varias páginas | semanal | pendiente ·  |
| 72 | viewport | Ingeniería Web | Meta viewport para móvil en todas las páginas | mensual | pendiente ·  |
