# Наш логгер
import logging
import os
from logging.handlers import RotatingFileHandler

# Создаем директорию для логов, если ее нет
LOGS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "logs")
os.makedirs(LOGS_DIR, exist_ok=True)

def setup_logger(name="quant_terminal", log_file="app.log", level=logging.INFO):
    """Настройка структурированного логгера для всего проекта."""
    logger = logging.getLogger(name)

    # Если логгер уже настроен, не дублируем хэндлеры
    if logger.hasHandlers():
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(module)-12s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Вывод в консоль
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Вывод в файл с ротацией (макс 5 МБ, 3 бэкапа)
    file_handler = RotatingFileHandler(
        os.path.join(LOGS_DIR, log_file),
        maxBytes=5*1024*1024,
        backupCount=3,
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger

# Дефолтный логгер, который будем импортировать в других файлах
logger = setup_logger()