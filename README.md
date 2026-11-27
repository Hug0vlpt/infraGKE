# TP 8 Assignment - Container Orchestration with Kuburnetes (GKE) - Project 6

Team 6 Members :
> First name . Last name

Adrien . Le Mée Moret |
Hugo . Volpato |
Lucas . Torrecillos |
Augustin . Contal |
Lisa . Robles

## Steps :
### App containerisation
After the app/ and Dockerfile are written, in assignment/ type:
``` bash
docker build -t app-img .
docker tag app-img:latest app-img:v1
docker run -d --name app-test -p 8080:8000 app-img:v1
```
To test the app, in a browser, open http://localhost:8080/(endpoint), or curl the address in a terminal.

### Artifact Registry
On Google Cloud Plateform, we created the project and got its ID.
For the location we chose europe-west9 (Paris) because it is close to us and it is low carbon.
We mostly used gcloud CLI commands for this project because it is easier to share informations between members of the group and it is more simpler to understand and read.

> Type the commands in a terminal in *assignment/* :

Use the ID to set gloud to it : 
``` bash
gcloud config set project tp8-assignment-kubernetes
```
Then connect the user :
``` bash
gcloud auth login
```
Enable Artifacts Registry for the project:
```bash
gcloud services enable artifactregistry.googleapis.com
```
Create the artifacts repo :
```bash
gcloud artifacts repositories create app-repository \                                                  
  --repository-format=docker \
  --location=europe-west9
```
Configure Docker for the hostname of the repository region (europe-west9):
```bash
gcloud auth configure-docker europe-west9-docker.pkg.dev 
```
Define the image name for GCP, then build and push it
```bash
IMAGE="europe-west9-docker.pkg.dev/tp8-assignment-kubernetes/app-repository/app-img:v1"   
docker build -t "$IMAGE" .
docker push "$IMAGE"
```
### GKE cluster creation
First, enable the GKE API:
```bash
gcloud services enable container.googleapis.com --project=tp8-assignment-kubernetes
```
For our app, create a small and free tier cluster with 2 nodes:
```bash
gcloud container clusters create app-cluster \
  --project=tp8-assignment-kubernetes \
  --zone=europe-west9-a \
  --num-nodes=2 \
  --machine-type=e2-medium \
  --disk-type=pd-standard \
  --disk-size=30
```
Install gke-gcloud-auth-plugin if it is not already installed:
```bash
gcloud components install gke-gcloud-auth-plugin
```
Check the 2 created nodes:
```bash
kubectl get nodes
```
### App deployment using Kubernetes manifests
We create a kubernetes.yml file in *assignment/*, containing the Deployment and Service manifests.
To deploy and verify, type:
```bash
kubectl apply -f kubernetes.yml
kubectl get pods
```
### Expose the app via a LoadBalancer service with an external IP
In kubernetes.yml, we declare the service as a LoadBalancer.
```bash
kubectl get service fast-api-service --watch
```
Test the app:
```bash
curl http://34.163.110.4/es/Juan
```
Where 34.163.110.4 is the currently used LoadBalancer EXTERNAL IP.
### Scaling
To test scaling, we can scale the app to 4 replicas with:
```bash
kubectl scale deployment/fast-api-deployment --replicas 4  
```
We can check there is 4 pods:
```bash
kubectl get pods
```
#### Autoscaling (Innovation)
We can autoscale using the command:
```bash
kubectl autoscale deployment/fast-api-deployment --max 6 --min 2 --cpu-percent 50
```
But we can also create a config file to define the Horizontal Pod Autoscaler (HPA) properties (it is more clear and sharable).
We created it in *assignment/hpa.yml*, then we can apply it and verify with:
```bash
kubectl apply -f hpa.yml
kubectl get hpa
```
### ConfigMap & Secrets (Innovation)
#### ConfigMap
It is used to store non-confidential data.
We added its section in *assignment/kubernetes.yml* and we inject it into the container (Deployment section, under *containers:*).
#### Secrets
These are used to store confidential/sensitive data.
Here we use it to prevent seeing them hardcoded in files, secrets are not encrypted by default so not completely secure.
We can create a secret the in the CLI with:
```bash
kubectl create secret generic fast-api-secret --from-literal=API_KEY='api-secret-key-superrobustpassword'
```
The created secret is referenced in *assignment/kubernetes.yml* in the Deployment section, next to EnvFrom.
#### app update to use the ConfigMag data and the secret
In main, we now read the data and the secret from environment variables.
With these changes, we now create a second version of the image:
```bash
IMAGE="europe-west9-docker.pkg.dev/tp8-assignment-kubernetes/app-repository/app-img:v2"
docker build -t "$IMAGE" .
docker push "$IMAGE"
```
After updating the image used in *kubernetes.yml*, we can apply the change and test it:
```bash
kubectl apply -f kubernetes.yml
curl http://34.163.110.4/config
```
To display ENV variables:
```bash
kubectl exec deploy/fast-api-deployment -- env | grep -E "APP_ENV|API_KEY"
```
### Monitoring (Innovation)
GKE has default monitoring configurations:
- send logs to Cloud Logging
- send system metrics to Cloud Monitoring
- use Google Cloud Managed Service for Prometheus
#### CLI
There are commands for monitoring:
Show live CPU and memory:
```bash
kubectl top nodes
kubectl top pods
```
Show logs:
```bash
kubectl logs deploy/fast-api-deployment
```
#### GCP
There are monitoring view in GCP.
##### Dashboards
We can go to *Kubernetes Engine > Clusters > app-cluster > Observability* to see charts on CPU and memory request, % of restarts, warnings, errors, and so on.
There is also *Workloads > fast-api-deployment* for CPU, memory, disk, and other informations.
##### Logs
We can go in *Kubernetes Engine > Clusters > app-cluster > Logs*, or *Logs Explorer*.
In the later we can write filter queries, e.g.:
```lql
resource.type="k8s_container"
resource.labels.cluster_name="app-cluster"
```
### Pause project
When we will use the project later and we want to save costs.
What we delete is still defined in the yml file.
1. Delete the HPA:
```bash
kubectl delete hpa fast-api-hpa
```
2. Scale the nodes to zero:
```bash
gcloud container clusters resize app-cluster \
  --node-pool=default-pool \
  --num-nodes=0 \
  --zone=europe-west9-a
```
3. Delete the LoadBalancer service (to stop paying the forwarding rule and IP charges):
```bash
kubectl delete service fast-api-service
```
### Resume
To use the project after the pause:
```bash
gcloud container clusters resize app-cluster \
  --node-pool=default-pool \
  --num-nodes=2 \
  --zone=europe-west9-a

kubectl apply -f kubernetes.yml
kubectl apply -f hpa.yml
kubectl get service fast-api-service --watch
```
### Cleanup
#### Without deleting the whole project
We delete in the opposite order of creation.
First, remove the service to allow the load balancer to release cleanly,
then we delete the cluster
and finally we delete the image repository.
```bash
kubectl delete -f kubernetes.yml

gcloud container clusters delete app-cluster \
  --zone=europe-west9-a \
  --project=tp8-assignment-kubernetes

gcloud artifacts repositories delete app-repository \
  --location=europe-west9 \
  --project=tp8-assignment-kubernetes
```
There are commands available to check if the deletions worked:
```bash
gcloud compute forwarding-rules list --project=tp8-assignment-kubernetes
gcloud compute addresses list --project=tp8-assignment-kubernetes
gcloud compute disks list --project=tp8-assignment-kubernetes
```
#### Directly delete the project
```bash
gcloud projects delete tp8-assignment-kubernetes
```

## Sources
### App creation
https://fastapi.tiangolo.com/deployment/docker/#container-images
### Artifact Registry
https://docs.cloud.google.com/artifact-registry/docs/docker/pushing-and-pulling
https://docs.cloud.google.com/artifact-registry/docs/docker/authentication
### GKE cluster creation
https://docs.cloud.google.com/kubernetes-engine/docs/how-to/creating-a-zonal-cluster
### Manifests and App deployment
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
