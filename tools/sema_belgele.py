"""Şema diyagramlarını ve sütun tablolarını sql/ dosyalarından üretir.

Kullanım: python tools/sema_belgele.py
Çıktılar: docs/star_schema.png, docs/star_schema_denetim.png, docs/star_schema.pdf (2 sayfa)
ve docs/data_model.md içindeki işaretli sütun tabloları. Gerçek veri okumaz.
"""
import re
from pathlib import Path

import duckdb
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
START, END = "<!-- tablolar:başla -->", "<!-- tablolar:bitir -->"
ORDER = ["fact_satis", "dim_tarih", "dim_urun", "dim_sube", "dim_musteri", "musteri_esleme",
         "ref_kur", "ref_tatil", "etl_calistirma", "etl_kaynak_dosya", "etl_mutabakat", "etl_red",
         "etl_cakisma", "etl_duzeltme", "etl_uyari", "fact_tahmin"]
# DuckDB'de FOREIGN KEY olmayan mantıksal bağlar (kesik çizgi).
LOGICAL = [("fact_satis", "orijinal_satis_key", "fact_satis"),
           ("etl_cakisma", "satis_key", "fact_satis"), ("etl_uyari", "satis_key", "fact_satis")]
FONTS = ["/System/Library/Fonts/Supplemental/Arial.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf"]
ROW, HEAD, WIDTH = 30, 46, 560


def read_schema() -> dict:
    con = duckdb.connect()
    comments: dict[tuple[str, str], str] = {}
    for name in ("schema.sql", "tahmin_schema.sql"):
        text = (ROOT / "sql" / name).read_text(encoding="utf-8")
        con.execute(text)
        for table, body in re.findall(r"CREATE TABLE IF NOT EXISTS (\w+) \((.*?)\n\);", text, re.S):
            pending = None
            for line in body.split("\n"):
                column = re.match(r"    (\w+) [A-Z]", line)
                if column and column[1] not in ("PRIMARY", "UNIQUE", "CHECK"):
                    pending = column[1]
                note = re.search(r"-- (.*)$", line)
                if note and pending:
                    comments[table, pending] = note[1]
    tables = {}
    for table in ORDER:
        columns = con.execute(
            "SELECT column_name, data_type, is_nullable, column_default FROM duckdb_columns() "
            "WHERE table_name = ? ORDER BY column_index", [table]).fetchall()
        rules = con.execute(
            "SELECT constraint_type, constraint_column_names, referenced_table, constraint_text "
            "FROM duckdb_constraints() WHERE table_name = ?", [table]).fetchall()
        # Bileşik UNIQUE sütunları tek başına benzersiz değildir; yalnız ayrıca listelenir.
        keys = {kind: {c for k, cols, _, _ in rules if k == kind
                       and (k == "PRIMARY KEY" or len(cols) == 1) for c in cols}
                for kind in ("PRIMARY KEY", "UNIQUE")}
        tables[table] = {
            "columns": [(n, t, nullable, default, comments.get((table, n), ""))
                        for n, t, nullable, default in columns],
            "pk": keys["PRIMARY KEY"], "uq": keys["UNIQUE"],
            "fk": {cols[0]: ref for k, cols, ref, _ in rules if k == "FOREIGN KEY"},
            "checks": [text for k, _, _, text in rules if k == "CHECK"],
            "composite": [(k, cols) for k, cols, _, _ in rules
                          if k in ("PRIMARY KEY", "UNIQUE") and len(cols) > 1],
        }
    return tables


def markdown(tables: dict) -> str:
    out = []
    for name, info in tables.items():
        out += [f"### `{name}`", "", "| Sütun | Tip | Anahtar / kısıt | Açıklama |", "|---|---|---|---|"]
        for column, kind, nullable, default, note in info["columns"]:
            marks = []
            if column in info["pk"]:
                marks.append("PK")
            if column in info["fk"]:
                marks.append(f"FK → {info['fk'][column]}")
            if column in info["uq"]:
                marks.append("UNIQUE")
            if not nullable:
                marks.append("NOT NULL")
            if default is not None:
                marks.append(f"varsayılan {default}")
            cells = [f"`{column}`", kind, ", ".join(marks), note]
            out.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")
        for kind, columns in info["composite"]:
            out.append(f"\nBileşik {kind}: ({', '.join(columns)})")
        if info["checks"]:
            out += ["", "CHECK kısıtları:", ""]
            out += [f"- `{' '.join(c.split())}`" for c in info["checks"]]
        out.append("")
    return "\n".join(out)


