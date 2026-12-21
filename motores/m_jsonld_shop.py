# -*- coding: utf-8 -*-
"""DAZ Premium Fit · Datos estructurados (schema.org) en la sección shop (motor jsonld_shop, generado por la fábrica el 2026-12-21; solo este negocio)."""
import re
import json
import os
from base import motor, titulo_de, meta_desc
import util_fab as U
import perfil


@motor(id="jsonld_shop", rol="Jefa de SEO", desc="Datos estructurados (schema.org) en la sección shop", fuente="HTML del sitio", freq="semanal")
def jsonld_shop(ctx):
    SECCION = 'shop'
    pags = U.paginas_de(ctx, SECCION)
    malos = [rel for rel, h in sorted(pags.items()) if "application/ld+json" not in (h or "")]
    if malos:
        return U.resultado("aviso", "%d páginas sin datos estructurados en %s" % (len(malos), SECCION),
                           ["Añadir JSON-LD (WebPage/Article/Product según el caso) para Google"], malos, n=len(malos))
    return U.resultado("ok", "Datos estructurados presentes en %s" % SECCION, n=0)
