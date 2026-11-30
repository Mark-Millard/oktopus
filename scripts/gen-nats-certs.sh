#!/usr/bin/env bash
#
# scripts/gen-nats-certs.sh -- (re)generate the TLS certificates used between the
# Oktopus services and the NATS broker.
#
# Creates a new private CA and a server/client certificate signed by it, valid for the
# hostnames the compose environment uses, and writes into the output directory:
#   rootCA.pem   the CA certificate (clients use it to verify NATS)
#   cert.pem     the certificate (NATS server, and the clients' client certificate)
#   key.pem      its private key
# These are the file names deploy/compose/nats_config/nats.cfg and the .env.* files expect.
# The CA private key is NOT kept (it is deleted after signing) unless --keep-ca-key is given.
#
# Use this when the certificates have expired. An expired certificate makes every service
# fail to connect to NATS without a clear error (the controller then never opens port 8000
# and nginx answers 502). Run it, then restart the stack.
#
# Usage:
#   scripts/gen-nats-certs.sh [options] [OUTDIR]
#
#   OUTDIR                 Where to write the files (default: deploy/compose/nats_config,
#                          relative to the repo root)
#
# Options:
#   --days N               Validity in days (default: 3650)
#   --san LIST             Subject alternative names, comma separated, as
#                          DNS:name or IP:addr (default: DNS:msg_broker,DNS:localhost,
#                          IP:127.0.0.1,IP:::1). Add your host name or address here if
#                          clients connect to NATS from outside Docker.
#   --keep-ca-key          Also write rootCA-key.pem (keep it private; needed to issue more
#                          certificates from the same CA)
#   --force                Overwrite existing files in OUTDIR
#   -h, --help             Show this help
#
# Requires: openssl.

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." >/dev/null 2>&1 && pwd)"

OUTDIR="$REPO_ROOT/deploy/compose/nats_config"
DAYS=3650
SAN="DNS:msg_broker,DNS:localhost,IP:127.0.0.1,IP:::1"
KEEP_CA=0
FORCE=0

usage() { awk 'NR>1 { if ($0 ~ /^#/) { sub(/^# ?/, ""); print } else exit }' "${BASH_SOURCE[0]}"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --days) DAYS="${2:?--days needs a value}"; shift 2 ;;
    --san) SAN="${2:?--san needs a value}"; shift 2 ;;
    --keep-ca-key) KEEP_CA=1; shift ;;
    --force) FORCE=1; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "error: unknown option: $1" >&2; usage >&2; exit 2 ;;
    *) OUTDIR="$1"; shift ;;
  esac
done

[[ "$DAYS" =~ ^[0-9]+$ ]] && [ "$DAYS" -ge 1 ] || { echo "error: --days must be a positive integer" >&2; exit 2; }
command -v openssl >/dev/null 2>&1 || { echo "error: 'openssl' is required but not found on PATH" >&2; exit 1; }
[ -d "$OUTDIR" ] || { echo "error: output directory not found: $OUTDIR" >&2; exit 1; }

FILES=(rootCA.pem cert.pem key.pem)
[ "$KEEP_CA" -eq 1 ] && FILES+=(rootCA-key.pem)
if [ "$FORCE" -ne 1 ]; then
  for f in "${FILES[@]}"; do
    if [ -e "$OUTDIR/$f" ]; then
      echo "error: $OUTDIR/$f already exists; pass --force to overwrite" >&2
      exit 1
    fi
  done
fi

WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT

echo "==> generating CA and certificate (valid $DAYS days, SAN: $SAN)"
openssl req -x509 -newkey rsa:2048 -nodes -keyout "$WORK/rootCA-key.pem" -out "$WORK/rootCA.pem" \
  -days "$DAYS" -subj "/O=Oktopus/CN=Oktopus NATS CA" 2>/dev/null
openssl req -newkey rsa:2048 -nodes -keyout "$WORK/key.pem" -out "$WORK/cert.csr" \
  -subj "/O=Oktopus/CN=msg_broker" 2>/dev/null
printf 'subjectAltName=%s\nextendedKeyUsage=serverAuth,clientAuth\n' "$SAN" > "$WORK/ext.cnf"
openssl x509 -req -in "$WORK/cert.csr" -CA "$WORK/rootCA.pem" -CAkey "$WORK/rootCA-key.pem" \
  -CAcreateserial -out "$WORK/cert.pem" -days "$DAYS" -extfile "$WORK/ext.cnf" 2>/dev/null

openssl verify -CAfile "$WORK/rootCA.pem" "$WORK/cert.pem" >/dev/null \
  || { echo "error: generated certificate does not verify" >&2; exit 1; }

# The containers read these files, so they must be readable by other users (as in the repo).
install -m 644 "$WORK/rootCA.pem" "$OUTDIR/rootCA.pem"
install -m 644 "$WORK/cert.pem"   "$OUTDIR/cert.pem"
install -m 644 "$WORK/key.pem"    "$OUTDIR/key.pem"
[ "$KEEP_CA" -eq 1 ] && install -m 600 "$WORK/rootCA-key.pem" "$OUTDIR/rootCA-key.pem"

echo "==> wrote to $OUTDIR:"
for f in "${FILES[@]}"; do echo "    $f"; done
openssl x509 -in "$OUTDIR/cert.pem" -noout -enddate | sed 's/^/    cert.pem /'
echo "Restart the stack so the services pick up the new certificates:"
echo "    ./install-release.sh -s && ./install-release.sh -r      (release package)"
echo "    docker compose down && docker compose up -d             (source tree)"
