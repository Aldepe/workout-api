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

---

## 2. El primer push falla: `Could not read from remote repository`

- **Fecha:** 2026-12-17

**Síntoma.** `gh repo create --push` crea el repositorio en GitHub, pero el push posterior falla con `Could not read from remote repository`.

**Causa.** Git estaba configurado para usar SSH y `github.com` no figuraba en `~/.ssh/known_hosts`. En modo no interactivo, SSH rechaza conectarse a un host cuya clave no conoce. La autenticación del usuario no era el problema.

**Diagnóstico.**

```bash
ssh -T git@github.com                         # ¿autentica la clave del usuario?
ssh-keygen -lF github.com -f ~/.ssh/known_hosts  # huella de la clave de host guardada
```

La huella guardada (`SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU`) se contrastó con la [huella oficial publicada por GitHub](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints) antes de confiar en ella.

**Opciones evaluadas.**

| Opción | A favor | En contra |
|---|---|---|
| **Reintentar por SSH con la clave verificada** | Mantiene el protocolo configurado para todos los repositorios. | — |
| Cambiar el remote a HTTPS | No depende de `known_hosts`. | Rompe la coherencia con el protocolo elegido. |
| Borrar la clave y verificarla a mano | Control total. | Más pasos para llegar al mismo resultado ya verificado. |

**Solución elegida.** Reintentar el push por SSH, una vez verificada la clave de host contra la huella oficial de GitHub.
