import json
import boto3
import pickle
import os
import uuid
import logging
import numpy as np
from datetime import datetime, timezone
from urllib.parse import unquote

# Ordem do payload da API (documentação). "Sex_male" = 0 mulher, 1 homem (igual ao get_dummies do treino).
API_FEATURE_ORDER = [
    "Pclass",
    "Sex_male",
    "Age",
    "SibSp",
    "Parch",
    "Fare",
    "Embarked_Q",
    "Embarked_S",
]

logger = logging.getLogger()
logger.setLevel(logging.INFO)

dynamodb = boto3.resource("dynamodb")
s3 = boto3.client("s3")

TABLE_NAME = os.environ["DYNAMODB_TABLE"]
MODEL_BUCKET = os.environ["MODEL_BUCKET"]
MODEL_KEY = os.environ.get("MODEL_KEY", "modelo/model.pkl")

_model = None


def get_model():
    global _model
    if _model is None:
        logger.info("Carregando modelo do S3...")
        tmp_path = "/tmp/model.pkl"
        s3.download_file(MODEL_BUCKET, MODEL_KEY, tmp_path)
        with open(tmp_path, "rb") as f:
            _model = pickle.load(f)
        logger.info("Modelo carregado.")
    return _model


def build_response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body, ensure_ascii=False),
    }


def _normalize_api_path(event):
    """Remove prefixo /{stage} quando o API Gateway envia /dev/sobreviventes."""
    path = (event.get("path") or "").strip()
    stage = (event.get("requestContext") or {}).get("stage") or ""
    prefix = f"/{stage}" if stage else ""
    if prefix and path.startswith(prefix + "/"):
        path = path[len(prefix) :]
    elif prefix and path == prefix:
        path = "/"
    return path.rstrip("/") or "/"


def _extract_passenger_id(path_params, path):
    """Suporta pathParameters.id ou proxy 'sobreviventes/<uuid>' do API Gateway {proxy+}."""
    path_params = path_params or {}
    pid = path_params.get("id")
    if pid:
        return unquote(str(pid).strip())
    proxy = unquote((path_params.get("proxy") or "").strip())
    if proxy:
        parts = [p for p in proxy.split("/") if p]
        if len(parts) >= 2 and parts[0] == "sobreviventes":
            return parts[1]
        if len(parts) == 1 and parts[0] != "sobreviventes":
            return parts[0]
    path = (path or "").strip()
    if path.startswith("/sobreviventes/"):
        tail = path[len("/sobreviventes/") :].strip("/")
        segment = tail.split("/")[0] if tail else ""
        if segment and segment != "sobreviventes":
            return segment
    return None


def handler(event, context):
    logger.info("Event: %s", json.dumps(event))
    http_method = event.get("httpMethod", "")
    path = _normalize_api_path(event)
    path_params = event.get("pathParameters") or {}
    passenger_id = _extract_passenger_id(path_params, path)

    try:
        if http_method == "POST" and path == "/sobreviventes":
            return create_prediction(event)
        elif http_method == "GET" and path == "/sobreviventes":
            return list_predictions(event)
        elif http_method == "GET" and path.startswith("/sobreviventes/"):
            return get_prediction(passenger_id)
        elif http_method == "DELETE" and path.startswith("/sobreviventes/"):
            return delete_prediction(passenger_id)
        else:
            return build_response(404, {"error": "Rota não encontrada.", "path": path})
    except Exception as e:
        logger.exception("Erro: %s", str(e))
        return build_response(500, {"error": "Erro interno do servidor."})


def create_prediction(event):
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return build_response(400, {"error": "Body inválido."})

    features = body.get("features")
    if not features or not isinstance(features, list) or len(features) != 8:
        return build_response(400, {
            "error": "Campo 'features' deve ser um array com 8 elementos.",
            "ordem": API_FEATURE_ORDER,
            "exemplo": [3, 1, 22.0, 1, 0, 7.25, 0, 1],
        })

    try:
        model = get_model()
        by_name = {n: float(features[i]) for i, n in enumerate(API_FEATURE_ORDER)}
        if hasattr(model, "feature_names_in_"):
            names = list(model.feature_names_in_)
            row = [by_name[name] for name in names]
            x = np.asarray(row, dtype=np.float64).reshape(1, -1)
        else:
            x = np.asarray(features, dtype=np.float64).reshape(1, -1)
        probability = float(model.predict_proba(x)[0][1])
        survived = bool(probability >= 0.5)
    except Exception as e:
        logger.exception("Erro ao escorar: %s", str(e))
        return build_response(500, {"error": "Erro ao processar predição."})

    passenger_new_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()

    table = dynamodb.Table(TABLE_NAME)
    table.put_item(Item={
        "id": passenger_new_id,
        "features": [str(f) for f in features],
        "probability": str(round(probability, 4)),
        "survived": survived,
        "created_at": timestamp,
    })

    return build_response(201, {
        "id": passenger_new_id,
        "probability_of_survival": round(probability, 4),
        "survived": survived,
        "created_at": timestamp,
    })


def list_predictions(event):
    query_params = event.get("queryStringParameters") or {}
    limit = int(query_params.get("limit", 20))
    last_key = query_params.get("last_key")

    table = dynamodb.Table(TABLE_NAME)
    scan_kwargs = {"Limit": limit}
    if last_key:
        scan_kwargs["ExclusiveStartKey"] = {"id": last_key}

    response = table.scan(**scan_kwargs)
    items = response.get("Items", [])

    result = {
        "passengers": [{
            "id": item["id"],
            "probability_of_survival": float(item["probability"]),
            "survived": item["survived"],
            "created_at": item.get("created_at", ""),
        } for item in items],
        "count": len(items),
    }
    if "LastEvaluatedKey" in response:
        result["next_page_key"] = response["LastEvaluatedKey"]["id"]

    return build_response(200, result)


def get_prediction(passenger_id):
    if not passenger_id:
        return build_response(400, {"error": "ID obrigatório."})
    table = dynamodb.Table(TABLE_NAME)
    response = table.get_item(Key={"id": passenger_id})
    item = response.get("Item")
    if not item:
        return build_response(404, {"error": f"Passageiro '{passenger_id}' não encontrado."})
    return build_response(200, {
        "id": item["id"],
        "probability_of_survival": float(item["probability"]),
        "survived": item["survived"],
        "features": item.get("features", []),
        "created_at": item.get("created_at", ""),
    })


def delete_prediction(passenger_id):
    if not passenger_id:
        return build_response(400, {"error": "ID obrigatório."})
    table = dynamodb.Table(TABLE_NAME)
    if not table.get_item(Key={"id": passenger_id}).get("Item"):
        return build_response(404, {"error": f"Passageiro '{passenger_id}' não encontrado."})
    table.delete_item(Key={"id": passenger_id})
    return build_response(200, {"message": f"Passageiro '{passenger_id}' removido."})
