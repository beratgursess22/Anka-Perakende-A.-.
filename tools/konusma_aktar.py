"""Claude Code konuşma kayıtlarını projeye aktarır.

Kullanım: python tools/konusma_aktar.py [--kaynak <transkript_klasoru>]

- outputs/ai_logs/orijinal/*.jsonl : ham kayıtlar, değiştirilmeden (git dışı)
- outputs/ai_logs/konusma.md       : promptlar ve Claude yanıtları (araç çıktıları hariç)
- outputs/ai_logs/promptlar.md     : yalnız promptlar

Hiçbir metin yeniden yazılmaz; yalnızca ev klasörü yolu ``~`` ile kısaltılır.
"""
import argparse
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "ai_logs"
TURKEY = timezone(timedelta(hours=3))


def default_source() -> Path:
    """Claude Code, proje yolundaki harf/rakam dışı karakterleri '-' yaparak klasör açar."""
    return Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(ROOT))


def _clean(text: str) -> str:
    text = re.sub(r"<pasted_content id=\"[^\"]*\">\n?", "[yapıştırılan metin başlangıcı]\n", text)
    text = re.sub(r"\n?</pasted_content[^>]*>", "\n[yapıştırılan metin sonu]", text)
    return text.replace(str(Path.home()), "~").strip()


def _blocks(entry: dict) -> list[dict]:
    content = entry.get("message", {}).get("content", [])
    return [{"type": "text", "text": content}] if isinstance(content, str) else content


def read_events(path: Path) -> list[tuple[str, datetime, str]]:
    """(tür, zaman, metin) listesi; tür: prompt, yanit, arac, onay."""
    events = []
    for line in path.read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        if entry.get("type") not in ("user", "assistant") or entry.get("isSidechain"):
            continue
        when = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).astimezone(TURKEY)
        blocks = _blocks(entry)
        if entry["type"] == "user" and (entry.get("origin") or {}).get("kind") == "human":
            text = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text")
            events.append(("prompt", when, _clean(text)))
            continue
        for block in blocks:
            if block.get("type") == "text" and entry["type"] == "assistant":
                events.append(("yanit", when, _clean(block["text"])))
            elif block.get("type") == "tool_use":
                detail = block["input"].get("description") or block["input"].get("file_path", "")
                events.append(("arac", when, _clean(f"{block['name']}: {detail}".rstrip(": "))))
            elif block.get("type") == "tool_result":
                result = block.get("content")
                text = result if isinstance(result, str) else " ".join(
                    b.get("text", "") for b in result or [] if isinstance(b, dict))
                if text.startswith("Your questions have been answered"):
                    events.append(("onay", when, _clean(text)))
    return events


def write_markdown(events: list[tuple[str, datetime, str]]) -> None:
    note = ("Claude Code oturum kayıtlarından `python tools/konusma_aktar.py` ile üretilir. "
            "Metinler yeniden yazılmaz; ev klasörü yolu `~` olarak kısaltılır. Saatler Türkiye saatidir.")
    prompts = ["# Prompt kaydı (Claude Code)", note,
               "Yanıtlar için [konusma.md](konusma.md)."]
    full = ["# Konuşma kaydı (Claude Code)", note,
            "Araç çıktıları ve iç düşünme bu dökümde yoktur; ham kayıtlar `orijinal/` klasöründedir."]
    number = 0
    for kind, when, text in events:
        if kind == "prompt":
            number += 1
            block = f"## Prompt {number} — {when:%d.%m.%Y %H:%M}\n\n~~~~text\n{text}\n~~~~"
            prompts.append(block)
            full.append(block)
        elif kind == "yanit" and text:
            full.append(f"**Claude ({when:%H:%M}):**\n\n{text}")
        elif kind == "arac":
            full.append(f"> Araç — {text}")
        elif kind == "onay":
            prompts.append(f"**Sorulan onay ve yanıt:** {text}")
            full.append(f"**Sorulan onay ve yanıt:** {text}")
    (OUT / "promptlar.md").write_text("\n\n".join(prompts) + "\n", encoding="utf-8")
    (OUT / "konusma.md").write_text("\n\n".join(full) + "\n", encoding="utf-8")
    print(f"{number} prompt, {sum(e[0] == 'yanit' for e in events)} yanıt parçası aktarıldı.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Claude konuşma kayıtlarını aktarır")
    parser.add_argument("--kaynak", type=Path, default=default_source())
    args = parser.parse_args()
    files = sorted(args.kaynak.glob("*.jsonl"))
    if not files:
        raise SystemExit(f"Kayıt bulunamadı: {args.kaynak} (var olan dosyalara dokunulmadı)")
    (OUT / "orijinal").mkdir(parents=True, exist_ok=True)
    events = []
    for path in files:
        shutil.copy2(path, OUT / "orijinal" / path.name)
        events += read_events(path)
    write_markdown(sorted(events, key=lambda e: e[1]))


if __name__ == "__main__":
    main()
