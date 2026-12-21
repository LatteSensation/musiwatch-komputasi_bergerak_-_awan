def test_request_id_is_returned(client):
    request_id = "p4b-test-request-123"
    response = client.get("/health/live", headers={"X-Request-ID": request_id})
    assert response.status_code == 200
    assert response.headers["x-request-id"] == request_id

def test_metrics_endpoint_is_available_inside_api(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text
