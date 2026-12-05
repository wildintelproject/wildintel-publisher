"""What a Camtrap DP's datapackage.json says of its license and its people."""
from __future__ import annotations

from typing import Optional

from wildintel_publisher.shared.errors import InvalidProduct

# Placeholder Trapper's own get_package_metadata() writes into a license
# scope ("data"/"media") when the classification project has no real license
# configured for it — see resolve_license/fix_datapackage_license.
PRIVATE_LICENSE_PLACEHOLDER = "private"


def resolve_license(licenses: list) -> dict:
    """Busca la primera licencia real en datapackage.json (ignorando los
    placeholders PRIVATE_LICENSE_PLACEHOLDER que Trapper añade cuando no hay
    una real para ese scope — ver get_package_metadata() en el servidor).
    Sin fallback: si no hay ninguna, es que nadie llegó a parchearla todavía
    (ver fix_datapackage_license, que sí lo hace, en cada una de las tres
    fuentes de un Camtrap DP — Trapper, Local Directory, Public URL) — hay
    que arreglar el camtrapdp, no sustituirla aquí.

    Returns:
        {"id": ..., "name": ..., "url": ...} — id es el código corto (ej.
        CC-BY-4.0), name el título completo, url el path/URL de la licencia.

    Raises:
        RuntimeError: si no hay ninguna licencia real.
    """
    for licence in licenses:
        if not isinstance(licence, dict):
            continue
        name = licence.get("name")
        if name and name != PRIVATE_LICENSE_PLACEHOLDER:
            return {"id": name, "name": licence.get("title") or name, "url": licence.get("path") or ""}

    raise InvalidProduct(
        f'datapackage.json has no real license (everything is "{PRIVATE_LICENSE_PLACEHOLDER}" '
        "placeholders, or the list is empty) — fill in title/description/license/authors by hand "
        "below, or set one explicitly at the source and regenerate the package."
    )


_CITATION_AUTHOR_ROLES = {"principalInvestigator", "contributor"}


def resolve_authors(contributors: list) -> list:
    """Convierte los contributors de datapackage.json (title/organization,
    nombre completo sin separar en nombre/apellidos — ver get_contributors()
    en el servidor) en autores "entity" de CITATION.cff. Sin fallback: si no
    hay contributors, es que el proyecto de clasificación en Trapper no
    tiene administradores configurados — hay que arreglarlo ahí, no
    sustituirlo aquí por un autor genérico.

    Solo se incluyen los contributors cuyo role sea "principalInvestigator"
    o "contributor" (o no tenga role, el valor por defecto de Camtrap DP
    para "contributor") — "contact" tiene su propio campo en CITATION.cff
    (ver resolve_contact) y "publisher"/"rightsHolder" no tienen ningún
    campo equivalente ahí, así que no tiene sentido citarlos como autores.

    Raises:
        RuntimeError: si no queda ningún contributor con nombre después de
        ese filtro.
    """
    authors = []
    for contributor in contributors:
        if not isinstance(contributor, dict):
            continue
        role = contributor.get("role") or "contributor"
        if role not in _CITATION_AUTHOR_ROLES:
            continue
        name = contributor.get("title")
        if not name:
            continue
        authors.append({"name": name, "affiliation": contributor.get("organization") or ""})

    if authors:
        return authors

    raise InvalidProduct(
        "datapackage.json has no 'contributor' with a name and a role of 'principalInvestigator' "
        "or 'contributor' — configure the administrators of the classification project in Trapper "
        "(get_contributors() derives them from there), or adjust contributor roles in the wizard."
    )


def resolve_contact(contributors: list) -> list:
    """Convierte los contributors de datapackage.json cuyo role sea
    exactamente "contact" en entradas "entity" para el campo `contact` de
    CITATION.cff — a diferencia de resolve_authors, estos NO se incluyen
    también como autores (el propio CITATION.cff ya tiene un campo
    específico para esto). Lista vacía (nunca error) si no hay ninguno —
    `contact` es opcional en CITATION.cff, a diferencia de `authors`."""
    contacts = []
    for contributor in contributors:
        if not isinstance(contributor, dict) or contributor.get("role") != "contact":
            continue
        name = contributor.get("title")
        if not name:
            continue
        contacts.append({"name": name, "affiliation": contributor.get("organization") or ""})
    return contacts


def resolve_publisher(contributors: list) -> Optional[dict]:
    """Convierte el (primer) contributor de datapackage.json cuyo role sea
    "publisher" en una entidad CFF (name/website/email) — CITATION.cff no
    tiene ningún campo "publisher" a nivel raíz (verificado contra el
    schema oficial: solo existe dentro de un objeto "reference", el mismo
    que usa preferred-citation/references), así que write_citation lo
    coloca dentro de un bloque preferred-citation en vez de excluirlo sin
    más (como antes). Si hubiera más de un contributor con role
    "publisher" (no debería, con el editor del wizard — ver
    CAMTRAPDP_PUBLISHER en WizardPage.tsx, la única fila fija con ese rol),
    se usa el primero. None si no hay ninguno."""
    for contributor in contributors:
        if not isinstance(contributor, dict) or contributor.get("role") != "publisher":
            continue
        name = contributor.get("title")
        if not name:
            continue
        publisher: dict = {"name": name}
        if contributor.get("path"):
            publisher["website"] = contributor["path"]
        if contributor.get("email"):
            publisher["email"] = contributor["email"]
        return publisher
    return None


def resolve_copyright_holders(contributors: list) -> list[str]:
    """Nombres de los contributors de datapackage.json cuyo role sea
    "rightsHolder" — CFF's "copyright" (igual que "publisher", solo existe
    dentro de un "reference") es un string libre, no una lista de
    entidades, así que write_citation combina estos nombres con el año de
    date_released ("© <año> <nombre(s)>") una vez conocido, en vez de
    hacerlo aquí. Lista vacía si no hay ninguno."""
    return [
        contributor["title"] for contributor in contributors
        if isinstance(contributor, dict) and contributor.get("role") == "rightsHolder" and contributor.get("title")
    ]
