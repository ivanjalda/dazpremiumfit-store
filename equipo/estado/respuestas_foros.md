# Redactor de respuestas útiles

**ERROR: TypeError: unsupported operand type(s) for *: 'dict' and 'int'**

## Acciones
- Revisar el motor respuestas_foros: TypeError

```
Traceback (most recent call last):
  File "/work/dazpremiumfit-store/equipo/ejecutar.py", line 38, in correr
    res = f() or n.r("sin resultado")
          ~^^
  File "/work/dazpremiumfit-store/equipo/m_ventas.py", line 244, in respuestas_foros
    top = sorted(_vendibles(), key=puntos, reverse=True)[0]
          ~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/work/dazpremiumfit-store/equipo/m_ventas.py", line 42, in puntos
    return (p["art"] or 0) * 2 + (p["created"] >= (NOW.strftime("%Y-%m-%d")[:8] + "01") and 1 or 0) - p["rank"] / 400
           ~~~~~~~~~~~~~~~~^~~
TypeError: unsupported operand type(s) for *: 'dict' and 'int'

```

— Podium · Salón de Ventas, equipo de BETELGEUSE (DAZ Premium Fit)
