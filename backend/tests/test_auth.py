def test_health_and_session(client):
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/login", json={"username":"admin","password":"bad"}).status_code == 401
    r = client.post("/api/auth/login", json={"username":"admin","password":"test-password"})
    assert r.status_code == 200
    headers = {"Authorization": "Bearer " + r.json["data"]["token"]}
    assert client.get("/api/auth/me", headers=headers).json["data"]["role"] == "admin"
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401
