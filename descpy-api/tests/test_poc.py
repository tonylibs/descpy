def test_mirror_launches_scrcpy_without_waiting(client, use_manifest, fake_executable, spawned):
    binary = fake_executable(sleep=True)
    use_manifest(binary=binary)
    response = client.post("/poc/mirror")
    assert response.status_code == 202
    [(args, _kwargs, process)] = spawned
    assert process.poll() is None
    assert args[0] == [str(binary.resolve()), "--window-title=descpy-poc", "--max-size=1024"]


def test_mirror_missing_binary_returns_503(client, use_manifest, tmp_path):
    use_manifest(binary=tmp_path / "missing.exe")
    response = client.post("/poc/mirror")
    assert response.status_code == 503
    assert "scrcpy unavailable" in response.json()["detail"]


def test_mirror_unstartable_binary_returns_503(client, use_manifest, tmp_path):
    binary = tmp_path / "scrcpy.exe"
    binary.write_text("not an executable")
    use_manifest(binary=binary)
    response = client.post("/poc/mirror")
    assert response.status_code == 503
    assert "could not be started" in response.json()["detail"]
