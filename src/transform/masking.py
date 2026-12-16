"""Depoya giren raporlarda iletişim bilgilerini maskeler."""


def mask_phone(value: str) -> str:
    return f"{value[:3]}*****{value[-2:]}" if value else ""


def mask_email(value: str) -> str:
    local, _, domain = value.partition("@")
    return f"{local[:2]}***{local[-1:]}@{domain}" if domain else ""
