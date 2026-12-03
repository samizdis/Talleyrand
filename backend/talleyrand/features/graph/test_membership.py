"""
Working on a case with other people.

A case has one owner and any number of members. A member reads and edits it
like the owner does; what decides who can see the case at all — deleting it,
its public link, its list of members — stays with the owner. These tests pin
which queries are scoped which way, that an ordinary save cannot touch the
members, and what the member endpoints accept.
"""

from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import HTTPException

from talleyrand.core.config import settings
from talleyrand.features.auth_password import passwords
from talleyrand.features.graph import people, routes_graph
from talleyrand.features.graph.dtos import SaveGraphDataDTO, SetCaseMembersDTO
from talleyrand.features.graph.models import GraphDataRepository, GraphDocument
from talleyrand.models.user import User

SAM = "sam@talleyrand.internal"
AARON = "aaron@talleyrand.internal"
STRANGER = "mallory@talleyrand.internal"

SAMS_OR_SHARED_WITH_SAM = {"_id": "graph-1", "$or": [{"userId": SAM}, {"memberIds": SAM}]}
SAMS_ALONE = {"_id": "graph-1", "userId": SAM}


class _Collection:
    """Records every query, and answers as if each one matched."""

    def __init__(self, found: dict[str, Any] | None = None) -> None:
        self.found = found
        self.calls: list[tuple[str, dict[str, Any], Any]] = []

    async def find_one(self, filter: dict[str, Any], projection: Any = None):
        self.calls.append(("find_one", filter, projection))
        return self.found

    async def find_one_and_update(self, filter: dict[str, Any], update: Any, **kwargs: Any):
        self.calls.append(("find_one_and_update", filter, update))
        return {"revision": 1}

    async def update_one(self, filter: dict[str, Any], update: Any):
        self.calls.append(("update_one", filter, update))
        return SimpleNamespace(matched_count=1, modified_count=1)

    async def delete_one(self, filter: dict[str, Any]):
        self.calls.append(("delete_one", filter, None))
        return SimpleNamespace(deleted_count=1)


class _DB:
    def __init__(self, collection: _Collection) -> None:
        self.collection = collection

    def __getitem__(self, name: str) -> _Collection:
        return self.collection


def _repo(found: dict[str, Any] | None = None) -> tuple[GraphDataRepository, _Collection]:
    collection = _Collection(found)
    return GraphDataRepository(db=_DB(collection)), collection


def _graph(**fields: Any) -> GraphDocument:
    return GraphDocument(name="A case", user_id=SAM, nodes=[], edges=[], node_contents=[], **fields)


# --- which queries are open to members, and which are the owner's -----------


@pytest.mark.asyncio
async def test_working_in_a_case_is_open_to_owner_and_members():
    repo, collection = _repo({"_id": "graph-1"})

    await repo.exists(SAM, "graph-1")
    await repo.save(SAM, "graph-1", _graph(revision=4))
    await repo.rename(SAM, "graph-1", "A better name")

    filters = [filter for _, filter, _ in collection.calls]
    assert filters == [
        SAMS_OR_SHARED_WITH_SAM,
        {**SAMS_OR_SHARED_WITH_SAM, "revision": 4},
        SAMS_OR_SHARED_WITH_SAM,
    ]


@pytest.mark.asyncio
async def test_what_decides_who_sees_a_case_is_the_owners_alone():
    repo, collection = _repo()

    await repo.delete(SAM, "graph-1")
    await repo.set_shared(SAM, "graph-1", shared=True)
    await repo.set_members(SAM, "graph-1", [AARON])

    assert [filter for _, filter, _ in collection.calls] == [SAMS_ALONE] * 3


@pytest.mark.asyncio
async def test_a_save_never_writes_owner_or_members():
    repo, collection = _repo()

    # A member saving: the snapshot names them as user and claims a member list.
    await repo.save(
        AARON, "graph-1", _graph(member_ids=[STRANGER]).model_copy(update={"user_id": AARON})
    )

    (_, _, update), *_ = collection.calls
    assert "memberIds" not in update["$set"]
    assert "userId" not in update["$set"]


@pytest.mark.asyncio
async def test_leaving_only_matches_a_case_the_person_is_a_member_of():
    repo, collection = _repo()

    assert await repo.remove_member(AARON, "graph-1") is True

    assert collection.calls == [
        (
            "update_one",
            {"_id": "graph-1", "memberIds": AARON},
            {"$pull": {"memberIds": AARON}},
        )
    ]


@pytest.mark.asyncio
async def test_a_case_from_before_membership_has_no_members():
    repo, _ = _repo({"_id": "graph-1", "userId": SAM})

    assert await repo.get_people(SAM, "graph-1") == (SAM, [])


# --- the member endpoints ---------------------------------------------------


