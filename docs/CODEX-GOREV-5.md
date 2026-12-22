# Codex görevi 5: geçmişi temizle (freeze commit'i koruyarak)

Durum: özel içerik (kesim sözcükleri, yerel yollar) yalnız `1aab00c` ve `db6dbc2` commit'lerinde var. `dbd2af5` (freeze, tag `pre-test-freeze`) temiz. Freeze commit'inin hash'i kanıt olduğu için **değişmemeli**.

1. Yedek: `git branch backup/pre-clean main` (yerelde kalır, asla push edilmez).
2. `main` dalını şöyle yeniden kur: `dbd2af5`'in üstüne, `2c8bf8a`'nın ağacıyla birebir aynı tek bir commit.
   Örnek: `git checkout -B main dbd2af5 && git read-tree -u --reset 2c8bf8a && git commit -m "product, review and release package (post-test)"`
   Ardından `docs/report/REPORT-DRAFT.md` (Claude güncelledi, v0.3.1) ayrı bir commit olsun: `report draft v0.3.1`.
3. `codex/mecra-ab` dalını sil veya `main`'e eşitle. Push edilecek tek dal `main`.
4. Kontrol:
   - `git diff 2c8bf8a main -- . ':!docs/report/REPORT-DRAFT.md'` boş olmalı.
   - `git rev-parse pre-test-freeze^{commit}` hâlâ `dbd2af5…` olmalı.
   - `git rev-list main` içinde `1aab00c` ve `db6dbc2` bulunmamalı.
   - `main` geçmişindeki her commit'te yerel kullanıcı yolu ve `kesimler.csv` sözcük sütunu taraması sıfır olmalı.
   - `scripts/check_public.py` ve temiz klon doğrulaması (83 satır) tekrar geçmeli.
5. Push etme. Bitince `git log --oneline main`, tarama çıktısı ve doğrulama sonucunu ver.
