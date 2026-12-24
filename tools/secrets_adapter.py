"""Where SBK reads and stores secrets: the macOS Keychain, or environment variables in a container.

Every connector asks for a secret by Keychain service and account, for example
``get_secret("sbk-slack", "user-token")``. On your machine the value comes from the system keyring
(the macOS Keychain) through the ``keyring`` package, and ``set_secret`` writes it there.

In container mode (``SBK_CONTAINERIZED=1``) there is no Keychain. ``get_secret`` then reads the
environment variable named in ``_ENV_MAP`` for that service and account, and ``set_secret`` does
nothing. A ``"*"`` entry covers every account of a service: ``{account}`` in its variable name is
replaced by the account label in upper case, with every character that is not a letter or a digit
turned into ``_`` (label ``my-crm`` -> ``SBK_DB_URL_MY_CRM``). The variable names are the same ones
the connectors document in ``.env.example`` and ``docs/CONNECTING.md``.

Secrets are never logged: a failed lookup logs the service and account only.
"""


















from __future__ import annotations

import logging
import os
import re
import sys
from pathlib import Path



_MOTORE = str(Path(__file__).resolve().parent / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import L  # noqa: E402

log = logging.getLogger("sbk.secrets")

_CONTAINERIZED = os.environ.get("SBK_CONTAINERIZED", "0") == "1"


# (Keychain service, account) -> environment variable read in container mode.
_ENV_MAP = {
    # Google (your own OAuth client): one token per account label in sbk.config.json
    ("sbk-gmail", "*"): "SBK_GMAIL_TOKEN_{account}",
    ("sbk-gdrive", "*"): "SBK_GDRIVE_TOKEN_{account}",
    ("sbk-gdrive", "default"): "SBK_GDRIVE_TOKEN_JSON",
    ("sbk-gcal", "*"): "SBK_GCAL_TOKEN_{account}",
    # Slack (your own Slack app)
    ("sbk-slack", "user-token"): "SBK_SLACK_USER_TOKEN",
    ("sbk-slack", "bot-token"): "SBK_SLACK_BOT_TOKEN",
    ("sbk-slack", "app-level-token"): "SBK_SLACK_APP_TOKEN",
    # Personio
    ("sbk-personio", "client-id"): "PERSONIO_CLIENT_ID",
    ("sbk-personio", "client-secret"): "PERSONIO_CLIENT_SECRET",
    # ClickUp
    ("sbk-clickup", "api-token"): "CLICKUP_API_KEY",
    # Microsoft 365 (tools/microsoft365/ms_graph.py): the saved sign-in of each mailbox label.
    # In container mode this seed is read before SBK_MS365_TOKEN_FILE: unset it after one run.
    ("sbk-microsoft365", "*"): "SBK_MS365_TOKEN_{account}",
    # IMAP and CalDAV (tools/imap-caldav/ic_common.py), one entry per account label
    ("sbk-mailbox", "*"): "SBK_MAILBOX_PASSWORD_{account}",
    ("sbk-caldav", "*"): "SBK_CALDAV_PASSWORD_{account}",
    ("sbk-ics", "*"): "SBK_ICS_URL_{account}",
    ("sbk-imap-oauth", "*"): "SBK_IMAP_OAUTH_REFRESH_{account}",
    # Zoom (tools/zoom/zm_api.py): the app's client id, and one refresh token. In container
    # mode this seed is read before ZOOM_TOKEN_FILE: unset it after the first run.
    ("sbk-zoom", "client-id"): "ZOOM_CLIENT_ID",
    ("sbk-zoom", "*"): "ZOOM_REFRESH_TOKEN",
    # GitHub (tools/github/gh_api.py): your personal access token
    ("sbk-github", "token"): "GITHUB_TOKEN",
    # Databases (tools/databases/db_reader.py): one connection string per connection name
    ("sbk-databases", "*"): "SBK_DB_URL_{account}",
    # HubSpot (tools/hubspot/hs_api.py): your own app's client id and secret. The refresh token
    # is not mapped: the plugin reads HUBSPOT_TOKEN_FILE (the newest token) before the
    # HUBSPOT_REFRESH_TOKEN seed by itself, and a mapping here would put the seed first.
    ("sbk-hubspot", "client-id"): "HUBSPOT_CLIENT_ID",
    ("sbk-hubspot", "client-secret"): "HUBSPOT_CLIENT_SECRET",
    # Pipedrive (tools/pipedrive/pd_api.py): your personal API token, or your own OAuth app.
    # The refresh token is not mapped, for the same reason (PIPEDRIVE_TOKEN_FILE comes first).
    ("sbk-pipedrive", "api-token"): "PIPEDRIVE_API_TOKEN",
    ("sbk-pipedrive", "client-id"): "PIPEDRIVE_CLIENT_ID",
    ("sbk-pipedrive", "client-secret"): "PIPEDRIVE_CLIENT_SECRET",
    # Fireflies, Fathom, Granola, Linear: your personal API key
    ("sbk-fireflies", "api-key"): "FIREFLIES_API_KEY",
    ("sbk-fathom", "api-key"): "FATHOM_API_KEY",
    ("sbk-granola", "api-key"): "GRANOLA_API_KEY",
    ("sbk-linear", "api-key"): "LINEAR_API_KEY",
    # Atlassian (tools/atlassian/as_api.py): your API token, or one scoped token per product
    ("sbk-atlassian", "api-token"): "ATLASSIAN_API_TOKEN",
    ("sbk-atlassian", "jira-token"): "ATLASSIAN_JIRA_API_TOKEN",
    ("sbk-atlassian", "confluence-token"): "ATLASSIAN_CONFLUENCE_API_TOKEN",
    # Contacts (tools/contacts/ct_google.py): the Google Contacts login of each label
    ("sbk-gcontacts", "*"): "SBK_GCONTACTS_TOKEN_{account}",
    # Teams uses the Microsoft 365 entry above (sbk-microsoft365/<label>); Telegram has no secret.
    # Dashboard basic auth
    ("dashboard", "user"): "SBK_AUTH_USER",
    ("dashboard", "pass"): "SBK_AUTH_PASS",
    # Backup encryption key
    ("sbk-backup", "enc-key"): "SBK_BACKUP_ENC_KEY",
}



CHI_AL_MAC = L("chi usa questo Mac", "the person who uses this Mac")


class SegretoNonLeggibile(RuntimeError):
    ""





    def __init__(self, servizio: str, account: str, causa: str):
        self.servizio = servizio
        self.account = account
        self.causa = causa
        super().__init__(
            L(
                f"serve {CHI_AL_MAC} al Mac per la voce «{servizio}» ({account}) del Portachiavi, che adesso non la "
                f"da' ({causa}). Niente accesso nuovo e niente riscrittura della voce, si riprova quando il "
                "Portachiavi e' aperto.",
                f"{CHI_AL_MAC} is needed at the Mac for the Keychain item “{servizio}” ({account}), which the Keychain "
                f"won't hand over right now ({causa}). No new sign-in and no rewrite of the item, try again once the "
                "Keychain is open.",
            )
        )

    def riga_ripiego(self) -> str:
        ""



        return L(
            f"Portachiavi chiuso o voce rifiutata per «{self.servizio}» ({self.account}): si va avanti come se la "
            f"voce mancasse ({self.causa}).",
            f"Keychain locked or item refused for “{self.servizio}” ({self.account}): carrying on as if the item "
            f"were missing ({self.causa}).",
        )


def get_secret(service: str, account: str) -> str | None:
    """The secret stored for (service, account), or None when it is not set."""
    if _CONTAINERIZED:
        return _get_from_env(service, account)
    return _get_from_keyring(service, account)





SERVIZIO_COPIA_TERMINALE = "sbk-copia-shell"

REGISTRO_COPIE = "copie-chiavi.jsonl"


VOCI_DI_SEMPRE: dict[str, tuple[str, str]] = {
    "CLICKUP_API_KEY": ("sbk-clickup", "api-token"),
    "SLACK_BOT_TOKEN": ("sbk-slack", "bot-token"),
    "SLACK_USER_TOKEN": ("sbk-slack", "user-token"),
    "BING_WMT_API_KEY": ("sbk-bing-webmaster", "api-key"),
    "LEMLIST_API_KEY": ("sbk-lemlist", "api-key"),
}


def _righe_del_registro_copie() -> list:
    ""
    import json
    import os

    lettore = globals().get("_lettore")
    if lettore is None:
        return []
    try:
        with open(os.path.join(lettore.cartella(), REGISTRO_COPIE), encoding="utf-8") as fh:
            righe = []
            for x in fh:
                try:
                    righe.append(json.loads(x))
                except ValueError:
                    continue
            return righe
    except OSError:
        return []


def conti_delle_copie(nome: str, righe: list | None = None) -> list[str]:
    ""


    righe = _righe_del_registro_copie() if righe is None else righe
    ordine: list[str] = []
    vive: dict[str, bool] = {}
    for r in righe:
        if not isinstance(r, dict) or r.get("servizio") != SERVIZIO_COPIA_TERMINALE:
            continue
        conto = r.get("conto")
        if not isinstance(conto, str):
            continue
        if r.get("creata") and r.get("nome") == nome:
            if conto in ordine:
                ordine.remove(conto)
            ordine.append(conto)
            vive[conto] = True
        elif r.get("rimessa") and conto in vive:
            vive[conto] = False
    conti = [c for c in reversed(ordine) if vive.get(c)]
    if nome not in conti:
        conti.append(nome)
    return conti


def chiave_con_ripiego(nome: str, *voci: tuple[str, str]) -> str | None:
    ""






    import os

    v = os.environ.get(nome)
    if v:
        return v
    copie = [(SERVIZIO_COPIA_TERMINALE, c) for c in conti_delle_copie(nome)]
    for servizio, conto in (*voci, *copie):
        try:
            v = get_secret(servizio, conto)
        except SegretoNonLeggibile as e:
            log.warning("%s", e.riga_ripiego())
            continue
        if v:
            return v
    return None


def set_secret(service: str, account: str, value: str) -> None:
    """Store a secret in the Keychain. In container mode it is ignored with a warning."""
    if _CONTAINERIZED:
        log.warning("set_secret ignored in container mode (%s/%s)", service, account)
        return
    import keyring

    keyring.set_password(service, account, value)


def _env_label(account: str) -> str:
    """Account label as it appears in a variable name: upper case, other characters -> _."""
    return re.sub(r"[^A-Z0-9]+", "_", account.upper()).strip("_")


def _get_from_env(service: str, account: str) -> str | None:
    """Container mode: read the environment variable mapped to (service, account)."""
    key = (service, account)
    if key in _ENV_MAP:
        return os.environ.get(_ENV_MAP[key])

    wildcard_key = (service, "*")
    if wildcard_key in _ENV_MAP:
        template = _ENV_MAP[wildcard_key]
        value = os.environ.get(template.replace("{account}", _env_label(account)))
        if value is None and "{account}" in template:
            # older form: the label only upper-cased, kept so existing setups still work
            value = os.environ.get(template.replace("{account}", account.upper()))
        return value
    return None


def _get_from_keyring(service: str, account: str) -> str | None:
    ""
    try:
        import keyring
        from keyring.errors import NoKeyringError
    except ImportError as e:

        log.warning("keyring.get_password(%s, %s) failed: %s", service, account, e)
        return None
    try:

        return keyring.get_password(service, account)
    except NoKeyringError as e:

        log.warning("keyring.get_password(%s, %s) failed: %s", service, account, e)
        return None
    except Exception as e:
        from keyring.errors import KeyringError

        if isinstance(e, KeyringError):

            causa = f"{type(e).__name__}: {e}"
            log.warning("keyring.get_password(%s, %s) failed: %s", service, account, causa)
            raise SegretoNonLeggibile(service, account, causa) from e


        causa = type(e).__name__
        log.warning("keyring.get_password(%s, %s) failed: %s", service, account, causa)
        raise SegretoNonLeggibile(service, account, causa) from None
