SHELL := /usr/bin/env bash
.DEFAULT_GOAL := help

VENV_BIN := $(shell [ -d .venv/bin ] && echo .venv/bin || echo "")
PYTHON := $(if $(VENV_BIN),$(VENV_BIN)/python,python3)
ANSIBLE_PLAYBOOK := $(if $(VENV_BIN),$(VENV_BIN)/ansible-playbook,ansible-playbook)
KUBE_CONTEXT ?= minikube
IMAGE ?= config-app:1.0

.PHONY: help check build test cluster-start cluster-stop image-load deploy-dev deploy-test deploy-prod deploy-all rollback-image status compare render-all port-forward stop

help: ## Show available targets
	@awk 'BEGIN {FS = ":.*##"; printf "\nConfigOps Makefile Targets:\n\n"} /^[a-zA-Z0-9_-]+:.*?##/ { printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

check: ## Verify required tools and Ansible syntax
	@command -v git python3 docker kubectl minikube >/dev/null
	@test -x "$(PYTHON)" || command -v "$(PYTHON)" >/dev/null
	@test -x "$(ANSIBLE_PLAYBOOK)" || command -v "$(ANSIBLE_PLAYBOOK)" >/dev/null
	@git --version
	@python3 --version
	@docker --version
	@kubectl version --client --output=yaml | grep gitVersion
	@minikube version | head -n1
	@$(ANSIBLE_PLAYBOOK) --version | head -n1
	@$(ANSIBLE_PLAYBOOK) -i ansible/inventory.ini ansible/deploy.yml --syntax-check
	@$(ANSIBLE_PLAYBOOK) -i ansible/inventory.ini ansible/rollback.yml --syntax-check
	@$(ANSIBLE_PLAYBOOK) -i ansible/inventory.ini ansible/rollback_image.yml --syntax-check

build: ## Build the reusable application Docker image
	docker build -t $(IMAGE) ./app

test: ## Run application and manifest unit tests
	$(PYTHON) -m unittest discover -s app/tests -v
	$(PYTHON) -m unittest discover -s tests -v

render-all: ## Render Ansible manifests offline for dev, test, and prod
	for env in dev test prod; do \
		$(ANSIBLE_PLAYBOOK) -i ansible/inventory.ini ansible/deploy.yml -e "target=$$env render_only=true"; \
	done

cluster-start: ## Start Minikube with recommended laptop resources
	minikube start --driver=docker --cpus=2 --memory=3072
	kubectl config use-context $(KUBE_CONTEXT) >/dev/null
	kubectl --context $(KUBE_CONTEXT) get nodes

cluster-stop: ## Explicitly stop the entire Minikube cluster
	minikube stop

image-load: ## Load the built Docker image into Minikube
	minikube image load $(IMAGE)

deploy-dev: ## Deploy dev environment via Ansible
	$(ANSIBLE_PLAYBOOK) -i ansible/inventory.ini ansible/deploy.yml -e "target=dev kube_context=$(KUBE_CONTEXT)"

deploy-test: ## Deploy test environment via Ansible
	$(ANSIBLE_PLAYBOOK) -i ansible/inventory.ini ansible/deploy.yml -e "target=test kube_context=$(KUBE_CONTEXT)"

deploy-prod: ## Deploy prod environment via Ansible
	$(ANSIBLE_PLAYBOOK) -i ansible/inventory.ini ansible/deploy.yml -e "target=prod kube_context=$(KUBE_CONTEXT)"

deploy-all: deploy-dev deploy-test deploy-prod ## Deploy dev, test, and prod environments

rollback-image: ## Roll back container image (use ENV=test IMAGE_TAG=1.0 optionally)
	$(ANSIBLE_PLAYBOOK) -i ansible/inventory.ini ansible/rollback_image.yml -e "target=$(or $(ENV),test) kube_context=$(KUBE_CONTEXT)$(if $(IMAGE_TAG), image_tag=$(IMAGE_TAG),)"

status: ## Inspect live cluster state across dev, test, and prod
	bash scripts/status.sh $(KUBE_CONTEXT)
	kubectl --context $(KUBE_CONTEXT) get pods -A -l app=config-app -o wide

compare: ## Compare declared non-secret settings across environments
	$(PYTHON) scripts/compare.py

port-forward: ## Start background port-forwards on 8081 (dev), 8082 (test), 8083 (prod)
	@pkill -f "kubectl --context $(KUBE_CONTEXT) -n (dev|test|prod) port-forward svc/config-service" 2>/dev/null || true
	@echo "Starting port-forwards (logs in /tmp/configops-pf-*.log)..."
	@kubectl --context $(KUBE_CONTEXT) -n dev port-forward svc/config-service 8081:80 >/tmp/configops-pf-dev.log 2>&1 &
	@kubectl --context $(KUBE_CONTEXT) -n test port-forward svc/config-service 8082:80 >/tmp/configops-pf-test.log 2>&1 &
	@kubectl --context $(KUBE_CONTEXT) -n prod port-forward svc/config-service 8083:80 >/tmp/configops-pf-prod.log 2>&1 &
	@sleep 2
	@echo "Dashboards: http://localhost:8081 (dev) | http://localhost:8082 (test) | http://localhost:8083 (prod)"

stop: ## Stop only ConfigOps port-forward processes (leaves cluster workloads running)
	@pkill -f "kubectl --context $(KUBE_CONTEXT) -n (dev|test|prod) port-forward svc/config-service" 2>/dev/null || true
	@echo "Stopped ConfigOps port-forwarding processes."
