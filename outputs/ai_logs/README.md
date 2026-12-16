# Claude konuşma kayıtları

Ödev tüm konuşmaların teslimini istiyor; eksikse karar raporu puanı yarıya iner.

| Dosya | İçerik | Git'te |
|---|---|---|
| [konusma.md](konusma.md) | Promptlar, Claude yanıtları, kullanılan araçların adları | Evet |
| [promptlar.md](promptlar.md) | Yalnız promptlar | Evet |
| `orijinal/` | Ham `.jsonl` kayıtları ve uygulamanın dışa aktarma zip'i | **Hayır**, teslim zip'ine eklenmeli |

Güncellemek için: `python tools/konusma_aktar.py`. Teslimden hemen önce yeniden çalıştırın; döküm
yalnızca çalıştırıldığı ana kadarını içerir. Claude Code eski kayıtları bir süre sonra siler.

## Bilinen eksikler

- `PLAN.md` dosyasını oluşturan konuşma bu bilgisayardaki oturum kayıtlarında bulunamadı.
  Başka bir yerde (ör. claude.ai) yapıldıysa oradan dışa aktarılıp bu klasöre eklenmeli.
- Başka araç, hesap veya bilgisayarda yapılan konuşmalar da elle eklenmeli.
