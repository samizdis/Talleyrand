"""
Graph API router.
"""

from typing import Annotated
from uuid import uuid4

from fastapi import Depends, Header, HTTPException, Response, status
from pydantic_core import to_json

from talleyrand.features.auth_jwt import router as auth_app
from talleyrand.features.graph import people
from talleyrand.features.graph.dtos import (
    CaseDTO,
    CaseMembersDTO,
    FlagDTO,
    FlaggedQuestionDTO,
    GraphMetadataDTO,
    ImportGraphDTO,
    PersonDTO,
    RenameGraphDTO,
    SaveGraphDataDTO,
    SetCaseMembersDTO,
    get_save_graph_data_dto,
)
from talleyrand.features.graph.models import (
    MAX_GRAPH_BYTES,
    GraphConflictError,
    GraphDataRepository,
    GraphDocument,
    GraphNotFoundError,
    GraphTooLargeError,
    get_graph_repo,
)
from talleyrand.features.research.generation.manager import manager
from talleyrand.features.research.generation.overlay import (
    apply_read_overlay,
    graph_like,
    reconcile_save,
)
from talleyrand.features.research.generation.records import (
    GenerationJobRepository,
    get_job_repo,
)
from talleyrand.models.user import User


def _too_large_error(exc: GraphTooLargeError) -> HTTPException:
    """413, saying how far over the limit the case is and what to do about it."""
    return HTTPException(
        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
        detail=(
            f"This case is too large to save ({exc.size_bytes / (1024 * 1024):.1f} MB; "
            f"the limit is {MAX_GRAPH_BYTES // (1024 * 1024)} MB). "
            "Remove or shrink attached documents."
        ),
    )


async def save(
    payload: Annotated[SaveGraphDataDTO, Depends(get_save_graph_data_dto)],
    repo: Annotated[GraphDataRepository, Depends(get_graph_repo)],
    job_repo: Annotated[GenerationJobRepository, Depends(get_job_repo)],
    user: Annotated[User, Depends(auth_app.require_auth)],
    x_client_id: Annotated[str | None, Header(max_length=64)] = None,
):
    """
    Save the autosaved working graph for the current user.

    Unacknowledged generation-job results are folded into the payload first, so
    a client holding pre-completion state can never overwrite a server-side
    result; records the payload retires (acked or node-deleted) are dropped.

    The save is conditional on the payload's revision matching the stored
    case (409 otherwise), so a stale client can never overwrite work saved
    from another tab or device. A case that is gone answers 404 rather than
    being recreated: a save carries a snapshot that can outlive its case, and
    storing it would undo a delete. Neither rejection retires anything: job
    records outlive the rejected save and are re-delivered when the client
    reloads.
    """
    graph_id = str(payload.id)
    records = await job_repo.get_for_graph(graph_id)
    reconciled = reconcile_save(
        graph_like(
            payload.nodes, payload.node_contents, payload.suggestions, payload.declined_questions
        ),
        records,
        set(payload.acked_job_ids),
        manager.live_job_ids(),
    )

    graph_data = GraphDocument(
        user_id=user.email, **payload.model_dump(mode="json", exclude={"id", "acked_job_ids"})
    )
    try:
        new_revision = await repo.save(user.email, graph_id, graph_data)
    except GraphTooLargeError as exc:
        raise _too_large_error(exc) from exc
    except GraphNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "This case no longer exists — it was deleted, here or in another "
                "tab. Nothing was saved."
            ),
        ) from exc
    except GraphConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "This case was edited in another tab or window, so this save is based on "
                "an outdated version. Reload to get the latest version."
            ),
        ) from exc

    manager.cancel_jobs(reconciled.jobs_to_cancel)
    await job_repo.delete_many(reconciled.records_to_delete)
    manager.announce_case_changed(
        graph_id, by=user.email, revision=new_revision, client_id=x_client_id
    )
    return {"id": graph_id, "revision": new_revision}


