import sys
import asyncio

if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from flask import Flask
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = 'tienda_secret_key'
session = None

def init_db():
    global session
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
    print('Conectado a Cassandra')

from app.routes.auth import auth_bp
from app.routes.ventas import ventas_bp
from app.routes.reportes import reportes_bp

app.register_blueprint(auth_bp)
app.register_blueprint(ventas_bp)
app.register_blueprint(reportes_bp)
