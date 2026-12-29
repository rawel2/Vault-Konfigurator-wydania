# Konfigurator VAULT w kontenerze (np. Synology Container Manager, Docker na Linuxie).
# VAULT configurator in a container (e.g. Synology Container Manager, Docker on Linux).
#
# Obraz pobiera przy budowaniu najnowsze wydanie (vault-konfigurator.zip) i trzyma je w /opt/vault-konfigurator.
# Przy starcie (docker-entrypoint.sh) program jest kopiowany do wolumenu /vault/konfigurator – tam zostają
# ustawienia.json, pamięć geometrii, siatki_cache i wyniki skanu, więc przebudowa obrazu ich nie kasuje.
#   docker build -t vault-konfigurator .                       – najnowsze wydanie / latest release
#   docker build --build-arg ZIP_URL=<adres zip> .             – konkretne wydanie / a specific release
#   plik vault-konfigurator.zip obok Dockerfile = paczka lokalna (bez pobierania) / local package next to the Dockerfile
# Pomysł i pierwsza wersja obrazu: DocBig (https://github.com/DocBigs-Lab/vault-konfigurator-docker, MIT).
FROM python:3.12-slim

ARG ZIP_URL=https://github.com/rawel2/Vault-Konfigurator-wydania/releases/latest/download/vault-konfigurator.zip
ENV VAULT_BIND=0.0.0.0 \
    VAULT_HOSTS= \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUTF8=1

# curl: pobranie paczki i healthcheck; tzdata: strefa czasowa (TZ) w datach wyników; fonts-wqy-microhei: chińskie znaki
# na etykietach (łacińska czcionka jest w programie, czcionki/)
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ca-certificates tzdata fonts-wqy-microhei \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir --disable-pip-version-check 'numpy>=1.21,<3' 'manifold3d>=3,<4' 'fonttools>=4.40,<5'

# .dockerignore przepuszcza tylko te dwa pliki (w folderze projektu mogą leżeć gigabajty STL)
COPY docker-entrypoint.sh vault-konfigurator.zip* /tmp/ctx/
RUN set -e; \
    if [ -f /tmp/ctx/vault-konfigurator.zip ]; then echo "paczka lokalna"; \
    else curl -fsSL -o /tmp/ctx/vault-konfigurator.zip "$ZIP_URL"; fi; \
    python -c "import zipfile; zipfile.ZipFile('/tmp/ctx/vault-konfigurator.zip').extractall('/opt/vault-konfigurator')"; \
    install -m 755 /tmp/ctx/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh; \
    rm -rf /tmp/ctx; \
    cat /opt/vault-konfigurator/wersja.txt

VOLUME ["/vault/konfigurator", "/vault/vault2", "/vault/do_druku"]
EXPOSE 8766
HEALTHCHECK --interval=60s --timeout=5s --start-period=30s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8766/api/ping >/dev/null || exit 1

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
