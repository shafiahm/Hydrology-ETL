from extract import extract

def run_tests():
    payload = extract(limit=10)

    assert "series" in payload
    assert len(payload["series"]) == 2

    for series in payload["series"]:
        assert len(series["items"]) == 10

    print("All tests passed")

if __name__ == "__main__":
    run_tests()