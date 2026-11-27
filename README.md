# DevOps Pipeline Learning Lab

This repository is a hands-on lab for learning how a code change moves from a developer's machine through testing and security checks to a Kubernetes deployment.

The target is to automate the flow below with GitHub Actions:

```mermaid
flowchart TD
    A[Push code to GitHub] --> B[Unit tests and coverage]
    B --> C[SonarQube analysis and quality gate]
    C --> D[Build container image]
    D --> E[Trivy vulnerability scan]
    E --> F[Push approved image to GHCR]
    F --> G[Deploy same image to Kubernetes]
    G --> H[Verify rollout and health]
```

A failed test or configured security gate should stop the workflow before it publishes or deploys an image.

## Current status

| Part | Status |
| --- | --- |
| Python application and unit tests | Implemented; all 3 unit tests passed locally |
| Dockerfile and local image build | Implemented; image built and run locally |
| Local container health check | Verified at `http://localhost:8081/healthz` |
| Local SonarQube server and analysis | Analysis uploaded successfully |
| SonarQube coverage import | Pending; latest dashboard showed 0% because no coverage report was imported |
| Trivy local image scan | Run; findings were reported, so the failure threshold still needs to be chosen |
| GitHub repository | Created and code pushed |
| GitHub Actions workflow | Not created yet |
| Kubernetes cluster | Not configured yet; next infrastructure task is a local `kind` cluster |
| GHCR publish and Kubernetes deployment | Planned |

## Repository layout

```text
.
├── app.py
├── Dockerfile
├── .dockerignore
├── .gitignore
├── sonar-project.properties
├── tests/
│   └── test_app.py
├── ci/                 # CI workflow/support files
└── k8s/                # Kubernetes manifests
```

The application uses Python's standard library. It serves a greeting at `/` and a health response at `/healthz`.

## 1. Run the application and unit tests

From the repository root:

```bash
python3 app.py
```

In another terminal, check the two routes:

```bash
curl http://localhost:8080/
curl http://localhost:8080/healthz
```

Run the unit tests:

```bash
python3 -m unittest discover -s tests -v
```

Expected result: 3 tests pass and the command ends with `OK`.

## 2. Build and check the Docker image

Build the image from the repository root:

```bash
sudo docker build -t devops-pipeline-lab:1 .
```

Run the image on host port `8081` and check its responses:

```bash
sudo docker run --rm -d \
  --name devops-lab \
  -p 8081:8080 \
  devops-pipeline-lab:1

curl http://localhost:8081/
curl http://localhost:8081/healthz

sudo docker stop devops-lab
```

The container listens on port `8080`. Docker maps that to `8081` on the laptop for this local check. The Dockerfile runs the app as a non-root user.

## 3. Analyze code with local SonarQube

The local SonarQube server is available at:

```text
http://localhost:9000
```

`sonar-project.properties` tells the scanner which project and source files to analyze. Create an analysis token in SonarQube and keep it out of Git. Enter it into the shell without putting it in a command, then run the scanner container:

```bash
read -rsp "Paste SonarQube token: " SONAR_TOKEN
echo
export SONAR_TOKEN

sudo --preserve-env=SONAR_TOKEN docker run --rm --network host \
  -e SONAR_HOST_URL=http://localhost:9000 \
  -e SONAR_TOKEN \
  -v "$PWD:/usr/src" \
  sonarsource/sonar-scanner-cli

unset SONAR_TOKEN
```

`ANALYSIS SUCCESSFUL` means the scanner uploaded its report. It does not necessarily mean the project's quality gate passed. The dashboard previously showed 0% coverage because the coverage report had not yet been generated and imported.

### Generate coverage and import it

Install `coverage` in a virtual environment and run the tests under it:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install coverage

