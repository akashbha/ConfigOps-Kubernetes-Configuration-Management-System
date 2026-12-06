# Member 2: Kubernetes manual demo

Use this only on an empty/disposable `dev` namespace. The static manifests are not the source of truth for the automated deployment. Never run both workflows concurrently. On your own Minikube cluster:

```bash
kubectl --context minikube apply -f k8s/namespaces.yaml
kubectl --context minikube apply -f k8s/manual-demo/secret.example.yaml
kubectl --context minikube apply -f k8s/manual-demo/configmap.yaml -f k8s/manual-demo/deployment.yaml -f k8s/manual-demo/service.yaml
kubectl --context minikube -n dev rollout status deployment/config-app
kubectl --context minikube -n dev port-forward svc/config-service 8081:80
```

Image must already be built and loaded into Minikube. The example contains only fake credentials. For a manual configuration edit, update the ConfigMap and use `kubectl --context minikube -n dev rollout restart deployment/config-app`. Delete only your disposable dev resources before switching to automation: `kubectl --context minikube -n dev delete deploy/config-app svc/config-service configmap/app-config secret/app-secret`. This is destructive to those lab resources; do not use it on real workloads.
