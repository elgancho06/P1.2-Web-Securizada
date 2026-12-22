-- Este script se ejecuta al inicializar un directorio de datos vacío.
-- psql obtiene la contraseña desde el secreto montado, sin incluirla en el script.
\set app_password `cat /run/secrets/db_app_password`

-- La aplicación usa una cuenta sin atribuciones administrativas.
CREATE ROLE webapp WITH
    LOGIN
    PASSWORD :'app_password'
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS;

-- Retira permisos generales y concede solo la conexión y el acceso al esquema necesarios.
REVOKE ALL ON DATABASE webdb FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;

GRANT CONNECT ON DATABASE webdb TO webapp;
GRANT USAGE ON SCHEMA public TO webapp;

-- La identidad genera el identificador de cada registro automáticamente.
CREATE TABLE records (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    content VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Mínimo privilegio: lectura e inserción, sin UPDATE, DELETE ni TRUNCATE.
-- Se concede también acceso a la secuencia del identificador.
GRANT SELECT, INSERT ON TABLE records TO webapp;
GRANT USAGE ON SEQUENCE records_id_seq TO webapp;

\unset app_password