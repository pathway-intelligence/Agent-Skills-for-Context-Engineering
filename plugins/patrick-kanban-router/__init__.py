"""Patrick Kanban router plugin.

For every normal gateway user turn, this plugin creates/uses a dedicated
Kanban board for the current chat session and seeds a visible Patrick-owned
orchestration card. It then rewrites the inbound prompt with strict routing
instructions so Patrick keeps his own orchestration work and all Patapop worker
cards on that board.
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

_BOARD_COLOR = "#a855f7"  # purple — Patrick orchestration boards
_BOARD_ICON = "Bot"
_MAX_PREVIEW = 70
_MAX_BOARD_SLUG_LEN = 64
_TOPIC_MAX_LEN = 18

_SLUG_RE = re.compile(r"[^a-z0-9_-]+")


def _safe_text(value: Any) -> str:
    return str(value or "").strip()


def _message_preview(text: str, *, max_len: int = _MAX_PREVIEW) -> str:
    collapsed = " ".join(_safe_text(text).split())
    if not collapsed:
        return "request"
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[: max_len - 1].rstrip() + "…"


def _slug_piece(value: Any, *, fallback: str = "x", max_len: int = 24) -> str:
    raw = _safe_text(value).lower()
    raw = _SLUG_RE.sub("-", raw).strip("-_")
    raw = re.sub(r"[-_]{2,}", "-", raw)
    if not raw:
        raw = fallback
    return raw[:max_len].strip("-_") or fallback


def _stable_session_parts(source: Any, session_id: str, session_key: str) -> tuple[str, str, str]:
    platform = _slug_piece(
        getattr(getattr(source, "platform", None), "value", None) or getattr(source, "platform", None),
        fallback="chat",
        max_len=10,
    )
    # Use the session_id as the stable request/session boundary. Same chat after
    # /new gets a new session_id => new board. Existing follow-ups in the same
    # session stay on the same board.
    stable = _safe_text(session_id) or _safe_text(session_key) or repr(source)
    digest = hashlib.sha1(stable.encode("utf-8", errors="ignore")).hexdigest()[:12]
    readable = _slug_piece(stable, fallback="session", max_len=26)
    return platform, readable, digest


def _topic_slug(text: str) -> str:
    return _slug_piece(_message_preview(text, max_len=40), fallback="request", max_len=_TOPIC_MAX_LEN)


def _join_slug_preserving_suffix(parts: list[str], suffix: str, *, max_len: int = _MAX_BOARD_SLUG_LEN) -> str:
    """Join slug parts while reserving space for a required digest suffix."""
    clean_parts = [part.strip("-_") for part in parts if part.strip("-_")]
    clean_suffix = suffix.strip("-_")
    suffix_text = f"-{clean_suffix}" if clean_suffix else ""
    prefix_budget = max_len - len(suffix_text)
    if prefix_budget <= 0:
        return clean_suffix[-max_len:].strip("-_")

    prefix = "-".join(clean_parts)[:prefix_budget].strip("-_")
    if not prefix:
        return clean_suffix[:max_len].strip("-_")
    return f"{prefix}{suffix_text}"[:max_len].strip("-_")


def _legacy_board_slug(source: Any, session_id: str, session_key: str) -> str:
    platform, readable, digest = _stable_session_parts(source, session_id, session_key)
    return _join_slug_preserving_suffix(["pat", platform, readable], digest)


def _board_slug(source: Any, session_id: str, session_key: str, topic: str = "") -> str:
    platform, readable, digest = _stable_session_parts(source, session_id, session_key)
    topic_part = _topic_slug(topic) if _safe_text(topic) else "request"
    return _join_slug_preserving_suffix(["pat", platform, topic_part, readable], digest)


def _select_existing_board_slug(existing_slugs: list[str], preferred: str, legacy: str, digest: str) -> str:
    """Preserve board stability for sessions already routed before topic slugs.

    Exact preferred/legacy matches win. Otherwise any Patrick board ending in the
    stable session digest is reused so a same-session follow-up never creates a
    second board just because its message topic differs.
    """
    if preferred in existing_slugs:
        return preferred
    if legacy in existing_slugs:
        return legacy
    suffix = f"-{digest}"
    for slug in sorted(existing_slugs):
        if slug.startswith("pat-") and slug.endswith(suffix):
            return slug
    return preferred


def _ensure_board_and_root_task(event: Any, gateway: Any, session_store: Any) -> tuple[str, str, str] | None:
    source = getattr(event, "source", None)
    text = _safe_text(getattr(event, "text", ""))
    if not source or not text:
        return None

    if bool(getattr(event, "internal", False)):
        return None

    # Slash commands are control-plane operations, not user work requests.
    try:
        cmd = event.get_command()
    except Exception:
        cmd = None
    if cmd or text.startswith("/"):
        return None

    # Respect gateway auth. The hook fires before core auth/pairing, so do not
    # create boards for unauthorized randoms knocking on the door.
    try:
        if gateway is not None and not gateway._is_user_authorized(source):
            return None
    except Exception:
        # Fail closed on auth lookup problems; the core gateway path will handle
        # the actual message and logs.
        logger.debug("patrick-kanban-router: auth check failed", exc_info=True)
        return None

    try:
        session_entry = session_store.get_or_create_session(source)
        session_id = _safe_text(getattr(session_entry, "session_id", ""))
        session_key = _safe_text(getattr(session_entry, "session_key", ""))
    except Exception:
        logger.debug("patrick-kanban-router: failed to resolve session", exc_info=True)
        return None

    _platform, _readable, digest = _stable_session_parts(source, session_id, session_key)
    preferred_board = _board_slug(source, session_id, session_key, text)
    legacy_board = _legacy_board_slug(source, session_id, session_key)
    preview = _message_preview(text)
    platform = _safe_text(getattr(getattr(source, "platform", None), "value", None) or getattr(source, "platform", ""))
    user = _safe_text(getattr(source, "user_name", "") or getattr(source, "user_id", "")) or "unknown user"
    chat = _safe_text(getattr(source, "chat_name", "") or getattr(source, "chat_id", "")) or "unknown chat"
    name = f"Patrick • {platform or 'chat'} • {preview[:42]}"
    description = (
        f"Auto-created for Patrick request/session {session_id or session_key}. "
        f"Platform={platform}; user={user}; chat={chat}."
    )

    try:
        from hermes_cli import kanban_db as kb

        existing_slugs = [str(meta.get("slug") or "") for meta in kb.list_boards(include_archived=True)]
        board = _select_existing_board_slug(existing_slugs, preferred_board, legacy_board, digest)
        idempotency_key = f"patrick-orchestration:{session_id or session_key or board}"
        if board != preferred_board:
            logger.debug(
                "patrick-kanban-router: reusing existing board %s for session digest %s instead of %s",
                board,
                digest,
                preferred_board,
            )

        kb.create_board(
            board,
            name=name,
            description=description,
            icon=_BOARD_ICON,
            color=_BOARD_COLOR,
        )
        with kb.connect_closing(board=board) as conn:
            root_id = kb.create_task(
                conn,
                title=f"🟣 Patrick orchestration: {preview}",
                body=(
                    "Patrick-owned orchestration/audit card for this user request.\n\n"
                    f"Original request preview: {preview}\n"
                    f"Platform: {platform}\n"
                    f"User: {user}\n"
                    f"Chat: {chat}\n"
                    f"Session: {session_id or session_key}\n\n"
                    "Patrick should keep this card updated with kickoff, planning, "
                    "worker dispatch, integration, validation, blocker, PR, and final "
                    "status comments. Patapop worker cards for this request belong on "
                    "the same board. This root card is intentionally parked in `blocked` "
                    "so it stays visible without consuming a dispatcher worker slot; "
                    "default continuation cards are what wake Patrick after workers finish."
                ),
                assignee="patrick",
                created_by="patrick-kanban-router",
                tenant="patrick",
                priority=100,
                idempotency_key=idempotency_key,
                initial_status="blocked",
                session_id=session_id or None,
            )
            try:
                kb.add_comment(
                    conn,
                    root_id,
                    author="patrick-kanban-router",
                    body=f"Inbound request routed to board `{board}`. Preview: {preview}",
                )
            except Exception:
                logger.debug("patrick-kanban-router: failed to add route comment", exc_info=True)
            try:
                _subscribe_root_task(conn, kb, source, root_id)
            except Exception:
                logger.debug("patrick-kanban-router: failed to subscribe root task", exc_info=True)
        return board, root_id, session_id or session_key
    except Exception:
        logger.warning("patrick-kanban-router: failed to create board/root task", exc_info=True)
        return None


def _subscribe_root_task(conn: Any, kb: Any, source: Any, root_id: str) -> None:
    """Subscribe the originating gateway chat/thread to terminal root updates."""
    add_notify_sub = getattr(kb, "add_notify_sub", None)
    if add_notify_sub is None:
        return
    platform = _safe_text(getattr(getattr(source, "platform", None), "value", None) or getattr(source, "platform", ""))
    chat_id = _safe_text(getattr(source, "chat_id", "") or getattr(source, "channel_id", ""))
    if not platform or not chat_id:
        return
    thread_id = _safe_text(
        getattr(source, "thread_id", "")
        or getattr(source, "message_thread_id", "")
        or getattr(source, "topic_id", "")
    )
    user_id = _safe_text(getattr(source, "user_id", "")) or None
    add_notify_sub(
        conn,
        task_id=root_id,
        platform=platform,
        chat_id=chat_id,
        thread_id=thread_id or None,
        user_id=user_id,
        notifier_profile="default",
    )


def _routing_prefix(board: str, root_task_id: str, session_id: str) -> str:
    return f"""[Patrick Kanban routing]
