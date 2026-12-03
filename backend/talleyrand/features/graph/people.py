"""
Who has an account on this instance — the people a case can be worked on with.

There is no user table: an identity only exists inside a signed token, and
cases are keyed by the email it carries. So the list of people comes from the
only place accounts are written down, the sign-in configuration:

- password mode: the usernames in AUTH_USERS;
- Google mode with the email whitelist on: the whitelisted addresses;
- anything else: nobody. An open Google instance has no bounded set of
  accounts, and local mode has exactly one.
"""

from talleyrand.core.config import settings
from talleyrand.features.auth_password.app import user_for
from talleyrand.features.graph.dtos import PersonDTO


def list_people() -> list[PersonDTO]:
    """Everyone with an account here, in a stable order."""
    if settings.auth_mode == "password":
        accounts = [user_for(username) for username in sorted(settings.auth_users)]
        return [
            PersonDTO(id=account.email, name=account.name or account.email) for account in accounts
        ]
    if settings.auth_mode == "google" and settings.email_whitelist_enabled:
        return [PersonDTO(id=email, name=email) for email in sorted(settings.email_whitelist)]
    return []


def known_person_ids() -> set[str]:
    return {person.id for person in list_people()}
