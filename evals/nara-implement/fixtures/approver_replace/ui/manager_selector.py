MAX_MANAGERS = 5

class ManagerSelector:
    """Single Manager field on the create form."""

    def on_focus(self, keyword, team):
        # With an empty keyword, offer the team's members flagged as approvers.
        if not keyword and team:
            return self.suggest_team_approvers(team)
        return []

    def suggest_team_approvers(self, team):
        return [m for m in team.members if m.is_approver]

    def search(self, keyword, assignee):
        return [e for e in employees(keyword) if e.name != assignee]

    def can_add(self, selected):
        return len(selected) < MAX_MANAGERS
