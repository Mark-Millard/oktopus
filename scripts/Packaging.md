# Packaging and installing Oktopus

| Script | Run by | Purpose |
| --- | --- | --- |
| `make-release.sh` | the maintainer, on the build host | builds a release tarball |
| `install-release.sh` | the recipient, from the unpacked tarball | loads the images and optionally starts/stops Oktopus |
| `ReleaseNotes.template.txt` | `make-release.sh` | template for the `ReleaseNotes.txt` shipped in the package |

## 1. Building a package

The package bundles, for **amd64 and arm64** (or just one with `--platforms`), every Oktopus image (any service in
`deploy/compose/docker-compose.yaml` with a `build:` block) and the third-party images the compose
file uses (`nats`, `mongo`, `nginx`; Portainer only with `--with-portainer`). The target machine
needs no Internet access and builds nothing. The compose file is the single source of truth for the
image list and build contexts.

Images are taken from a registry as `<registry>/oktopusp/<service>:<tag>`
(default `localhost:5000/oktopusp/<service>:latest`).

### Prerequisites

Docker with the Compose plugin and buildx, plus a registry the builder can push to, e.g.:

```bash
docker run -d -p 5000:5000 --name registry registry:2
docker buildx create --name system-builder --driver docker-container \
  --driver-opt network=host --use      # a local http registry may need a buildkitd config
export BUILDX_BUILDER=system-builder
```

Either build and push the images yourself, or let the script do it with `--build`.

### Build a release

```bash
scripts/make-release.sh v1.2 --build     # build+push both platforms, then package
scripts/make-release.sh v1.2             # package images already in the registry
```

`<version>` may be given with or without the leading `v`. The script:

1. (with `--build`) runs `docker buildx build --platform linux/amd64,linux/arm64 --push` per image;
2. pulls each image for each platform and saves them all into one tar per platform;
3. stages `releases/<version>_<date>/` and packs `releases/oktopus_<version>_<date>.tar.gz`.

Layout:

```
v1.2_20261116/
├── oktopus-images_amd64_v1.2_20261116.tar
├── oktopus-images_arm64_v1.2_20261116.tar
├── images.list                  # "<saved ref> <ref used by the compose file>"
├── docker-compose-release.yaml  # no build: blocks, Oktopus images pinned to :v1.2
├── .env   .env.*   nats_config/   nginx.conf   firmwares/   images/
├── install-release.sh           # mode 700
└── ReleaseNotes.txt
```

### Options

| Option | Meaning | Default |
| --- | --- | --- |
| `<version>` | release version (required) | |
| `--registry HOST:PORT` | registry to pull from / push to | `localhost:5000` |
| `--prefix NAME` | repository prefix and image name prefix | `oktopusp` |
| `--tag TAG` | registry tag | `latest` |
| `--build` | build and push multi-platform images first | off |
| `--platforms LIST` | platforms to build and bundle: `amd64`, `arm64` or `amd64,arm64` | `amd64,arm64` |
| `--with-portainer` | also bundle Portainer | off |
| `--outdir DIR` | where to stage and write the release | `releases/` |
| `--force` | overwrite a release of the same version and date | off |
| `-h`, `--help` | usage | |

`releases/` is git-ignored. A failed build removes the incomplete release directory.

## 2. Installing a package

On the target (Docker + Compose plugin; amd64 or arm64):

```bash
tar -xzf oktopus_<version>_<date>.tar.gz
cd <version>_<date>
# edit .env.* and replace the default NATS credentials/certs as needed
./install-release.sh          # load the images for this CPU
./install-release.sh -r       # ... and start Oktopus
./install-release.sh -s       # stop and remove the containers (data kept)
./install-release.sh -d       # stop, then remove the installed Oktopus images
```

`-d` removes the `oktopusp/*` images listed in `images.list` after stopping every container; the
third-party images (nats, mongo, nginx) are kept unless `--include-third-party` is also given, and
images still in use are skipped with a warning. Data directories are never touched.

`--profiles LIST` (or `COMPOSE_PROFILES`) selects the compose profiles; the default is
`nats,controller,cwmp,mqtt,stomp,ws,adapter,frontend`. Loading tags each image with the name in
`images.list` and removes the temporary registry tag unless it was already on the machine.

### NATS certificates

The services talk to NATS over TLS using the files in `deploy/compose/nats_config/`
(`rootCA.pem`, `cert.pem`, `key.pem`), which `make-release.sh` copies into every package. If they
expire, every service silently fails to connect to NATS: the controller never opens port 8000 and
nginx answers 502 on `/api`. To regenerate them (valid 10 years by default):

```bash
scripts/gen-nats-certs.sh --force                 # repo copy, then rebuild the release
scripts/gen-nats-certs.sh --force <release>/nats_config   # fix an already installed package
```

Run `./install-release.sh -s && ./install-release.sh -r` afterwards. The CA private key is deleted
after signing unless `--keep-ca-key` is given. Use `--san` to add the host name or address if
clients connect to NATS from outside Docker.

### Changing host ports

Host-side ports are set in `.env` (`PORT_NGINX`, `PORT_FRONTEND`, `PORT_CONTROLLER`, ...), which
`docker-compose-release.yaml` requires; there are no defaults in the compose file. Edit the values,
then run `./install-release.sh -r` again. Only the host side changes: containers still talk to each
other on the standard ports, and nginx reaches frontend/controller/file-server over the compose
network. For the source tree, edit `deploy/compose/.env` the same way.

Default published ports: frontend 3000, controller API 8000, nginx 80, file-server 8004, NATS 4222,
MQTT 1883/8883, WebSockets 8080, STOMP 61613, ACS 9292, socketio 5000, MongoDB 27017.
