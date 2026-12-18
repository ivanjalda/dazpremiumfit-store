# MOTORES — DAZ Premium Fit

Equipo **Equipo de Motores · DAZ Premium Fit**. Total: **48 motores reales** de la fábrica (tope 200). Corren juntos cada noche (`motores/ejecutar.py`, workflow `fabrica-motores.yml`). Trabajan solo dentro de este negocio; no tocan precios ni pagos y no publican nada solos.

| # | Motor | Rol | Qué vigila | Frecuencia | Último estado |
|---|---|---|---|---|---|
| 1 | datos_frescos | Analista de Datos | Datos que llevan demasiado tiempo sin actualizarse | diaria | ok · Los datos con fecha están frescos (<=10 días) |
| 2 | datos_validos | Analista de Datos | Archivos de datos con JSON válido | diaria | ok · Todos los data/*.json son JSON válido |
| 3 | duplicados_producto | Analista de Datos | Productos con identificador repetido | semanal | pendiente ·  |
| 4 | enlaces_externos_https | Ingeniería Web | Enlaces que usan http:// en vez de https:// | semanal | pendiente ·  |
| 5 | enlaces_rotos_about | Ingeniería Web | Enlaces internos rotos en la sección about | diaria | ok · Sin enlaces internos rotos en about |
| 6 | enlaces_rotos_contact | Ingeniería Web | Enlaces internos rotos en la sección contact | diaria | ok · Sin enlaces internos rotos en contact |
| 7 | enlaces_rotos_equipo | Ingeniería Web | Enlaces internos rotos en la sección equipo | diaria | ok · Sin enlaces internos rotos en equipo |
| 8 | enlaces_rotos_es | Ingeniería Web | Enlaces internos rotos en la sección es | diaria | ok · Sin enlaces internos rotos en es |
| 9 | enlaces_rotos_find | Ingeniería Web | Enlaces internos rotos en la sección find | diaria | ok · Sin enlaces internos rotos en find |
| 10 | enlaces_rotos_p | Ingeniería Web | Enlaces internos rotos en la sección p | diaria | ok · Sin enlaces internos rotos en p |
| 11 | enlaces_rotos_policies | Ingeniería Web | Enlaces internos rotos en la sección policies | diaria | ok · Sin enlaces internos rotos en policies |
| 12 | enlaces_rotos_raiz | Ingeniería Web | Enlaces internos rotos en la sección (raíz) | diaria | ok · Sin enlaces internos rotos en (raíz) |
| 13 | enlaces_rotos_shop | Ingeniería Web | Enlaces internos rotos en la sección shop | diaria | ok · Sin enlaces internos rotos en shop |
| 14 | enlaces_rotos_tiktok | Ingeniería Web | Enlaces internos rotos en la sección tiktok | diaria | ok · Sin enlaces internos rotos en tiktok |
| 15 | favicon | Ingeniería Web | Favicon declarado en todas las páginas | mensual | pendiente ·  |
| 16 | feed_valido | Analista de Datos | Feeds RSS/Atom con XML válido | semanal | pendiente ·  |
| 17 | fichas_completas | Analista de Conversión | Fichas de producto completas (nombre, descripción, imagen) | diaria | aviso · 1445 productos con ficha incompleta |
| 18 | img_alt_about | Ingeniería Web | Imágenes con texto alternativo en la sección about | semanal | pendiente ·  |
| 19 | img_alt_contact | Ingeniería Web | Imágenes con texto alternativo en la sección contact | semanal | pendiente ·  |
| 20 | img_alt_equipo | Ingeniería Web | Imágenes con texto alternativo en la sección equipo | semanal | pendiente ·  |
| 21 | img_alt_es | Ingeniería Web | Imágenes con texto alternativo en la sección es | semanal | pendiente ·  |
| 22 | img_alt_find | Ingeniería Web | Imágenes con texto alternativo en la sección find | semanal | pendiente ·  |
| 23 | img_alt_p | Ingeniería Web | Imágenes con texto alternativo en la sección p | semanal | aviso · 49 páginas con imágenes sin alt en p |
| 24 | img_alt_policies | Ingeniería Web | Imágenes con texto alternativo en la sección policies | semanal | pendiente ·  |
| 25 | img_alt_raiz | Ingeniería Web | Imágenes con texto alternativo en la sección (raíz) | semanal | aviso · 1 páginas con imágenes sin alt en (raíz) |
| 26 | img_alt_shop | Ingeniería Web | Imágenes con texto alternativo en la sección shop | semanal | pendiente ·  |
| 27 | img_alt_tiktok | Ingeniería Web | Imágenes con texto alternativo en la sección tiktok | semanal | ok · Todas las imágenes con alt en tiktok |
| 28 | lang_html | Cumplimiento y Transparencia | Atributo lang en <html> de todas las páginas | mensual | pendiente ·  |
| 29 | metas_duplicadas | Jefa de SEO | Meta descripciones repetidas en varias páginas | semanal | pendiente ·  |
| 30 | precios_sanos | Analista de Datos | Precios del catálogo dentro de un rango coherente (solo aviso) | diaria | aviso · 1445 productos con precio dudoso (solo aviso: no se cambia ningún precio ni Stripe) |
| 31 | robots_sitemap | Cumplimiento y Transparencia | robots.txt presente y con el sitemap indicado | semanal | pendiente ·  |
| 32 | seo_meta_about | Jefa de SEO | Meta descripción en la sección about | semanal | aviso · 1 páginas sin meta descripción útil en about |
| 33 | seo_meta_contact | Jefa de SEO | Meta descripción en la sección contact | semanal | aviso · 1 páginas sin meta descripción útil en contact |
| 34 | seo_meta_raiz | Jefa de SEO | Meta descripción en la sección (raíz) | semanal | aviso · 3 páginas sin meta descripción útil en (raíz) |
| 35 | seo_titulos_about | Jefa de SEO | Títulos <title> mejorables en la sección about | semanal | ok · Títulos correctos en 1 páginas de about |
| 36 | seo_titulos_contact | Jefa de SEO | Títulos <title> mejorables en la sección contact | semanal | ok · Títulos correctos en 1 páginas de contact |
| 37 | seo_titulos_equipo | Jefa de SEO | Títulos <title> mejorables en la sección equipo | semanal | aviso · 1 páginas con el título mejorable en equipo |
| 38 | seo_titulos_es | Jefa de SEO | Títulos <title> mejorables en la sección es | semanal | ok · Títulos correctos en 11 páginas de es |
| 39 | seo_titulos_find | Jefa de SEO | Títulos <title> mejorables en la sección find | semanal | ok · Títulos correctos en 9 páginas de find |
| 40 | seo_titulos_p | Jefa de SEO | Títulos <title> mejorables en la sección p | semanal | ok · Títulos correctos en 50 páginas de p |
| 41 | seo_titulos_policies | Jefa de SEO | Títulos <title> mejorables en la sección policies | semanal | ok · Títulos correctos en 6 páginas de policies |
| 42 | seo_titulos_raiz | Jefa de SEO | Títulos <title> mejorables en la sección (raíz) | semanal | pendiente ·  |
| 43 | seo_titulos_shop | Jefa de SEO | Títulos <title> mejorables en la sección shop | semanal | ok · Títulos correctos en 10 páginas de shop |
| 44 | seo_titulos_tiktok | Jefa de SEO | Títulos <title> mejorables en la sección tiktok | semanal | ok · Títulos correctos en 1 páginas de tiktok |
| 45 | sitemap_cobertura | Jefa de SEO | Páginas públicas que faltan en el sitemap | semanal | pendiente ·  |
| 46 | sitemap_huerfanos | Jefa de SEO | URLs del sitemap que ya no tienen página | semanal | pendiente ·  |
| 47 | titulos_duplicados | Jefa de SEO | Títulos repetidos en varias páginas | semanal | pendiente ·  |
| 48 | viewport | Ingeniería Web | Meta viewport para móvil en todas las páginas | mensual | pendiente ·  |
