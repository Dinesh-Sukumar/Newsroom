from app.database.import_source_directory import parse_directory_paragraphs, url_is_valid


def test_directory_parser_preserves_named_and_locality_candidates():
    entries = parse_directory_paragraphs(
        [
            "Government and administration",
            "001  Bengaluru Urban District Administration\nhttps://bengaluruurban.nic.in/en/",
            "Kannada news publishers",
            "077  Prajavani\nhttps://www.prajavani.net/",
            "Locality RSS discovery URLs",
            "North (editorial grouping)",
            "126  Yelahanka\nhttps://news.google.com/rss/search?q=Yelahanka+Bengaluru&hl=en-IN",
        ]
    )
    assert [entry.number for entry in entries] == [1, 77, 126]
    assert entries[1].language == "kn"
    assert entries[2].category == "locality_discovery"
    assert entries[2].coverage == "North"
    assert entries[2].name == "Google News locality discovery · Yelahanka"


def test_directory_url_gate_requires_http_or_https_hostname_without_credentials():
    assert url_is_valid("https://example.com/news")
    assert not url_is_valid("ftp://example.com")
    assert not url_is_valid("https://user:password@example.com")
    assert not url_is_valid("https:///missing-host")
