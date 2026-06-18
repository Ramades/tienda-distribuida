"""
Crea el usuario SUPER ADMIN global.

Se almacena bajo la "sucursal" especial GLOBAL, que en el login aparece como
"🌐 Central (Super Admin)". El superadmin puede ver y gestionar las 10 sucursales.

Uso:  python seed_superadmin.py
"""
import sys
import asyncio
import bcrypt

if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from cassandra.io.asyncioreactor import AsyncioConnection
from cassandra.cluster import Cluster, ExecutionProfile, EXEC_PROFILE_DEFAULT
from cassandra.policies import WhiteListRoundRobinPolicy

profile = ExecutionProfile(load_balancing_policy=WhiteListRoundRobinPolicy(['127.0.0.1']))
cluster = Cluster(
    ['127.0.0.1'],
    port=9042,
    connection_class=AsyncioConnection,
    execution_profiles={EXEC_PROFILE_DEFAULT: profile}
)
session = cluster.connect('tienda')

USERNAME = 'super'
PASSWORD = 'super123'
SUCURSAL = 'GLOBAL'
ROL = 'superadmin'

pw_hash = bcrypt.hashpw(PASSWORD.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
session.execute(
    "INSERT INTO usuarios (sucursal_id, username, password_hash, rol) VALUES (%s, %s, %s, %s)",
    (SUCURSAL, USERNAME, pw_hash, ROL)
)

print("[OK] Super admin creado")
print(f"   Sucursal en login: Central (Super Admin)  ->  valor '{SUCURSAL}'")
print(f"   Usuario:    {USERNAME}")
print(f"   Contrasena: {PASSWORD}")

cluster.shutdown()
