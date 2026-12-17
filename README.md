# Basket Court

Proyecto local de DAW para consultar partidos de baloncesto y reservar entradas. La parte pública usa Angular, la administración usa Flask con plantillas Jinja y los datos se guardan en SQLite. El calendario es ficticio.

## Arranque rápido en Windows

1. Extrae **todo** el ZIP en una carpeta con permisos de escritura. Abre la carpeta `basket-court`.
2. Instala Python 3.12 si aún no lo tienes. Activa la opción de añadir Python al PATH durante la instalación.
3. Haz doble clic en `Iniciar.bat`. La primera vez se crea `.venv` y se descargan Flask, Pillow y Stripe. Necesitarás conexión a Internet para instalarlos.
4. Deja abierta la consola y entra en **http://127.0.0.1:5000/**. Para entrar en **Administración** usa la clave temporal que aparece en esa consola.
5. Pulsa Ctrl+C en la consola cuando quieras parar el servidor.

El ZIP incluye el cliente compilado. No necesitas instalar Node para ver la aplicación. Si usas la terminal, ejecuta `py -3 iniciar.py` en Windows o `python3 iniciar.py` en macOS y Linux. Si el puerto 5000 está ocupado, en PowerShell puedes ejecutar `$env:PORT="5001"` antes de iniciar el programa y abrir http://127.0.0.1:5001/.

## Recorrido de prueba

- Baja por la lista de 18 partidos. Cada petición añade seis partidos. También hay un botón **Cargar más**.
- Busca `malaga`, `Madrid` o `Palau`. El filtro compara equipos, pabellón y ciudad sin distinguir mayúsculas ni tildes.
- Pulsa un corazón y entra en **Favoritos**. Vuelve a pulsarlo para desmarcarlo. El contador es común y la selección se asocia a la sesión del navegador.
- Abre **Ver partido**, escribe un comentario y recarga. El comentario se guarda en SQLite.
- En el primer partido, selecciona **Reservar entradas** y elige dos entradas. El total debe ser 70 €. Usa datos ficticios. Sin clave de Stripe la web confirma una simulación local. Los partidos agotados, cancelados o ya iniciados no admiten reservas.
- En `/admin`, consulta **Reservas** o abre las de un solo partido. Puedes crear, editar, cambiar el marcador, subir una portada y borrar partidos sin reservas. El estado **Agotado** se gestiona manualmente. El límite es de 1 a 10 entradas por reserva, sin asignación de butacas.

## Stripe en modo de prueba

La aplicación usa Stripe Checkout y solo admite claves secretas que empiecen por `sk_test_`. Las entradas gratuitas se confirman sin pasar por Checkout. No introduzcas datos bancarios reales ni guardes claves en el código.

1. Abre PowerShell en `basket-court`. Si el servidor está activo, páralo con Ctrl+C.
2. En un entorno de pruebas de Stripe, obtén la clave secreta de prueba. Puedes cargarla en la consola sin dejarla escrita en el historial con los siguientes comandos.

```powershell
$env:STRIPE_SECRET_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Clave secreta de prueba" -AsSecureString)).Password
py -3 iniciar.py
```

3. Abre el primer partido y reserva. En Checkout usa la tarjeta de prueba `4242 4242 4242 4242`, una fecha futura y un CVC de tres cifras. Vuelve a la web y consulta el estado de la reserva en administración.
4. Para volver a la simulación local, detén el servidor, ejecuta `Remove-Item Env:STRIPE_SECRET_KEY` y vuelve a iniciarlo.

Flask calcula el precio desde SQLite y guarda el identificador de Checkout. Al volver del pago consulta la sesión directamente a Stripe. Comprueba el modo de prueba, el estado del pago, el importe y la moneda antes de confirmar. Si el usuario interrumpe Checkout, la reserva sigue pendiente hasta que se recibe el aviso de caducidad. Sin ese aviso el registro se queda pendiente.

### Avisos de Stripe en local

