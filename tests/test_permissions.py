import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from rights import permitted

def test_register_lists_the_permitted_outlets():
    reg = json.load(open(os.path.join(os.path.dirname(__file__), "..", "permissions.json"), encoding="utf-8"))["outlets"]
    assert {o["id"] for o in reg} == {"addis_fortune", "addis_standard", "the_reporter", "capital", "tikvah", "meseret", "wazema", "ethiopia_insight", "borkena", "fana", "ebc"}
    assert all(o["contact"] is None and o["method"] is None and o["confirmed_by"].startswith("AMG") for o in reg)  # nothing invented

def test_urls_channels_and_credits_match():
    assert permitted("https://addisstandard.com/?p=62587")["id"] == "addis_standard"
    assert permitted("https://www.addisfortune.news/x.jpg")["id"] == "addis_fortune"
    assert permitted("https://t.me/tikvahethiopia/110601")["id"] == "tikvah"
    assert permitted("Telegram @meseretmedia")["id"] == "meseret"
    assert permitted("ምስል · አዲስ ፎርቹን (ካርቱን)")["id"] == "addis_fortune"
    assert permitted("https://t.me/fanatelevision/114372")["id"] == "fana" and permitted("https://www.ebc.et/x")["id"] == "ebc"

def test_others_are_not_permitted():
    for r in ("https://www.aljazeera.com/a.jpg", "https://www.reuters.com/x", "https://notaddisstandard.com/x", "", None):
        assert permitted(r) is None
