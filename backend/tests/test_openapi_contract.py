from pathlib import Path

import yaml


CONTRACT_PATH = Path(__file__).resolve().parents[2] / "docs/api/openapi.yaml"


def load_contract() -> dict:
    return yaml.safe_load(CONTRACT_PATH.read_text(encoding="utf-8"))


def test_contract_defines_health_and_participation_operations() -> None:
    contract = load_contract()
    assert contract["openapi"] == "3.1.0"

    expected = {
        "/api/health": "get",
        "/api/auth/register": "post",
        "/api/auth/login": "post",
        "/api/auth/me": "get",
        "/api/events": "get",
        "/api/events/{event_id}": "get",
        "/api/events/{event_id}/cancel": "post",
        "/api/events/{event_id}/registrations": "post",
        "/api/events/{event_id}/registrations/me": "delete",
        "/api/events/{event_id}/reconfirmation/me": "patch",
        "/api/waitlist-offers/me": "get",
        "/api/waitlist-offers/{offer_id}/accept": "post",
        "/api/events/{event_id}/checkins": "post",
        "/api/public/events": "get",
        "/api/users/me": "get",
        "/api/registrations/me": "get",
        "/api/registrations/me/{registration_id}": "get",
        "/api/organizer/events": "get",
        "/api/organizer/events/{event_id}": "get",
        "/api/organizer/dashboard": "get",
        "/api/events/{event_id}/participants": "get",
        "/api/events/{event_id}/participation-summary": "get",
        "/api/public/events/{event_id}": "get",
        "/api/notifications/me": "get",
        "/api/notifications/me/{notification_id}/read": "patch",
        "/api/events/{event_id}/reconfirmation-reminders": "post",
    }
    for path, method in expected.items():
        assert method in contract["paths"][path]
        operation = contract["paths"][path][method]
        implemented_paths = {
            "/api/health",
            "/api/auth/register",
            "/api/auth/login",
            "/api/auth/me",
            "/api/events",
            "/api/events/{event_id}",
            "/api/events/{event_id}/cancel",
            "/api/events/{event_id}/registrations",
            "/api/events/{event_id}/registrations/me",
            "/api/events/{event_id}/reconfirmation/me",
            "/api/waitlist-offers/me",
            "/api/waitlist-offers/{offer_id}/accept",
            "/api/events/{event_id}/checkins",
            "/api/events/{event_id}/publish",
            "/api/users/me", "/api/registrations/me", "/api/registrations/me/{registration_id}",
            "/api/organizer/events", "/api/organizer/events/{event_id}", "/api/organizer/dashboard", "/api/events/{event_id}/participants",
            "/api/events/{event_id}/participation-summary",
            "/api/public/events",
            "/api/public/events/{event_id}",
            "/api/notifications/me",
            "/api/notifications/me/{notification_id}/read",
            "/api/events/{event_id}/reconfirmation-reminders",
        }
        status = "implemented" if path in implemented_paths else "planned"
        assert operation["x-implementation-status"] == status


def test_operation_ids_are_unique() -> None:
    contract = load_contract()
    operations = (
        definition[method]
        for definition in contract["paths"].values()
        for method in ("get", "post", "put", "patch", "delete")
        if method in definition
    )
    operation_ids = [operation["operationId"] for operation in operations]
    assert len(operation_ids) == len(set(operation_ids))


def test_registration_role_contract_is_single_choice() -> None:
    schema = load_contract()["components"]["schemas"]["AccountRegistrationRequest"]
    assert schema["properties"]["role"]["enum"] == ["participant", "organizer"]
    response = load_contract()["components"]["schemas"]["AccountRegistrationResult"]
    assert response["properties"]["role"]["enum"] == ["participant", "organizer"]


def test_public_auth_rate_limits_are_documented() -> None:
    paths = load_contract()["paths"]
    for path in ("/api/auth/register", "/api/auth/login"):
        assert paths[path]["post"]["responses"]["429"] == {
            "$ref": "#/components/responses/RateLimited"
        }
    assert "Retry-After" in load_contract()["components"]["responses"]["RateLimited"]["headers"]