class _PeopleRepo:
    """A case owned by Sam, with whatever members it is given."""

    def __init__(self, members: list[str] | None = None) -> None:
        self.members = members or []
        self.set_calls: list[list[str]] = []
        self.left: list[str] = []

    async def get_people(self, user_id: str, graph_id: str):
        if user_id != SAM and user_id not in self.members:
            return None
        return SAM, list(self.members)

    async def set_members(self, owner_id: str, graph_id: str, member_ids: list[str]) -> bool:
        self.set_calls.append(member_ids)
        return owner_id == SAM

    async def remove_member(self, member_id: str, graph_id: str) -> bool:
        if member_id not in self.members:
            return False
        self.left.append(member_id)
        return True


@pytest.fixture
def accounts(monkeypatch):
    hashed = passwords.hash_password("correct horse battery")
    monkeypatch.setattr(settings, "auth_mode", "password")
    monkeypatch.setattr(settings, "auth_users", {"sam": hashed, "aaron": hashed})


@pytest.fixture
def announced(monkeypatch):
    events: list[dict[str, Any]] = []

    def record(graph_id: str, **fields: Any) -> None:
        events.append({"graph_id": graph_id, **fields})

    monkeypatch.setattr(routes_graph.manager, "announce_case_changed", record)
    return events


def _user(email: str) -> User:
    return User(id=email.split("@")[0], email=email)


def test_the_people_here_are_the_configured_accounts(accounts):
    assert [(person.id, person.name) for person in people.list_people()] == [
        (AARON, "aaron"),
        (SAM, "sam"),
    ]


def test_an_instance_without_a_fixed_set_of_accounts_lists_nobody(monkeypatch):
    monkeypatch.setattr(settings, "auth_mode", "local")
    assert people.list_people() == []


@pytest.mark.asyncio
async def test_the_owner_adds_a_member(accounts, announced):
    repo = _PeopleRepo()

    # The owner cannot be their own member, and a name given twice counts once.
    result = await routes_graph.set_members(
        graph_id="graph-1",
        payload=SetCaseMembersDTO(member_ids=[AARON, SAM, AARON]),
        repo=repo,
        user=_user(SAM),
    )

    assert repo.set_calls == [[AARON]]
    assert (result.owner_id, result.member_ids) == (SAM, [AARON])
    # Everyone with the case open hears about it.
    assert announced == [{"graph_id": "graph-1", "by": SAM}]


@pytest.mark.asyncio
async def test_a_member_cannot_choose_the_members(accounts, announced):
    repo = _PeopleRepo(members=[AARON])

    with pytest.raises(HTTPException) as exc_info:
        await routes_graph.set_members(
            graph_id="graph-1",
            payload=SetCaseMembersDTO(member_ids=[AARON, STRANGER]),
            repo=repo,
            user=_user(AARON),
        )

    assert exc_info.value.status_code == 404
    assert repo.set_calls == []
    assert announced == []


@pytest.mark.asyncio
async def test_only_someone_with_an_account_can_be_added(accounts):
    repo = _PeopleRepo()

    with pytest.raises(HTTPException) as exc_info:
        await routes_graph.set_members(
            graph_id="graph-1",
            payload=SetCaseMembersDTO(member_ids=[AARON, STRANGER]),
            repo=repo,
            user=_user(SAM),
        )

    assert exc_info.value.status_code == 400
    assert STRANGER in exc_info.value.detail
    assert repo.set_calls == []


@pytest.mark.asyncio
async def test_a_member_whose_account_is_gone_is_kept_until_the_owner_drops_them(accounts):
    repo = _PeopleRepo(members=[STRANGER])

    await routes_graph.set_members(
        graph_id="graph-1",
        payload=SetCaseMembersDTO(member_ids=[STRANGER, AARON]),
        repo=repo,
        user=_user(SAM),
    )

    assert repo.set_calls == [[STRANGER, AARON]]


@pytest.mark.asyncio
async def test_a_member_leaves_and_a_stranger_cannot(announced):
    repo = _PeopleRepo(members=[AARON])

    await routes_graph.leave(graph_id="graph-1", repo=repo, user=_user(AARON))
    assert repo.left == [AARON]
    assert announced == [{"graph_id": "graph-1", "by": AARON}]

    with pytest.raises(HTTPException) as exc_info:
        await routes_graph.leave(graph_id="graph-1", repo=repo, user=_user(STRANGER))
    assert exc_info.value.status_code == 404


# --- a save in a shared case ------------------------------------------------


class _SavingRepo:
    def __init__(self) -> None:
        self.saved: list[tuple[str, GraphDocument]] = []

    async def save(self, user_id: str, graph_id: str, graph_data: GraphDocument) -> int:
        self.saved.append((user_id, graph_data))
        return graph_data.revision + 1


class _NoJobs:
    async def get_for_graph(self, graph_id: str) -> list[Any]:
        return []

    async def delete_many(self, job_ids: list[str]) -> None:
        return None


