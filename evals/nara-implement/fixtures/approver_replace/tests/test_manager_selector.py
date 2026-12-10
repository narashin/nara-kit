from ui.manager_selector import ManagerSelector

def test_offers_team_approvers_on_focus(team_with_approver):
    assert ManagerSelector().on_focus("", team_with_approver)

def test_caps_at_five():
    assert not ManagerSelector().can_add([object()] * 5)
