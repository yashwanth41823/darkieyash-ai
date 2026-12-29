from sqlalchemy import Select, exists, or_, select

from backend.app.models import Document, DocumentPermission, User


def readable_documents(user: User) -> Select:
    """The one place that decides which documents a user may read."""
    query = select(Document).where(Document.organization_id == user.organization_id)

    if user.role.name == "organization_admin":
        return query

    rules = [
        Document.uploaded_by == user.id,
        Document.visibility == "organization",
        exists().where(
            DocumentPermission.document_id == Document.id,
            DocumentPermission.user_id == user.id,
        ),
    ]
    if user.department_id is not None:
        rules.append(
            (Document.visibility == "department")
            & (Document.department_id == user.department_id)
        )

    return query.where(or_(*rules))