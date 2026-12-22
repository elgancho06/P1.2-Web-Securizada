# Despliegue securizado y balanceado de una web en tres capas

Práctica P1.2 del módulo Puesta en Producción Segura.

El proyecto despliega una aplicación web sencilla en tres capas utilizando Docker Compose. Se aplican medidas de aislamiento, mínimo privilegio, persistencia, balanceo de carga y auditoría de imágenes.

## Arquitectura

```text
                    Equipo anfitrión
                    127.0.0.1:8080
                           |
                         NGINX
                           |
                    Red frontend
                     /          \
                  web1          web2
                     \          /
                     Red backend
                           |
                       PostgreSQL
                           |
                    Volumen persistente
```

- **NGINX:** proxy inverso y balanceador de carga.
- **web1 y web2:** dos réplicas de una aplicación Flask ejecutada con Gunicorn.
- **PostgreSQL:** base de datos común para las dos réplicas.
- **frontend:** red compartida por NGINX y las aplicaciones.
- **backend:** red interna compartida por las aplicaciones y PostgreSQL.
- **postgres_data:** volumen que conserva los datos de PostgreSQL.

NGINX es el único servicio que publica un puerto en el anfitrión: `127.0.0.1:8080`. PostgreSQL no comparte ninguna red con NGINX.

## Requisitos

- Docker Desktop con el motor de contenedores Linux iniciado.
- Docker Compose.
- Git.
- PowerShell para los comandos de esta guía.
- Trivy, únicamente para repetir los análisis de vulnerabilidades.

## Preparación de los secretos

Los archivos de contraseñas no se incluyen en el repositorio. Antes del primer despliegue hay que crearlos dentro de `secrets`:

- `db_admin_password.txt`: contraseña del administrador de PostgreSQL.
- `db_app_password.txt`: contraseña del usuario de la aplicación.

Desde PowerShell, situado en la carpeta raíz del proyecto:

```powershell
New-Item -ItemType Directory -Force secrets | Out-Null

$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()

try {
    foreach ($file in @("db_admin_password.txt", "db_app_password.txt")) {
        $path = Join-Path (Get-Location).Path "secrets\$file"

        if (Test-Path $path) {
            Write-Host "Ya existe $file; no se modificara."
            continue
        }

        $bytes = New-Object byte[] 32
        $rng.GetBytes($bytes)
        $password = [Convert]::ToBase64String($bytes)

        [System.IO.File]::WriteAllText($path, $password)
    }
}
finally {
    $rng.Dispose()
    Remove-Variable password, bytes -ErrorAction SilentlyContinue
}
```

Cada contraseña se genera de forma independiente y no se muestra en pantalla.

> **Importante:** si PostgreSQL ya se ha inicializado y existe el volumen `postgres_data`, cambiar estos archivos no actualiza automáticamente las contraseñas almacenadas en la base de datos. El script de inicialización se ejecuta cuando el directorio de datos está vacío.

Los secretos de Compose utilizados en este laboratorio proceden de archivos locales. En producción habría que proteger también los permisos del anfitrión y valorar un gestor de secretos dedicado.

## Despliegue

Comprueba la configuración de Compose:

```powershell
docker compose config --quiet
```

Construye la imagen de la aplicación y levanta los servicios:

```powershell
docker compose up -d --build --wait
```

Comprueba su estado:

```powershell
docker compose ps
```

Los cuatro servicios deben aparecer como `healthy`. Únicamente NGINX debe mostrar una publicación de puerto al anfitrión.

La aplicación está disponible en:

```text
http://localhost:8080
```

## Uso de la aplicación

Consulta los registros:

```powershell
curl.exe http://localhost:8080
```

Inserta un registro:

```powershell
curl.exe -X POST -d "content=Registro de prueba" http://localhost:8080
```

Cada respuesta muestra el identificador de la réplica que la ha atendido. También se proporciona en la cabecera HTTP `X-Hostname`.

## Verificación del balanceo

Realiza varias peticiones consecutivas:

```powershell
1..10 | ForEach-Object {
    curl.exe -s http://localhost:8080
    Start-Sleep -Milliseconds 500
}
```

Con ambas réplicas disponibles, los identificadores deberían ir alternándose.

Para conocer el identificador de cada contenedor:

```powershell
docker compose exec -T web1 hostname
docker compose exec -T web2 hostname
```

## Prueba de tolerancia a fallos

Detén la primera réplica:

```powershell
docker compose stop web1
```

Comprueba los servicios y realiza varias peticiones:

```powershell
docker compose ps -a

1..5 | ForEach-Object {
    curl.exe -s http://localhost:8080
    Start-Sleep -Seconds 1
}
```

NGINX debería continuar enviando las peticiones a la réplica disponible.

Recupera `web1`:

```powershell
docker compose start web1
docker compose ps
```

Espera a que ambas aplicaciones estén `healthy` y vuelve a comprobar el balanceo. La redundancia afecta a la capa web: NGINX y PostgreSQL siguen siendo servicios únicos.

## Comprobación de usuarios

```powershell
foreach ($s in @("nginx", "web1", "web2", "db")) {
    Write-Host "`n=== $s ==="
    docker compose exec -T $s whoami
    docker compose exec -T $s id
}
```

Los servicios están configurados para ejecutarse con usuarios distintos de root.

## Persistencia

Los datos se almacenan en el volumen `postgres_data`. Para comprobarlo:

1. Inserta un registro.
2. Elimina los contenedores y las redes, conservando el volumen.
3. Levanta de nuevo la infraestructura.
4. Consulta los registros.

```powershell
curl.exe -X POST -d "content=Prueba de persistencia" http://localhost:8080

docker compose down

docker compose up -d --wait

curl.exe http://localhost:8080
```

**No uses `docker compose down -v` si necesitas conservar los datos**: esa opción elimina también los volúmenes del proyecto.

Un volumen persistente no sustituye a una copia de seguridad.

## Medidas de seguridad

Entre los controles aplicados se encuentran:

- Ejecución de los servicios sin root.
- Sistemas de archivos raíz de solo lectura.
- Eliminación de capacidades Linux con `cap_drop: ALL`.
- Restricción `no-new-privileges`.
- Directorios temporales mediante `tmpfs`.
- Límites de memoria, CPU y número de tareas.
- Separación de redes y publicación local del puerto de NGINX.
- Credenciales mediante archivos de secretos.
- Usuario de aplicación de PostgreSQL con permisos limitados.
- Consultas SQL parametrizadas.
- Healthchecks, rotación de logs y cabeceras HTTP de seguridad.

La configuración está pensada para un laboratorio local HTTP. Para un entorno de producción sería necesario valorar, entre otras medidas, HTTPS, autenticación de usuarios, copias de seguridad y gestión de secretos.

## Auditoría con Trivy

Los informes de la auditoría inicial se encuentran en `auditoria/`. Los resultados dependen de la versión de las imágenes y de la base de datos de vulnerabilidades utilizada en cada análisis.

Para repetir los escaneos de las imágenes locales:

```powershell
trivy image --image-src docker --scanners vuln p12-web:1.0

trivy image --image-src docker --scanners vuln `
    nginxinc/nginx-unprivileged:stable-alpine

trivy image --image-src docker --scanners vuln postgres:17-alpine
```

La detección de una vulnerabilidad no demuestra por sí sola que sea explotable en este despliegue. Deben revisarse el componente afectado, las condiciones del aviso y la disponibilidad de correcciones.