from models import Brandbook

def approved_brand_context(organization_id, brand_id):
    """Return only approved, organization-scoped brand rules; never trust a client-supplied organization ID."""
    b = Brandbook.query.filter_by(id=brand_id, organization_id=organization_id, status="approved").first()
    if b is None:
        return None
    return {"name": b.name, "description": b.description, "colors": b.colors,
            "typography": b.typography, "rules": b.rules, "tone": b.tone}
