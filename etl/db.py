import psycopg2
from dotenv import load_dotenv
import os

# Membaca konfigurasi database
load_dotenv("config/.env")


def get_connection(database):
    conn = psycopg2.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        database=database,
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )

    return conn
