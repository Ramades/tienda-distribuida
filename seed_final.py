import sys
import asyncio
import uuid
import random
import bcrypt
from datetime import datetime, timedelta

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

SUCURSALES = [f'OXXO_{str(i).zfill(2)}' for i in range(1, 11)]

PRODUCTOS_BASE = [
    ('Leche Lala 1L',       22.50),
    ('Refresco Coca-Cola',  18.00),
    ('Sabritas Original',   15.00),
    ('Cigarros Marlboro',   65.00),
    ('Agua Ciel 600ml',      9.50),
    ('Pan Bimbo',           35.00),
    ('Gansito',             16.00),
    ('Jugo Del Valle',      20.00),
    ('Chicles Clorets',      8.00),
    ('Cerveza Corona',      28.00),
    ('Galletas Oreo',       22.00),
    ('Yogurt Danone',       18.50),
    ('Atún Dolores',        19.00),
    ('Café Nescafé',        48.00),
    ('Jabón Dove',          32.00),
    ('Shampoo Pantene',     55.00),
    ('Papel Higiénico',     40.00),
    ('Detergente Ariel',    75.00),
    ('Pilas Duracell AA',   45.00),
    ('Doritos Nacho',       17.00),
]

CAJEROS = ['cajero1', 'cajero2']

print("Insertando productos...")
insert_producto = session.prepare("""
    INSERT INTO productos (sucursal_id, producto_id, nombre, precio, stock)
    VALUES (?, ?, ?, ?, ?)
""")
for sucursal in SUCURSALES:
    for nombre, precio in PRODUCTOS_BASE:
        session.execute(insert_producto, (sucursal, uuid.uuid4(), nombre, precio, random.randint(10, 100)))
print(f"  ✅ {len(SUCURSALES) * len(PRODUCTOS_BASE)} productos insertados")

print("Insertando ventas...")
insert_venta = session.prepare("""
    INSERT INTO ventas (sucursal_id, fecha_bucket, venta_id, cajero, productos, total, timestamp_venta)
    VALUES (?, ?, ?, ?, ?, ?, ?)
""")
total_ventas = 0
hoy = datetime.today()
for sucursal in SUCURSALES:
    for _ in range(25):
        dias_atras = random.randint(0, 29)
        fecha = (hoy - timedelta(days=dias_atras)).date()
        items = random.sample(PRODUCTOS_BASE, random.randint(1, 4))
        productos_lista = [{'nombre': n, 'cantidad': str(random.randint(1, 3)), 'precio': str(p)} for n, p in items]
        total = sum(float(p['precio']) * int(p['cantidad']) for p in productos_lista)
        hora = datetime(fecha.year, fecha.month, fecha.day, random.randint(6, 22), random.randint(0, 59))
        session.execute(insert_venta, (sucursal, fecha, uuid.uuid4(), random.choice(CAJEROS), productos_lista, round(total, 2), hora))
        total_ventas += 1
print(f"  ✅ {total_ventas} ventas insertadas")

print("Insertando usuarios...")
insert_usuario = session.prepare("""
    INSERT INTO usuarios (sucursal_id, username, password_hash, rol)
    VALUES (?, ?, ?, ?)
""")
usuarios_tabla = []
for sucursal in SUCURSALES:
    num = sucursal.split('_')[1]
    pass_cajero = f'cajero{num}123'
    hash_cajero = bcrypt.hashpw(pass_cajero.encode(), bcrypt.gensalt()).decode()
    session.execute(insert_usuario, (sucursal, f'cajero{num}', hash_cajero, 'cajero'))
    usuarios_tabla.append((sucursal, f'cajero{num}', pass_cajero, 'cajero'))
    pass_admin = f'admin{num}123'
    hash_admin = bcrypt.hashpw(pass_admin.encode(), bcrypt.gensalt()).decode()
    session.execute(insert_usuario, (sucursal, f'admin{num}', hash_admin, 'admin'))
    usuarios_tabla.append((sucursal, f'admin{num}', pass_admin, 'admin'))
print(f"  ✅ {len(usuarios_tabla)} usuarios insertados")

print("\n--- USUARIOS DE PRUEBA ---")
print(f"{'Sucursal':<12} {'Usuario':<12} {'Contraseña':<15} {'Rol'}")
print("-" * 55)
for sucursal, user, passwd, rol in usuarios_tabla:
    print(f"{sucursal:<12} {user:<12} {passwd:<15} {rol}")

cluster.shutdown()
print("\n✅ Seed completado exitosamente.")