coverage run --source=app -m unittest discover -s tests -v
coverage xml -o coverage.xml
coverage report -m
```

Add these properties to `sonar-project.properties`:

```properties
sonar.python.coverage.reportPaths=coverage.xml
sonar.python.version=3.12
```

Run the scanner again. If coverage is below the project's quality gate threshold, inspect the report and add tests for uncovered code. SonarQube imports coverage; the test/coverage tool produces it.

## 4. Scan the container image with Trivy

Scan the image that was built locally:

```bash
trivy image devops-pipeline-lab:1
```

Trivy reports known vulnerabilities for the image's operating-system packages and language dependencies. The first scan found vulnerabilities, including High-severity findings. Decide which severities should fail the pipeline after reviewing the current report; findings and counts can change as the vulnerability database is updated.

When a threshold is selected, configure the workflow so Trivy exits with a failure code when it finds vulnerabilities at or above that threshold. An image must pass this gate before it is pushed to the registry.

## 5. Publish the approved image to GitHub Container Registry

The planned registry is GitHub Container Registry (GHCR). The image name will look like:

```text
ghcr.io/gurijalasantosh/devops-pipeline-lab:<git-commit-sha>
```

The GitHub Actions job will need `packages: write` permission. For a package published by the repository's workflow, the workflow can authenticate to GHCR with its `GITHUB_TOKEN`. The workflow should build and scan the image first, then push only after the scan passes.

Use a commit-specific image tag rather than relying only on `latest`. The workflow should deploy that exact tag; pinning by image digest (`@sha256:...`) can make the image identity even more precise.

If the GHCR package is private, Kubernetes needs registry read credentials in an `imagePullSecret` so its nodes can pull the image. Keep the token in a secret store; never commit it to this repository or this README.

## 6. Set up the local Kubernetes learning cluster

No Kubernetes cluster is configured yet. The planned local cluster tool is [`kind`](https://kind.sigs.k8s.io/docs/user/quick-start/), which runs Kubernetes nodes in Docker containers. `kubectl` is the command-line tool used to interact with the cluster.

After installing `kubectl` and `kind` on the Ubuntu laptop, create the cluster:

```bash
kind create cluster --name devops-lab --wait 5m
```

Check that `kubectl` can reach it:

```bash
kubectl config current-context
kubectl get nodes
```

The context should be `kind-devops-lab`, and the node should reach `Ready` status. The runner used for local deployment must be able to access this cluster.

## 7. Deploy the same image to Kubernetes

Kubernetes manifests will be added under `k8s/`. The Deployment will reference the commit-tagged GHCR image that passed the Trivy scan. A Service will provide access to the app inside the cluster. If GHCR is private, the Deployment must reference the namespace's image-pull secret.

Once the manifests exist, the workflow will apply them and wait for the rollout:

```bash
kubectl apply -f k8s/ -n devops-lab
kubectl rollout status deployment/devops-pipeline-lab -n devops-lab
```

For a local smoke check, the Service can be exposed temporarily with port forwarding, then checked with `curl`:

```bash
kubectl port-forward service/devops-pipeline-lab 8081:8080 -n devops-lab
```

In another terminal:

```bash
curl http://localhost:8081/healthz
```

## 8. Automate the flow with GitHub Actions

The workflow will live at `.github/workflows/pipeline.yml` and run on a push to the selected branch. The intended order is:

1. Check out the repository.
2. Run unit tests and generate `coverage.xml`.
3. Run SonarQube analysis and enforce the configured quality gate.
4. Build the container image.
5. Scan it with Trivy and enforce the agreed threshold.
6. Push the passing image to GHCR.
7. Deploy that same image to Kubernetes.
8. Wait for the rollout and check the health endpoint.

SonarQube currently runs at `localhost:9000` on the laptop. A GitHub-hosted runner cannot reach the laptop's `localhost`, so this learning setup plans to use a self-hosted GitHub Actions runner on the laptop. It must be online and able to access SonarQube, Docker, and the Kubernetes cluster. Initially, run only trusted pushes and manual workflow runs on this runner; do not run untrusted fork code on a personal machine.

Store required credentials as GitHub repository or environment secrets, for example `SONAR_TOKEN` and (if required) the Kubernetes deployment credentials. Do not store secret values in workflow files, source code, or README.

## Completion checklist

- [x] Application and unit tests work locally.
- [x] Docker image builds and the container responds to local requests.
- [x] SonarQube analysis was uploaded successfully.
- [ ] Generate and import test coverage; resolve the quality gate result.
- [ ] Choose and configure the Trivy failure threshold; address findings as appropriate.
- [ ] Configure the GitHub Actions self-hosted runner and workflow.
- [ ] Create and verify the local `kind` cluster.
- [ ] Publish the scanned image to GHCR.
- [ ] Deploy that exact image to Kubernetes and verify rollout and health.

## Official documentation

- [kind Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/)
- [Install `kubectl` on Linux](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/)
- [Publish Docker images with GitHub Actions](https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images)
- [Pull an image from a private registry in Kubernetes](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/)
