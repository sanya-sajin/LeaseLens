from leaselens.tour_questions import tour_questions


def test_clean_building_gets_no_red_flags():
    assert tour_questions({"violations_open": 0}) == []


def test_repeated_winter_heat_complaints_are_top_priority():
    lot = {"req_heat_recent": 4, "winters_with_heat_complaints": 2, "req_pests_recent": 1}
    qs = tour_questions(lot)
    assert qs[0].topic == "Heat"
    assert qs[0].severity == 3
    assert "2 different winters" in qs[0].evidence


def test_bad_landlord_flagged_only_with_enough_buildings():
    lot = {}
    big_bad = {"landlord_issue_percentile": 0.95, "n_buildings": 12, "n_owner_names": 5}
    small_bad = {"landlord_issue_percentile": 0.95, "n_buildings": 1, "n_owner_names": 1}
    assert any(q.topic == "Landlord" for q in tour_questions(lot, big_bad))
    assert not any(q.topic == "Landlord" for q in tour_questions(lot, small_bad))
