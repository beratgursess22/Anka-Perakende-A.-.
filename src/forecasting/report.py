"""Tahmin çıktıları: tablolar, grafikler ve docs/tahmin_modeli.md.

python -m src.forecasting.report --ambar data/warehouse/anka.duckdb --duyarlilik data/raw
"""
import argparse
from pathlib import Path

import duckdb
import pandas as pd

from src.forecasting import eda, plots
from src.forecasting.models import LEVEL, MODELS
from src.forecasting.pipeline import SELECTION_RULE, Result, run, stored
from src.forecasting.series import FORECAST_MONTHS, HORIZON, load_monthly, months, split

ROOT = Path(__file__).resolve().parents[2]


def money(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


def number(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def table(headers: list[str], rows: list[list]) -> list[str]:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    return out + ["| " + " | ".join(str(c) for c in row) + " |" for row in rows] + [""]


def comparison(result: Result) -> pd.DataFrame:
    return pd.DataFrame([{"model": c.name, **c.scores, "parametre": c.fit.n_params,
                          "yakinsadi": c.fit.converged, "secilebilir": c.eligible,
                          "secilen": c.name == result.chosen.name,
                          "not": "; ".join(c.fit.notes)} for c in result.candidates])


def backtest_table(result: Result) -> pd.DataFrame:
    _, test = split(result.series)
    frame = pd.DataFrame({"gerceklesen": test})
    for candidate in result.candidates:
        frame[candidate.name] = candidate.fit.forecast
    return frame.rename_axis("ay")


def spread(series: pd.Series) -> pd.DataFrame:
    """Her modelin 30 ayla kurulunca verdiği tahmin (model belirsizliği; seçimde kullanılmaz)."""
    frame = pd.DataFrame({name: function(series, HORIZON).forecast
                          for name, (function, _) in MODELS.items()}, index=FORECAST_MONTHS)
    return frame.rename_axis("ay")


def branch_effect(result: Result, by_branch: pd.DataFrame, new: list[str]) -> dict:
    series = result.series
    same = series - by_branch[new].sum(axis=1).reindex(series.index).fillna(0.0)
    function = MODELS[result.chosen.name][0]
    split_forecast = function(same, HORIZON).forecast + by_branch[new].iloc[-12:].sum(axis=1).mean()
    return {"same": same, "same_yearly": eda.yearly(same), "split_forecast": split_forecast,
            "share": float(100 * (1 - same.iloc[-12:].sum() / series.iloc[-12:].sum()))}


def draw(folder: Path, result: Result, by_branch: pd.DataFrame, new: list[str], effect: dict) -> None:
    series = result.series
    train, test = split(series)
    labels = [f"{m:%m.%y}" for m in series.index]
    million = lambda values: [None if pd.isna(v) else v / 1e6 for v in values]
    plots.lines(folder / "01_aylik_seri.png", "Aylık net satış, Ocak 2023 – Haziran 2025",
                "milyon TL; 12 aylık ortalama eğilimi gösterir", labels,
                {"Net satış": million(series), "12 ay ortalaması": million(series.rolling(12).mean())}, every=3)
    names = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
    plots.lines(folder / "02_yillara_gore.png", "Yıllara göre aylık net satış", "milyon TL", names,
                {str(year): million(series[series.index.year == year].reindex(months(pd.Timestamp(year, 1, 1), 12)))
                 for year in (2023, 2024, 2025)})
    plots.bars(folder / "03_mevsim_katsayilari.png", "Mevsim katsayıları (eğitim dönemi, 24 ay)",
               "çarpımsal ayrıştırma; 1,00 = ortalama ay", names, list(eda.seasonal_indices(train)))
    plots.bars(folder / "04_otokorelasyon.png", "Otokorelasyon (log net satış, 30 ay)",
               "gecikme (ay)", [str(i) for i in range(1, 14)], list(eda.autocorrelation(series)))
    test_labels = [f"{m:%m.%Y}" for m in test.index]
    chosen = result.chosen.name
    others = [c for c in result.candidates if c.eligible and c.name != chosen]
    others = sorted(others, key=lambda c: c.scores["wape"])[:2]
    plots.lines(folder / "05_gecmis_donem.png", "Geçmiş dönem testi: Ocak–Haziran 2025",
                "milyon TL; model 2023–2024 ile kuruldu (seçilen ve ona en yakın iki model)", test_labels,
                {"Gerçekleşen": million(test), chosen: million(result.chosen.fit.forecast),
                 **{c.name: million(c.fit.forecast) for c in others}})
    total = len(series) + HORIZON
    all_months = months(series.index[0], total)
    pad = [None] * (len(series) - 1)
    last = series.iloc[-1]
    plots.lines(folder / "06_nihai_tahmin.png", "Temmuz–Eylül 2025 net satış tahmini",
                f"milyon TL; gölge alan yaklaşık %{int(100 * LEVEL)} tahmin aralığı",
                [f"{m:%m.%y}" for m in all_months],
                {"Gerçekleşen": million(series) + [None] * HORIZON,
                 f"Tahmin ({chosen})": pad + million([last, *result.forecast["tahmin"]])},
                band=(pad + million([last, *result.forecast["alt_sinir"]]),
                      pad + million([last, *result.forecast["ust_sinir"]])), every=3)
    fresh = by_branch[new].sum(axis=1).reindex(series.index)
    plots.lines(folder / "07_yeni_sube.png", "Yeni şubenin payı", "milyon TL", labels,
                {"Tüm şubeler": million(series), "Yeni şube hariç": million(effect["same"]),
                 "Yeni şube (" + ", ".join(new) + ")": million(fresh)}, every=3)


def build(con: duckdb.DuckDBPyConnection, input_dir: Path | None, folder: Path, document: Path) -> Result:
    series = load_monthly(con)
    train, test = split(series)
    result = run(series)
    by_branch = eda.branches(con)
    new = eda.new_branches(by_branch, eda.openings(con))
    effect = branch_effect(result, by_branch, new)
    folder.mkdir(parents=True, exist_ok=True)

    saved = stored(con)
    final = pd.DataFrame([{"ay": m, "tahmin": float(t), "alt_sinir": float(a), "ust_sinir": float(u),
                           "model": model} for m, t, a, u, model in saved])
    if final.empty:
        raise ValueError("fact_tahmin boş: önce python tahmin.py --ambar <dosya> çalıştırın")
    compare, back, models = comparison(result), backtest_table(result), spread(series)
    compare.to_csv(folder / "model_karsilastirma.csv", index=False, float_format="%.4f")
    back.to_csv(folder / "gecmis_donem_tahminleri.csv", float_format="%.2f")
    final.to_csv(folder / "nihai_tahmin.csv", index=False, float_format="%.2f")
    models.to_csv(folder / "model_belirsizligi.csv", float_format="%.2f")
    draw(folder, result, by_branch, new, effect)

    doc = ["# Satış tahmin modeli (Aşama 5)", "",
           "Bu belge `python -m src.forecasting.report` ile üretilir; elle değiştirmeyin. "
           "Yorum bölümü [tahmin_yorum.md](tahmin_yorum.md) dosyasındadır.", "",
           "## 1. Veri", "",
           f"Kaynak `v_kontrol_aylik`; {len(series)} kesintisiz ay (Ocak 2023 – Haziran 2025). "
           f"Eğitim: ilk {len(train)} ay. Test: {test.index[0]:%m.%Y} – {test.index[-1]:%m.%Y}. "
           "Sorgu Haziran 2025 ile sınırlıdır; sonradan yüklenen aylar modele girmez.", "",
           "## 2. Keşifsel analiz", "", "### Eğilim", ""]
    doc += table(["Yıl", "Ay sayısı", "Net satış (TL)", "Aynı aylara göre büyüme", "Yeni şube hariç büyüme"], [
        [int(a.yil), int(a.ay_sayisi), money(a.toplam),
         "—" if pd.isna(a.buyume_yuzde) else "%" + number(a.buyume_yuzde, 1),
         "—" if pd.isna(b.buyume_yuzde) else "%" + number(b.buyume_yuzde, 1)]
        for a, b in zip(eda.yearly(series).itertuples(), effect["same_yearly"].itertuples())])
    doc += ["![Aylık seri](../outputs/tahmin/01_aylik_seri.png)",
            "![Yıllara göre](../outputs/tahmin/02_yillara_gore.png)", "", "### Mevsimsellik", ""]
    doc += table(["Ay", "Katsayı (eğitim, 24 ay)", "Katsayı (tümü, 30 ay)"], [
        [m, number(a), number(b)] for m, a, b in
        zip(range(1, 13), eda.seasonal_indices(train), eda.seasonal_indices(series))])
    doc += ["![Mevsim](../outputs/tahmin/03_mevsim_katsayilari.png)",
            "![ACF](../outputs/tahmin/04_otokorelasyon.png)", "", "### Aykırı değer", ""]
    scores = eda.outliers(series)
    flagged = scores[scores["z"].abs() > eda.OUTLIER_Z]
    doc += [f"Yöntem: log eğilim + ay kuklası artıklarında sağlam z puanı, eşik {number(eda.OUTLIER_Z, 1)}. "
            f"Eşiği aşan ay sayısı: {len(flagged)}.", ""]
    top = scores.reindex(scores["z"].abs().sort_values(ascending=False).index).head(5)
    doc += table(["Ay", "Artık (%)", "z"], [[f"{m:%m.%Y}", number(r.artik_yuzde, 1), number(r.z)]
                                           for m, r in top.iterrows()])
    doc += ["Hiçbir ay silinmedi ya da düzeltilmedi.", "", "### Durağanlık", ""]
    doc += table(["Seri", "Gözlem", "ADF p (H0: birim kök)", "KPSS p (H0: durağan)"], [
        [r.seri, r.gozlem, number(r.adf_p, 3), number(r.kpss_p, 3)]
        for r in eda.stationarity(series).itertuples()])
    doc += ["KPSS p değerleri statsmodels tablosunun 0,01–0,10 sınırında kesilir. Bu kadar az gözlemle "
            "iki testin de gücü düşüktür.", "",
            "## 3. Modeller ve seçim ölçütü", "", f"**Seçim ölçütü:** {SELECTION_RULE}", "",
            "Her modelin yapısı tek sürüm olarak sabitlendi; test sonucuna göre ayar yapılmadı "
            "(SARIMA'nın p, q değerleri yalnız eğitim verisinde AICc ile seçilir). "
            "**Altı aylık test dönemi model seçiminde kullanılmıştır; ayrı, bağımsız bir test dönemi yoktur.** "
            "Seçilen modelin aşağıdaki hatası bu nedenle iyimser olabilir.", "",
            "## 4. Model karşılaştırması (Ocak–Haziran 2025)", ""]
    doc += table(["Model", "MAE (TL)", "RMSE (TL)", "MAPE", "WAPE", "Yanlılık", "Parametre", "Seçilebilir"], [
        [f"**{r.model}**" if r.secilen else r.model, money(r.mae), money(r.rmse), "%" + number(r.mape),
         "%" + number(r.wape), "%" + number(r.yanlilik), r.parametre,
         "evet" if r.secilebilir else ("yakınsamadı" if not r.yakinsadi else "hayır (mevsimsiz)")]
        for r in compare.itertuples()])
    doc += ["Yanlılık: toplam (tahmin − gerçekleşen) / toplam gerçekleşen; artı işaret fazla tahmin demektir.", "",
            "Model notları:", ""]
    doc += [f"- {c.name}: {'; '.join(c.fit.notes)}" for c in result.candidates if c.fit.notes]
    doc += ["", "### Geçmiş dönem tahmin ve gerçekleşen (TL)", ""]
    doc += table(["Ay", "Gerçekleşen", f"Tahmin ({result.chosen.name})", "Hata"], [
        [f"{m:%m.%Y}", money(a), money(f), "%" + number(100 * (f / a - 1), 1)]
        for m, a, f in zip(test.index, test, result.chosen.fit.forecast)])
    doc += ["Tüm modellerin tahminleri: `outputs/tahmin/gecmis_donem_tahminleri.csv`.", "",
            "![Test](../outputs/tahmin/05_gecmis_donem.png)", "",
            "## 5. Nihai tahmin (`fact_tahmin`)", "",
            f"Model **{final['model'].iloc[0]}**, 30 ayın tamamıyla yeniden eğitildi "
            f"({'; '.join(result.final_fit.notes)}).", ""]
    previous = series.reindex(FORECAST_MONTHS - pd.DateOffset(years=1))
    doc += table(["Ay", "Tahmin (TL)", "Alt (%80)", "Üst (%80)", "2024 aynı ay", "Yıllık değişim"], [
        [f"{r.ay:%m.%Y}", money(r.tahmin), money(r.alt_sinir), money(r.ust_sinir), money(p),
         "%" + number(100 * (r.tahmin / p - 1), 1)] for r, p in zip(final.itertuples(), previous)])
    doc += [f"Aralık yöntemi: {result.interval_method}. Aralık, ufuk uzadıkça genişletilmemiştir; "
            "model seçimi belirsizliğini ve yapısal değişimi içermez. Kapsama oranı sınanmamıştır.", "",
            "![Tahmin](../outputs/tahmin/06_nihai_tahmin.png)", "",
            "### Model belirsizliği: diğer modeller 30 ayla ne derdi (TL)", "",
            "Yalnız bilgi içindir; seçimde kullanılmaz.", ""]
    doc += table(["Model", *[f"{m:%m.%Y}" for m in FORECAST_MONTHS]],
                 [[name, *[money(v) for v in models[name]]] for name in models.columns])
    doc += ["## 6. Yeni şube etkisi", "",
            f"Seri başladıktan sonra açılan şube: {', '.join(new)}. Son 12 aydaki payı %{number(effect['share'], 1)}. "
            "Açılış, 2023→2024 büyümesini (yukarıdaki tablo) yapay olarak yükseltir; bu büyümenin o kısmı tekrarlanmaz. "
            f"Kıyas: seçilen model yeni şube hariç seriye kurulup yeni şubenin son 12 ay ortalaması eklenirse:", ""]
    doc += table(["Ay", "Toplam seriden (TL)", "Ayrıştırılmış (TL)", "Fark"], [
        [f"{m:%m.%Y}", money(a), money(b), "%" + number(100 * (b / a - 1), 1)]
        for m, a, b in zip(FORECAST_MONTHS, final["tahmin"], effect["split_forecast"])])
    doc += ["![Yeni şube](../outputs/tahmin/07_yeni_sube.png)", "", "## 7. Karantina kararının (K1) etkisi", ""]
    if input_dir is None:
        doc += ["Hesaplanmadı (`--duyarlilik` verilmedi).", ""]
    else:
        other = run(eda.quarantine_included(input_dir))
        difference = other.series - series
        changed = difference[difference.abs() > 0.005]
        doc += [f"Karantinadaki satırlar kabul edilseydi {len(changed)} ayın toplamı değişirdi "
                f"(toplam {money(difference.sum())} TL; en büyük aylık fark "
                f"%{number(100 * (difference / series).abs().max(), 1)}). Seçilen model: **{other.chosen.name}**, "
                f"test WAPE %{number(other.chosen.scores['wape'])}, MAPE %{number(other.chosen.scores['mape'])}.", ""]
        doc += table(["Ay", "Teslim (TL)", "Karantina dahil (TL)", "Fark"], [
            [f"{m:%m.%Y}", money(a), money(b), "%" + number(100 * (b / a - 1), 1)]
            for m, a, b in zip(FORECAST_MONTHS, final["tahmin"], other.forecast["tahmin"])])
    doc += ["## 8. Yeniden üretim ve koruma", "",
            "```bash", "python tahmin.py --ambar data/warehouse/anka.duckdb", "```", "",
            "`fact_tahmin` üç ay için doluysa `tahmin.py` onu değiştirmez. `--yeniden` ile yeniden hesaplanır; "
            "o durumda da eğitim verisi Haziran 2025 ile sınırlıdır. Haziran 2025 ve öncesine sonradan "
            "düzeltme yüklenirse `--yeniden` farklı sonuç verebilir. ETL bu tabloya dokunmaz. "
            "Test dönemi tahminleri tabloya yazılmaz.", ""]
    document.write_text("\n".join(doc), encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Tahmin tabloları, grafikleri ve belgesi")
    parser.add_argument("--ambar", type=Path, required=True)
    parser.add_argument("--duyarlilik", type=Path, help="ham veri klasörü (karantina etkisi için)")
    parser.add_argument("--cikti", type=Path, default=ROOT / "outputs" / "tahmin")
    parser.add_argument("--belge", type=Path, default=ROOT / "docs" / "tahmin_modeli.md")
    args = parser.parse_args()
    con = duckdb.connect(str(args.ambar), read_only=True)
    try:
        build(con, args.duyarlilik, args.cikti, args.belge)
    finally:
        con.close()
    print(f"Yazıldı: {args.cikti} ve {args.belge}")


if __name__ == "__main__":
    main()