def font(size: int):
    for path in FONTS:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


class Canvas:
    def __init__(self, width: int, height: int, title: str, tables: dict):
        self.image = Image.new("RGB", (width, height), "white")
        self.draw = ImageDraw.Draw(self.image)
        self.tables, self.boxes = tables, {}
        self.draw.text((40, 24), title, fill="black", font=font(38))

    def box(self, name: str, x: int, y: int, only: set[str] | None = None) -> None:
        info = self.tables[name]
        rows = [c for c in info["columns"] if only is None or c[0] in only]
        height = HEAD + ROW * len(rows) + 10
        head = "#1f4e79" if name.startswith("fact") else "#2e75b6" if name.startswith(
            ("dim", "musteri")) else "#595959"
        self.draw.rectangle([x, y, x + WIDTH, y + height], outline=head, width=3, fill="#fbfbfb")
        self.draw.rectangle([x, y, x + WIDTH, y + HEAD], fill=head)
        self.draw.text((x + 14, y + 9), name, fill="white", font=font(26))
        anchors = {}
        for number, (column, kind, *_) in enumerate(rows):
            top = y + HEAD + 5 + ROW * number
            mark = "PK" if column in info["pk"] else "FK" if column in info["fk"] else (
                "UQ" if column in info["uq"] else "")
            self.draw.text((x + 12, top + 4), mark, fill="#a33", font=font(18))
            self.draw.text((x + 52, top + 2), column, fill="black", font=font(21))
            self.draw.text((x + WIDTH - 12, top + 4), kind.split("(")[0] if kind.startswith("ENUM")
                           else kind, fill="#666", font=font(18), anchor="ra")
            anchors[column] = top + ROW // 2
        self.boxes[name] = (x, y, x + WIDTH, y + height, anchors)

    def link(self, points: list[tuple[int, int]], one: str = "1", many: str = "N",
             dashed: bool = False) -> None:
        """İlk nokta '1' tarafı, son nokta 'N' tarafıdır."""
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            if not dashed:
                self.draw.line([x1, y1, x2, y2], fill="#444", width=3)
                continue
            length = max(abs(x2 - x1), abs(y2 - y1)) or 1
            for start in range(0, length, 18):
                a, b = start / length, min(start + 10, length) / length
                self.draw.line([x1 + (x2 - x1) * a, y1 + (y2 - y1) * a,
                                x1 + (x2 - x1) * b, y1 + (y2 - y1) * b], fill="#888", width=3)
        for (x, y), (nx, ny), label in [(points[0], points[1], one), (points[-1], points[-2], many)]:
            dx = 16 if nx > x else -30 if nx < x else 8
            dy = 8 if ny > y else -34 if ny < y else -32
            self.draw.text((x + dx, y + dy), label, fill="#a33", font=font(26))

    def note(self, x: int, y: int, text: str) -> None:
        self.draw.multiline_text((x, y), text, fill="#333", font=font(22), spacing=8)


