from src.api_types import TicketDetail

def import_ticket(detail: TicketDetail, form):
    """Copies a source ticket's fields into the create form. The approval line is not copied yet."""
    form.subject = detail.subject
    return form
