#!/bin/zsh
cd "$(dirname "$0")" || exit 1
if [[ ! -x .venv/bin/python ]]; then
  echo "Önce README içindeki Uygulama kurulumunu tamamla."
  read -r "?Kapatmak için Enter tuşuna bas."
  exit 1
fi
exec .venv/bin/python -B -m podcast_cut_tr app
