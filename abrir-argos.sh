#!/bin/sh
# ARGOS no computador (Mac e Linux): liga o servidor local da pasta "site" e abre a Central no navegador.
cd "$(dirname "$0")" || exit 1
exec python3 servidor.py "$@"
