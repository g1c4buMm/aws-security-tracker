#!/usr/bin/env bash
# Uso: scripts/atualizar-semana.sh 2026-10-26
set -euo pipefail

SEMANA="${1:?Informe a segunda-feira, ex.: 2026-10-26}"
PIPELINE="$HOME/Projetos/aws-security-launch-radar-latam"

# Número ISO da semana, ex.: W44
WN=$(date -j -f "%Y-%m-%d" "$SEMANA" "+%V" 2>/dev/null || date -d "$SEMANA" "+%V")
WN=$(printf "%02d" "$((10#$WN))")
DIR="weekly/2026-W$WN"

echo "==> Semana W$WN ($SEMANA a fim da semana)"

# 1. Dados do tracker
python3 scripts/update_week.py "$SEMANA"

# 2. Materiais do radar (post, HTML, e-mail)
#    PREENCHA com o comando real do pipeline. Ele deve gravar em $DIR.
mkdir -p "$DIR"
( cd "$PIPELINE" && PIPELINE_CMD_AQUI --semana "$SEMANA" --saida "$PWD/../aws-security-tracker/$DIR" )

# 3. Confere que os arquivos existem
for f in data/weeks/w$WN.json; do
  [ -s "$f" ] || { echo "Falta $f"; exit 1; }
done
[ -n "$(ls -A "$DIR")" ] || { echo "Pasta $DIR vazia"; exit 1; }

# 4. Commit e push
git add data/weeks "$DIR"
if git diff --cached --quiet; then
  echo "Sem mudanças para commitar."
else
  git commit -m "Tracker: atualiza W$WN" \
    -m "Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>"
  git push origin main
fi

# 5. Deploy e acompanhamento
gh workflow run "Build and deploy tracker" --ref main
sleep 5
gh run watch "$(gh run list --workflow "Build and deploy tracker" --limit 1 --json databaseId --jq '.[0].databaseId')"

echo "==> Pronto: https://g1c4bumm.github.io/aws-security-tracker/"
