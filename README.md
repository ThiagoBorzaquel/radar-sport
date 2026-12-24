# Radar Sport

Jogos, tabelas, notícias e o lado financeiro do esporte (futebol, NBA/WNBA, NFL, tênis, F1, UFC, NHL, MLB).
Só fontes públicas. GitHub Actions coleta a cada 10 min e publica o JSON na branch `data`; a Vercel serve o site estático.

## Publicar (GitHub + Vercel)
1. Crie o repositório **radar-sport** (público) em ThiagoBorzaquel e suba todos os arquivos desta pasta na `main`.
2. GitHub > Settings > Actions > General > *Workflow permissions* = **Read and write**.
3. GitHub > Actions > "Atualizar dados" > **Run workflow**. Confira que a branch `data` foi criada e que abre:
   https://raw.githubusercontent.com/ThiagoBorzaquel/radar-sport/data/data.json
4. Vercel > Add New Project > importe o repositório. Framework: **Other**; sem Build Command; Output = raiz.
   O `vercel.json` já impede deploys da branch `data` (senão cada coleta geraria um deploy).
5. Se o domínio não for `radar-sport.vercel.app`, troque nos arquivos `index.html` (canonical, og:url, JSON-LD), `sitemap.xml` e `robots.txt`.

## Como funciona
- `scripts/update.py` -> `collect_data()` (ESPN pública para jogos/tabelas/notícias, Yahoo Finance para ações/ETFs, RSS e Google News).
- `scripts/build_snapshot.py` reaproveita a última seção boa se uma fonte falhar e não publica se TUDO falhar.
- `index.html` lê o JSON da branch `data` (com `data/data.json` local como reserva).

## Limitações
- ESPN e Yahoo são APIs públicas não oficiais: podem mudar ou limitar. Para uso comercial, troque por fontes licenciadas.
- O agendador do GitHub atrasa/pula execuções: placares ao vivo têm de 10 a 25 min de atraso.
- Basquete internacional (FIBA/Euroliga) e campeonatos estaduais não estão na ESPN pública usada aqui.