def star(tables: dict) -> Image.Image:
    c = Canvas(2300, 1900, "Anka Perakende — Yıldız Şema", tables)
    c.box("fact_satis", 870, 420)
    c.box("dim_tarih", 60, 110)
    c.box("dim_urun", 60, 1080)
    c.box("dim_sube", 1680, 110)
    c.box("dim_musteri", 1680, 540)
    c.box("musteri_esleme", 1680, 1180)
    fact = c.boxes["fact_satis"]
    for dim, key, turn in [("dim_tarih", "tarih_key", 745), ("dim_urun", "urun_key", 745),
                           ("dim_sube", "sube_key", 1520), ("dim_musteri", "musteri_key", 1610)]:
        box = c.boxes[dim]
        left = box[0] < fact[0]
        start = (box[2] if left else box[0], box[4][key])
        end = (fact[0] if left else fact[2], fact[4][key])
        c.link([start, (turn, start[1]), (turn, end[1]), end])
    person, mapping = c.boxes["dim_musteri"], c.boxes["musteri_esleme"]
    c.link([(person[0] + 280, person[3]), (person[0] + 280, mapping[1])])
    c.note(60, 1640, "Granülarite: fact_satis'te bir satır = kabul edilmiş tek bir işlem olayı\n"
                     "(bir sipariş satırının satışı ya da o satıra ait tek bir iade).\n"
                     "Düz çizgi: FOREIGN KEY. İade → satış bağı (orijinal_satis_key) mantıksaldır.\n"
                     "Denetim, referans ve tahmin tabloları 2. sayfadadır.")
    return c.image


def audit(tables: dict) -> Image.Image:
    c = Canvas(2500, 2000, "Anka Perakende — Denetim, referans ve tahmin tabloları", tables)
    c.box("etl_calistirma", 60, 110)
    c.box("etl_kaynak_dosya", 60, 420)
    c.box("etl_mutabakat", 60, 750)
    c.box("etl_duzeltme", 60, 1140)
    c.box("fact_satis", 660, 110, only={"satis_key", "siparis_no", "satir_no", "islem_tipi",
                                        "orijinal_satis_key", "dosya_key"})
    c.box("etl_red", 1260, 110)
    c.box("etl_cakisma", 1860, 110)
    c.box("etl_uyari", 660, 480)
    c.box("ref_kur", 660, 840)
    c.box("ref_tatil", 1260, 900)
    c.box("fact_tahmin", 1860, 900)
    b = c.boxes
    run, source = b["etl_calistirma"], b["etl_kaynak_dosya"]
    c.link([(run[0] + 280, run[3]), (run[0] + 280, source[1])])
    c.link([(source[0] + 280, source[3]), (source[0] + 280, b["etl_mutabakat"][1])])
    fact = b["fact_satis"]
    c.link([(source[2], source[4]["dosya_key"]), (640, source[4]["dosya_key"]),
            (640, fact[4]["dosya_key"]), (fact[0], fact[4]["dosya_key"])])
    for name in ("etl_uyari", "etl_cakisma"):
        other = b[name]
        if name == "etl_uyari":
            c.link([(fact[0] + 280, fact[3]), (fact[0] + 280, other[1])], dashed=True)
        else:
            c.link([(fact[0] + 200, fact[1]), (fact[0] + 200, 90), (other[0] + 280, 90),
                    (other[0] + 280, other[1])], dashed=True)
    c.note(60, 1600, "Düz çizgi: FOREIGN KEY; kesik çizgi: mantıksal bağ.\n"
                     "etl_red ve etl_cakisma dosya_key ile etl_kaynak_dosya'ya; etl_duzeltme ve etl_uyari\n"
                     "calistirma_key ile etl_calistirma'ya bağlıdır (çizgiler okunabilirlik için çizilmedi).\n"
                     "fact_tahmin yalnız tahmin.py tarafından oluşturulur; hiçbir tabloya bağlı değildir.")
    return c.image


def main() -> None:
    tables = read_schema()
    docs = ROOT / "docs"
    pages = [star(tables), audit(tables)]
    pages[0].save(docs / "star_schema.png")
    pages[1].save(docs / "star_schema_denetim.png")
    pages[0].save(docs / "star_schema.pdf", save_all=True, append_images=pages[1:], resolution=150)
    model = docs / "data_model.md"
    text = model.read_text(encoding="utf-8")
    head, tail = text.split(START)[0], text.split(END)[1]
    model.write_text(f"{head}{START}\n\n{markdown(tables)}\n{END}{tail}", encoding="utf-8")


if __name__ == "__main__":
    main()
