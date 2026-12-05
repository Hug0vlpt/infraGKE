# TP 8 Assignment - Container Orchestration with Kubernetes (GKE) - Project 6

## Team 6

- Adrien Le Mée Moret
- Hugo Volpato
- Lucas Torrecillos
- Augustin Contal
- Lisa Robles

## Deliverables

| Deliverable (Brief 6) | Where to find it |
|---|---|
| Public URL of the deployed app | [Public URL](#public-url) |
| Kubernetes manifests (YAML) | `kubernetes.yml` (Deployment, Service, ConfigMap) and `hpa.yml` (autoscaler) |
| Architecture diagram | `Diagram-Team6-TP8-Proj6-Kubernetes-ICC.drawio` (open it with [draw.io](https://www.drawio.com)) |
| Documentation (build, deploy, scale) | This README |

![Architecture diagram of the GKE deployment](images/architecture-diagram.png)

## Repository content

```
infraGKE/
├── app/main.py        # FastAPI application
├── Dockerfile         # Container image of the application
├── requirements.txt   # Python dependencies
├── kubernetes.yml     # Deployment + LoadBalancer Service + ConfigMap
├── hpa.yml            # HorizontalPodAutoscaler (2 to 6 pods)
├── images/            # Screenshots used in this README
└── Diagram-Team6-TP8-Proj6-Kubernetes-ICC.drawio
```

The repository contains the **final state** of the project. During the work we first deployed a simple "Hello World" image (`v1`), then a second image (`v2`) that reads its configuration from a ConfigMap and a Secret. `kubernetes.yml` uses `v2`.

## The application

A small FastAPI API, chosen to stay lightweight and cheap to run.

| Endpoint | Response |
|---|---|
| `/` | `Hello World` |
| `/{name}` | `Hello {name}` |
| `/fr/` and `/fr/{name}` | `Bonjour le monde` / `Bonjour {name}` |
| `/es/` and `/es/{name}` | `Hola mundo` / `Hola {name}` |
| `/config` | Shows `APP_ENV`, `DEFAULT_NAME` and whether `API_KEY` is set (never its value) |

## Public URL

The application was exposed by a LoadBalancer Service at:

**http://34.155.39.175** (tested on 2026-12-05)

This external IP is dynamic: it is assigned when the Service is created and released when it is deleted. To save credits, the cluster and the LoadBalancer were deleted after our tests (see [Cleanup](#cleanup)), so this address **no longer answers**. The evidence of the working deployment is in the screenshots below, and the whole deployment can be recreated by following the steps of this README. A new external IP is then displayed by `kubectl get service fast-api-service`.

## Prerequisites

- A Google Cloud project with **billing enabled** (our project ID is `tp8-assignment-kubernetes`).
- `gcloud`, `kubectl` and `docker`. All of them are already installed in Google Cloud Shell.
- Variables used in the commands below (adapt them to your own project if you replay the steps):

```bash
export PROJECT_ID=tp8-assignment-kubernetes
export REGION=europe-west9      # Paris, close to us and low carbon
export ZONE=europe-west9-a

gcloud auth login
gcloud config set project $PROJECT_ID
```

We mostly used `gcloud` and `kubectl` commands because they are easy to share between team members and easy to read.

## Steps

### 1. App containerisation

From the root of the repository, build the image and test it locally:

```bash
docker build -t app-img:v2 .
docker run -d --name app-test -p 8080:8000 app-img:v2
curl http://localhost:8080/
```

Then open `http://localhost:8080/<endpoint>` in a browser, or use `curl`. Stop the test container with `docker rm -f app-test`.

> If you build on an ARM machine (for example a Mac with Apple Silicon), add `--platform linux/amd64`, because the GKE nodes are amd64. In Cloud Shell this is not needed.

### 2. Artifact Registry

Enable the API, create the Docker repository, configure Docker authentication, then build and push the image:

```bash
gcloud services enable artifactregistry.googleapis.com

gcloud artifacts repositories create app-repository \
  --repository-format=docker \
  --location=$REGION

gcloud auth configure-docker $REGION-docker.pkg.dev

IMAGE="$REGION-docker.pkg.dev/$PROJECT_ID/app-repository/app-img:v2"
docker build -t "$IMAGE" .
docker push "$IMAGE"
```

### 3. GKE cluster creation

Enable the GKE API, then create a small zonal cluster with 2 nodes:

```bash
gcloud services enable container.googleapis.com

gcloud container clusters create app-cluster \
  --project=$PROJECT_ID \
  --zone=$ZONE \
  --num-nodes=2 \
  --machine-type=e2-medium \
  --disk-type=pd-standard \
  --disk-size=30
```

Connect `kubectl` to the cluster (required on a new machine or a new Cloud Shell session) and check the 2 nodes:

```bash
gcloud components install gke-gcloud-auth-plugin   # only if not already installed
gcloud container clusters get-credentials app-cluster --zone=$ZONE
kubectl get nodes
```

### 4. Deployment with Kubernetes manifests

`kubernetes.yml` contains three objects:

- a **Deployment** (`fast-api-deployment`, 2 replicas, resource requests and limits, readiness probe),
- a **Service** of type **LoadBalancer** (`fast-api-service`, port 80 to container port 8000),
- a **ConfigMap** (`fast-api-config`).

The Deployment reads `API_KEY` from a Secret, which is **not stored in the repository**. It must be created before applying the manifest, otherwise the pods fail with `CreateContainerConfigError`:

```bash
kubectl create secret generic fast-api-secret --from-literal=API_KEY='<your-secret-value>'

kubectl apply -f kubernetes.yml
kubectl get pods
```

> The image path in `kubernetes.yml` points to our project (`tp8-assignment-kubernetes`). To replay the steps in another project, work on a modified copy:
> ```bash
> sed "s#europe-west9-docker.pkg.dev/tp8-assignment-kubernetes#$REGION-docker.pkg.dev/$PROJECT_ID#" kubernetes.yml > /tmp/kubernetes.yml
> kubectl apply -f /tmp/kubernetes.yml
> ```

### 5. Expose the app with a LoadBalancer and test it

The Service is declared with `type: LoadBalancer`, so GKE creates a Google Cloud load balancer with an external IP (it can take one to two minutes):

```bash
kubectl get service fast-api-service --watch
```

When `EXTERNAL-IP` is no longer `<pending>`, test the app:

```bash
IP=$(kubectl get service fast-api-service -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
curl http://$IP/
curl http://$IP/fr/Hugo
curl http://$IP/es/Hugo
curl http://$IP/config
```

![curl on the public IP](images/curl-public-ip.png)

*The four requests return `Hello World`, `Bonjour Hugo`, `Hola Hugo`, then `{"env":"production","default_name":"^^","api_key_set":true}`. The last one proves that the ConfigMap values and the Secret are injected into the pods.*

### 6. Manual scaling

```bash
kubectl scale deployment/fast-api-deployment --replicas 4
kubectl get pods
```

![Manual scaling to 4 pods](images/scaling-manual-4-pods.png)

*The Deployment goes from 2 to 4 pods, all `Running` after about 20 seconds.*

> Do the manual scaling **before** applying the HPA: once the autoscaler is active, it manages the number of replicas and overrides manual changes.

### 7. Autoscaling (Innovation)

The same result can be obtained with one command:

```bash
kubectl autoscale deployment/fast-api-deployment --max 6 --min 2 --cpu-percent 50
```

but we prefer a configuration file, which is clearer and easier to share. `hpa.yml` defines a HorizontalPodAutoscaler targeting 50% average CPU utilisation, between 2 and 6 pods. It relies on the CPU `requests` declared in the Deployment.

```bash
kubectl apply -f hpa.yml
kubectl get hpa
```

To trigger the autoscaler, we generated load from a temporary pod inside the cluster (in a second terminal), while watching the HPA in the first one:

```bash
kubectl run load --rm -it --image=busybox --restart=Never -- \
  /bin/sh -c "while true; do wget -q -O- http://fast-api-service; done"

kubectl get hpa --watch
```

![HPA scaling up and down](images/hpa-autoscaling.png)

*With the load running, the average CPU rises above the 50% target (61%, then 69%) and the HPA increases the replicas from 4 to 5, then to 6 (the maximum). When the load is stopped, the CPU falls to about 2% and the HPA starts scaling back down toward the minimum of 2 pods.*

### 8. ConfigMap and Secrets (Innovation)

**ConfigMap**: it stores non-confidential settings (`APP_ENV`, `DEFAULT_NAME`). It is defined in `kubernetes.yml` and injected into the container with `envFrom`.

**Secret**: it stores sensitive data (`API_KEY`) so that it is never hardcoded in the code or in the manifests. It is created with the CLI (see step 4) and referenced in the Deployment with `secretKeyRef`. Kubernetes Secrets are only base64-encoded by default, not encrypted for the users who can read them, so this is a good practice but not a complete protection.

The application (`app/main.py`) reads these values from environment variables, which is why we built a second version of the image (`v2`). To check the variables inside a pod:

```bash
# Warning: this prints the secret in clear text, for demonstration only
kubectl exec deploy/fast-api-deployment -- env | grep -E "APP_ENV|DEFAULT_NAME|API_KEY"
```

### 9. Monitoring (Innovation)

GKE provides monitoring by default:

- container and cluster logs are sent to Cloud Logging,
- system metrics are sent to Cloud Monitoring,
- Google Cloud Managed Service for Prometheus is enabled.

#### Command line

```bash
kubectl top nodes
kubectl top pods
kubectl logs deploy/fast-api-deployment
```

#### Cluster dashboard

In the console: *Kubernetes Engine > Clusters > app-cluster > Observability*.

![Cluster observability, part 1](images/cluster-observability-1.png)

*CPU requests and memory usage by namespace over the last hour. The CPU of the `default` namespace (our application) shows a peak around 15:15, which matches our load test. The container restarts chart stays at 0.*

![Cluster observability, part 2](images/cluster-observability-2.png)

*Further down the same page: pod warning events, container error logs and ephemeral storage.*

#### Workload dashboard

In the console: *Kubernetes Engine > Workloads > fast-api-deployment > Observability*. The charts are drawn per pod, so the pods created by the autoscaler appear in the legend.

![Workload observability, part 1](images/workload-observability-1.png)

*CPU peak of the application pods during the load test, memory around 30% of the requested amount. The annotations show the scaling events.*

![Workload observability, part 2](images/workload-observability-2.png)

*Container restarts stay at 0 during the whole test. The "Managed Prometheus samples" chart is empty because our application does not expose application-level Prometheus metrics (there is no `/metrics` endpoint); we rely on the infrastructure metrics of GKE.*

#### Logs

In *Kubernetes Engine > Clusters > app-cluster > Logs* (tabs "cluster logs" and "autoscaler logs"), or in the Logs Explorer with a filter such as:

```lql
resource.type="k8s_container"
resource.labels.cluster_name="app-cluster"
```

![Cluster logs](images/logs-cluster.png)

*Cluster logs: Kubernetes API server entries, including actions of `system:cluster-autoscaler`. The logs of our application containers are available with the Logs Explorer filter above or with `kubectl logs`.*

## Resource management

- Minimal cluster: one zonal cluster, 2 nodes `e2-medium` with 30 GB `pd-standard` disks, in the `europe-west9` (Paris) region.
- Cost: this setup is **not free**. We run it with the Google Cloud free credits. According to Google's GKE pricing, the management fee of one zonal cluster is covered by the free tier credit, but nodes and the load balancer are billed while they exist. This is why we use the pause and cleanup procedures below.
- Resource requests and limits are set on the container, which also makes the HPA work.

### Pause the project

To save costs while keeping the cluster and the images. What is deleted here is still defined in the YAML files.

1. Delete the HPA:
```bash
kubectl delete hpa fast-api-hpa
```
2. Delete the LoadBalancer Service (stops the forwarding rule and IP charges; the external IP is lost):
```bash
kubectl delete service fast-api-service
```
3. Scale the nodes to zero:
```bash
gcloud container clusters resize app-cluster \
  --node-pool=default-pool \
  --num-nodes=0 \
  --zone=$ZONE
```

### Resume

```bash
gcloud container clusters get-credentials app-cluster --zone=$ZONE

gcloud container clusters resize app-cluster \
  --node-pool=default-pool \
  --num-nodes=2 \
  --zone=$ZONE

kubectl get secret fast-api-secret    # recreate it (step 4) if it does not exist
kubectl apply -f kubernetes.yml
kubectl apply -f hpa.yml
kubectl get service fast-api-service --watch
```

### Cleanup

#### Without deleting the whole project

We delete in the opposite order of creation: first the objects inside the cluster (so that the load balancer is released cleanly), then the cluster, and finally the image repository.

```bash
kubectl delete -f kubernetes.yml
kubectl delete -f hpa.yml
kubectl delete secret fast-api-secret

gcloud container clusters delete app-cluster \
  --zone=$ZONE \
  --project=$PROJECT_ID

gcloud artifacts repositories delete app-repository \
  --location=$REGION \
  --project=$PROJECT_ID
```

Deleting the cluster takes several minutes. Some of the `kubectl delete` commands can answer `NotFound` if the object was already deleted during a pause; this is not an error.

Check that nothing billable is left:

```bash
gcloud container clusters list
gcloud compute forwarding-rules list
gcloud compute addresses list
gcloud compute disks list
gcloud artifacts repositories list
```

At the end of the project we ran these checks and all of them returned 0 items: the project currently contains no cluster, no load balancer, no IP, no disk and no image repository.

#### Delete the whole project

```bash
gcloud projects delete $PROJECT_ID
```

## Sources

### App creation
https://fastapi.tiangolo.com/deployment/docker/#container-images

### Artifact Registry
https://docs.cloud.google.com/artifact-registry/docs/docker/pushing-and-pulling
https://docs.cloud.google.com/artifact-registry/docs/docker/authentication

### GKE cluster creation
https://docs.cloud.google.com/kubernetes-engine/docs/how-to/creating-a-zonal-cluster

### Manifests and app deployment
https://dev.to/louisalexandrelaguet/how-to-deploy-a-fast-api-application-to-a-kubernetes-cluster-using-podman-and-minikube-168e

### LoadBalancer service
https://dev.to/louisalexandrelaguet/how-to-deploy-a-fast-api-application-to-a-kubernetes-cluster-using-podman-and-minikube-168e

### Scaling / Autoscaling
https://docs.cloud.google.com/kubernetes-engine/docs/how-to/scaling-apps

### ConfigMap
https://kubernetes.io/docs/concepts/configuration/configmap/

### Secrets
https://kubernetes.io/docs/tasks/configmap-secret/managing-secret-using-kubectl/

### Monitoring
https://docs.cloud.google.com/kubernetes-engine/docs/concepts/observability

### Cleanup
https://docs.cloud.google.com/kubernetes-engine/docs/how-to/deleting-a-cluster
https://kubernetes.io/docs/reference/kubectl/generated/kubectl_delete/
https://docs.cloud.google.com/sdk/gcloud/reference/compute
https://docs.cloud.google.com/sdk/gcloud/reference/projects/delete
