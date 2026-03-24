# Titanic Survival API

Case **Software Engineer Python + AWS**: API REST para predição de sobrevivência (dataset Titanic), com **infraestrutura como código (Terraform)**, **OpenAPI 3**, **Lambda** (container em **Docker/ECR**) e persistência em **DynamoDB**. O modelo (`model.pkl`) fica no **S3**.

O enunciado original está em `case_software_engineer/README.md`.

## Checklist do case

| Requisito | Onde / como |
|-----------|-------------|
| Repositório com código do case | Este repositório |
| API via IaC + API Gateway | `terraform/apigateway.tf` |
| Contrato OpenAPI 3.0 | `docs/openapi.yaml` |
| `POST /sobreviventes` — JSON com features, retorno com probabilidade e ID | `lambda/handler.py` |
| Escoragem em **Lambda Python** | Imagem Docker `lambda/Dockerfile` |
| Resultados em **DynamoDB** (serverless) | `terraform/dynamodb.tf` |
| `GET /sobreviventes` — lista avaliados (**paginação opcional**: `limit`, `last_key`, `next_page_key`) | `list_predictions` |
| `GET /sobreviventes/{id}` — probabilidade / dados do passageiro | `get_prediction` |
| `DELETE /sobreviventes/{id}` — remove registro | `delete_prediction` |
| Arquivos Terraform + OpenAPI + código Lambda | `terraform/`, `docs/`, `lambda/` |

## Estrutura do repositório

```text
.
├── case_software_engineer/     # Enunciado do case
├── docs/
│   └── openapi.yaml            # Contrato OpenAPI 3.0.3
├── lambda/
│   ├── Dockerfile              # Build da Lambda (Python 3.11)
│   ├── handler.py              # Código-fonte da função (versionar este)
│   ├── requirements.txt        # Dependências da imagem
│   └── package/                # Não versionar (artifacts locais / .gitignore)
├── modelo/
│   ├── treinamento.ipynb       # Notebook de ML
│   ├── train_export.py         # Regenerar model.pkl (mesmas versões da Lambda)
│   ├── requirements-train.txt
│   └── model.pkl               # Artefato versionado (ou gerar via train_export)
├── terraform/
│   ├── main.tf, variables.tf, iam.tf
│   ├── apigateway.tf           # API Gateway + API Key + Usage plan
│   ├── lambda.tf               # ECR, build Docker, Lambda, S3 do modelo
│   ├── dynamodb.tf
│   └── outputs.tf
├── tests/
│   ├── test_handler.py         # Testes unitários do roteamento e CRUD simulado
│   └── test_openapi_contract.py
├── requirements-dev.txt        # pytest + validação OpenAPI (desenvolvimento)
└── README.md
```

## Arquitetura (resumo)

Cliente HTTP → **API Gateway** (todas as rotas exigem **`x-api-key`**) → **Lambda** → inferência com **scikit-learn** (modelo no **S3**) → leitura/gravação no **DynamoDB**.

## Segurança

- **API Key** no API Gateway (`api_key_required`) + Usage Plan.
- Bucket do modelo: bloqueio de acesso público (ver `lambda.tf` / recursos S3).
- Não commitar: `terraform.tfvars`, credenciais, `.terraform/`, estado local.

## Ordem do vetor `features` (POST)

`Pclass`, `Sex_male` (0 = mulher, 1 = homem), `Age`, `SibSp`, `Parch`, `Fare`, `Embarked_Q`, `Embarked_S`.

O handler alinha automaticamente à ordem interna do modelo quando existe `feature_names_in_` (treino com colunas nomeadas).

## Deploy com Terraform

Pré-requisitos: **AWS CLI** configurado, **Docker**, **Terraform** ≥ 1.5.

```powershell
cd terraform
terraform init
terraform apply
```

O `terraform/lambda.tf` executa **build e push** da imagem para o **ECR** e define a Lambda com **`image_uri` por digest** para que cada nova imagem atualize a função.

Saídas úteis:

```powershell
terraform output -raw api_url
terraform output -raw api_key_value
```

## Exemplos (PowerShell)

Substitua `URL` e `KEY` pelos outputs acima.

```powershell
$URL = terraform output -raw api_url
$KEY = terraform output -raw api_key_value

# POST — cria predição e retorna id
$body = @{ features = @(1, 0, 29.0, 0, 0, 100.0, 0, 1) } | ConvertTo-Json
$r = Invoke-RestMethod -Uri $URL -Method Post -Headers @{ "x-api-key" = $KEY; "Content-Type" = "application/json" } -Body $body

# GET — lista (paginação: ?limit=20&last_key=<next_page_key>)
Invoke-RestMethod -Uri $URL -Method Get -Headers @{ "x-api-key" = $KEY }

# GET — por id
Invoke-RestMethod -Uri "$URL/$($r.id)" -Method Get -Headers @{ "x-api-key" = $KEY }

# DELETE — por id
Invoke-RestMethod -Uri "$URL/$($r.id)" -Method Delete -Headers @{ "x-api-key" = $KEY }
```

## Modelo (`model.pkl`) e versão do scikit-learn

Treino e inferência devem usar a **mesma versão** de `scikit-learn` (pickle não é portável entre versões distantes). Para regenerar o artefato alinhado à Lambda:

```powershell
cd modelo
pip install -r requirements-train.txt
python train_export.py
```

Depois faça `terraform apply` (o objeto S3 usa etag/hash do arquivo).

## Testes locais

```powershell
pip install -r requirements-dev.txt
pytest -q
```

## Publicar no GitHub

1. Crie um repositório vazio no GitHub.
2. Na pasta do projeto:

```powershell
git init
git add .
git status   # confira que não há secrets nem lambda/package gigante
git commit -m "feat: API Titanic — Terraform, Lambda container, OpenAPI, DynamoDB"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/SEU_REPO.git
git push -u origin main
```

**Não envie** `terraform.tfstate`, `.terraform/`, nem API keys — use apenas o código e variáveis de exemplo.

## Licença / uso

Projeto de case técnico; dados do Titanic são públicos para fins educacionais.
