"""Пересоздание БД с нуля (для тестовой среды)."""
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect

load_dotenv()
engine = create_engine(os.getenv("REGISTER_DATABASE_URL"))

def reset_database():
    """Удаляет все таблицы и создаёт их заново из моделей."""
    from kip_register.db.models import Base
    
    inspector = inspect(engine)
    existing_tables = inspector.get_table_names()
    
    if existing_tables:
        print(f"Удаляю существующие таблицы: {', '.join(existing_tables)}")
        Base.metadata.drop_all(engine)
    
    print("Создаю таблицы из актуальных моделей...")
    Base.metadata.create_all(engine)
    print("✓ База данных пересоздана успешно")
    
    # Проверка: выводим список созданных таблиц
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print(f"✓ Создано таблиц: {len(tables)}")
    print(f"  {', '.join(sorted(tables))}")

if __name__ == "__main__":
    reset_database()