def test_auth_boundaries_are_documented() -> None:
    paths = load_contract()["paths"]
    assert "security" not in paths["/api/health"]["get"]
    assert "security" not in paths["/api/events"]["get"]
    assert "security" not in paths["/api/auth/register"]["post"]
    assert "security" not in paths["/api/auth/login"]["post"]
    assert paths["/api/auth/me"]["get"]["security"] == [{"bearerAuth": []}]
    for path, method in (
        ("/api/events/{event_id}/registrations", "post"),
        ("/api/events/{event_id}/registrations/me", "delete"),
        ("/api/events/{event_id}/reconfirmation/me", "patch"),
        ("/api/waitlist-offers/{offer_id}/accept", "post"),
    ):
        assert paths[path][method]["security"] == [{"bearerAuth": []}]
    for path in ("/api/public/events", "/api/public/events/{event_id}"):
        assert paths[path]["get"]["security"] == [{"partnerApiKey": []}]
    assert paths["/api/events/{event_id}/checkins"]["post"]["security"] == [
        {"bearerAuth": []}
    ]


def test_event_management_endpoints_are_implemented_and_authenticated() -> None:
    paths = load_contract()["paths"]
    for path, method in (
        ("/api/events", "post"),
        ("/api/events/{event_id}/publish", "post"),
        ("/api/events/{event_id}", "patch"),
        ("/api/events/{event_id}/cancel", "post"),
    ):
        operation = paths[path][method]
        assert operation["x-implementation-status"] == "implemented"
        assert operation["security"] == [{"bearerAuth": []}]


def test_reconfirmation_intentions_match_the_domain() -> None:
    schema = load_contract()["components"]["schemas"]["ReconfirmationRequest"]
    assert schema["properties"]["intent"]["enum"] == [
        "attending",
        "not_attending",
        "unsure",
    ]


def test_all_component_references_resolve() -> None:
    contract = load_contract()

    def walk(value: object) -> None:
        if isinstance(value, dict):
            if "$ref" in value:
                reference = value["$ref"]
                assert reference.startswith("#/components/")
                target = contract
                for key in reference.removeprefix("#/").split("/"):
                    target = target[key]
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(contract)


def test_audience_insights_api_contract_and_privacy_boundaries() -> None:
    contract = load_contract()
    paths = contract["paths"]
    audience_operations = {
        ("/api/events/{event_id}/interest-questions", "post"): True,
        ("/api/events/{event_id}/interest-questions", "get"): False,
        ("/api/organizer/events/{event_id}/interest-questions", "get"): True,
        ("/api/events/{event_id}/audience-summary", "get"): True,
        ("/api/events/{event_id}/audience-evidence", "get"): True,
        ("/api/registrations/me/{registration_id}/interest-answers", "delete"): True,
    }
    for (path, method), restricted in audience_operations.items():
        operation = paths[path][method]
        assert operation["x-implementation-status"] == "implemented"
        assert operation.get("security") == ([{"bearerAuth": []}] if restricted else None)
    request = contract["components"]["schemas"]["RegistrationRequest"]
    assert "interest_consent" in request["properties"]
    assert "interest_answers" in request["properties"]
    report = contract["components"]["schemas"]["AudienceSummary"]
    assert "interest_min_group_size" in report["required"]
    assert "registration_trend" in report["required"]
    assert "no_show" in report["required"]
    assert contract["components"]["schemas"]["InterestDistribution"]["properties"]["suppressed"]["type"] == "boolean"
    for endpoint in ("/api/public/events", "/api/public/events/{event_id}"):
        assert paths[endpoint]["get"]["security"] == [{"partnerApiKey": []}]


def test_notification_contract_is_private_and_implemented() -> None:
    contract = load_contract()
    routes = contract["paths"]
    for path, method in (
        ("/api/notifications/me", "get"),
        ("/api/notifications/me/{notification_id}/read", "patch"),
        ("/api/events/{event_id}/reconfirmation-reminders", "post"),
    ):
        item = routes[path][method]
        assert item["x-implementation-status"] == "implemented"
        assert item["security"] == [{"bearerAuth": []}]
    assert "NotificationList" in contract["components"]["schemas"]
    assert "NotificationItem" in contract["components"]["schemas"]
