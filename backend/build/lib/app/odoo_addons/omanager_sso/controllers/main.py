import base64
import hashlib
import hmac
import logging
import json
import os
import re
import stat
import time
from pathlib import Path

import odoo
import psycopg2
from odoo import SUPERUSER_ID, api, http
from odoo.http import request
from odoo.modules.registry import Registry


TICKET_PATTERN = re.compile(r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$")
DATABASE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$")
JTI_PATTERN = re.compile(r"^[a-f0-9]{32}$")
TICKET_TTL = 60
SIGNING_KEY_PATH = Path("/run/omanager/sso-secret")
USED_TICKETS_PATH = Path("/var/lib/odoo/.omanager-sso-used")
_logger = logging.getLogger(__name__)


def _decode_ticket(ticket):
    if len(ticket) > 2048 or not TICKET_PATTERN.fullmatch(ticket):
        raise ValueError("invalid ticket")
    encoded_payload, encoded_signature = ticket.split(".", 1)
    payload_bytes = base64.urlsafe_b64decode(encoded_payload + "=" * (-len(encoded_payload) % 4))
    signature = base64.urlsafe_b64decode(encoded_signature + "=" * (-len(encoded_signature) % 4))
    payload = json.loads(payload_bytes)
    if not isinstance(payload, dict):
        raise ValueError("invalid payload")
    return encoded_payload, signature, payload


def _consume_ticket(ticket_id):
    USED_TICKETS_PATH.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not stat.S_ISDIR(USED_TICKETS_PATH.lstat().st_mode):
        raise OSError("invalid ticket storage")
    os.chmod(USED_TICKETS_PATH, 0o700)
    cutoff = time.time() - 86400
    try:
        for entry in os.scandir(USED_TICKETS_PATH):
            if not JTI_PATTERN.fullmatch(entry.name) or not entry.is_file(follow_symlinks=False):
                continue
            if entry.stat(follow_symlinks=False).st_mtime < cutoff:
                os.unlink(entry.path)
    except OSError as error:
        _logger.warning("No se pudieron depurar tickets expirados (%s)", type(error).__name__)
    try:
        descriptor = os.open(
            USED_TICKETS_PATH / ticket_id,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
    except FileExistsError:
        return False
    with os.fdopen(descriptor, "w", encoding="ascii") as marker:
        marker.write(str(int(time.time())))
    return True


class OManagerSso(http.Controller):
    @http.route("/omanager/sso", type="http", auth="none", methods=["POST"], csrf=False)
    def login(self, **_kwargs):
        ticket = request.httprequest.form.get("ticket", "")
        try:
            encoded_payload, signature, payload = _decode_ticket(ticket)
            signing_key = SIGNING_KEY_PATH.read_bytes()
            expected = hmac.new(signing_key, encoded_payload.encode("ascii"), hashlib.sha256).digest()
            now = int(time.time())
            database = payload["db"]
            user_id = payload["uid"]
            issued_at = payload["iat"]
            expires_at = payload["exp"]
            ticket_id = payload["jti"]
            if (
                not hmac.compare_digest(signature, expected)
                or payload.get("aud") != "omanager-odoo-sso-v1"
                or not isinstance(database, str)
                or not DATABASE_PATTERN.fullmatch(database)
                or type(user_id) is not int
                or user_id <= 1
                or type(issued_at) is not int
                or type(expires_at) is not int
                or issued_at > now + 5
                or expires_at <= now
                or expires_at - issued_at > TICKET_TTL
                or now - issued_at > TICKET_TTL
                or not isinstance(ticket_id, str)
                or not JTI_PATTERN.fullmatch(ticket_id)
            ):
                raise ValueError("invalid ticket")

            registry = Registry(database)
            with registry.cursor() as cursor:
                environment = api.Environment(cursor, SUPERUSER_ID, {})
                user = environment["res.users"].browse(user_id).exists()
                if not user or not user.active or user.share:
                    raise ValueError("user is not an active internal user")
                if not _consume_ticket(ticket_id):
                    raise ValueError("ticket already used")
                session = request.session
                session.clear()
                session.should_rotate = True
                session["pre_login"] = user.login
                session["pre_uid"] = user.id
                session.finalize(environment)
                request._save_session(environment)
            return request.redirect("/web")
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            return request.make_response("Este enlace de acceso no es válido o ya venció.", status=403)
        except (OSError, psycopg2.Error) as error:
            _logger.error("Falló la creación de una sesión autorizada (%s)", type(error).__name__)
            return request.make_response("No se pudo iniciar la sesión de Odoo.", status=503)
