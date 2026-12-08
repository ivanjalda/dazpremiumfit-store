# Fichas para plataformas de venta · DAZ Premium Fit

Estos archivos se rehacen solos cada día (paso «1c» del motor diario) con lo que está a la venta hoy en dazpremiumfit.com. No llevan costes, beneficios ni proveedores. Nada se sube a ninguna plataforma por sí solo: son los archivos listos para el día en que se abra cada cuenta.

## Qué sirve para qué

| Archivo | Para qué sirve |
| --- | --- |
| `amazon.csv` | Subida de productos a Amazon (Seller Central). Una fila por pieza y una por talla. |
| `walmart.csv` | Subida a Walmart Marketplace. Una fila por talla. |
| `target.csv` | Subida a Target Plus (solo por invitación). Una fila por talla. |
| `ebay.csv` | Subida a eBay con Seller Hub Reports (antes File Exchange). Una fila padre y una por talla. Condición New, plazo de manipulación de 10 días y devoluciones como en la web. |
| `tiktok_shop.csv` | Datos para la carga masiva de TikTok Shop EE. UU. Una fila por talla. |

## Google Shopping, Pinterest y Meta Shops

No necesitan archivo propio. Los tres leen el catálogo que ya existe:

**https://dazpremiumfit.com/feeds/catalogo-en.xml**

- Google Shopping: en Merchant Center, como fuente de datos «lista programada».
- Pinterest: en Catálogos, como «fuente de datos» con esa dirección.
- Meta Shops: en Commerce Manager, como «feed de datos» con esa dirección.

El catálogo en español está en https://dazpremiumfit.com/feeds/catalogo-es.xml.

## Reglas de cada ficha

- Solo piezas visibles y a la venta.
- Al menos 3 fotos.
- Que den beneficio con la comisión más alta de esa plataforma. Por eso cada archivo puede tener piezas distintas.
- Sin marcas de otras empresas en el nombre.
- Immortal Warrior es la línea de hombre y Tough Bitch la de mujer.
- Los suplementos van aparte: las plataformas piden certificados del fabricante.

El resumen del día, con cuántas piezas hay en cada archivo y cuántas quedan fuera y por qué, está en `data/fichas_plataformas.json`.

## Antes de subir

- Los archivos usan comas y letras con tildes (UTF-8). Si Excel los abre en una sola columna, usa «Datos > Desde texto».
- Cada plataforma tiene su propia plantilla oficial. Estos archivos traen los mismos datos para copiarlos a esa plantilla.
- Los códigos de barras (GTIN) van vacíos: Amazon y Walmart piden una exención por marca propia y Target pide códigos GS1.
- Lo que hay que comprobar en cada plataforma está en `noche/kits/dpf-grandes-tiendas/LEEME.md` del repositorio de YARVIS.
