"""Make the layer and each function importable, with no AWS access needed."""
import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "shared"))

os.environ.setdefault("AWS_DEFAULT_REGION", "eu-west-1")
os.environ.setdefault("ORDERS_TABLE", "onward-unit-orders")
os.environ.setdefault("EVENT_BUS_NAME", "onward-unit-events")


def load(function_dir):
    """Import src/<function_dir>/app.py under its own module name."""
    path = ROOT / "src" / function_dir / "app.py"
    spec = importlib.util.spec_from_file_location(f"{function_dir}_app", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def api_event(method, groups=None, body=None, sub="user-1"):
    claims = {"sub": sub}
    if groups is not None:
        claims["cognito:groups"] = groups
    return {
        "httpMethod": method,
        "body": body,
        "requestContext": {"authorizer": {"claims": claims}},
    }
