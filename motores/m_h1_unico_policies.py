# -*- coding: utf-8 -*-
"""DAZ Premium Fit · Un H1 único por página en la sección policies (motor h1_unico_policies, generado por la fábrica el 2026-12-20; solo este negocio)."""
import re
import json
import os
from base import motor, titulo_de, meta_desc
import util_fab as U
import perfil


@motor(id="h1_unico_policies", rol="Jefa de SEO", desc="Un H1 único por página en la sección policies", fuente="HTML del sitio", freq="semanal")
def h1_unico_policies(ctx):
    SECCION = 'policies'
    pags = U.paginas_de(ctx, SECCION)
    malos = []
    for rel, h in sorted(pags.items()):
        n = len(re.findall(r"(?is)<h1\b", h or ""))
        if n != 1:
            malos.append("%s (%d h1)" % (rel, n))
    if malos:
        return U.resultado("aviso", "%d páginas sin un H1 único en %s" % (len(malos), SECCION),
                           ["Dejar exactamente un <h1> por página con el tema principal"], malos, n=len(malos))
    return U.resultado("ok", "Un H1 por página en %s" % SECCION, n=0)
