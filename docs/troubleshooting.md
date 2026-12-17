# Troubleshooting

Problemas encontrados durante el desarrollo, con su causa, las opciones evaluadas y la solución elegida.

---

## 1. La API no arranca: `Bind for 0.0.0.0:8000 failed: port is already allocated`

- **Fecha:** 2026-12-17

**Síntoma.** Con `docker compose up`, PostgreSQL, Redis y el worker de Celery arrancan correctamente, pero el contenedor `api` falla al publicar el puerto. Las peticiones a `http://localhost:8000/health/` las responde **otro servicio** con un `404`.

**Causa.** El puerto 8000 del host ya estaba publicado por otro proyecto Docker local. Docker solo permite publicar un puerto del host para un contenedor a la vez.

**Diagnóstico.**

```bash
docker ps --format "table {{.Names}}\t{{.Ports}}"   # qué contenedor publica el 8000
```

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **Parar el proyecto que ocupa el puerto** | Sin cambios en el repo. Se mantiene el puerto estándar de Django. | Solución local: hay que repetirla si vuelve a darse el conflicto. |
| Puerto configurable (`${API_PORT:-8000}`) | Cualquiera puede cambiarlo desde `.env`. | Añade configuración para un caso puntual del entorno local. |
| Fijar otro puerto (8001) | Inmediato. | Solo traslada el conflicto a otro puerto. |

**Solución elegida.** Detener el proyecto que ocupaba el puerto (`docker compose -p <proyecto> stop`). El conflicto era del entorno local y no del proyecto, así que se resuelve sin añadir configuración al repositorio.