async def get(
    graph_id: str,
    repo: Annotated[GraphDataRepository, Depends(get_graph_repo)],
    job_repo: Annotated[GenerationJobRepository, Depends(get_job_repo)],
    user: Annotated[User, Depends(auth_app.require_auth)],
):
    """
    Get graph data by ID, with unacknowledged generation results folded in.
    """
    result = await repo.get_by_id(user.email, graph_id)

    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    graph_id, graph_data = result
    records = await job_repo.get_for_graph(graph_id)
    apply_read_overlay(
        graph_like(
            graph_data.nodes,
            graph_data.node_contents,
            graph_data.suggestions,
            graph_data.declined_questions,
        ),
        records,
        manager.live_job_ids(),
    )
    formatted_data = CaseDTO(id=graph_id, owner_id=graph_data.user_id, **graph_data.model_dump())
    # acked_job_ids is request-only (client -> server on PUT); keep it off reads.
    # Serialized straight to bytes: a full-context case is megabytes, and the
    # default path would build the JSON text and its encoding as two more
    # copies of it on the way out.
    return Response(
        content=to_json(formatted_data, by_alias=True, exclude={"acked_job_ids"}),
        media_type="application/json",
    )


async def get_all_metadata(
    repo: Annotated[GraphDataRepository, Depends(get_graph_repo)],
    user: Annotated[User, Depends(auth_app.require_auth)],
):
    """
    Get metadata for all graphs for user (lightweight listing).
    """
    results = await repo.get_all_metadata(user.email)
    dtos = [
        GraphMetadataDTO(id=doc["_id"], **{k: v for k, v in doc.items() if k != "_id"})
        for doc in results
    ]
    # Format data to use camelCase for JSON keys
    return [data.model_dump(by_alias=True, mode="json") for data in dtos]


async def delete(
    graph_id: str,
    repo: Annotated[GraphDataRepository, Depends(get_graph_repo)],
    job_repo: Annotated[GenerationJobRepository, Depends(get_job_repo)],
    user: Annotated[User, Depends(auth_app.require_auth)],
):
    """
    Delete graph by ID, along with its generation jobs. The owner's call only:
    for a member the case reads as not found, and they leave it instead.
    """
    deleted = await repo.delete(user.email, graph_id)

    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    records = await job_repo.get_for_graph(graph_id)
    manager.cancel_jobs([record.id for record in records])
    await job_repo.delete_many([record.id for record in records])
    return {"success": True, "id": graph_id}


async def create_new(
    repo: Annotated[GraphDataRepository, Depends(get_graph_repo)],
    user: Annotated[User, Depends(auth_app.require_auth)],
):
    """
    Create a new empty graph for the current user.
    """
    graph_id = str(uuid4())

    # Create an empty graph
    graph_data = GraphDocument(
        name="New case",
        user_id=user.email,
        nodes=[],
        edges=[],
        node_contents=[],
    )

    await repo.create(user.email, graph_id, graph_data)

    return {"id": graph_id}


async def import_case(
    payload: ImportGraphDTO,
    repo: Annotated[GraphDataRepository, Depends(get_graph_repo)],
    user: Annotated[User, Depends(auth_app.require_auth)],
):
    """
    Create a case from an uploaded export file.

    An import creates; it never saves over a case. The id is minted here and
    the file carries none, so an import can neither collide with a case in
    the account nor put back one the user deleted.
    """
    graph_id = str(uuid4())
    graph_data = GraphDocument(user_id=user.email, **payload.model_dump(mode="json"))
    try:
        await repo.create(user.email, graph_id, graph_data)
    except GraphTooLargeError as exc:
        raise _too_large_error(exc) from exc

    return {"id": graph_id}


