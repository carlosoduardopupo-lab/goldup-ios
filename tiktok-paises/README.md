# tiktok-paises

Genera vídeos verticales para TikTok (1080x1920, 30 fps) a partir de un JSON por país.

## Instalación

Necesitas Python 3.9+ y `ffmpeg`/`ffprobe` en el PATH.

```
pip install -r requirements.txt
cp .env.example .env      # y pon tu clave: PEXELS_API_KEY=...
```

## Uso

```
python generar.py videos/afganistan.json --prueba   # solo 3 fotogramas de prueba
python generar.py videos/afganistan.json            # fotogramas de prueba + vídeo
```

- Vídeo final: `salida/afganistan.mp4`
- Fotogramas de prueba: `salida/afganistan/prueba_1.jpg`, `prueba_2.jpg`, `prueba_3.jpg`
- Créditos de las fotos: `salida/afganistan/creditos.txt`

Las fotos y las voces se guardan en `salida/<pais>/` y se reutilizan: si cambias el
diseño y vuelves a ejecutar, no se descarga nada de nuevo. Si cambias el `texto` o el
`buscar` de una escena, solo esa escena se regenera. Para cambiar una foto que no te
guste, borra `foto_XX.jpg` (o cambia `buscar`).

## Formato del JSON

```json
{
  "pais": "Afganistán",
  "escenas": [
    { "tipo": "gancho", "texto": "*6 datos* sobre ...", "buscar": "Afghanistan mountains" },
    { "texto": "...", "buscar": "Bamiyan Buddhas", "duracion": 5 },
    { "tipo": "cierre", "texto": "¿Qué país hago después? ...", "buscar": "world map" }
  ]
}
```

- `texto`: se muestra y se narra. Lo que va entre `*asteriscos*` sale en amarillo (los asteriscos no se leen).
- `buscar`: búsqueda en inglés para Pexels.
- `duracion` (opcional): segundos; si no, dura la narración + 0,6 s.
- `tipo` (opcional): `gancho` y `cierre` no llevan contador; el resto se numeran (1/6, 2/6…).

Los ajustes (voz, márgenes, colores, fuente) están al principio de `generar.py`.
Si tu sistema no tiene Inter Black ni Arial Black, copia una fuente negrita en `fuentes/Inter-Black.otf`.
