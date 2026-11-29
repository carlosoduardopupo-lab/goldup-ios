# tiktok-paises

Genera vídeos verticales para TikTok (1080x1920, 30 fps) a partir de un JSON por país.

## Instalación

Necesitas Python 3.9+ y `ffmpeg`/`ffprobe` en el PATH.

```
pip install -r requirements.txt
cp .env.example .env      # opcional: PEXELS_API_KEY=... (solo para la búsqueda de respaldo)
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

## Fotos: solo reales, nada de IA

Para cada escena se busca primero en **Wikimedia Commons**, donde hay fotos documentales
reales de los lugares (por ejemplo, los Budas de Bamiyán antes de 2001). Si no hay nada
válido, se busca en **Pexels**. Se descartan automáticamente:

- imágenes generadas o marcadas como IA (Midjourney, DALL·E, Stable Diffusion, "AI-generated", PD-algorithm…), según el título, las categorías, la descripción o la licencia;
- mapas, banderas, escudos, logos, dibujos, ilustraciones, renders 3D, pinturas, carteles, capturas de pantalla…;
- en Commons, todo lo que no sea JPG de al menos 1000 px. Entre los 10 primeros resultados se prefieren las fotos con datos EXIF de cámara.

El filtro trabaja con palabras clave, así que **revisa siempre los `prueba_*.jpg`**. Si
una foto no te convence, tienes tres opciones:

- `"fuente": "wikimedia"` o `"fuente": "pexels"`: busca solo en esa fuente;
- `"foto": "fotos/mia.jpg"` o `"foto": "https://..."` con `"credito": "Autor, licencia"`: usas una foto elegida a mano;
- borrar `salida/<pais>/foto_XX.jpg` y volver a ejecutar.

Las fotos de Commons suelen llevar licencia CC BY o CC BY-SA, que **obliga a citar al
autor y la licencia**. Al final de `creditos.txt` tienes un texto listo para pegar en la
descripción del vídeo.

## Formato del JSON

```json
{
  "pais": "Afganistán",
  "escenas": [
    { "tipo": "gancho", "texto": "*6 datos* sobre ...", "buscar": "Afghanistan mountains" },
    { "texto": "...", "buscar": "Bamiyan Buddhas", "duracion": 5 },
    { "tipo": "cierre", "texto": "¿Qué país hago después? ...", "buscar": "Band-e Amir lakes" }
  ]
}
```

- `texto`: se muestra y se narra. Lo que va entre `*asteriscos*` sale en amarillo (los asteriscos no se leen).
- `buscar`: búsqueda en inglés (Wikimedia Commons y Pexels).
- `fuente`, `foto`, `credito` (opcionales): ver arriba.
- `duracion` (opcional): segundos; si no, dura la narración + 0,6 s.
- `tipo` (opcional): `gancho` y `cierre` no llevan contador; el resto se numeran (1/6, 2/6…).

Los ajustes (voz, márgenes, colores, fuente) están al principio de `generar.py`.
Si tu sistema no tiene Inter Black ni Arial Black, copia una fuente negrita en `fuentes/Inter-Black.otf`.
