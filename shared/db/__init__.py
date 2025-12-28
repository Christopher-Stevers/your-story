"""
Shared database package for microservices.

Provides database connection and initialization functions.
All services can use this package to connect to the shared PostgreSQL database.
"""
from shared.db.connection import get_db_connection, init_db, save_video_clip
from shared.utils import load_env

# Ensure environment is loaded
load_env()

__all__ = ['get_db_connection', 'init_db', 'save_video_clip']