A dedicated Kanban board has already been created for this chat/request.

Board slug: {board}
Board color: {_BOARD_COLOR} (Patrick purple)
Patrick orchestration card: {root_task_id}
Session/request id: {session_id}

Hard requirements for this request:
- Keep all Kanban work for this request on board `{board}`.
- Every `kanban_*` tool call that accepts `board` MUST pass `board="{board}"`.
- Use `kanban_comment(board="{board}", task_id="{root_task_id}", body=...)` to keep Patrick's own orchestration visible: kickoff/grill doc, planning, cards created, worker handoffs, integration, validation, blockers, PR status, and final summary.
- The Patrick orchestration card is an audit/root card, not a worker ticket. It starts parked/blocked on purpose so it does not consume a dispatcher slot. Do not unblock or run it just to make progress; comment it and complete/block it when the request outcome is known.
- Create Patapop implementation/review cards with `kanban_create(board="{board}", ...)`.
- Worker completion will not wake Patrick unless a spawnable continuation card exists. After creating Patapop worker/reviewer cards, create a small continuation card assigned to `default` with parent dependencies on the cards it must wait for. Include this board slug, the Patrick orchestration card id, the completed card ids to inspect, and the exact next action.
- Do NOT assign continuation/wake-up cards to `patrick`; there is no spawnable `patrick` profile. Use assignee `default`.
- Do NOT make Patapop worker cards children of `{root_task_id}`; that Patrick root card stays open until final completion, and child dependencies would prevent workers from dispatching.
- Lifecycle hygiene: if a worker/reviewer can continue on the same card, comment the required changes and keep that card blocked/unblocked for the same assignee; do not create duplicate replacement cards for the same work.
- Lifecycle hygiene: if you create a separate remediation/follow-up card, complete or supersede the original implementation/review card with metadata linking the new card id, then continue tracking the new card.
- Status/progress follow-through: if the user asked for status/progress, answer briefly, then keep working in this same turn/session while tools are available whenever branches/cards still need integration, review, validation, PR creation/update, completion, superseding, or exact blocker comments. Do not stop just because the status answer was sent.
- When the user request is fully handled, complete Patrick's orchestration card with `kanban_complete(board="{board}", task_id="{root_task_id}", summary=..., created_cards=[...])`.
- Do not create another root/planning board or duplicate Patrick orchestration card for this request.
[/Patrick Kanban routing]"""


def _pre_gateway_dispatch(**kwargs: Any) -> dict[str, str] | None:
    event = kwargs.get("event")
    gateway = kwargs.get("gateway")
    session_store = kwargs.get("session_store")
    if event is None or session_store is None:
        return None

    routed = _ensure_board_and_root_task(event, gateway, session_store)
    if routed is None:
        return None
    board, root_task_id, session_id = routed
    original = _safe_text(getattr(event, "text", ""))
    if not original:
        return None
    return {
        "action": "rewrite",
        "text": _routing_prefix(board, root_task_id, session_id) + "\n\n" + original,
    }


def register(ctx) -> None:
    ctx.register_hook("pre_gateway_dispatch", _pre_gateway_dispatch)
