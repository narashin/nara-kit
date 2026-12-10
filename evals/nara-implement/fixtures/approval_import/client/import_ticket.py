def import_ticket(detail, current_user, form):
    """Copies a source ticket's fields into the create form. The approval line is not copied yet."""
    form.subject = detail["subject"]
    form.assignee = form.assignee  # never overwritten by an import
    return form
