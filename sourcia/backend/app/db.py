import psycopg
from psycopg.rows import dict_row

from app.config import DATABASE_URL, DB_CONNECT_TIMEOUT

def get_conn():
    """Mở một kết nối. Dùng với `with` để tự commit và đóng khi xong."""
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=DB_CONNECT_TIMEOUT)