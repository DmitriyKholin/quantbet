import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from src.config import settings
from src.utils.logger import logger


def send_registration_credentials_email(to_email: str, login: str, password: str) -> bool:
    """
    Отправляет письмо после регистрации с логином и паролем.
    Возвращает True при успехе, False при любой ошибке.
    Регистрацию не ломает.
    """
    if not settings.smtp_enabled:
        logger.warning(
            "📧 SMTP is not configured. Registration email skipped "
            f"for email={to_email}"
        )
        return False

    subject = "Ваш аккаунт QuantBet успешно создан"
    from_name = settings.SMTP_FROM_NAME.strip() or "QuantBet"
    from_email = settings.SMTP_FROM_EMAIL.strip()

    text_body = (
        "Здравствуйте!\n\n"
        "Ваш аккаунт QuantBet успешно создан.\n\n"
        f"Логин: {login}\n"
        f"Пароль: {password}\n\n"
        "Рекомендуем сохранить эти данные в надежном месте.\n"
        "Если это были не вы, пожалуйста, свяжитесь с поддержкой.\n\n"
        f"Поддержка: {settings.PUBLIC_SUPPORT_EMAIL}\n\n"
        "С уважением,\n"
        "Команда QuantBet"
    )

    html_body = f"""
    <html>
      <body style="font-family: Arial, sans-serif; color: #111827; line-height: 1.6;">
        <h2 style="margin-bottom: 16px;">Ваш аккаунт QuantBet успешно создан</h2>
        <p>Здравствуйте!</p>
        <p>Ваш аккаунт QuantBet успешно создан.</p>
        <p>
          <b>Логин:</b> {login}<br />
          <b>Пароль:</b> {password}
        </p>
        <p>
          Рекомендуем сохранить эти данные в надежном месте.<br />
          Если это были не вы, пожалуйста, свяжитесь с поддержкой.
        </p>
        <p>
          <b>Поддержка:</b> {settings.PUBLIC_SUPPORT_EMAIL}
        </p>
        <p>С уважением,<br />Команда QuantBet</p>
      </body>
    </html>
    """

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = f"{from_name} <{from_email}>"
    message["To"] = to_email
    message.attach(MIMEText(text_body, "plain", "utf-8"))
    message.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        if settings.SMTP_USE_SSL:
            server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20)
        else:
            server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20)

        with server:
            server.ehlo()
            if settings.SMTP_USE_TLS and not settings.SMTP_USE_SSL:
                server.starttls()
                server.ehlo()

            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.sendmail(from_email, [to_email], message.as_string())

        logger.info(f"📧 Registration email sent successfully to {to_email}")
        return True

    except Exception as e:
        logger.exception(f"📧 Failed to send registration email to {to_email}: {e}")
        return False