Para actualizar el estado aunque el cliente cierre la pestaña, usa [Stripe CLI](https://docs.stripe.com/stripe-cli) en otra consola con el mismo entorno de pruebas.

```text
stripe login
stripe listen --events checkout.session.completed,checkout.session.expired --forward-to http://127.0.0.1:5000/rest/stripe-webhook
```

Deja esa consola abierta. En la consola de Flask, antes de arrancar, configura también `$env:STRIPE_WEBHOOK_SECRET` con el secreto `whsec_…` que muestra el comando anterior. Usa el mismo método de lectura oculta que para la clave secreta. El servidor comprueba la firma y evita confirmar dos veces la misma reserva.

Documentación de Stripe sobre [tarjetas de prueba](https://docs.stripe.com/testing), [creación de sesiones](https://docs.stripe.com/api/checkout/sessions/create) y [confirmación de pagos](https://docs.stripe.com/checkout/fulfillment).

## Cómo está organizado

Se mantiene la división de los ejercicios de clase entre el cliente y el servidor. El artista pasa a ser una pareja de equipos y el recinto pasa a ser el pabellón.

| Archivo o carpeta | Función |
| --- | --- |
| `python_cliente/src/app/partidos/` | Listado, buscador, favoritos y evento de scroll |
| `python_cliente/src/app/detalles-partido/` | Ficha, marcador, likes y comentarios |
| `python_cliente/src/app/registro-reserva/` | Formulario, cálculo visual y confirmación de reserva |
| `python_cliente/src/app/model/` | Datos de los partidos y de las reservas |
| `python_cliente/src/app/servicio-partidos.ts` | Llamadas HTTP a Flask |
| `flask_02_admin_partidos/flask_app.py` | Rutas REST, validaciones, pagos y administración |
| `flask_02_admin_partidos/model/conexion.py` | Creación de tablas y ejemplos |
| `flask_02_admin_partidos/model/repositorio_partidos.py` | Consultas SQL parametrizadas |
| `flask_02_admin_partidos/templates/` | Formularios y listados Jinja del administrador |
| `flask_02_admin_partidos/static/imagenes/` | Portadas subidas desde el panel |

Ejemplo de flujo en el buscador. El componente llama a `obtenerPartidos`, que hace una petición GET a `/rest/partidos?q=Madrid&pagina=1`. Flask valida la página y el repositorio consulta SQLite con `LIMIT` y `OFFSET`. Angular recibe `items`, `total` y `siguiente`. Si `siguiente` es nulo, deja de pedir páginas.

La base `flask_02_admin_partidos/model/partidos.db` se crea en el primer acceso a datos. Para trabajar con otra base define `DATABASE_PATH` antes de arrancar. Para crear una nueva sin ejemplos usa `SEED_DEMO=0`. La clave de administración cambia al reiniciar, salvo que definas `ADMIN_PASSWORD`. Puedes fijar `SECRET_KEY` en tu entorno para conservar la firma de las sesiones entre reinicios. No se incluyen credenciales, bases con datos de usuarios ni entornos instalados.

## Modificar y probar el proyecto

Para editar Angular instala Node.js 24.15 o posterior de la rama 24 y npm. Desde la raíz, deja Flask funcionando en el puerto 5000. Abre otra terminal y ejecuta lo siguiente.

```text
cd python_cliente
npm ci
npm start
```

Entra en http://127.0.0.1:4200/. El proxy de desarrollo conecta las rutas de la API y de administración con Flask. Para incorporar cambios a la versión que se abre en el puerto 5000, detén Angular con Ctrl+C, ejecuta `npm run build` dentro de `python_cliente` y recarga el navegador.

Puedes ejecutar las pruebas de Angular con `npm test -- --watch=false` en esa misma carpeta. Para las de Flask, tras el primer arranque, ejecuta desde la raíz en PowerShell lo siguiente.

```powershell
cd flask_02_admin_partidos
..\.venv\Scripts\python.exe -m unittest -v
```

En macOS o Linux usa `../.venv/bin/python -m unittest -v` desde esa carpeta. Las pruebas crean bases de datos temporales y simulan Stripe sin usar las claves de tu cuenta.

## Recurso gráfico

La portada local `python_cliente/public/canasta.png` se generó con la herramienta integrada ImageGen. Se usó esta descripción.

> Fotografía deportiva panorámica 3:1. Un balón naranja de baloncesto con textura muy nítida entrando por el aro, visto desde debajo, con la red blanca tensada y parte del tablero de vidrio a la derecha. Pabellón lleno desenfocado con focos encendidos, ambiente azul noche, contraste cinematográfico, fotografía editorial natural. El balón y el aro se concentran al 77 % del ancho y en el centro vertical. Deja el 55 % izquierdo muy oscuro y despejado para superponer texto después. Sin letras, marcas, logos ni gráficos.
