import importlib
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lambda"))


class DummyTable:
    def __init__(self):
        self.items = {}

    def put_item(self, Item):
        self.items[Item["id"]] = Item

    def scan(self, **kwargs):
        limit = kwargs.get("Limit", 20)
        return {"Items": list(self.items.values())[:limit]}

    def get_item(self, Key):
        item = self.items.get(Key["id"])
        return {"Item": item} if item else {}

    def delete_item(self, Key):
        self.items.pop(Key["id"], None)


class DummyDynamoResource:
    def __init__(self):
        self._table = DummyTable()

    def Table(self, _name):
        return self._table


class DummyModel:
    def predict_proba(self, rows):
        r = np.asarray(rows)
        if r.ndim != 2 or r.shape[1] != 8:
            raise ValueError("invalid")
        return np.array([[0.2, 0.8]])


def load_handler():
    os.environ["DYNAMODB_TABLE"] = "t"
    os.environ["MODEL_BUCKET"] = "b"
    os.environ["MODEL_KEY"] = "modelo/model.pkl"
    if "handler" in sys.modules:
        importlib.reload(sys.modules["handler"])
    return importlib.import_module("handler")


def test_post_creates_passenger():
    h = load_handler()
    h.dynamodb = DummyDynamoResource()
    h.get_model = lambda: DummyModel()
    event = {
        "httpMethod": "POST",
        "path": "/dev/sobreviventes",
        "requestContext": {"stage": "dev"},
        "body": json.dumps({"features": [3, 1, 22.0, 1, 0, 7.25, 0, 1]}),
    }
    r = h.handler(event, None)
    assert r["statusCode"] == 201
    body = json.loads(r["body"])
    assert "id" in body
    assert body["probability_of_survival"] == 0.8


def test_get_by_id_with_proxy_param():
    h = load_handler()
    h.dynamodb = DummyDynamoResource()
    h.get_model = lambda: DummyModel()
    # POST primeiro
    post = h.handler(
        {
            "httpMethod": "POST",
            "path": "/dev/sobreviventes",
            "requestContext": {"stage": "dev"},
            "body": json.dumps({"features": [1, 0, 29, 0, 0, 100, 0, 1]}),
        },
        None,
    )
    pid = json.loads(post["body"])["id"]
    event = {
        "httpMethod": "GET",
        "path": f"/dev/sobreviventes/{pid}",
        "requestContext": {"stage": "dev"},
        "pathParameters": {"proxy": f"sobreviventes/{pid}"},
    }
    r = h.handler(event, None)
    assert r["statusCode"] == 200
    assert json.loads(r["body"])["id"] == pid


def test_delete_by_id_with_proxy():
    h = load_handler()
    h.dynamodb = DummyDynamoResource()
    h.get_model = lambda: DummyModel()
    post = h.handler(
        {
            "httpMethod": "POST",
            "path": "/dev/sobreviventes",
            "requestContext": {"stage": "dev"},
            "body": json.dumps({"features": [1, 0, 29, 0, 0, 100, 0, 1]}),
        },
        None,
    )
    pid = json.loads(post["body"])["id"]
    event = {
        "httpMethod": "DELETE",
        "path": f"/dev/sobreviventes/{pid}",
        "requestContext": {"stage": "dev"},
        "pathParameters": {"proxy": f"sobreviventes/{pid}"},
    }
    r = h.handler(event, None)
    assert r["statusCode"] == 200


def test_list_get():
    h = load_handler()
    h.dynamodb = DummyDynamoResource()
    h.get_model = lambda: DummyModel()
    h.handler(
        {
            "httpMethod": "POST",
            "path": "/dev/sobreviventes",
            "requestContext": {"stage": "dev"},
            "body": json.dumps({"features": [1, 0, 29, 0, 0, 100, 0, 1]}),
        },
        None,
    )
    r = h.handler(
        {
            "httpMethod": "GET",
            "path": "/dev/sobreviventes",
            "requestContext": {"stage": "dev"},
            "queryStringParameters": None,
        },
        None,
    )
    assert r["statusCode"] == 200
    data = json.loads(r["body"])
    assert "passengers" in data
    assert data["count"] >= 1
