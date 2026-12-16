"""Kaynak değerlerini karşılaştırılabilir biçime getiren saf fonksiyonlar."""
import re
from datetime import datetime

MONTHS_TR = {
    name: number
    for number, name in enumerate(
        ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran",
         "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık"], start=1)
}
_DATE_FORMATS = (
    ("iso_saatli", r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", "%Y-%m-%d %H:%M:%S"),
    ("iso", r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),
    ("noktali_saatli", r"\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}", "%d.%m.%Y %H:%M"),
    ("noktali", r"\d{2}\.\d{2}\.\d{4}", "%d.%m.%Y"),
)


def turkish_lower(text: str) -> str:
    """'I' → 'ı' ve 'İ' → 'i' kurallarını uygulayan küçük harfe çevirme."""
    return text.replace("İ", "i").replace("I", "ı").lower()


def match_key(text: str) -> str:
    """Büyük/küçük harf, Türkçe aksan ve fazla boşluktan bağımsız eşleştirme anahtarı.

    'Izmir', 'İZMİR' ve 'izmir' aynı anahtarı verir.
    """
    folded = turkish_lower(text).translate(str.maketrans("çğıöşü", "cgiosu"))
    return " ".join(folded.split())


def parse_date(value: str) -> tuple[datetime, str] | None:
    """(tarih, biçim adı) döndürür; tanınmayan ya da geçersiz tarih için ``None``."""
    text = value.strip()
    for name, pattern, fmt in _DATE_FORMATS:
        if re.fullmatch(pattern, text):
            try:
                return datetime.strptime(text, fmt), name
            except ValueError:
                return None
    found = re.fullmatch(r"(\d{1,2}) (\S+) (\d{4})", text)
    if found and (month := MONTHS_TR.get(turkish_lower(found[2]))):
        try:
            return datetime(int(found[3]), month, int(found[1])), "turkce_ay"
        except ValueError:
            return None
    return None


def normalize_branch(value: str, names_to_codes: dict[str, str]) -> str | None:
    """'sb07', 'Şube 7' ve 'Beşiktaş' yazımlarını 'SB07' koduna çevirir."""
    key = match_key(value)
    found = re.fullmatch(r"(?:sb|sube) ?0*(\d{1,2})", key)
    if found:
        return f"SB{int(found[1]):02d}"
    return {match_key(name): code for name, code in names_to_codes.items()}.get(key)


def normalize_phone(value: str | None) -> str:
    """Telefonun son 10 hanesini döndürür; eksikse boş metin."""
    digits = re.sub(r"\D", "", value or "")
    return digits[-10:] if len(digits) >= 10 else ""


def normalize_email(value: str | None) -> str:
    """E-postayı boşluksuz ve küçük harfli yapar."""
    return (value or "").strip().lower()
