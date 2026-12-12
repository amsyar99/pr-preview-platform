# PR Preview Platform

Every pull request gets its own live copy of the app, on Kubernetes, with its own URL. When the PR closes, the copy is deleted.

## Status

- [x] Sample app with a `/health` endpoint (`sample-app/app.py`)
- [x] Dockerfile, built and tested locally
- [x] Kubernetes manifest for one preview (`k8s/preview.yaml`): namespace, quota, deployment, service, ingress
- [x] Local `kind` cluster with ingress-nginx
- [x] Manual deploy of `pr-42` works at `http://pr-42.localtest.me`
- [x] Script to create, list, and delete previews by PR number (`scripts/preview.sh`)
- [x] Control API with `POST /previews`, `GET /previews`, `DELETE /previews/:id` (`api/server.py`)
- [x] Single-page UI that lists and creates previews (`api/index.html`)
- [x] GitHub Actions workflow: build image on PR open, deploy, tear down on close (`.github/workflows/preview.yml`)
- [ ] Helm chart in place of raw manifests
- [ ] Public hosting (see the notes below)

## Quick use: the preview script

After the cluster and ingress are set up (steps 1–2 below), use the script:

```bash
scripts/preview.sh create 42                 # deploy pr-42 from pr-sample:local
scripts/preview.sh create 43 my-image:tag    # deploy with a different image
scripts/preview.sh list                      # show running previews and URLs
scripts/preview.sh delete 42                 # remove pr-42 and everything in it
```

`create` waits until the URL returns 200 before it reports ready. Set `PREVIEW_DOMAIN` to use a different domain.

## Control API and UI

Start the API (Python 3, no dependencies), then open the page:

```bash
python3 api/server.py          # serves on http://localhost:8000
```

Open http://localhost:8000 to create and delete previews from the browser.

| Method | Path | Does |
|---|---|---|
| GET | `/previews` | list running previews |
| POST | `/previews` | create one, body `{"pr": 44}` |
| DELETE | `/previews/44` | delete one |

The API calls `scripts/preview.sh` for create and delete, so that logic lives in one place. It only listens on `127.0.0.1`, so it isn't reachable from other machines.

## Run it locally

Requirements: Docker, `kind`, `kubectl`, `helm`.

```bash
# 1. Create the cluster with ingress
kind create cluster --name previews --config k8s/kind-config.yaml
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/main/deploy/static/provider/kind/deploy.yaml
kubectl wait --namespace ingress-nginx --for=condition=ready pod \
  --selector=app.kubernetes.io/component=controller --timeout=240s

# 2. Build the app image and load it into the cluster
docker build -t pr-sample:local sample-app/
kind load docker-image pr-sample:local --name previews

# 3. Deploy preview 42
sed -e 's/PR_NUMBER/42/g' -e 's|IMAGE|pr-sample:local|g' k8s/preview.yaml | kubectl apply -f -

# 4. Open it
curl http://pr-42.localtest.me/

# 5. Delete the preview
kubectl delete namespace pr-42
```

`localtest.me` is a public DNS name that points to `127.0.0.1`, so the preview works without editing `/etc/hosts`. It only works on your own machine.

## Architecture

```
GitHub PR opened
   -> CI builds Docker image
   -> platform creates namespace pr-<n>
   -> deploys image + service + ingress
   -> posts link pr-<n>.<domain>
PR closed
   -> platform deletes namespace pr-<n>
```

Each preview is one namespace, so deleting the namespace removes everything in it. The ResourceQuota caps how much one preview can use.

## GitHub Actions setup

The workflow needs two settings in the repo:

- Secret `KUBECONFIG_B64`: `base64 < kubeconfig` for the target cluster.
- Variable `PREVIEW_DOMAIN`: a wildcard DNS name pointing at the cluster's ingress, e.g. `previews.example.com`.

Images are pushed to GHCR as `ghcr.io/<owner>/<repo>/sample-app:pr-<n>-<sha>`. The cluster must be able to pull them; a private package needs an image pull secret, which the workflow does not create yet.

Fork PRs are skipped. The workflow has not been run against a real cluster yet.

## Notes on going public

A public version needs a server with a public IP, HTTPS, and auth on the control API. Running untrusted code from strangers' PRs on your cluster is risky, so deploy previews only for your own PRs or with a maintainer's approval. See the risk list in the design notes before opening this up.
