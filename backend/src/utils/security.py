import time
import bcrypt


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Проверяет, совпадает ли введенный пароль с хешем из БД.
    Защита:
    - нормализуем вход
    - ловим битые/невалидные хеши
    - не даем проверке падать молча
    """
    if plain_password is None or hashed_password is None:
        return False

    plain_password = str(plain_password)
    hashed_password = str(hashed_password).strip()

    if not hashed_password:
        return False

    started_at = time.perf_counter()

    try:
        plain_bytes = plain_password.encode('utf-8')
        hashed_bytes = hashed_password.encode('utf-8')

        result = bcrypt.checkpw(plain_bytes, hashed_bytes)

        finished_at = time.perf_counter()
        elapsed_ms = round((finished_at - started_at) * 1000, 2)
        print(f"[SECURITY] verify_password done in {elapsed_ms} ms | result={result}")

        return result
    except ValueError as e:
        # Например: Invalid salt / поврежденный хеш
        finished_at = time.perf_counter()
        elapsed_ms = round((finished_at - started_at) * 1000, 2)
        print(f"[SECURITY] verify_password ValueError in {elapsed_ms} ms | error={e}")
        return False
    except Exception as e:
        finished_at = time.perf_counter()
        elapsed_ms = round((finished_at - started_at) * 1000, 2)
        print(f"[SECURITY] verify_password Exception in {elapsed_ms} ms | error={e}")
        return False


def get_password_hash(password: str) -> str:
    """Создает хеш для нового пароля."""
    password = str(password)
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')