@pytest.mark.asyncio
async def test_a_save_is_announced_to_everyone_with_the_case_open(announced):
    graph_id = "7f1f35a4-9c02-4b6e-9a1c-2e2f2a1b3c4d"
    repo = _SavingRepo()
    payload = SaveGraphDataDTO(
        id=graph_id,
        name="A case",
        nodes=[],
        edges=[],
        node_contents=[],
        revision=3,
        # A save has no way to name members: the field is not part of its shape.
        member_ids=[STRANGER],
    )

    await routes_graph.save(
        payload=payload, repo=repo, job_repo=_NoJobs(), user=_user(AARON), x_client_id="tab-1"
    )

    ((saved_as, saved),) = repo.saved
    assert saved_as == AARON
    assert saved.member_ids == []
    # The tab that saved is named, so it can tell its own echo from news.
    assert announced == [{"graph_id": graph_id, "by": AARON, "revision": 4, "client_id": "tab-1"}]


# --- names stay with the people on the case ---------------------------------


def test_a_case_leaving_by_link_or_copy_carries_nobodys_name():
    from talleyrand.features.share.routes import _without_names

    node_id = "7f1f35a4-9c02-4b6e-9a1c-2e2f2a1b3c4d"
    graph = GraphDocument(
        name="A case",
        user_id=SAM,
        nodes=[{"id": node_id}],
        edges=[],
        node_contents=[
            {
                "id": node_id,
                "query": "Does it hold?",
                "response": "Narrowly.",
                "selectedModel": "gpt-6.2-astra-medium",
                "documents": [],
                "selectionSuggestions": [],
                "selections": [],
                "askedBy": AARON,
                "highlights": [
                    {"id": "h1", "text": "Narrowly", "createdAt": "2026-12-01T10:00:00Z", "by": SAM}
                ],
            }
        ],
        declined_questions=[
            {"text": "Why?", "declinedAt": "2026-12-01T10:00:00Z", "by": AARON},
        ],
        read_history=[{"nodeId": node_id, "at": "2026-12-01T10:00:00Z", "by": AARON}],
    )
    # The names are stored...
    assert graph.node_contents[0].asked_by == AARON
    assert graph.read_history[0].by == AARON

    _without_names(graph)

    # ...and do not travel.
    assert graph.node_contents[0].asked_by is None
    assert graph.node_contents[0].highlights[0].by is None
    assert graph.declined_questions[0].by is None


# --- flags ------------------------------------------------------------------


class _FlagsRepo:
    def __init__(self, cases: list[dict[str, Any]]) -> None:
        self.cases = cases
        self.asked_for: list[str] = []

    async def get_flagged_questions(self, user_id: str) -> list[dict[str, Any]]:
        self.asked_for.append(user_id)
        return self.cases


def _flag(flag_id: str, to: str, by: str, created: str, done: str | None = None) -> dict[str, Any]:
    return {"id": flag_id, "to": to, "by": by, "note": "", "createdAt": created, "doneAt": done}


@pytest.mark.asyncio
async def test_flagged_for_me_lists_my_open_flags_across_cases_newest_first():
    repo = _FlagsRepo(
        [
            {
                "_id": "case-1",
                "name": "First case",
                "questions": [
                    {
                        "id": "q1",
                        "query": "Does it hold?",
                        "flags": [
                            _flag("f1", AARON, SAM, "2026-12-01T10:00:00Z"),
                            # Someone else's, and one of mine already dealt with.
                            _flag("f2", SAM, AARON, "2026-12-01T11:00:00Z"),
                            _flag("f3", AARON, SAM, "2026-12-01T12:00:00Z", "2026-12-02T09:00:00Z"),
                        ],
                    }
                ],
            },
            {
                "_id": "case-2",
                "name": "Second case",
                "questions": [
                    {
                        "id": "q2",
                        "query": "And then?",
                        "flags": [_flag("f4", AARON, SAM, "2026-12-03T10:00:00Z")],
                    }
                ],
            },
        ]
    )

    flagged = await routes_graph.list_flags_for_me(repo=repo, user=_user(AARON))

    assert repo.asked_for == [AARON]
    assert [(item.graph_id, item.node_id, item.flag.id) for item in flagged] == [
        ("case-2", "q2", "f4"),
        ("case-1", "q1", "f1"),
    ]
    assert flagged[0].graph_name == "Second case"
    assert flagged[0].query == "And then?"


@pytest.mark.asyncio
async def test_the_flag_search_is_scoped_to_cases_the_person_works_in():
    class _Aggregating(_Collection):
        def __init__(self) -> None:
            super().__init__()
            self.pipelines: list[list[dict[str, Any]]] = []

        async def aggregate(self, pipeline: list[dict[str, Any]]):
            self.pipelines.append(pipeline)

            async def none():
                return
                yield  # pragma: no cover

            return none()

    collection = _Aggregating()
    repo = GraphDataRepository(db=_DB(collection))

    assert await repo.get_flagged_questions(AARON) == []

    (pipeline,) = collection.pipelines
    assert pipeline[0]["$match"] == {
        "$or": [{"userId": AARON}, {"memberIds": AARON}],
        "nodeContents.flags": {"$elemMatch": {"to": AARON, "doneAt": None}},
    }
    # Only the flagged questions' wording and flags are read out — no answers.
    projected = pipeline[-1]["$project"]["questions"]["$map"]["in"]
    assert set(projected) == {"id", "query", "flags"}
