import os
import logging
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# Загружаем переменные из .env
load_dotenv()

# Читаем настройки из .env
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")

# Формируем строку подключения для SQLAlchemy
DATABASE_URL = (
    f"postgresql+psycopg://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# Создаем движок и фабрику сессий
# echo=True можно включить для отладки SQL-запросов (будет логировать все SQL)
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# Базовый класс для ORM-моделей
class Base(DeclarativeBase):
    pass


def init_db():
    """Создает все таблицы, если их еще нет в базе данных."""
    try:
        # Импортируем модели, чтобы Base "увидел" их
        from app import models

        Base.metadata.create_all(bind=engine)
        logger.info("База данных инициализирована. Таблицы созданы/проверены.")
    except Exception as e:
        logger.error(f"Ошибка инициализации БД: {e}")
        raise


def get_db():
    """Генератор сессии БД (удобно для использования в сервисе)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_connection():
    """Возвращает активное соединение с БД."""
    try:
        conn = engine.connect()
        logger.debug("Успешное подключение к PostgreSQL")
        return conn
    except Exception as e:
        logger.error(f"Ошибка подключения к БД: {e}")
        raise
