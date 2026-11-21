"""Safety-oriented static checks for the STB Compose configuration.

These are not a substitute for a real Docker build and on-device smoke test.
"""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
INFRA = ROOT / "infra"


def load_compose() -> dict:
    return yaml.safe_load((INFRA / "compose.yaml").read_text(encoding="utf-8"))


def test_only_core_gateway_tunnel_are_deployed() -> None:
    spec = load_compose()
    assert spec["name"] == "localloop"
    services = spec["services"]
    assert set(services) == {"core", "gateway", "tunnel"}
    assert services["tunnel"]["profiles"] == ["public"]
    assert all("ports" not in item and "network_mode" not in item for item in services.values())


def test_resource_limits_privileges_and_restart_policy() -> None:
    for service in load_compose()["services"].values():
        assert 0 < float(service["cpus"]) <= 0.5
        assert service["mem_limit"] in {"64m", "128m", "256m"}
        assert service["restart"] == "unless-stopped"
        assert service["cap_drop"] == ["ALL"]
        assert service["read_only"] is True
        assert "no-new-privileges:true" in service["security_opt"]
    assert load_compose()["services"]["core"]["user"] == "10001:10001"


def test_database_persists_only_on_private_core() -> None:
    spec = load_compose()
    assert spec["networks"]["core-net"]["internal"] is True
    assert spec["services"]["core"]["networks"] == ["core-net"]
    assert "edge-net" not in spec["services"]["core"]["networks"]
    assert "sqlite-data:/var/lib/localloop" in spec["services"]["core"]["volumes"]
    assert "sqlite-data" in spec["volumes"]
    assert all("sqlite-data" not in str(spec["services"][s]) for s in ("gateway", "tunnel"))


def test_secret_files_excluded_and_tunnel_not_run_in_core() -> None:
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")
    assert ".env\n" in ignore and ".env\n" in dockerignore
    assert "data/" in ignore or "backend/data/" in ignore
    assert (ROOT / "backups" / ".gitignore").read_text(encoding="utf-8") == "*\n!.gitignore\n"
    spec = load_compose()
    assert "TUNNEL_TOKEN" not in spec["services"]["core"]["environment"]
    assert "LOCALLOOP_JWT_SECRET" in spec["services"]["core"]["environment"]
    assert "TUNNEL_TOKEN" in spec["services"]["tunnel"]["environment"]
    assert spec["services"]["tunnel"]["networks"] == ["edge-net"]


def test_local_override_only_exposes_loopback_gateway() -> None:
    local = yaml.safe_load((INFRA / "compose.local.yaml").read_text(encoding="utf-8"))
    assert local == {"services": {"gateway": {"ports": ["127.0.0.1:8765:8080"]}}}
    assert "limit_req_zone" in (INFRA / "nginx.conf").read_text(encoding="utf-8")