async def rename(
    graph_id: str,
    payload: RenameGraphDTO,
    repo: Annotated[GraphDataRepository, Depends(get_graph_repo)],
    user: Annotated[User, Depends(auth_app.require_auth)],
    x_client_id: Annotated[str | None, Header(max_length=64)] = None,
):
    """
    Rename a graph by ID.
    """
    renamed = await repo.rename(user.email, graph_id, payload.name)

    if not renamed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    manager.announce_case_changed(graph_id, by=user.email, client_id=x_client_id)
    return {"success": True, "id": graph_id, "name": payload.name}


async def list_people(
    user: Annotated[User, Depends(auth_app.require_auth)],
) -> list[PersonDTO]:
    """Everyone with an account on this instance, the caller included."""
    return people.list_people()


async def list_flags_for_me(
    repo: Annotated[GraphDataRepository, Depends(get_graph_repo)],
    user: Annotated[User, Depends(auth_app.require_auth)],
) -> list[FlaggedQuestionDTO]:
    """
    Every open flag addressed to the caller, across the cases they work in:
    what other people have asked them to look at. Newest first.
    """
    flagged: list[FlaggedQuestionDTO] = []
    for case in await repo.get_flagged_questions(user.email):
        for question in case.get("questions", []):
            for raw in question.get("flags") or []:
                flag = FlagDTO.model_validate(raw)
                if flag.to != user.email or flag.done_at is not None:
                    continue
                flagged.append(
                    FlaggedQuestionDTO(
                        graph_id=str(case["_id"]),
                        graph_name=case.get("name") or "",
                        node_id=str(question["id"]),
                        query=question.get("query") or "",
                        flag=flag,
                    )
                )
    flagged.sort(key=lambda item: item.flag.created_at, reverse=True)
    return flagged


async def get_members(
    graph_id: str,
    repo: Annotated[GraphDataRepository, Depends(get_graph_repo)],
    user: Annotated[User, Depends(auth_app.require_auth)],
) -> CaseMembersDTO:
    """Who a case belongs to and who works in it; for any of those people."""
    found = await repo.get_people(user.email, graph_id)
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    owner_id, member_ids = found
    return CaseMembersDTO(owner_id=owner_id, member_ids=member_ids)


async def set_members(
    graph_id: str,
    payload: SetCaseMembersDTO,
    repo: Annotated[GraphDataRepository, Depends(get_graph_repo)],
    user: Annotated[User, Depends(auth_app.require_auth)],
) -> CaseMembersDTO:
    """
    Choose who the owner works on a case with. Replaces the whole list.

    Only people with an account on this instance can be added, so a typo
    cannot hand a case to an identity someone might later sign in as. A
    member already on the case is kept even if their account has since been
    removed from the configuration — dropping them is the owner's decision,
    not a side effect of adding someone else.
    """
    found = await repo.get_people(user.email, graph_id)
    if found is None or found[0] != user.email:
        # A member asking reads the same as a stranger: only the owner chooses.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    _, current = found

    wanted = [member for member in dict.fromkeys(payload.member_ids) if member != user.email]
    unknown = sorted(set(wanted) - people.known_person_ids() - set(current))
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No account here for: {', '.join(unknown)}.",
        )

    if not await repo.set_members(user.email, graph_id, wanted):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    manager.announce_case_changed(graph_id, by=user.email)
    # Someone taken off the case must stop receiving it there and then, not
    # whenever their browser next reconnects.
    manager.drop_viewers(graph_id, allowed={user.email, *wanted})
    return CaseMembersDTO(owner_id=user.email, member_ids=wanted)


async def leave(
    graph_id: str,
    repo: Annotated[GraphDataRepository, Depends(get_graph_repo)],
    user: Annotated[User, Depends(auth_app.require_auth)],
):
    """Stop being a member of someone else's case. The case itself is untouched."""
    if not await repo.remove_member(user.email, graph_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    manager.announce_case_changed(graph_id, by=user.email)
    manager.drop_viewers(graph_id, removed={user.email})
    return {"success": True, "id": graph_id}
